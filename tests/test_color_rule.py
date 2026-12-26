"""Automated UI Color Rule Scanner: allows Christmas Ice-Blue/Snow & warm palettes; forbids neon purple/magenta (248..315 deg)."""

from __future__ import annotations

import colorsys
import re
from pathlib import Path

FORBIDDEN_HUE_MIN = 248.0
FORBIDDEN_HUE_MAX = 315.0
GRAY_SATURATION_EPS = 0.08  # saturation <= 8% treated as neutral gray

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = [ROOT / "hud" / "src", ROOT / "hud" / "index.html"]
EXTS = {".css", ".ts", ".tsx", ".js", ".jsx", ".glsl", ".vert", ".frag", ".html"}

HEX_RE = re.compile(r"(?<![0-9A-Fa-f])#([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})\b")
HEX0X_RE = re.compile(r"\b0x([0-9A-Fa-f]{6})\b")
RGB_RE = re.compile(r"\brgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})")
HSL_RE = re.compile(r"\bhsla?\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)%\s*,\s*(\d+(?:\.\d+)?)%")
VEC3_RE = re.compile(r"\bvec[34]\(\s*([01](?:\.\d+)?)\s*,\s*([01](?:\.\d+)?)\s*,\s*([01](?:\.\d+)?)")


def rgb_to_hue_sat(r: float, g: float, b: float) -> tuple[float, float]:
    h, s, _ = colorsys.rgb_to_hsv(r, g, b)
    return h * 360.0, s


def check_rgb(r: float, g: float, b: float, origin: str, token: str, violations: list[str]) -> None:
    hue, sat = rgb_to_hue_sat(r, g, b)
    if sat > GRAY_SATURATION_EPS and FORBIDDEN_HUE_MIN <= hue <= FORBIDDEN_HUE_MAX:
        violations.append(f"{origin}: {token} -> hue={hue:.1f}deg sat={sat:.2f} (forbidden 248..315)")


def scan_text(text: str, origin: str) -> list[str]:
    violations: list[str] = []
    # Strip single-line comments so descriptive prose doesn't false-positive,
    # except still scan real code lines carefully.
    for m in HEX_RE.finditer(text):
        h = m.group(1)
        if len(h) == 3:
            r, g, b = [int(c * 2, 16) / 255.0 for c in h]
        else:
            r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
        check_rgb(r, g, b, origin, m.group(0), violations)

    for m in HEX0X_RE.finditer(text):
        h = m.group(1)
        r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
        check_rgb(r, g, b, origin, m.group(0), violations)

    for m in RGB_RE.finditer(text):
        r, g, b = int(m.group(1)) / 255.0, int(m.group(2)) / 255.0, int(m.group(3)) / 255.0
        if max(r, g, b) <= 1.0:
            check_rgb(r, g, b, origin, m.group(0), violations)

    for m in HSL_RE.finditer(text):
        hue = float(m.group(1)) % 360.0
        sat = float(m.group(2)) / 100.0
        if sat > GRAY_SATURATION_EPS and FORBIDDEN_HUE_MIN <= hue <= FORBIDDEN_HUE_MAX:
            violations.append(f"{origin}: {m.group(0)} -> hue={hue:.1f}deg sat={sat:.2f}")

    # Only scan vec3/vec4 inside files or sections that look like shaders
    if "gl_FragColor" in text or "ShaderMaterial" in text or origin.endswith((".glsl", ".vert", ".frag")):
        for m in VEC3_RE.finditer(text):
            r, g, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
            check_rgb(r, g, b, origin, m.group(0), violations)

    return violations


def collect_hud_files() -> list[Path]:
    files: list[Path] = []
    for target in SCAN_DIRS:
        if target.is_file():
            files.append(target)
        elif target.is_dir():
            for p in target.rglob("*"):
                if p.is_file() and p.suffix.lower() in EXTS:
                    files.append(p)
    return files


def test_no_forbidden_neon_purple_in_hud() -> None:
    files = collect_hud_files()
    all_violations: list[str] = []
    for f in files:
        all_violations.extend(scan_text(f.read_text(encoding="utf-8", errors="replace"), str(f.relative_to(ROOT))))
    assert not all_violations, "Forbidden purple/magenta colors found:\n" + "\n".join(all_violations)


if __name__ == "__main__":
    test_no_forbidden_neon_purple_in_hud()
    print(f"PASS: scanned {len(collect_hud_files())} HUD files with 0 forbidden colors.")
