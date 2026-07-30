"""Fail a release when mandatory Phase 8 hardening invariants disappear."""

from __future__ import annotations

from pathlib import Path


def _require(path: str, needles: tuple[str, ...]) -> None:
    text = Path(path).read_text(encoding="utf-8")
    missing = [needle for needle in needles if needle not in text]
    if missing:
        raise RuntimeError(f"{path} is missing security controls: {missing}")


def main() -> None:
    _require(
        "packages/persistence_postgres/migrations/versions/7b6f2e8a91c4_phase_8_tenant_security.py",
        ("FORCE ROW LEVEL SECURITY", "NOBYPASSRLS", "current_setting"),
    )
    _require(
        "deploy/self-hosted/compose.yaml",
        ("COMMITLAYER_AUTH_MODE: oidc", "commitlayer_runtime_user", "${"),
    )
    _require(
        "packages/auth_oidc/validator.py",
        ("verify_signature", "verify_exp", "verify_iss", "verify_aud"),
    )
    _require(
        "packages/auth_oidc/configuration.py",
        ("allowed only in development", "OIDC mode requires complete"),
    )
    _require(
        "packages/secrets/callbacks.py",
        ("CallbackSecretScope", "hmac.compare_digest", "stale callback"),
    )
    private_key_markers = (
        "BEGIN RSA " + "PRIVATE KEY",
        "BEGIN OPENSSH " + "PRIVATE KEY",
    )
    ignored = {".git", ".venv", ".uv-cache", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
    for path in Path(".").rglob("*"):
        if not path.is_file() or ignored.intersection(path.parts):
            continue
        if path.suffix not in {".py", ".md", ".yaml", ".yml", ".toml", ".json"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(marker in text for marker in private_key_markers):
            raise RuntimeError(f"private key material found: {path}")
    print("Phase 8 static security gate passed")


if __name__ == "__main__":
    main()
