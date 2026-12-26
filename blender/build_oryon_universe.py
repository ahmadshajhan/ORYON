"""Blender 5.3.1 Procedural Builder for the Unified ORYON 3D Virtual AI Universe & Rigged Young-Man Avatar.

Generates TWO optimized, PBR-textured glTF 2.0 assets directly into the unified ORYON HUD:
    C:\\Assistant\\hud\\public\\models\\oryon_universe.glb
    C:\\Assistant\\hud\\public\\models\\oryon_avatar.glb

Also saves editable .blend files and renders 3 showcase verification frames:
    C:\\Assistant\\blender\\oryon_universe_preview.png
    C:\\Assistant\\blender\\oryon_interior_preview.png
    C:\\Assistant\\blender\\oryon_avatar_preview.png

Run headless:
    "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python-exit-code 1 --python C:\\Assistant\\blender\\build_oryon_universe.py
"""

from __future__ import annotations

import math
import os
from pathlib import Path

try:
    import bpy
    import bmesh
    from mathutils import Vector, Matrix, Euler
except ImportError as exc:
    print("Must run inside Blender!")
    raise SystemExit(1) from exc

ROOT = Path(r"C:\Assistant")
ASSETS = ROOT / "hud" / "public" / "assets"
MODELS_OUT = ROOT / "hud" / "public" / "models"
BLENDER_OUT = ROOT / "blender"
MODELS_OUT.mkdir(parents=True, exist_ok=True)
BLENDER_OUT.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Coordinate Convention: Three.js (Y-up: x, y, z) <-> Blender (Z-up: x, -z, y)
# When exported with export_yup=True, Blender (x, -z, y) becomes Three.js (x, y, z) EXACTLY!
# ---------------------------------------------------------------------------
def tw(x: float, y: float, z: float) -> tuple[float, float, float]:
    return (float(x), float(-z), float(y))


def hash01(s: int) -> float:
    s = ((s ^ 61) ^ (s >> 16)) & 0xFFFFFFFF
    s = (s * 9) & 0xFFFFFFFF
    s = s ^ (s >> 4)
    s = (s * 0x27D4EB2D) & 0xFFFFFFFF
    s = s ^ (s >> 15)
    return (s & 0x00FFFFFF) / float(0x01000000)


