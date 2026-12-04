from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.v1.execution import load_problem, tests_payload
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import exec_rate_limit
from app.core.security import get_current_user
from app.models import LearningActivity, Submission, User
from app.schemas import SubmissionCreate
from app.services import sandbox
from app.services.learning import record_submission_progress, topic_name

router = APIRouter(prefix="/submissions", tags=["submissions"])


def _out(s: Submission, full: bool = False) -> dict:
    d = {"id": s.id, "problem_id": s.problem_id, "problem_title": s.problem.title, "topic": s.problem.topic,
         "topic_name": topic_name(s.problem.topic), "difficulty": s.problem.difficulty, "language": s.language,
         "execution_status": s.execution_status, "tests_passed": s.tests_passed, "tests_total": s.tests_total,
         "created_at": s.created_at}
    if full:
        d["source_code"] = s.source_code
        d["results"] = s.results
    return d


@router.get("")
def list_submissions(problem_id: int | None = None, limit: int = Query(default=50, ge=1, le=200),
                     offset: int = Query(default=0, ge=0),
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(Submission).options(joinedload(Submission.problem)).where(Submission.user_id == user.id)
    cq = select(func.count(Submission.id)).where(Submission.user_id == user.id)
    if problem_id is not None:
        q = q.where(Submission.problem_id == problem_id)
        cq = cq.where(Submission.problem_id == problem_id)
    rows = db.execute(q.order_by(Submission.created_at.desc(), Submission.id.desc()).offset(offset).limit(limit)).scalars()
    return {"items": [_out(s) for s in rows], "total": db.execute(cq).scalar_one()}


@router.get("/{submission_id}")
def get_submission(submission_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.execute(select(Submission).options(joinedload(Submission.problem))
                   .where(Submission.id == submission_id, Submission.user_id == user.id)).scalar_one_or_none()
    if s is None:  # also hides other users' submissions
        raise AppError(404, "SUBMISSION_NOT_FOUND", "Submission not found.")
    return _out(s, full=True)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_submission(body: SubmissionCreate, user: User = Depends(exec_rate_limit), db: Session = Depends(get_db)):
    p = load_problem(db, body.problem_id)
    if body.language not in p.supported_language.split(","):
        raise AppError(400, "LANGUAGE_NOT_SUPPORTED", f"This problem does not support {body.language}.")
    try:
        result = sandbox.run_tests(body.language, body.code, tests_payload(p))
    except ValueError as exc:
        raise AppError(400, "INVALID_INPUT", str(exc)) from exc

    # Never persist hidden test inputs/outputs — only their pass/fail is stored.
    stored_results = {**result, "results": [
        {**r, "input": None, "expected_output": None, "actual_output": None, "stderr": None}
        if r.get("hidden") else r
        for r in result.get("results", [])
    ]}

    s = Submission(user_id=user.id, problem_id=p.id, language=body.language, source_code=body.code,
                   execution_status=result["status"], tests_passed=result["passed"], tests_total=result["total"],
                   results=stored_results)
    db.add(s)
    progress = None
    if result["executed"]:
        # Only real executions count toward mastery — never "unavailable" ones.
        tp = record_submission_progress(db, user, p, accepted=result["status"] == "accepted")
        progress = {"topic": tp.topic, "mastery_score": tp.mastery_score, "attempts": tp.attempts}
        db.add(LearningActivity(user_id=user.id, activity_type="submission", detail=p.slug))
    db.commit()
    db.refresh(s)
    return {**_out(s, full=True), "topic_progress": progress}
