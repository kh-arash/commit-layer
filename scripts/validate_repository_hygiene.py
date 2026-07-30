"""Reject tracked local/generated files and vertical leakage before release."""

from __future__ import annotations

import subprocess
from pathlib import Path, PurePosixPath

from scripts.check_architecture import violations as architecture_violations

ROOT = Path(__file__).resolve().parents[1]
_FORBIDDEN_PARTS = {
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "artifacts",
    "build",
    "dist",
}
_FORBIDDEN_SUFFIXES = {
    ".backup",
    ".db",
    ".dump",
    ".log",
    ".pid",
    ".pyc",
    ".pyo",
    ".sqlite",
    ".sqlite3",
    ".whl",
}
_SECRET_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "id_rsa",
    "id_ed25519",
}


def tracked_paths() -> tuple[PurePosixPath, ...]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return tuple(PurePosixPath(raw.decode("utf-8")) for raw in result.stdout.split(b"\0") if raw)


def repository_hygiene_violations(
    paths: tuple[PurePosixPath, ...] | None = None,
) -> list[str]:
    found: list[str] = []
    for path in paths or tracked_paths():
        if _FORBIDDEN_PARTS.intersection(path.parts):
            found.append(f"tracked generated path: {path}")
        if path.suffix.lower() in _FORBIDDEN_SUFFIXES:
            found.append(f"tracked generated file: {path}")
        if path.name in _SECRET_NAMES or (
            path.name.startswith(".env.") and path.name != ".env.example"
        ):
            found.append(f"tracked local secret/configuration file: {path}")
        if path.parts[:2] == ("artifacts", "phase6") and path.parts[:3] != (
            "tests",
            "fixtures",
            "phase6",
        ):
            found.append(f"generated benchmark output is not an allowlisted fixture: {path}")
    found.extend(architecture_violations())
    return sorted(set(found))


def main() -> int:
    found = repository_hygiene_violations()
    if found:
        print("\n".join(found))
        return 1
    print("Repository hygiene check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
