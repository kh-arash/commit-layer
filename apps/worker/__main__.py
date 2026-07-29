from __future__ import annotations

import argparse
import logging
import os
import time
from datetime import UTC, datetime

from demo.property_operations.network_adapter import PropertyNetworkAdapter
from packages.application.execution import run_worker_once
from packages.persistence_postgres import (
    DurableExecutionRepository,
    build_engine,
    build_session_factory,
)

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--worker-id", default=os.environ.get("COMMITLAYER_WORKER_ID", "worker-1"))
    args = parser.parse_args()
    repository = DurableExecutionRepository(build_session_factory(build_engine()))
    adapter = PropertyNetworkAdapter(
        os.environ.get("PROPERTY_PROVIDER_URL", "http://127.0.0.1:8011")
    )
    while True:
        try:
            result = run_worker_once(
                repository,
                adapter,
                worker_id=args.worker_id,
                now=datetime.now(UTC),
            )
        except Exception:
            logger.exception("worker iteration failed", extra={"worker_id": args.worker_id})
            if args.once:
                raise
            time.sleep(0.2)
            continue
        if args.once:
            print(result)
            return
        if result.status == "idle":
            time.sleep(0.2)


if __name__ == "__main__":
    main()
