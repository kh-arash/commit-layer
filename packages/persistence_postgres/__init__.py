"""PostgreSQL persistence used by the approved Phase 4 execution slice."""

from .database import build_engine, build_session_factory, database_url
from .models import Base
from .repository import (
    DurableExecutionRepository,
    LogicalRetryConflict,
    PersistenceConflict,
    StaleVersion,
)
from .tenant import current_workspace, trusted_workspace

__all__ = [
    "Base",
    "DurableExecutionRepository",
    "LogicalRetryConflict",
    "PersistenceConflict",
    "StaleVersion",
    "build_engine",
    "build_session_factory",
    "database_url",
    "current_workspace",
    "trusted_workspace",
]
