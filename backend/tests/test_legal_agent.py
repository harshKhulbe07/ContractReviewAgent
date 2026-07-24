"""Policy template and legal agent policy text."""

from __future__ import annotations

from app.core.templates import (
    DEFAULT_TEMPLATE,
    merge_with_default,
    section_to_policy_text,
)
from app.pipeline.domain_agents import analyze


def test_merge_legal_section_has_exactly_29_fields():
    stored = {
        "legal": {
            **DEFAULT_TEMPLATE["legal"],
            "liability_cap": {"label": "Old", "value": "stale", "guidance": "", "placeholder": ""},
        },
        "compliance": DEFAULT_TEMPLATE["compliance"],
        "financial": DEFAULT_TEMPLATE["financial"],
    }
    stored["legal"]["cap_on_liability"] = {
        **DEFAULT_TEMPLATE["legal"]["cap_on_liability"],
        "value": "kept value",
    }
    merged, changed = merge_with_default(stored)
    legal = merged["legal"]
    assert changed
    assert len(legal) == 29
    assert "liability_cap" not in legal
    assert legal["cap_on_liability"]["value"] == "kept value"


def test_policy_text_includes_only_filled_values():
    section = {k: {**v, "value": ""} for k, v in DEFAULT_TEMPLATE["legal"].items()}
    section["cap_on_liability"] = {
        **DEFAULT_TEMPLATE["legal"]["cap_on_liability"],
        "value": "Custom cap policy from portal.",
    }
    text = section_to_policy_text(section)
    assert "Custom cap policy from portal." in text
    assert "uncapped" not in text.lower() or "Custom cap" in text
    assert len(text.splitlines()) == 1


def test_policy_text_empty_when_no_values():
    section = {k: {**v, "value": ""} for k, v in DEFAULT_TEMPLATE["legal"].items()}
    assert section_to_policy_text(section) == ""


def test_analyze_without_llm_returns_no_risk_stub():
    finding = analyze("Cap on Liability", "Liability is capped at fees paid.", "Our cap policy.")
    assert finding["agent"] == "legal"
    assert finding["is_risk"] is False
    assert finding["severity"] == "none"
