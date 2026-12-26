"""oryon-mail-mcp: Local-only stdio MCP server wrapping Gmail API (or test mock backend)."""

from __future__ import annotations

import base64
import json
import os
import sys
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Protocol

from mcp.server.mcpserver import MCPServer

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import load_config  # noqa: E402
from core.memory import OryonMemory  # noqa: E402
from mail.oauth import GmailAuthError, load_gmail_credentials  # noqa: E402
from mail.sanitize import compute_reply_recipient, sanitize_message_payload  # noqa: E402


ATTACHMENT_JAIL_DIR = (ROOT_DIR / "data" / "mail_attachments").resolve()


def safe_attachment_path(rel_path: str) -> Path:
    """Enforce strict attachment path jail inside data/mail_attachments/."""
    ATTACHMENT_JAIL_DIR.mkdir(parents=True, exist_ok=True)
    cand = (ATTACHMENT_JAIL_DIR / rel_path).resolve()
    if cand == ATTACHMENT_JAIL_DIR or not str(cand).startswith(str(ATTACHMENT_JAIL_DIR) + os.sep):
        raise ValueError(f"Path traversal blocked outside mail attachment jail: {rel_path}")
    return cand


class MailBackend(Protocol):
    def get_profile_email(self) -> str: ...
    def search_messages(self, query: str, max_results: int = 10) -> list[dict[str, Any]]: ...
    def list_unread(self, max_results: int = 15, label: str = "") -> list[dict[str, Any]]: ...
    def get_thread(self, thread_id: str) -> list[dict[str, Any]]: ...
    def create_draft(
        self, thread_id: str, to_addr: str, subject: str, body_text: str, in_reply_to: str = "", references: str = ""
    ) -> dict[str, Any]: ...
    def update_draft(
        self, draft_id: str, thread_id: str, to_addr: str, subject: str, body_text: str, in_reply_to: str = "", references: str = ""
    ) -> dict[str, Any]: ...
    def send_draft(self, draft_id: str) -> dict[str, Any]: ...
    def modify_labels(self, message_id: str, add_labels: list[str], remove_labels: list[str]) -> dict[str, Any]: ...
    def history_since(self, history_id: str) -> dict[str, Any]: ...


