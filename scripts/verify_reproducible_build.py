"""Build the wheel twice with a fixed epoch and compare its SHA-256 digest."""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path


def _build(output: Path) -> str:
    environment = os.environ.copy()
    environment["SOURCE_DATE_EPOCH"] = "1785369600"
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(output)],
        check=True,
        env=environment,
    )
    wheels = tuple(output.glob("*.whl"))
    if len(wheels) != 1:
        raise RuntimeError("release build must produce exactly one wheel")
    return hashlib.sha256(wheels[0].read_bytes()).hexdigest()


def main() -> None:
    Path("artifacts").mkdir(exist_ok=True)
    with (
        tempfile.TemporaryDirectory(prefix="build-a-", dir="artifacts") as first,
        tempfile.TemporaryDirectory(prefix="build-b-", dir="artifacts") as second,
    ):
        first_digest = _build(Path(first))
        second_digest = _build(Path(second))
    if first_digest != second_digest:
        raise RuntimeError(f"wheel is not reproducible: {first_digest} != {second_digest}")
    print(f"reproducible wheel sha256:{first_digest}")


if __name__ == "__main__":
    main()
