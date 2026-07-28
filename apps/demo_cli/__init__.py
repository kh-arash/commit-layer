"""Read-only Phase 1 comparison CLI."""

from __future__ import annotations

import json

from demo.property_operations import run_comparison


def main() -> None:
    print(json.dumps(run_comparison(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
