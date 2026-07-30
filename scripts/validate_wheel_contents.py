"""Validate the public wheel allowlist and reject repository/runtime debris."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
_EXPECTED = {
    "commitlayer/__init__.py",
    "commitlayer/connectors/__init__.py",
    "commitlayer/sdk/__init__.py",
    "commitlayer/py.typed",
    "packages/sdk_python/__init__.py",
    "packages/connector_sdk/__init__.py",
}
_FORBIDDEN_TOP_LEVEL = {
    ".github",
    ".venv",
    "apps",
    "artifacts",
    "build",
    "demo",
    "dist",
    "docs",
    "examples",
    "scripts",
    "tests",
}
_FORBIDDEN_PARTS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
_FORBIDDEN_SUFFIXES = {
    ".backup",
    ".db",
    ".dump",
    ".log",
    ".pyc",
    ".pyo",
    ".sqlite",
    ".sqlite3",
}


def wheel_content_violations(names: set[str]) -> list[str]:
    found: list[str] = []
    missing = sorted(_EXPECTED - names)
    found.extend(f"wheel is missing expected public path: {name}" for name in missing)
    for raw_name in sorted(names):
        path = PurePosixPath(raw_name)
        if not path.parts:
            continue
        if path.parts[0] in _FORBIDDEN_TOP_LEVEL:
            found.append(f"wheel contains forbidden top-level path: {raw_name}")
        if _FORBIDDEN_PARTS.intersection(path.parts):
            found.append(f"wheel contains cache path: {raw_name}")
        if path.suffix.lower() in _FORBIDDEN_SUFFIXES:
            found.append(f"wheel contains generated/local file: {raw_name}")
        if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
            found.append(f"wheel contains local configuration: {raw_name}")
    return found


def validate_wheel(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        return wheel_content_violations(set(archive.namelist()))


def _default_wheel() -> Path:
    candidates = list((ROOT / "dist").glob("commit_layer-*.whl"))
    if not candidates:
        raise FileNotFoundError("build a wheel before validating its contents")
    return max(candidates, key=lambda path: path.stat().st_mtime_ns)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wheel", type=Path)
    args = parser.parse_args()
    wheel = args.wheel or _default_wheel()
    found = validate_wheel(wheel)
    if found:
        print("\n".join(found))
        return 1
    print(f"Wheel content check passed: {wheel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
