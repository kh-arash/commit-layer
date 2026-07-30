"""Reject vertical leakage and enforce the Phase 5 public package graph."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERIC_ROOT = ROOT / "packages"
GENERIC_API_ROOT = ROOT / "apps" / "api"
PUBLIC_NAMESPACE_ROOT = ROOT / "src" / "commitlayer"
VERTICAL_PREFIXES = ("demo", "apps", "property_operations")
VERTICAL_ROOTS = {
    ROOT / "demo" / "property_operations": ("demo.it_operations",),
    ROOT / "demo" / "it_operations": ("demo.property_operations",),
}


def _imports(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
        found.extend((getattr(node, "lineno", 0), module) for module in modules)
    return found


def _forbidden_prefixes(path: Path) -> tuple[str, ...]:
    relative = path.relative_to(GENERIC_ROOT)
    package = relative.parts[0]
    common = VERTICAL_PREFIXES
    if package == "core":
        return common + (
            "packages.application",
            "packages.connector_sdk",
            "packages.persistence_postgres",
            "packages.sdk_python",
            "packages.adapter_langgraph",
        )
    if package == "application":
        return common + (
            "packages.persistence_postgres",
            "packages.sdk_python",
            "packages.adapter_langgraph",
        )
    if package == "connector_sdk":
        return common + (
            "packages.application",
            "packages.persistence_postgres",
            "packages.sdk_python",
            "packages.adapter_langgraph",
        )
    if package == "sdk_python":
        return common + (
            "packages.application",
            "packages.persistence_postgres",
            "packages.connector_sdk",
            "packages.adapter_langgraph",
        )
    if package == "adapter_langgraph":
        return common + (
            "packages.application",
            "packages.persistence_postgres",
            "packages.connector_sdk",
            "packages.core",
        )
    return common


def violations() -> list[str]:
    found: list[str] = []
    for path in GENERIC_ROOT.rglob("*.py"):
        forbidden = _forbidden_prefixes(path)
        for line, module in _imports(path):
            if module.startswith(forbidden):
                relative = path.relative_to(ROOT)
                found.append(f"{relative}:{line} imports forbidden {module}")
    guarded_roots = {
        GENERIC_API_ROOT: ("demo", "property_operations", "apps.property_operations_api"),
        PUBLIC_NAMESPACE_ROOT: VERTICAL_PREFIXES,
    }
    for guarded_root, forbidden in guarded_roots.items():
        for path in guarded_root.rglob("*.py"):
            for line, module in _imports(path):
                if module.startswith(forbidden):
                    relative = path.relative_to(ROOT)
                    found.append(f"{relative}:{line} imports forbidden {module}")
    for vertical_root, forbidden in VERTICAL_ROOTS.items():
        for path in vertical_root.rglob("*.py"):
            for line, module in _imports(path):
                if module.startswith(forbidden):
                    relative = path.relative_to(ROOT)
                    found.append(f"{relative}:{line} imports forbidden {module}")
    return found


def main() -> int:
    found = violations()
    if found:
        print("\n".join(found))
        return 1
    print("Architecture check passed: generic API and vertical boundaries are clean.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
