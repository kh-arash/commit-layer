"""Human-readable Phase 2 transaction preview."""

from demo.property_operations.scenario.phase2_demo import (
    render_phase2_report,
    run_phase2_demo,
)


def main() -> None:
    print(render_phase2_report(run_phase2_demo()))


__all__ = ["main"]
