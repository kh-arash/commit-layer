from __future__ import annotations

from packages.application.compensation import reverse_compensation_order
from packages.core import ActionDependency


def test_compensation_runs_in_reverse_dependency_order() -> None:
    dependencies = (
        ActionDependency("reserve", "work_order"),
        ActionDependency("allocate", "reserve"),
    )
    assert reverse_compensation_order(("work_order", "reserve", "allocate"), dependencies) == (
        "allocate",
        "reserve",
        "work_order",
    )


def test_compensation_order_preserves_dependencies_through_unselected_actions() -> None:
    dependencies = (
        ActionDependency("middle_not_compensable", "first_compensable"),
        ActionDependency("last_compensable", "middle_not_compensable"),
    )
    assert reverse_compensation_order(("first_compensable", "last_compensable"), dependencies) == (
        "last_compensable",
        "first_compensable",
    )


def test_compensation_order_rejects_cycles() -> None:
    dependencies = (
        ActionDependency("first", "second"),
        ActionDependency("second", "first"),
    )
    try:
        reverse_compensation_order(("first", "second"), dependencies)
    except ValueError as error:
        assert "cycle" in str(error)
    else:
        raise AssertionError("cyclic compensation graph must fail closed")
