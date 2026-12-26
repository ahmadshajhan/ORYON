"""Procedural Blender Python (bpy) builder for the entire ORYON 3D Alpine & Space World + Animated Robotic Raccoon.

Runs headless inside Blender:
    blender --background --python C:\\Assistant\\blender\\build_oryon_world.py

Outputs:
    C:\\Assistant\\blender\\oryon_world.blend        (Full editable animated scene)
    C:\\Assistant\\blender\\oryon_world.glb          (Web/engine glTF binary export)
    C:\\Assistant\\blender\\oryon_world_preview.png  (1280x720 rendered showcase frame)
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

try:
    import bpy
    import mathutils
except ImportError as exc:
    print("This script must be run inside Blender: blender --background --python build_oryon_world.py")
    raise SystemExit(1) from exc

ROOT = Path(r"C:\Assistant")
ASSETS = ROOT / "hud" / "public" / "assets"
OUT_DIR = ROOT / "blender"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# Exact analytical heightfield shared with C++ world_sim.cpp (note Blender uses Z-up; we map C++ (x, y, z) -> Blender (x, -z, y))
def eval_terrain_height(x: float, z: float) -> float:
    r = math.sqrt(x * x + z * z)
    rolling = 0.28 * math.sin(x * 0.14) * math.cos(z * 0.14) + 0.14 * math.sin(x * 0.31 + 0.7) * math.sin(z * 0.27)
    ridge_start = 14.0
    ridge = 0.0
    if r > ridge_start:
        d = (r - ridge_start) * 0.075
        ridge = min(16.0, d * d * 2.2) * (0.72 + 0.28 * math.sin(math.atan2(z, x) * 5.0 + r * 0.08))
    lane_flat = 0.35 if (abs(x) < 12.0 and abs(z) < 12.0) else 1.0
    return rolling * lane_flat + ridge


def cpp_to_bl(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Convert C++ Y-up (x, y, z) to Blender Z-up (x, -z, y)."""
    return (x, -z, y)


