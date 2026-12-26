"""Clean, Symmetric, ZERO-OVERLAP Master Site Plan for ORYON (Steampunk Bar + City + Hero + Companions)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import mathutils

D3D = Path(r"C:\Assistant\hud\public\models\d3d")
OUT = Path(r"C:\Assistant\blender")
OUT.mkdir(parents=True, exist_ok=True)


def bl_bounds(objs):
    mn = [1e9, 1e9, 1e9]
    mx = [-1e9, -1e9, -1e9]
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            wc = o.matrix_world @ mathutils.Vector(c)
            for i in range(3):
                if wc[i] < mn[i]:
                    mn[i] = wc[i]
                if wc[i] > mx[i]:
                    mx[i] = wc[i]
    if mn[0] > mx[0]:
        return [0, 0, 0], [0, 0, 0]
    return mn, mx


def tw(x: float, y: float, z: float) -> tuple[float, float, float]:
    return (x, -z, y)


def place_glb(name: str, file_name: str, pos_tw: tuple[float, float, float], rot_y_deg: float = 0.0, target_size: float | None = None, axis: str = "height"):
    path = D3D / file_name
    if not path.exists():
        print(f"MISSING {file_name}")
        return None
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    added = [o for o in bpy.context.scene.objects if o not in before]
    top = [o for o in added if o.parent not in added]
    bpy.context.view_layer.update()
    mn, mx = bl_bounds(added)
    sx, sy, sz = mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]
    sc = 1.0
    if target_size is not None:
        cur = sz if axis == "height" else max(sx, sy)
        if cur > 1e-4:
            sc = target_size / cur

    cx, cy, cz = (mn[0] + mx[0]) * 0.5, (mn[1] + mx[1]) * 0.5, mn[2]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for o in top:
        mw = o.matrix_world.copy()
        o.parent = root
        o.matrix_world = mw

    offset = bpy.data.objects.new(f"{name}_Off", None)
    bpy.context.scene.collection.objects.link(offset)
    for o in list(root.children):
        o.parent = offset
    offset.parent = root
    offset.location = (-cx, -cy, -cz)

    root.scale = (sc, sc, sc)
    root.rotation_euler = (0.0, 0.0, math.radians(rot_y_deg))
    root.location = tw(*pos_tw)
    bpy.context.view_layer.update()

    w_mn, w_mx = bl_bounds(added)
    wsx, wsy, wsz = w_mx[0] - w_mn[0], w_mx[1] - w_mn[1], w_mx[2] - w_mn[2]
    print(f"PLACED {name:16s} | pos=({pos_tw[0]:5.1f},{pos_tw[2]:5.1f}) | size=({wsx:4.1f} x {wsz:4.1f}H x {wsy:4.1f})")
    return {
        "name": name,
        "pos": list(pos_tw),
        "rot_y_deg": rot_y_deg,
        "scale": round(sc, 4),
        "bl_min": [round(w_mn[0], 2), round(w_mn[1], 2), round(w_mn[2], 2)],
        "bl_max": [round(w_mx[0], 2), round(w_mx[1], 2), round(w_mx[2], 2)],
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Rich dark ground + stone boulevard + circular central plaza + rocket launchpad
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=130.0, depth=0.1, location=(0, 0, -0.05))
    gnd = bpy.context.active_object
    mg = bpy.data.materials.new("Ground")
    mg.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.14, 0.20, 0.16, 1.0)
    gnd.data.materials.append(mg)

    mp = bpy.data.materials.new("Stone_Plaza")
    mp.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.24, 0.27, 0.32, 1.0)
    m_road = bpy.data.materials.new("Road")
    m_road.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.18, 0.22, 1.0)
    m_gold = bpy.data.materials.new("Gold_Trim")
    m_gold.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.96, 0.68, 0.18, 1.0)
    m_gold.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (0.96, 0.68, 0.18, 1.0)
    m_gold.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.0

    # Grand central plaza (radius 9.5m centered at (0, 0, 7))
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=9.5, depth=0.05, location=tw(0, 0.025, 7.0))
    bpy.context.active_object.data.materials.append(mp)
    bpy.ops.mesh.primitive_torus_add(major_radius=9.55, minor_radius=0.10, location=tw(0, 0.06, 7.0))
    bpy.context.active_object.data.materials.append(m_gold)

    # Straight avenue from Plaza directly to Steampunk Bar front entrance
    bpy.ops.mesh.primitive_cube_add(size=1, location=tw(0, 0.02, -1.5))
    ave = bpy.context.active_object
    ave.scale = (6.2, 10.0, 0.04)
    ave.data.materials.append(m_road)

    # Dedicated circular Rocket Launchpad at (15.5, 0, 0.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=4.2, depth=0.08, location=tw(15.5, 0.04, 0.0))
    bpy.context.active_object.data.materials.append(m_road)

    # CLEAN SYMMETRIC ZERO-OVERLAP MASTER SITE PLAN
    layout = []
    # 1. Hero Steampunk Bar (28m wide centerpiece, crisp open front entrance facing +Z plaza!)
    layout.append(place_glb("Steampunk_Bar", "steampunk_bar.glb", (0, 0, -14.5), 0.0, 28.0, "maxXZ"))

    # 2. Grounded Fantastic City Backdrop cleanly behind (y=-0.6 so terrain hugs ground seamlessly!)
    layout.append(place_glb("Fantastic_City", "fantastic_city.glb", (0, -0.6, -54.0), 0.0, 96.0, "maxXZ"))

    # 3. Four Symmetric App Buildings (wide 8m+ open avenues around everything!)
    layout.append(place_glb("Bldg_YouTube", "quaternius_cc0-big-building-745.glb", (-26.0, 0, -12.0), 90.0, 11.5))
    layout.append(place_glb("Bldg_Mail", "quaternius_cc0-large-building-741.glb", (29.0, 0, -14.0), -90.0, 12.0))
    layout.append(place_glb("Bldg_WhatsApp", "quaternius_cc0-small-building-742.glb", (-21.0, 0, 9.0), 70.0, 7.8))
    layout.append(place_glb("Bldg_Games", "quaternius_cc0-house-1085.glb", (22.0, 0, 12.0), -70.0, 7.2))
    layout.append(place_glb("Cabin_Fantasy", "tiny_cabin_fantasy_textured_for_challenge.glb", (-18.0, 0, 21.0), 40.0, 6.2))

    # 4. Rocket Ship centered cleanly on its concrete Launchpad (zero overlap with Bldg_Mail!)
    layout.append(place_glb("Rocket_Ship", "rocket_ship.glb", (15.5, 0.08, 0.0), 0.0, 8.2))

    # 5. Parked Cars neatly flanking the outer south curb (realistic ~2.2m width!)
    layout.append(place_glb("Sports_Car", "quaternius_cc0-sports-car-1371.glb", (-12.8, 0, 14.5), 110.0, 4.6, "maxXZ"))
    layout.append(place_glb("SUV", "quaternius_cc0-suv-1402.glb", (12.8, 0, 14.5), -110.0, 4.8, "maxXZ"))

    # 6. Symmetric Hero & Companions cleanly on the open Central Plaza!
    layout.append(place_glb("Main_Char", "main_char.glb", (0.0, 0.05, 6.8), 0.0, 1.85))
    layout.append(place_glb("Robot_AI", "quaternius_cc0-robot-1296.glb", (2.4, 0.05, 6.5), -18.0, 1.65))
    layout.append(place_glb("Raccoon_Pet", "quaternius_cc0-raccoon-1287.glb", (-2.2, 0.05, 7.0), 20.0, 0.72))
    layout.append(place_glb("George", "quaternius_cc0-george-1063.glb", (-6.0, 0.05, 5.2), 40.0, 1.72))
    layout.append(place_glb("Leela", "quaternius_cc0-leela-1117.glb", (6.0, 0.05, 5.2), -40.0, 1.68))

    # AABB Overlap Audit on ALL non-backdrop solids!
    solids = [x for x in layout if x and x["name"] != "Fantastic_City"]
    overlaps = 0
    for i in range(len(solids)):
        for j in range(i + 1, len(solids)):
            a, b = solids[i], solids[j]
            ox = min(a["bl_max"][0], b["bl_max"][0]) - max(a["bl_min"][0], b["bl_min"][0])
            oy = min(a["bl_max"][1], b["bl_max"][1]) - max(a["bl_min"][1], b["bl_min"][1])
            if ox > 0.1 and oy > 0.1:
                print(f"OVERLAP: {a['name']} <-> {b['name']} ({ox:.2f}m x {oy:.2f}m)")
                overlaps += 1
    print(f"OVERLAP_COUNT={overlaps}")

    # Lighting + Top-Down & Hero Renders
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Clean_World")
    scene.world = world
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.38, 0.54, 0.76, 1.0)
    sun_d = bpy.data.lights.new("Sun", type="SUN")
    sun_d.energy = 3.2
    sun = bpy.data.objects.new("Sun", sun_d)
    sun.rotation_euler = (math.radians(48), math.radians(15), math.radians(-35))
    scene.collection.objects.link(sun)

    engines = [item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items]
    for cand in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        if cand in engines:
            scene.render.engine = cand
            break
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 28.0
    cam_d.clip_end = 450.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    cam.location = tw(0, 74.0, 2.0)
    cam.rotation_euler = (mathutils.Vector(tw(0, 0, -2.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(OUT / "layout_topdown.png")
    bpy.ops.render.render(write_still=True)

    cam.location = tw(0.0, 4.8, 18.8)
    cam.rotation_euler = (mathutils.Vector(tw(0.0, 2.4, -7.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(OUT / "layout_hero.png")
    bpy.ops.render.render(write_still=True)
    print("CLEAN_RENDERS=OK")


if __name__ == "__main__":
    main()
