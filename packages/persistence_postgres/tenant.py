"""Install the trusted application workspace into PostgreSQL transactions."""

from __future__ import annotations

from sqlalchemy import Connection, event
from sqlalchemy.orm import Session

from packages.application.identity_context import current_workspace, trusted_workspace


class WorkspaceSession(Session):
    """Session class that installs the trusted tenant setting transaction-locally."""


@event.listens_for(WorkspaceSession, "after_begin")
def _set_workspace_context(
    _session: WorkspaceSession,
    _transaction: object,
    connection: Connection,
) -> None:
    workspace_id = current_workspace()
    if workspace_id is not None and connection.dialect.name == "postgresql":
        connection.exec_driver_sql(
            "SELECT set_config('commitlayer.workspace_id', %s, true)",
            (workspace_id,),
        )


__all__ = ["WorkspaceSession", "current_workspace", "trusted_workspace"]
