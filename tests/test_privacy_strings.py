"""Build-time UI Privacy Scanner: forbids model, vendor, library, and runtime names outside dev_mode."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.app import app
from core.auth import get_session_token  # noqa: E402
from core.privacy import BANNED_UI_TERMS, find_banned_terms, sanitize_ui_payload, sanitize_ui_text  # noqa: E402


MULTILINE_IMPORT_RE = re.compile(
    r"^\s*(?:import|export)\s+(?:type\s+)?(?:\*|\{[\s\S]*?\}|[A-Za-z0-9_$]+)?(?:\s*,\s*\{[\s\S]*?\})?\s*(?:as\s+[A-Za-z0-9_$]+\s*)?\bfrom\s+['\"][^'\"]+['\"];?",
    re.MULTILINE,
)
BARE_IMPORT_RE = re.compile(r"^\s*(?:import|@import)\s+['\"][^'\"]+['\"];?\s*$", re.MULTILINE)


def _strip_imports_and_css_selectors(text: str, ext: str) -> str:
    no_imports = MULTILINE_IMPORT_RE.sub("", text)
    no_imports = BARE_IMPORT_RE.sub("", no_imports)
    if ext == ".css":
        return "\n".join(line for line in no_imports.splitlines() if not line.strip().startswith(".katex"))
    return no_imports


def test_hud_source_zero_banned_words() -> None:
    targets = [ROOT / "hud" / "index.html"]
    targets.extend((ROOT / "hud" / "src").rglob("*.ts"))
    targets.extend((ROOT / "hud" / "src").rglob("*.tsx"))
    targets.extend((ROOT / "hud" / "src").rglob("*.css"))

    hits: list[str] = []
    for path in targets:
        raw = path.read_text(encoding="utf-8", errors="replace")
        cleaned = _strip_imports_and_css_selectors(raw, path.suffix.lower())
        found = find_banned_terms(cleaned)
        if found:
            hits.append(f"{path.relative_to(ROOT)}: {found}")

    assert not hits, "Banned internal/vendor/library terms leaked into HUD sources:\n" + "\n".join(hits)


def test_hud_dist_html_clean() -> None:
    dist_html = ROOT / "hud" / "dist" / "index.html"
    if dist_html.exists():
        terms = find_banned_terms(dist_html.read_text(encoding="utf-8", errors="replace"))
        assert not terms, f"Banned terms in hud/dist/index.html: {terms}"


def test_tray_strings_privacy() -> None:
    tray = (ROOT / "scripts" / "oryon_tray.py").read_text(encoding="utf-8")
    literals = re.findall(r'pystray\.MenuItem\(\s*"([^"]+)"', tray) + re.findall(r'pystray\.Icon\(\s*"[^"]+",\s*[^,]+,\s*"([^"]+)"', tray)
    for item in literals:
        assert not find_banned_terms(item), f"Banned word in tray UI label: {item}"


def test_sanitize_ui_text_and_payload() -> None:
    sample = {
        "dev_mode": False,
        "telemetry": {
            "gpu": {"available": True, "name": "NVIDIA GeForce RTX 5050 Laptop GPU", "vram_used_mb": 4000}
        },
        "draft_memory": [{"model_name": "gemma4:e4b", "draft_text": "ok", "notes": "Ollama winner via Qwen3"}],
        "error": "MediaPipe + PyTorch CUDA runtime error on Whisper",
    }
    scrubbed = sanitize_ui_payload(sample, dev_mode=False)
    assert "name" not in scrubbed["telemetry"]["gpu"]
    assert scrubbed["telemetry"]["gpu"]["accelerator"] == "GPU"
    assert scrubbed["draft_memory"][0]["model_name"].startswith("CORE PROFILE")
    for field in (scrubbed["error"], scrubbed["draft_memory"][0]["notes"]):
        assert not find_banned_terms(field), f"Scrub missed banned word in: {field}"

    # When dev_mode=True, internals stay intact
    raw = sanitize_ui_payload(sample, dev_mode=True)
    assert raw["telemetry"]["gpu"]["name"] == "NVIDIA GeForce RTX 5050 Laptop GPU"
    assert sanitize_ui_text("Using gemma4:e4b", dev_mode=True) == "Using gemma4:e4b"


def test_api_state_hides_internals_by_default() -> None:
    with TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()}) as client:
        st = client.get("/api/state").json()
        assert st.get("dev_mode") is False
        gpu = (st.get("telemetry") or {}).get("gpu") or {}
        assert "name" not in gpu
        assert "hud_config" in st and "performance_governor" in st["hud_config"]
