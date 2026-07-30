from __future__ import annotations

import os

from demo.it_operations import render_phase7_report, run_phase7_scenarios
from packages.persistence_postgres import (
    DurableExecutionRepository,
    build_engine,
    build_session_factory,
)


def main() -> None:
    repository = DurableExecutionRepository(build_session_factory(build_engine()))
    result = run_phase7_scenarios(
        repository,
        workspace_id=os.environ.get("COMMITLAYER_DEMO_WORKSPACE", "phase7-demo"),
    )
    print(render_phase7_report(result))


if __name__ == "__main__":
    main()
