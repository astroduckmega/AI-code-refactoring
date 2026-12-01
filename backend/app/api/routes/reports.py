import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db import models
from app.db.session import get_db
from app.modules.metrics.metrics_service import metrics_service
from app.modules.parsing.tree_sitter_parser import code_parser
from app.modules.reports.report_generator import generate_pdf_report
from app.modules.smell_detection.detector import smell_detector

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["Report Generation"])

oauth2_optional_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


@router.get("/{file_id}/pdf")
def download_pdf_report(
    file_id: str,
    token: str | None = Query(None),
    header_token: str | None = Depends(oauth2_optional_scheme),
    db: Session = Depends(get_db),
):
    raw_token = header_token or token
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = decode_access_token(raw_token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    current_user = db.get(models.User, user_id)
    if current_user is None or not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    latest_refactor = (
        db.query(models.RefactorResult)
        .filter(models.RefactorResult.code_file_id == file_id)
        .order_by(models.RefactorResult.created_at.desc())
        .first()
    )
    if not latest_refactor:
        raise HTTPException(status_code=400, detail="No refactor result yet — run /refactor first.")

    parse_result = code_parser.parse(code_file.original_source, code_file.language)
    smells = smell_detector.detect(parse_result)

    before = metrics_service.compute(code_file.original_source, code_file.language)
    after = metrics_service.compute(latest_refactor.refactored_code, code_file.language)
    after_parse = code_parser.parse(latest_refactor.refactored_code, code_file.language)
    after_smells = smell_detector.detect(after_parse)
    comparison = metrics_service.compare(before, after, len(smells), len(after_smells))

    pdf_bytes = generate_pdf_report(
        filename=code_file.filename,
        language=code_file.language,
        smells=[s.to_dict() for s in smells],
        plan=latest_refactor.plan,
        before_metrics=before,
        after_metrics=after,
        smell_reduction_percentage=comparison["smell_reduction_percentage"],
        explanation=latest_refactor.explanation,
    )

    db.add(models.HistoryEntry(
        user_id=current_user.id, code_file_id=file_id, action="report",
        detail="Generated PDF report.",
    ))
    db.commit()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={code_file.filename}_report.pdf"},
    )
