from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import CodeSnippet, User, utcnow
from app.schemas import SnippetIn, SnippetOut

router = APIRouter(prefix="/snippets", tags=["snippets"])


def _get(db: Session, user: User, snippet_id: int) -> CodeSnippet:
    s = db.execute(select(CodeSnippet).where(CodeSnippet.id == snippet_id, CodeSnippet.user_id == user.id)
                   ).scalar_one_or_none()
    if s is None:
        raise AppError(404, "SNIPPET_NOT_FOUND", "Snippet not found.")
    return s


@router.get("", response_model=list[SnippetOut])
def list_snippets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.execute(select(CodeSnippet).where(CodeSnippet.user_id == user.id)
                      .order_by(CodeSnippet.updated_at.desc()).limit(100)).scalars().all()


@router.post("", response_model=SnippetOut, status_code=status.HTTP_201_CREATED)
def create_snippet(body: SnippetIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = CodeSnippet(user_id=user.id, **body.model_dump())
    db.add(s)
    db.commit()
    return s


@router.put("/{snippet_id}", response_model=SnippetOut)
def update_snippet(snippet_id: int, body: SnippetIn, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    s = _get(db, user, snippet_id)
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    s.updated_at = utcnow()
    db.commit()
    return s


@router.delete("/{snippet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_snippet(snippet_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_get(db, user, snippet_id))
    db.commit()
