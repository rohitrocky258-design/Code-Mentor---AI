"""Learning path, topic mastery, recommendations and statistics — all from stored data."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import LearningActivity, Problem, Submission, TopicProgress, User, utcnow

CURRICULUM = [
    {"level": 1, "title": "Programming Foundations", "topics": [
        ("variables", "Variables"), ("data-types", "Data Types"), ("input-output", "Input / Output"),
        ("operators", "Operators")]},
    {"level": 2, "title": "Control Flow", "topics": [
        ("conditions", "Conditions"), ("loops", "Loops"), ("nested-loops", "Nested Loops")]},
    {"level": 3, "title": "Functions", "topics": [
        ("functions", "Functions & Parameters"), ("recursion", "Recursion")]},
    {"level": 4, "title": "Data Structures", "topics": [
        ("arrays", "Arrays"), ("strings", "Strings"), ("linked-lists", "Linked Lists"), ("stacks", "Stacks"),
        ("queues", "Queues"), ("trees", "Trees")]},
    {"level": 5, "title": "Algorithms", "topics": [
        ("searching", "Searching"), ("sorting", "Sorting"), ("complexity", "Complexity"),
        ("problem-solving", "Problem-Solving Patterns")]},
]

TOPIC_NAMES = {slug: name for lvl in CURRICULUM for slug, name in lvl["topics"]}
TOPIC_LEVEL = {slug: lvl["level"] for lvl in CURRICULUM for slug, _ in lvl["topics"]}
TOPIC_ORDER = [slug for lvl in CURRICULUM for slug, _ in lvl["topics"]]

COMPLETION_MASTERY = 60.0  # topic is completed when mastery >= this AND required problems solved
WEAK_MASTERY = 45.0


def topic_name(slug: str) -> str:
    return TOPIC_NAMES.get(slug, slug.replace("-", " ").title())


def required_solves(problem_count: int) -> int:
    return max(1, (problem_count + 1) // 2)


def compute_mastery(attempts: int, successful: int, solved: int, total_problems: int) -> float:
    """60% coverage of distinct problems solved, 40% submission accuracy."""
    if attempts == 0 or total_problems == 0:
        return 0.0
    coverage = min(1.0, solved / total_problems)
    accuracy = successful / attempts
    return round(100 * (0.6 * coverage + 0.4 * accuracy), 1)


def _problem_counts(db: Session) -> dict[str, int]:
    return dict(db.execute(select(Problem.topic, func.count(Problem.id)).group_by(Problem.topic)).all())


def solved_problem_ids(db: Session, user_id: int) -> set[int]:
    rows = db.execute(select(Submission.problem_id).where(
        Submission.user_id == user_id, Submission.execution_status == "accepted").distinct()).scalars()
    return set(rows)


def record_submission_progress(db: Session, user: User, problem: Problem, accepted: bool) -> TopicProgress:
    """Called after an executed submission. Updates TopicProgress for the problem's topic."""
    tp = db.execute(select(TopicProgress).where(TopicProgress.user_id == user.id,
                                                TopicProgress.topic == problem.topic)).scalar_one_or_none()
    if tp is None:
        tp = TopicProgress(user_id=user.id, topic=problem.topic, attempts=0, successful_attempts=0,
                           problems_solved=0, mastery_score=0.0)
        db.add(tp)
    tp.attempts += 1
    if accepted:
        tp.successful_attempts += 1
    else:
        tp.errors_count = (tp.errors_count or 0) + 1
    db.flush()
    solved = db.execute(
        select(func.count(func.distinct(Submission.problem_id))).join(Problem).where(
            Submission.user_id == user.id, Submission.execution_status == "accepted",
            Problem.topic == problem.topic)).scalar_one()
    tp.problems_solved = solved
    total = _problem_counts(db).get(problem.topic, 0)
    tp.mastery_score = compute_mastery(tp.attempts, tp.successful_attempts, solved, total)
    tp.updated_at = utcnow()
    return tp


