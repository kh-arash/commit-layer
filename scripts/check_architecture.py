"""Reject vertical imports from generic CommitLayer packages."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERIC_ROOTS = (ROOT / "packages" / "core", ROOT / "packages" / "application")
FORBIDDEN_PREFIXES = ("demo", "apps", "property_operations")


def violations() -> list[str]:
    found: list[str] = []
    for generic_root in GENERIC_ROOTS:
        for path in generic_root.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                modules: list[str] = []
                if isinstance(node, ast.Import):
                    modules.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules.append(node.module)
                for module in modules:
                    if module.startswith(FORBIDDEN_PREFIXES):
                        relative = path.relative_to(ROOT)
                        line = getattr(node, "lineno", 0)
                        found.append(f"{relative}:{line} imports forbidden {module}")
    return found


def main() -> int:
    found = violations()
    if found:
        print("\n".join(found))
        return 1
    print("Architecture check passed: generic packages contain no vertical imports.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