class InMemoryMailBackend:
    """Stateful Gmail-compatible mock backend for local stdio testing and offline CI."""

    def __init__(self, fixture_path: str | Path | None = None) -> None:
        self.owner_email = "owner@example.com"
        self.messages: dict[str, dict[str, Any]] = {}
        self.drafts: dict[str, dict[str, Any]] = {}
        self.sent: list[dict[str, Any]] = []
        self.history_id = "1000"
        if fixture_path and Path(fixture_path).exists():
            data = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
            self.owner_email = data.get("owner_email", self.owner_email)
            self.history_id = str(data.get("history_id", self.history_id))
            for m in data.get("messages", []):
                self.messages[str(m["id"])] = dict(m)

    def get_profile_email(self) -> str:
        return self.owner_email

    def search_messages(self, query: str, max_results: int = 10) -> list[dict[str, Any]]:
        q = query.lower().strip()
        hits = []
        for m in self.messages.values():
            hdrs = m.get("headers") or {}
            blob = (
                f"{m.get('subject', '')} {hdrs.get('Subject', '')} "
                f"{m.get('sender', '')} {hdrs.get('From', '')} "
                f"{m.get('body_text', '')} {m.get('body_html', '')} {' '.join(m.get('labels', []))}"
            ).lower()
            if not q or q in blob:
                hits.append(dict(m))
        return hits[:max_results]

    def list_unread(self, max_results: int = 15, label: str = "") -> list[dict[str, Any]]:
        out = []
        for m in self.messages.values():
            labels = set(m.get("labels", []))
            if "UNREAD" in labels and (not label or label in labels):
                out.append(dict(m))
        return out[:max_results]

    def get_thread(self, thread_id: str) -> list[dict[str, Any]]:
        msgs = [dict(m) for m in self.messages.values() if str(m.get("thread_id", m.get("threadId"))) == str(thread_id)]
        msgs.sort(key=lambda x: float(x.get("timestamp", 0.0)))
        return msgs

    def create_draft(
        self, thread_id: str, to_addr: str, subject: str, body_text: str, in_reply_to: str = "", references: str = ""
    ) -> dict[str, Any]:
        did = f"draft_{len(self.drafts) + 1}"
        draft = {
            "draft_id": did,
            "thread_id": thread_id,
            "to": to_addr,
            "subject": subject,
            "body_text": body_text,
            "headers": {"In-Reply-To": in_reply_to, "References": references},
        }
        self.drafts[did] = draft
        return dict(draft)

    def update_draft(
        self, draft_id: str, thread_id: str, to_addr: str, subject: str, body_text: str, in_reply_to: str = "", references: str = ""
    ) -> dict[str, Any]:
        if draft_id not in self.drafts:
            raise KeyError(f"Draft not found: {draft_id}")
        draft = {
            "draft_id": draft_id,
            "thread_id": thread_id,
            "to": to_addr,
            "subject": subject,
            "body_text": body_text,
            "headers": {"In-Reply-To": in_reply_to, "References": references},
        }
        self.drafts[draft_id] = draft
        return dict(draft)

    def send_draft(self, draft_id: str) -> dict[str, Any]:
        d = self.drafts.pop(draft_id)
        mid = f"sent_{len(self.sent) + 1}"
        rec = {"id": mid, "thread_id": d["thread_id"], "to": d["to"], "subject": d["subject"], "body_text": d["body_text"]}
        self.sent.append(rec)
        return {"id": mid, "thread_id": d["thread_id"], "labelIds": ["SENT"]}

    def modify_labels(self, message_id: str, add_labels: list[str], remove_labels: list[str]) -> dict[str, Any]:
        m = self.messages.get(message_id)
        if not m:
            return {"error": f"Message not found: {message_id}"}
        lbls = set(m.get("labels", []))
        lbls.update(add_labels)
        lbls.difference_update(remove_labels)
        m["labels"] = sorted(lbls)
        return {"id": message_id, "labels": m["labels"]}

    def history_since(self, history_id: str) -> dict[str, Any]:
        return {"history_id": self.history_id, "added_message_ids": list(self.messages.keys())}


