"""Deterministic policy-result combination for trusted Python policies."""

from __future__ import annotations

from dataclasses import dataclass

from packages.core import PolicyFinding

_DECISION_PRECEDENCE = {"allow": 0, "warn": 1, "approval_required": 2, "deny": 3}
_OUTCOME_TO_DECISION = {
    "allow": "allow",
    "warn": "warn",
    "approval_required": "approval_required",
    "deny": "deny",
    "deny_original": "deny",
    "manual_review": "deny",
}
_RISK_PRECEDENCE = {"low": 0, "medium": 1, "high": 2, "critical": 3}


@dataclass(frozen=True, slots=True)
class PolicyEvaluation:
    decision: str
    risk: str
    findings: tuple[PolicyFinding, ...]
    required_approvals: tuple[str, ...]


def combine_findings(findings: tuple[PolicyFinding, ...]) -> PolicyEvaluation:
    """Combine findings with deny > approval > warn > allow precedence."""

    decision = "allow"
    risk = "low"
    roles: set[str] = set()
    for finding in findings:
        finding_decision = _OUTCOME_TO_DECISION.get(finding.outcome, "deny")
        if _DECISION_PRECEDENCE[finding_decision] > _DECISION_PRECEDENCE[decision]:
            decision = finding_decision
        finding_risk = finding.severity if finding.severity in _RISK_PRECEDENCE else "high"
        if _RISK_PRECEDENCE[finding_risk] > _RISK_PRECEDENCE[risk]:
            risk = finding_risk
        if finding_decision == "approval_required":
            role = finding.remediation.get("role")
            if isinstance(role, str) and role:
                roles.add(role)
    return PolicyEvaluation(decision, risk, findings, tuple(sorted(roles)))


__all__ = ["PolicyEvaluation", "combine_findings"]
