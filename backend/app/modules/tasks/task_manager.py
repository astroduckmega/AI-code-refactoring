"""
Asynchronous Task & Progress Manager.

Supports long-running AI refactoring jobs, background execution,
status polling, and real-time WebSocket progress streaming.
"""
from __future__ import annotations

import asyncio
import enum
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class TaskStatus(str, enum.Enum):
    PENDING = "PENDING"
    PARSING = "PARSING"
    SEMANTIC_ANALYSIS = "SEMANTIC_ANALYSIS"
    PLANNING = "PLANNING"
    GENERATING = "GENERATING"
    VALIDATING = "VALIDATING"
    REPAIRING = "REPAIRING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# Default progress percentages per pipeline stage
STAGE_PROGRESS: dict[str, int] = {
    TaskStatus.PENDING.value: 0,
    TaskStatus.PARSING.value: 15,
    TaskStatus.SEMANTIC_ANALYSIS.value: 30,
    TaskStatus.PLANNING.value: 45,
    TaskStatus.GENERATING.value: 65,
    TaskStatus.VALIDATING.value: 80,
    TaskStatus.REPAIRING.value: 88,
    TaskStatus.COMPLETED.value: 100,
    TaskStatus.FAILED.value: 100,
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AsyncTaskManager:
    """In-memory task state registry with WebSocket broadcast capability."""

    def __init__(self):
        self._tasks: dict[str, dict[str, Any]] = {}
        self._subscribers: dict[str, list[WebSocket]] = {}
        self._lock = asyncio.Lock()

    def create_task(self, file_id: str, user_id: str, task_type: str = "refactor") -> str:
        task_id = str(uuid.uuid4())
        self._tasks[task_id] = {
            "task_id": task_id,
            "file_id": file_id,
            "user_id": user_id,
            "task_type": task_type,
            "status": TaskStatus.PENDING.value,
            "progress": 0,
            "step": "Task queued for processing.",
            "result": None,
            "error": None,
            "created_at": _now(),
            "updated_at": _now(),
        }
        return task_id

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        return self._tasks.get(task_id)

    def update_task_sync(
        self,
        task_id: str,
        status: TaskStatus | str,
        step: str,
        progress: int | None = None,
        result: Any | None = None,
        error: str | None = None,
    ):
        """Thread-safe synchronous updater called by pipeline stages."""
        task = self._tasks.get(task_id)
        if not task:
            return

        status_val = status.value if isinstance(status, TaskStatus) else status
        task["status"] = status_val
        task["step"] = step
        task["progress"] = progress if progress is not None else STAGE_PROGRESS.get(status_val, task["progress"])
        task["updated_at"] = _now()
        if result is not None:
            task["result"] = result
        if error is not None:
            task["error"] = error

        # Broadcast to active WebSockets if an event loop is running
        try:
            loop = asyncio.get_running_loop()
            asyncio.run_coroutine_threadsafe(self._broadcast(task_id, task), loop)
        except RuntimeError:
            pass

    async def update_task(
        self,
        task_id: str,
        status: TaskStatus | str,
        step: str,
        progress: int | None = None,
        result: Any | None = None,
        error: str | None = None,
    ):
        task = self._tasks.get(task_id)
        if not task:
            return

        status_val = status.value if isinstance(status, TaskStatus) else status
        task["status"] = status_val
        task["step"] = step
        task["progress"] = progress if progress is not None else STAGE_PROGRESS.get(status_val, task["progress"])
        task["updated_at"] = _now()
        if result is not None:
            task["result"] = result
        if error is not None:
            task["error"] = error

        await self._broadcast(task_id, task)

    async def connect_websocket(self, task_id: str, websocket: WebSocket):
        await websocket.accept()
        if task_id not in self._subscribers:
            self._subscribers[task_id] = []
        self._subscribers[task_id].append(websocket)

        # Send immediate initial state
        task = self.get_task(task_id)
        if task:
            await websocket.send_json(task)

    def disconnect_websocket(self, task_id: str, websocket: WebSocket):
        if task_id in self._subscribers:
            if websocket in self._subscribers[task_id]:
                self._subscribers[task_id].remove(websocket)
            if not self._subscribers[task_id]:
                del self._subscribers[task_id]

    async def _broadcast(self, task_id: str, payload: dict[str, Any]):
        clients = list(self._subscribers.get(task_id, []))
        for client in clients:
            try:
                await client.send_json(payload)
            except Exception:
                self.disconnect_websocket(task_id, client)


task_manager = AsyncTaskManager()