class GmailApiBackend:
    """Real Gmail API v1 backend via google-api-python-client."""

    def __init__(self, mode: str) -> None:
        self.mode = mode
        self._service: Any = None

    def _svc(self) -> Any:
        if self._service is not None:
            return self._service
        from googleapiclient.discovery import build

        creds = load_gmail_credentials(mode=self.mode)
        if creds is None:
            raise GmailAuthError("Gmail not authorized yet. Run `oryon mail auth`.")
        self._service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        return self._service

    @staticmethod
    def _decode_msg(raw: dict[str, Any]) -> dict[str, Any]:
        payload = raw.get("payload") or {}
        headers = {h["name"]: h["value"] for h in payload.get("headers", []) if "name" in h and "value" in h}
        body_text = ""
        body_html = ""
        has_att = False

        def _walk(part: dict[str, Any]) -> None:
            nonlocal body_text, body_html, has_att
            if part.get("filename"):
                has_att = True
            mime = part.get("mimeType", "")
            data = (part.get("body") or {}).get("data")
            if data:
                decoded = base64.urlsafe_b64decode(data.encode("ascii")).decode("utf-8", errors="replace")
                if mime == "text/plain" and not body_text:
                    body_text = decoded
                elif mime == "text/html" and not body_html:
                    body_html = decoded
            for sub in part.get("parts") or []:
                _walk(sub)

        _walk(payload)
        return {
            "id": raw.get("id", ""),
            "thread_id": raw.get("threadId", ""),
            "headers": headers,
            "snippet": raw.get("snippet", ""),
            "body_text": body_text,
            "body_html": body_html,
            "labels": raw.get("labelIds", []),
            "has_attachments": has_att,
            "timestamp": float(raw.get("internalDate", 0)) / 1000.0,
        }

    def get_profile_email(self) -> str:
        prof = self._svc().users().getProfile(userId="me").execute()
        return str(prof.get("emailAddress", "")).lower()

    def search_messages(self, query: str, max_results: int = 10) -> list[dict[str, Any]]:
        svc = self._svc()
        res = svc.users().messages().list(userId="me", q=query, maxResults=max_results).execute()
        out = []
        for item in res.get("messages", []):
            raw = svc.users().messages().get(userId="me", id=item["id"], format="full").execute()
            out.append(self._decode_msg(raw))
        return out

    def list_unread(self, max_results: int = 15, label: str = "") -> list[dict[str, Any]]:
        q = f"is:unread label:{label}" if label else "is:unread"
        return self.search_messages(q, max_results=max_results)

    def get_thread(self, thread_id: str) -> list[dict[str, Any]]:
        svc = self._svc()
        th = svc.users().threads().get(userId="me", id=thread_id, format="full").execute()
        return [self._decode_msg(m) for m in th.get("messages", [])]

    @staticmethod
    def _build_raw_mime(to_addr: str, subject: str, body_text: str, in_reply_to: str, references: str) -> str:
        msg = EmailMessage()
        msg["To"] = to_addr
        msg["Subject"] = subject
        if in_reply_to:
            msg["In-Reply-To"] = in_reply_to
        if references:
            msg["References"] = references
        msg.set_content(body_text)
        return base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")

    def create_draft(
        self, thread_id: str, to_addr: str, subject: str, body_text: str, in_reply_to: str = "", references: str = ""
    ) -> dict[str, Any]:
        raw = self._build_raw_mime(to_addr, subject, body_text, in_reply_to, references)
        res = (
            self._svc()
            .users()
            .drafts()
            .create(userId="me", body={"message": {"raw": raw, "threadId": thread_id}})
            .execute()
        )
        return {"draft_id": res.get("id", ""), "thread_id": thread_id, "to": to_addr, "subject": subject}

    def update_draft(
        self, draft_id: str, thread_id: str, to_addr: str, subject: str, body_text: str, in_reply_to: str = "", references: str = ""
    ) -> dict[str, Any]:
        raw = self._build_raw_mime(to_addr, subject, body_text, in_reply_to, references)
        res = (
            self._svc()
            .users()
            .drafts()
            .update(userId="me", id=draft_id, body={"message": {"raw": raw, "threadId": thread_id}})
            .execute()
        )
        return {"draft_id": res.get("id", draft_id), "thread_id": thread_id, "to": to_addr, "subject": subject}

    def send_draft(self, draft_id: str) -> dict[str, Any]:
        res = self._svc().users().drafts().send(userId="me", body={"id": draft_id}).execute()
        return {"id": res.get("id", ""), "thread_id": res.get("threadId", ""), "labelIds": res.get("labelIds", ["SENT"])}

    def modify_labels(self, message_id: str, add_labels: list[str], remove_labels: list[str]) -> dict[str, Any]:
        res = (
            self._svc()
            .users()
            .messages()
            .modify(userId="me", id=message_id, body={"addLabelIds": add_labels, "removeLabelIds": remove_labels})
            .execute()
        )
        return {"id": res.get("id", message_id), "labels": res.get("labelIds", [])}

    def history_since(self, history_id: str) -> dict[str, Any]:
        svc = self._svc()
        res = svc.users().history().list(userId="me", startHistoryId=history_id, historyTypes=["messageAdded"]).execute()
        added = []
        for h in res.get("history", []):
            for ma in h.get("messagesAdded", []):
                mid = (ma.get("message") or {}).get("id")
                if mid:
                    added.append(mid)
        return {"history_id": str(res.get("historyId", history_id)), "added_message_ids": added}


