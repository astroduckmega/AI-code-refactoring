r"""
ORM models. Relationships:

User 1---N CodeFile 1---N AnalysisResult 1---N SmellIssue
                     \---N RefactorResult
                     \---N MetricSnapshot (before/after, tagged by `stage`)
                     \---N HistoryEntry
"""
import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    full_name: Mapped[str] = mapped_column(String, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    files: Mapped[list["CodeFile"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    password_reset_tokens: Mapped[list["PasswordResetToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    user: Mapped["User"] = relationship(back_populates="password_reset_tokens")


class LanguageEnum(str, enum.Enum):
    python = "python"
    java = "java"
    cpp = "cpp"
    javascript = "javascript"
    typescript = "typescript"


class CodeFile(Base):
    __tablename__ = "code_files"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    language: Mapped[str] = mapped_column(String, nullable=False)
    storage_path: Mapped[str] = mapped_column(String, nullable=False)
    original_source: Mapped[str] = mapped_column(Text, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    owner: Mapped["User"] = relationship(back_populates="files")
    analyses: Mapped[list["AnalysisResult"]] = relationship(back_populates="code_file", cascade="all, delete-orphan")
    refactors: Mapped[list["RefactorResult"]] = relationship(back_populates="code_file", cascade="all, delete-orphan")
    metrics: Mapped[list["MetricSnapshot"]] = relationship(back_populates="code_file", cascade="all, delete-orphan")
    history_entries: Mapped[list["HistoryEntry"]] = relationship(cascade="all, delete-orphan")


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    code_file_id: Mapped[str] = mapped_column(ForeignKey("code_files.id"), nullable=False)
    ast_summary: Mapped[dict] = mapped_column(JSON, default=dict)   # functions, classes, node counts
    dfg_summary: Mapped[dict] = mapped_column(JSON, default=dict)   # def-use pairs, variable flow
    semantic_summary: Mapped[dict] = mapped_column(JSON, default=dict)  # GraphCodeBERT output, if enabled
    smell_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    code_file: Mapped["CodeFile"] = relationship(back_populates="analyses")
    smells: Mapped[list["SmellIssue"]] = relationship(back_populates="analysis", cascade="all, delete-orphan")


class SmellIssue(Base):
    __tablename__ = "smell_issues"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analysis_results.id"), nullable=False)
    smell_type: Mapped[str] = mapped_column(String, nullable=False)   # e.g. "long_method"
    severity: Mapped[str] = mapped_column(String, default="medium")   # low | medium | high
    location: Mapped[str] = mapped_column(String, default="")         # function/class name or line range
    message: Mapped[str] = mapped_column(Text, default="")
    suggested_operation: Mapped[str] = mapped_column(String, default="")  # links to planner op type

    analysis: Mapped["AnalysisResult"] = relationship(back_populates="smells")


class RefactorResult(Base):
    __tablename__ = "refactor_results"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    code_file_id: Mapped[str] = mapped_column(ForeignKey("code_files.id"), nullable=False)
    plan: Mapped[list] = mapped_column(JSON, default=list)          # ordered RefactoringOperation list
    refactored_code: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="")
    generator_backend: Mapped[str] = mapped_column(String, default="claude")  # "claude" | "codet5"
    is_syntax_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    tests_passed: Mapped[bool] = mapped_column(Boolean, default=False)
    validation_log: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    code_file: Mapped["CodeFile"] = relationship(back_populates="refactors")


class MetricSnapshot(Base):
    __tablename__ = "metric_snapshots"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    code_file_id: Mapped[str] = mapped_column(ForeignKey("code_files.id"), nullable=False)
    stage: Mapped[str] = mapped_column(String, nullable=False)  # "before" | "after"
    maintainability_index: Mapped[float] = mapped_column(Float, default=0.0)
    avg_cyclomatic_complexity: Mapped[float] = mapped_column(Float, default=0.0)
    lines_of_code: Mapped[int] = mapped_column(Integer, default=0)
    halstead_volume: Mapped[float] = mapped_column(Float, default=0.0)
    halstead_difficulty: Mapped[float] = mapped_column(Float, default=0.0)
    halstead_effort: Mapped[float] = mapped_column(Float, default=0.0)
    coupling_estimate: Mapped[float] = mapped_column(Float, default=0.0)
    cohesion_estimate: Mapped[float] = mapped_column(Float, default=0.0)
    smell_count: Mapped[int] = mapped_column(Integer, default=0)
    time_complexity: Mapped[str] = mapped_column(String, default="O(1)")
    space_complexity: Mapped[str] = mapped_column(String, default="O(1)")
    raw: Mapped[dict] = mapped_column(JSON, default=dict)  # full radon/lizard payload
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    code_file: Mapped["CodeFile"] = relationship(back_populates="metrics")


class HistoryEntry(Base):
    """Flat, query-friendly audit trail used to power the dashboard/history views."""
    __tablename__ = "history_entries"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    code_file_id: Mapped[str] = mapped_column(ForeignKey("code_files.id"), nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)  # "upload" | "analyze" | "refactor" | "report"
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
