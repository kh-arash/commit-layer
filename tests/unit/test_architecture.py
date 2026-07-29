import ast
from pathlib import Path

from scripts.check_architecture import violations


def test_generic_packages_do_not_import_verticals() -> None:
    assert violations() == []


def test_core_defines_only_the_fifteen_entities_exercised_through_phase_five() -> None:
    model_path = Path("packages/core/models.py")
    tree = ast.parse(model_path.read_text(encoding="utf-8"))
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    assert classes == {
        "ExecutionAttempt",
        "ExternalEffect",
        "Intent",
        "Transaction",
        "PlanRevision",
        "Approval",
        "StateSnapshot",
        "Action",
        "ActionDependency",
        "PolicyFinding",
        "ChangeSet",
        "AuditEvent",
        "Compensation",
        "Verification",
        "Receipt",
    }


def test_property_connector_implementations_use_public_contracts() -> None:
    implementation_paths = (
        Path("demo/property_operations/network_adapter/client.py"),
        Path("demo/property_operations/compensators/reservation.py"),
        Path("demo/property_operations/verifiers/outcome.py"),
    )
    for path in implementation_paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
        }
        assert "packages.connector_sdk" in imports
        assert not any(module.startswith("packages.application") for module in imports)
