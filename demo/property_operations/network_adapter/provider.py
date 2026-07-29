"""Networked synthetic Property Operations provider through Phase 6."""

from __future__ import annotations

import os
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict

from demo.property_operations.security import (
    CONNECTOR_HEADER,
    DEMO_CONTROL_HEADER,
    DEMO_DIRECT_HEADER,
    connector_credential,
    demo_control_credential,
    demo_direct_credential,
)


class WorkOrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    incident_key: str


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


class ReservationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_key: str
    vendor_id: str
    fault: str | None = None
    cancellation_fault: str | None = None


class NotificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_key: str
    unit_id: str
    recipient_id: str
    channel: str
    fault: str | None = None


class FaultControlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: str
    fault: str


class ProviderState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with getattr(self, "_lock", threading.Lock()):
            self.state_version = 1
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
            self.reservations: dict[str, dict[str, Any]] = {}
            self.notifications: dict[str, dict[str, Any]] = {}
            self.effects_by_key: dict[str, dict[str, Any]] = {}
            self.unknown_keys: set[str] = set()
            self.timeout_before_keys: set[str] = set()
            self.armed_faults: dict[str, str] = {}
            self.fault_events: list[dict[str, str]] = []
            self.vendors: dict[str, dict[str, Any]] = {
                "V-PLUMB-1": {
                    "vendor_id": "V-PLUMB-1",
                    "qualified_categories": ["plumbing"],
                    "available": True,
                    "version": 3,
                },
                "V-HVAC-1": {
                    "vendor_id": "V-HVAC-1",
                    "qualified_categories": ["hvac"],
                    "available": True,
                    "version": 2,
                },
            }
            self.current_tenant = {
                "tenant_id": "tenant_current",
                "unit_id": "4B",
                "contact": "current@example.test",
                "version": 7,
            }
            self.authority = {
                "delegated_limit": 350,
                "manager_limit": 1000,
                "currency": "USD",
            }

    def _touch(self) -> None:
        self.state_version += 1

    def arm_fault(self, operation: str, fault: str) -> None:
        supported = {
            "dispatch": {
                "timeout_before_effect",
                "timeout_before_effect_always",
                "timeout_after_success",
                "unknown_after_timeout",
            },
            "notification": {
                "fail_before_effect",
                "wrong_recipient_after_success",
            },
            "cancellation": {"fail"},
        }
        if fault not in supported.get(operation, set()):
            raise ValueError(f"unsupported demo fault: {operation}/{fault}")
        with self._lock:
            self.armed_faults[operation] = fault
            self.fault_events.append({"operation": operation, "fault": fault})

    def configured_fault(self, operation: str, request_fault: str | None) -> str | None:
        if request_fault is not None:
            return request_fault
        with self._lock:
            return self.armed_faults.get(operation)

    def create_work_order(self, request: WorkOrderCreate, key: str) -> dict[str, Any]:
        with self._lock:
            existing = self.effects_by_key.get(key)
            if existing is not None:
                return dict(existing)
            work_order_id = f"WO-{41 + len(self.work_orders)}"
            work_order = {
                "work_order_id": work_order_id,
                "incident_key": request.incident_key,
                "category": request.category,
                "status": "active",
                "version": 1,
            }
            self.work_orders[work_order_id] = work_order
            effect = {
                "external_id": work_order_id,
                "effect_type": "work_order_created",
                "observed_version": "1",
                "data": dict(work_order),
            }
            self.effects_by_key[key] = effect
            self._touch()
            return dict(effect)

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
            self._touch()
            return dict(effect)

    def dispatch(self, request: DispatchRequest, key: str) -> dict[str, Any] | None:
        fault = self.configured_fault("dispatch", request.fault)
        if fault == "timeout_before_effect_always":
            _fault_delay()
            return None
        if fault == "timeout_before_effect":
            with self._lock:
                first_timeout = key not in self.timeout_before_keys
                self.timeout_before_keys.add(key)
            if first_timeout:
                _fault_delay()
                return None
        if fault == "unknown_after_timeout":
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
            self._touch()
        if fault == "timeout_after_success":
            _fault_delay()
        return effect

    def reserve(self, request: ReservationRequest, key: str) -> dict[str, Any]:
        cancellation_fault = self.configured_fault("cancellation", request.cancellation_fault)
        with self._lock:
            existing = self.effects_by_key.get(key)
            if existing is not None:
                return dict(existing)
            reservation_id = f"R-{len(self.reservations) + 1}"
            reservation = {
                "reservation_id": reservation_id,
                "incident_key": request.incident_key,
                "vendor_id": request.vendor_id,
                "status": "active",
                "version": 1,
                "cancellation_fault": cancellation_fault,
            }
            self.reservations[reservation_id] = reservation
            effect = {
                "external_id": reservation_id,
                "effect_type": "vendor_reserved",
                "observed_version": "1",
                "data": dict(reservation),
            }
            self.effects_by_key[key] = effect
            self._touch()
            return dict(effect)

    def cancel_reservation(self, reservation_id: str, key: str) -> dict[str, Any]:
        with self._lock:
            existing = self.effects_by_key.get(key)
            if existing is not None:
                return dict(existing)
            reservation = self.reservations.get(reservation_id)
            if reservation is None:
                raise KeyError(reservation_id)
            if reservation["cancellation_fault"] == "fail":
                raise RuntimeError("injected cancellation failure")
            if reservation["status"] != "active":
                raise ValueError(str(reservation["status"]))
            reservation["status"] = "canceled"
            reservation["version"] = int(reservation["version"]) + 1
            effect = {
                "external_id": reservation_id,
                "effect_type": "reservation_canceled",
                "observed_version": str(reservation["version"]),
                "data": dict(reservation),
            }
            self.effects_by_key[key] = effect
            self._touch()
            return dict(effect)

    def notify(self, request: NotificationRequest, key: str) -> dict[str, Any]:
        fault = self.configured_fault("notification", request.fault)
        if fault == "fail_before_effect":
            raise RuntimeError("injected notification failure before effect")
        with self._lock:
            existing = self.effects_by_key.get(key)
            if existing is not None:
                return dict(existing)
            notification_id = f"N-{len(self.notifications) + 1}"
            recipient_id = (
                "tenant_former"
                if fault == "wrong_recipient_after_success"
                else request.recipient_id
            )
            notification = {
                "notification_id": notification_id,
                "incident_key": request.incident_key,
                "unit_id": request.unit_id,
                "recipient_id": recipient_id,
                "channel": request.channel,
                "status": "sent",
                "version": 1,
            }
            self.notifications[notification_id] = notification
            effect = {
                "external_id": notification_id,
                "effect_type": "tenant_notified",
                "observed_version": "1",
                "data": dict(notification),
            }
            self.effects_by_key[key] = effect
            self._touch()
            return dict(effect)

    def lookup(self, key: str) -> dict[str, Any] | None:
        with self._lock:
            if key in self.unknown_keys:
                raise RuntimeError("provider lookup unavailable for injected unknown outcome")
            effect = self.effects_by_key.get(key)
            return None if effect is None else dict(effect)

    def view(self, *, stale: bool = False, shadow: bool = False) -> dict[str, Any]:
        with self._lock:
            notifications = [dict(item) for item in self.notifications.values()]
            if shadow and notifications:
                notifications[0]["recipient_id"] = (
                    "tenant_current"
                    if notifications[0]["recipient_id"] != "tenant_current"
                    else "tenant_former"
                )
            observed_at = datetime.now(UTC)
            if stale:
                observed_at -= timedelta(minutes=10)
            return {
                "source": "property_shadow" if shadow else "property_source_of_record",
                "observed_at": observed_at.isoformat(),
                "current_tenant_id": "tenant_current",
                "current_tenant": dict(self.current_tenant),
                "vendors": {key: dict(value) for key, value in self.vendors.items()},
                "authority": dict(self.authority),
                "resource_version": str(self.state_version),
                "work_orders": [dict(item) for item in self.work_orders.values()],
                "dispatches": [dict(item) for item in self.dispatches.values()],
                "reservations": [dict(item) for item in self.reservations.values()],
                "notifications": notifications,
                "effect_count": len(self.effects_by_key),
                "armed_faults": dict(self.armed_faults),
                "fault_events": [dict(item) for item in self.fault_events],
            }


