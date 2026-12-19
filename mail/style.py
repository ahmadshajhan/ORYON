"""Local BM25/TF-IDF style retrieval over owner's sent emails (zero VRAM overhead)."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from core.memory import OryonMemory, nfc
from mail.sanitize import detect_text_language


_TOKEN_RE = re.compile(r"[\w\u0D00-\u0D7F]+", re.UNICODE)


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(nfc(text or "")) if len(t) > 1]


class LocalMailStyleIndex:
    """Indexes sent replies locally and retrieves closest stylistic examples via BM25."""

    def __init__(self, memory: OryonMemory) -> None:
        self.memory = memory

    def index_sent_email(self, message_id: str, to_addr: str, subject: str, body_text: str) -> None:
        clean = nfc(body_text.strip())
        if not clean:
            return
        domain = to_addr.split("@", 1)[-1].lower() if "@" in to_addr else ""
        lang = detect_text_language(f"{subject}\n{clean}")
        self.memory.upsert_style_doc(
            message_id=message_id,
            recipient_domain=domain,
            language=lang,
            subject=subject,
            body_text=clean,
        )

    def retrieve_examples(
        self,
        subject: str,
        body_text: str,
        recipient_domain: str = "",
        language: str | None = None,
        k: int = 3,
    ) -> list[dict[str, Any]]:
        """Return up to k past sent replies matching topic/language/domain via BM25."""
        lang = language or detect_text_language(f"{subject}\n{body_text}")
        docs = self.memory.list_style_docs(language=lang, limit=250)
        if not docs:
            docs = self.memory.list_style_docs(language=None, limit=250)
        if not docs:
            return []

        q_tokens = _tokenize(f"{subject} {body_text}")
        if not q_tokens:
            return docs[:k]

        tokenized_docs = [_tokenize(f"{d['subject']} {d['body_text']}") for d in docs]
        n_docs = len(docs)
        avg_dl = sum(len(td) for td in tokenized_docs) / max(1, n_docs)

        df: Counter[str] = Counter()
        for td in tokenized_docs:
            df.update(set(td))

        k1 = 1.5
        b = 0.75
        scored: list[tuple[float, dict[str, Any]]] = []
        for doc, td in zip(docs, tokenized_docs):
            tf = Counter(td)
            dl = len(td) or 1
            score = 0.0
            for qt in q_tokens:
                if qt not in tf:
                    continue
                idf = math.log((n_docs - df[qt] + 0.5) / (df[qt] + 0.5) + 1.0)
                f = tf[qt]
                score += idf * ((f * (k1 + 1)) / (f + k1 * (1 - b + b * (dl / max(1.0, avg_dl)))))
            if recipient_domain and doc.get("recipient_domain") == recipient_domain.lower():
                score += 0.5
            scored.append((score, doc))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [d for _, d in scored[:k]]
