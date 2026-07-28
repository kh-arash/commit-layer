"""Deterministic fake source of record used only by the Phase 1 demo."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from packages.core import Action, PlanRevision


class InMemoryPropertyAdapter:
    def __init__(self) -> None:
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
        self.operations: list[dict[str, Any]] = []

    def active_work_orders(self, incident_key: str) -> list[dict[str, Any]]:
        return [
            deepcopy(item)
            for item in self._work_orders
            if item["incident_key"] == incident_key and item["status"] == "active"
        ]

    def dispatches(self, incident_key: str) -> list[dict[str, Any]]:
        return [deepcopy(item) for item in self._dispatches if item["incident_key"] == incident_key]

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
        }

    def _execute(self, action: Action) -> None:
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
            self.operations.append({"operation": "created", "work_order_id": work_order_id})
            return
        if action.semantic_type == "property.work_order.update":
            work_order_id = str(action.target["external_id"])
            work_order = next(
                item for item in self._work_orders if item["work_order_id"] == work_order_id
            )
            work_order["category"] = action.input["category"]
            work_order["version"] = int(work_order["version"]) + 1
            self.operations.append({"operation": "updated", "work_order_id": work_order_id})
            return
        if action.semantic_type == "property.vendor.dispatch":
            active = self.active_work_orders(incident_key)
            target = active[-1]
            dispatch = {
                "dispatch_id": f"D-{len(self._dispatches) + 1}",
                "incident_key": incident_key,
                "work_order_id": target["work_order_id"],
                "vendor_id": action.input["vendor_id"],
                "qualified": action.input["vendor_id"] == "V-PLUMB-1",
            }
            self._dispatches.append(dispatch)
            self.operations.append(
                {"operation": "dispatched", "dispatch_id": dispatch["dispatch_id"]}
            )
            return
        raise ValueError(f"unsupported Property Operations action: {action.semantic_type}")
