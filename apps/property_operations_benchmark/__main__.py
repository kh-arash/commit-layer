from __future__ import annotations

import argparse
import os
from pathlib import Path

from demo.property_operations.scenarios import (
    render_developer_report,
    render_investor_report,
    run_phase6_benchmark,
    write_benchmark_artifacts,
)
from packages.persistence_postgres import (
    DurableExecutionRepository,
    build_engine,
    build_session_factory,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the complete Phase 6 Property Operations reference benchmark."
    )
    parser.add_argument(
        "--mode",
        choices=("investor", "developer", "both"),
        default="both",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/phase6"),
    )
    parser.add_argument(
        "--scenario",
        choices=(
            "all",
            "duplicate_work_order_dispatch",
            "stale_tenant_notification",
            "spending_partial_failure",
        ),
        default="all",
    )
    parser.add_argument("--run-id")
    args = parser.parse_args()

    repository = DurableExecutionRepository(build_session_factory(build_engine()))
    result = run_phase6_benchmark(
        repository,
        provider_url=os.environ.get("PROPERTY_PROVIDER_URL", "http://127.0.0.1:8011"),
        workspace_id=os.environ.get("COMMITLAYER_DEMO_WORKSPACE", "phase6-demo"),
        run_id=args.run_id,
    )
    paths = write_benchmark_artifacts(result, args.output)
    selected = None if args.scenario == "all" else args.scenario
    if args.mode in {"investor", "both"}:
        print(render_investor_report(result, scenario_id=selected))
    if args.mode == "both":
        print()
    if args.mode in {"developer", "both"}:
        print(render_developer_report(result, scenario_id=selected))
    print()
    print("Artifacts:")
    for path in paths:
        print(f"  {path}")


if __name__ == "__main__":
    main()
