"""
Modify Code Module.

Distinct from /refactor (which is driven entirely by the automatically
detected smell list): this endpoint lets the user describe, in plain
English, a change they want made — add a feature, tweak behavior, adjust an
interface — and applies it via the same pluggable CodeGenerator used for
refactoring. It also accepts `base_source` so it can be chained: modify the
original upload, a prior refactor's output, or code the user hand-edited in
the browser.

Manual (no-AI) edits are handled separately by re-using the existing
/files/upload endpoint on the frontend — saving an edited buffer as a new
CodeFile is simpler and more auditable than mutating an existing one in
place, and it means every version of the code, human- or AI-modified,
flows through the exact same analyze/refactor/metrics pipeline.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import get_current_user
from app.db import models
from app.db.session import get_db
from app.modules.generation.factory import get_code_generator
from app.modules.validation.validator import validator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/modify", tags=["Modify Code"])


@router.post("/{file_id}", response_model=schemas.RefactorResultOut, status_code=201)
def modify_file(
    file_id: str,
    payload: schemas.ModifyRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    source = payload.base_source if payload.base_source is not None else code_file.original_source

    # A single-operation "plan" describing the requested change — the
    # generator interface doesn't distinguish smell-driven refactors from
    # user-requested modifications, so no generator code needs to change.
    plan = [{
        "op_type": "add_feature",
        "target": "entire file",
        "reason": payload.feature_description,
        "priority": 0,
    }]

    try:
        generator = get_code_generator(payload.generator_backend)
        result = generator.generate(source, code_file.language, plan)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    validation = validator.validate(result.refactored_code, code_file.language, payload.test_code)

    modify_result = models.RefactorResult(
        code_file_id=code_file.id,
        plan=plan,
        refactored_code=result.refactored_code,
        explanation=result.explanation,
        generator_backend=result.backend,
        is_syntax_valid=validation.is_syntax_valid,
        tests_passed=(validation.tests_passed == "passed"),
        validation_log=validation.summary_log(),
    )
    db.add(modify_result)
    db.add(models.HistoryEntry(
        user_id=current_user.id, code_file_id=code_file.id, action="refactor",
        detail=f"Applied modification via {result.backend}: {payload.feature_description[:80]}",
    ))
    db.commit()
    db.refresh(modify_result)

    logger.info("Modified %s via %s backend: %s", code_file.filename, result.backend, payload.feature_description[:80])
    return modify_result