def hash01(s: int) -> float:
    s = ((s ^ 61) ^ (s >> 16)) & 0xFFFFFFFF
    s = (s * 9) & 0xFFFFFFFF
    s = s ^ (s >> 4)
    s = (s * 0x27D4EB2D) & 0xFFFFFFFF
    s = s ^ (s >> 15)
    return (s & 0x00FFFFFF) / float(0x01000000)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_pbr_mat(
    name: str,
    color: tuple[float, float, float, float] = (0.7, 0.75, 0.85, 1.0),
    roughness: float = 0.55,
    metallic: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    image_name: str | None = None,
    bump_image: str | None = None,
    tex_scale: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 0)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if image_name:
        img_path = ASSETS / image_name
        if img_path.exists():
            tc = nt.nodes.new("ShaderNodeTexCoord")
            tc.location = (-650, 0)
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.location = (-450, 0)
            mp.inputs["Scale"].default_value = (tex_scale, tex_scale, tex_scale)
            nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.location = (-200, 120)
            tex.image = bpy.data.images.load(str(img_path), check_existing=True)
            tex.projection = "BOX"
            tex.projection_blend = 0.25
            nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if bump_image:
        b_path = ASSETS / bump_image
        if b_path.exists():
            btex = nt.nodes.new("ShaderNodeTexImage")
            btex.location = (-200, -180)
            btex.image = bpy.data.images.load(str(b_path), check_existing=True)
            btex.image.colorspace_settings.name = "Non-Color"
            bump = nt.nodes.new("ShaderNodeBump")
            bump.location = (0, -180)
            bump.inputs["Strength"].default_value = 0.25
            nt.links.new(btex.outputs["Color"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def setup_world_and_lighting(col_lights: bpy.types.Collection) -> None:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("ORYON_Polar_Night")
    scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.008, 0.018, 0.055, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Soft cinematic moonlight key
    sun_data = bpy.data.lights.new("Moon_Key", type="SUN")
    sun_data.energy = 1.15
    sun_data.color = (0.68, 0.84, 1.0)
    sun = bpy.data.objects.new("Moon_Key", sun_data)
    sun.rotation_euler = (math.radians(58), math.radians(18), math.radians(-42))
    link_to(sun, col_lights)

    # Strong emerald-cyan aurora rim light from behind/side
    rim_data = bpy.data.lights.new("Aurora_Rim", type="AREA")
    rim_data.energy = 680.0
    rim_data.size = 20.0
    rim_data.color = (0.14, 0.92, 0.88)
    rim = bpy.data.objects.new("Aurora_Rim", rim_data)
    rim.location = cpp_to_bl(-10.0, 12.0, -14.0)
    rim.rotation_euler = (math.radians(62), 0.0, math.radians(-36))
    link_to(rim, col_lights)

    # Warm hero key bounce on ORYON's face
    warm_data = bpy.data.lights.new("Character_Fill", type="POINT")
    warm_data.energy = 190.0
    warm_data.color = (1.0, 0.84, 0.62)
    warm = bpy.data.objects.new("Character_Fill", warm_data)
    warm.location = cpp_to_bl(2.8, 2.8, 5.2)
    link_to(warm, col_lights)


def build_terrain(col: bpy.types.Collection) -> None:
    half = 76.0
    seg = 72
    step = (half * 2.0) / seg
    verts = []
    faces = []
    for iz in range(seg + 1):
        z = -half + iz * step
        for ix in range(seg + 1):
            x = -half + ix * step
            y = eval_terrain_height(x, z)
            verts.append(cpp_to_bl(x, y, z))
    stride = seg + 1
    for iz in range(seg):
        for ix in range(seg):
            a = iz * stride + ix
            b = a + 1
            c = a + stride + 1
            d = a + stride
            faces.append((a, d, c, b))
    mesh = bpy.data.meshes.new("Alpine_Terrain_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new("Alpine_Terrain_152m", mesh)
    link_to(obj, col)
    mat_snow = make_pbr_mat(
        "Snow_Alpine_PBR",
        color=(0.74, 0.84, 0.96, 1.0),
        roughness=0.58,
        bump_image="terrain_bump.jpg",
    )
    obj.data.materials.append(mat_snow)


def build_aurora_ribbons(col: bpy.types.Collection) -> None:
    mat = make_pbr_mat(
        "Aurora_Ribbon",
        color=(0.1, 0.9, 0.72, 1.0),
        roughness=0.4,
        emission=(0.12, 0.95, 0.78, 1.0),
        emission_strength=3.8,
    )
    for k in range(2):
        curve_data = bpy.data.curves.new(f"Aurora_{k}", type="CURVE")
        curve_data.dimensions = "3D"
        curve_data.extrude = 6.5 if k == 0 else 4.8
        sp = curve_data.splines.new("POLY")
        pts = 24
        sp.points.add(pts - 1)
        for i in range(pts):
            t = i / float(pts - 1)
            x = (t - 0.5) * 140.0
            z = -46.0 - k * 14.0 + math.sin(t * math.pi * 2.0 + k * 1.4) * 12.0
            y = 32.0 + k * 5.0 + math.cos(t * math.pi * 3.0) * 3.0
            bx, by, bz = cpp_to_bl(x, y, z)
            sp.points[i].co = (bx, by, bz, 1.0)
        obj = bpy.data.objects.new(f"Aurora_Ribbon_{k}", curve_data)
        obj.data.materials.append(mat)
        link_to(obj, col)


def add_box(name: str, loc: tuple[float, float, float], scale: tuple[float, float, float], mat: bpy.types.Material, parent: bpy.types.Object | None, col: bpy.types.Collection) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    link_to(o, col)
    return o


def add_sphere(name: str, loc: tuple[float, float, float], radius: float, mat: bpy.types.Material, parent: bpy.types.Object | None, col: bpy.types.Collection, scale: tuple[float, float, float] = (1, 1, 1)) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=radius, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    link_to(o, col)
    return o


def build_portals(col: bpy.types.Collection) -> None:
    portals = [
        ("YOUTUBE", -12.5, -11.0, 42.0, (1.0, 0.25, 0.34, 1.0)),
        ("MAIL", 13.0, -10.5, -45.0, (0.28, 0.72, 1.0, 1.0)),
        ("WHATSAPP", -16.0, 6.5, 108.0, (0.22, 0.92, 0.56, 1.0)),
        ("GAMES", 16.5, 7.0, -108.0, (0.76, 0.42, 1.0, 1.0)),
        ("AUTOMATION", 0.0, -20.0, 0.0, (1.0, 0.75, 0.25, 1.0)),
    ]
    mat_stone = make_pbr_mat("Portal_Stone", color=(0.24, 0.28, 0.36, 1.0), roughness=0.85, image_name="facade_stone.jpg", tex_scale=2.0)
    mat_timber = make_pbr_mat("Portal_Timber", color=(0.30, 0.22, 0.18, 1.0), roughness=0.72, image_name="facade_timber.jpg", tex_scale=2.5)
    mat_roof = make_pbr_mat("Portal_Roof_Snow", color=(0.78, 0.88, 0.99, 1.0), roughness=0.52, image_name="terrain_snow.jpg", tex_scale=2.0)
    mat_win = make_pbr_mat("Portal_Window", color=(1.0, 0.86, 0.52, 1.0), roughness=0.2, emission=(1.0, 0.80, 0.40, 1.0), emission_strength=4.5)

    for label, x, z, yaw_deg, glow in portals:
        y = eval_terrain_height(x, z)
        root = bpy.data.objects.new(f"Portal_{label}", None)
        root.location = cpp_to_bl(x, y, z)
        root.rotation_euler = (0.0, 0.0, math.radians(-yaw_deg))
        link_to(root, col)
        mat_door = make_pbr_mat(f"Portal_Glow_{label}", color=glow, roughness=0.15, emission=glow, emission_strength=5.5)

        add_box(f"{label}_Base", (0, 0, 0.22), (3.8, 3.2, 0.44), mat_stone, root, col)
        add_box(f"{label}_Body", (0, 0, 1.45), (3.4, 2.8, 2.1), mat_timber, root, col)
        # Gabled snow roof slabs
        r1 = add_box(f"{label}_RoofL", (-1.05, 0, 2.92), (2.55, 3.4, 0.26), mat_roof, root, col)
        r1.rotation_euler = (0, math.radians(-32), 0)
        r2 = add_box(f"{label}_RoofR", (1.05, 0, 2.92), (2.55, 3.4, 0.26), mat_roof, root, col)
        r2.rotation_euler = (0, math.radians(32), 0)
        # Chimney
        add_box(f"{label}_Chimney", (0.95, 0.65, 3.35), (0.52, 0.52, 1.15), mat_stone, root, col)
        # Doorway facing village center (-Y in Blender when yaw=0)
        add_box(f"{label}_Door", (0, -1.43, 1.25), (1.15, 0.10, 1.85), mat_door, root, col)
        add_box(f"{label}_WinL", (-1.05, -1.42, 1.65), (0.56, 0.08, 0.56), mat_win, root, col)
        add_box(f"{label}_WinR", (1.05, -1.42, 1.65), (0.56, 0.08, 0.56), mat_win, root, col)

        # Sky beacon
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.20, depth=10.0, location=(0, 0, 8.2))
        beam = bpy.context.active_object
        beam.name = f"{label}_Beacon"
        beam.data.materials.append(make_pbr_mat(f"Beam_{label}", color=glow, emission=glow, emission_strength=2.2))
        beam.parent = root
        link_to(beam, col)


def build_trees(col: bpy.types.Collection) -> None:
    mat_trunk = make_pbr_mat("Pine_Trunk", color=(0.24, 0.15, 0.10, 1.0), roughness=0.9)
    mat_leaf = make_pbr_mat("Pine_Needle", color=(0.07, 0.24, 0.26, 1.0), roughness=0.75)
    mat_snowcap = make_pbr_mat("Pine_Snow", color=(0.82, 0.90, 0.99, 1.0), roughness=0.55)
    portal_coords = [(-12.5, -11.0), (13.0, -10.5), (-16.0, 6.5), (16.5, 7.0), (0.0, -20.0)]
    for i in range(48):
        ang = hash01(i * 19 + 3) * 2.0 * math.pi
        rad = 11.5 + hash01(i * 23 + 7) * 48.0
        tx, tz = math.cos(ang) * rad, math.sin(ang) * rad
        if abs(tx) < 5.5 and -24.0 < tz < 6.0:
            continue
        if any((tx - px) ** 2 + (tz - pz) ** 2 < 42.0 for px, pz in portal_coords):
            continue
        ty = eval_terrain_height(tx, tz)
        sc = 0.8 + hash01(i * 31 + 11) * 0.85
        root = bpy.data.objects.new(f"Pine_{i}", None)
        root.location = cpp_to_bl(tx, ty, tz)
        root.scale = (sc, sc, sc)
        link_to(root, col)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.2, depth=1.5, location=(0, 0, 0.75))
        tr = bpy.context.active_object
        tr.data.materials.append(mat_trunk)
        tr.parent = root
        link_to(tr, col)
        for ti, (tz_off, rad_b, h_c) in enumerate(((1.9, 1.42, 1.9), (2.95, 1.08, 1.65), (3.85, 0.72, 1.4))):
            bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=rad_b, radius2=0.04, depth=h_c, location=(0, 0, tz_off))
            cn = bpy.context.active_object
            cn.data.materials.append(mat_leaf if ti < 2 else mat_snowcap)
            cn.parent = root
            link_to(cn, col)


