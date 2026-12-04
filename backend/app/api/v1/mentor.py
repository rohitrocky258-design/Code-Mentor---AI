from dataclasses import asdict

from fastapi import APIRouter, Depends, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.execution import load_problem, tests_payload
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import ai_rate_limit
from app.core.security import get_current_user
from app.models import LearningActivity, MentorMessage, MentorSession, Problem, User, utcnow
from app.schemas import (
    DebugRequest, ExplainRequest, InjectBugRequest, MentorRequest, MentorResponse, MentorSessionDetail, MentorSessionOut,
    ReviewRequest, SessionCreate, TraceRequest,
)
from app.services import ai, analysis, sandbox
from app.services.learning import record_hint_usage

router = APIRouter(prefix="/mentor", tags=["mentor"])

ACTION_LABELS = {"hint": "💡 Get Hint", "next_hint": "➡️ Next Hint", "solution": "🔓 Show Solution"}
HISTORY_MESSAGES = 10


def _problem_dict(db: Session, problem_id: int | None, fallback: str | None) -> tuple[dict | None, Problem | None]:
    if problem_id is not None:
        p = db.get(Problem, problem_id)
        if p is None:
            raise AppError(404, "PROBLEM_NOT_FOUND", "Problem not found.")
        return ({"title": p.title, "topic": p.topic, "difficulty": p.difficulty, "description": p.description,
                 "input_format": p.input_format, "output_format": p.output_format,
                 "sample_input": p.sample_input, "sample_output": p.sample_output}, p)
    if fallback:
        return {"title": "Student-provided problem", "topic": "general", "difficulty": "unknown",
                "description": fallback}, None
    return None, None


def _get_session(db: Session, user: User, session_id: int) -> MentorSession:
    s = db.execute(select(MentorSession).options(selectinload(MentorSession.messages))
                   .where(MentorSession.id == session_id, MentorSession.user_id == user.id)).scalar_one_or_none()
    if s is None:
        raise AppError(404, "SESSION_NOT_FOUND", "Mentor session not found.")
    return s


def _ensure_session(db: Session, user: User, session_id: int | None, *, language: str, problem: Problem | None,
                    title_hint: str) -> MentorSession:
    if session_id is not None:
        s = _get_session(db, user, session_id)
        new_pid = problem.id if problem else None
        if s.problem_id != new_pid:  # switched problem → hints restart
            s.problem_id = new_pid
            s.current_hint_level = 0
            if problem:
                s.title = problem.title
        s.language = language
        return s
    title = problem.title if problem else (title_hint.strip()[:60] or "Free coding session")
    s = MentorSession(user_id=user.id, title=title, language=language,
                      problem_id=problem.id if problem else None, current_hint_level=0)
    db.add(s)
    db.flush()
    return s


def _history(s: MentorSession) -> list[dict]:
    msgs = [m for m in s.messages if m.role in ("user", "assistant")][-HISTORY_MESSAGES:]
    out: list[dict] = []
    for m in msgs:
        if out and out[-1]["role"] == m.role:
            out[-1]["content"] += "\n\n" + m.content
        else:
            out.append({"role": m.role, "content": m.content[:6000]})
    while out and out[0]["role"] != "user":
        out.pop(0)
    if out and out[-1]["role"] == "user":  # must alternate before our new user turn
        out.pop()
    return out


def _previous_hints(s: MentorSession, fallback: list[str]) -> list[str]:
    stored = [m.content for m in s.messages if m.role == "assistant" and m.hint_level in (1, 2, 3)]
    return stored or fallback


