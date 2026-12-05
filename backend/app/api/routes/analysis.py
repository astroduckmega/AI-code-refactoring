import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import get_current_user
from app.db import models
from app.db.session import get_db
from app.modules.metrics.metrics_service import metrics_service
from app.modules.parsing.tree_sitter_parser import code_parser
from app.modules.semantic.graphcodebert_service import graphcodebert_service
from app.modules.smell_detection.detector import smell_detector

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analysis", tags=["Semantic Analysis & Smell Detection"])


def _get_owned_file(file_id: str, db: Session, user: models.User) -> models.CodeFile:
    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != user.id:
        raise HTTPException(status_code=404, detail="File not found")
    return code_file


@router.post("/{file_id}", response_model=schemas.AnalysisResultOut, status_code=201)
def analyze_file(
    file_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    code_file = _get_owned_file(file_id, db, current_user)

    # 1. Parse -> AST + simplified DFG (Tree-sitter)
    parse_result = code_parser.parse(code_file.original_source, code_file.language)

    # 2. Complexity per function (feeds the smell detector's threshold checks)
    metrics = metrics_service.compute(code_file.original_source, code_file.language)
    complexity_by_fn = {
        row["name"]: row["complexity"] for row in metrics["raw"].get("per_function_complexity", [])
    }

    # 3. Smell detection
    smells = smell_detector.detect(parse_result, complexity_by_fn)

    # 4. Semantic layer (GraphCodeBERT)
    semantic_summary = {"enabled": graphcodebert_service.enabled}
    if graphcodebert_service.enabled and len(parse_result.functions) > 1:
        try:
            bodies = [f.body for f in parse_result.functions if getattr(f, "body", "").strip()]
            if bodies:
                embeds = graphcodebert_service.embed(bodies)
                dups = graphcodebert_service.detect_semantic_duplicates(parse_result.functions)
                dim = int(embeds.shape[1]) if hasattr(embeds, "shape") else (len(embeds[0]) if embeds else 0)
                semantic_summary.update({
                    "model": "microsoft/graphcodebert-base",
                    "functions_embedded": [f.name for f in parse_result.functions if getattr(f, "body", "").strip()],
                    "embedding_dimension": dim,
                    "semantic_duplicates_detected": len(dups),
                    "note": "Dense semantic representations computed for duplicate detection and style retrieval.",
                })
        except Exception as exc:  # pragma: no cover
            logger.warning("GraphCodeBERT analysis failed: %s", exc)
            semantic_summary["error"] = str(exc)

    analysis = models.AnalysisResult(
        code_file_id=code_file.id,
        ast_summary=parse_result.to_ast_summary(),
        dfg_summary=parse_result.to_dfg_summary(),
        semantic_summary=semantic_summary,
        smell_count=len(smells),
    )
    db.add(analysis)
    db.flush()

    for s in smells:
        db.add(models.SmellIssue(analysis_id=analysis.id, **s.to_dict()))

    db.add(models.HistoryEntry(
        user_id=current_user.id, code_file_id=code_file.id, action="analyze",
        detail=f"Detected {len(smells)} smell(s).",
    ))
    db.commit()
    db.refresh(analysis)

    logger.info("Analyzed file %s: %d smells found", code_file.filename, len(smells))
    return analysis


@router.get("/{file_id}", response_model=list[schemas.AnalysisResultOut])
def list_analyses(file_id: str, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    code_file = _get_owned_file(file_id, db, current_user)
    return (
        db.query(models.AnalysisResult)
        .filter(models.AnalysisResult.code_file_id == code_file.id)
        .order_by(models.AnalysisResult.created_at.desc())
        .all()
    )
