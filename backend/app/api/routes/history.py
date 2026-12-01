from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import get_current_user
from app.db import models
from app.db.session import get_db

router = APIRouter(prefix="/history", tags=["History"])


@router.get("", response_model=list[schemas.HistoryEntryOut])
def get_history(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return (
        db.query(models.HistoryEntry)
        .filter(models.HistoryEntry.user_id == current_user.id)
        .order_by(models.HistoryEntry.created_at.desc())
        .limit(limit)
        .all()
    )
