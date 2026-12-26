"""Optimize large D:\\3d GLB assets via Blender 5.3.1 for crisp 60 FPS WebGL rendering.

Preserves 100% original geometry, UV maps, materials, and visual identity while resizing
oversized 4K/8K embedded textures to crisp 1024px (or 512px for background city) and
saving compact JPEG-packed GLBs to C:\\Assistant\\hud\\public\\models\\d3d\\.
Also writes a JSON metadata report (exact bounding boxes, scale hints, tri counts).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy

SRC = Path(r"D:\3d")
OUT = Path(r"C:\Assistant\hud\public\models\d3d")
OUT.mkdir(parents=True, exist_ok=True)

TARGETS = [
    ("pixellabs-glb-3347.glb", "main_char.glb", 1024, 1.78, "height"),
    ("arunangshubanerjee-rocket-ship-2090.glb", "rocket_ship.glb", 1024, 6.5, "height"),
    ("steampunk_bar.glb", "steampunk_bar.glb", 1024, 22.0, "max_xz"),
    ("fantastic_city_25_xyzdaily.glb", "fantastic_city.glb", 512, 85.0, "max_xz"),
]


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def compute_bounds():
    import mathutils
    mn = [1e9, 1e9, 1e9]
    mx = [-1e9, -1e9, -1e9]
    tris = 0
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        tris += sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        for corner in obj.bound_box:
            wc = obj.matrix_world @ mathutils.Vector(corner)
            for i in range(3):
                if wc[i] < mn[i]:
                    mn[i] = wc[i]
                if wc[i] > mx[i]:
                    mx[i] = wc[i]
    if mn[0] > mx[0]:
        return [0, 0, 0], [0, 0, 0], 0
    return mn, mx, tris


def optimize_textures(max_dim: int) -> int:
    resized = 0
    for img in bpy.data.images:
        try:
            w, h = img.size[0], img.size[1]
            if w <= 0 or h <= 0:
                continue
            if w > max_dim or h > max_dim:
                scale = max_dim / float(max(w, h))
                nw = max(16, int(round(w * scale)))
                nh = max(16, int(round(h * scale)))
                img.scale(nw, nh)
                resized += 1
        except Exception as exc:
            print(f"IMG_WARN {img.name}: {exc}")
    return resized


def main() -> None:
    report = {}
    for src_name, dst_name, max_tex, target_size, fit_axis in TARGETS:
        src_path = SRC / src_name
        dst_path = OUT / dst_name
        if not src_path.exists():
            print(f"MISSING={src_path}")
            continue

        clear_scene()
        print(f"IMPORTING {src_name} ({src_path.stat().st_size/1e6:.1f} MB)...")
        bpy.ops.import_scene.gltf(filepath=str(src_path))
        mn, mx, tris = compute_bounds()
        sx, sy, sz = mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]
        # Note: Blender Z-up -> height is sz, horizontal span is max(sx, sy)
        cur_dim = sz if fit_axis == "height" else max(sx, sy)
        norm_scale = (target_size / cur_dim) if cur_dim > 1e-4 else 1.0

        # Apply clean root normalization (center X/Y at origin, ground bottom at Z=0!)
        cx = (mn[0] + mx[0]) * 0.5
        cy = (mn[1] + mx[1]) * 0.5
        cz = mn[2]
        root = bpy.data.objects.new(f"Norm_{dst_name}", None)
        bpy.context.scene.collection.objects.link(root)
        top_objs = [o for o in bpy.context.scene.objects if o is not root and o.parent is None]
        for o in top_objs:
            o.parent = root
        root.location = (-cx * norm_scale, -cy * norm_scale, -cz * norm_scale)
        root.scale = (norm_scale, norm_scale, norm_scale)

        resized = optimize_textures(max_tex)
        bpy.ops.export_scene.gltf(
            filepath=str(dst_path),
            export_format="GLB",
            export_yup=True,
            export_image_format="JPEG",
            export_jpeg_quality=80,
            export_apply=False,
        )
        out_mb = dst_path.stat().st_size / 1e6
        print(f"DONE {dst_name}: {out_mb:.2f} MB (tris={tris}, resized_tex={resized}, scale={norm_scale:.4f})")
        report[dst_name] = {
            "source": src_name,
            "source_mb": round(src_path.stat().st_size / 1e6, 2),
            "output_mb": round(out_mb, 2),
            "tris": tris,
            "resized_textures": resized,
            "orig_size_bl": [round(sx, 3), round(sy, 3), round(sz, 3)],
            "applied_scale": round(norm_scale, 5),
            "target_size": target_size,
            "fit_axis": fit_axis,
        }

    meta_path = OUT / "d3d_hero_report.json"
    meta_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"REPORT_SAVED={meta_path}")


if __name__ == "__main__":
    main()
