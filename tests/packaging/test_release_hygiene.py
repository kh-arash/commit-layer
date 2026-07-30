from __future__ import annotations

import shutil
from pathlib import Path, PurePosixPath

import pytest

from scripts.validate_repository_hygiene import repository_hygiene_violations
from scripts.validate_wheel_contents import wheel_content_violations

ROOT = Path(__file__).resolve().parents[2]


def test_repository_hygiene_rejects_generated_and_local_secret_files() -> None:
    violations = repository_hygiene_violations(
        (
            PurePosixPath("packages/core/models.py"),
            PurePosixPath("packages/core/__pycache__/models.pyc"),
            PurePosixPath(".env.local"),
            PurePosixPath("dist/commit_layer.whl"),
        )
    )
    assert any("__pycache__" in item for item in violations)
    assert any(".env.local" in item for item in violations)
    assert any("dist" in item for item in violations)


def test_current_repository_has_no_hygiene_violation() -> None:
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("repository hygiene requires a Git checkout; container images exclude it")
    assert repository_hygiene_violations() == []


def test_wheel_content_allowlist_accepts_public_namespace_and_legacy_window() -> None:
    names = {
        "commitlayer/__init__.py",
        "commitlayer/connectors/__init__.py",
        "commitlayer/sdk/__init__.py",
        "commitlayer/py.typed",
        "packages/sdk_python/__init__.py",
        "packages/connector_sdk/__init__.py",
        "commit_layer-0.9.0.dist-info/METADATA",
    }
    assert wheel_content_violations(names) == []


def test_wheel_content_allowlist_rejects_apps_demos_tests_and_caches() -> None:
    names = {
        "apps/api/app.py",
        "demo/property_operations/connector.py",
        "tests/unit/test_intent.py",
        "commitlayer/__pycache__/__init__.pyc",
    }
    violations = wheel_content_violations(names)
    assert any("apps/" in item for item in violations)
    assert any("demo/" in item for item in violations)
    assert any("tests/" in item for item in violations)
    assert any("__pycache__" in item for item in violations)
