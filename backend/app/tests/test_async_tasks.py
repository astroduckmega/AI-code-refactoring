import pytest
from app.modules.tasks.task_manager import TaskStatus, task_manager


def test_task_manager_lifecycle():
    task_id = task_manager.create_task(file_id="file-123", user_id="user-456", task_type="refactor")
    assert task_id is not None

    task = task_manager.get_task(task_id)
    assert task["file_id"] == "file-123"
    assert task["status"] == TaskStatus.PENDING.value
    assert task["progress"] == 0

    # Advance stage to PARSING
    task_manager.update_task_sync(task_id, status=TaskStatus.PARSING, step="Parsing Tree-sitter AST...")
    task = task_manager.get_task(task_id)
    assert task["status"] == TaskStatus.PARSING.value
    assert task["progress"] == 15

    # Advance stage to REPAIRING (Self-healing)
    task_manager.update_task_sync(task_id, status=TaskStatus.REPAIRING, step="Self-healing repair loop 1...")
    task = task_manager.get_task(task_id)
    assert task["status"] == TaskStatus.REPAIRING.value

    # Complete task with result payload
    task_manager.update_task_sync(
        task_id,
        status=TaskStatus.COMPLETED,
        step="Refactoring complete.",
        result={"refactored_lines": 42, "is_syntax_valid": True},
    )
    task = task_manager.get_task(task_id)
    assert task["status"] == TaskStatus.COMPLETED.value
    assert task["progress"] == 100
    assert task["result"]["is_syntax_valid"] is True
