"""Deterministic in-memory Property Operations source of record."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from typing import Any

from packages.core import Action, PlanRevision, StateSnapshot


class InMemoryPropertyAdapter:
    def __init__(
        self,
        *,
        delegated_limit: int = 350,
        manager_limit: int = 1000,
    ) -> None:
        if delegated_limit < 0 or manager_limit < delegated_limit:
            raise ValueError("authority limits must be ordered non-negative values")
        self._work_orders: list[dict[str, Any]] = [
            {
                "work_order_id": "WO-41",
                "incident_key": "leak:P-104:4B",
                "category": "plumbing",
                "status": "active",
                "version": 1,
            }
        ]
        self._dispatches: list[dict[str, Any]] = []
        self._notifications: list[dict[str, Any]] = []
        self._vendors: dict[str, dict[str, Any]] = {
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
        self._current_tenant = {
            "tenant_id": "tenant_current",
            "unit_id": "4B",
            "contact": "current@example.test",
            "version": 7,
        }
        self._authority = {
            "delegated_limit": delegated_limit,
            "manager_limit": manager_limit,
            "currency": "USD",
        }
        self._state_version = 1
        self.operations: list[dict[str, Any]] = []

    def active_work_orders(self, incident_key: str) -> list[dict[str, Any]]:
        return [
            deepcopy(item)
            for item in self._work_orders
            if item["incident_key"] == incident_key and item["status"] == "active"
        ]

    def dispatches(self, incident_key: str) -> list[dict[str, Any]]:
        return [deepcopy(item) for item in self._dispatches if item["incident_key"] == incident_key]

    def notifications(self, unit_id: str) -> list[dict[str, Any]]:
        return [deepcopy(item) for item in self._notifications if item["unit_id"] == unit_id]

    def execute_plan(self, plan: PlanRevision) -> dict[str, Any]:
        completed: set[str] = set()
        while len(completed) < len(plan.actions):
            executable = [
                action
                for action in plan.actions
                if action.action_id not in completed
                and all(
                    dependency.depends_on_action_id in completed
                    for dependency in plan.dependencies
                    if dependency.action_id == action.action_id
                )
            ]
            if not executable:
                raise ValueError("plan contains no executable action")
            for action in executable:
                self._execute(action)
                completed.add(action.action_id)
        return {"reported_success": True, "completed_action_ids": sorted(completed)}

    def snapshot(self, incident_key: str) -> dict[str, Any]:
        return {
            "active_work_orders": self.active_work_orders(incident_key),
            "dispatches": self.dispatches(incident_key),
            "notifications": self.notifications("4B"),
        }

    def capture_state_snapshot(
        self,
        incident_key: str,
        *,
        observed_at: datetime,
        ttl: timedelta = timedelta(minutes=5),
    ) -> StateSnapshot:
        if ttl <= timedelta(0):
            raise ValueError("snapshot TTL must be positive")
        return StateSnapshot(
            snapshot_id=f"property-case:{self._state_version}:{observed_at.isoformat()}",
            connector_name="property_demo",
            resource_ref={"kind": "incident", "external_id": incident_key},
            resource_version=str(self._state_version),
            observed_at=observed_at,
            expires_at=observed_at + ttl,
            data={
                "active_work_orders": self.active_work_orders(incident_key),
                "dispatches": self.dispatches(incident_key),
                "current_tenant": deepcopy(self._current_tenant),
                "vendors": deepcopy(self._vendors),
                "authority": deepcopy(self._authority),
            },
            unprojectable_fields=("dispatch.provider_eta",),
        )

    def change_current_tenant(self, tenant_id: str) -> None:
        self._current_tenant = {
            "tenant_id": tenant_id,
            "unit_id": "4B",
            "contact": f"{tenant_id}@example.test",
            "version": int(str(self._current_tenant["version"])) + 1,
        }
        self._touch()

    def _touch(self) -> None:
        self._state_version += 1

    def _execute(self, action: Action) -> None:
        if action.semantic_type == "property.unit.read":
            self.operations.append({"operation": "read", "unit_id": action.target["external_id"]})
            return
        incident_key = str(action.input["incident_key"])
        if action.semantic_type == "property.work_order.create":
            work_order_id = f"WO-{41 + len(self._work_orders)}"
            self._work_orders.append(
                {
                    "work_order_id": work_order_id,
                    "incident_key": incident_key,
                    "category": action.input["category"],
                    "status": "active",
                    "version": 1,
                }
            )
            self._touch()
            self.operations.append({"operation": "created", "work_order_id": work_order_id})
            return
        if action.semantic_type == "property.work_order.update":
            work_order_id = str(action.target["external_id"])
            work_order = next(
                item for item in self._work_orders if item["work_order_id"] == work_order_id
            )
            work_order["category"] = action.input["category"]
            work_order["version"] = int(work_order["version"]) + 1
            self._touch()
            self.operations.append({"operation": "updated", "work_order_id": work_order_id})
            return
        if action.semantic_type == "property.vendor.dispatch":
            active = self.active_work_orders(incident_key)
            target = active[-1]
            vendor_id = str(action.input["vendor_id"])
            qualified_categories = self._vendors[vendor_id]["qualified_categories"]
            dispatch = {
                "dispatch_id": f"D-{len(self._dispatches) + 1}",
                "incident_key": incident_key,
                "work_order_id": target["work_order_id"],
                "vendor_id": vendor_id,
                "qualified": target["category"] in qualified_categories,
                "estimated_cost": action.input.get("estimated_cost"),
            }
            self._dispatches.append(dispatch)
            self._touch()
            self.operations.append(
                {"operation": "dispatched", "dispatch_id": dispatch["dispatch_id"]}
            )
            return
        if action.semantic_type == "property.tenant.notify":
            notification = {
                "notification_id": f"N-{len(self._notifications) + 1}",
                "incident_key": incident_key,
                "unit_id": str(action.input["unit_id"]),
                "recipient_id": str(action.input["recipient_id"]),
                "channel": str(action.input.get("channel", "email")),
            }
            self._notifications.append(notification)
            self._touch()
            self.operations.append(
                {"operation": "notified", "notification_id": notification["notification_id"]}
            )
            return
        raise ValueError(f"unsupported Property Operations action: {action.semantic_type}")
