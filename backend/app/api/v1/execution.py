from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import exec_rate_limit
from app.core.security import get_current_user
from app.models import LearningActivity, Problem, User
from app.schemas import CodeIn, RunRequest, RunTestsRequest
from app.services import analysis, sandbox

router = APIRouter(tags=["execution"])


def load_problem(db: Session, problem_id: int) -> Problem:
    p = db.execute(select(Problem).options(selectinload(Problem.test_cases))
                   .where(Problem.id == problem_id)).scalar_one_or_none()
    if p is None:
        raise AppError(404, "PROBLEM_NOT_FOUND", "Problem not found.")
    return p


def tests_payload(p: Problem) -> list[dict]:
    return [{"id": t.id, "input": t.input, "expected_output": t.expected_output, "is_hidden": t.is_hidden}
            for t in p.test_cases]


@router.get("/runtimes")
def list_runtimes(_: User = Depends(get_current_user)):
    """Which languages can actually execute on this server right now."""
    docker_ok, docker_msg = sandbox.docker_status()
    return {"docker_available": docker_ok, "docker_message": docker_msg,
            "setup_instructions": None if docker_ok else sandbox.SETUP_INSTRUCTIONS,
            "languages": sandbox.runtimes()}


@router.post("/analyze")
def analyze_code(body: CodeIn, user: User = Depends(exec_rate_limit)):
    try:
        return analysis.analyze(body.language, body.code)
    except ValueError as exc:
        raise AppError(400, "INVALID_INPUT", str(exc)) from exc


@router.post("/run")
def run_code(body: RunRequest, user: User = Depends(exec_rate_limit), db: Session = Depends(get_db)):
    try:
        result = sandbox.run_code(body.language, body.code, body.stdin)
    except ValueError as exc:
        raise AppError(400, "INVALID_INPUT", str(exc)) from exc
    if result.executed:
        db.add(LearningActivity(user_id=user.id, activity_type="run", detail=body.language))
        db.commit()
    return result.to_dict()


@router.post("/run-tests")
def run_tests(body: RunTestsRequest, user: User = Depends(exec_rate_limit), db: Session = Depends(get_db)):
    p = load_problem(db, body.problem_id)
    if body.language not in p.supported_language.split(","):
        raise AppError(400, "LANGUAGE_NOT_SUPPORTED", f"This problem does not support {body.language}.")
    try:
        result = sandbox.run_tests(body.language, body.code, tests_payload(p))
    except ValueError as exc:
        raise AppError(400, "INVALID_INPUT", str(exc)) from exc
    if result["executed"]:
        db.add(LearningActivity(user_id=user.id, activity_type="run", detail=f"tests:{p.slug}"))
        db.commit()
    return {"problem_id": p.id, **result}