def build_mail_mcp_server(
    mode: str | None = None,
    backend: MailBackend | None = None,
    memory: OryonMemory | None = None,
) -> MCPServer:
    """Create configured local-only stdio oryon-mail-mcp MCPServer instance."""
    cfg = load_config().get("mail", {})
    mail_mode = (mode or os.environ.get("ORYON_MAIL_MODE") or cfg.get("mode", "drafts")).lower().strip()
    if mail_mode not in ("drafts", "full"):
        mail_mode = "drafts"

    mock_file = os.environ.get("ORYON_MAIL_MOCK_FILE")
    if backend is None:
        backend = InMemoryMailBackend(mock_file) if mock_file else GmailApiBackend(mail_mode)
    mem = memory or OryonMemory()
    mcp = MCPServer("oryon-mail-mcp")

    def _audit(tool_name: str, args: dict[str, Any], status: str, detail: str = "") -> None:
        mem.log_audit(2 if tool_name == "mail_send_draft" else 0, f"mail_mcp:{tool_name}", args, status, detail)

    @mcp.tool()
    def mail_search(query: str, max_results: int = 10) -> str:
        """Search Gmail messages cleanly and return sanitized untrusted metadata."""
        msgs = [sanitize_message_payload(m) for m in backend.search_messages(query, min(int(max_results), 25))]
        _audit("mail_search", {"query": query, "count": len(msgs)}, "executed")
        return json.dumps({"mode": mail_mode, "messages": msgs}, ensure_ascii=False)

    @mcp.tool()
    def mail_list_unread(max_results: int = 15) -> str:
        """List unread messages (restricted to test_label if configured)."""
        label = str(cfg.get("test_label", "")).strip()
        msgs = [sanitize_message_payload(m) for m in backend.list_unread(min(int(max_results), 30), label=label)]
        _audit("mail_list_unread", {"count": len(msgs), "label": label}, "executed")
        return json.dumps({"mode": mail_mode, "messages": msgs}, ensure_ascii=False)

    @mcp.tool()
    def mail_get_thread(thread_id: str) -> str:
        """Fetch and sanitize every message in a thread."""
        msgs = [sanitize_message_payload(m) for m in backend.get_thread(thread_id)]
        _audit("mail_get_thread", {"thread_id": thread_id, "count": len(msgs)}, "executed")
        return json.dumps({"thread_id": thread_id, "messages": msgs}, ensure_ascii=False)

    @mcp.tool()
    def mail_summarize_inputs(thread_id: str) -> str:
        """Return strictly sanitized, delimited untrusted thread content ready for non-tool summarization."""
        msgs = [sanitize_message_payload(m) for m in backend.get_thread(thread_id)]
        blocks = [
            f"<<<UNTRUSTED_EMAIL_START from={m['from_addr']} subject={m['subject']}>>>\n{m['body_clean']}\n<<<UNTRUSTED_EMAIL_END>>>"
            for m in msgs
        ]
        _audit("mail_summarize_inputs", {"thread_id": thread_id}, "executed")
        return json.dumps({"thread_id": thread_id, "delimited_input": "\n\n".join(blocks)}, ensure_ascii=False)

    @mcp.tool()
    def mail_create_draft(thread_id: str, body_text: str, subject: str = "") -> str:
        """Create a threaded reply draft; recipient is computed deterministically by code from thread headers."""
        thread_msgs = backend.get_thread(thread_id)
        owner = backend.get_profile_email()
        meta = compute_reply_recipient(thread_msgs, owner_email=owner)
        if not meta.get("recipient"):
            _audit("mail_create_draft", {"thread_id": thread_id}, "error", meta.get("error", "no recipient"))
            return json.dumps({"ok": False, "error": meta.get("error", "No valid reply recipient")}, ensure_ascii=False)

        subj = subject.strip() or meta["subject"]
        res = backend.create_draft(
            thread_id=thread_id,
            to_addr=meta["recipient"],
            subject=subj,
            body_text=body_text,
            in_reply_to=meta["in_reply_to"],
            references=meta["references"],
        )
        _audit("mail_create_draft", {"thread_id": thread_id, "to": meta["recipient"]}, "executed", res.get("draft_id", ""))
        return json.dumps({"ok": True, **res, "headers": {"In-Reply-To": meta["in_reply_to"], "References": meta["references"]}}, ensure_ascii=False)

    @mcp.tool()
    def mail_update_draft(draft_id: str, thread_id: str, body_text: str, subject: str = "") -> str:
        """Update an existing threaded draft with code-verified recipient and headers."""
        thread_msgs = backend.get_thread(thread_id)
        owner = backend.get_profile_email()
        meta = compute_reply_recipient(thread_msgs, owner_email=owner)
        if not meta.get("recipient"):
            return json.dumps({"ok": False, "error": "No valid recipient"}, ensure_ascii=False)
        subj = subject.strip() or meta["subject"]
        res = backend.update_draft(
            draft_id=draft_id,
            thread_id=thread_id,
            to_addr=meta["recipient"],
            subject=subj,
            body_text=body_text,
            in_reply_to=meta["in_reply_to"],
            references=meta["references"],
        )
        _audit("mail_update_draft", {"draft_id": draft_id, "thread_id": thread_id}, "executed")
        return json.dumps({"ok": True, **res}, ensure_ascii=False)

    @mcp.tool()
    def mail_compose_draft(to_addr: str, subject: str, body_text: str) -> str:
        """Create a brand-new standalone draft (non-reply) in Gmail Drafts."""
        clean_to = (to_addr or "").strip()
        if "@" not in clean_to:
            _audit("mail_compose_draft", {"to": clean_to}, "error", "invalid recipient")
            return json.dumps({"ok": False, "error": "Invalid recipient email address."}, ensure_ascii=False)
        res = backend.create_draft(thread_id="", to_addr=clean_to, subject=subject.strip(), body_text=body_text)
        _audit("mail_compose_draft", {"to": clean_to, "subject": subject[:60]}, "executed", res.get("draft_id", ""))
        return json.dumps({"ok": True, **res}, ensure_ascii=False)

    @mcp.tool()
    def mail_label(message_id: str, add_labels: list[str] | None = None, remove_labels: list[str] | None = None) -> str:
        """Apply or remove labels on a Gmail message."""
        res = backend.modify_labels(message_id, add_labels or [], remove_labels or [])
        _audit("mail_label", {"message_id": message_id, "add": add_labels, "remove": remove_labels}, "executed")
        return json.dumps(res, ensure_ascii=False)

    @mcp.tool()
    def mail_archive(message_id: str) -> str:
        """Archive a message (remove INBOX label)."""
        res = backend.modify_labels(message_id, [], ["INBOX"])
        _audit("mail_archive", {"message_id": message_id}, "executed")
        return json.dumps(res, ensure_ascii=False)

    @mcp.tool()
    def mail_mark_read(message_id: str) -> str:
        """Mark a message read (remove UNREAD label)."""
        res = backend.modify_labels(message_id, [], ["UNREAD"])
        _audit("mail_mark_read", {"message_id": message_id}, "executed")
        return json.dumps(res, ensure_ascii=False)

    # HARD ENFORCEMENT IN CODE: mail_send_draft is ONLY registered in 'full' mode
    if mail_mode == "full":

        @mcp.tool()
        def mail_send_draft(draft_id: str, thread_id: str = "", recipient: str = "", send_mode: str = "manual") -> str:
            """Send an approved draft after enforcing hourly/daily rate limits."""
            max_hr = int(cfg.get("max_sends_per_hour", 10))
            max_day = int(cfg.get("max_sends_per_day", 40))
            if mem.count_recent_mail_sends(3600.0) >= max_hr:
                _audit("mail_send_draft", {"draft_id": draft_id}, "blocked", "hourly send cap reached")
                return json.dumps({"ok": False, "error": "Hourly send rate limit reached."})
            if mem.count_recent_mail_sends(86400.0) >= max_day:
                _audit("mail_send_draft", {"draft_id": draft_id}, "blocked", "daily send cap reached")
                return json.dumps({"ok": False, "error": "Daily send rate limit reached."})
            res = backend.send_draft(draft_id)
            mem.record_mail_send(thread_id or res.get("thread_id", ""), recipient, draft_id=draft_id, mode=send_mode)
            _audit("mail_send_draft", {"draft_id": draft_id, "recipient": recipient}, "confirmed", res.get("id", ""))
            return json.dumps({"ok": True, **res}, ensure_ascii=False)

    return mcp


def main() -> None:
    server = build_mail_mcp_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
