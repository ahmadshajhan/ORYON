"""Phase 3 automated tests: 0 placement/collider overlaps, grounding checks, Space altitude separation, and GLB audit."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYOUT_TS = ROOT / "hud" / "src" / "scenes" / "worldLayout.ts"
AUDIT_JSON = ROOT / "data" / "d3d_asset_audit.json"
HUD_PUBLIC_D3D = ROOT / "hud" / "public" / "models" / "d3d"


def _parse_world_layout() -> tuple[dict[str, float], list[dict]]:
    txt = LAYOUT_TS.read_text(encoding="utf-8")
    consts: dict[str, float] = {}
    for m in re.finditer(r"export const ([A-Z0-9_]+)\s*=\s*([0-9.\-]+);", txt):
        consts[m.group(1)] = float(m.group(2))

    # Extract tuple/array constants for resolving references inside WORLD_FOOTPRINTS
    vec_consts: dict[str, list[float]] = {}
    for m in re.finditer(r"export const ([A-Z0-9_]+)\s*(?::[^=]+)?=\s*\[([^\]]+)\];", txt):
        parts = [p.strip() for p in m.group(2).split(",")]
        try:
            vec_consts[m.group(1)] = [float(x) for x in parts]
        except ValueError:
            pass

    # Extract COCONUT_PALM_SPOTS rows
    m_palms = re.search(r"export const COCONUT_PALM_SPOTS[^=]*=\s*\[(.*?)\n\];", txt, re.DOTALL)
    palms: list[list[float]] = []
    if m_palms:
        for row in re.finditer(r"\[([0-9.\-,\s]+)\]", m_palms.group(1)):
            palms.append([float(v.strip()) for v in row.group(1).split(",")])

    def _eval_num(expr: str) -> float:
        e = expr.strip()
        if e in consts:
            return consts[e]
        mp = re.fullmatch(r"COCONUT_PALM_SPOTS\[(\d+)\]\[(\d+)\]", e)
        if mp:
            return palms[int(mp.group(1))][int(mp.group(2))]
        mv = re.fullmatch(r"([A-Z0-9_]+)\[(\d+)\]", e)
        if mv and mv.group(1) in vec_consts:
            return vec_consts[mv.group(1)][int(mv.group(2))]
        return float(e)

    m_fp = re.search(r"export const WORLD_FOOTPRINTS[^=]*=\s*\[(.*?)\n\];", txt, re.DOTALL)
    assert m_fp, "WORLD_FOOTPRINTS missing from worldLayout.ts"
    items: list[dict] = []
    for row in re.finditer(r"\{([^}]+)\}", m_fp.group(1)):
        fields: dict[str, str] = {}
        for kv in row.group(1).split(","):
            if ":" in kv:
                k, v = kv.split(":", 1)
                fields[k.strip()] = v.strip().strip("\"'")
        items.append(
            {
                "id": fields["id"],
                "x": _eval_num(fields["x"]),
                "y": _eval_num(fields["y"]),
                "z": _eval_num(fields["z"]),
                "r": _eval_num(fields["r"]),
                "kind": fields["kind"],
            }
        )
    return consts, items


def test_zero_static_placement_overlaps_and_grounded() -> None:
    consts, items = _parse_world_layout()
    assert len(items) >= 30, f"Expected full world manifest, got {len(items)}"

    # Grounding check: every village footprint sits on ground y in [0, 0.1]
    floating_or_sunk = [f"{it['id']}(y={it['y']})" for it in items if not (0.0 <= it["y"] <= 0.10)]
    assert not floating_or_sunk, f"Floating/sunk objects: {floating_or_sunk}"

    # Pairwise circle overlap check across all 34+ placed objects
    violations: list[str] = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            d = math.hypot(a["x"] - b["x"], a["z"] - b["z"])
            min_d = a["r"] + b["r"]
            if d < min_d - 0.01:
                violations.append(f"{a['id']} <-> {b['id']}: dist={d:.2f} < {min_d:.2f}")
    assert not violations, "Placement overlaps detected:\n" + "\n".join(violations)

    # Orbital Space altitude must be far above the village (not 2m or 22m!)
    assert consts["SPACE_BASE_Y"] >= 100.0, f"SPACE_BASE_Y too low: {consts['SPACE_BASE_Y']}"
    assert consts["CLOUD_DECK_Y"] >= 40.0


def test_d3d_audit_complete_and_no_missing_hud_glbs() -> None:
    assert AUDIT_JSON.exists(), "Run scripts/audit_d3d_assets.py first"
    data = json.loads(AUDIT_JSON.read_text(encoding="utf-8"))
    summary = data["summary"]
    assert summary["total_d3d_glbs"] >= 140
    assert summary["broken_count"] == 0, f"Broken GLBs: {summary['broken']}"
    assert summary["missing_hud_references"] == [], f"Missing HUD GLBs: {summary['missing_hud_references']}"
    assert len(data["assets"]) == summary["total_d3d_glbs"]

    # Every /models/d3d/*.glb referenced in hud/src exists on disk
    all_src = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in (ROOT / "hud" / "src").rglob("*.tsx"))
    refs = set(re.findall(r"/models/d3d/([A-Za-z0-9_.\-() ]+\.glb)", all_src))
    for r in refs:
        assert (HUD_PUBLIC_D3D / r).is_file(), f"Missing copied GLB: {r}"


def test_scene_uses_shared_world_layout_and_orbital_earth() -> None:
    sws = (ROOT / "hud" / "src" / "scenes" / "SnowWorldScene.tsx").read_text(encoding="utf-8")
    wps = (ROOT / "hud" / "src" / "components" / "WorldPropsAndStation.tsx").read_text(encoding="utf-8")
    app_tsx = (ROOT / "hud" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "worldLayout" in sws
    assert "worldLayout" in wps
    assert "SPACE_BASE_Y" in app_tsx
    assert "EARTH_ORBIT_CENTER" in sws or "OrbitalEarth" in sws
