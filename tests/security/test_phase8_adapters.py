from __future__ import annotations

import httpx
import pytest

from packages.policy_opa import AuthZenRequest, OpaAuthZenAdapter, PolicyAdapterError
from packages.secrets import EnvironmentSecretManager, SecretReference


def test_secret_manager_is_allowlisted_required_and_repr_safe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_TEST_SECRET", "canary-do-not-serialize")
    manager = EnvironmentSecretManager(frozenset({"ALLOWED_TEST_SECRET"}))
    reference = SecretReference("ALLOWED_TEST_SECRET")
    assert manager.resolve(reference) == "canary-do-not-serialize"
    assert "canary-do-not-serialize" not in repr(reference)
    with pytest.raises(PermissionError):
        manager.resolve(SecretReference("OTHER_TEST_SECRET"))


def test_opa_authzen_adapter_maps_request_and_fails_closed() -> None:
    seen: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(__import__("json").loads(request.content))
        return httpx.Response(200, json={"result": {"decision": True, "context": {"id": "d1"}}})

    adapter = OpaAuthZenAdapter(
        "https://opa.example.test/v1/data/commitlayer/authzen",
        transport=httpx.MockTransport(handler),
    )
    request = AuthZenRequest(
        subject={"type": "user", "id": "manager-14"},
        action={"name": "commit"},
        resource={"type": "transaction", "id": "tx-1"},
        context={"workspace_id": "workspace-1"},
    )
    assert adapter.evaluate(request).decision is True
    assert seen == [{"input": request.as_dict()}]

    malformed = OpaAuthZenAdapter(
        "https://opa.example.test/v1/data/commitlayer/authzen",
        transport=httpx.MockTransport(lambda _request: httpx.Response(200, json={})),
    )
    with pytest.raises(PolicyAdapterError):
        malformed.evaluate(request)