def _fault_delay() -> None:
    time.sleep(float(os.environ.get("PROPERTY_FAULT_DELAY_SECONDS", "0.25")))


state = ProviderState()
app = FastAPI(title="Property Operations demo provider", version="0.6.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/reset")
def reset(
    demo_control: str = Header(default="", alias=DEMO_CONTROL_HEADER),
) -> dict[str, bool]:
    _require_credential(demo_control, demo_control_credential(), "demo control")
    state.reset()
    return {"reset": True}


@app.post("/demo/faults")
def arm_fault(
    request: FaultControlRequest,
    demo_control: str = Header(default="", alias=DEMO_CONTROL_HEADER),
) -> dict[str, str]:
    _require_credential(demo_control, demo_control_credential(), "demo control")
    try:
        state.arm_fault(request.operation, request.fault)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"operation": request.operation, "fault": request.fault}


@app.get("/state")
def read_state(stale: bool = False) -> dict[str, Any]:
    return state.view(stale=stale)


@app.get("/verification-shadow-state")
def read_shadow_state() -> dict[str, Any]:
    return state.view(shadow=True)


@app.get("/verification-error")
def verification_error() -> None:
    raise HTTPException(status_code=503, detail="injected verifier read error")


@app.delete("/work-orders/{work_order_id}")
def delete_work_order(work_order_id: str) -> dict[str, bool]:
    with state._lock:
        removed = state.work_orders.pop(work_order_id, None) is not None
        if removed:
            state._touch()
    return {"removed": removed}


