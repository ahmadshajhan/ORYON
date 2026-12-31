"""Regression test for AUDIT #17: forbid silent `except Exception: pass/continue` blocks."""

from __future__ import annotations

import ast
import pathlib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _find_silent_exception_handlers() -> list[str]:
    hits: list[str] = []
    for folder in ("core", "tools", "llm", "tts", "mail"):
        target = REPO_ROOT / folder
        if not target.exists():
            continue
        for py in sorted(target.rglob("*.py")):
            tree = ast.parse(py.read_text(encoding="utf-8", errors="replace"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.ExceptHandler):
                    continue
                if len(node.body) != 1 or not isinstance(node.body[0], (ast.Pass, ast.Continue)):
                    continue
                exc_name = ast.unparse(node.type) if node.type is not None else "bare"
                if "Exception" in exc_name or exc_name == "bare":
                    hits.append(f"{py.relative_to(REPO_ROOT)}:{node.lineno} ({exc_name})")
    return hits


def test_no_silent_broad_except_blocks() -> None:
    hits = _find_silent_exception_handlers()
    assert not hits, "Silent broad except handlers found (log instead of pass/continue):\n  " + "\n  ".join(hits)