@router.post("", response_model=MentorResponse)
def mentor(body: MentorRequest, user: User = Depends(ai_rate_limit), db: Session = Depends(get_db)):
    problem_ctx, problem = _problem_dict(db, body.problem_id, body.problem_context)
    if body.action == "solution" and not body.confirm_solution:
        raise AppError(400, "CONFIRMATION_REQUIRED",
                       "Revealing the full solution requires explicit confirmation (confirm_solution=true).")
    if body.action == "solution" and problem_ctx is None:
        raise AppError(400, "NO_PROBLEM", "Select a problem (or describe it) before asking for its solution.")

    s = _ensure_session(db, user, body.session_id, language=body.language, problem=problem,
                        title_hint=body.question)
    if body.action == "hint":
        level = body.hint_level or max(1, s.current_hint_level)
    elif body.action == "next_hint":
        level = min(3, s.current_hint_level + 1)  # capped at 3 — never escalates to a solution
    else:
        level = None

    context = ai.build_context(
        language=body.language, code=body.code, problem=problem_ctx,
        diagnostics=[d.model_dump() for d in body.diagnostics],
        execution=body.execution.model_dump() if body.execution else None,
        previous_hints=_previous_hints(s, body.previous_hints))

    # Log hint usage per topic (only when a hint is actually served for a real problem).
    if body.action in ("hint", "next_hint") and problem is not None:
        record_hint_usage(db, user, problem)

    reply = ai.mentor_reply(level=user.learning_level, mode=body.action, hint_level=level,
                            question=body.question, context=context, history=_history(s))

    user_text = body.question.strip() or ACTION_LABELS.get(body.action, "")
    if body.action in ACTION_LABELS and body.question.strip():
        user_text = f"{ACTION_LABELS[body.action]}: {body.question.strip()}"
    db.add(MentorMessage(session_id=s.id, role="user", content=user_text or "(empty)",
                         meta={"action": body.action}))
    stored_level = 4 if body.action == "solution" else level
    msg = MentorMessage(session_id=s.id, role="assistant", content=reply.response, hint_level=stored_level,
                        meta={"mode": body.action, "explanation": reply.explanation,
                              "next_suggested_action": reply.next_suggested_action})
    db.add(msg)
    if level is not None:
        s.current_hint_level = level
    s.updated_at = utcnow()
    db.add(LearningActivity(user_id=user.id, activity_type="mentor", detail=body.action))
    db.commit()
    return MentorResponse(session_id=s.id, message_id=msg.id, response=reply.response, hint_level=stored_level,
                          mode=body.action, explanation=reply.explanation,
                          next_suggested_action=reply.next_suggested_action, model=settings.OLLAMA_MODEL)


@router.post("/explain")
def explain(body: ExplainRequest, user: User = Depends(ai_rate_limit), db: Session = Depends(get_db)):
    problem_ctx, problem = _problem_dict(db, body.problem_id, None)
    context = ai.build_context(language=body.language, code=body.code, problem=problem_ctx, diagnostics=None,
                               execution=None, previous_hints=None, selection=body.selection)
    reply = ai.explain(level=user.learning_level, focus=body.focus, context=context, question=body.question)
    session_id = None
    if body.session_id is not None:
        s = _ensure_session(db, user, body.session_id, language=body.language, problem=problem, title_hint="")
        label = f"🔍 Explain ({body.focus.replace('_', ' ')})" + (f": {body.question}" if body.question else "")
        db.add(MentorMessage(session_id=s.id, role="user", content=label, meta={"action": "explain"}))
        extra = "".join([f"\n\n**Time complexity:** {reply.time_complexity}" if reply.time_complexity else "",
                         f"\n\n**Space complexity:** {reply.space_complexity}" if reply.space_complexity else ""])
        db.add(MentorMessage(session_id=s.id, role="assistant", content=reply.response + extra,
                             meta={"mode": "explain", "next_suggested_action": reply.next_suggested_action}))
        s.updated_at = utcnow()
        session_id = s.id
    db.add(LearningActivity(user_id=user.id, activity_type="mentor", detail="explain"))
    db.commit()
    return {**reply.model_dump(), "session_id": session_id, "focus": body.focus, "model": settings.OLLAMA_MODEL}