def build_space_elements(col: bpy.types.Collection) -> None:
    mat_planet = make_pbr_mat("Ringed_Planet", color=(0.24, 0.56, 0.94, 1.0), roughness=0.45, emission=(0.08, 0.20, 0.45, 1.0), emission_strength=0.9)
    planet = add_sphere("ORYON_Planet", cpp_to_bl(34.0, 44.0, -68.0), 6.2, mat_planet, None, col)
    bpy.ops.mesh.primitive_torus_add(major_radius=10.5, minor_radius=0.32, location=planet.location, rotation=(math.radians(24), math.radians(12), 0))
    ring = bpy.context.active_object
    ring.name = "ORYON_Planet_Ring"
    ring.data.materials.append(make_pbr_mat("Planet_Ring_Mat", color=(0.62, 0.84, 1.0, 1.0), emission=(0.35, 0.68, 1.0, 1.0), emission_strength=1.4))
    link_to(ring, col)

    mat_rock = make_pbr_mat("Asteroid_Rock", color=(0.38, 0.44, 0.54, 1.0), roughness=0.88)
    for i in range(42):
        ang = hash01(i * 61 + 1) * 2.0 * math.pi
        dist = 18.0 + hash01(i * 67 + 2) * 24.0
        ay = 24.0 + hash01(i * 71 + 3) * 12.0
        ar = 0.28 + hash01(i * 73 + 4) * 0.55
        ast = add_sphere(f"Asteroid_{i}", cpp_to_bl(math.cos(ang) * dist, ay, math.sin(ang) * dist), ar, mat_rock, None, col)
        ast.rotation_euler = (i * 0.3, i * 0.5, i * 0.2)


