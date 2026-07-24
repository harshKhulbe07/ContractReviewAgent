"""Domain risk agents: legal, compliance, financial.

Each analyses one clause against the company's policy section for its domain
and returns a structured risk finding. The three agents are independent and are
run in parallel by the orchestrator.
"""
from __future__ import annotations

from ..config import settings
from ..core import agents as registry
from ..llm import client as llm
from ..llm.client import LLMError

_SEVERITIES = {"critical", "high", "medium", "low", "none"}


def _normalise_severity(value, is_risk: bool) -> str:
    v = (value or "").strip().lower()
    if v not in _SEVERITIES:
        v = "medium" if is_risk else "none"
    if not is_risk:
        return "none"
    if v == "none":  # model said risk but severity none -> default
        return "medium"
    return v


def _empty_result(agent: str, rationale: str) -> dict:
    return {
        "agent": agent,
        "is_risk": False,
        "severity": "none",
        "rationale": rationale,
        "policy_reference": None,
        "recommendation": None,
    }


def analyze(agent: str, label: str, clause_text: str, policy_text: str) -> dict:
    """Return {agent, is_risk, severity, rationale, policy_reference, recommendation}."""
    spec = registry.get(agent)
    assert spec is not None, f"unknown agent {agent}"
    if not llm.available():
        return _empty_result(agent, "LLM not configured; configure an LLM for policy-based analysis.")

    try:
        data = llm.complete_json(
            spec.system(),
            spec.build_prompt(label, clause_text, policy_text),
            name=f"agent-{agent}",
            temperature=settings.policy_analysis_temperature,
            seed=settings.policy_analysis_seed,
        )
    except LLMError:
        return _empty_result(agent, "LLM request failed; retry analysis later.")

    if not isinstance(data, dict):
        return _empty_result(agent, "Agent returned no parseable result.")

    is_risk = bool(data.get("is_risk", False))
    return {
        "agent": agent,
        "is_risk": is_risk,
        "severity": _normalise_severity(data.get("severity"), is_risk),
        "rationale": str(data.get("rationale", "")).strip(),
        "policy_reference": data.get("policy_reference") or None,
        "recommendation": data.get("recommendation") or None,
    }
