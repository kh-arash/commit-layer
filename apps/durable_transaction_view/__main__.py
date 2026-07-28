from __future__ import annotations

import os
from uuid import uuid4

from demo.property_operations.scenario.phase3_demo import render_phase3_report, run_phase3_demo
from packages.persistence_postgres import (
    DurableExecutionRepository,
    build_engine,
    build_session_factory,
)


def main() -> None:
    repository = DurableExecutionRepository(build_session_factory(build_engine()))
    workspace = os.environ.get("COMMITLAYER_DEMO_WORKSPACE", "workspace-phase3-demo")
    result = run_phase3_demo(
        repository,
        provider_url=os.environ.get("PROPERTY_PROVIDER_URL", "http://127.0.0.1:8011"),
        workspace_id=f"{workspace}:{uuid4().hex[:8]}",
    )
    print(render_phase3_report(result))


if __name__ == "__main__":
    main()
