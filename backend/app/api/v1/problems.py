from fastapi import APIRouter, Depends, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_token, get_admin_user
from app.models import Problem, RevokedToken, Submission, TestCase, User
from app.schemas import ProblemCreate, ProblemDetail, ProblemSummary, TestCaseOut
from app.services.learning import topic_name

router = APIRouter(prefix="/problems", tags=["problems"])
_optional_bearer = HTTPBearer(auto_error=False)


def optional_user(creds: HTTPAuthorizationCredentials | None = Depends(_optional_bearer),
                  db: Session = Depends(get_db)) -> User | None:
    if creds is None:
        return None
    try:
        payload = decode_token(creds.credentials)
    except AppError as exc:
        # Treat any invalid/expired token as anonymous browsing, but surface nothing else.
        if exc.code in {"INVALID_TOKEN", "TOKEN_EXPIRED", "USER_NOT_FOUND"}:
            return None
        raise
    if db.get(RevokedToken, payload.get("jti", "")):
        return None
    return db.get(User, int(payload.get("sub", 0)))


def user_problem_status(db: Session, user: User | None) -> dict[int, str]:
    if user is None:
        return {}
    rows = db.execute(select(Submission.problem_id, Submission.execution_status)
                      .where(Submission.user_id == user.id)).all()
    out: dict[int, str] = {}
    for pid, st in rows:
        if st == "accepted":
            out[pid] = "solved"
        else:
            out.setdefault(pid, "attempted")
    return out


def _summary(p: Problem, status_map: dict[int, str]) -> dict:
    return {"id": p.id, "slug": p.slug, "title": p.title, "topic": p.topic, "topic_name": topic_name(p.topic),
            "difficulty": p.difficulty, "supported_languages": p.supported_language.split(","),
            "status": status_map.get(p.id, "unattempted")}


@router.get("", response_model=list[ProblemSummary])
def list_problems(
    difficulty: str | None = Query(default=None, pattern="^(easy|medium|hard)$"),
    topic: str | None = Query(default=None, max_length=50),
    language: str | None = Query(default=None, pattern="^(python|javascript|c|cpp|java)$"),
    status_filter: str | None = Query(default=None, alias="status", pattern="^(solved|attempted|unattempted)$"),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), user: User | None = Depends(optional_user),
):
    q = select(Problem).order_by(Problem.id)
    if difficulty:
        q = q.where(Problem.difficulty == difficulty)
    if topic:
        q = q.where(Problem.topic == topic)
    if language:
        q = q.where(Problem.supported_language.contains(language))
    if search:
        like = f"%{search.strip()}%"
        q = q.where(Problem.title.ilike(like) | Problem.description.ilike(like) | Problem.topic.ilike(like))
    status_map = user_problem_status(db, user)
    rows = db.execute(q.offset(offset).limit(limit)).scalars()
    items = [_summary(p, status_map) for p in rows]
    if status_filter:
        items = [i for i in items if i["status"] == status_filter]
    return items


@router.get("/{problem_id}", response_model=ProblemDetail)
def get_problem(problem_id: int, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    p = db.execute(select(Problem).options(selectinload(Problem.test_cases))
                   .where(Problem.id == problem_id)).scalar_one_or_none()
    if p is None:
        raise AppError(404, "PROBLEM_NOT_FOUND", "Problem not found.")
    data = _summary(p, user_problem_status(db, user))
    data.update(description=p.description, input_format=p.input_format, output_format=p.output_format,
                sample_input=p.sample_input, sample_output=p.sample_output, constraints=p.constraints,
                sample_tests=[TestCaseOut.model_validate(t) for t in p.test_cases if not t.is_hidden],
                hidden_test_count=sum(1 for t in p.test_cases if t.is_hidden))
    return data


@router.post("", response_model=ProblemDetail, status_code=status.HTTP_201_CREATED)
def create_problem(body: ProblemCreate, db: Session = Depends(get_db), admin: User = Depends(get_admin_user)):
    if db.execute(select(Problem).where(Problem.slug == body.slug)).scalar_one_or_none():
        raise AppError(409, "SLUG_TAKEN", "A problem with this slug already exists.")
    p = Problem(**body.model_dump(exclude={"test_cases"}))
    p.test_cases = [TestCase(position=i, **tc.model_dump()) for i, tc in enumerate(body.test_cases)]
    db.add(p)
    db.commit()
    return get_problem(p.id, db, admin)