def eval_height(x: float, z: float) -> float:
    """Flat central village courtyard (r<13.5m), gentle green meadows (13.5..26m), alpine mountains (>26m)."""
    r = math.sqrt(x * x + z * z)
    if r <= 13.5:
        return 0.0
    t = min(1.0, (r - 13.5) / 14.0)
    gentle = (0.65 * math.sin(x * 0.12) * math.cos(z * 0.13) + 0.35 * math.sin(x * 0.23 + z * 0.19)) * t
    if r <= 24.0:
        return max(0.0, gentle * 0.5)
    m = (r - 24.0) / 38.0
    ang = math.atan2(z, x)
    peaks = 0.62 + 0.38 * math.sin(ang * 5.0 + 0.7) * math.cos(ang * 3.0 - 0.4)
    ridge = min(22.0, (m ** 1.65) * 18.5 * peaks)
    # Keep dramatic peaks behind the villa (-Z) and lower valley opening in front (+Z)
    opening = 0.38 if z > 18.0 and abs(x) < 16.0 else 1.0
    return max(0.0, gentle + ridge * opening)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_col(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_mat(
    name: str,
    color: tuple[float, float, float, float],
    roughness: float = 0.6,
    metallic: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    image_name: str | None = None,
    bump_image: str | None = None,
    coat: float = 0.0,
    tex_scale: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (480, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (160, 0)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Alpha" in bsdf.inputs and alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if image_name:
        p = ASSETS / image_name
        if p.exists():
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (tex_scale, tex_scale, tex_scale)
            nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(str(p), check_existing=True)
            tex.projection = "BOX"
            tex.projection_blend = 0.25
            nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if bump_image:
        bp = ASSETS / bump_image
        if bp.exists():
            bt = nt.nodes.new("ShaderNodeTexImage")
            bt.image = bpy.data.images.load(str(bp), check_existing=True)
            bt.image.colorspace_settings.name = "Non-Color"
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.22
            nt.links.new(bt.outputs["Color"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def add_box(
    name: str,
    loc_tw: tuple[float, float, float],
    size_tw: tuple[float, float, float],
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    parent: bpy.types.Object | None = None,
    bevel: float = 0.0,
    rot_y_deg: float = 0.0,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=tw(*loc_tw))
    o = bpy.context.active_object
    o.name = name
    o.scale = (size_tw[0], size_tw[2], size_tw[1])
    if rot_y_deg != 0.0:
        o.rotation_euler = (0.0, 0.0, math.radians(rot_y_deg))
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0.0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    link_to(o, col)
    return o


def add_cyl(
    name: str,
    loc_tw: tuple[float, float, float],
    r1: float,
    r2: float,
    h: float,
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    verts: int = 16,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=h, location=tw(*loc_tw))
    o = bpy.context.active_object
    o.name = name
    for poly in o.data.polygons:
        poly.use_smooth = True
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    link_to(o, col)
    return o


def add_uv_sphere(
    name: str,
    loc_tw: tuple[float, float, float],
    radius: float,
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    scale_tw: tuple[float, float, float] = (1.0, 1.0, 1.0),
    segs: int = 20,
    rings: int = 14,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=radius, location=tw(*loc_tw))
    o = bpy.context.active_object
    o.name = name
    o.scale = (scale_tw[0], scale_tw[2], scale_tw[1])
    for poly in o.data.polygons:
        poly.use_smooth = True
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    link_to(o, col)
    return o


def set_eevee_engine() -> None:
    scene = bpy.context.scene
    engines = [item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items]
    for cand in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        if cand in engines:
            scene.render.engine = cand
            break


# ---------------------------------------------------------------------------
# PART 1: Build Complete ORYON Virtual AI Universe (oryon_universe.glb)
# ---------------------------------------------------------------------------
def build_universe() -> None:
    clear_scene()
    col_land = make_col("Landscape")
    col_villa = make_col("AI_Villa_HQ")
    col_portals = make_col("App_Pavilions")
    col_nature = make_col("Garden_Forest")
    col_space = make_col("Space_Orbit")
    col_lights = make_col("Preview_Lights")

    # Shared PBR Materials
    m_stone = make_mat("Stone_PBR", (0.34, 0.37, 0.43, 1.0), roughness=0.84, image_name="facade_stone.jpg", tex_scale=2.5)
    m_timber = make_mat("Timber_PBR", (0.42, 0.28, 0.18, 1.0), roughness=0.68, image_name="facade_timber.jpg", tex_scale=2.0)
    m_plaster = make_mat("Wall_Plaster", (0.86, 0.88, 0.92, 1.0), roughness=0.72)
    m_slate = make_mat("Roof_Slate", (0.14, 0.18, 0.25, 1.0), roughness=0.45, metallic=0.18)
    m_metal = make_mat("Dark_Metal", (0.16, 0.20, 0.26, 1.0), roughness=0.30, metallic=0.82)
    m_glass = make_mat("Glass_Facade", (0.58, 0.80, 0.96, 1.0), roughness=0.06, metallic=0.15, alpha=0.30, coat=0.9)
    m_floor = make_mat("Oak_Floor", (0.48, 0.33, 0.20, 1.0), roughness=0.48, coat=0.25)
    m_cyan = make_mat("Neon_Cyan", (0.14, 0.88, 1.0, 1.0), roughness=0.15, emission=(0.14, 0.90, 1.0, 1.0), emission_strength=4.8)
    m_warm = make_mat("Warm_Glow", (1.0, 0.82, 0.46, 1.0), roughness=0.2, emission=(1.0, 0.78, 0.38, 1.0), emission_strength=4.0)
    m_water = make_mat("Pond_Water", (0.10, 0.46, 0.68, 1.0), roughness=0.06, metallic=0.25, alpha=0.80, coat=1.0)
    m_road = make_mat("Stone_Road", (0.28, 0.31, 0.36, 1.0), roughness=0.78)
    m_grass_dark = make_mat("Grass_Deep", (0.14, 0.34, 0.20, 1.0), roughness=0.85)
    m_bark = make_mat("Tree_Bark", (0.26, 0.17, 0.11, 1.0), roughness=0.92)
    m_pine = make_mat("Pine_Foliage", (0.09, 0.29, 0.20, 1.0), roughness=0.78)
    m_oak = make_mat("Oak_Foliage", (0.18, 0.42, 0.20, 1.0), roughness=0.74)
    m_sofa = make_mat("Fabric_Sofa", (0.20, 0.26, 0.38, 1.0), roughness=0.88)
    m_desk = make_mat("Desk_Walnut", (0.28, 0.18, 0.12, 1.0), roughness=0.35, coat=0.45)

    # 1. Sculpted Valley & Snow-Capped Mountain Terrain (vertex colors!)
    half = 68.0
    seg = 84
    step = (half * 2.0) / seg
    verts, faces = [], []
    for iz in range(seg + 1):
        z = -half + iz * step
        for ix in range(seg + 1):
            x = -half + ix * step
            verts.append(tw(x, eval_height(x, z), z))
    stride = seg + 1
    for iz in range(seg):
        for ix in range(seg):
            a = iz * stride + ix
            faces.append((a, a + stride, a + stride + 1, a + 1))

    mesh = bpy.data.meshes.new("Universe_Terrain_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth = True

    # Vertex color attribute for lush meadow -> alpine rock -> snow peaks
    vc_layer = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            bx, by, bz = verts[vi]
            h = bz  # Three.js Y
            r = math.sqrt(bx * bx + by * by)
            if r < 10.5:
                col_rgb = (0.23, 0.40, 0.25, 1.0)
            elif h < 2.2:
                col_rgb = (0.17, 0.37, 0.21, 1.0)
            elif h < 6.5:
                t = (h - 2.2) / 4.3
                col_rgb = (0.17 + 0.19 * t, 0.37 - 0.03 * t, 0.21 + 0.17 * t, 1.0)
            elif h < 11.5:
                col_rgb = (0.36, 0.38, 0.44, 1.0)
            else:
                t = min(1.0, (h - 11.5) / 4.5)
                col_rgb = (0.36 + 0.56 * t, 0.38 + 0.56 * t, 0.44 + 0.54 * t, 1.0)
            vc_layer.data[li].color = col_rgb

    m_terrain = bpy.data.materials.new("Universe_Terrain_Mat")
    if bpy.app.version < (5, 0, 0):
        m_terrain.use_nodes = True
    nt = m_terrain.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Color"
    nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88

    terr_obj = bpy.data.objects.new("Universe_Terrain", mesh)
    terr_obj.data.materials.append(m_terrain)
    link_to(terr_obj, col_land)

    # 2. Central Courtyard Plaza & Paved Stone Roads (clean non-overlapping heights = zero z-fighting!)
    add_box("Road_Main_NS", (0.0, 0.015, 4.5), (2.5, 0.03, 17.5), m_road, col_land, bevel=0.015)
    add_box("Road_Cross_EW", (0.0, 0.022, -1.8), (15.5, 0.03, 1.8), m_road, col_land, bevel=0.015)
    add_box("Path_Pond", (3.8, 0.018, 1.8), (5.0, 0.03, 1.25), m_road, col_land, bevel=0.015)
    add_box("Path_Garden", (-3.5, 0.018, 1.9), (4.5, 0.03, 1.25), m_road, col_land, bevel=0.015)
    m_plaza = make_mat("Plaza_Stone", (0.24, 0.28, 0.34, 1.0), roughness=0.68, metallic=0.08)
    add_cyl("Courtyard_Plaza", (0.0, 0.045, 0.5), 4.15, 4.45, 0.05, m_plaza, col_land, verts=40)

    # Subtle glowing plaza curb ring
    bpy.ops.mesh.primitive_torus_add(major_radius=4.22, minor_radius=0.042, location=tw(0.0, 0.08, 0.5))
    ring = bpy.context.active_object
    ring.name = "Plaza_Glow_Ring"
    ring.data.materials.append(m_cyan)
    link_to(ring, col_land)

    # 3. Hero Modern AI Villa HQ — Exterior AND Walkable Interior + Hinged Door!
    # Footprint: X in [-3.4, 3.4], Z in [-9.2, -3.8], Floor Y = 0.22, Ceiling Y = 3.25
    add_box("Villa_Foundation", (0.0, 0.11, -6.5), (7.2, 0.22, 5.8), m_stone, col_villa, bevel=0.03)
    add_box("Villa_Floor", (0.0, 0.23, -6.5), (6.6, 0.04, 5.2), m_floor, col_villa)
    # Back wall, left wall, right wall
    add_box("Villa_Wall_Back", (0.0, 1.75, -9.05), (6.8, 3.05, 0.24), m_plaster, col_villa)
    add_box("Villa_Wall_Left", (-3.3, 1.75, -6.5), (0.24, 3.05, 5.2), m_timber, col_villa)
    add_box("Villa_Wall_Right", (3.3, 1.75, -6.5), (0.24, 3.05, 5.2), m_timber, col_villa)
    # Front wall split around doorway opening (X in [-0.72, 0.72], Y in [0.22, 2.38])
    add_box("Villa_Front_Left", (-2.05, 1.75, -3.95), (2.68, 3.05, 0.24), m_plaster, col_villa)
    add_box("Villa_Front_Right", (2.05, 1.75, -3.95), (2.68, 3.05, 0.24), m_plaster, col_villa)
    add_box("Villa_Front_Header", (0.0, 2.82, -3.95), (1.50, 0.90, 0.24), m_plaster, col_villa)
    # Warm backlit architectural front windows with dark frames
    m_win_glow = make_mat("Villa_Win_Glow", (1.0, 0.88, 0.64, 1.0), roughness=0.12, emission=(1.0, 0.82, 0.48, 1.0), emission_strength=1.55, coat=0.9)
    for wx in (-2.05, 2.05):
        add_box(f"Villa_WinFrame_{'L' if wx < 0 else 'R'}", (wx, 1.72, -3.82), (2.06, 1.92, 0.08), m_metal, col_villa)
        add_box(f"Villa_Window_{'L' if wx < 0 else 'R'}", (wx, 1.72, -3.79), (1.88, 1.74, 0.04), m_win_glow, col_villa)
        add_box(f"Villa_WinMullion_{'L' if wx < 0 else 'R'}", (wx, 1.72, -3.76), (0.06, 1.74, 0.04), m_metal, col_villa)
    # Front porch steps
    add_box("Villa_Step_1", (0.0, 0.09, -3.35), (2.6, 0.18, 0.75), m_stone, col_villa, bevel=0.02)

    # Door frame + HINGED Villa_Front_Door (origin EXACTLY at left hinge edge so rotating swings smoothly!)
    add_box("Door_Frame_L", (-0.75, 1.32, -3.95), (0.10, 2.22, 0.28), m_metal, col_villa)
    add_box("Door_Frame_R", (0.75, 1.32, -3.95), (0.10, 2.22, 0.28), m_metal, col_villa)
    add_box("Door_Frame_T", (0.0, 2.40, -3.95), (1.60, 0.10, 0.28), m_metal, col_villa)

    door_pivot = bpy.data.objects.new("Villa_Front_Door", None)
    door_pivot.location = tw(-0.70, 0.24, -3.95)
    link_to(door_pivot, col_villa)
    door_panel = add_box("Villa_Door_Panel", (0.0, 1.30, -3.95), (1.38, 2.12, 0.08), m_timber, col_villa, bevel=0.015)
    door_glass = add_box("Villa_Door_Glass", (0.0, 1.48, -3.95), (0.58, 1.15, 0.10), m_glass, col_villa)
    door_handle = add_box("Villa_Door_Handle", (0.54, 1.24, -3.85), (0.06, 0.24, 0.08), m_cyan, col_villa)
    # Reparent keeping exact world transform!
    for ch in (door_panel, door_glass, door_handle):
        mw = ch.matrix_world.copy()
        ch.parent = door_pivot
        ch.matrix_parent_inverse = door_pivot.matrix_world.inverted()
        ch.matrix_world = mw

    # Architectural cantilevered roof + glowing neon eaves trim + skylight
    add_box("Villa_Roof_Slab", (0.0, 3.42, -6.35), (8.2, 0.34, 6.7), m_slate, col_villa, bevel=0.04)
    add_box("Villa_Roof_Trim", (0.0, 3.24, -3.02), (8.16, 0.06, 0.06), m_cyan, col_villa)
    add_box("Villa_Roof_Upper", (-1.1, 3.85, -6.7), (5.2, 0.56, 4.4), m_timber, col_villa, bevel=0.03)
    add_box("Villa_Skylight", (-1.1, 4.15, -6.7), (3.4, 0.08, 2.4), m_glass, col_villa)

    # Interior AI Command Desk, Triple Holographic Monitors, Chair, Sofa, Lamp, Bookshelf
    add_box("AI_Desk_Top", (0.0, 0.98, -8.05), (2.55, 0.08, 0.92), m_desk, col_villa, bevel=0.02)
    add_box("AI_Desk_Leg_L", (-1.14, 0.60, -8.05), (0.10, 0.72, 0.80), m_metal, col_villa)
    add_box("AI_Desk_Leg_R", (1.14, 0.60, -8.05), (0.10, 0.72, 0.80), m_metal, col_villa)
    # Triple AI monitors
    add_box("AI_Screen_Main", (0.0, 1.48, -8.32), (1.18, 0.68, 0.05), m_cyan, col_villa, bevel=0.01)
    add_box("AI_Screen_L", (-0.98, 1.44, -8.14), (0.72, 0.56, 0.04), m_cyan, col_villa, rot_y_deg=24.0)
    add_box("AI_Screen_R", (0.98, 1.44, -8.14), (0.72, 0.56, 0.04), m_cyan, col_villa, rot_y_deg=-24.0)
    # Chair
    add_cyl("Chair_Base", (0.0, 0.30, -7.12), 0.30, 0.06, 0.10, m_metal, col_villa, verts=12)
    add_cyl("Chair_Stem", (0.0, 0.46, -7.12), 0.04, 0.04, 0.36, m_metal, col_villa, verts=10)
    add_box("Chair_Seat", (0.0, 0.64, -7.12), (0.56, 0.08, 0.54), m_sofa, col_villa, bevel=0.02)
    add_box("Chair_Back", (0.0, 1.02, -6.88), (0.54, 0.72, 0.08), m_sofa, col_villa, bevel=0.02)
    # Cozy lounge sofa on left wall
    add_box("Sofa_Base", (-2.45, 0.48, -5.65), (0.95, 0.46, 2.25), m_sofa, col_villa, bevel=0.04)
    add_box("Sofa_Back", (-2.86, 0.82, -5.65), (0.18, 0.68, 2.25), m_sofa, col_villa, bevel=0.03)
    # Pendant ceiling glow lamp
    add_cyl("Pendant_Wire", (0.0, 2.86, -6.4), 0.015, 0.015, 0.76, m_metal, col_villa, verts=8)
    add_uv_sphere("Pendant_Bulb", (0.0, 2.45, -6.4), 0.24, m_warm, col_villa, scale_tw=(1.2, 0.65, 1.2))
    # Bookshelf / Server rack on right wall
    add_box("Server_Rack", (2.68, 1.32, -7.85), (0.62, 2.15, 1.20), m_metal, col_villa, bevel=0.02)
    add_box("Server_Strip", (2.36, 1.32, -7.85), (0.04, 1.65, 0.14), m_cyan, col_villa)

    # 4. Four Interactive App Pavilions
    pavilions = [
        ("Portal_YouTube", (-6.8, 0.0, -3.2), 38.0, (1.0, 0.25, 0.34, 1.0)),
        ("Portal_Mail", (7.0, 0.0, -3.0), -38.0, (0.24, 0.74, 1.0, 1.0)),
        ("Portal_WhatsApp", (-8.5, 0.0, 4.5), 112.0, (0.20, 0.90, 0.56, 1.0)),
        ("Portal_Games", (8.8, 0.0, 4.8), -112.0, (0.76, 0.40, 1.0, 1.0)),
    ]
    for pname, (px, py, pz), rot_d, accent in pavilions:
        proot = bpy.data.objects.new(pname, None)
        proot.location = tw(px, py, pz)
        proot.rotation_euler = (0.0, 0.0, math.radians(-rot_d))
        link_to(proot, col_portals)
        m_acc = make_mat(f"Mat_{pname}", accent, roughness=0.2, emission=accent, emission_strength=4.2)

        add_box(f"{pname}_Base", (px, 0.16, pz), (3.1, 0.32, 2.6), m_stone, col_portals, parent=proot, bevel=0.03)
        add_box(f"{pname}_Body", (px, 1.28, pz), (2.7, 2.0, 2.2), m_timber, col_portals, parent=proot, bevel=0.02)
        add_box(f"{pname}_Roof", (px, 2.44, pz), (3.4, 0.28, 3.0), m_slate, col_portals, parent=proot, bevel=0.03)
        add_box(f"{pname}_Screen", (px, 1.25, pz + 1.13), (1.35, 1.55, 0.08), m_acc, col_portals, parent=proot)
        add_box(f"{pname}_WinL", (px - 0.95, 1.48, pz + 1.12), (0.48, 0.65, 0.06), m_warm, col_portals, parent=proot)
        add_box(f"{pname}_WinR", (px + 0.95, 1.48, pz + 1.12), (0.48, 0.65, 0.06), m_warm, col_portals, parent=proot)
        # Fix local parenting offsets properly
        for child in list(proot.children):
            child.location = (child.location.x - proot.location.x, child.location.y - proot.location.y, child.location.z - proot.location.z)

    # 5. Courtyard Water Pond + Wooden Bridge (cleanly outside plaza ring!)
    add_cyl("Pond_Water_Surface", (6.9, 0.055, 1.8), 2.15, 2.15, 0.04, m_water, col_nature, verts=36)
    bpy.ops.mesh.primitive_torus_add(major_radius=2.20, minor_radius=0.20, location=tw(6.9, 0.08, 1.8))
    pond_rim = bpy.context.active_object
    pond_rim.name = "Pond_Stone_Rim"
    pond_rim.scale = (1.0, 1.0, 0.45)
    pond_rim.data.materials.append(m_stone)
    link_to(pond_rim, col_nature)
    add_box("Pond_Bridge", (6.9, 0.24, 1.8), (1.05, 0.08, 4.1), m_timber, col_nature, bevel=0.02, rot_y_deg=18.0)

    # 6. Garden Beds, Benches, Street Lanterns & Boulders
    add_box("Garden_Bed_L", (-5.6, 0.14, 2.0), (2.8, 0.28, 2.0), m_stone, col_nature, bevel=0.03)
    add_box("Garden_Soil_L", (-5.6, 0.24, 2.0), (2.45, 0.12, 1.65), m_grass_dark, col_nature)
    for bi, (bx, bz) in enumerate(((-3.9, 1.4), (-3.9, 2.7), (2.9, 3.8))):
        add_box(f"Bench_Seat_{bi}", (bx, 0.46, bz), (1.2, 0.07, 0.42), m_timber, col_nature, bevel=0.015)
        add_box(f"Bench_LegL_{bi}", (bx - 0.46, 0.23, bz), (0.08, 0.46, 0.36), m_metal, col_nature)
        add_box(f"Bench_LegR_{bi}", (bx + 0.46, 0.23, bz), (0.08, 0.46, 0.36), m_metal, col_nature)

    for li, (lx, lz) in enumerate(((-2.2, 3.2), (2.2, 3.2), (-2.2, -1.6), (2.2, -1.6), (-4.5, 4.8), (4.5, 4.8))):
        add_cyl(f"Lantern_Pole_{li}", (lx, 1.25, lz), 0.055, 0.04, 2.5, m_metal, col_nature, verts=10)
        add_uv_sphere(f"Lantern_Orb_{li}", (lx, 2.55, lz), 0.15, m_warm, col_nature, segs=12, rings=8)

    # Forest of sculpted Pine & Oak trees safely outside roads/villa/portals/pond
    exclusions = [(0, -6.5, 6.2), (-6.8, -3.2, 3.6), (7.0, -3.0, 3.6), (-8.5, 4.5, 3.6), (8.8, 4.8, 3.6), (5.8, 1.5, 4.0), (-5.6, 2.0, 3.0)]
    for i in range(62):
        ang = hash01(i * 19 + 3) * 2.0 * math.pi
        rad = 11.5 + hash01(i * 23 + 7) * 34.0
        tx, tz = math.cos(ang) * rad, math.sin(ang) * rad
        if abs(tx) < 3.4 and tz > -4.0 and tz < 14.0:
            continue
        if any((tx - ex) ** 2 + (tz - ez) ** 2 < er ** 2 for ex, ez, er in exclusions):
            continue
        ty = eval_height(tx, tz)
        sc = 0.78 + hash01(i * 31 + 11) * 0.95
        if i % 3 == 0:
            # Rounded sunlit oak
            add_cyl(f"Oak_Trunk_{i}", (tx, ty + 1.15 * sc, tz), 0.22 * sc, 0.13 * sc, 2.3 * sc, m_bark, col_nature, verts=8)
            add_uv_sphere(f"Oak_Crown_{i}", (tx, ty + 2.85 * sc, tz), 1.45 * sc, m_oak, col_nature, scale_tw=(1.05, 0.88, 1.0), segs=14, rings=10)
        else:
            # Multi-tier evergreen pine
            add_cyl(f"Pine_Trunk_{i}", (tx, ty + 0.85 * sc, tz), 0.20 * sc, 0.12 * sc, 1.7 * sc, m_bark, col_nature, verts=8)
            for ti, (yh, rb, hc) in enumerate(((1.9, 1.38, 1.85), (2.9, 1.06, 1.65), (3.8, 0.70, 1.35))):
                add_cyl(f"Pine_{i}_{ti}", (tx, ty + yh * sc, tz), rb * sc, 0.04 * sc, hc * sc, m_pine, col_nature, verts=10)

    # 7. Upper-Orbit Space Layer (Ringed Planet & Asteroids)
    m_planet = make_mat("Planet_Mat", (0.20, 0.56, 0.96, 1.0), roughness=0.45, emission=(0.08, 0.26, 0.58, 1.0), emission_strength=0.9)
    add_uv_sphere("Space_Planet", (22.0, 32.0, -34.0), 4.6, m_planet, col_space, segs=24, rings=18)
    bpy.ops.mesh.primitive_torus_add(major_radius=7.8, minor_radius=0.22, location=tw(22.0, 32.0, -34.0), rotation=(math.radians(24), math.radians(10), 0))
    pr = bpy.context.active_object
    pr.name = "Space_Planet_Ring"
    pr.data.materials.append(m_cyan)
    link_to(pr, col_space)
    for i in range(18):
        a = (i / 18.0) * 2.0 * math.pi
        rad = 11.0 + hash01(i * 7 + 5) * 9.0
        add_uv_sphere(f"Space_Asteroid_{i}", (math.cos(a) * rad, 22.0 + hash01(i * 13) * 7.0, math.sin(a) * rad), 0.26 + hash01(i * 17) * 0.45, m_stone, col_space, segs=8, rings=6)

    # 8. Preview Lighting & Cameras (lights NOT exported to GLB)
    scene = bpy.context.scene
    world = bpy.data.worlds.new("ORYON_Universe_World")
    scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.07, 0.14, 0.28, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    sun_d = bpy.data.lights.new("Sun_Golden", type="SUN")
    sun_d.energy = 3.2
    sun_d.color = (1.0, 0.92, 0.78)
    sun = bpy.data.objects.new("Sun_Golden", sun_d)
    sun.rotation_euler = (math.radians(56), math.radians(16), math.radians(-38))
    link_to(sun, col_lights)

    int_d = bpy.data.lights.new("Villa_Interior_Glow", type="POINT")
    int_d.energy = 180.0
    int_d.color = (1.0, 0.86, 0.64)
    int_l = bpy.data.objects.new("Villa_Interior_Glow", int_d)
    int_l.location = tw(0.0, 2.35, -6.5)
    link_to(int_l, col_lights)

    set_eevee_engine()
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"

    # Exterior preview camera
    cam_d = bpy.data.cameras.new("Preview_Cam")
    cam_d.lens = 28.0
    cam_d.clip_end = 300.0
    cam = bpy.data.objects.new("Preview_Cam", cam_d)
    cam.location = tw(1.8, 3.6, 8.8)
    direction = Vector(tw(0.0, 1.5, -5.0)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_to(cam, col_lights)
    scene.camera = cam

    bpy.ops.wm.save_as_mainfile(filepath=str(BLENDER_OUT / "oryon_universe.blend"))
    print("SAVED_UNIVERSE_BLEND=OK")

    # Export clean GLB (meshes only, no preview lights/cameras)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in scene.objects:
        if obj.type in ("MESH", "EMPTY") and obj.name not in ("Preview_Cam",):
            obj.select_set(True)
    glb_path = MODELS_OUT / "oryon_universe.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
    )
    print(f"SAVED_UNIVERSE_GLB={glb_path}")

    if os.environ.get("ORYON_SKIP_RENDER", "0") != "1":
        scene.render.filepath = str(BLENDER_OUT / "oryon_universe_preview.png")
        bpy.ops.render.render(write_still=True)
        # Interior showcase render (door swung open, looking right at AI command desk!)
        door_pivot.rotation_euler = (0.0, 0.0, math.radians(-85.0))
        cam.location = tw(0.3, 1.75, -4.6)
        direction = Vector(tw(0.0, 1.25, -8.1)) - cam.location
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(BLENDER_OUT / "oryon_interior_preview.png")
        bpy.ops.render.render(write_still=True)
        print("SAVED_UNIVERSE_PREVIEWS=OK")


# ---------------------------------------------------------------------------
# PART 2: Build Rigged 3D Young-Man Avatar (oryon_avatar.glb) with 6 NLA Actions!
# ---------------------------------------------------------------------------
def build_avatar() -> None:
    clear_scene()
    col_av = make_col("Avatar")
    col_l = make_col("Avatar_Lights")

    m_skin = make_mat("Skin_Warm", (0.82, 0.60, 0.46, 1.0), roughness=0.46, coat=0.08)
    m_hair = make_mat("Hair_Dark", (0.09, 0.07, 0.06, 1.0), roughness=0.52)
    m_jacket = make_mat("Jacket_Slate", (0.12, 0.17, 0.25, 1.0), roughness=0.62)
    m_tee = make_mat("Inner_Tee", (0.84, 0.89, 0.96, 1.0), roughness=0.72)
    m_cyan = make_mat("Emblem_Cyan", (0.14, 0.90, 1.0, 1.0), roughness=0.15, emission=(0.14, 0.90, 1.0, 1.0), emission_strength=4.5)
    m_pants = make_mat("Trousers_Dark", (0.11, 0.13, 0.18, 1.0), roughness=0.75)
    m_shoe = make_mat("Sneakers", (0.90, 0.92, 0.96, 1.0), roughness=0.45)
    m_sclera = make_mat("Eye_White", (0.96, 0.96, 0.98, 1.0), roughness=0.15, coat=0.8)
    m_iris = make_mat("Eye_Iris", (0.14, 0.09, 0.05, 1.0), roughness=0.12, coat=0.9)
    m_lips = make_mat("Lips_Warm", (0.66, 0.36, 0.32, 1.0), roughness=0.48)

    # Create 15-bone human Armature (Blender Z-up, facing -Y so glTF faces +Z!)
    arm_data = bpy.data.armatures.new("ORYON_Armature")
    arm_obj = bpy.data.objects.new("ORYON_Avatar_Rig", arm_data)
    link_to(arm_obj, col_av)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def make_bone(name: str, head: tuple[float, float, float], tail: tuple[float, float, float], parent: str | None = None, connect: bool = False):
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        return b

    make_bone("Root", (0, 0, 0), (0, 0, 0.25))
    make_bone("Hips", (0, 0, 0.92), (0, 0, 1.08), "Root")
    make_bone("Spine", (0, 0, 1.08), (0, 0, 1.38), "Hips", True)
    make_bone("Neck", (0, 0, 1.38), (0, 0, 1.48), "Spine", True)
    make_bone("Head", (0, 0, 1.48), (0, 0, 1.78), "Neck", True)
    make_bone("Jaw", (0, -0.04, 1.54), (0, -0.14, 1.49), "Head")

    for side, tag in ((-1, "L"), (1, "R")):
        make_bone(f"UpperArm.{tag}", (side * 0.21, 0, 1.35), (side * 0.31, 0, 1.08), "Spine")
        make_bone(f"ForeArm.{tag}", (side * 0.31, 0, 1.08), (side * 0.36, -0.02, 0.80), f"UpperArm.{tag}", True)
        make_bone(f"Thigh.{tag}", (side * 0.11, 0, 0.92), (side * 0.11, 0, 0.50), "Hips")
        make_bone(f"Shin.{tag}", (side * 0.11, 0, 0.50), (side * 0.11, 0, 0.10), f"Thigh.{tag}", True)
        make_bone(f"Foot.{tag}", (side * 0.11, 0, 0.10), (side * 0.11, -0.18, 0.04), f"Shin.{tag}", True)

    bpy.ops.object.mode_set(mode="OBJECT")

    # Helper to create body part rigidly bound to exact bone
    def bind_part(obj: bpy.types.Object, bone_name: str) -> bpy.types.Object:
        vg = obj.vertex_groups.new(name=bone_name)
        vg.add([v.index for v in obj.data.vertices], 1.0, "REPLACE")
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        obj.parent = arm_obj
        return obj

    # Torso (Jacket + Inner Tee + Cyan Emblem + Shoulders + Collar)
    bind_part(add_uv_sphere("Av_Hips", (0, 0.94, 0), 0.145, m_pants, col_av, scale_tw=(1.08, 0.72, 0.80)), "Hips")
    bind_part(add_uv_sphere("Av_Torso_Jacket", (0, 1.20, 0), 0.195, m_jacket, col_av, scale_tw=(1.05, 1.28, 0.70)), "Spine")
    bind_part(add_box("Av_Tee_Front", (0, 1.22, 0.120), (0.11, 0.30, 0.04), m_tee, col_av, bevel=0.015), "Spine")
    bind_part(add_uv_sphere("Av_Chest_Emblem", (0.08, 1.27, 0.145), 0.024, m_cyan, col_av, segs=12, rings=8), "Spine")
    bind_part(add_cyl("Av_Collar", (0, 1.40, 0), 0.085, 0.072, 0.06, m_jacket, col_av, verts=16), "Spine")
    bind_part(add_cyl("Av_Neck", (0, 1.45, 0), 0.056, 0.052, 0.12, m_skin, col_av, verts=14), "Neck")
    for side, tag in ((-1, "L"), (1, "R")):
        bind_part(add_uv_sphere(f"Av_Shoulder_{tag}", (side * 0.21, 1.34, 0), 0.070, m_jacket, col_av, segs=12, rings=10), f"UpperArm.{tag}")

    # Expressive Head, Clean Hairline, Eyes, Brows, Ears, Nose & Articulated Jaw
    bind_part(add_uv_sphere("Av_Head", (0, 1.61, 0), 0.142, m_skin, col_av, scale_tw=(0.88, 1.12, 0.96), segs=22, rings=16), "Head")
    # Stylized sculpted dark hair cleanly sitting above the brow!
    bind_part(add_uv_sphere("Av_Hair_Main", (0, 1.70, -0.025), 0.148, m_hair, col_av, scale_tw=(0.93, 0.72, 1.04), segs=18, rings=12), "Head")
    bind_part(add_uv_sphere("Av_Hair_Front", (0.02, 1.76, 0.060), 0.082, m_hair, col_av, scale_tw=(1.32, 0.56, 0.85), segs=14, rings=10), "Head")
    # Nose & Ears
    bind_part(add_uv_sphere("Av_Nose", (0, 1.59, 0.142), 0.022, m_skin, col_av, scale_tw=(0.8, 1.15, 1.2), segs=10, rings=8), "Head")
    for side in (-1, 1):
        bind_part(add_uv_sphere(f"Av_Ear_{side}", (side * 0.128, 1.60, 0.0), 0.032, m_skin, col_av, scale_tw=(0.45, 1.0, 0.72), segs=10, rings=8), "Head")
        # Eyes (iris + sclera)
        bind_part(add_uv_sphere(f"Av_Eye_W_{side}", (side * 0.050, 1.625, 0.118), 0.026, m_sclera, col_av, segs=12, rings=10), "Head")
        bind_part(add_uv_sphere(f"Av_Eye_I_{side}", (side * 0.050, 1.625, 0.138), 0.014, m_iris, col_av, segs=10, rings=8), "Head")
        # Eyebrows
        bind_part(add_box(f"Av_Brow_{side}", (side * 0.052, 1.662, 0.130), (0.052, 0.012, 0.014), m_hair, col_av, bevel=0.004), "Head")
    # Articulated Jaw + Lip-Sync mouth!
    bind_part(add_uv_sphere("Av_Jaw", (0, 1.525, 0.075), 0.074, m_skin, col_av, scale_tw=(1.15, 0.55, 0.85), segs=14, rings=10), "Jaw")
    bind_part(add_box("Av_Mouth", (0, 1.545, 0.128), (0.068, 0.018, 0.022), m_lips, col_av, bevel=0.006), "Jaw")

    # Seamlessly connected Arms, Elbows, Wrists, Hands, Legs, Knees & Sneakers!
    for side, tag in ((-1, "L"), (1, "R")):
        bind_part(add_uv_sphere(f"Av_UpperArm_{tag}", (side * 0.255, 1.21, 0), 0.060, m_jacket, col_av, scale_tw=(1.0, 2.75, 1.0)), f"UpperArm.{tag}")
        bind_part(add_uv_sphere(f"Av_Elbow_{tag}", (side * 0.295, 1.06, 0.005), 0.052, m_jacket, col_av, segs=12, rings=10), f"UpperArm.{tag}")
        bind_part(add_uv_sphere(f"Av_ForeArm_{tag}", (side * 0.320, 0.93, 0.01), 0.048, m_skin, col_av, scale_tw=(0.98, 2.95, 0.98)), f"ForeArm.{tag}")
        bind_part(add_uv_sphere(f"Av_Hand_{tag}", (side * 0.342, 0.78, 0.02), 0.048, m_skin, col_av, scale_tw=(0.86, 1.25, 0.70)), f"ForeArm.{tag}")
        bind_part(add_uv_sphere(f"Av_Thigh_{tag}", (side * 0.105, 0.71, 0), 0.082, m_pants, col_av, scale_tw=(1.02, 2.95, 1.02)), f"Thigh.{tag}")
        bind_part(add_uv_sphere(f"Av_Knee_{tag}", (side * 0.105, 0.49, 0.005), 0.068, m_pants, col_av, segs=12, rings=10), f"Shin.{tag}")
        bind_part(add_uv_sphere(f"Av_Shin_{tag}", (side * 0.105, 0.29, 0), 0.066, m_pants, col_av, scale_tw=(1.0, 3.35, 1.0)), f"Shin.{tag}")
        bind_part(add_box(f"Av_Shoe_{tag}", (side * 0.105, 0.060, 0.065), (0.114, 0.108, 0.250), m_shoe, col_av, bevel=0.025), f"Foot.{tag}")

    # Bake 6 NLA Actions cleanly!
    def clear_pose():
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0, 0, 0)
            pb.location = (0, 0, 0)

    def make_action(name: str, frames: int, fn) -> None:
        act = bpy.data.actions.new(name=name)
        act.use_fake_user = True
        arm_obj.animation_data_create()
        arm_obj.animation_data.action = act
        for f in range(1, frames + 1, 2):
            clear_pose()
            t = (f - 1) / float(frames)
            fn(arm_obj.pose.bones, t * 2.0 * math.pi)
            for pb in arm_obj.pose.bones:
                pb.keyframe_insert("rotation_euler", frame=f)
                if pb.name == "Hips":
                    pb.keyframe_insert("location", frame=f)
        track = arm_obj.animation_data.nla_tracks.new()
        track.name = name
        track.mute = (name != "Idle")
        track.strips.new(name, 1, act)
        arm_obj.animation_data.action = None

    def act_idle(pb, a):
        pb["Hips"].location.z = math.sin(a) * 0.015
        pb["Spine"].rotation_euler = (math.sin(a) * 0.025, 0, 0)
        pb["Head"].rotation_euler = (math.sin(a * 0.5) * 0.03, 0, math.cos(a) * 0.04)
        pb["UpperArm.L"].rotation_euler = (0.06, 0, -0.06)
        pb["UpperArm.R"].rotation_euler = (0.06, 0, 0.06)

    def act_walk(pb, a):
        sw = math.sin(a) * 0.48
        pb["Hips"].location.z = abs(math.sin(a)) * 0.045
        pb["Spine"].rotation_euler = (0.07, 0, math.sin(a) * 0.06)
        pb["Thigh.L"].rotation_euler = (sw, 0, 0)
        pb["Thigh.R"].rotation_euler = (-sw, 0, 0)
        pb["Shin.L"].rotation_euler = (max(0.0, -sw) * 0.85, 0, 0)
        pb["Shin.R"].rotation_euler = (max(0.0, sw) * 0.85, 0, 0)
        pb["UpperArm.L"].rotation_euler = (-sw * 0.85, 0, -0.08)
        pb["UpperArm.R"].rotation_euler = (sw * 0.85, 0, 0.08)
        pb["ForeArm.L"].rotation_euler = (-0.28, 0, 0)
        pb["ForeArm.R"].rotation_euler = (-0.28, 0, 0)

    def act_run(pb, a):
        sw = math.sin(a) * 0.88
        pb["Hips"].location.z = abs(math.sin(a)) * 0.085
        pb["Spine"].rotation_euler = (0.22, 0, math.sin(a) * 0.10)
        pb["Thigh.L"].rotation_euler = (sw, 0, 0)
        pb["Thigh.R"].rotation_euler = (-sw, 0, 0)
        pb["Shin.L"].rotation_euler = (max(0.0, -sw) * 1.15, 0, 0)
        pb["Shin.R"].rotation_euler = (max(0.0, sw) * 1.15, 0, 0)
        pb["UpperArm.L"].rotation_euler = (-sw * 0.95, 0, -0.10)
        pb["UpperArm.R"].rotation_euler = (sw * 0.95, 0, 0.10)
        pb["ForeArm.L"].rotation_euler = (-0.85, 0, 0)
        pb["ForeArm.R"].rotation_euler = (-0.85, 0, 0)

    def act_wave(pb, a):
        pb["Spine"].rotation_euler = (0.04, -0.08, 0.06)
        pb["Head"].rotation_euler = (-0.04, 0.08, -0.08)
        pb["UpperArm.R"].rotation_euler = (-0.35, 0.1, 2.35)
        pb["ForeArm.R"].rotation_euler = (0, 0, math.sin(a * 2.0) * 0.42)
        pb["UpperArm.L"].rotation_euler = (0.08, 0, -0.12)

    def act_talk(pb, a):
        pb["Spine"].rotation_euler = (0.04, 0, math.sin(a) * 0.04)
        pb["Head"].rotation_euler = (math.sin(a * 2.0) * 0.07, 0, math.cos(a) * 0.08)
        pb["Jaw"].rotation_euler = (abs(math.sin(a * 3.0)) * 0.24, 0, 0)
        pb["UpperArm.L"].rotation_euler = (-0.52 + math.sin(a) * 0.16, 0, -0.22)
        pb["ForeArm.L"].rotation_euler = (-0.75 + math.cos(a * 2.0) * 0.20, 0, 0)
        pb["UpperArm.R"].rotation_euler = (-0.42 + math.cos(a) * 0.18, 0, 0.20)
        pb["ForeArm.R"].rotation_euler = (-0.68 + math.sin(a * 2.0) * 0.22, 0, 0)

    def act_sit(pb, a):
        pb["Hips"].location.z = -0.34
        pb["Spine"].rotation_euler = (0.06, 0, 0)
        pb["Thigh.L"].rotation_euler = (-1.48, 0, 0)
        pb["Thigh.R"].rotation_euler = (-1.48, 0, 0)
        pb["Shin.L"].rotation_euler = (1.42, 0, 0)
        pb["Shin.R"].rotation_euler = (1.42, 0, 0)
        pb["UpperArm.L"].rotation_euler = (-0.62, 0, -0.15)
        pb["ForeArm.L"].rotation_euler = (-0.82, 0, 0)
        pb["UpperArm.R"].rotation_euler = (-0.62, 0, 0.15)
        pb["ForeArm.R"].rotation_euler = (-0.82, 0, 0)

    make_action("Idle", 48, act_idle)
    make_action("Walk", 32, act_walk)
    make_action("Run", 22, act_run)
    make_action("Wave", 36, act_wave)
    make_action("Talk", 40, act_talk)
    make_action("Sit", 40, act_sit)

    # Reset to clean standing Idle pose before preview render & export!
    clear_pose()
    arm_obj.animation_data.action = bpy.data.actions.get("Idle")
    bpy.context.scene.frame_set(12)

    # Preview render on Idle pose
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Avatar_Studio")
    scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.04, 0.08, 0.16, 1.0)
    k = bpy.data.lights.new("Key", type="AREA")
    k.energy = 140.0
    k.size = 2.0
    ko = bpy.data.objects.new("Key", k)
    ko.location = tw(1.5, 2.2, 2.4)
    ko.rotation_euler = (Vector(tw(0, 1.2, 0)) - ko.location).to_track_quat("-Z", "Y").to_euler()
    link_to(ko, col_l)
    r = bpy.data.lights.new("Rim", type="AREA")
    r.energy = 110.0
    r.color = (0.2, 0.85, 1.0)
    ro = bpy.data.objects.new("Rim", r)
    ro.location = tw(-1.6, 2.0, -1.8)
    ro.rotation_euler = (Vector(tw(0, 1.2, 0)) - ro.location).to_track_quat("-Z", "Y").to_euler()
    link_to(ro, col_l)

    set_eevee_engine()
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    cam_d = bpy.data.cameras.new("Av_Cam")
    cam_d.lens = 50.0
    cam = bpy.data.objects.new("Av_Cam", cam_d)
    cam.location = tw(0.75, 1.25, 3.2)
    cam.rotation_euler = (Vector(tw(0.0, 1.08, 0.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    link_to(cam, col_l)
    scene.camera = cam

    bpy.ops.wm.save_as_mainfile(filepath=str(BLENDER_OUT / "oryon_avatar.blend"))
    print("SAVED_AVATAR_BLEND=OK")

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for o in arm_obj.children:
        o.select_set(True)
    glb_path = MODELS_OUT / "oryon_avatar.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_animations=True,
        export_nla_strips=True,
    )
    print(f"SAVED_AVATAR_GLB={glb_path}")

    if os.environ.get("ORYON_SKIP_RENDER", "0") != "1":
        scene.render.filepath = str(BLENDER_OUT / "oryon_avatar_preview.png")
        bpy.ops.render.render(write_still=True)
        print("SAVED_AVATAR_PREVIEW=OK")


def main() -> None:
    build_universe()
    build_avatar()
    print("ORYON_UNIVERSE_AND_AVATAR=COMPLETE")


if __name__ == "__main__":
    main()
