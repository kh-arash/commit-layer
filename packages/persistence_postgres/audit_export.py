"""Workspace-scoped audit export for incident response and offline retention."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from ._common import RepositoryBase
from .models import AuditEventRow, ReceiptRow


class AuditExportStore(RepositoryBase):
    def audit_export(self, workspace_id: str) -> dict[str, Any]:
        self._assert_workspace_context(workspace_id)
        with self._factory() as session:
            events = session.scalars(
                select(AuditEventRow)
                .where(AuditEventRow.workspace_id == workspace_id)
                .order_by(AuditEventRow.transaction_id, AuditEventRow.sequence)
            ).all()
            receipts = session.scalars(
                select(ReceiptRow)
                .where(ReceiptRow.workspace_id == workspace_id)
                .order_by(ReceiptRow.transaction_id)
            ).all()
            return {
                "workspace_id": workspace_id,
                "receipt_integrity": "sha256_hash_chain_unsigned",
                "events": [
                    {
                        "transaction_id": row.transaction_id,
                        "sequence": row.sequence,
                        "event_type": row.event_type,
                        "payload": row.payload_json,
                        "occurred_at": row.occurred_at.isoformat(),
                        "actor_id": row.actor_id,
                        "previous_hash": row.previous_hash,
                        "event_hash": row.event_hash,
                    }
                    for row in events
                ],
                "receipts": [
                    {
                        "transaction_id": row.transaction_id,
                        "canonical": row.canonical_json,
                        "root_event_hash": row.root_event_hash,
                        "digest": row.digest,
                        "issued_at": row.issued_at.isoformat(),
                        "signature": None,
                    }
                    for row in receipts
                ],
            }


__all__ = ["AuditExportStore"]
