import ast
from pathlib import Path

from scripts.check_architecture import violations


def test_generic_packages_do_not_import_verticals() -> None:
    assert violations() == []


def test_core_defines_only_the_twelve_entities_exercised_through_phase_three() -> None:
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
    }
