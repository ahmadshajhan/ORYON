"""Audit every .glb file in D:\\3d for scale, pivot, orientation, animations, skins, materials, duplicates, and collider radius."""

from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path
from typing import Any

D3D_DIR = Path(r"D:\3d")
HUD_MODELS = Path(r"C:\Assistant\hud\public\models\d3d")
HUD_SRC = Path(r"C:\Assistant\hud\src")
OUT_JSON = Path(r"C:\Assistant\data\d3d_asset_audit.json")
OUT_MD = Path(r"C:\Assistant\D3D_ASSET_AUDIT.md")


def _parse_glb_json(path: Path) -> dict[str, Any]:
    with path.open("rb") as f:
        header = f.read(20)
        if len(header) < 20:
            raise ValueError("File too small for GLB header")
        magic, version, _total_len = struct.unpack_from("<III", header, 0)
        if magic != 0x46546C67:
            raise ValueError(f"Bad GLB magic: {hex(magic)}")
        if version != 2:
            raise ValueError(f"Unsupported GLB version: {version}")
        chunk_len, chunk_type = struct.unpack_from("<II", header, 12)
        if chunk_type != 0x4E4F534A:
            raise ValueError(f"First chunk not JSON: {hex(chunk_type)}")
        return json.loads(f.read(chunk_len).decode("utf-8"))


def _compute_bounds(gltf: dict[str, Any]) -> tuple[list[float], list[float]] | None:
    accessors = gltf.get("accessors") or []
    meshes = gltf.get("meshes") or []
    nodes = gltf.get("nodes") or []

    # Collect mesh-level POSITION min/max, applying simple node scale/translation if present
    def mat_mul(a: list[float], b: list[float]) -> list[float]:
        out = [0.0] * 16
        for r in range(4):
            for c in range(4):
                out[c * 4 + r] = sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4))
        return out

    def node_local_mat(nd: dict[str, Any]) -> list[float]:
        if "matrix" in nd and len(nd["matrix"]) == 16:
            return [float(x) for x in nd["matrix"]]
        tx, ty, tz = nd.get("translation", [0.0, 0.0, 0.0])
        sx, sy, sz = nd.get("scale", [1.0, 1.0, 1.0])
        qx, qy, qz, qw = nd.get("rotation", [0.0, 0.0, 0.0, 1.0])
        xx, yy, zz = qx * qx, qy * qy, qz * qz
        xy, xz, yz = qx * qy, qx * qz, qy * qz
        wx, wy, wz = qw * qx, qw * qy, qw * qz
        return [
            (1 - 2 * (yy + zz)) * sx, (2 * (xy + wz)) * sx, (2 * (xz - wy)) * sx, 0.0,
            (2 * (xy - wz)) * sy, (1 - 2 * (xx + zz)) * sy, (2 * (yz + wx)) * sy, 0.0,
            (2 * (xz + wy)) * sz, (2 * (yz - wx)) * sz, (1 - 2 * (xx + yy)) * sz, 0.0,
            float(tx), float(ty), float(tz), 1.0,
        ]

    mn = [math.inf, math.inf, math.inf]
    mx = [-math.inf, -math.inf, -math.inf]
    found = False

    def visit(idx: int, parent: list[float]) -> None:
        nonlocal found
        nd = nodes[idx]
        world = mat_mul(parent, node_local_mat(nd))
        if "mesh" in nd and 0 <= nd["mesh"] < len(meshes):
            for prim in meshes[nd["mesh"]].get("primitives") or []:
                pos_idx = (prim.get("attributes") or {}).get("POSITION")
                if pos_idx is None or pos_idx >= len(accessors):
                    continue
                acc = accessors[pos_idx]
                amin, amax = acc.get("min"), acc.get("max")
                if not amin or not amax or len(amin) < 3 or len(amax) < 3:
                    continue
                for cx in (amin[0], amax[0]):
                    for cy in (amin[1], amax[1]):
                        for cz in (amin[2], amax[2]):
                            wx = world[0] * cx + world[4] * cy + world[8] * cz + world[12]
                            wy = world[1] * cx + world[5] * cy + world[9] * cz + world[13]
                            wz = world[2] * cx + world[6] * cy + world[10] * cz + world[14]
                            mn[0] = min(mn[0], wx); mx[0] = max(mx[0], wx)
                            mn[1] = min(mn[1], wy); mx[1] = max(mx[1], wy)
                            mn[2] = min(mn[2], wz); mx[2] = max(mx[2], wz)
                            found = True
        for ch in nd.get("children") or []:
            visit(ch, world)

    ident = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]
    scenes = gltf.get("scenes") or []
    roots = scenes[gltf.get("scene", 0)].get("nodes", []) if scenes else []
    for r in roots:
        visit(r, ident)
    return (mn, mx) if found else None


