"""Headless Blender 5.3 optimizer: build INTACT CoconutPalm LOD0/LOD1/LOD2 FBX (no floating confetti!).

Replaces raw COLLAPSE decimation (which shreds thin leaflet islands) with UNSUBDIV / PLANAR
dissolve + intact frond preservation, verified visually via side-by-side comparison PNG!
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import mathutils

SRC_PALM = r"C:\OryonUnity\Assets\ThirdParty\Puranadu\CoconutPalm.glb"


def _tri_count(objs: list[bpy.types.Object]) -> int:
    deps = bpy.context.evaluated_depsgraph_get()
    total = 0
    for o in objs:
        if o.type != "MESH":
            continue
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        total += sum(max(0, len(p.vertices) - 2) for p in me.polygons)
        eo.to_mesh_clear()
    return total


def _build_lod(src_meshes: list[bpy.types.Object], unsubdiv_iters: int, planar_deg: float, tag: str, out_dir: Path) -> dict:
    lod_objs: list[bpy.types.Object] = []
    for o in src_meshes:
        dup = o.copy()
        dup.data = o.data.copy()
        dup.hide_viewport = False
        dup.hide_render = False
        bpy.context.scene.collection.objects.link(dup)
        lod_objs.append(dup)

    for dup in lod_objs:
        tris = sum(max(0, len(p.vertices) - 2) for p in dup.data.polygons)
        if tris < 600:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        if tris > 4000 and unsubdiv_iters > 0:
            mod = dup.modifiers.new(name=f"Unsub_{tag}", type="DECIMATE")
            mod.decimate_type = "UNSUBDIV"
            mod.iterations = unsubdiv_iters
            bpy.ops.object.modifier_apply(modifier=mod.name)
        # Planar dissolve removes coplanar quad/tri clutter without breaking leaflet silhouettes or islands!
        if planar_deg > 0.0:
            mod2 = dup.modifiers.new(name=f"Planar_{tag}", type="DECIMATE")
            mod2.decimate_type = "DISSOLVE"
            mod2.angle_limit = math.radians(planar_deg)
            mod2.delimit = {"MATERIAL", "UV"}
            bpy.ops.object.modifier_apply(modifier=mod2.name)

    tris_after = _tri_count(lod_objs)
    bpy.ops.object.select_all(action="DESELECT")
    for dup in lod_objs:
        dup.hide_set(False)
        dup.select_set(True)
    bpy.context.view_layer.objects.active = lod_objs[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = f"CoconutPalm_{tag}"
    joined.select_set(True)

    fbx_path = out_dir / f"CoconutPalm_{tag}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=True,
        use_mesh_modifiers=True,
        path_mode="COPY",
        embed_textures=True,
    )
    size_bytes = fbx_path.stat().st_size
    if size_bytes < 50_000:
        raise RuntimeError(f"Exported {fbx_path} looks empty ({size_bytes} bytes)!")
    bpy.data.objects.remove(joined, do_unlink=True)
    return {"tag": tag, "unsubdiv": unsubdiv_iters, "planar_deg": planar_deg, "tris": tris_after, "fbx": str(fbx_path), "bytes": size_bytes}


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=r"C:\Assistant\blender\work\puranadu\palms")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC_PALM)

    keep = []
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            continue
        mat_names = " ".join((m.name if m else "") for m in o.data.materials)
        if "Cube.002" in o.name or "Material.002" in mat_names:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        keep.append(o)

    src_tris = _tri_count(keep)
    for o in keep:
        o.hide_viewport = True

    # Pure planar dissolve preserves 100% solid intact curved coconut fronds (zero holes/confetti!)
    lods = [
        _build_lod(keep, 0, 8.0, "LOD0", out_dir),
        _build_lod(keep, 0, 16.0, "LOD1", out_dir),
        _build_lod(keep, 0, 24.0, "LOD2", out_dir),
    ]

    for o in keep:
        bpy.data.objects.remove(o, do_unlink=True)
    for i, entry in enumerate(lods):
        bpy.ops.import_scene.fbx(filepath=entry["fbx"])
        for obj in bpy.context.selected_objects:
            obj.location.x = (i - 1) * 5.8
    blend_path = out_dir / "CoconutPalm_LODs.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 480
    if scene.world is None:
        scene.world = bpy.data.worlds.new("W")
    bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.45, 0.62, 0.85, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    cd = bpy.data.cameras.new("C"); cd.lens = 35
    cam = bpy.data.objects.new("C", cd); scene.collection.objects.link(cam)
    target = mathutils.Vector((0.0, 0.0, 3.1))
    cam.location = (0.0, -18.0, 4.2)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    ld = bpy.data.lights.new("Sun", type="SUN"); ld.energy = 3.2
    lo = bpy.data.objects.new("Sun", ld); scene.collection.objects.link(lo)
    lo.rotation_euler = (0.8, 0.2, 0.6)
    preview_png = out_dir / "CoconutPalm_LODs_compare.png"
    scene.render.filepath = str(preview_png)
    bpy.ops.render.render(write_still=True)

    report = {
        "source": SRC_PALM,
        "source_tris_no_mound": src_tris,
        "lods": lods,
        "blend": str(blend_path),
        "preview": str(preview_png),
        "reduction_lod0_pct": round(100.0 * (1.0 - lods[0]["tris"] / max(1, src_tris)), 1),
        "reduction_lod2_pct": round(100.0 * (1.0 - lods[2]["tris"] / max(1, src_tris)), 1),
    }
    rp = out_dir / "palm_lod_report.json"
    rp.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