def record_hint_usage(db: Session, user: User, problem: Problem) -> TopicProgress:
    """Increment the per-topic hint counter when a hint is served for a problem."""
    tp = db.execute(select(TopicProgress).where(TopicProgress.user_id == user.id,
                                                TopicProgress.topic == problem.topic)).scalar_one_or_none()
    if tp is None:
        tp = TopicProgress(user_id=user.id, topic=problem.topic, attempts=0, successful_attempts=0,
                           problems_solved=0, hints_used=0, errors_count=0, mastery_score=0.0)
        db.add(tp)
    tp.hints_used = (tp.hints_used or 0) + 1
    tp.updated_at = utcnow()
    return tp


def topic_states(db: Session, user: User) -> list[dict]:
    counts = _problem_counts(db)
    progress = {tp.topic: tp for tp in db.execute(
        select(TopicProgress).where(TopicProgress.user_id == user.id)).scalars()}
    states = []
    for slug in TOPIC_ORDER:
        tp = progress.get(slug)
        total = counts.get(slug, 0)
        attempts = tp.attempts if tp else 0
        solved = tp.problems_solved if tp else 0
        mastery = tp.mastery_score if tp else 0.0
        hints_used = (tp.hints_used or 0) if tp else 0
        errors_count = (tp.errors_count or 0) if tp else 0
        need = required_solves(total)
        completed = total > 0 and solved >= need and mastery >= COMPLETION_MASTERY
        status = "completed" if completed else ("in_progress" if attempts > 0 else "not_started")
        states.append({
            "topic": slug, "name": topic_name(slug), "level": TOPIC_LEVEL[slug],
            "attempts": attempts, "successful_attempts": tp.successful_attempts if tp else 0,
            "problems_solved": solved, "problems_total": total, "required_to_complete": need,
            "hints_used": hints_used, "errors_count": errors_count,
            "mastery_score": mastery,
            "accuracy": round(100 * tp.successful_attempts / tp.attempts, 1) if tp and tp.attempts else None,
            "status": status,
        })
    return states


def recommendations(db: Session, user: User, limit: int = 4) -> list[dict]:
    """Rule-based, using stored performance only."""
    states = topic_states(db, user)
    solved = solved_problem_ids(db, user.id)
    recs: list[dict] = []

    weak = [s for s in states if s["attempts"] > 0 and s["status"] != "completed" and
            (s["mastery_score"] < WEAK_MASTERY or (s["accuracy"] is not None and s["accuracy"] < 50))]
    weak.sort(key=lambda s: s["mastery_score"])
    for s in weak[:2]:
        recs.append({
            "type": "strengthen", "topic": s["topic"], "topic_name": s["name"],
            "title": f"Strengthen {s['name']}",
            "reason": (f"Your mastery in {s['name']} is {s['mastery_score']:.0f}% after {s['attempts']} attempt(s)"
                       + (f" with {s['accuracy']:.0f}% accepted." if s["accuracy"] is not None else ".")),
        })

    in_progress = [s for s in states if s["status"] == "in_progress" and s not in weak]
    for s in in_progress[:1]:
        recs.append({"type": "continue", "topic": s["topic"], "topic_name": s["name"],
                     "title": f"Continue {s['name']}",
                     "reason": f"Solve {max(0, s['required_to_complete'] - s['problems_solved'])} more problem(s) "
                               f"to complete this topic."})

    # Spaced-repetition: problems solved long ago that are due for review.
    due = due_for_review(db, user.id)
    if due:
        p = due[0]
        recs.append({"type": "review", "topic": p.topic, "topic_name": topic_name(p.topic),
                     "title": f"Revisit {p.title}",
                     "reason": "You solved this a while ago — a quick redo keeps it fresh (spaced repetition).",
                     "problem_id": p.id, "problem_title": p.title, "difficulty": p.difficulty})

    nxt = next((s for s in states if s["status"] == "not_started" and s["problems_total"] > 0), None)
    if nxt:
        blocking = [w["name"] for w in weak if w["level"] < nxt["level"]]
        reason = (f"Next on your path (Level {nxt['level']})." if not blocking else
                  f"Before {nxt['name']}, firm up {', '.join(blocking)}.")
        recs.append({"type": "next_topic", "topic": nxt["topic"], "topic_name": nxt["name"],
                     "title": f"Start {nxt['name']}", "reason": reason})

    if not any(s["attempts"] for s in states):
        recs = [{"type": "next_topic", "topic": "variables", "topic_name": "Variables",
                 "title": "Start with Variables",
                 "reason": "You haven't submitted any solutions yet. Begin at Level 1 to build a strong base."}]

    # attach a concrete unsolved problem for each recommendation
    for r in recs:
        if r.get("problem_id"):
            continue
        q = select(Problem).where(Problem.topic == r["topic"])
        if solved:
            q = q.where(Problem.id.not_in(solved))
        p = db.execute(q.order_by(Problem.difficulty.desc() if r["type"] == "continue" else Problem.id)).scalars().first()
        if p is not None:
            r["problem_id"], r["problem_title"], r["difficulty"] = p.id, p.title, p.difficulty
    seen, unique = set(), []
    for r in recs:
        if r["topic"] not in seen:
            seen.add(r["topic"])
            unique.append(r)
    # attach the student's dominant weakness pattern to the message
    weakness = classify_weakness(db, user.id)
    return unique[:limit]