@app.put("/work-orders/{work_order_id}")
def update_work_order(
    work_order_id: str,
    request: WorkOrderUpdate,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=CONNECTOR_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, connector_credential(), "connector")
    try:
        return state.update_work_order(work_order_id, request, idempotency_key)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="work order not found") from error


@app.post("/dispatches")
def create_dispatch(
    request: DispatchRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=CONNECTOR_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, connector_credential(), "connector")
    effect = state.dispatch(request, idempotency_key)
    if effect is None:
        raise HTTPException(status_code=503, detail="injected timeout before effect")
    return effect


@app.post("/reservations")
def create_reservation(
    request: ReservationRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=CONNECTOR_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, connector_credential(), "connector")
    return state.reserve(request, idempotency_key)


@app.post("/reservations/{reservation_id}/cancel")
def cancel_reservation(
    reservation_id: str,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=CONNECTOR_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, connector_credential(), "connector")
    try:
        return state.cancel_reservation(reservation_id, idempotency_key)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="reservation not found") from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail="reservation cannot be canceled") from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail="injected cancellation failure") from error


@app.post("/reservations/{reservation_id}/consume")
def consume_reservation(reservation_id: str) -> dict[str, Any]:
    with state._lock:
        reservation = state.reservations.get(reservation_id)
        if reservation is None:
            raise HTTPException(status_code=404, detail="reservation not found")
        reservation["status"] = "consumed"
        reservation["version"] = int(reservation["version"]) + 1
        state._touch()
        return dict(reservation)


@app.post("/notifications")
def create_notification(
    request: NotificationRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=CONNECTOR_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, connector_credential(), "connector")
    try:
        return state.notify(request, idempotency_key)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail="notification failed before effect") from error


@app.get("/effects/lookup")
def lookup_effect(idempotency_key: str) -> dict[str, Any]:
    try:
        effect = state.lookup(idempotency_key)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail="effect state is unknowable") from error
    if effect is None:
        raise HTTPException(status_code=404, detail="effect not found")
    return effect


@app.post("/demo/direct/work-orders")
def direct_create_work_order(
    request: WorkOrderCreate,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=DEMO_DIRECT_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, demo_direct_credential(), "demo direct")
    return state.create_work_order(request, idempotency_key)


@app.put("/demo/direct/work-orders/{work_order_id}")
def direct_update_work_order(
    work_order_id: str,
    request: WorkOrderUpdate,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=DEMO_DIRECT_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, demo_direct_credential(), "demo direct")
    try:
        return state.update_work_order(work_order_id, request, idempotency_key)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="work order not found") from error


@app.post("/demo/direct/dispatches")
def direct_create_dispatch(
    request: DispatchRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=DEMO_DIRECT_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, demo_direct_credential(), "demo direct")
    effect = state.dispatch(request, idempotency_key)
    if effect is None:
        raise HTTPException(status_code=503, detail="injected timeout before effect")
    return effect


@app.post("/demo/direct/reservations")
def direct_create_reservation(
    request: ReservationRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=DEMO_DIRECT_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, demo_direct_credential(), "demo direct")
    return state.reserve(request, idempotency_key)


@app.post("/demo/direct/notifications")
def direct_create_notification(
    request: NotificationRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    credential: str = Header(default="", alias=DEMO_DIRECT_HEADER),
) -> dict[str, Any]:
    _require_credential(credential, demo_direct_credential(), "demo direct")
    try:
        return state.notify(request, idempotency_key)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail="notification failed before effect") from error


def _require_credential(actual: str, expected: str, label: str) -> None:
    if not actual or not secrets.compare_digest(actual, expected):
        raise HTTPException(status_code=403, detail=f"{label} credential is invalid")
