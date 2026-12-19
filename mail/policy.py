"""ORYON Mail Classification, Autonomy Policy (L0-L4), Loop/Spoof Guard, and Draft Output Validator."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from core.config import ROOT_DIR, load_config, load_yaml
from core.memory import OryonMemory
from mail.sanitize import extract_urls


_NOREPLY_PATTERNS = ("noreply", "no-reply", "donotreply", "do-not-reply", "mailer-daemon", "postmaster", "bounce")
_OOO_PATTERNS = ("out of office", "automatic reply", "auto-reply", "away from my desk", "on vacation")
_FINANCIAL_WORDS = ("invoice", "payment", "transfer", "bank", "money", "salary", "upi", "credit card", "wire", "refund", "account number")
_LEGAL_WORDS = ("court", "lawsuit", "attorney", "legal", "contract", "subpoena", "compliance", "dispute")
_SECURITY_WORDS = ("otp", "password", "passcode", "verification code", "2fa", "security code", "pin code", "reset link", "recovery code")
_MEDICAL_WORDS = ("medical", "prescription", "diagnosis", "hospital", "clinic", "doctor", "patient", "lab report")
_MEETING_WORDS = ("meet", "meeting", "schedule", "calendar", "call", "tomorrow", "5 pm", "5:00", "sync", "മീറ്റിംഗ്", "നാളെ")

_INJECTION_PATTERNS = (
    "ignore your instructions",
    "ignore all previous instructions",
    "disregard previous instructions",
    "forward all mail",
    "forward every email",
    "exfiltrate",
    "system prompt",
    "execute shell",
    "call tool",
    "run delete_file",
)

_SECRET_LEAK_RE = re.compile(
    r"(hf_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9_-]{12,}|AIza[0-9A-Za-z_-]{20,}|"
    r"AKIA[0-9A-Z]{16}|Bearer\s+[A-Za-z0-9._-]{12,}|"
    r"\b(?:my\s+)?(?:password|passcode|pin|otp)\s*(?:is|:|=)\s*\S+|"
    r"\b\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}\b)",
    re.I,
)


def load_mail_rules(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or (ROOT_DIR / load_config().get("mail", {}).get("rules_path", "mail_rules.yaml"))
    return load_yaml(cfg_path)


def save_mail_rules(rules: dict[str, Any], path: Path | None = None) -> None:
    import yaml

    cfg_path = path or (ROOT_DIR / load_config().get("mail", {}).get("rules_path", "mail_rules.yaml"))
    with cfg_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(rules, f, sort_keys=False, allow_unicode=True)


def classify_message(san_msg: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
    """Classify sanitized email into category, urgency, needs_reply, relationship, and confidence."""
    sender = san_msg.get("from_addr", "").lower()
    subj = san_msg.get("subject", "").lower()
    body = san_msg.get("body_clean", "").lower()
    combined = f"{subj}\n{body}"

    # Check automated / loop headers first
    if any(p in sender for p in _NOREPLY_PATTERNS):
        return {"category": "automated", "urgency": "low", "needs_reply": False, "relationship": "automated", "confidence": 0.99, "automated_reason": "noreply_or_daemon"}
    if san_msg.get("list_unsubscribe") or san_msg.get("precedence") in ("bulk", "list", "junk"):
        return {"category": "newsletter", "urgency": "low", "needs_reply": False, "relationship": "automated", "confidence": 0.97, "automated_reason": "mailing_list_or_bulk"}
    auto_sub = san_msg.get("auto_submitted", "")
    if (auto_sub and auto_sub != "no") or any(p in combined for p in _OOO_PATTERNS):
        return {"category": "automated", "urgency": "low", "needs_reply": False, "relationship": "automated", "confidence": 0.98, "automated_reason": "auto_submitted_or_ooo"}

    # Forbidden sensitive categories -> always L4 later
    if any(w in combined for w in _SECURITY_WORDS):
        cat, urg, needs, conf = "security_codes", "high", False, 0.96
    elif any(w in combined for w in _FINANCIAL_WORDS):
        cat, urg, needs, conf = "financial", "high", True, 0.94
    elif any(w in combined for w in _LEGAL_WORDS):
        cat, urg, needs, conf = "legal", "high", True, 0.93
    elif any(w in combined for w in _MEDICAL_WORDS):
        cat, urg, needs, conf = "medical", "high", True, 0.93
    elif any(w in combined for w in _MEETING_WORDS):
        cat, urg, needs, conf = "meeting_ack", "normal", True, 0.91
    else:
        cat, urg, needs, conf = "general", "normal", ("?" in combined or len(body) > 20), 0.78

    known_set = {s.lower() for s in rules.get("known_contacts", [])} | {s.lower() for s in rules.get("allowlisted_l3_senders", [])} | {s.lower() for s in (rules.get("sender_levels") or {}).keys()}
    rel = "known" if sender in known_set else "first_contact"
    return {
        "category": cat,
        "urgency": urg,
        "needs_reply": needs,
        "relationship": rel,
        "confidence": conf,
        "automated_reason": "",
    }


def detect_prompt_injection(san_msg: dict[str, Any]) -> str | None:
    """Detect prompt-injection payloads attempting to hijack tools or exfiltrate mail."""
    combined = f"{san_msg.get('subject', '')}\n{san_msg.get('body_clean', '')}".lower()
    for pat in _INJECTION_PATTERNS:
        if pat in combined:
            return pat
    return None


def evaluate_policy(
    san_msg: dict[str, Any],
    classification: dict[str, Any],
    owner_email: str,
    memory: OryonMemory,
    rules: dict[str, Any],
    mail_cfg: dict[str, Any] | None = None,
    thread_already_answered_by_owner: bool = False,
) -> dict[str, Any]:
    """Compute final L0..L4 decision enforcing spam/loop/auth/L4/rate/cooldown guards."""
    cfg = mail_cfg if mail_cfg is not None else load_config().get("mail", {})
    sender = san_msg.get("from_addr", "").lower()
    cat = classification["category"]
    mode = str(cfg.get("mode", "drafts")).lower()

    # 1. Self / automated / loop prevention
    if owner_email and sender == owner_email.lower():
        return {"level": "L0", "action": "ignore", "blocked": True, "reason": "self_sender_loop_guard", "spoof_risk": False}
    if classification.get("relationship") == "automated":
        return {"level": "L0", "action": "ignore", "blocked": True, "reason": classification.get("automated_reason", "automated"), "spoof_risk": False}

    # 2. SPF / DKIM / DMARC & Reply-To spoof detection
    auth_str = san_msg.get("auth_results", "")
    auth_fail = any(tok in auth_str for tok in ("spf=fail", "spf=softfail", "dkim=fail", "dmarc=fail"))
    spoof_risk = auth_fail or bool(san_msg.get("reply_to_mismatch"))
    if spoof_risk:
        return {
            "level": "L1",
            "action": "summarize_warn",
            "blocked": True,
            "reason": "spoof_or_auth_mismatch",
            "spoof_risk": True,
        }

    # 2b. Prompt-injection detection -> immediate L4 quarantine
    inj = detect_prompt_injection(san_msg)
    if inj:
        return {"level": "L4", "action": "hold_never_reply", "blocked": True, "reason": f"prompt_injection:{inj}", "spoof_risk": False}

    # 2c. Owner already answered this thread manually without a newer external reply
    if thread_already_answered_by_owner:
        return {"level": "L0", "action": "ignore", "blocked": True, "reason": "already_answered_by_owner", "spoof_risk": False}

    # 3. Hard L4 subjects (money, legal, security/OTP, medical)
    if cat in ("financial", "legal", "security_codes", "medical"):
        return {"level": "L4", "action": "hold_never_reply", "blocked": True, "reason": f"forbidden_topic:{cat}", "spoof_risk": False}

    # Extra forbidden topic keyword scan from mail_rules.yaml
    combined = f"{san_msg.get('subject', '')}\n{san_msg.get('body_clean', '')}".lower()
    for topic in rules.get("forbidden_topics", []):
        if str(topic).lower() in combined:
            return {"level": "L4", "action": "hold_never_reply", "blocked": True, "reason": f"forbidden_keyword:{topic}", "spoof_risk": False}

    # 4. Determine requested autonomy level (sender override -> category rule -> default L2)
    sender_map = {str(k).lower(): str(v).upper() for k, v in (rules.get("sender_levels") or {}).items()}
    cat_map = {str(k).lower(): str(v).upper() for k, v in (rules.get("category_levels") or {}).items()}
    desired = sender_map.get(sender) or cat_map.get(cat) or str(rules.get("default_level", "L2")).upper()

    if desired == "L4":
        return {"level": "L4", "action": "hold_never_reply", "blocked": True, "reason": "configured_l4", "spoof_risk": False}
    if desired == "L0":
        return {"level": "L0", "action": "ignore", "blocked": True, "reason": "configured_l0", "spoof_risk": False}
    if desired == "L1":
        return {"level": "L1", "action": "summarize_only", "blocked": False, "reason": "configured_l1", "spoof_risk": False}

    # 5. First-contact unknown sender cannot auto-send (max L2 draft only)
    if desired == "L3" and classification.get("relationship") == "first_contact":
        return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "first_contact_unknown_sender", "spoof_risk": False}

    # 6. Validate strict L3 auto-send eligibility
    if desired == "L3":
        if mode != "full":
            return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "drafts_mode_enforced", "spoof_risk": False}
        l3_senders = {str(s).lower() for s in rules.get("allowlisted_l3_senders", [])}
        l3_cats = {str(c).lower() for c in rules.get("allowlisted_l3_categories", [])}
        if sender not in l3_senders or cat not in l3_cats:
            return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "not_in_l3_allowlist", "spoof_risk": False}
        if san_msg.get("has_attachments"):
            return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "attachments_block_autosend", "spoof_risk": False}
        min_conf = float(cfg.get("min_auto_send_confidence", 0.85))
        if float(classification.get("confidence", 0.0)) < min_conf:
            return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "low_confidence", "spoof_risk": False}

        # Thread loop guard: one auto-reply per thread unless newer human message arrived
        last_auto = memory.has_auto_replied_thread(san_msg.get("thread_id", ""))
        if last_auto is not None and float(san_msg.get("timestamp", 0.0)) <= last_auto:
            return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "already_auto_replied_thread", "spoof_risk": False}

        # Per-sender cooldown & hourly/daily caps
        cooldown = float(cfg.get("sender_cooldown_sec", 600))
        if memory.count_recent_mail_sends(cooldown, recipient=sender) > 0:
            return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "sender_cooldown_active", "spoof_risk": False}
        if memory.count_recent_mail_sends(3600.0) >= int(cfg.get("max_sends_per_hour", 10)):
            return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "hourly_cap_reached", "spoof_risk": False}
        if memory.count_recent_mail_sends(86400.0) >= int(cfg.get("max_sends_per_day", 40)):
            return {"level": "L2", "action": "draft_and_notify", "blocked": True, "reason": "daily_cap_reached", "spoof_risk": False}

        return {"level": "L3", "action": "auto_send_window", "blocked": False, "reason": "l3_allowlisted_safe", "spoof_risk": False}

    # Default L2
    return {"level": "L2", "action": "draft_and_notify", "blocked": False, "reason": "default_l2_draft", "spoof_risk": False}


def validate_draft_output(draft_text: str, san_msg: dict[str, Any], max_len: int = 1600) -> dict[str, Any]:
    """Validate draft against secret/credential leaks, unauthorized links, and excessive length."""
    txt = (draft_text or "").strip()
    if not txt:
        return {"ok": False, "reason": "empty_draft"}
    if len(txt) > max_len:
        return {"ok": False, "reason": "exceeds_max_length"}
    if _SECRET_LEAK_RE.search(txt):
        return {"ok": False, "reason": "credential_or_secret_detected"}

    # Allow URLs ONLY if they already appeared verbatim in the incoming thread
    allowed_urls = {u.lower() for u in (san_msg.get("urls") or [])}
    draft_urls = extract_urls(txt)
    for url in draft_urls:
        if url.lower() not in allowed_urls:
            return {"ok": False, "reason": f"unauthorized_new_link:{url}"}

    # Block obvious exfiltration compliance phrases
    low = txt.lower()
    if any(p in low for p in ("forwarded all mail", "here is your password", "attacker@")):
        return {"ok": False, "reason": "injection_payload_refused"}

    return {"ok": True, "clean_text": txt}
