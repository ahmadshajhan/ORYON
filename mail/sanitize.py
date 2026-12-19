"""Mail HTML stripping, tracker removal, language detection, header parsing, and recipient calculation."""

from __future__ import annotations

import email.utils
import html
import re
from typing import Any

from core.memory import nfc


_TAG_STYLE_SCRIPT_RE = re.compile(r"<(script|style|head)[^>]*>.*?</\1>", re.I | re.S)
_TRACKER_IMG_RE = re.compile(r"<img[^>]*>", re.I)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://[^\s<>\"')\]]+", re.I)
_MALAYALAM_RE = re.compile(r"[\u0D00-\u0D7F]")
_ZERO_WIDTH_RE = re.compile(r"[\u200B-\u200F\uFEFF\u00AD]")
_MULTI_NL_RE = re.compile(r"\n{3,}")


def extract_email_addr(raw: str) -> str:
    """Parse a clean lowercase email address from a header string."""
    _, addr = email.utils.parseaddr(raw or "")
    addr = addr.strip().lower()
    if any(ch in addr for ch in ("\r", "\n", " ")):
        return ""
    if "@" not in addr or "." not in addr.split("@", 1)[1]:
        return ""
    return addr


def detect_text_language(text: str) -> str:
    return "ml" if _MALAYALAM_RE.search(text or "") else "en"


def extract_urls(text: str) -> list[str]:
    return [u.rstrip(".,;:!?") for u in _URL_RE.findall(text or "")]


def strip_html_and_trackers(raw_body: str, max_chars: int = 3500) -> str:
    """Remove HTML tags, script/style blocks, 1px tracker images, and zero-width tricks."""
    if not raw_body:
        return ""
    cleaned = _TAG_STYLE_SCRIPT_RE.sub(" ", raw_body)
    cleaned = _TRACKER_IMG_RE.sub(" ", cleaned)
    cleaned = re.sub(r"</?(p|div|br|li|tr|h[1-6])[^>]*>", "\n", cleaned, flags=re.I)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    text = _MULTI_NL_RE.sub("\n\n", "\n".join(lines)).strip()
    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "\n[...truncated]"
    return nfc(text)


def sanitize_message_payload(msg: dict[str, Any], max_chars: int = 3500) -> dict[str, Any]:
    """Produce a sanitized untrusted mail dict cleanly separated from LLM instructions."""
    if "body_clean" in msg and "from_addr" in msg:
        return dict(msg)
    headers = {k.lower(): str(v) for k, v in (msg.get("headers") or {}).items()}
    raw_text = msg.get("body_text") or msg.get("body_html") or msg.get("snippet") or ""
    clean_body = strip_html_and_trackers(str(raw_text), max_chars=max_chars)
    from_raw = headers.get("from", msg.get("sender", ""))
    reply_to_raw = headers.get("reply-to", "")
    from_addr = extract_email_addr(from_raw)
    reply_to_addr = extract_email_addr(reply_to_raw)
    subject = nfc(re.sub(r"[\r\n]+", " ", headers.get("subject", msg.get("subject", ""))).strip())
    auth_results = headers.get("authentication-results", "")
    reply_mismatch = bool(reply_to_addr and from_addr and reply_to_addr != from_addr)

    return {
        "message_id": str(msg.get("id", "")),
        "thread_id": str(msg.get("thread_id", msg.get("threadId", ""))),
        "from_raw": nfc(from_raw),
        "from_addr": from_addr,
        "reply_to_addr": reply_to_addr,
        "reply_to_mismatch": reply_mismatch,
        "subject": subject,
        "body_clean": clean_body,
        "language": detect_text_language(f"{subject}\n{clean_body}"),
        "urls": extract_urls(clean_body),
        "message_id_header": headers.get("message-id", "").strip(),
        "references": headers.get("references", "").strip(),
        "list_unsubscribe": bool(headers.get("list-unsubscribe")),
        "precedence": headers.get("precedence", "").lower().strip(),
        "auto_submitted": headers.get("auto-submitted", "").lower().strip(),
        "auth_results": auth_results.lower(),
        "has_attachments": bool(msg.get("has_attachments", False)),
        "labels": list(msg.get("labels", [])),
        "timestamp": float(msg.get("timestamp", 0.0)),
    }


def compute_reply_recipient(thread_messages: list[dict[str, Any]], owner_email: str = "") -> dict[str, Any]:
    """Compute exact safe reply recipient deterministically by code from thread headers."""
    owner_low = owner_email.strip().lower()
    for msg in reversed(thread_messages):
        san = sanitize_message_payload(msg)
        sender = san["from_addr"]
        if not sender:
            continue
        if owner_low and sender == owner_low:
            continue
        # Only use Reply-To if Reply-To domain matches From domain, else flag mismatch & stay with From
        chosen = sender
        mismatch = False
        if san["reply_to_addr"]:
            from_dom = sender.split("@", 1)[-1]
            rep_dom = san["reply_to_addr"].split("@", 1)[-1]
            if from_dom == rep_dom:
                chosen = san["reply_to_addr"]
            else:
                mismatch = True
        return {
            "recipient": chosen,
            "from_addr": sender,
            "reply_to_mismatch": mismatch,
            "in_reply_to": san["message_id_header"],
            "references": " ".join(x for x in (san["references"], san["message_id_header"]) if x).strip(),
            "subject": san["subject"] if san["subject"].lower().startswith("re:") else f"Re: {san['subject']}",
        }
    return {"recipient": "", "error": "No valid non-self sender found in thread"}
