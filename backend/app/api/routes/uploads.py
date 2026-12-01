import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import get_current_user
from app.core.config import settings
from app.db import models
from app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/files", tags=["File Upload"])


def _detect_language(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    language = settings.LANGUAGE_EXTENSIONS.get(ext)
    if not language:
        raise HTTPException(status_code=400, detail=f"Unsupported file extension: {ext}")
    return language


@router.post("/upload", response_model=schemas.CodeFileOut, status_code=201)
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    contents = await file.read()
    size_mb = len(contents) / (1024 * 1024)
    if size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise HTTPException(status_code=413, detail="File too large")

    language = _detect_language(file.filename)
    source_text = contents.decode("utf-8", errors="replace")

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4()}_{file.filename}"
    storage_path = upload_dir / stored_name
    storage_path.write_text(source_text, encoding="utf-8")

    code_file = models.CodeFile(
        owner_id=current_user.id,
        filename=file.filename,
        language=language,
        storage_path=str(storage_path),
        original_source=source_text,
    )
    db.add(code_file)
    db.flush()  # populate code_file.id before it's referenced below
    db.add(models.HistoryEntry(
        user_id=current_user.id, code_file_id=code_file.id, action="upload",
        detail=f"Uploaded {file.filename} ({language})",
    ))
    db.commit()
    db.refresh(code_file)

    logger.info("User %s uploaded %s (%s)", current_user.email, file.filename, language)
    return code_file


@router.get("", response_model=list[schemas.CodeFileOut])
def list_files(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return (
        db.query(models.CodeFile)
        .filter(models.CodeFile.owner_id == current_user.id)
        .order_by(models.CodeFile.uploaded_at.desc())
        .all()
    )


@router.get("/{file_id}", response_model=schemas.CodeFileDetail)
def get_file(file_id: str, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")
    return code_file


@router.delete("/{file_id}", status_code=204)
def delete_file(
    file_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    if code_file.storage_path:
        p = Path(code_file.storage_path)
        try:
            if p.exists() and p.is_file():
                p.unlink()
        except Exception as e:
            logger.warning("Could not delete physical file %s: %s", code_file.storage_path, e)

    db.query(models.HistoryEntry).filter(models.HistoryEntry.code_file_id == file_id).delete(synchronize_session=False)
    db.delete(code_file)
    db.commit()

    logger.info("User %s deleted file %s (%s)", current_user.email, code_file.filename, file_id)
    return Response(status_code=204)
