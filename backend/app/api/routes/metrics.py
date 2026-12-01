import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import get_current_user
from app.db import models
from app.db.session import get_db
from app.modules.metrics.metrics_service import metrics_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/metrics", tags=["Quality Metrics"])


@router.get("/compare/{file_id}", response_model=schemas.MetricComparisonOut)
def compare_metrics(file_id: str, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    latest_analysis = (
        db.query(models.AnalysisResult)
        .filter(models.AnalysisResult.code_file_id == file_id)
        .order_by(models.AnalysisResult.created_at.desc())
        .first()
    )
    latest_refactor = (
        db.query(models.RefactorResult)
        .filter(models.RefactorResult.code_file_id == file_id)
        .order_by(models.RefactorResult.created_at.desc())
        .first()
    )
    if not latest_refactor:
        raise HTTPException(status_code=400, detail="No refactor result yet — run /refactor first.")

    before = metrics_service.compute(code_file.original_source, code_file.language)
    after = metrics_service.compute(latest_refactor.refactored_code, code_file.language)

    before_smell_count = latest_analysis.smell_count if latest_analysis else 0
    # Recompute "after" smell count by re-running detection on the refactored code
    from app.modules.parsing.tree_sitter_parser import code_parser
    from app.modules.smell_detection.detector import smell_detector

    after_parse = code_parser.parse(latest_refactor.refactored_code, code_file.language)
    after_smells = smell_detector.detect(after_parse)

    comparison = metrics_service.compare(before, after, before_smell_count, len(after_smells))

    before_snapshot = models.MetricSnapshot(code_file_id=file_id, stage="before", **{
        k: v for k, v in before.items() if k != "raw"
    }, smell_count=before_smell_count, raw=before["raw"])
    after_snapshot = models.MetricSnapshot(code_file_id=file_id, stage="after", **{
        k: v for k, v in after.items() if k != "raw"
    }, smell_count=len(after_smells), raw=after["raw"])
    db.add_all([before_snapshot, after_snapshot])
    db.commit()
    db.refresh(before_snapshot)
    db.refresh(after_snapshot)

    return schemas.MetricComparisonOut(
        before=before_snapshot,
        after=after_snapshot,
        improvement=comparison["improvement"],
        smell_reduction_percentage=comparison["smell_reduction_percentage"],
        time_complexity_before=comparison["time_complexity_before"],
        time_complexity_after=comparison["time_complexity_after"],
        space_complexity_before=comparison["space_complexity_before"],
        space_complexity_after=comparison["space_complexity_after"],
    )
