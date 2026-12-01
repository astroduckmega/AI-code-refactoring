"""
Pydantic schemas — the API's request/response contracts. Kept in one module
since the project is still small enough that split-per-domain would add more
navigation overhead than it saves; split into schemas/ package if it grows.
"""
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = ""


class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=20)
    password: str = Field(min_length=8)


# ---------- Upload ----------
class CodeFileOut(BaseModel):
    id: str
    filename: str
    language: str
    uploaded_at: datetime

    class Config:
        from_attributes = True


class CodeFileDetail(CodeFileOut):
    original_source: str


# ---------- Analysis ----------
class SmellIssueOut(BaseModel):
    id: str
    smell_type: str
    severity: str
    location: str
    message: str
    suggested_operation: str

    class Config:
        from_attributes = True


class AnalysisResultOut(BaseModel):
    id: str
    code_file_id: str
    ast_summary: dict[str, Any]
    dfg_summary: dict[str, Any]
    semantic_summary: dict[str, Any]
    smell_count: int
    smells: list[SmellIssueOut]
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- Refactor plan / result ----------
class RefactoringOperationOut(BaseModel):
    op_type: str
    target: str
    reason: str
    priority: int


class RefactorResultOut(BaseModel):
    id: str
    code_file_id: str
    plan: list[dict[str, Any]]
    refactored_code: str
    explanation: str
    generator_backend: str
    is_syntax_valid: bool
    tests_passed: bool
    validation_log: str
    created_at: datetime

    class Config:
        from_attributes = True


class RefactorRequest(BaseModel):
    generator_backend: Optional[str] = None  # override default from settings
    test_code: Optional[str] = None          # optional unit tests to validate against


class AsyncTaskResponse(BaseModel):
    task_id: str
    status: str
    message: str = "Task queued for processing."


class TaskStatusOut(BaseModel):
    task_id: str
    file_id: str
    status: str
    progress: int
    step: str
    result: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    created_at: str
    updated_at: str


class ModifyRequest(BaseModel):
    feature_description: str = Field(min_length=3, description="Plain-English description of the change to make.")
    base_source: Optional[str] = Field(
        default=None,
        description="If provided, modify this code instead of the file's originally-uploaded source "
                    "(e.g. code the user has manually edited, or a previous refactor's output).",
    )
    generator_backend: Optional[str] = None
    test_code: Optional[str] = None


# ---------- Metrics ----------
class MetricSnapshotOut(BaseModel):
    stage: str
    maintainability_index: float
    avg_cyclomatic_complexity: float
    lines_of_code: int
    halstead_volume: float
    halstead_difficulty: float
    halstead_effort: float
    coupling_estimate: float
    cohesion_estimate: float
    smell_count: int
    time_complexity: str = "O(1)"
    space_complexity: str = "O(1)"
    created_at: datetime

    class Config:
        from_attributes = True


class MetricComparisonOut(BaseModel):
    before: MetricSnapshotOut
    after: MetricSnapshotOut
    improvement: dict[str, float]  # percentage deltas per metric
    smell_reduction_percentage: float
    time_complexity_before: Optional[str] = "O(1)"
    time_complexity_after: Optional[str] = "O(1)"
    space_complexity_before: Optional[str] = "O(1)"
    space_complexity_after: Optional[str] = "O(1)"


# ---------- History ----------
class HistoryEntryOut(BaseModel):
    id: str
    code_file_id: str
    action: str
    detail: str
    created_at: datetime

    class Config:
        from_attributes = True
