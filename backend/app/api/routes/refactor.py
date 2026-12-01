import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.api.deps import get_current_user
from app.db import models
from app.db.session import SessionLocal, get_db
from app.modules.generation.factory import get_code_generator
from app.modules.metrics.metrics_service import metrics_service
from app.modules.parsing.tree_sitter_parser import code_parser
from app.modules.planner.refactoring_planner import refactoring_planner
from app.modules.semantic.graphcodebert_service import graphcodebert_service
from app.modules.smell_detection.detector import smell_detector
from app.modules.tasks.task_manager import TaskStatus, task_manager
from app.modules.validation.validator import validator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/refactor", tags=["Refactoring Planner & Code Generation"])


def execute_refactor_pipeline(
    code_file: models.CodeFile,
    payload: schemas.RefactorRequest,
    db: Session,
    user_id: str,
    task_id: str | None = None,
) -> models.RefactorResult:
    """
    Executes the end-to-end 8-stage refactoring pipeline:
      1. Tree-sitter Parser -> AST / DFG
      2. Metrics & Smell Detection (with GraphCodeBERT, LCOM4, Cognitive Complexity, Security)
      3. Refactoring Planner
      4. GraphCodeBERT Style Context Retrieval
      5. Code Generation (CodeT5+ / LLM)
      6. Multi-tier Validation (Syntax / Compilation / Tests)
      7. Automated Self-Healing Validation Loop (up to 2 retries)
      8. Quality Persistence
    """
    def notify(status: TaskStatus, step: str, progress: int | None = None):
        if task_id:
            task_manager.update_task_sync(task_id, status=status, step=step, progress=progress)

    # 1. Parse AST & DFG
    notify(TaskStatus.PARSING, f"Parsing {code_file.language} AST and DFG with Tree-sitter...", 15)
    parse_result = code_parser.parse(code_file.original_source, code_file.language)

    # 2. Compute complexity & detect smells
    notify(TaskStatus.SEMANTIC_ANALYSIS, "Analyzing complexity, GraphCodeBERT embeddings, and code smells...", 30)
    metrics = metrics_service.compute(code_file.original_source, code_file.language)
    complexity_by_fn = {
        row["name"]: row["complexity"] for row in metrics["raw"].get("per_function_complexity", [])
    }
    smells = smell_detector.detect(parse_result, complexity_by_fn)
    if not smells:
        if task_id:
            task_manager.update_task_sync(
                task_id, status=TaskStatus.FAILED, step="No smells detected.", error="No smells detected — nothing to refactor."
            )
        raise HTTPException(status_code=400, detail="No smells detected — nothing to refactor.")

    # 3. Refactoring Planner
    notify(TaskStatus.PLANNING, f"Prioritizing {len(smells)} refactoring operations...", 45)
    plan = refactoring_planner.plan(smells)
    plan_dicts = [op.to_dict() for op in plan]

    # 4. Context retrieval via GraphCodeBERT
    candidate_codes = [f.body for f in parse_result.functions if getattr(f, "body", "").strip()]
    raw_contexts = graphcodebert_service.find_context_functions(
        code_file.original_source[:500], candidate_codes, top_k=2
    )
    context_snippets = [c[:400] + ("..." if len(c) > 400 else "") for c in raw_contexts]

    # 5. Code Generation
    backend_name = payload.generator_backend or "configured"
    notify(TaskStatus.GENERATING, f"Generating refactored code via {backend_name} backend...", 65)
    try:
        generator = get_code_generator(payload.generator_backend)
        result = generator.generate(
            code_file.original_source, code_file.language, plan_dicts, context=context_snippets
        )
    except RuntimeError as exc:
        if task_id:
            task_manager.update_task_sync(task_id, status=TaskStatus.FAILED, step="Generation failed.", error=str(exc))
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # 6. Multi-tier validation
    notify(TaskStatus.VALIDATING, "Validating syntax, compilation, and test suite...", 80)
    validation = validator.validate(result.refactored_code, code_file.language, payload.test_code)
    current_code = result.refactored_code
    validation_log = validation.summary_log()

    # 7. Automated Self-Healing Validation Loop
    MAX_REPAIR_ATTEMPTS = 2
    repair_count = 0
    while validation.has_errors and repair_count < MAX_REPAIR_ATTEMPTS:
        repair_count += 1
        notify(
            TaskStatus.REPAIRING,
            f"Self-healing repair loop (attempt {repair_count}/{MAX_REPAIR_ATTEMPTS}): fixing validation errors...",
            85 + (repair_count * 5),
        )
        logger.info("Executing self-healing attempt %d for %s", repair_count, code_file.filename)
        try:
            repair_result = generator.repair(
                code=current_code,
                language=code_file.language,
                validation_errors=validation.error_messages(),
                plan=plan_dicts,
                context=context_snippets,
            )
            current_code = repair_result.refactored_code
            new_validation = validator.validate(current_code, code_file.language, payload.test_code)
            validation_log += f"\n\n--- [Self-Healing Repair Attempt {repair_count}] ---\n" + new_validation.summary_log()
            validation = new_validation
            if not validation.has_errors:
                validation_log += f"\n[Self-Healing] Successfully repaired code on attempt {repair_count}!"
                break
        except Exception as repair_exc:
            validation_log += f"\n[Self-Healing Attempt {repair_count} Failed]: {repair_exc}"
            logger.warning("Self-healing repair failed: %s", repair_exc)
            break

    # 8. Persistence
    refactor_result = models.RefactorResult(
        code_file_id=code_file.id,
        plan=plan_dicts,
        refactored_code=current_code,
        explanation=result.explanation + (
            f" (Self-healed after {repair_count} repair attempt(s))" if repair_count > 0 and not validation.has_errors else ""
        ),
        generator_backend=result.backend,
        is_syntax_valid=validation.is_syntax_valid,
        tests_passed=(validation.tests_passed == "passed"),
        validation_log=validation_log,
    )
    db.add(refactor_result)
    db.add(models.HistoryEntry(
        user_id=user_id, code_file_id=code_file.id, action="refactor",
        detail=f"Generated refactor via {result.backend}; syntax_valid={validation.is_syntax_valid}; repairs={repair_count}",
    ))
    db.commit()
    db.refresh(refactor_result)

    if task_id:
        task_manager.update_task_sync(
            task_id,
            status=TaskStatus.COMPLETED,
            step="Refactoring successfully generated and validated.",
            progress=100,
            result={
                "id": refactor_result.id,
                "is_syntax_valid": refactor_result.is_syntax_valid,
                "tests_passed": refactor_result.tests_passed,
                "generator_backend": refactor_result.generator_backend,
                "repair_attempts": repair_count,
            },
        )

    logger.info("Refactored %s via %s backend (repairs: %d)", code_file.filename, result.backend, repair_count)
    return refactor_result


