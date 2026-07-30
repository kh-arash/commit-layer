from __future__ import annotations

from typing import Any, cast

import pytest
from sqlalchemy.orm import Session, sessionmaker

from packages.application.identity_context import current_workspace, trusted_workspace
from packages.persistence_postgres._common import PersistenceConflict, RepositoryBase


def test_trusted_workspace_is_nested_and_repository_rejects_mismatch() -> None:
    repository = RepositoryBase(cast(sessionmaker[Session], cast(Any, object())))
    assert current_workspace() is None
    with trusted_workspace("workspace-a"):
        assert current_workspace() == "workspace-a"
        repository._assert_workspace_context("workspace-a")
        with pytest.raises(PersistenceConflict, match="differs"):
            repository._assert_workspace_context("workspace-b")
    assert current_workspace() is None