def build_and_animate_raccoon(col: bpy.types.Collection) -> dict[str, bpy.types.Object]:
    mat_fur = make_pbr_mat("Raccoon_Fur", color=(0.46, 0.41, 0.36, 1.0), roughness=0.72, image_name="raccoon_fur.jpg", bump_image="raccoon_fur_bump.jpg", tex_scale=2.0)
    mat_suit = make_pbr_mat("Raccoon_Armor", color=(0.24, 0.28, 0.35, 1.0), roughness=0.35, metallic=0.65)
    mat_mask = make_pbr_mat("Raccoon_Mask", color=(0.06, 0.06, 0.09, 1.0), roughness=0.65)
    mat_cream = make_pbr_mat("Raccoon_Snout", color=(0.82, 0.78, 0.72, 1.0), roughness=0.7)
    mat_eye = make_pbr_mat("Raccoon_Eye_Amber", color=(1.0, 0.78, 0.24, 1.0), emission=(1.0, 0.76, 0.22, 1.0), emission_strength=6.0)
    mat_core = make_pbr_mat("ORYON_Arc_Core", color=(0.18, 0.90, 1.0, 1.0), emission=(0.18, 0.92, 1.0, 1.0), emission_strength=7.5)
    mat_flame = make_pbr_mat("Jetpack_Plasma", color=(0.2, 0.88, 1.0, 1.0), emission=(0.22, 0.92, 1.0, 1.0), emission_strength=9.0)

    root = bpy.data.objects.new("ORYON_Raccoon_Rig", None)
    root.location = cpp_to_bl(0.0, eval_terrain_height(0.0, 1.3), 1.3)
    link_to(root, col)

    # Sculpted rounded Torso, Harness, Shoulder Pauldrons & Arc Core
    add_sphere("Torso", (0, 0, 0.92), 0.34, mat_suit, root, col, scale=(1.02, 0.78, 1.15))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.295, minor_radius=0.042, location=(0, 0, 0.88))
    belt = bpy.context.active_object
    belt.name = "Chest_Strap"
    belt.scale = (1.12, 0.86, 1.0)
    belt.data.materials.append(mat_mask)
    belt.parent = root
    link_to(belt, col)
    for side in (-1, 1):
        add_sphere(f"Pauldron_{'L' if side < 0 else 'R'}", (side * 0.34, 0, 1.16), 0.145, mat_suit, root, col)
    add_sphere("Arc_Core", (0, -0.27, 1.03), 0.095, mat_core, root, col)
    add_box("Jetpack", (0, 0.28, 0.95), (0.42, 0.18, 0.48), mat_suit, root, col)

    flames = []
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.08, radius2=0.01, depth=0.85, location=(side * 0.13, 0.26, 0.30), rotation=(math.pi, 0, 0))
        fl = bpy.context.active_object
        fl.name = f"Thruster_Flame_{'L' if side < 0 else 'R'}"
        fl.data.materials.append(mat_flame)
        fl.parent = root
        link_to(fl, col)
        flames.append(fl)

    # Head pivot
    head = bpy.data.objects.new("Head_Pivot", None)
    head.location = (0, -0.02, 1.48)
    head.parent = root
    link_to(head, col)
    add_sphere("Cranium", (0, 0, 0), 0.28, mat_fur, head, col, scale=(1.16, 1.04, 0.96))
    add_box("Bandit_Mask", (0, -0.22, 0.03), (0.42, 0.11, 0.14), mat_mask, head, col)
    add_sphere("Eye_L", (-0.115, -0.285, 0.04), 0.048, mat_eye, head, col)
    add_sphere("Eye_R", (0.115, -0.285, 0.04), 0.048, mat_eye, head, col)
    add_sphere("Snout", (0, -0.29, -0.05), 0.11, mat_cream, head, col, scale=(1.0, 1.28, 0.72))
    add_sphere("Nose", (0, -0.42, -0.02), 0.04, mat_mask, head, col)

    jaw = add_box("Speaking_Jaw", (0, -0.26, -0.14), (0.17, 0.13, 0.05), mat_cream, head, col)
    ears = []
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.095, radius2=0.015, depth=0.25, location=(side * 0.20, 0.02, 0.28), rotation=(0, side * math.radians(16), 0))
        ear = bpy.context.active_object
        ear.name = f"Ear_{'L' if side < 0 else 'R'}"
        ear.data.materials.append(mat_fur)
        ear.parent = head
        link_to(ear, col)
        ears.append(ear)

    # Sculpted Arms & Legs
    arms = []
    legs = []
    for side, tag in ((-1, "L"), (1, "R")):
        ap = bpy.data.objects.new(f"Arm_Pivot_{tag}", None)
        ap.location = (side * 0.40, 0, 1.14)
        ap.parent = root
        link_to(ap, col)
        add_sphere(f"Arm_{tag}", (0, 0, -0.21), 0.105, mat_fur, ap, col, scale=(0.95, 0.95, 2.25))
        add_sphere(f"Gauntlet_{tag}", (0, 0, -0.44), 0.105, mat_suit, ap, col, scale=(1.0, 1.0, 1.15))
        arms.append(ap)

        lp = bpy.data.objects.new(f"Leg_Pivot_{tag}", None)
        lp.location = (side * 0.17, 0, 0.56)
        lp.parent = root
        link_to(lp, col)
        add_sphere(f"Leg_{tag}", (0, 0, -0.23), 0.115, mat_suit, lp, col, scale=(1.0, 1.0, 2.15))
        add_sphere(f"Boot_{tag}", (0, -0.06, -0.49), 0.115, mat_mask, lp, col, scale=(1.02, 1.55, 0.72))
        legs.append(lp)

    # 4-segment striped tail
    tail_segs = []
    parent_t = root
    for i in range(4):
        tp = bpy.data.objects.new(f"Tail_Seg_{i}", None)
        tp.location = (0, 0.22 if i == 0 else 0.22, 0.68 if i == 0 else 0.0)
        tp.parent = parent_t
        link_to(tp, col)
        add_sphere(f"Tail_Geo_{i}", (0, 0.12, 0), 0.11 - i * 0.012, mat_fur if i % 2 == 0 else mat_mask, tp, col, scale=(1.0, 1.4, 0.92))
        tail_segs.append(tp)
        parent_t = tp

    # Keyframe 240-frame cinematic animation (24 fps = 10s)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 240
    scene.render.fps = 24

    for f in range(1, 241, 4):
        scene.frame_set(f)
        t = (f - 1) / 24.0
        # Phase 1 (1..60): Idle talk & wave at village center
        if f <= 60:
            rx, rz = 0.0, 1.3
            ry = eval_terrain_height(rx, rz) + math.sin(t * 2.2) * 0.03
            root.location = cpp_to_bl(rx, ry, rz)
            root.rotation_euler = (0, 0, math.sin(t * 0.9) * 0.12)
            jaw.location.z = -0.14 - abs(math.sin(t * 10.5)) * 0.06
            arms[1].rotation_euler = (math.radians(-42 + math.sin(t * 7.5) * 14), math.radians(-110), math.radians(-16))
            arms[0].rotation_euler = (math.radians(-14), math.radians(16), math.radians(10))
            legs[0].rotation_euler = (0, 0, 0)
            legs[1].rotation_euler = (0, 0, 0)
            for fl in flames:
                fl.scale = (0.01, 0.01, 0.01)
        # Phase 2 (61..136): Sprint toward AUTOMATION portal
        elif f <= 136:
            p = (f - 60) / 76.0
            rx, rz = 0.0, 1.3 + (-16.0 - 1.3) * p
            ry = eval_terrain_height(rx, rz) + abs(math.sin(t * 9.0)) * 0.12
            root.location = cpp_to_bl(rx, ry, rz)
            root.rotation_euler = (math.radians(14), 0, math.pi)
            swing = math.sin(t * 9.0) * math.radians(42)
            arms[0].rotation_euler = (swing, 0, 0)
            arms[1].rotation_euler = (-swing, 0, 0)
            legs[0].rotation_euler = (-swing, 0, 0)
            legs[1].rotation_euler = (swing, 0, 0)
            jaw.location.z = -0.14
            for fl in flames:
                fl.scale = (0.01, 0.01, 0.01)
        # Phase 3 (137..240): Jetpack launch straight into outer space!
        else:
            p = (f - 136) / 104.0
            ease = p * p * (3.0 - 2.0 * p)
            rx = math.sin(p * math.pi * 1.5) * 2.5
            rz = -16.0 + 10.0 * ease
            ry = eval_terrain_height(rx, rz) + 28.0 * ease
            root.location = cpp_to_bl(rx, ry, rz)
            root.rotation_euler = (math.radians(28 * (1.0 - ease)), 0, math.pi * (1.0 - ease))
            arms[0].rotation_euler = (math.radians(-145), 0, math.radians(20))
            arms[1].rotation_euler = (math.radians(-145), 0, math.radians(-20))
            legs[0].rotation_euler = (math.radians(22), 0, 0)
            legs[1].rotation_euler = (math.radians(-16), 0, 0)
            jaw.location.z = -0.14 - abs(math.sin(t * 8.0)) * 0.04
            fl_sc = 0.85 + math.sin(t * 28.0) * 0.25
            for fl in flames:
                fl.scale = (fl_sc, fl_sc, fl_sc * 1.4)

        head.rotation_euler = (math.sin(t * 1.8) * 0.08, math.cos(t * 1.4) * 0.06, math.sin(t * 2.3) * 0.14)
        for i, tp in enumerate(tail_segs):
            tp.rotation_euler = (math.sin(t * 4.5 - i * 0.5) * 0.16, 0, math.cos(t * 3.8 - i * 0.4) * 0.18)

        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)
        head.keyframe_insert("rotation_euler", frame=f)
        jaw.keyframe_insert("location", frame=f)
        for a in arms:
            a.keyframe_insert("rotation_euler", frame=f)
        for l in legs:
            l.keyframe_insert("rotation_euler", frame=f)
        for fl in flames:
            fl.keyframe_insert("scale", frame=f)
        for tp in tail_segs:
            tp.keyframe_insert("rotation_euler", frame=f)

    return {"root": root, "head": head}


