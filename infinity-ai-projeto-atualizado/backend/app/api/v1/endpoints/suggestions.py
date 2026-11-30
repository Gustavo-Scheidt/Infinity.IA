from datetime import UTC, datetime

from sqlalchemy import update
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models import Suggestion, ValidationRun
from app.db.session import get_db
from app.schemas import SuggestionOut

router = APIRouter(prefix="/suggestions")


def _decide(db: Session, suggestion_id: int, status: str) -> Suggestion:
    s = db.get(Suggestion, suggestion_id)
    if not s:
        raise HTTPException(404, "Sugestão não encontrada")
    if s.status == "stale":
        raise HTTPException(409, "Sugestão desatualizada: o arquivo mudou")
    if status == "approved" and (not s.original or s.replacement is None):
        raise HTTPException(409, "Esta sugestão é apenas um alerta (sem correção automática)")
    s.status = status
    s.decided_at = None if status == "pending" else datetime.now(UTC)
    db.execute(update(ValidationRun).where(ValidationRun.version_id == s.version_id,
                                          ValidationRun.status == "passed").values(status="invalidated"))
    db.commit()
    return s


@router.post("/{suggestion_id}/approve", response_model=SuggestionOut)
def approve(suggestion_id: int, db: Session = Depends(get_db)):
    return _decide(db, suggestion_id, "approved")


@router.post("/{suggestion_id}/reject", response_model=SuggestionOut)
def reject(suggestion_id: int, db: Session = Depends(get_db)):
    return _decide(db, suggestion_id, "rejected")


@router.post("/{suggestion_id}/reset", response_model=SuggestionOut)
def reset(suggestion_id: int, db: Session = Depends(get_db)):
    return _decide(db, suggestion_id, "pending")
