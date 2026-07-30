from __future__ import annotations

import uvicorn


def main() -> None:
    uvicorn.run(
        "apps.property_operations_api.bootstrap:app",
        host="0.0.0.0",
        port=8000,
    )


if __name__ == "__main__":
    main()
