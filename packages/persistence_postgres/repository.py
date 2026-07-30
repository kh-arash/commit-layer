"""Composite PostgreSQL repository for the Phase 4 modular monolith."""

from ._common import LogicalRetryConflict, PersistenceConflict, StaleVersion
from .artifacts import ArtifactStore
from .audit_export import AuditExportStore
from .compensation_store import CompensationStore
from .queries import QueryStore
from .receipt_store import ReceiptStore
from .verification_store import VerificationStore
from .worker_store import WorkerStore


class DurableExecutionRepository(
    ArtifactStore,
    AuditExportStore,
    WorkerStore,
    CompensationStore,
    VerificationStore,
    ReceiptStore,
    QueryStore,
):
    pass


__all__ = [
    "DurableExecutionRepository",
    "LogicalRetryConflict",
    "PersistenceConflict",
    "StaleVersion",
]
