"""Configuration and secure environment helpers for ORYON."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
import yaml


ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config.yaml"
GESTURES_PATH = ROOT_DIR / "gestures.yaml"


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data if isinstance(data, dict) else {}


def load_config() -> dict[str, Any]:
    return load_yaml(CONFIG_PATH)


def load_gestures_config() -> dict[str, Any]:
    return load_yaml(GESTURES_PATH)


def get_hf_token() -> str | None:
    """Return HF_TOKEN from process env or Windows User Environment without logging it."""
    tok = os.environ.get("HF_TOKEN")
    if tok:
        return tok.strip()
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
                val, _ = winreg.QueryValueEx(key, "HF_TOKEN")
                if isinstance(val, str) and val.strip():
                    return val.strip()
        except OSError:
            pass
    return None
