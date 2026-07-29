from __future__ import annotations

import os

from demo.property_operations.scenario.phase4_demo import render_phase4_report, run_phase4_demo
from packages.persistence_postgres import (
    DurableExecutionRepository,
    build_engine,
    build_session_factory,
)


def main() -> None:
    repository = DurableExecutionRepository(build_session_factory(build_engine()))
    result = run_phase4_demo(
        repository,
        provider_url=os.environ.get("PROPERTY_PROVIDER_URL", "http://127.0.0.1:8011"),
        workspace_id=os.environ.get("COMMITLAYER_DEMO_WORKSPACE", "phase4-demo"),
    )
    print(render_phase4_report(result))


if __name__ == "__main__":
    main()