def main() -> None:
    all_src = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in HUD_SRC.rglob("*") if p.suffix in (".ts", ".tsx"))
    referenced = set(re.findall(r"/models/d3d/([A-Za-z0-9_.\-() ]+\.glb)", all_src))
    copied_names = {p.name for p in HUD_MODELS.glob("*.glb")} if HUD_MODELS.is_dir() else set()
    missing_refs = sorted(referenced - copied_names)

    records: list[dict[str, Any]] = []
    broken: list[dict[str, str]] = []
    duplicates: list[str] = []
    sunk_pivots: list[str] = []
    huge_scale: list[str] = []
    tiny_scale: list[str] = []
    no_mat: list[str] = []
    compressed: list[str] = []

    for glb in sorted(D3D_DIR.glob("*.glb")):
        if "(1)" in glb.name:
            duplicates.append(glb.name)
        rec: dict[str, Any] = {
            "name": glb.name,
            "size_mb": round(glb.stat().st_size / 1e6, 2),
            "in_hud_public": glb.name in copied_names,
            "referenced_in_scene": glb.name in referenced,
            "issues": [],
        }
        try:
            gltf = _parse_glb_json(glb)
            exts = list(gltf.get("extensionsRequired") or [])
            if any("draco" in e.lower() or "meshopt" in e.lower() for e in exts):
                rec["issues"].append(f"compressed:{exts}")
                compressed.append(glb.name)
            mats = len(gltf.get("materials") or [])
            anims = [a.get("name", f"anim_{i}") for i, a in enumerate(gltf.get("animations") or [])]
            skins = len(gltf.get("skins") or [])
            rec["materials"] = mats
            rec["skins"] = skins
            rec["animations_count"] = len(anims)
            rec["animations"] = anims[:8]
            if mats == 0:
                rec["issues"].append("no_materials")
                no_mat.append(glb.name)

            b = _compute_bounds(gltf)
            if b is None:
                rec["issues"].append("no_bounds")
                rec["dims"] = [0, 0, 0]
                rec["min_y"] = 0.0
                rec["collider_radius"] = 0.0
                tiny_scale.append(glb.name)
            else:
                mn, mx = b
                dx, dy, dz = round(mx[0] - mn[0], 3), round(mx[1] - mn[1], 3), round(mx[2] - mn[2], 3)
                max_dim = max(dx, dy, dz)
                rec["dims"] = [dx, dy, dz]
                rec["min_y"] = round(mn[1], 3)
                rec["max_y"] = round(mx[1], 3)
                rec["pivot_status"] = (
                    "sunk" if mn[1] < -0.5 else ("floating" if mn[1] > 0.5 else "grounded_ok")
                )
                rec["scale_status"] = (
                    "tiny" if max_dim < 0.2 else ("huge" if max_dim > 50.0 else "normal")
                )
                rec["recommended_scale_to_2m"] = round(2.0 / max_dim, 4) if max_dim > 0.001 else 1.0
                rec["collider_radius"] = round(max(dx, dz) * 0.5 * rec["recommended_scale_to_2m"], 3)
                # Orientation hint: upright vs flat/lying or wide
                rec["orientation_note"] = "flat_wide" if dy < max(dx, dz) * 0.25 else ("tall_upright" if dy > max(dx, dz) * 1.4 else "balanced")
                if mn[1] < -0.5:
                    rec["issues"].append(f"sunk_pivot(min_y={mn[1]:.2f})")
                    sunk_pivots.append(glb.name)
                if max_dim < 0.2:
                    rec["issues"].append(f"tiny_dims({max_dim:.3f})")
                    tiny_scale.append(glb.name)
                elif max_dim > 50.0:
                    rec["issues"].append(f"huge_dims({max_dim:.1f})")
                    huge_scale.append(glb.name)
            if "(1)" in glb.name:
                rec["issues"].append("duplicate_filename")
        except Exception as exc:
            rec["issues"].append(f"broken:{type(exc).__name__}:{exc}")
            broken.append({"name": glb.name, "error": str(exc)})
        records.append(rec)

    summary = {
        "total_d3d_glbs": len(records),
        "copied_to_hud": len(copied_names),
        "referenced_in_scene": len(referenced),
        "missing_hud_references": missing_refs,
        "broken_count": len(broken),
        "broken": broken,
        "compressed_count": len(compressed),
        "no_materials_count": len(no_mat),
        "huge_scale_count": len(huge_scale),
        "tiny_scale_count": len(tiny_scale),
        "sunk_pivot_count": len(sunk_pivots),
        "duplicate_count": len(duplicates),
        "duplicates": duplicates,
        "tiny_scale": tiny_scale,
        "huge_scale": huge_scale,
        "sunk_pivots": sunk_pivots,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"summary": summary, "assets": records}, indent=2), encoding="utf-8")

    lines = [
        "# D:\\3d Complete GLB Asset Audit",
        "",
        f"- **Total GLBs in `D:\\3d`:** `{summary['total_d3d_glbs']}`",
        f"- **Copied to `hud/public/models/d3d`:** `{summary['copied_to_hud']}`",
        f"- **Referenced in scene:** `{summary['referenced_in_scene']}`",
        f"- **Missing HUD references:** `{len(missing_refs)}` ({missing_refs})",
        f"- **Broken GLBs:** `{len(broken)}`",
        f"- **Draco/meshopt compressed:** `{len(compressed)}`",
        f"- **No materials:** `{len(no_mat)}`",
        f"- **Huge raw dims (`>50`):** `{len(huge_scale)}`",
        f"- **Tiny/zero raw dims (`<0.2`):** `{len(tiny_scale)}` ({tiny_scale})",
        f"- **Sunk local pivots (`min_y < -0.5`):** `{len(sunk_pivots)}`",
        f"- **Duplicate `(1)` files:** `{len(duplicates)}` ({duplicates})",
        "",
        "*(All scene models are auto-normalized via `Box3` grounding in `GroundedGLB` / `PropGLB` so raw local scale/pivot offsets are corrected at load time without hiding broken files.)*",
        "",
        "| File | MB | Dims (W×H×D) | min_y | Orient | Skins | Anims | Used | Issues |",
        "|---|---:|---|---:|---|---:|---:|---|---|",
    ]
    for r in records:
        d = r.get("dims", [0, 0, 0])
        issues = ", ".join(r.get("issues") or []) or "ok"
        lines.append(
            f"| `{r['name']}` | {r['size_mb']:.2f} | {d[0]}×{d[1]}×{d[2]} | {r.get('min_y', 0)} | {r.get('orientation_note', '-')} | {r.get('skins', 0)} | {r.get('animations_count', 0)} | {'yes' if r['referenced_in_scene'] else 'no'} | {issues} |"
        )
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
