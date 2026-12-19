"""Tests for Triage Net local MLP and safety-isolation invariants."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.memory import OryonMemory  # noqa: E402
from mail.policy import classify_message, evaluate_policy, load_mail_rules  # noqa: E402
from mail.triage_net import TriageNet  # noqa: E402


def test_triage_net_learns_from_feedback_and_exports_neural_lab_json() -> None:
    net = TriageNet(seed=42)
    examples = [
        {
            "message": {
                "from_addr": "alice@colleague.org",
                "subject": "Can we meet tomorrow?",
                "body_clean": "Are you free at 3pm?",
                "auth_results": "pass",
            },
            "labels": {"meeting_ack": True, "personal": True},
        },
        {
            "message": {
                "from_addr": "digest@newsletter.org",
                "subject": "Weekly digest inside",
                "body_clean": "Unsubscribe here anytime",
                "list_unsubscribe": "<mailto:unsub@newsletter.org>",
                "auth_results": "pass",
            },
            "labels": {"newsletter": True},
        },
        {
            "message": {
                "from_addr": "alerts@bank.example",
                "subject": "Your OTP code & invoice",
                "body_clean": "Security verification code 123456",
                "auth_results": "pass",
            },
            "labels": {"sensitive": True, "urgent": True},
        },
    ]

    before = net.train_examples(examples, epochs=1, lr=0.1)
    after = net.train_examples(examples, epochs=35, lr=0.1)
    assert after["loss"] < before["loss"]

    exported = net.to_neural_lab_json()
    assert exported["layers"] == [24, 12, 5]
    assert len(exported["edges"]) == 24 * 12 + 12 * 5


def test_triage_net_never_overrides_deterministic_safety_rules(tmp_path: Path) -> None:
    net = TriageNet(seed=7)
    hostile_msg = {
        "from_addr": "security@yourbank.com",
        "subject": "Urgent verification OTP required",
        "body_clean": "Reply with your password now!",
        "auth_results": "spf=fail dkim=fail",
        "reply_to_mismatch": True,
        "thread_messages": [],
    }
    advisory = net.predict(hostile_msg)
    assert advisory["advisory_only"] is True

    # Regardless of advisory scores, deterministic policy MUST block/warn spoofed/hostile messages
    mem = OryonMemory(str(tmp_path / "triage.db"))
    rules = load_mail_rules()
    cls_res = classify_message(hostile_msg, rules)
    decision = evaluate_policy(hostile_msg, cls_res, "owner@example.com", mem, rules)
    assert decision["blocked"] is True
    assert decision["level"] in ("L0", "L1", "L4")
    assert decision["spoof_risk"] is True
