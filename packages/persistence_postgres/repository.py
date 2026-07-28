"""Composite PostgreSQL repository for the Phase 3 modular monolith."""

from ._common import LogicalRetryConflict, PersistenceConflict, StaleVersion
from .artifacts import ArtifactStore
from .queries import QueryStore
from .worker_store import WorkerStore


class DurableExecutionRepository(ArtifactStore, WorkerStore, QueryStore):
    pass


__all__ = [
    "DurableExecutionRepository",
    "LogicalRetryConflict",
    "PersistenceConflict",
    "StaleVersion",
]
