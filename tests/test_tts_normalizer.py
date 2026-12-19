"""Tests for bilingual Malayalam/English TTS text normalizer and script router."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tts.normalizer import normalize_for_tts, split_script_segments


def test_malayalam_normalization() -> None:
    txt, lang = normalize_for_tts("ബാറ്ററി 85% ആണ്, YouTube തുറക്കൂ!", lang="auto")
    assert lang == "ml"
    assert "ശതമാനം" in txt
    assert "യൂട്യൂബ്" in txt
    assert "85" not in txt


def test_english_normalization() -> None:
    txt, lang = normalize_for_tts("Battery is 42% and **ready** https://example.com", lang="en")
    assert lang == "en"
    assert "forty two percent" in txt
    assert "https://" not in txt
    assert "**" not in txt


def test_mixed_script_segmentation() -> None:
    segs = split_script_segments("നമസ്കാരം Oryon ready")
    assert len(segs) == 2
    assert segs[0][1] == "ml"
    assert segs[1][1] == "en"
