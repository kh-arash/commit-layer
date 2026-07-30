"""Small asynchronous REST client for the stable Phase 5 API surface."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, cast

import httpx

from .models import CommitLayerApiError, TransactionView


class CommitLayerClient:
    def __init__(
        self,
        base_url: str,
        *,
        workspace_id: str | None = None,
        actor_id: str | None = None,
        access_token: str | None = None,
        actor_role: str | None = None,
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        header_identity = bool(workspace_id and actor_id)
        if bool(access_token) == header_identity:
            raise ValueError("provide an OIDC access token or development workspace/actor headers")
        self.workspace_id = workspace_id
        self.actor_id = actor_id
        self.actor_role = actor_role
        self._access_token = access_token
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout_seconds,
            transport=transport,
        )
        self.transactions = TransactionsResource(self)

    async def __aenter__(self) -> CommitLayerClient:
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        idempotency_key: str | None = None,
        expected_version: int | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> Any:
        headers: dict[str, str] = {}
        if self._access_token is not None:
            headers["Authorization"] = f"Bearer {self._access_token}"
        else:
            assert self.workspace_id is not None and self.actor_id is not None
            headers["X-Workspace-ID"] = self.workspace_id
            headers["X-Actor-ID"] = self.actor_id
            if self.actor_role is not None:
                headers["X-Actor-Role"] = self.actor_role
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        if expected_version is not None:
            headers["If-Match"] = str(expected_version)
        response = await self._http.request(method, path, headers=headers, json=body)
        if response.is_error:
            try:
                detail = str(response.json().get("detail", response.text))
            except (TypeError, ValueError):
                detail = response.text
            raise CommitLayerApiError(response.status_code, detail)
        if response.status_code == 204:
            return None
        return response.json()


class TransactionsResource:
    def __init__(self, client: CommitLayerClient) -> None:
        self._client = client

    async def create(
        self,
        *,
        transaction_id: str,
        client_request_id: str,
        plan: Mapping[str, Any],
    ) -> TransactionHandle:
        raw = await self._client._request(
            "POST",
            "/v1/transactions",
            idempotency_key=client_request_id,
            body={
                "transaction_id": transaction_id,
                "client_request_id": client_request_id,
                "plan": dict(plan),
            },
        )
        return TransactionHandle(self._client, TransactionView(raw))

    async def get(self, transaction_id: str) -> TransactionHandle:
        raw = await self._client._request("GET", f"/v1/transactions/{transaction_id}")
        return TransactionHandle(self._client, TransactionView(raw))


class TransactionHandle:
    def __init__(self, client: CommitLayerClient, view: TransactionView) -> None:
        self._client = client
        self.view = view

    async def refresh(self) -> TransactionHandle:
        raw = await self._client._request("GET", f"/v1/transactions/{self.view.transaction_id}")
        return TransactionHandle(self._client, TransactionView(raw))

    async def change_set(self) -> Mapping[str, Any]:
        return cast(
            Mapping[str, Any],
            await self._client._request(
                "GET", f"/v1/transactions/{self.view.transaction_id}/change-set"
            ),
        )

    async def timeline(self) -> Sequence[Mapping[str, Any]]:
        return cast(
            Sequence[Mapping[str, Any]],
            await self._client._request(
                "GET", f"/v1/transactions/{self.view.transaction_id}/timeline"
            ),
        )

    async def approve(
        self,
        *,
        nonce: str,
        reason: str,
        ttl_seconds: int = 600,
    ) -> TransactionHandle:
        if self._client.actor_role is None:
            raise ValueError("approver client requires trusted actor_role context")
        raw = await self._client._request(
            "POST",
            f"/v1/transactions/{self.view.transaction_id}/approvals",
            idempotency_key=nonce,
            expected_version=self.view.version,
            body={"nonce": nonce, "reason": reason, "ttl_seconds": ttl_seconds},
        )
        return TransactionHandle(self._client, TransactionView(raw))

    async def commit(self, *, idempotency_key: str) -> TransactionHandle:
        raw = await self._client._request(
            "POST",
            f"/v1/transactions/{self.view.transaction_id}/commit",
            idempotency_key=idempotency_key,
            expected_version=self.view.version,
            body={"expected_plan_digest": self.view.plan_digest},
        )
        return TransactionHandle(self._client, TransactionView(raw))

    async def compensate(self, *, idempotency_key: str, reason: str) -> TransactionHandle:
        raw = await self._client._request(
            "POST",
            f"/v1/transactions/{self.view.transaction_id}/compensations",
            idempotency_key=idempotency_key,
            expected_version=self.view.version,
            body={"reason": reason},
        )
        return TransactionHandle(self._client, TransactionView(raw))

    async def verify(
        self,
        *,
        idempotency_key: str,
        mode: str = "normal",
    ) -> TransactionHandle:
        raw = await self._client._request(
            "POST",
            f"/v1/transactions/{self.view.transaction_id}/verifications",
            idempotency_key=idempotency_key,
            expected_version=self.view.version,
            body={"mode": mode},
        )
        return TransactionHandle(self._client, TransactionView(raw))

    async def receipt(self) -> Mapping[str, Any]:
        return cast(
            Mapping[str, Any],
            await self._client._request(
                "GET", f"/v1/transactions/{self.view.transaction_id}/receipt"
            ),
        )


__all__ = ["CommitLayerClient", "TransactionHandle", "TransactionsResource"]