def _run_background_refactor(file_id: str, payload_dict: dict, user_id: str, task_id: str):
    """Background worker for async execution."""
    db = SessionLocal()
    try:
        code_file = db.get(models.CodeFile, file_id)
        if not code_file:
            task_manager.update_task_sync(task_id, status=TaskStatus.FAILED, step="File not found.", error="File not found.")
            return
        payload = schemas.RefactorRequest(**payload_dict)
        execute_refactor_pipeline(code_file, payload, db, user_id, task_id=task_id)
    except Exception as exc:
        logger.exception("Async background refactor failed for task %s: %s", task_id, exc)
        task_manager.update_task_sync(task_id, status=TaskStatus.FAILED, step="Error in pipeline execution.", error=str(exc))
    finally:
        db.close()


@router.post("/{file_id}", response_model=schemas.RefactorResultOut, status_code=201)
def refactor_file(
    file_id: str,
    payload: schemas.RefactorRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Synchronous refactoring execution endpoint (fully backward-compatible)."""
    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    return execute_refactor_pipeline(code_file, payload, db, current_user.id)


@router.post("/async/{file_id}", response_model=schemas.AsyncTaskResponse, status_code=202)
def refactor_file_async(
    file_id: str,
    payload: schemas.RefactorRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Asynchronous refactoring endpoint: returns task_id immediately for live WebSocket/polling tracking."""
    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    task_id = task_manager.create_task(file_id=file_id, user_id=current_user.id, task_type="refactor")
    background_tasks.add_task(_run_background_refactor, file_id, payload.model_dump(), current_user.id, task_id)
    return schemas.AsyncTaskResponse(
        task_id=task_id,
        status="PENDING",
        message="Refactoring job initiated. Connect to WebSocket or poll /api/v1/tasks/{task_id} for progress.",
    )


@router.get("/{file_id}", response_model=list[schemas.RefactorResultOut])
def list_refactors(
    file_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    code_file = db.get(models.CodeFile, file_id)
    if not code_file or code_file.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")
    return (
        db.query(models.RefactorResult)
        .filter(models.RefactorResult.code_file_id == code_file.id)
        .order_by(models.RefactorResult.created_at.desc())
        .all()
    )