# ---------------------------------------------------------------- weakness analysis

# Maps a failing-test signature to a human weakness pattern.
WEAKNESS_RULES = [
    ("edge_case", ("hidden", "boundary", "empty", "zero", "negative")),
    ("off_by_one", ("off by one", "index", "out of range", "last element")),
    ("complexity", ("timeout", "time limit", "too slow")),
]


def classify_weakness(db: Session, user_id: int) -> dict | None:
    """Look at the student's failed submissions and infer their dominant weakness pattern."""
    rows = db.execute(select(Submission).where(
        Submission.user_id == user_id, Submission.execution_status != "accepted",
        Submission.execution_status != "unavailable")).scalars().all()
    if not rows:
        return None
    counts: dict[str, int] = defaultdict(int)
    for s in rows:
        status = s.execution_status
        if status in ("timeout",):
            counts["complexity"] += 1
        elif status in ("runtime_error", "compile_error"):
            counts["syntax_and_runtime"] += 1
        elif status == "wrong_answer":
            # hidden-test failures usually mean missed edge cases
            res = s.results or {}
            hidden_fail = any(r.get("hidden") and not r.get("passed") for r in res.get("results", []))
            counts["edge_case" if hidden_fail else "logic"] += 1
    if not counts:
        return None
    top, n = max(counts.items(), key=lambda kv: kv[1])
    total = sum(counts.values())
    return {"pattern": top, "occurrences": n, "share": round(100 * n / total, 1)}


def due_for_review(db: Session, user_id: int, days: int = 14) -> list[Problem]:
    """Problems the user solved more than `days` ago (spaced repetition candidates)."""
    cutoff = utcnow() - timedelta(days=days)
    rows = db.execute(
        select(Submission.problem_id, func.max(Submission.created_at))
        .where(Submission.user_id == user_id, Submission.execution_status == "accepted")
        .group_by(Submission.problem_id)
        .having(func.max(Submission.created_at) < cutoff)
        .order_by(func.max(Submission.created_at))
    ).all()
    ids = [r[0] for r in rows]
    if not ids:
        return []
    return list(db.execute(select(Problem).where(Problem.id.in_(ids))).scalars())


def recommendation_message(recs: list[dict]) -> str:
    strengthen = [r["topic_name"] for r in recs if r["type"] == "strengthen"]
    nxt = next((r["topic_name"] for r in recs if r["type"] == "next_topic"), None)
    if strengthen and nxt:
        return (f"We noticed you're struggling with {' and '.join(strengthen)}. "
                f"Let's strengthen these before moving on to {nxt}.")
    if strengthen:
        return f"Let's strengthen {' and '.join(strengthen)} — a few more practice problems will help."
    if recs:
        return f"Nice work so far! Next up: {recs[0]['title']}."
    return "You've completed every topic with available problems. Great job!"


