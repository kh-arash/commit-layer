"""Networked Property Operations provider with deterministic Phase 3 faults."""

from __future__ import annotations

import os
import threading
import time
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict


class WorkOrderUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    incident_key: str


class DispatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_key: str
    vendor_id: str
    estimated_cost: int
    fault: str | None = None


class ProviderState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with getattr(self, "_lock", threading.Lock()):
            self.work_orders: dict[str, dict[str, Any]] = {
                "WO-41": {
                    "work_order_id": "WO-41",
                    "incident_key": "leak:P-104:4B",
                    "category": "plumbing",
                    "status": "active",
                    "version": 1,
                }
            }
            self.dispatches: dict[str, dict[str, Any]] = {}
            self.effects_by_key: dict[str, dict[str, Any]] = {}
            self.unknown_keys: set[str] = set()
            self.timeout_before_keys: set[str] = set()

    def update_work_order(
        self, work_order_id: str, request: WorkOrderUpdate, key: str
    ) -> dict[str, Any]:
        with self._lock:
            existing = self.effects_by_key.get(key)
            if existing is not None:
                return dict(existing)
            work_order = self.work_orders.get(work_order_id)
            if work_order is None:
                raise KeyError(work_order_id)
            work_order["category"] = request.category
            work_order["version"] = int(work_order["version"]) + 1
            effect = {
                "external_id": work_order_id,
                "effect_type": "work_order_updated",
                "observed_version": str(work_order["version"]),
                "data": dict(work_order),
            }
            self.effects_by_key[key] = effect
            return dict(effect)

    def dispatch(self, request: DispatchRequest, key: str) -> dict[str, Any] | None:
        if request.fault == "timeout_before_effect_always":
            _fault_delay()
            return None
        if request.fault == "timeout_before_effect":
            with self._lock:
                first_timeout = key not in self.timeout_before_keys
                self.timeout_before_keys.add(key)
            if first_timeout:
                _fault_delay()
                return None
        if request.fault == "unknown_after_timeout":
            with self._lock:
                self.unknown_keys.add(key)
            _fault_delay()
        with self._lock:
            existing = self.effects_by_key.get(key)
            if existing is not None:
                return dict(existing)
            dispatch_id = f"D-{len(self.dispatches) + 1}"
            dispatch = {
                "dispatch_id": dispatch_id,
                "incident_key": request.incident_key,
                "work_order_id": "WO-41",
                "vendor_id": request.vendor_id,
                "estimated_cost": request.estimated_cost,
                "qualified": request.vendor_id == "V-PLUMB-1",
                "version": 1,
            }
            self.dispatches[dispatch_id] = dispatch
            effect = {
                "external_id": dispatch_id,
                "effect_type": "vendor_dispatched",
                "observed_version": "1",
                "data": dict(dispatch),
            }
            self.effects_by_key[key] = effect
        if request.fault == "timeout_after_success":
            _fault_delay()
        return effect

    def lookup(self, key: str) -> dict[str, Any] | None:
        with self._lock:
            if key in self.unknown_keys:
                raise RuntimeError("provider lookup unavailable for injected unknown outcome")
            effect = self.effects_by_key.get(key)
            return None if effect is None else dict(effect)

    def view(self) -> dict[str, Any]:
        with self._lock:
            return {
                "work_orders": list(self.work_orders.values()),
                "dispatches": list(self.dispatches.values()),
                "effect_count": len(self.effects_by_key),
            }


def _fault_delay() -> None:
    time.sleep(float(os.environ.get("PROPERTY_FAULT_DELAY_SECONDS", "0.25")))


state = ProviderState()
app = FastAPI(title="Property Operations Phase 3 provider", version="0.3.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/reset")
def reset() -> dict[str, bool]:
    state.reset()
    return {"reset": True}


@app.get("/state")
def read_state() -> dict[str, Any]:
    return state.view()


@app.delete("/work-orders/{work_order_id}")
def delete_work_order(work_order_id: str) -> dict[str, bool]:
    with state._lock:
        removed = state.work_orders.pop(work_order_id, None) is not None
    return {"removed": removed}


@app.put("/work-orders/{work_order_id}")
def update_work_order(
    work_order_id: str,
    request: WorkOrderUpdate,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, Any]:
    try:
        return state.update_work_order(work_order_id, request, idempotency_key)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="work order not found") from error


@app.post("/dispatches")
def create_dispatch(
    request: DispatchRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, Any]:
    effect = state.dispatch(request, idempotency_key)
    if effect is None:
        raise HTTPException(status_code=503, detail="injected timeout before effect")
    return effect


@app.get("/effects/lookup")
def lookup_effect(idempotency_key: str) -> dict[str, Any]:
    try:
        effect = state.lookup(idempotency_key)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail="effect state is unknowable") from error
    if effect is None:
        raise HTTPException(status_code=404, detail="effect not found")
    return effect
