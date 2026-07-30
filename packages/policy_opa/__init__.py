"""Small fail-closed AuthZEN-shaped adapter for an OPA REST decision endpoint."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


class PolicyAdapterError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class AuthZenRequest:
    subject: dict[str, Any]
    action: dict[str, Any]
    resource: dict[str, Any]
    context: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "subject": self.subject,
            "action": self.action,
            "resource": self.resource,
            "context": self.context,
        }


@dataclass(frozen=True, slots=True)
class AuthZenDecision:
    decision: bool
    context: dict[str, Any]


class OpaAuthZenAdapter:
    def __init__(
        self,
        endpoint: str,
        *,
        timeout_seconds: float = 2.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not endpoint.startswith(("http://", "https://")):
            raise ValueError("OPA endpoint must be a fixed HTTP(S) URL")
        self._endpoint = endpoint
        self._client = httpx.Client(timeout=timeout_seconds, transport=transport)

    def evaluate(self, request: AuthZenRequest) -> AuthZenDecision:
        try:
            response = self._client.post(self._endpoint, json={"input": request.as_dict()})
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise PolicyAdapterError("external policy decision failed closed") from error
        result = body.get("result") if isinstance(body, dict) else None
        if isinstance(result, bool):
            return AuthZenDecision(result, {})
        if not isinstance(result, dict) or not isinstance(result.get("decision"), bool):
            raise PolicyAdapterError("external policy decision is malformed")
        context = result.get("context", {})
        if not isinstance(context, dict):
            raise PolicyAdapterError("external policy context is malformed")
        return AuthZenDecision(result["decision"], context)


__all__ = [
    "AuthZenDecision",
    "AuthZenRequest",
    "OpaAuthZenAdapter",
    "PolicyAdapterError",
]