def learning_path(db: Session, user: User) -> dict:
    states = topic_states(db, user)
    problems = db.execute(select(Problem.id, Problem.title, Problem.topic, Problem.difficulty)
                          .order_by(Problem.id)).all()
    solved = solved_problem_ids(db, user.id)
    by_topic = defaultdict(list)
    for p in problems:
        by_topic[p.topic].append({"id": p.id, "title": p.title, "difficulty": p.difficulty, "solved": p.id in solved})
    recs = recommendations(db, user)
    rec_topic = recs[0]["topic"] if recs else None
    levels = []
    for lvl in CURRICULUM:
        ts = [dict(s, problems=by_topic.get(s["topic"], [])) for s in states if s["level"] == lvl["level"]]
        done = sum(1 for t in ts if t["status"] == "completed")
        levels.append({"level": lvl["level"], "title": lvl["title"], "topics": ts,
                       "completed_topics": done, "total_topics": len(ts),
                       "progress": round(100 * done / len(ts), 1) if ts else 0.0,
                       "difficulty": ["Beginner", "Beginner", "Intermediate", "Intermediate", "Advanced"][lvl["level"] - 1]})
    total_topics = len(states)
    completed = sum(1 for s in states if s["status"] == "completed")
    return {"levels": levels, "recommended_topic": rec_topic,
            "overall_progress": round(100 * completed / total_topics, 1) if total_topics else 0.0,
            "completed_topics": completed, "total_topics": total_topics,
            "completion_rule": f"A topic is complete when you've solved at least half of its problems "
                               f"and your mastery is ≥ {COMPLETION_MASTERY:.0f}%."}


def activity_dates(db: Session, user_id: int) -> set[date]:
    d1 = db.execute(select(func.date(Submission.created_at)).where(Submission.user_id == user_id).distinct()).scalars()
    d2 = db.execute(select(func.date(LearningActivity.created_at))
                    .where(LearningActivity.user_id == user_id).distinct()).scalars()
    out = set()
    for d in list(d1) + list(d2):
        if d:
            out.add(date.fromisoformat(str(d)))
    return out


def streak(days: set[date], today: date | None = None) -> int:
    today = today or utcnow().date()
    cur = today if today in days else today - timedelta(days=1)
    n = 0
    while cur in days:
        n += 1
        cur -= timedelta(days=1)
    return n


def weekly_activity(db: Session, user_id: int, days: int = 7) -> list[dict]:
    start = utcnow().date() - timedelta(days=days - 1)
    start_dt = datetime.combine(start, datetime.min.time())
    subs = db.execute(select(func.date(Submission.created_at), func.count(),
                             func.sum(case((Submission.execution_status == "accepted", 1), else_=0)))
                      .where(Submission.user_id == user_id, Submission.created_at >= start_dt)
                      .group_by(func.date(Submission.created_at))).all()
    mins = db.execute(select(func.date(LearningActivity.created_at), func.sum(LearningActivity.duration))
                      .where(LearningActivity.user_id == user_id, LearningActivity.created_at >= start_dt)
                      .group_by(func.date(LearningActivity.created_at))).all()
    sub_map = {str(d): (c, a or 0) for d, c, a in subs}
    min_map = {str(d): int((s or 0) / 60) for d, s in mins}
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        c, a = sub_map.get(d.isoformat(), (0, 0))
        out.append({"date": d.isoformat(), "label": d.strftime("%a"), "submissions": c, "accepted": int(a),
                    "minutes": min_map.get(d.isoformat(), 0)})
    return out


def user_stats(db: Session, user: User) -> dict:
    executed = db.execute(select(Submission).where(Submission.user_id == user.id,
                                                   Submission.execution_status != "unavailable")).scalars().all()
    attempted = len({s.problem_id for s in executed})
    solved = len({s.problem_id for s in executed if s.execution_status == "accepted"})
    total_tests = sum(s.tests_total for s in executed)
    passed_tests = sum(s.tests_passed for s in executed)
    coding_seconds = db.execute(select(func.coalesce(func.sum(LearningActivity.duration), 0))
                                .where(LearningActivity.user_id == user.id)).scalar_one()
    states = topic_states(db, user)
    completed = sum(1 for s in states if s["status"] == "completed")
    total_problems = db.execute(select(func.count(Problem.id))).scalar_one()
    return {
        "problems_attempted": attempted,
        "problems_solved": solved,
        "total_problems": total_problems,
        "total_submissions": len(executed),
        "current_streak_days": streak(activity_dates(db, user.id)),
        "total_coding_minutes": int(coding_seconds // 60),
        "average_test_success_rate": round(100 * passed_tests / total_tests, 1) if total_tests else None,
        "overall_progress": round(100 * completed / len(states), 1) if states else 0.0,
        "topics_completed": completed,
        "topics_total": len(states),
    }
