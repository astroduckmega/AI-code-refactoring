import logging

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from app import schemas
from app.modules.tasks.task_manager import task_manager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Async Tasks & WebSocket Streaming"])


@router.get("/tasks/{task_id}", response_model=schemas.TaskStatusOut)
def get_task_status(task_id: str):
    """Poll progress, status, and results of an ongoing refactoring or analysis task."""
    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.websocket("/ws/tasks/{task_id}")
async def websocket_task_progress(websocket: WebSocket, task_id: str):
    """
    WebSocket channel for live progress streaming.
    Pushes stage updates (PARSING -> SEMANTIC_ANALYSIS -> PLANNING -> GENERATING -> VALIDATING -> REPAIRING -> COMPLETED).
    """
    task = task_manager.get_task(task_id)
    if not task:
        await websocket.close(code=4004, reason="Task not found")
        return

    await task_manager.connect_websocket(task_id, websocket)
    try:
        while True:
            # Keep socket alive until client disconnects or task finishes
            _ = await websocket.receive_text()
    except WebSocketDisconnect:
        task_manager.disconnect_websocket(task_id, websocket)
    except Exception as exc:
        logger.debug("WebSocket error on task %s: %s", task_id, exc)
        task_manager.disconnect_websocket(task_id, websocket)
