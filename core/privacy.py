"""UI Privacy Sweep helpers: strip model, vendor, library, and runtime names outside dev_mode."""

from __future__ import annotations

import copy
import re
from typing import Any


BANNED_UI_TERMS: tuple[str, ...] = (
    # Models
    "gemma",
    "gemma4",
    "qwen",
    "qwen3",
    "indicf5",
    "indic-conformer",
    "conformer",
    "kokoro",
    "whisper",
    "faster-whisper",
    "silero",
    "openwakeword",
    "llama",
    "mistral",
    "claude",
    "gpt-4",
    "gpt-3",
    "chatgpt",
    "gemini",
    # Runtimes & libraries
    "ollama",
    "litellm",
    "pytorch",
    "torch",
    "sympy",
    "numpy",
    "scipy",
    "mediapipe",
    "three.js",
    "threejs",
    "katex",
    "fastapi",
    "uvicorn",
    "vocos",
    "tensorflow",
    "langchain",
    "sqlite",
    "espeak",
    "spacy",
    "onnx",
    "triton",
    "pynvml",
    "pywinauto",
    "sounddevice",
    # Vendors & clouds
    "nvidia",
    "geforce",
    "rtx",
    "cuda",
    "huggingface",
    "hugging face",
    "openai",
    "anthropic",
    "google",
    "microsoft",
    "skydrive",
)

_TERM_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(t) for t in sorted(BANNED_UI_TERMS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

_CANDIDATE_MAP: dict[str, str] = {}


def _anonymize_model_label(model_name: str) -> str:
    if model_name not in _CANDIDATE_MAP:
        idx = len(_CANDIDATE_MAP) + 1
        _CANDIDATE_MAP[model_name] = f"CORE PROFILE {chr(64 + idx) if idx <= 26 else idx}"
    return _CANDIDATE_MAP[model_name]


def find_banned_terms(text: str) -> list[str]:
    """Return sorted unique banned terms detected in UI-visible text."""
    return sorted({m.group(0).lower() for m in _TERM_PATTERN.finditer(text or "")})


def sanitize_ui_text(text: str, dev_mode: bool = False) -> str:
    """Replace any internal model, library, or vendor name with generic labels when dev_mode is off."""
    if dev_mode or not text:
        return text

    def _repl(match: re.Match[str]) -> str:
        tok = match.group(0).lower()
        if tok in ("nvidia", "geforce", "rtx", "cuda"):
            return "GPU"
        if tok in ("gemma", "gemma4", "ollama", "litellm", "llama", "qwen", "gpt-4", "gpt-3", "claude", "gemini", "mistral"):
            return "CORE"
        if tok in ("indicf5", "qwen3", "kokoro", "vocos", "espeak"):
            return "VOICE"
        if tok in ("indic-conformer", "conformer", "whisper", "faster-whisper", "silero", "openwakeword"):
            return "EARS"
        if tok in ("mediapipe",):
            return "VISION"
        if tok in ("katex", "sympy", "numpy", "scipy"):
            return "MATH ENGINE"
        if tok in ("skydrive",):
            return "VAULT"
        return "SUBSYSTEM"

    return _TERM_PATTERN.sub(_repl, text)


def sanitize_ui_payload(data: Any, dev_mode: bool = False) -> Any:
    """Recursively scrub internal runtime/model/vendor identifiers from JSON payloads sent to UI."""
    if dev_mode:
        return data
    obj = copy.deepcopy(data)

    def _scrub(node: Any) -> Any:
        if isinstance(node, dict):
            cleaned: dict[str, Any] = {}
            for k, v in node.items():
                if k == "name" and "vram_used_mb" in node:
                    cleaned["accelerator"] = "GPU"
                    continue
                if k == "model_name" and isinstance(v, str):
                    cleaned[k] = _anonymize_model_label(v)
                    continue
                if k in ("text", "user_text", "assistant_text", "message", "title", "detail", "error", "notes", "result_summary", "summary") and isinstance(v, str):
                    cleaned[k] = sanitize_ui_text(v, dev_mode=False)
                    continue
                cleaned[k] = _scrub(v)
            return cleaned
        if isinstance(node, list):
            return [_scrub(x) for x in node]
        return node

    return _scrub(obj)