@router.post("/debug")
def debug(body: DebugRequest, user: User = Depends(ai_rate_limit), db: Session = Depends(get_db)):
    """Evidence-based debugging: collect REAL diagnostics first, then let the AI explain them."""
    problem_ctx, problem = _problem_dict(db, body.problem_id, None)
    actual = [d.model_dump() for d in body.diagnostics]
    execution = body.execution.model_dump() if body.execution else None
    evidence = {"static_analysis": None, "execution": execution, "tests": None}

    if body.collect_diagnostics:
        static = analysis.analyze(body.language, body.code)
        evidence["static_analysis"] = static
        for d in static["errors"] + static["warnings"]:
            if d not in actual:
                actual.append(d)
        syntax_broken = any(d["source"] in ("syntax", "compiler") and d["severity"] == "error" for d in static["errors"])
        if execution is None and not syntax_broken:
            if problem is not None:
                p = load_problem(db, problem.id)
                t = sandbox.run_tests(body.language, body.code, tests_payload(p))
                evidence["tests"] = t
                if t["executed"]:
                    failed = [r for r in t["results"] if not r["passed"]]
                    summary = f"{t['passed']}/{t['total']} tests passed (status {t['status']})."
                    if failed and not failed[0]["hidden"]:
                        f0 = failed[0]
                        summary += (f" First failing visible test — input: {f0['input']!r}, expected: "
                                    f"{f0['expected_output']!r}, got: {f0['actual_output']!r}.")
                    execution = {"status": t["status"], "exit_code": None, "stdout": "", "stderr": "",
                                 "tests_summary": summary}
                    actual.extend(t["diagnostics"])
            else:
                r = sandbox.run_code(body.language, body.code, "")
                if r.executed:
                    execution = {"status": r.status, "exit_code": r.exit_code, "stdout": r.stdout, "stderr": r.stderr}
                    actual.extend(asdict(d) for d in r.diagnostics if d.source == "runtime")
                evidence["execution"] = r.to_dict()

    context = ai.build_context(language=body.language, code=body.code, problem=problem_ctx, diagnostics=actual,
                               execution=execution, previous_hints=None)
    ai_result, ai_error = None, None
    try:
        ai_result = ai.debug(level=user.learning_level, context=context, question=body.question).model_dump()
    except AppError as exc:
        if not exc.code.startswith("AI_"):
            raise
        ai_error = {"code": exc.code, "message": exc.message}  # still return the real diagnostics

    if ai_result and body.session_id is not None:
        s = _ensure_session(db, user, body.session_id, language=body.language, problem=problem, title_hint="")
        db.add(MentorMessage(session_id=s.id, role="user", content="🐞 Debug my code", meta={"action": "debug"}))
        lines = [ai_result["summary"]]
        for i in ai_result["issues"]:
            tag = "AI suggestion" if i["source"] == "ai_suggestion" else f"Actual {i['source'].replace('_', ' ')}"
            lines.append(f"**{i['error_type']}** (line {i.get('line') or '?'} · {tag})\n{i['explanation']}\n"
                         f"*Fix:* {i['suggested_fix']}")
        db.add(MentorMessage(session_id=s.id, role="assistant", content="\n\n".join(lines),
                             meta={"mode": "debug", "debug": ai_result}))
        s.updated_at = utcnow()
    db.add(LearningActivity(user_id=user.id, activity_type="debug", detail=body.language))
    db.commit()
    return {"actual_diagnostics": actual, "evidence": evidence, "execution_context": execution,
            "ai": ai_result, "ai_error": ai_error, "model": settings.OLLAMA_MODEL}


@router.post("/review")
def review(body: ReviewRequest, user: User = Depends(ai_rate_limit), db: Session = Depends(get_db)):
    """Interviewer-style review of the student's own solution."""
    problem_ctx, problem = _problem_dict(db, body.problem_id, None)
    context = ai.build_context(language=body.language, code=body.code, problem=problem_ctx, diagnostics=None,
                               execution=body.execution.model_dump() if body.execution else None, previous_hints=None)
    result = ai.review(level=user.learning_level, context=context, question=body.question).model_dump()
    session_id = body.session_id
    if session_id is not None:
        s = _ensure_session(db, user, session_id, language=body.language, problem=problem, title_hint="")
        db.add(MentorMessage(session_id=s.id, role="user", content="🧑‍💼 Review my solution", meta={"action": "review"}))
        lines = [result["summary"]]
        if result.get("strengths"):
            lines.append("**Strengths:**\n" + "\n".join(f"- {x}" for x in result["strengths"]))
        if result.get("concerns"):
            lines.append("**Concerns:**\n" + "\n".join(f"- {x}" for x in result["concerns"]))
        lines.append(f"**Complexity:** {result.get('complexity', '')}")
        lines.append(f"**Follow-up:** {result.get('interview_question', '')}")
        lines.append(f"**Understanding check:** {result.get('understanding_check', '')}")
        db.add(MentorMessage(session_id=s.id, role="assistant", content="\n\n".join(lines),
                             meta={"mode": "review", "review": result}))
        s.updated_at = utcnow()
        session_id = s.id
    db.add(LearningActivity(user_id=user.id, activity_type="mentor", detail="review"))
    db.commit()
    return {**result, "session_id": session_id}


