"""Local SQLite Harness Memory, Draft Memory, Aliases, Reminders, and Audit Log."""

from __future__ import annotations

import json
import sqlite3
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from core.config import ROOT_DIR, load_config


def nfc(text: str) -> str:
    """Normalize Unicode text to NFC (critical for Malayalam script consistency)."""
    return unicodedata.normalize("NFC", text)


class OryonMemory:
    """Thread-safe local SQLite store for ORYON harness memory, draft memory, and audit logs."""

    def __init__(self, db_path: Path | None = None) -> None:
        if db_path is None:
            cfg = load_config()
            rel = cfg.get("memory", {}).get("sqlite_path", "data/oryon.db")
            db_path = ROOT_DIR / rel
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS aliases (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,          -- 'app' | 'contact'
                    alias TEXT NOT NULL,         -- NFC normalized spoken/script form
                    target TEXT NOT NULL,        -- canonical app/contact identifier
                    language TEXT DEFAULT 'auto',
                    created_at REAL NOT NULL,
                    UNIQUE(kind, alias)
                );

                CREATE TABLE IF NOT EXISTS pronunciations (
                    pattern TEXT PRIMARY KEY,
                    replacement TEXT NOT NULL,
                    language TEXT DEFAULT 'auto',
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    due_at REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending', -- pending | triggered | dismissed
                    language TEXT DEFAULT 'en',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    user_text TEXT NOT NULL,
                    assistant_text TEXT NOT NULL,
                    language TEXT NOT NULL,
                    timings_json TEXT NOT NULL DEFAULT '{}',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS harness_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    namespace TEXT NOT NULL,     -- 'user' | 'system' | 'workflow' | 'benchmark'
                    mem_key TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    updated_at REAL NOT NULL,
                    UNIQUE(namespace, mem_key)
                );

                CREATE TABLE IF NOT EXISTS draft_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    draft_text TEXT NOT NULL,
                    score REAL NOT NULL DEFAULT 0.0,
                    latency_ms REAL NOT NULL DEFAULT 0.0,
                    selected INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tier INTEGER NOT NULL,
                    tool_name TEXT NOT NULL,
                    args_json TEXT NOT NULL,
                    status TEXT NOT NULL,        -- executed | blocked | confirmed | rejected | error
                    result_summary TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL
                );
                """
            )
            self._seed_defaults(conn)

    def _seed_defaults(self, conn: sqlite3.Connection) -> None:
        now = time.time()
        default_aliases = [
            ("app", nfc("യൂട്യൂബ്"), "youtube", "ml"),
            ("app", nfc("വാട്സ്ആപ്പ്"), "whatsapp", "ml"),
            ("app", nfc("വാട്ട്സ്ആപ്പ്"), "whatsapp", "ml"),
            ("app", nfc("ക്രോം"), "chrome", "ml"),
            ("app", nfc("എഡ്ജ്"), "msedge", "ml"),
            ("app", nfc("നോട്ട്പാഡ്"), "notepad", "ml"),
            ("app", nfc("കാൽക്കുലേറ്റർ"), "calc", "ml"),
            ("app", nfc("സെറ്റിംഗ്സ്"), "ms-settings:", "ml"),
            ("app", "youtube", "youtube", "en"),
            ("app", "whatsapp", "whatsapp", "en"),
        ]
        for kind, alias, target, lang in default_aliases:
            conn.execute(
                """
                INSERT OR IGNORE INTO aliases (kind, alias, target, language, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (kind, nfc(alias), nfc(target), lang, now),
            )

    # ---- Preferences ----
    def set_pref(self, key: str, value: Any) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO preferences (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                """,
                (key, json.dumps(value, ensure_ascii=False), time.time()),
            )

    def get_pref(self, key: str, default: Any = None) -> Any:
        with self._conn() as conn:
            row = conn.execute("SELECT value FROM preferences WHERE key=?", (key,)).fetchone()
            if not row:
                return default
            try:
                return json.loads(row["value"])
            except json.JSONDecodeError:
                return row["value"]

    # ---- Aliases & Pronunciations ----
    def add_alias(self, kind: str, alias: str, target: str, language: str = "auto") -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO aliases (kind, alias, target, language, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(kind, alias) DO UPDATE SET target=excluded.target, language=excluded.language
                """,
                (kind, nfc(alias.strip().lower()), nfc(target.strip()), language, time.time()),
            )

    def list_aliases(self, kind: str | None = None) -> list[dict[str, Any]]:
        with self._conn() as conn:
            if kind:
                rows = conn.execute("SELECT * FROM aliases WHERE kind=? ORDER BY alias", (kind,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM aliases ORDER BY kind, alias").fetchall()
            return [dict(r) for r in rows]

    def set_pronunciation(self, pattern: str, replacement: str, language: str = "auto") -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO pronunciations (pattern, replacement, language, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(pattern) DO UPDATE SET replacement=excluded.replacement, language=excluded.language, updated_at=excluded.updated_at
                """,
                (nfc(pattern), nfc(replacement), language, time.time()),
            )

    def list_pronunciations(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM pronunciations ORDER BY pattern").fetchall()]

    # ---- Reminders ----
    def add_reminder(self, title: str, due_at: float, language: str = "en") -> int:
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO reminders (title, due_at, status, language, created_at)
                VALUES (?, ?, 'pending', ?, ?)
                """,
                (nfc(title), due_at, language, time.time()),
            )
            return int(cur.lastrowid)

    def list_reminders(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._conn() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM reminders WHERE status=? ORDER BY due_at ASC", (status,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM reminders ORDER BY due_at ASC").fetchall()
            return [dict(r) for r in rows]

    def update_reminder_status(self, reminder_id: int, status: str) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE reminders SET status=? WHERE id=?", (status, reminder_id))

    # ---- Conversations ----
    def add_turn(
        self,
        session_id: str,
        user_text: str,
        assistant_text: str,
        language: str,
        timings: dict[str, Any] | None = None,
    ) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO conversations (session_id, user_text, assistant_text, language, timings_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    nfc(user_text),
                    nfc(assistant_text),
                    language,
                    json.dumps(timings or {}, ensure_ascii=False),
                    time.time(),
                ),
            )
            return int(cur.lastrowid)

    def recent_turns(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM conversations ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    # ---- Harness Memory & Draft Memory ----
    def put_harness_memory(
        self, namespace: str, mem_key: str, content: str, metadata: dict[str, Any] | None = None
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO harness_memory (namespace, mem_key, content, metadata_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(namespace, mem_key) DO UPDATE SET
                    content=excluded.content,
                    metadata_json=excluded.metadata_json,
                    updated_at=excluded.updated_at
                """,
                (
                    namespace,
                    nfc(mem_key),
                    nfc(content),
                    json.dumps(metadata or {}, ensure_ascii=False),
                    time.time(),
                ),
            )

    def get_harness_memory(self, namespace: str | None = None) -> list[dict[str, Any]]:
        with self._conn() as conn:
            if namespace:
                rows = conn.execute(
                    "SELECT * FROM harness_memory WHERE namespace=? ORDER BY updated_at DESC",
                    (namespace,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM harness_memory ORDER BY updated_at DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def add_draft(
        self,
        task_id: str,
        prompt: str,
        model_name: str,
        draft_text: str,
        score: float = 0.0,
        latency_ms: float = 0.0,
        selected: bool = False,
        notes: str = "",
    ) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO draft_memory
                (task_id, prompt, model_name, draft_text, score, latency_ms, selected, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    nfc(prompt),
                    model_name,
                    nfc(draft_text),
                    score,
                    latency_ms,
                    1 if selected else 0,
                    nfc(notes),
                    time.time(),
                ),
            )
            return int(cur.lastrowid)

    def list_drafts(self, task_id: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        with self._conn() as conn:
            if task_id:
                rows = conn.execute(
                    "SELECT * FROM draft_memory WHERE task_id=? ORDER BY score DESC, id DESC LIMIT ?",
                    (task_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM draft_memory ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            return [dict(r) for r in rows]

    # ---- Audit Log ----
    def log_audit(
        self, tier: int, tool_name: str, args: dict[str, Any], status: str, result_summary: str = ""
    ) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO audit_log (tier, tool_name, args_json, status, result_summary, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    tier,
                    tool_name,
                    json.dumps(args, ensure_ascii=False),
                    status,
                    nfc(result_summary[:1000]),
                    time.time(),
                ),
            )
            return int(cur.lastrowid)

    def list_audit(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # ---- Export / Delete ----
    def export_all(self) -> dict[str, Any]:
        tables = [
            "preferences",
            "aliases",
            "pronunciations",
            "reminders",
            "conversations",
            "harness_memory",
            "draft_memory",
            "audit_log",
        ]
        out: dict[str, Any] = {}
        with self._conn() as conn:
            for t in tables:
                out[t] = [dict(r) for r in conn.execute(f"SELECT * FROM {t}").fetchall()]
        return out

    def delete_all(self) -> None:
        tables = [
            "preferences",
            "aliases",
            "pronunciations",
            "reminders",
            "conversations",
            "harness_memory",
            "draft_memory",
            "audit_log",
        ]
        with self._conn() as conn:
            for t in tables:
                conn.execute(f"DELETE FROM {t}")
            self._seed_defaults(conn)
