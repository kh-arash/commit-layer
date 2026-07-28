"""Runnable direct-versus-protected scenarios."""

from .phase2_demo import (
    phase2_benchmark_report,
    render_phase2_report,
    run_phase2_demo,
    run_property_preflight,
)
from .walking_skeleton import build_faulty_plan_json, run_comparison, safe_corpus_report

__all__ = [
    "build_faulty_plan_json",
    "phase2_benchmark_report",
    "render_phase2_report",
    "run_comparison",
    "run_phase2_demo",
    "run_property_preflight",
    "safe_corpus_report",
]