@router.post("/inject-bug")
def inject_bug(body: InjectBugRequest, user: User = Depends(ai_rate_limit), db: Session = Depends(get_db)):
    """Reverse-debugging: AI injects one subtle bug into the student's working code."""
    problem_ctx, problem = _problem_dict(db, body.problem_id, None)
    context = ai.build_context(language=body.language, code=body.code, problem=problem_ctx, diagnostics=None,
                               execution=None, previous_hints=None)
    result = ai.inject_bug(level=user.learning_level, context=context, question=body.question).model_dump()
    session_id = body.session_id
    if session_id is not None:
        s = _ensure_session(db, user, session_id, language=body.language, problem=problem, title_hint="")
        db.add(MentorMessage(session_id=s.id, role="user", content="🐞 Inject a bug for me to fix", meta={"action": "inject_bug"}))
        db.add(MentorMessage(session_id=s.id, role="assistant",
                             content=f"**Bug category:** {result['category']}\n\n{result['bug_hint']}",
                             meta={"mode": "inject_bug", "inject": result}))
        s.updated_at = utcnow()
        session_id = s.id
    db.add(LearningActivity(user_id=user.id, activity_type="mentor", detail="inject_bug"))
    db.commit()
    return {**result, "session_id": session_id}


@router.post("/trace")
def trace(body: TraceRequest, user: User = Depends(ai_rate_limit), db: Session = Depends(get_db)):
    """Step-by-step execution trace of the student's code."""
    problem_ctx, problem = _problem_dict(db, body.problem_id, None)
    context = ai.build_context(language=body.language, code=body.code, problem=problem_ctx, diagnostics=None,
                               execution=None, previous_hints=None)
    result = ai.trace(level=user.learning_level, context=context, question=body.question).model_dump()
    session_id = body.session_id
    if session_id is not None:
        s = _ensure_session(db, user, session_id, language=body.language, problem=problem, title_hint="")
        db.add(MentorMessage(session_id=s.id, role="user", content="🔎 Trace my code", meta={"action": "trace"}))
        lines = [f"{i + 1}. Ln {st.get('line') or '?'}: {st['description']} → `{st['state']}`"
                 for i, st in enumerate(result["steps"])]
        lines.append(f"**Final output:** `{result['final_output']}`")
        db.add(MentorMessage(session_id=s.id, role="assistant", content="\n".join(lines),
                             meta={"mode": "trace", "trace": result}))
        s.updated_at = utcnow()
        session_id = s.id
    db.add(LearningActivity(user_id=user.id, activity_type="mentor", detail="trace"))
    db.commit()
    return {**result, "session_id": session_id}


# ---------------------------------------------------------------- sessions

@router.get("/status")
def mentor_status(_: User = Depends(get_current_user)):
    return {"configured": settings.ai_configured, "model": settings.OLLAMA_MODEL,
            "message": None if settings.ai_configured else
            "AI mentor is not configured. Set OLLAMA_BASE_URL in backend/.env and restart the backend."}


@router.get("/sessions", response_model=list[MentorSessionOut])
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.execute(select(MentorSession).where(MentorSession.user_id == user.id)
                      .order_by(MentorSession.updated_at.desc()).limit(30)).scalars().all()


@router.post("/sessions", response_model=MentorSessionOut, status_code=status.HTTP_201_CREATED)
def create_session(body: SessionCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _, problem = _problem_dict(db, body.problem_id, None)
    s = MentorSession(user_id=user.id, title=problem.title if problem else body.title, language=body.language,
                      problem_id=body.problem_id)
    db.add(s)
    db.commit()
    return s


@router.get("/sessions/{session_id}", response_model=MentorSessionDetail)
def get_session(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _get_session(db, user, session_id)


@router.delete("/sessions/{session_id}/messages", status_code=status.HTTP_204_NO_CONTENT)
def clear_session(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, user, session_id)
    db.execute(delete(MentorMessage).where(MentorMessage.session_id == s.id))
    s.current_hint_level = 0
    db.commit()


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = _get_session(db, user, session_id)
    db.delete(s)
    db.commit()