def setup_camera(col: bpy.types.Collection, target: bpy.types.Object) -> None:
    cam_data = bpy.data.cameras.new("ORYON_Cam")
    cam_data.lens = 35.0
    cam_data.clip_end = 400.0
    cam = bpy.data.objects.new("ORYON_Cam", cam_data)
    link_to(cam, col)
    bpy.context.scene.camera = cam

    tr = cam.constraints.new(type="TRACK_TO")
    tr.target = target
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"

    # Showcase orbit keyframe sweep (low cinematic angle showing aurora + planet + cottages!)
    for f, cx, cy, cz in (
        (1, 2.8, 1.55, 6.4),
        (60, -2.6, 1.65, 5.8),
        (136, -6.5, 4.2, -10.5),
        (240, 8.5, 29.0, 2.5),
    ):
        cam.location = cpp_to_bl(cx, cy, cz)
        cam.keyframe_insert("location", frame=f)


def configure_render_and_export() -> None:
    scene = bpy.context.scene
    # Pick best available EEVEE engine for Blender 4.x / 5.x compatibility
    engines = [item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items]
    for cand in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        if cand in engines:
            scene.render.engine = cand
            break
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"
    scene.frame_set(18)

    blend_path = OUT_DIR / "oryon_world.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"SAVED_BLEND={blend_path}")

    # Export GLB if exporter is available
    glb_path = OUT_DIR / "oryon_world.glb"
    try:
        bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB", export_animations=True)
        print(f"SAVED_GLB={glb_path}")
    except Exception as exc:
        print(f"GLB_EXPORT_SKIP={exc}")

    # Render showcase preview frame
    if os.environ.get("ORYON_SKIP_RENDER", "0") != "1":
        preview_path = OUT_DIR / "oryon_world_preview.png"
        scene.render.filepath = str(preview_path)
        bpy.ops.render.render(write_still=True)
        print(f"SAVED_PREVIEW={preview_path}")


def main() -> None:
    clear_scene()
    col_world = make_collection("ORYON_World")
    col_char = make_collection("ORYON_Character")
    col_lights = make_collection("ORYON_Lighting")
    setup_world_and_lighting(col_lights)
    build_terrain(col_world)
    build_aurora_ribbons(col_world)
    build_portals(col_world)
    build_trees(col_world)
    build_space_elements(col_world)
    rig = build_and_animate_raccoon(col_char)
    setup_camera(col_lights, rig["head"])
    configure_render_and_export()
    print("ORYON_BLENDER_BUILD=COMPLETE")


if __name__ == "__main__":
    main()
