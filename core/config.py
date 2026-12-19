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


from core.platform import get_secret


def get_hf_token() -> str | None:
    """Return HF_TOKEN from env, Secret Service keyring, or Windows User Env without logging it."""
    return get_secret("HF_TOKEN", env_var="HF_TOKEN", check_windows_registry=True)
