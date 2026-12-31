"""Headless Blender 5.3 stylized 3D character cast builder for the ORYON 10-character concept roster.

Refined production-grade procedural anime/action-RPG sculpt matching
media_1798666752388_c41dd7c7.jpg:
  - Smooth high-segment organic lofted anatomy (jaw/cheeks/chin, deltoid-bicep-forearm,
    thigh-knee-calf-ankle, sculpted chunky sneakers with soles/toes/collars/laces).
  - Exact anatomically coupled 3D mouth movement:
      * Single continuous closed 24-segment oval lip loop (zero corner gaps!)
      * Recessed dark oral cavity + curved upper teeth arch + rounded coral tongue
      * Curved upper-eyelid blink shells matching the exact oval eye contour + dark upper lash arc
      * 21 distinct smooth deforming shape keys (15 visemes + jawOpen + blinks + curved smiles + brows)
  - Clip-free glossy outer curved sphere-cap visor shell for Oryon_Bot with glowing cyan ^ ^ eyes.
  - Contour-hugging layered clothing, open jackets/hoodies/lab coats, lapels, curved V-chevron
    emblems, pleated skirts, sculpted armor pauldrons, pointed hooded Shadow cloak with curved
    violet trim, ornate Sage robe & spiral-claw staff crown, flowing layered anime hair ribbons.
  - Rich obsidian blacks, warm luminous skin, vivid neon emission accents, AgX high-contrast studio
    lighting, 512x512 procedural anime iris textures (packed).
  - Clean 20-bone articulated rig, smooth Blender 5.3 channelbag looping clips
    (Idle, Walk, Run, Talk, Wave, Work), Unity-ready FBX + GLB exports.
  - Expressive posed group lineup (ORYON_CAST_LINEUP.png), face close-up sheet
    (ORYON_CAST_CLOSEUPS.png), and Hero viseme sheet (ORYON_HERO_VISEMES.png).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import mathutils
from bpy_extras import anim_utils

# ---------------------------------------------------------------------------
# Concept-art roster specifications (rich, deep anime palettes)
# ---------------------------------------------------------------------------

ROSTER = [
    {
        "id": "hero",
        "name": "Oryon_Hero",
        "display": "ORYON Hero",
        "archetype": "human",
        "height": 1.76,
        "gender": "male",
        "build": 1.00,
        "skin": (0.90, 0.70, 0.58, 1.0),
        "hair": (0.032, 0.025, 0.024, 1.0),
        "hair_style": "spiky_hero",
        "iris_top": (0.14, 0.06, 0.03),
        "iris_bot": (0.58, 0.27, 0.09),
        "top_main": (0.024, 0.028, 0.034, 1.0),
        "top_secondary": (0.94, 0.95, 0.97, 1.0),
        "inner_top": (0.020, 0.023, 0.028, 1.0),
        "pants": (0.024, 0.027, 0.033, 1.0),
        "accent": (0.05, 0.98, 0.30, 1.0),
        "accent_emit": 5.5,
        "shoe_main": (0.030, 0.034, 0.042, 1.0),
        "shoe_sole": (0.05, 0.96, 0.28, 1.0),
        "outfit": "tech_hoodie",
        "pocket_white": True,
        "pose_role": "leader",
    },
    {
        "id": "tech_lead",
        "name": "Oryon_TechLead",
        "display": "Leela",
        "archetype": "human",
        "height": 1.66,
        "gender": "female",
        "build": 0.94,
        "skin": (0.92, 0.73, 0.62, 1.0),
        "hair": (0.048, 0.030, 0.024, 1.0),
        "hair_style": "long_flowing",
        "iris_top": (0.10, 0.06, 0.04),
        "iris_bot": (0.48, 0.25, 0.12),
        "top_main": (0.94, 0.95, 0.97, 1.0),
        "top_secondary": (0.026, 0.030, 0.038, 1.0),
        "inner_top": (0.022, 0.025, 0.032, 1.0),
        "pants": (0.026, 0.029, 0.036, 1.0),
        "accent": (0.06, 0.92, 0.36, 1.0),
        "accent_emit": 3.5,
        "shoe_main": (0.035, 0.040, 0.048, 1.0),
        "shoe_sole": (0.92, 0.94, 0.96, 1.0),
        "outfit": "lab_coat_crop",
        "earrings": (0.08, 0.90, 0.80, 1.0),
        "pose_role": "confident",
    },
    {
        "id": "bot",
        "name": "Oryon_Bot",
        "display": "ORYON Robot",
        "archetype": "chibi_bot",
        "height": 0.80,
        "body_white": (0.92, 0.94, 0.98, 1.0),
        "joint_dark": (0.035, 0.042, 0.056, 1.0),
        "visor_black": (0.006, 0.009, 0.016, 1.0),
        "accent": (0.08, 0.90, 1.00, 1.0),
        "accent_emit": 7.2,
    },
    {
        "id": "kai",
        "name": "Oryon_Kai",
        "display": "Kai",
        "archetype": "human",
        "height": 1.38,
        "gender": "male",
        "build": 0.92,
        "skin": (0.92, 0.72, 0.59, 1.0),
        "hair": (0.20, 0.095, 0.048, 1.0),
        "hair_style": "spiky_kid",
        "iris_top": (0.22, 0.09, 0.03),
        "iris_bot": (0.80, 0.42, 0.10),
        "top_main": (0.99, 0.72, 0.04, 1.0),
        "top_secondary": (0.032, 0.035, 0.042, 1.0),
        "inner_top": (0.025, 0.028, 0.034, 1.0),
        "pants": (0.028, 0.031, 0.038, 1.0),
        "accent": (1.00, 0.78, 0.06, 1.0),
        "accent_emit": 1.6,
        "shoe_main": (0.030, 0.034, 0.042, 1.0),
        "shoe_sole": (0.99, 0.72, 0.04, 1.0),
        "outfit": "tech_hoodie",
        "backpack": (0.040, 0.045, 0.056, 1.0),
        "pose_role": "cheerful",
    },
    {
        "id": "maya",
        "name": "Oryon_Maya",
        "display": "Maya",
        "archetype": "human",
        "height": 1.36,
        "gender": "female",
        "build": 0.90,
        "skin": (0.94, 0.76, 0.66, 1.0),
        "hair": (0.16, 0.080, 0.042, 1.0),
        "hair_style": "bob_bow",
        "iris_top": (0.06, 0.22, 0.20),
        "iris_bot": (0.16, 0.62, 0.46),
        "top_main": (0.95, 0.95, 0.97, 1.0),
        "top_secondary": (0.82, 0.06, 0.09, 1.0),
        "inner_top": (0.94, 0.94, 0.96, 1.0),
        "pants": (0.78, 0.05, 0.08, 1.0),
        "accent": (0.88, 0.08, 0.12, 1.0),
        "accent_emit": 0.4,
        "shoe_main": (0.78, 0.06, 0.09, 1.0),
        "shoe_sole": (0.96, 0.96, 0.97, 1.0),
        "outfit": "pleated_skirt",
        "backpack": (0.64, 0.06, 0.09, 1.0),
        "socks": (0.94, 0.94, 0.96, 1.0),
        "pose_role": "playful",
    },
    {
        "id": "nyx",
        "name": "Oryon_Nyx",
        "display": "Nyx",
        "archetype": "human",
        "height": 1.54,
        "gender": "female",
        "build": 0.90,
        "skin": (0.94, 0.77, 0.69, 1.0),
        "hair": (0.036, 0.024, 0.045, 1.0),
        "hair_style": "long_wavy",
        "iris_top": (0.28, 0.06, 0.48),
        "iris_bot": (0.78, 0.30, 1.00),
        "top_main": (0.92, 0.90, 0.97, 1.0),
        "top_secondary": (0.030, 0.025, 0.044, 1.0),
        "inner_top": (0.032, 0.028, 0.046, 1.0),
        "pants": (0.026, 0.024, 0.038, 1.0),
        "accent": (0.64, 0.22, 1.00, 1.0),
        "accent_emit": 5.0,
        "shoe_main": (0.34, 0.14, 0.68, 1.0),
        "shoe_sole": (0.94, 0.92, 0.98, 1.0),
        "outfit": "gamer_hoodie_skirt",
        "cat_headphones": True,
        "socks": (0.026, 0.025, 0.036, 1.0),
        "pose_role": "nyx_pose",
    },
    {
        "id": "titan",
        "name": "Oryon_Titan",
        "display": "Titan",
        "archetype": "human",
        "height": 1.94,
        "gender": "male",
        "build": 1.32,
        "skin": (0.82, 0.60, 0.48, 1.0),
        "hair": (0.028, 0.024, 0.024, 1.0),
        "hair_style": "swept_beard",
        "iris_top": (0.08, 0.05, 0.04),
        "iris_bot": (0.34, 0.20, 0.12),
        "top_main": (0.055, 0.060, 0.072, 1.0),
        "top_secondary": (0.14, 0.15, 0.18, 1.0),
        "inner_top": (0.030, 0.032, 0.038, 1.0),
        "pants": (0.036, 0.040, 0.048, 1.0),
        "accent": (0.82, 0.07, 0.09, 1.0),
        "accent_emit": 1.2,
        "shoe_main": (0.05, 0.055, 0.065, 1.0),
        "shoe_sole": (0.025, 0.028, 0.032, 1.0),
        "outfit": "heavy_armor",
        "beard": True,
        "pose_role": "heavy",
    },
    {
        "id": "shadow",
        "name": "Oryon_Shadow",
        "display": "Shadow",
        "archetype": "shadow_hood",
        "height": 1.88,
        "skin": (0.006, 0.004, 0.012, 1.0),
        "cloak_main": (0.024, 0.019, 0.036, 1.0),
        "cloak_trim": (0.64, 0.18, 1.00, 1.0),
        "accent": (0.76, 0.22, 1.00, 1.0),
        "accent_emit": 9.5,
    },
    {
        "id": "sage",
        "name": "Oryon_Sage",
        "display": "Kuttan",
        "archetype": "human",
        "height": 1.84,
        "gender": "male",
        "build": 1.06,
        "skin": (0.84, 0.64, 0.52, 1.0),
        "hair": (0.88, 0.89, 0.93, 1.0),
        "hair_style": "sage_long_beard",
        "iris_top": (0.08, 0.28, 0.48),
        "iris_bot": (0.30, 0.72, 0.96),
        "top_main": (0.90, 0.87, 0.80, 1.0),
        "top_secondary": (0.08, 0.075, 0.070, 1.0),
        "inner_top": (0.86, 0.82, 0.74, 1.0),
        "pants": (0.10, 0.095, 0.088, 1.0),
        "accent": (0.88, 0.68, 0.18, 1.0),
        "accent_emit": 0.6,
        "orb_color": (0.10, 0.74, 1.00, 1.0),
        "shoe_main": (0.18, 0.12, 0.07, 1.0),
        "shoe_sole": (0.08, 0.055, 0.032, 1.0),
        "outfit": "sage_robe",
        "beard": True,
        "staff": True,
        "pose_role": "elder",
    },
    {
        "id": "nova",
        "name": "Oryon_Nova",
        "display": "Nova",
        "archetype": "human",
        "height": 1.72,
        "gender": "female",
        "build": 0.91,
        "skin": (0.93, 0.81, 0.77, 1.0),
        "hair": (0.82, 0.87, 0.96, 1.0),
        "hair_style": "elf_silver_long",
        "iris_top": (0.08, 0.44, 0.72),
        "iris_bot": (0.48, 0.90, 1.00),
        "top_main": (0.025, 0.032, 0.044, 1.0),
        "top_secondary": (0.08, 0.11, 0.16, 1.0),
        "inner_top": (0.025, 0.032, 0.044, 1.0),
        "pants": (0.022, 0.028, 0.040, 1.0),
        "accent": (0.08, 0.88, 1.00, 1.0),
        "accent_emit": 5.8,
        "shoe_main": (0.025, 0.034, 0.048, 1.0),
        "shoe_sole": (0.08, 0.88, 1.00, 1.0),
        "outfit": "cyber_bodysuit",
        "elf_ears": True,
        "pose_role": "sleek",
    },
]

# ---------------------------------------------------------------------------
# Materials & 512x512 procedural anime iris texture
# ---------------------------------------------------------------------------

def _make_mat(
    name: str,
    color: tuple,
    roughness: float = 0.62,
    metallic: float = 0.0,
    emission: tuple | None = None,
    emit_strength: float = 0.0,
    coat: float = 0.0,
    spec: float = 0.35,
    subsurf: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = color
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec
        if coat > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            if "Coat Roughness" in bsdf.inputs:
                bsdf.inputs["Coat Roughness"].default_value = 0.08
        if subsurf > 0.0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurf
        if emission and emit_strength > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def _make_anime_iris_mat(name: str, top_rgb: tuple, bot_rgb: tuple) -> bpy.types.Material:
    """High-res 512x512 procedural anime eye texture with sclera shadow, limbal ring, radial iris, glossy lash & twin catchlights."""
    size = 512
    img = bpy.data.images.new(name=f"{name}_tex", width=size, height=size, alpha=False)
    pixels = [1.0] * (size * size * 4)
    for y in range(size):
        ny = (y / (size - 1)) * 2.0 - 1.0  # -1 bottom, +1 top
        for x in range(size):
            nx = (x / (size - 1)) * 2.0 - 1.0
            dx = nx / 0.54
            dy = ny / 0.68
            r2 = dx * dx + dy * dy
            # Crisp luminous warm sclera
            cr, cg, cb = 0.97, 0.96, 0.98
            # Soft upper lash ambient shadow
            if ny > 0.25:
                sh = max(0.72, 1.0 - (ny - 0.25) * 0.42)
                cr *= sh; cg *= sh; cb *= min(1.0, sh + 0.04)
            if r2 < 1.0:
                r = math.sqrt(r2)
                ang = math.atan2(dy, dx)
                t = max(0.0, min(1.0, (ny + 0.68) / 1.36))
                # Radial anime iris fiber sheen
                fiber = 0.90 + 0.14 * math.sin(ang * 22.0) * math.sin(r * 9.0)
                ir = (bot_rgb[0] * (1.0 - t) + top_rgb[0] * t) * fiber
                ig = (bot_rgb[1] * (1.0 - t) + top_rgb[1] * t) * fiber
                ib = (bot_rgb[2] * (1.0 - t) + top_rgb[2] * t) * fiber
                # Lower luminous anime crescent
                if ny < -0.10 and r < 0.78:
                    glow = max(0.0, (0.78 - r) * (-ny - 0.10) * 1.65)
                    ir = min(1.0, ir + glow * 0.75)
                    ig = min(1.0, ig + glow * 0.72)
                    ib = min(1.0, ib + glow * 0.68)
                # Deep limbal outer ring
                if r > 0.80:
                    k = min(1.0, (r - 0.80) / 0.20)
                    ir *= (1.0 - 0.82 * k); ig *= (1.0 - 0.82 * k); ib *= (1.0 - 0.82 * k)
                # Crisp dark pupil
                pr = math.sqrt((dx / 0.38) ** 2 + (dy / 0.44) ** 2)
                if pr < 1.0:
                    edge = min(1.0, (1.0 - pr) * 6.0)
                    ir *= (1.0 - 0.94 * edge); ig *= (1.0 - 0.94 * edge); ib *= (1.0 - 0.94 * edge)
                cr, cg, cb = ir, ig, ib
            # Curved glossy upper eyelash band inside top rim
            lash_y = 0.72 - 0.28 * (nx * nx)
            if ny > lash_y:
                cr, cg, cb = 0.025, 0.018, 0.028
            # Delicate lower eye rim shadow
            if ny < -0.88 + 0.16 * (nx * nx):
                cr *= 0.35; cg *= 0.30; cb *= 0.35
            # Crisp twin specular anime catchlights
            h1 = ((nx + 0.21) / 1.05) ** 2 + ((ny - 0.31) / 0.95) ** 2
            h2 = ((nx - 0.23) ** 2) + ((ny + 0.19) ** 2)
            h3 = ((nx + 0.05) ** 2) + ((ny + 0.38) ** 2)
            if h1 < 0.028 or h2 < 0.008 or h3 < 0.003:
                cr, cg, cb = 1.0, 1.0, 1.0
            idx = (y * size + x) * 4
            pixels[idx] = max(0.0, min(1.0, cr))
            pixels[idx + 1] = max(0.0, min(1.0, cg))
            pixels[idx + 2] = max(0.0, min(1.0, cb))
            pixels[idx + 3] = 1.0
    img.pixels.foreach_set(pixels)
    img.pack()
    tex_out = Path(r"C:\Assistant\blender\work\oryon_cast\exports\textures")
    tex_out.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(tex_out / f"{name}.png")
    img.file_format = "PNG"
    img.save()

    mat = bpy.data.materials.new(name=name)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "CLIP"
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.09
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.85
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.85
        if "Emission Color" in bsdf.inputs:
            mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 0.28
    return mat


# ---------------------------------------------------------------------------
# MeshBuilder: organic lofts, smooth ribbons, rounded bevel boxes & closed rings
# ---------------------------------------------------------------------------

class MeshBuilder:
    def __init__(self, name: str) -> None:
        self.name = name
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.dvert = self.bm.verts.layers.deform.new("Weights")
        self.mats: list[bpy.types.Material] = []
        self.mat_idx: dict[str, int] = {}
        self.group_names: list[str] = []
        self.group_idx: dict[str, int] = {}
        self._tag_ref: list[tuple[bmesh.types.BMVert, str]] = []

    def _get_mat(self, mat: bpy.types.Material) -> int:
        if mat.name not in self.mat_idx:
            self.mat_idx[mat.name] = len(self.mats)
            self.mats.append(mat)
        return self.mat_idx[mat.name]

    def _get_grp(self, bname: str) -> int:
        if bname not in self.group_idx:
            self.group_idx[bname] = len(self.group_names)
            self.group_names.append(bname)
        return self.group_idx[bname]

    def _assign_weights(self, v: bmesh.types.BMVert, weights: dict[str, float]) -> None:
        dv = v[self.dvert]
        total = sum(max(0.0, w) for w in weights.values())
        if total <= 1e-6:
            return
        for bn, w in weights.items():
            if w > 1e-4:
                dv[self._get_grp(bn)] = w / total

    def _tag(self, v: bmesh.types.BMVert, tag: str | None) -> None:
        if tag:
            self._tag_ref.append((v, tag))

    def add_loft(
        self,
        rings: list[tuple[mathutils.Vector, float, float, dict[str, float]]],
        segs: int,
        mat: bpy.types.Material,
        cap_bottom: bool = True,
        cap_top: bool = True,
        tag: str | None = None,
        front_flatten: float = 0.0,
        squircle: float = 1.0,
        smooth: bool = True,
    ) -> list[bmesh.types.BMVert]:
        mi = self._get_mat(mat)
        all_verts: list[bmesh.types.BMVert] = []
        ring_vs: list[list[bmesh.types.BMVert]] = []
        n_rings = len(rings)
        for center, rx, ry, wts in rings:
            rv = []
            for si in range(segs):
                a = 2.0 * math.pi * si / segs
                ca, sa = math.cos(a), math.sin(a)
                if abs(squircle - 1.0) > 1e-3:
                    p = 2.0 / squircle
                    sx = math.copysign(abs(ca) ** p, ca)
                    sy = math.copysign(abs(sa) ** p, sa)
                else:
                    sx, sy = ca, sa
                if front_flatten > 0.0 and sy < 0.0:
                    sy *= (1.0 - front_flatten)
                v = self.bm.verts.new((center.x + sx * rx, center.y + sy * ry, center.z))
                self._assign_weights(v, wts)
                self._tag(v, tag)
                all_verts.append(v)
                rv.append(v)
            ring_vs.append(rv)

        for ri in range(n_rings - 1):
            v0, v1 = ri / max(1, n_rings - 1), (ri + 1) / max(1, n_rings - 1)
            for si in range(segs):
                sn = (si + 1) % segs
                u0, u1 = si / segs, (si + 1) / segs
                f = self.bm.faces.new((ring_vs[ri][si], ring_vs[ri][sn], ring_vs[ri + 1][sn], ring_vs[ri + 1][si]))
                f.material_index = mi
                f.smooth = smooth
                for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    lp[self.uv_layer].uv = uv

        if cap_bottom and rings[0][1] > 1e-4:
            f = self.bm.faces.new(list(reversed(ring_vs[0])))
            f.material_index = mi; f.smooth = smooth
            for lp in f.loops:
                lp[self.uv_layer].uv = (0.5, 0.0)
        if cap_top and rings[-1][1] > 1e-4:
            f = self.bm.faces.new(ring_vs[-1])
            f.material_index = mi; f.smooth = smooth
            for lp in f.loops:
                lp[self.uv_layer].uv = (0.5, 1.0)
        return all_verts

    def add_open_coat_shell(
        self,
        rings: list[tuple[mathutils.Vector, float, float, dict[str, float]]],
        segs: int,
        front_gap_rad: float,
        thickness: float,
        mat: bpy.types.Material,
        trim_mat: bpy.types.Material | None = None,
    ) -> None:
        """Open-front jacket / hoodie / lab coat shell with real thickness & optional front-edge trim."""
        mi = self._get_mat(mat)
        ti = self._get_mat(trim_mat) if trim_mat else mi
        # Angle -pi/2 is straight front (-Y). Sweeping from (-pi/2 + gap) CCW to (3*pi/2 - gap).
        a_start = -math.pi * 0.5 + front_gap_rad
        a_end = 1.5 * math.pi - front_gap_rad
        outer_rows, inner_rows = [], []
        n_rings = len(rings)
        for center, rx, ry, wts in rings:
            row_o, row_i = [], []
            for si in range(segs + 1):
                u = si / segs
                a = a_start + (a_end - a_start) * u
                ca, sa = math.cos(a), math.sin(a)
                vo = self.bm.verts.new((center.x + ca * rx, center.y + sa * ry, center.z))
                vi = self.bm.verts.new((center.x + ca * max(0.01, rx - thickness), center.y + sa * max(0.01, ry - thickness), center.z))
                self._assign_weights(vo, wts); self._assign_weights(vi, wts)
                row_o.append(vo); row_i.append(vi)
            outer_rows.append(row_o); inner_rows.append(row_i)

        for ri in range(n_rings - 1):
            v0, v1 = ri / max(1, n_rings - 1), (ri + 1) / max(1, n_rings - 1)
            for si in range(segs):
                is_trim = trim_mat is not None and (si == 0 or si == segs - 1)
                fm = ti if is_trim else mi
                f_o = self.bm.faces.new((outer_rows[ri][si], outer_rows[ri][si + 1], outer_rows[ri + 1][si + 1], outer_rows[ri + 1][si]))
                f_o.material_index = fm; f_o.smooth = True
                for lp, uv in zip(f_o.loops, ((si/segs, v0), ((si+1)/segs, v0), ((si+1)/segs, v1), (si/segs, v1))):
                    lp[self.uv_layer].uv = uv
                f_i = self.bm.faces.new((inner_rows[ri][si + 1], inner_rows[ri][si], inner_rows[ri + 1][si], inner_rows[ri + 1][si + 1]))
                f_i.material_index = mi; f_i.smooth = True
            # Front thickness lapels (left & right vertical opening edges!)
            for edge_idx in (0, segs):
                verts_e = (
                    (outer_rows[ri][edge_idx], inner_rows[ri][edge_idx], inner_rows[ri + 1][edge_idx], outer_rows[ri + 1][edge_idx])
                    if edge_idx == 0 else
                    (inner_rows[ri][edge_idx], outer_rows[ri][edge_idx], outer_rows[ri + 1][edge_idx], inner_rows[ri + 1][edge_idx])
                )
                fe = self.bm.faces.new(verts_e)
                fe.material_index = ti; fe.smooth = True
        # Bottom & top rim closure
        for ri, flip in ((0, False), (n_rings - 1, True)):
            for si in range(segs):
                qs = (outer_rows[ri][si], outer_rows[ri][si + 1], inner_rows[ri][si + 1], inner_rows[ri][si])
                fr = self.bm.faces.new(qs if flip else tuple(reversed(qs)))
                fr.material_index = mi; fr.smooth = True

    def add_ribbon_tube(
        self,
        pts: list[mathutils.Vector],
        radii: list[tuple[float, float]],
        mat: bpy.types.Material,
        weights: dict[str, float] | list[dict[str, float]],
        segs: int = 8,
        ridge: float = 0.16,
        point_tip: bool = True,
        smooth: bool = True,
        tag: str | None = None,
    ) -> list[bmesh.types.BMVert]:
        """Smooth swept curve tube for anime hair ribbons, straps, collars, runes & staff scrolls."""
        mi = self._get_mat(mat)
        n = len(pts)
        all_vs: list[bmesh.types.BMVert] = []
        ring_vs: list[list[bmesh.types.BMVert]] = []
        # Parallel-transport frame prevents sudden 180-deg twists when tang.z crosses 0.90 (fixes pinched elbows!)
        prev_side: mathutils.Vector | None = None
        for i in range(n):
            if i == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif i == n - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[i + 1] - pts[i - 1]).normalized()
            if prev_side is None:
                ref = mathutils.Vector((0.0, 1.0, 0.0)) if abs(tang.y) < 0.85 else mathutils.Vector((1.0, 0.0, 0.0))
                side = tang.cross(ref).normalized()
            else:
                proj = prev_side - tang * prev_side.dot(tang)
                if proj.length < 1e-5:
                    ref = mathutils.Vector((0.0, 1.0, 0.0)) if abs(tang.y) < 0.85 else mathutils.Vector((1.0, 0.0, 0.0))
                    side = tang.cross(ref).normalized()
                else:
                    side = proj.normalized()
            prev_side = side
            up = side.cross(tang).normalized()
            rx, ry = radii[i]
            wt = weights[i] if isinstance(weights, list) else weights
            rv = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                rg = 1.0 + ridge * math.cos(2.0 * a)
                p = pts[i] + side * (math.cos(a) * rx * rg) + up * (math.sin(a) * ry * rg)
                v = self.bm.verts.new(p)
                self._assign_weights(v, wt)
                self._tag(v, tag)
                rv.append(v); all_vs.append(v)
            ring_vs.append(rv)
        for i in range(n - 1):
            for s in range(segs):
                sn = (s + 1) % segs
                f = self.bm.faces.new((ring_vs[i][s], ring_vs[i][sn], ring_vs[i + 1][sn], ring_vs[i + 1][s]))
                f.material_index = mi; f.smooth = smooth
                for lp, uv in zip(f.loops, ((s/segs, i/n), ((s+1)/segs, i/n), ((s+1)/segs, (i+1)/n), (s/segs, (i+1)/n))):
                    lp[self.uv_layer].uv = uv
        f0 = self.bm.faces.new(list(reversed(ring_vs[0])))
        f0.material_index = mi; f0.smooth = smooth
        if point_tip:
            tip_dir = (pts[-1] - pts[-2]).normalized()
            tip = self.bm.verts.new(pts[-1] + tip_dir * max(0.005, radii[-1][0] * 1.4))
            wt_end = weights[-1] if isinstance(weights, list) else weights
            self._assign_weights(tip, wt_end); self._tag(tip, tag)
            all_vs.append(tip)
            for s in range(segs):
                sn = (s + 1) % segs
                ft = self.bm.faces.new((ring_vs[-1][s], ring_vs[-1][sn], tip))
                ft.material_index = mi; ft.smooth = smooth
        else:
            fe = self.bm.faces.new(ring_vs[-1])
            fe.material_index = mi; fe.smooth = smooth
        return all_vs

    def add_sphere(
        self,
        center: mathutils.Vector,
        rx: float, ry: float, rz: float,
        mat: bpy.types.Material,
        bone: str,
        u_segs: int = 20, v_segs: int = 12,
        tag: str | None = None,
    ) -> list[bmesh.types.BMVert]:
        rings = []
        for vi in range(v_segs + 1):
            phi = -math.pi * 0.5 + math.pi * (vi / v_segs)
            cp, sp = math.cos(phi), math.sin(phi)
            rings.append((mathutils.Vector((center.x, center.y, center.z + rz * sp)), max(0.001, rx * cp), max(0.001, ry * cp), {bone: 1.0}))
        return self.add_loft(rings, u_segs, mat, cap_bottom=False, cap_top=False, tag=tag)

    def add_sphere_cap_patch(
        self,
        sph_center: mathutils.Vector,
        rx: float, ry: float, rz: float,
        offset: float,
        yaw_half: float,
        pitch_half: float,
        mat: bpy.types.Material,
        bone: str,
        nx: int = 22, nz: int = 14,
        oval: bool = True,
        pitch_offset: float = 0.0,
        yaw_offset: float = 0.0,
        tag: str | None = None,
    ) -> list[bmesh.types.BMVert]:
        """Mathematically conformal patch strictly proud of an ellipsoid surface — zero Z-clipping ever!"""
        mi = self._get_mat(mat)
        grid, vs = [], []
        for j in range(nz + 1):
            tj = (j / nz) * 2.0 - 1.0
            row = []
            for i in range(nx + 1):
                ti = (i / nx) * 2.0 - 1.0
                if oval:
                    r = math.sqrt(ti * ti + tj * tj)
                    if r > 1.0:
                        ux, uz = ti / r, tj / r
                    else:
                        ux, uz = ti, tj
                else:
                    ux, uz = ti, tj
                yaw = yaw_offset + ux * yaw_half
                pitch = pitch_offset + uz * pitch_half
                cp = math.cos(pitch)
                dx = math.sin(yaw) * cp
                dy = -math.cos(yaw) * cp
                dz = math.sin(pitch)
                wp = sph_center + mathutils.Vector((dx * (rx + offset), dy * (ry + offset), dz * (rz + offset)))
                v = self.bm.verts.new(wp)
                self._assign_weights(v, {bone: 1.0})
                self._tag(v, tag)
                row.append(v); vs.append(v)
            grid.append(row)
        for j in range(nz):
            for i in range(nx):
                f = self.bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                f.material_index = mi; f.smooth = True
                for lp, uv in zip(f.loops, ((i/nx, j/nz), ((i+1)/nx, j/nz), ((i+1)/nx, (j+1)/nz), (i/nx, (j+1)/nz))):
                    lp[self.uv_layer].uv = uv
        return vs

    def add_curved_patch(
        self,
        center: mathutils.Vector,
        w: float, h: float,
        curve_depth: float,
        mat: bpy.types.Material,
        bone: str,
        nx: int = 12, nz: int = 8,
        uv_full: bool = True,
        tilt_x: float = 0.0,
        yaw: float = 0.0,
        oval: bool = True,
        arch_z: float = 0.0,
        tag: str | None = None,
    ) -> list[bmesh.types.BMVert]:
        mi = self._get_mat(mat)
        rot = mathutils.Euler((tilt_x, 0.0, yaw), "XYZ").to_matrix()
        grid, vs = [], []
        for j in range(nz + 1):
            tj = j / nz
            row = []
            for i in range(nx + 1):
                ti = i / nx
                if oval:
                    ux, uz = (ti - 0.5) * 2.0, (tj - 0.5) * 2.0
                    r = math.sqrt(ux * ux + uz * uz)
                    if r > 1.0:
                        ux /= r; uz /= r
                    lx, lz = ux * w * 0.5, uz * h * 0.5
                else:
                    ux = (ti - 0.5) * 2.0
                    lx = (ti - 0.5) * w
                    lz = (tj - 0.5) * h
                lz += arch_z * (1.0 - ux * ux)
                ly = ((lx / max(1e-4, w * 0.5)) ** 2) * curve_depth + ((lz / max(1e-4, h * 0.5)) ** 2) * (curve_depth * 0.25)
                wp = center + rot @ mathutils.Vector((lx, ly, lz))
                v = self.bm.verts.new(wp)
                self._assign_weights(v, {bone: 1.0})
                self._tag(v, tag)
                row.append(v); vs.append(v)
            grid.append(row)
        for j in range(nz):
            for i in range(nx):
                f = self.bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                f.material_index = mi; f.smooth = True
                if uv_full:
                    u0, u1, v0, v1 = i / nx, (i + 1) / nx, j / nz, (j + 1) / nz
                    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                        lp[self.uv_layer].uv = uv
        return vs

    def add_continuous_mouth_assembly(
        self,
        center: mathutils.Vector,
        mouth_w: float,
        curve_depth: float,
        s: float,
        m_cavity: bpy.types.Material,
        m_lip: bpy.types.Material,
        m_teeth: bpy.types.Material,
        m_tongue: bpy.types.Material,
    ) -> None:
        """Seamless continuous 24-segment closed oval lip ring surrounding a recessed oral cavity + teeth + tongue."""
        mi_cav = self._get_mat(m_cavity)
        mi_lip = self._get_mat(m_lip)
        hw = mouth_w * 0.5
        rest_hh = 0.0024 * s
        lip_thick = 0.0026 * s
        segs = 24

        def lip_pt(ang: float, scale_r: float, dy: float, tag: str) -> bmesh.types.BMVert:
            ca, sa = math.cos(ang), math.sin(ang)
            # Soft Cupid's bow modulation along upper lip center!
            bow = 1.0 - 0.14 * math.exp(-((ca / 0.25) ** 2)) if sa > 0.0 else 1.0
            rx = hw * scale_r
            rz = (rest_hh * bow + (lip_thick if scale_r > 1.0 else 0.0) * (0.45 + 0.55 * abs(sa))) * (1.0 if scale_r <= 1.0 else 1.0)
            lx = ca * rx
            lz = sa * (rest_hh * bow if scale_r <= 1.0 else (rest_hh * bow + lip_thick * (0.28 + 0.72 * abs(sa))))
            # Subtle warm natural slight smile upturn at corners
            lz += 0.0014 * s * (ca * ca)
            ly = ((lx / max(1e-4, hw)) ** 2) * curve_depth + dy
            v = self.bm.verts.new(center + mathutils.Vector((lx, ly, lz)))
            self._assign_weights(v, {"Head": 1.0})
            self._tag(v, tag)
            return v

        v_cav_center = self.bm.verts.new(center + mathutils.Vector((0.0, -0.0022 * s, 0.0)))
        self._assign_weights(v_cav_center, {"Head": 1.0}); self._tag(v_cav_center, "mouth_cavity")

        inner_loop = [lip_pt(2.0 * math.pi * i / segs, 0.96, -0.0024 * s, "mouth_cavity") for i in range(segs)]
        rim_in     = [lip_pt(2.0 * math.pi * i / segs, 1.00, -0.0032 * s, "lip_ring") for i in range(segs)]
        rim_out    = [lip_pt(2.0 * math.pi * i / segs, 1.12, -0.0036 * s, "lip_ring_out") for i in range(segs)]

        for i in range(segs):
            in_n = (i + 1) % segs
            # Recessed dark cavity fan
            fc = self.bm.faces.new((v_cav_center, inner_loop[i], inner_loop[in_n]))
            fc.material_index = mi_cav; fc.smooth = True
            # Inner oral wall connecting cavity depth to lip inner margin
            fw = self.bm.faces.new((inner_loop[i], rim_in[i], rim_in[in_n], inner_loop[in_n]))
            fw.material_index = mi_cav; fw.smooth = True
            # Continuous seamless closed lip ring around the entire oval perimeter (zero corner gaps!)
            fl = self.bm.faces.new((rim_in[i], rim_out[i], rim_out[in_n], rim_in[in_n]))
            fl.material_index = mi_lip; fl.smooth = True

        # Curved upper teeth arch tucked strictly inside upper inner cavity (proud of skin curve!)
        self.add_curved_patch(
            center + mathutils.Vector((0.0, -0.0018 * s, 0.0016 * s)),
            w=mouth_w * 0.72, h=0.0028 * s, curve_depth=curve_depth * 0.70,
            mat=m_teeth, bone="Head", nx=8, nz=2, oval=False, tag="mouth_teeth",
        )
        # Curved coral tongue resting strictly inside lower cavity floor
        self.add_curved_patch(
            center + mathutils.Vector((0.0, -0.0014 * s, -0.0012 * s)),
            w=mouth_w * 0.56, h=0.0026 * s, curve_depth=curve_depth * 0.65,
            mat=m_tongue, bone="Head", nx=8, nz=2, oval=True, tag="mouth_tongue",
        )

    def add_rounded_eyelid_and_lash(
        self,
        eye_center: mathutils.Vector,
        eye_w: float, eye_h: float, curve_depth: float, yaw: float, s: float,
        side: str, m_skin: bpy.types.Material, m_lash: bpy.types.Material,
    ) -> None:
        """Eye-contour-matching curved upper eyelid shutter + dark curved upper lash arc (no flat boxes!)."""
        rot = mathutils.Euler((0.0, 0.0, yaw), "XYZ").to_matrix()
        mi_skin = self._get_mat(m_skin)
        mi_lash = self._get_mat(m_lash)
        nx, nz = 12, 4
        # Upper arch equation tracing exact top curve of oval eye!
        grid = []
        for j in range(nz + 1):
            tj = j / nz  # 0 moving bottom edge, 1 pinned upper eyebrow rim
            row = []
            for i in range(nx + 1):
                ti = i / nx
                ux = (ti - 0.5) * 2.0  # -1..1
                # Oval upper boundary height at ux!
                oval_top = math.sqrt(max(0.0, 1.0 - min(1.0, ux * ux * 0.96))) * (eye_h * 0.53)
                lx = ux * (eye_w * 0.53)
                # At rest, lower edge sits tucked just ~0.003 above oval_top, zero protruding box!
                z_top = oval_top + eye_h * 0.07
                z_bot = oval_top - eye_h * 0.02
                lz = z_bot * (1.0 - tj) + z_top * tj
                ly = ((lx / max(1e-4, eye_w * 0.5)) ** 2) * curve_depth - 0.0042 * s
                wp = eye_center + rot @ mathutils.Vector((lx, ly, lz))
                v = self.bm.verts.new(wp)
                self._assign_weights(v, {"Head": 1.0})
                if tj < 0.99:
                    self._tag(v, f"lid_{side}")
                row.append(v)
            grid.append(row)
        for j in range(nz):
            for i in range(nx):
                f = self.bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                f.material_index = mi_skin; f.smooth = True

        # Crisp dark curved upper eyelash ribbon riding along the moving lower edge of the lid!
        lash_pts, lash_r = [], []
        for i in range(nx + 1):
            ux = (i / nx - 0.5) * 2.0
            oval_top = math.sqrt(max(0.0, 1.0 - min(1.0, ux * ux * 0.96))) * (eye_h * 0.53)
            lx = ux * (eye_w * 0.54)
            ly = ((lx / max(1e-4, eye_w * 0.5)) ** 2) * curve_depth - 0.0068 * s
            lash_pts.append(eye_center + rot @ mathutils.Vector((lx, ly, oval_top)))
            thick = (0.0048 * s) * (0.45 + 0.65 * (1.0 - ux * ux))
            lash_r.append((thick, thick * 0.55))
        self.add_ribbon_tube(lash_pts, lash_r, m_lash, {"Head": 1.0}, segs=6, ridge=0.0, point_tip=False, tag=f"lash_{side}")

    def add_rounded_box(
        self,
        center: mathutils.Vector, sx: float, sy: float, sz: float,
        mat: bpy.types.Material, bone: str,
        rot_euler: tuple = (0.0, 0.0, 0.0),
        bevel_frac: float = 0.22,
        segs: int = 2,
    ) -> None:
        """Smooth beveled box so buckles, backpacks, bows, straps & badges look sculpted, not boxy!"""
        mi = self._get_mat(mat)
        tmp = bmesh.new()
        mat_xform = mathutils.Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(tmp, size=1.0, matrix=mat_xform)
        if bevel_frac > 0.0:
            bw_v = min(sx, sy, sz) * bevel_frac
            bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=bw_v, segments=segs, affect="EDGES", clamp_overlap=True)
        rot_m = mathutils.Matrix.Translation(center) @ mathutils.Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(tmp, matrix=rot_m, verts=tmp.verts)
        vmap = {}
        for tv in tmp.verts:
            nv = self.bm.verts.new(tv.co)
            self._assign_weights(nv, {bone: 1.0})
            vmap[tv] = nv
        for tf in tmp.faces:
            nf = self.bm.faces.new([vmap[tv] for tv in tf.verts])
            nf.material_index = mi; nf.smooth = True
            for lp in nf.loops:
                lp[self.uv_layer].uv = (0.5, 0.5)
        tmp.free()

    def add_pleated_skirt(self, z_top: float, z_bot: float, r_top: float, r_bot: float,
                          pleats: int, mat: bpy.types.Material, bone: str, trim_mat: bpy.types.Material | None = None) -> None:
        segs = pleats * 2
        mi = self._get_mat(mat)
        ti = self._get_mat(trim_mat) if trim_mat else mi
        rings = []
        for k in range(6):
            t = k / 5.0
            z = z_top * (1.0 - t) + z_bot * t
            r = r_top * (1.0 - t) + r_bot * t
            amp = 0.008 + 0.024 * (t ** 0.85)
            rv = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                rr = r + (amp if s % 2 == 0 else -amp)
                v = self.bm.verts.new((math.cos(a) * rr, math.sin(a) * rr * 0.90, z))
                self._assign_weights(v, {bone: 1.0})
                rv.append(v)
            rings.append(rv)
        for k in range(5):
            for s in range(segs):
                sn = (s + 1) % segs
                f = self.bm.faces.new((rings[k][sn], rings[k][s], rings[k + 1][s], rings[k + 1][sn]))
                f.material_index = ti if (trim_mat and k == 4) else mi
                f.smooth = False
                for lp, uv in zip(f.loops, ((s/segs, k/5), ((s+1)/segs, k/5), ((s+1)/segs, (k+1)/5), (s/segs, (k+1)/5))):
                    lp[self.uv_layer].uv = uv

    def finalize(self, arm_obj: bpy.types.Object) -> tuple[bpy.types.Object, dict[str, list[int]]]:
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        # Ensure open front facial patches (mouth cavity, lips, teeth, tongue, eyelids, bot visor) ALWAYS face -Y outward for Unity Cull Back!
        front_tags = {"mouth_cavity", "lip_ring", "lip_ring_out", "mouth_teeth", "mouth_tongue", "lid_L", "lid_R"}
        front_vs = {v for v, tg in self._tag_ref if v.is_valid and tg in front_tags}
        if front_vs:
            self.bm.normal_update()
            for f in self.bm.faces:
                if all(v in front_vs for v in f.verts) and f.normal.y > 0.0:
                    f.normal_flip()
        self.bm.verts.index_update()
        tags_map: dict[str, list[int]] = {}
        for v, tg in self._tag_ref:
            if v.is_valid:
                tags_map.setdefault(tg, []).append(v.index)

        me = bpy.data.meshes.new(f"{self.name}_Mesh")
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)

        obj = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = arm_obj
        for gn in self.group_names:
            obj.vertex_groups.new(name=gn)
        mod = obj.modifiers.new(name="Armature", type="ARMATURE")
        mod.object = arm_obj
        return obj, tags_map


# ---------------------------------------------------------------------------
# Skeleton builder (20 clean deform bones, feet grounded Z=0)
# ---------------------------------------------------------------------------

def _build_armature(name: str, height: float, build: float = 1.0, chibi: bool = False) -> tuple[bpy.types.Object, dict]:
    h = height
    s = h / 1.76
    bw = build * (1.15 if chibi else 1.0)
    if chibi:
        hip_z, chest_z, neck_z, head_z, head_top = h * 0.28, h * 0.42, h * 0.48, h * 0.54, h
        sh_x, hip_x, arm_len = h * 0.20, h * 0.105, h * 0.26
    else:
        hip_z = h * 0.515
        chest_z = h * 0.725
        neck_z = h * 0.818
        head_z = h * 0.858  # sleek compact neck ratio (fixes long Leela neck!)
        head_top = h * 0.996
        sh_x = 0.195 * s * bw
        hip_x = 0.092 * s * (0.95 + 0.08 * bw)
        arm_len = 0.525 * s * (0.96 + 0.04 * bw)

    arm_data = bpy.data.armatures.new(f"{name}_Arm")
    arm_obj = bpy.data.objects.new(f"{name}_Rig", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def bone(bname: str, head: tuple, tail: tuple, parent: str | None = None, conn: bool = False):
        b = eb.new(bname)
        b.head = mathutils.Vector(head)
        b.tail = mathutils.Vector(tail)
        if parent:
            b.parent = eb[parent]
            b.use_connect = conn
        return b

    bone("Root",  (0, 0, 0), (0, 0, 0.12 * s))
    bone("Hips",  (0, 0, hip_z), (0, 0, (hip_z + chest_z) * 0.5), "Root")
    bone("Spine", (0, 0, (hip_z + chest_z) * 0.5), (0, 0, chest_z), "Hips", True)
    bone("Chest", (0, 0, chest_z), (0, 0, neck_z), "Spine", True)
    bone("Neck",  (0, 0, neck_z), (0, 0, head_z), "Chest", True)
    bone("Head",  (0, 0, head_z), (0, 0, head_top), "Neck", True)

    arm_z = chest_z + (neck_z - chest_z) * 0.62
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        bone(f"Shoulder.{side}", (sgn * sh_x * 0.34, 0, arm_z + 0.008 * s), (sgn * sh_x, 0, arm_z - 0.008 * s), "Chest")
        el = (sgn * (sh_x + arm_len * 0.24), 0.018 * s, arm_z - arm_len * 0.44)
        wr = (sgn * (sh_x + arm_len * 0.34), -0.025 * s, arm_z - arm_len * 0.89)
        ht = (sgn * (sh_x + arm_len * 0.36), -0.042 * s, arm_z - arm_len * 1.05)
        bone(f"UpperArm.{side}", (sgn * sh_x, 0, arm_z - 0.008 * s), el, f"Shoulder.{side}", True)
        bone(f"LowerArm.{side}", el, wr, f"UpperArm.{side}", True)
        bone(f"Hand.{side}", wr, ht, f"LowerArm.{side}", True)

        knee = (sgn * hip_x * 1.02, -0.015 * s, hip_z * 0.50)
        ankle = (sgn * hip_x * 1.04, 0.015 * s, max(0.055, 0.088 * s))
        toe = (sgn * hip_x * 1.04, -0.13 * s, 0.02)
        bone(f"Thigh.{side}", (sgn * hip_x, 0, hip_z), knee, "Hips")
        bone(f"Shin.{side}", knee, ankle, f"Thigh.{side}", True)
        bone(f"Foot.{side}", ankle, toe, f"Shin.{side}", True)

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj, {
        "h": h, "s": s, "bw": bw,
        "hip_z": hip_z, "chest_z": chest_z, "neck_z": neck_z,
        "head_z": head_z, "head_top": head_top,
        "sh_x": sh_x, "hip_x": hip_x, "arm_z": arm_z, "arm_len": arm_len,
    }


# ---------------------------------------------------------------------------
# Build Human Anime Character (high-detail organic sculpt + exact mouth loop!)
# ---------------------------------------------------------------------------

def _build_human(spec: dict) -> tuple[bpy.types.Object, bpy.types.Object, dict]:
    arm_obj, sk = _build_armature(spec["name"], spec["height"], build=spec["build"], chibi=False)
    h, s, bw = sk["h"], sk["s"], sk["bw"]
    hip_z, chest_z, neck_z, head_z, head_top = sk["hip_z"], sk["chest_z"], sk["neck_z"], sk["head_z"], sk["head_top"]
    is_fem = spec["gender"] == "female"
    is_kid = h < 1.48

    # Rich calibrated PBR materials (warm luminous skin, true deep obsidian fabrics, vibrant glow accents!)
    m_skin = _make_mat(f"{spec['name']}_Skin", spec["skin"], roughness=0.58, spec=0.22, subsurf=0.14)
    m_hair = _make_mat(f"{spec['name']}_Hair", spec["hair"], roughness=0.38, spec=0.52, coat=0.25)
    m_lash = _make_mat(f"{spec['name']}_Lash", (0.025, 0.018, 0.024, 1.0), roughness=0.35)
    m_iris = _make_anime_iris_mat(f"{spec['name']}_Eyes", spec["iris_top"], spec["iris_bot"])
    m_top = _make_mat(f"{spec['name']}_TopMain", spec["top_main"], roughness=0.66, spec=0.28)
    m_sec = _make_mat(f"{spec['name']}_TopSec", spec["top_secondary"], roughness=0.60, spec=0.32)
    m_inner = _make_mat(f"{spec['name']}_InnerTop", spec["inner_top"], roughness=0.72, spec=0.22)
    m_pants = _make_mat(f"{spec['name']}_Pants", spec["pants"], roughness=0.72, spec=0.24)
    m_acc = _make_mat(
        f"{spec['name']}_Accent", spec["accent"], roughness=0.22,
        emission=spec["accent"], emit_strength=spec.get("accent_emit", 0.0), coat=0.4,
    )
    m_shoe = _make_mat(f"{spec['name']}_Shoe", spec["shoe_main"], roughness=0.44, spec=0.42)
    m_sole = _make_mat(f"{spec['name']}_Sole", spec["shoe_sole"], roughness=0.38, spec=0.40,
                       emission=(spec["shoe_sole"] if spec["id"] in ("hero", "nova") else None),
                       emit_strength=(1.2 if spec["id"] in ("hero", "nova") else 0.0))
    m_mouth_in = _make_mat(f"{spec['name']}_MouthCavity", (0.11, 0.018, 0.026, 1.0), roughness=0.88)
    m_teeth = _make_mat(f"{spec['name']}_Teeth", (0.97, 0.96, 0.94, 1.0), roughness=0.18, coat=0.4)
    m_tongue = _make_mat(f"{spec['name']}_Tongue", (0.78, 0.24, 0.29, 1.0), roughness=0.36)
    m_lip = _make_mat(f"{spec['name']}_LipLine", (0.66, 0.34, 0.32, 1.0), roughness=0.46)
    m_brow = _make_mat(f"{spec['name']}_Brow", spec["hair"], roughness=0.48)

    mb = MeshBuilder(spec["name"])

    # ---------- 1. HIGH-RES SMOOTH ANIME HEAD ----------
    head_h = (head_top - head_z) * (1.20 if is_kid else 1.09)
    head_cz = head_z + head_h * 0.45
    hrx = head_h * (0.435 if is_kid else (0.388 if is_fem else 0.405))
    hry = head_h * 0.442

    head_rings = [
        (mathutils.Vector((0, -hry * 0.16, head_cz - head_h * 0.48)), hrx * 0.18, hry * 0.24, {"Head": 1.0}),
        (mathutils.Vector((0, -hry * 0.10, head_cz - head_h * 0.40)), hrx * 0.48, hry * 0.50, {"Head": 1.0}),
        (mathutils.Vector((0, -hry * 0.05, head_cz - head_h * 0.30)), hrx * 0.72, hry * 0.74, {"Head": 1.0}),
        (mathutils.Vector((0, -hry * 0.02, head_cz - head_h * 0.18)), hrx * 0.89, hry * 0.89, {"Head": 1.0}),
        (mathutils.Vector((0,  0.00,       head_cz - head_h * 0.05)), hrx * 0.96, hry * 0.95, {"Head": 1.0}),
        (mathutils.Vector((0,  0.01 * hry, head_cz + head_h * 0.10)), hrx * 1.00, hry * 0.99, {"Head": 1.0}),
        (mathutils.Vector((0,  0.02 * hry, head_cz + head_h * 0.26)), hrx * 0.99, hry * 1.00, {"Head": 1.0}),
        (mathutils.Vector((0,  0.04 * hry, head_cz + head_h * 0.40)), hrx * 0.84, hry * 0.88, {"Head": 1.0}),
        (mathutils.Vector((0,  0.05 * hry, head_cz + head_h * 0.50)), hrx * 0.52, hry * 0.56, {"Head": 1.0}),
        (mathutils.Vector((0,  0.05 * hry, head_cz + head_h * 0.55)), hrx * 0.12, hry * 0.12, {"Head": 1.0}),
    ]
    mb.add_loft(head_rings, segs=32, mat=m_skin, front_flatten=0.07, tag="head_skin")

    # Delicate sculpted anime nose
    nose_y = -hry * 0.895
    nose_z = head_cz - head_h * 0.12
    mb.add_loft([
        (mathutils.Vector((0, nose_y - 0.005 * s, nose_z - 0.013 * s)), 0.007 * s, 0.010 * s, {"Head": 1.0}),
        (mathutils.Vector((0, nose_y - 0.013 * s, nose_z - 0.002 * s)), 0.006 * s, 0.012 * s, {"Head": 1.0}),
        (mathutils.Vector((0, nose_y + 0.005 * s, nose_z + 0.024 * s)), 0.005 * s, 0.007 * s, {"Head": 1.0}),
    ], segs=10, mat=m_skin)

    # Ears (standard sculpted or graceful elf ears for Nova!)
    for sgn in (-1.0, 1.0):
        if spec.get("elf_ears"):
            mb.add_ribbon_tube(
                [mathutils.Vector((sgn * hrx * 0.88, 0.01 * hry, head_cz - 0.02 * head_h)),
                 mathutils.Vector((sgn * hrx * 1.32, 0.14 * hry, head_cz + 0.02 * head_h)),
                 mathutils.Vector((sgn * hrx * 1.72, 0.30 * hry, head_cz + 0.10 * head_h))],
                [(0.022 * s, 0.011 * s), (0.015 * s, 0.007 * s), (0.004 * s, 0.003 * s)],
                m_skin, {"Head": 1.0}, segs=8, ridge=0.1,
            )
        else:
            mb.add_sphere(mathutils.Vector((sgn * hrx * 0.96, 0.02 * hry, head_cz - 0.05 * head_h)),
                          0.013 * s, 0.020 * s, 0.026 * s, m_skin, "Head", 10, 8)
        if spec.get("earrings"):
            me = _make_mat(f"{spec['name']}_Earring", spec["earrings"], roughness=0.14, emission=spec["earrings"], emit_strength=3.2)
            mb.add_sphere(mathutils.Vector((sgn * hrx * 1.00, 0.0, head_cz - 0.19 * head_h)),
                          0.008 * s, 0.008 * s, 0.016 * s, me, "Head", 10, 8)

    # ---------- 2. EXPRESSIVE EYES, CONFORMAL CURVED LIDS & LASHES ----------
    eye_z = head_cz + head_h * (0.00 if is_kid else -0.01)
    eye_x = hrx * 0.41
    eye_y = -hry * 0.888
    eye_w = hrx * (0.45 if is_kid else (0.42 if is_fem else 0.40))
    eye_h = head_h * (0.215 if is_kid else (0.188 if is_fem else 0.172))

    for sgn, side in ((1.0, "L"), (-1.0, "R")):
        ec = mathutils.Vector((sgn * eye_x, eye_y, eye_z))
        yaw = -sgn * 0.23
        mb.add_curved_patch(ec, w=eye_w, h=eye_h, curve_depth=0.025 * s,
                            mat=m_iris, bone="Head", nx=14, nz=10, uv_full=True, yaw=yaw, oval=True)
        mb.add_rounded_eyelid_and_lash(ec, eye_w, eye_h, 0.026 * s, yaw, s, side, m_skin, m_lash)
        # Expressive tapered curved brow ribbon
        rot = mathutils.Euler((0.0, 0.0, -sgn * 0.20), "XYZ").to_matrix()
        bc = mathutils.Vector((sgn * eye_x, eye_y - 0.015 * s, eye_z + eye_h * 0.72))
        bpts = [
            bc + rot @ mathutils.Vector((-sgn * eye_w * 0.44, 0.004 * s, -0.002 * s)),
            bc + rot @ mathutils.Vector((0.0, -0.002 * s, 0.005 * s)),
            bc + rot @ mathutils.Vector((sgn * eye_w * 0.44, 0.006 * s, -0.001 * s)),
        ]
        bt = 0.0052 * s if not is_fem else 0.0036 * s
        mb.add_ribbon_tube(bpts, [(bt * 1.15, bt * 0.55), (bt, bt * 0.50), (bt * 0.45, bt * 0.35)],
                           m_brow, {"Head": 1.0}, segs=6, ridge=0.0, point_tip=False, tag=f"brow_{side}")

    # ---------- 3. SEAMLESS CONTINUOUS CLOSED-LOOP MOUTH ----------
    mouth_z = head_cz - head_h * (0.275 if is_kid else 0.285)
    mouth_y = -hry * 0.878
    mouth_w = hrx * (0.37 if is_kid else 0.33)
    mb.add_continuous_mouth_assembly(
        mathutils.Vector((0.0, mouth_y, mouth_z)), mouth_w, 0.013 * s, s,
        m_mouth_in, m_lip, m_teeth, m_tongue,
    )

    # ---------- 4. VOLUMINOUS SWEPT LAYERED HAIR & BEARDS ----------
    _add_anime_hair(mb, spec, head_cz, hrx, hry, head_h, s, m_hair)
    if spec.get("beard"):
        _add_beard(mb, spec, head_cz, hrx, hry, head_h, s, m_hair)
    if spec.get("cat_headphones"):
        _add_cat_headphones(mb, head_cz, hrx, hry, head_h, s, m_sec, m_acc)

    # ---------- 5. SLEEK NECK WITH TRAPEZIUS FLARE ----------
    neck_r = 0.044 * s * bw * (0.86 if is_fem else 1.0)
    mb.add_loft([
        (mathutils.Vector((0, 0.01 * s, neck_z - 0.025 * s)), neck_r * 1.38, neck_r * 1.12, {"Chest": 0.5, "Neck": 0.5}),
        (mathutils.Vector((0, 0.00,     (neck_z + head_z) * 0.5)), neck_r * 0.96, neck_r * 0.92, {"Neck": 0.7, "Head": 0.3}),
        (mathutils.Vector((0, -0.01 * s, head_z + 0.018 * s)), neck_r * 0.92, neck_r * 0.90, {"Neck": 0.35, "Head": 0.65}),
    ], segs=20, mat=m_skin)

    # ---------- 6. SCULPTED BODY, OUTFIT & CHUNKY SNEAKERS ----------
    _add_outfit_and_body(mb, spec, sk, m_skin, m_top, m_sec, m_inner, m_pants, m_acc, m_shoe, m_sole)

    obj, tags_map = mb.finalize(arm_obj)
    sk_report = _build_exact_human_shapekeys(obj, tags_map, head_cz, mouth_z, eye_z, mouth_w, eye_h, s)
    return arm_obj, obj, sk_report


def _add_anime_hair(mb: MeshBuilder, spec: dict, head_cz: float, hrx: float, hry: float, head_h: float, s: float, m_hair) -> None:
    style = spec["hair_style"]
    # Full seamless sculpted hair cap covering cranium, temples & back (zero gaps, keeps eyes wide open!)
    mb.add_loft([
        (mathutils.Vector((0, 0.25 * hry, head_cz - head_h * 0.08)), hrx * 1.02, hry * 0.86, {"Head": 1.0}),
        (mathutils.Vector((0, 0.16 * hry, head_cz + head_h * 0.16)), hrx * 1.12, hry * 0.96, {"Head": 1.0}),
        (mathutils.Vector((0, 0.07 * hry, head_cz + head_h * 0.36)), hrx * 1.11, hry * 1.03, {"Head": 1.0}),
        (mathutils.Vector((0, 0.05 * hry, head_cz + head_h * 0.52)), hrx * 0.88, hry * 0.90, {"Head": 1.0}),
        (mathutils.Vector((0, 0.05 * hry, head_cz + head_h * 0.62)), hrx * 0.42, hry * 0.44, {"Head": 1.0}),
    ], segs=28, mat=m_hair)

    # Thick curved overlapping forehead bangs parting cleanly above brows!
    bang_count = 9 if "spiky" in style else 8
    for i in range(bang_count):
        t = (i / (bang_count - 1)) * 2.0 - 1.0
        bx = t * hrx * 0.84
        # Slightly shorter & swept diagonally over brow center so expressive eyes read clearly!
        drop = head_h * (0.19 + 0.07 * abs(t) + (0.04 if style == "spiky_hero" else 0.0))
        sweep = (-0.018 if t < 0 else 0.018) * s + 0.010 * s * math.sin(i * 1.7)
        mb.add_ribbon_tube(
            [
                mathutils.Vector((bx * 0.35, -hry * 0.08, head_cz + head_h * 0.59)),
                mathutils.Vector((bx * 0.78, -hry * 0.76, head_cz + head_h * 0.49)),
                mathutils.Vector((bx * 0.96, -hry * 1.00, head_cz + head_h * 0.33)),
                mathutils.Vector((bx * 1.00 + sweep, -hry * 1.01, head_cz + head_h * 0.45 - drop)),
            ],
            [(0.042 * s, 0.022 * s), (0.036 * s, 0.018 * s), (0.026 * s, 0.013 * s), (0.006 * s, 0.004 * s)],
            m_hair, {"Head": 1.0}, segs=8, ridge=0.18,
        )

    # Tousled swept anime crown layers (arched softly UP then sweeping DOWNWARD — zero cactus horns!)
    if "spiky" in style or style == "swept_beard":
        for ang_deg, arch_z, drop_z, flare in (
            (-160, 0.58, 0.16, 0.10), (-130, 0.62, 0.14, 0.13), (-95, 0.63, 0.10, 0.14),
            (-60,  0.64, 0.08, 0.13), (-25,  0.65, 0.06, 0.12), (0,   0.66, 0.05, 0.11),
            (25,   0.65, 0.06, 0.12), (60,   0.64, 0.08, 0.13), (95,  0.63, 0.10, 0.14),
            (130,  0.62, 0.14, 0.13), (160,  0.58, 0.16, 0.10),
        ):
            ang = math.radians(ang_deg)
            dx, dy = math.sin(ang), math.cos(ang)
            mb.add_ribbon_tube(
                [
                    mathutils.Vector((dx * hrx * 0.22, dy * hry * 0.22 + 0.06 * hry, head_cz + head_h * 0.56)),
                    mathutils.Vector((dx * hrx * 0.84, dy * hry * 0.84 + 0.06 * hry, head_cz + head_h * arch_z)),
                    mathutils.Vector((dx * hrx * (1.06 + flare), dy * hry * (1.02 + flare) + 0.06 * hry, head_cz + head_h * (0.44 - drop_z * 0.35))),
                    mathutils.Vector((dx * hrx * (1.02 + flare * 0.8), dy * hry * (1.04 + flare * 0.8) + 0.08 * hry, head_cz + head_h * (0.28 - drop_z))),
                ],
                [(0.048 * s, 0.026 * s), (0.044 * s, 0.022 * s), (0.032 * s, 0.016 * s), (0.008 * s, 0.006 * s)],
                m_hair, {"Head": 1.0}, segs=8, ridge=0.20,
            )

    # Multi-layered cheek-framing side locks (hug cheek curve naturally!)
    long_side = style in ("long_flowing", "long_wavy", "elf_silver_long", "sage_long_beard")
    for sgn in (-1.0, 1.0):
        for offset_y, len_m in ((-0.26, 1.0), (0.06, 1.25)):
            z_end = head_cz - head_h * ((1.22 if long_side else (0.58 if style == "bob_bow" else 0.16)) * len_m)
            mb.add_ribbon_tube(
                [
                    mathutils.Vector((sgn * hrx * 0.84, offset_y * hry, head_cz + head_h * 0.36)),
                    mathutils.Vector((sgn * hrx * 1.06, (offset_y - 0.14) * hry, head_cz - head_h * 0.02)),
                    mathutils.Vector((sgn * hrx * (1.08 if long_side else 0.92), offset_y * hry, (head_cz + z_end) * 0.5)),
                    mathutils.Vector((sgn * hrx * (1.02 if long_side else 0.84), (offset_y + 0.10) * hry, z_end)),
                ],
                [(0.038 * s, 0.020 * s), (0.035 * s, 0.018 * s), (0.028 * s, 0.015 * s), (0.010 * s, 0.008 * s)],
                m_hair, {"Head": 1.0}, segs=8, ridge=0.16,
            )

    # Rich dense flowing back curtains for Leela, Nyx, Nova, Sage & Maya bob!
    if style in ("long_flowing", "long_wavy", "elf_silver_long", "sage_long_beard", "bob_bow"):
        n_locks = 11 if style != "bob_bow" else 9
        drop_len = head_h * (2.65 if style in ("long_flowing", "long_wavy", "elf_silver_long") else (2.15 if style == "sage_long_beard" else 0.72))
        for i in range(n_locks):
            t = (i / (n_locks - 1)) * 2.0 - 1.0
            sx = t * hrx * 0.92
            wave = (0.048 * s * math.sin(i * 1.6)) if style in ("long_wavy", "long_flowing") else 0.0
            curve_in = 0.86 if style == "bob_bow" else 1.24
            mb.add_ribbon_tube(
                [
                    mathutils.Vector((sx * 0.88, hry * 0.58, head_cz + head_h * 0.32)),
                    mathutils.Vector((sx * 1.08 + wave, hry * 1.08, head_cz - drop_len * 0.28)),
                    mathutils.Vector((sx * 1.18 - wave, hry * 1.22, head_cz - drop_len * 0.66)),
                    mathutils.Vector((sx * curve_in + wave, hry * (1.02 if style == "bob_bow" else 1.18), head_cz - drop_len)),
                ],
                [(0.052 * s, 0.028 * s), (0.050 * s, 0.026 * s), (0.042 * s, 0.022 * s), (0.012 * s, 0.008 * s)],
                m_hair, {"Head": 1.0}, segs=8, ridge=0.14,
            )

    # Maya's cute double-loop red ribbon bow!
    if style == "bob_bow":
        mb_bow = _make_mat(f"{spec['name']}_HairBow", (0.86, 0.06, 0.10, 1.0), roughness=0.40, coat=0.2)
        bc = mathutils.Vector((hrx * 0.72, -hry * 0.22, head_cz + head_h * 0.48))
        mb.add_sphere(bc, 0.022 * s, 0.022 * s, 0.022 * s, mb_bow, "Head", 10, 8)
        for bs in (-1.0, 1.0):
            mb.add_rounded_box(bc + mathutils.Vector((bs * 0.042 * s, 0.0, 0.012 * s)),
                               0.056 * s, 0.026 * s, 0.042 * s, mb_bow, "Head", (0.1, -0.35 + bs * 0.3, 0.2))


def _add_beard(mb: MeshBuilder, spec: dict, head_cz: float, hrx: float, hry: float, head_h: float, s: float, m_hair) -> None:
    """Smooth sculpted beard wedge flowing organically from cheeks & jaw (zero sausage cords!)."""
    is_sage = spec["id"] == "sage"
    if is_sage:
        mb.add_loft([
            (mathutils.Vector((0, -hry * 0.56, head_cz - head_h * 1.72)), 0.022 * s, 0.018 * s, {"Head": 1.0}),
            (mathutils.Vector((0, -hry * 0.64, head_cz - head_h * 1.32)), 0.072 * s, 0.042 * s, {"Head": 1.0}),
            (mathutils.Vector((0, -hry * 0.68, head_cz - head_h * 0.84)), 0.105 * s, 0.056 * s, {"Head": 1.0}),
            (mathutils.Vector((0, -hry * 0.64, head_cz - head_h * 0.44)), hrx * 0.82, hry * 0.44, {"Head": 1.0}),
            (mathutils.Vector((0, -hry * 0.54, head_cz - head_h * 0.30)), hrx * 0.86, hry * 0.36, {"Head": 1.0}),
        ], segs=18, mat=m_hair, front_flatten=0.12)
        # Subtle layered wispy side beard curls
        for sgn in (-1.0, 1.0):
            mb.add_ribbon_tube(
                [mathutils.Vector((sgn * hrx * 0.68, -hry * 0.50, head_cz - head_h * 0.32)),
                 mathutils.Vector((sgn * hrx * 0.72, -hry * 0.60, head_cz - head_h * 0.86)),
                 mathutils.Vector((sgn * hrx * 0.42, -hry * 0.62, head_cz - head_h * 1.44))],
                [(0.026 * s, 0.020 * s), (0.024 * s, 0.018 * s), (0.008 * s, 0.008 * s)],
                m_hair, {"Head": 1.0}, segs=8, ridge=0.10,
            )
    else:
        # Titan sculpted rugged trimmed beard hugging jawline cleanly!
        mb.add_loft([
            (mathutils.Vector((0, -hry * 0.62, head_cz - head_h * 0.68)), 0.052 * s, 0.036 * s, {"Head": 1.0}),
            (mathutils.Vector((0, -hry * 0.64, head_cz - head_h * 0.52)), hrx * 0.78, hry * 0.46, {"Head": 1.0}),
            (mathutils.Vector((0, -hry * 0.52, head_cz - head_h * 0.34)), hrx * 0.86, hry * 0.42, {"Head": 1.0}),
        ], segs=18, mat=m_hair, front_flatten=0.10)
    # Sleek tapered mustache framing mouth cleanly without blocking lips!
    for sgn in (-1.0, 1.0):
        mb.add_ribbon_tube(
            [
                mathutils.Vector((sgn * 0.015 * s, -hry * 0.885, head_cz - head_h * 0.21)),
                mathutils.Vector((sgn * 0.054 * s, -hry * 0.81, head_cz - head_h * 0.245)),
                mathutils.Vector((sgn * 0.088 * s, -hry * 0.64, head_cz - head_h * 0.335)),
            ],
            [(0.012 * s, 0.010 * s), (0.014 * s, 0.011 * s), (0.008 * s, 0.007 * s)],
            m_hair, {"Head": 1.0}, segs=8, ridge=0.0,
        )


def _add_cat_headphones(mb: MeshBuilder, head_cz: float, hrx: float, hry: float, head_h: float, s: float, m_body, m_glow) -> None:
    pts = [mathutils.Vector((math.cos(t) * hrx * 1.15, -0.01 * hry, head_cz + head_h * 0.04 + math.sin(t) * head_h * 0.59))
           for t in [math.pi * i / 12.0 for i in range(13)]]
    mb.add_ribbon_tube(pts, [(0.022 * s, 0.016 * s)] * len(pts), m_body, {"Head": 1.0}, segs=8, ridge=0.0, point_tip=False)
    for sgn in (-1.0, 1.0):
        mb.add_sphere(mathutils.Vector((sgn * hrx * 1.15, 0.0, head_cz + 0.01 * head_h)), 0.036 * s, 0.068 * s, 0.068 * s, m_body, "Head", 16, 10)
        mb.add_sphere(mathutils.Vector((sgn * hrx * 1.24, 0.0, head_cz + 0.01 * head_h)), 0.014 * s, 0.042 * s, 0.042 * s, m_glow, "Head", 14, 8)
        # Sleek curved triangular glowing cat ears!
        mb.add_ribbon_tube(
            [mathutils.Vector((sgn * hrx * 0.56, -0.01 * hry, head_cz + head_h * 0.52)),
             mathutils.Vector((sgn * hrx * 0.86, -0.01 * hry, head_cz + head_h * 0.86))],
            [(0.056 * s, 0.028 * s), (0.008 * s, 0.008 * s)], m_body, {"Head": 1.0}, segs=6, ridge=0.25,
        )
        mb.add_ribbon_tube(
            [mathutils.Vector((sgn * hrx * 0.58, -0.038 * hry, head_cz + head_h * 0.56)),
             mathutils.Vector((sgn * hrx * 0.82, -0.034 * hry, head_cz + head_h * 0.79))],
            [(0.032 * s, 0.009 * s), (0.004 * s, 0.004 * s)], m_glow, {"Head": 1.0}, segs=6, ridge=0.2,
        )


def _add_sneaker(mb: MeshBuilder, foot_x: float, s: float, side: str, m_shoe, m_sole, m_sec, m_acc, is_boot: bool = False) -> None:
    """Multi-part sculpted chunky sneaker or armored boot grounded cleanly at Z=0."""
    w = 0.062 * s
    # Thick contoured sculpted outsole/midsole (rounded toe & heel rocker!)
    sole_h = 0.042 * s if not is_boot else 0.034 * s
    mb.add_loft([
        (mathutils.Vector((foot_x, -0.055 * s, 0.002)),          w * 0.96, 0.132 * s, {f"Foot.{side}": 1.0}),
        (mathutils.Vector((foot_x, -0.052 * s, sole_h * 0.55)),  w * 1.04, 0.138 * s, {f"Foot.{side}": 1.0}),
        (mathutils.Vector((foot_x, -0.045 * s, sole_h)),         w * 0.96, 0.128 * s, {f"Foot.{side}": 1.0}),
    ], segs=18, mat=m_sole, squircle=1.35)
    # Sculpted sneaker upper curving smoothly into padded ankle collar!
    top_z = (0.125 if not is_boot else 0.24) * s
    mb.add_loft([
        (mathutils.Vector((foot_x, -0.045 * s, sole_h)),         w * 0.95, 0.126 * s, {f"Foot.{side}": 1.0}),
        (mathutils.Vector((foot_x, -0.035 * s, sole_h + 0.036 * s)), w * 0.90, 0.114 * s, {f"Foot.{side}": 1.0}),
        (mathutils.Vector((foot_x,  0.002 * s, sole_h + 0.072 * s)), w * 0.78, 0.078 * s, {f"Foot.{side}": 0.7, f"Shin.{side}": 0.3}),
        (mathutils.Vector((foot_x,  0.012 * s, top_z)),          w * 0.74, 0.074 * s, {f"Shin.{side}": 1.0}),
    ], segs=18, mat=m_shoe, squircle=1.22)
    if not is_boot:
        # Contrasting toe-cap panel + tongue + criss-cross accent laces!
        mb.add_sphere(mathutils.Vector((foot_x, -0.105 * s, sole_h + 0.018 * s)), w * 0.80, 0.056 * s, 0.028 * s, m_sec, f"Foot.{side}", 14, 8)
        mb.add_rounded_box(mathutils.Vector((foot_x, -0.048 * s, sole_h + 0.068 * s)), w * 1.12, 0.062 * s, 0.018 * s, m_sec, f"Foot.{side}", (-0.55, 0, 0))
        for lz in (0.046, 0.064):
            mb.add_ribbon_tube(
                [mathutils.Vector((foot_x - w * 0.62, -0.076 * s + (lz - 0.046) * 0.9 * s, sole_h + lz * s)),
                 mathutils.Vector((foot_x + w * 0.62, -0.076 * s + (lz - 0.046) * 0.9 * s, sole_h + lz * s))],
                [(0.006 * s, 0.005 * s), (0.006 * s, 0.005 * s)], m_acc, {f"Foot.{side}": 1.0}, segs=6, ridge=0.0, point_tip=False,
            )


def _add_outfit_and_body(mb: MeshBuilder, spec: dict, sk: dict, m_skin, m_top, m_sec, m_inner, m_pants, m_acc, m_shoe, m_sole) -> None:
    s, bw = sk["s"], sk["bw"]
    hip_z, chest_z, neck_z, sh_x, hip_x, arm_z, arm_len = sk["hip_z"], sk["chest_z"], sk["neck_z"], sk["sh_x"], sk["hip_x"], sk["arm_z"], sk["arm_len"]
    is_fem = spec["gender"] == "female"
    outfit = spec["outfit"]

    tx_hip = 0.145 * s * (1.07 if is_fem else 0.96) * bw
    tx_waist = 0.104 * s * (0.82 if is_fem else 0.96) * bw
    tx_chest = 0.168 * s * (0.94 if is_fem else 1.12) * bw
    ty_depth = 0.108 * s * (0.95 + 0.06 * bw)

    # Organic sculpted inner torso / crop top / undershirt
    body_mat = m_inner if outfit in ("tech_hoodie", "lab_coat_crop", "pleated_skirt", "gamer_hoodie_skirt") else m_top
    mb.add_loft([
        (mathutils.Vector((0, 0.005 * s, hip_z)),                     tx_hip * 0.96,   ty_depth * 0.92, {"Hips": 0.9, "Spine": 0.1}),
        (mathutils.Vector((0, -0.006 * s, (hip_z + chest_z) * 0.50)), tx_waist * 0.94, ty_depth * 0.80, {"Spine": 0.7, "Chest": 0.3}),
        (mathutils.Vector((0, -0.014 * s, chest_z - 0.01 * s)),       tx_chest * 0.95, ty_depth * 0.96, {"Chest": 0.9, "Spine": 0.1}),
        (mathutils.Vector((0,  0.00,      chest_z + 0.06 * s)),       tx_chest * 0.92, ty_depth * 0.90, {"Chest": 1.0}),
        (mathutils.Vector((0,  0.01 * s,  neck_z - 0.02 * s)),        tx_chest * 0.58, ty_depth * 0.66, {"Chest": 0.85, "Neck": 0.15}),
    ], segs=24, mat=body_mat, squircle=1.18)

    # Bare sculpted midriff strip on Leela (`lab_coat_crop`)!
    if outfit == "lab_coat_crop":
        mb.add_loft([
            (mathutils.Vector((0, 0.00, hip_z + 0.01 * s)), tx_hip * 0.94, ty_depth * 0.86, {"Hips": 0.8, "Spine": 0.2}),
            (mathutils.Vector((0, -0.004 * s, (hip_z + chest_z) * 0.52)), tx_waist * 0.96, ty_depth * 0.81, {"Spine": 0.8, "Chest": 0.2}),
            (mathutils.Vector((0, -0.008 * s, chest_z - 0.06 * s)), tx_waist * 1.04, ty_depth * 0.86, {"Chest": 1.0}),
        ], segs=22, mat=m_skin)

    # Layered open jackets, hoodies, lab coats, armor & ornate robes!
    if outfit in ("tech_hoodie", "gamer_hoodie_skirt"):
        # REAL open-front hoodie shell with thickness & bright piping edge trim!
        mb.add_open_coat_shell([
            (mathutils.Vector((0, 0.012 * s, hip_z + 0.01 * s)),        tx_hip * 1.14,   ty_depth * 1.08, {"Hips": 0.8, "Spine": 0.2}),
            (mathutils.Vector((0, 0.004 * s, (hip_z + chest_z) * 0.52)), tx_waist * 1.24, ty_depth * 1.06, {"Spine": 0.7, "Chest": 0.3}),
            (mathutils.Vector((0, 0.000,     chest_z + 0.03 * s)),       tx_chest * 1.14, ty_depth * 1.14, {"Chest": 1.0}),
            (mathutils.Vector((0, 0.010 * s, neck_z - 0.01 * s)),        tx_chest * 0.74, ty_depth * 0.84, {"Chest": 0.9, "Neck": 0.1}),
        ], segs=24, front_gap_rad=0.40, thickness=0.018 * s, mat=m_top, trim_mat=m_acc)
        # Signature thick draped white hoodie collar hugging the neck
        col_pts = [mathutils.Vector((math.cos(a) * tx_chest * 0.64, math.sin(a) * ty_depth * 0.76 + 0.025 * s, neck_z + 0.015 * s + 0.018 * s * max(0.0, math.sin(a))))
                   for a in [(-0.28 + 1.56 * i / 14.0) * math.pi for i in range(15)]]
        mb.add_ribbon_tube(col_pts, [(0.034 * s, 0.040 * s)] * len(col_pts), m_sec, {"Chest": 0.6, "Neck": 0.4}, segs=10, ridge=0.0, point_tip=False)
        # Crisp glowing V-chevron emblem on center undershirt (NOT a rotated box!)
        for sg in (-1.0, 1.0):
            mb.add_ribbon_tube(
                [mathutils.Vector((0.0, -ty_depth * 1.01, chest_z - 0.065 * s)),
                 mathutils.Vector((sg * 0.036 * s, -ty_depth * 1.02, chest_z - 0.008 * s)),
                 mathutils.Vector((sg * 0.018 * s, -ty_depth * 1.01, chest_z + 0.018 * s))],
                [(0.008 * s, 0.007 * s), (0.009 * s, 0.007 * s), (0.006 * s, 0.006 * s)],
                m_acc, {"Chest": 1.0}, segs=6, ridge=0.0, point_tip=False,
            )
    elif outfit == "lab_coat_crop":
        # Open flowing white lab coat with crisp green inner lapel trim!
        mb.add_open_coat_shell([
            (mathutils.Vector((0, 0.024 * s, hip_z - 0.28 * s)), tx_hip * 1.48,   ty_depth * 1.34, {"Hips": 1.0}),
            (mathutils.Vector((0, 0.018 * s, hip_z - 0.02 * s)), tx_hip * 1.24,   ty_depth * 1.18, {"Hips": 0.8, "Spine": 0.2}),
            (mathutils.Vector((0, 0.006 * s, (hip_z + chest_z) * 0.52)), tx_waist * 1.28, ty_depth * 1.12, {"Spine": 0.7, "Chest": 0.3}),
            (mathutils.Vector((0, 0.008 * s, chest_z + 0.03 * s)), tx_chest * 1.18, ty_depth * 1.16, {"Chest": 1.0}),
            (mathutils.Vector((0, 0.014 * s, neck_z - 0.02 * s)), tx_chest * 0.74, ty_depth * 0.86, {"Chest": 0.9, "Neck": 0.1}),
        ], segs=24, front_gap_rad=0.68, thickness=0.016 * s, mat=m_top, trim_mat=m_acc)
        # Clean fitted utility belt with silver metallic buckle (zero floating green bars!)
        m_buckle = _make_mat(f"{spec['name']}_Buckle", (0.78, 0.82, 0.86, 1.0), roughness=0.22, metallic=0.90)
        mb.add_loft([
            (mathutils.Vector((0, 0, hip_z - 0.01 * s)), tx_hip * 1.08, ty_depth * 1.02, {"Hips": 1.0}),
            (mathutils.Vector((0, 0, hip_z + 0.035 * s)), tx_hip * 1.08, ty_depth * 1.02, {"Hips": 1.0}),
        ], segs=22, mat=m_sec, squircle=1.18)
        mb.add_rounded_box(mathutils.Vector((0, -ty_depth * 1.05, hip_z + 0.012 * s)), 0.048 * s, 0.018 * s, 0.040 * s, m_buckle, "Hips")
    elif outfit == "heavy_armor":
        # Sculpted V-taper armored cuirass + flared crimson collar + layered tiered pauldrons!
        mb.add_loft([
            (mathutils.Vector((0, 0, hip_z + 0.02 * s)), tx_hip * 1.06, ty_depth * 1.05, {"Hips": 0.8, "Spine": 0.2}),
            (mathutils.Vector((0, -0.01 * s, (hip_z + chest_z) * 0.56)), tx_waist * 1.12, ty_depth * 1.08, {"Spine": 0.7, "Chest": 0.3}),
            (mathutils.Vector((0, -0.02 * s, chest_z + 0.03 * s)), tx_chest * 1.24, ty_depth * 1.30, {"Chest": 1.0}),
            (mathutils.Vector((0,  0.02 * s, neck_z + 0.02 * s)), tx_chest * 0.92, ty_depth * 1.00, {"Chest": 0.9, "Neck": 0.1}),
        ], segs=22, mat=m_sec, squircle=1.35)
        col_pts = [mathutils.Vector((math.cos(a) * tx_chest * 0.72, math.sin(a) * ty_depth * 0.86 + 0.02 * s, neck_z + 0.035 * s + 0.03 * s * max(0.0, math.sin(a))))
                   for a in [(-0.22 + 1.44 * i / 14.0) * math.pi for i in range(15)]]
        mb.add_ribbon_tube(col_pts, [(0.028 * s, 0.048 * s)] * len(col_pts), m_acc, {"Chest": 0.8, "Neck": 0.2}, segs=8, ridge=0.0, point_tip=False)
        for side, sgn in (("L", 1.0), ("R", -1.0)):
            # Layered curved steel shoulder pauldrons hugging deltoids cleanly!
            for tier, (ox, oz, rad_m) in enumerate(((0.98, 0.045, 1.00), (1.16, -0.025, 0.84))):
                pts = [mathutils.Vector((sgn * sh_x * ox, math.sin(t) * 0.115 * s * bw * rad_m, arm_z + oz * s - 0.038 * s * (1.0 - math.cos(t))))
                       for t in [-1.05 + 2.10 * i / 8.0 for i in range(9)]]
                mb.add_ribbon_tube(pts, [(0.056 * s * bw * rad_m, 0.022 * s * bw)] * len(pts),
                                   m_sec if tier == 0 else m_top, {f"Shoulder.{side}": 0.7, f"UpperArm.{side}": 0.3}, segs=8, ridge=0.0, point_tip=False)
            mb.add_sphere(mathutils.Vector((sgn * sh_x * 1.12, -0.075 * s, arm_z + 0.025 * s)), 0.016 * s, 0.016 * s, 0.016 * s, m_acc, f"Shoulder.{side}", 10, 8)
    elif outfit == "sage_robe":
        # Flowing ornate cream-white & gold layered robe + capelet mantle + dark sash!
        mb.add_loft([
            (mathutils.Vector((0, 0, 0.06 * s)),           tx_hip * 2.10, ty_depth * 1.85, {"Hips": 1.0}),
            (mathutils.Vector((0, 0, hip_z * 0.50)),       tx_hip * 1.62, ty_depth * 1.44, {"Hips": 1.0}),
            (mathutils.Vector((0, 0, hip_z + 0.02 * s)),   tx_hip * 1.22, ty_depth * 1.14, {"Hips": 0.7, "Spine": 0.3}),
            (mathutils.Vector((0, 0, chest_z + 0.03 * s)), tx_chest * 1.22, ty_depth * 1.18, {"Chest": 1.0}),
            (mathutils.Vector((0, 0.03 * s, neck_z + 0.02 * s)), tx_chest * 0.90, ty_depth * 0.98, {"Chest": 0.85, "Neck": 0.15}),
        ], segs=24, mat=m_top, squircle=1.16)
        # Draped shoulder capelet/shawl with curved gold V-trim hugging chest!
        mb.add_loft([
            (mathutils.Vector((0, 0.03 * s, chest_z - 0.04 * s)), tx_chest * 1.38, ty_depth * 1.30, {"Chest": 1.0}),
            (mathutils.Vector((0, 0.03 * s, neck_z + 0.03 * s)),  tx_chest * 0.92, ty_depth * 1.02, {"Chest": 0.8, "Neck": 0.2}),
        ], segs=22, mat=m_inner, squircle=1.18)
        for sgn in (-1.0, 1.0):
            mb.add_ribbon_tube(
                [mathutils.Vector((sgn * tx_chest * 0.52, -ty_depth * 0.88, neck_z - 0.02 * s)),
                 mathutils.Vector((sgn * tx_chest * 0.28, -ty_depth * 1.24, chest_z - 0.04 * s)),
                 mathutils.Vector((0.0, -ty_depth * 1.18, hip_z + 0.05 * s)),
                 mathutils.Vector((sgn * tx_hip * 0.18, -ty_depth * 1.48, hip_z * 0.28))],
                [(0.020 * s, 0.010 * s), (0.022 * s, 0.010 * s), (0.020 * s, 0.010 * s), (0.014 * s, 0.008 * s)],
                m_acc, {"Chest": 0.4, "Spine": 0.3, "Hips": 0.3}, segs=8, ridge=0.0, point_tip=False,
            )
        # Wide dark sash + ornate sculpted gold octagonal buckle (cleanly proud of robe surface!)
        mb.add_loft([
            (mathutils.Vector((0, 0, hip_z - 0.028 * s)), tx_hip * 1.40, ty_depth * 1.34, {"Hips": 1.0}),
            (mathutils.Vector((0, 0, hip_z + 0.068 * s)), tx_hip * 1.34, ty_depth * 1.28, {"Hips": 1.0}),
        ], segs=24, mat=m_sec, squircle=1.16)
        mb.add_rounded_box(mathutils.Vector((0, -ty_depth * 1.36, hip_z + 0.02 * s)), 0.082 * s, 0.026 * s, 0.072 * s, m_acc, "Hips")
    elif outfit == "cyber_bodysuit":
        # Contour-hugging cyan luminous seam ribbons tracing torso & waist!
        for sgn in (-1.0, 1.0):
            mb.add_ribbon_tube(
                [mathutils.Vector((sgn * tx_chest * 0.45, -ty_depth * 0.90, neck_z - 0.06 * s)),
                 mathutils.Vector((sgn * tx_chest * 0.62, -ty_depth * 0.98, chest_z - 0.02 * s)),
                 mathutils.Vector((sgn * tx_waist * 0.56, -ty_depth * 0.84, (hip_z + chest_z) * 0.52)),
                 mathutils.Vector((sgn * tx_hip * 0.68, -ty_depth * 0.94, hip_z - 0.04 * s))],
                [(0.010 * s, 0.008 * s)] * 4, m_acc, {"Chest": 0.4, "Spine": 0.4, "Hips": 0.2}, segs=6, ridge=0.0, point_tip=False,
            )
        mb.add_sphere(mathutils.Vector((0, -ty_depth * 0.99, chest_z + 0.02 * s)), 0.022 * s, 0.010 * s, 0.022 * s, m_acc, "Chest", 12, 8)
    elif outfit == "pleated_skirt":
        mb.add_open_coat_shell([
            (mathutils.Vector((0, 0.005 * s, hip_z + 0.05 * s)), tx_waist * 1.28, ty_depth * 1.12, {"Spine": 0.6, "Chest": 0.4}),
            (mathutils.Vector((0, 0.004 * s, chest_z + 0.04 * s)), tx_chest * 1.16, ty_depth * 1.14, {"Chest": 1.0}),
            (mathutils.Vector((0, 0.010 * s, neck_z - 0.02 * s)), tx_chest * 0.72, ty_depth * 0.86, {"Chest": 0.9, "Neck": 0.1}),
        ], segs=22, front_gap_rad=0.45, thickness=0.015 * s, mat=m_top, trim_mat=m_sec)
        for sgn in (-1.0, 1.0):
            mb.add_ribbon_tube(
                [mathutils.Vector((sgn * tx_chest * 0.36, -ty_depth * 0.94, chest_z + 0.05 * s)),
                 mathutils.Vector((sgn * tx_waist * 0.44, -ty_depth * 0.94, hip_z + 0.05 * s))],
                [(0.014 * s, 0.008 * s), (0.014 * s, 0.008 * s)], m_sec, {"Chest": 0.5, "Spine": 0.5}, segs=6, ridge=0.0, point_tip=False,
            )

    # Sculpted beveled backpack for Kai & Maya (+ front shoulder straps!)
    if spec.get("backpack"):
        mb_bp = _make_mat(f"{spec['name']}_Backpack", spec["backpack"], roughness=0.58)
        mb.add_rounded_box(mathutils.Vector((0, ty_depth * 1.50, (hip_z + chest_z) * 0.54)),
                           tx_chest * 1.48, 0.14 * s, 0.31 * s, mb_bp, "Chest", bevel_frac=0.28)
        for sgn in (-1.0, 1.0):
            mb.add_ribbon_tube(
                [mathutils.Vector((sgn * tx_chest * 0.56, ty_depth * 1.02, chest_z + 0.04 * s)),
                 mathutils.Vector((sgn * tx_chest * 0.62, 0.0, neck_z - 0.05 * s)),
                 mathutils.Vector((sgn * tx_chest * 0.60, -ty_depth * 1.08, chest_z - 0.02 * s)),
                 mathutils.Vector((sgn * tx_waist * 0.66, -ty_depth * 1.04, hip_z + 0.08 * s))],
                [(0.018 * s, 0.008 * s)] * 4, mb_bp, {"Chest": 0.7, "Spine": 0.3}, segs=6, ridge=0.0, point_tip=False,
            )

    # Ornate curved golden staff + luminous sapphire orb for Kuttan/Sage!
    if spec.get("staff"):
        m_gold = _make_mat(f"{spec['name']}_StaffGold", (0.90, 0.68, 0.16, 1.0), roughness=0.22, metallic=0.92)
        orb_c = spec.get("orb_color", (0.10, 0.74, 1.00, 1.0))
        m_orb = _make_mat(f"{spec['name']}_StaffOrb", orb_c, roughness=0.06, emission=orb_c, emit_strength=11.0, coat=1.0)
        sx, sy = sh_x + arm_len * 0.38, -0.05 * s
        mb.add_loft([
            (mathutils.Vector((sx, sy, 0.02)),              0.018 * s, 0.018 * s, {"Hand.R": 1.0}),
            (mathutils.Vector((sx, sy, neck_z + 0.12 * s)), 0.023 * s, 0.023 * s, {"Hand.R": 1.0}),
            (mathutils.Vector((sx, sy, neck_z + 0.18 * s)), 0.036 * s, 0.036 * s, {"Hand.R": 1.0}),
        ], segs=12, mat=m_gold)
        mb.add_sphere(mathutils.Vector((sx, sy, neck_z + 0.27 * s)), 0.068 * s, 0.068 * s, 0.068 * s, m_orb, "Hand.R", 20, 14)
        for ang in (0.0, 2.094, 4.189):
            c, sn_a = math.cos(ang), math.sin(ang)
            mb.add_ribbon_tube(
                [mathutils.Vector((sx + c * 0.024 * s, sy + sn_a * 0.024 * s, neck_z + 0.16 * s)),
                 mathutils.Vector((sx + c * 0.095 * s, sy + sn_a * 0.095 * s, neck_z + 0.25 * s)),
                 mathutils.Vector((sx + c * 0.072 * s, sy + sn_a * 0.072 * s, neck_z + 0.35 * s)),
                 mathutils.Vector((sx, sy, neck_z + 0.39 * s))],
                [(0.014 * s, 0.014 * s), (0.012 * s, 0.012 * s), (0.010 * s, 0.010 * s), (0.005 * s, 0.005 * s)],
                m_gold, {"Hand.R": 1.0}, segs=8, ridge=0.1,
            )

    # Smooth pelvis bridge seamlessly connecting torso & legs
    if outfit not in ("pleated_skirt", "gamer_hoodie_skirt", "sage_robe"):
        mb.add_loft([
            (mathutils.Vector((0, 0.005 * s, hip_z - 0.11 * s)), tx_hip * 1.04, ty_depth * 0.96, {"Hips": 1.0}),
            (mathutils.Vector((0, 0.005 * s, hip_z + 0.04 * s)), tx_hip * 1.06, ty_depth * 0.98, {"Hips": 1.0}),
        ], segs=22, mat=m_pants, squircle=1.18)

    # Smooth organic arms (blended deltoid cap -> bicep -> elbow -> forearm -> wrist + hand!)
    sleeve_mat = m_sec if outfit == "tech_hoodie" else m_top
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        el = mathutils.Vector((sgn * (sh_x + arm_len * 0.24), 0.018 * s, arm_z - arm_len * 0.44))
        wr = mathutils.Vector((sgn * (sh_x + arm_len * 0.34), -0.025 * s, arm_z - arm_len * 0.89))
        sr = 0.056 * s * bw * (0.85 if is_fem else 1.0)
        arm_mat = sleeve_mat if outfit != "heavy_armor" else m_skin
        sh_in = mathutils.Vector((sgn * sh_x * 0.72, 0, arm_z + 0.01 * s))
        sh_out = mathutils.Vector((sgn * sh_x * 0.96, 0, arm_z - 0.012 * s))
        mid_up = sh_out.lerp(el, 0.45)
        mid_lo = el.lerp(wr, 0.35)
        mb.add_ribbon_tube(
            [sh_in, sh_out, mid_up, el, mid_lo, wr],
            [(sr * 1.18, sr * 1.12), (sr * 1.08, sr * 1.04), (sr * 1.02, sr * 0.96),
             (sr * 0.86, sr * 0.84), (sr * 0.88, sr * 0.85), (sr * 0.68, sr * 0.65)],
            arm_mat,
            [{f"Shoulder.{side}": 0.6, "Chest": 0.4}, {f"Shoulder.{side}": 0.4, f"UpperArm.{side}": 0.6},
             {f"UpperArm.{side}": 1.0}, {f"UpperArm.{side}": 0.5, f"LowerArm.{side}": 0.5},
             {f"LowerArm.{side}": 1.0}, {f"LowerArm.{side}": 0.85, f"Hand.{side}": 0.15}],
            segs=16, ridge=0.0, point_tip=False,
        )
        if outfit in ("tech_hoodie", "gamer_hoodie_skirt"):
            c1 = el.lerp(wr, 0.72); c2 = el.lerp(wr, 0.86)
            mb.add_ribbon_tube([c1, c2], [(sr * 0.82, sr * 0.80), (sr * 0.77, sr * 0.75)],
                               m_acc, {f"LowerArm.{side}": 1.0}, segs=12, ridge=0.0, point_tip=False)
        # Sculpted wrist cuff + palm + thumb
        hand_c = wr + mathutils.Vector((sgn * 0.010 * s, -0.012 * s, -0.050 * s))
        mb.add_sphere(hand_c, 0.036 * s * bw, 0.026 * s * bw, 0.056 * s, m_skin, f"Hand.{side}", 14, 10)
        mb.add_sphere(wr + mathutils.Vector((-sgn * 0.026 * s, -0.026 * s, -0.032 * s)),
                      0.015 * s * bw, 0.014 * s * bw, 0.028 * s, m_skin, f"Hand.{side}", 10, 8)

    # Pleated skirts (Maya & Nyx) with belt trim!
    if outfit in ("pleated_skirt", "gamer_hoodie_skirt"):
        mb.add_pleated_skirt(hip_z + 0.04 * s, hip_z - 0.30 * s, tx_hip * 1.06, tx_hip * 1.66, pleats=16, mat=m_pants, bone="Hips")
        mb.add_loft([
            (mathutils.Vector((0, 0, hip_z + 0.015 * s)), tx_hip * 1.08, ty_depth * 0.98, {"Hips": 1.0}),
            (mathutils.Vector((0, 0, hip_z + 0.052 * s)), tx_hip * 1.06, ty_depth * 0.96, {"Hips": 1.0}),
        ], segs=22, mat=m_sec)

    m_leg = _make_mat(f"{spec['name']}_Sock", spec["socks"], roughness=0.78) if spec.get("socks") else m_pants

    # Organic sculpted legs (quad fullness -> knee -> curved calf -> slim ankle + sculpted chunky sneaker!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        lx = sgn * hip_x
        lr = 0.080 * s * bw * (0.94 if is_fem else 1.02)
        if outfit in ("pleated_skirt", "gamer_hoodie_skirt"):
            mb.add_loft([
                (mathutils.Vector((lx, 0, hip_z)),                         lr * 0.98, lr * 0.96, {f"Thigh.{side}": 1.0}),
                (mathutils.Vector((lx * 1.02, -0.008 * s, hip_z * 0.72)),  lr * 0.88, lr * 0.88, {f"Thigh.{side}": 1.0}),
                (mathutils.Vector((lx * 1.03, -0.014 * s, hip_z * 0.50)),  lr * 0.74, lr * 0.74, {f"Thigh.{side}": 0.55, f"Shin.{side}": 0.45}),
            ], segs=18, mat=m_skin)
            mb.add_loft([
                (mathutils.Vector((lx * 1.03, -0.012 * s, hip_z * 0.50)),  lr * 0.75, lr * 0.75, {f"Shin.{side}": 1.0}),
                (mathutils.Vector((lx * 1.03,  0.008 * s, hip_z * 0.34)),  lr * 0.79, lr * 0.82, {f"Shin.{side}": 1.0}),
                (mathutils.Vector((lx * 1.04,  0.014 * s, 0.11 * s)),      lr * 0.56, lr * 0.58, {f"Shin.{side}": 0.9, f"Foot.{side}": 0.1}),
            ], segs=18, mat=m_leg)
        elif outfit == "sage_robe":
            # Keep lower hidden legs inside robe silhouette so zero thigh geometry pokes through!
            mb.add_loft([
                (mathutils.Vector((lx, 0.00, hip_z * 0.36)), lr * 0.62, lr * 0.62, {f"Shin.{side}": 1.0}),
                (mathutils.Vector((lx, 0.01, 0.11 * s)),     lr * 0.56, lr * 0.58, {f"Shin.{side}": 0.9, f"Foot.{side}": 0.1}),
            ], segs=14, mat=m_pants)
        else:
            mb.add_loft([
                (mathutils.Vector((lx, 0.00, hip_z)),                         lr * 1.08, lr * 1.04, {f"Thigh.{side}": 0.85, "Hips": 0.15}),
                (mathutils.Vector((lx * 1.01, -0.008 * s, hip_z * 0.76)),     lr * 1.04, lr * 1.02, {f"Thigh.{side}": 1.0}),
                (mathutils.Vector((lx * 1.02, -0.016 * s, hip_z * 0.52)),     lr * 0.88, lr * 0.86, {f"Thigh.{side}": 0.5, f"Shin.{side}": 0.5}),
                (mathutils.Vector((lx * 1.03,  0.006 * s, hip_z * 0.34)),     lr * 0.94, lr * 0.96, {f"Shin.{side}": 1.0}),
                (mathutils.Vector((lx * 1.04,  0.014 * s, 0.11 * s)),         lr * 0.72, lr * 0.74, {f"Shin.{side}": 0.9, f"Foot.{side}": 0.1}),
            ], segs=20, mat=m_pants, squircle=1.12)
            if outfit == "tech_hoodie":
                pmat = m_sec if (spec.get("pocket_white") and sgn < 0) else m_pants
                mb.add_rounded_box(mathutils.Vector((sgn * (hip_x + lr * 1.02), -0.01 * s, hip_z * 0.70)),
                                   0.044 * s, 0.115 * s, 0.135 * s, pmat, f"Thigh.{side}", bevel_frac=0.25)
                mb.add_rounded_box(mathutils.Vector((sgn * (hip_x + lr * 1.06), -0.015 * s, hip_z * 0.56)),
                                   0.018 * s, 0.042 * s, 0.115 * s, m_acc, f"Thigh.{side}", bevel_frac=0.25)
        is_boot = outfit in ("heavy_armor", "sage_robe", "cyber_bodysuit")
        _add_sneaker(mb, lx * 1.04, s, side, m_shoe, m_sole, m_sec, m_acc, is_boot=is_boot)


# ---------------------------------------------------------------------------
# Exact anatomically coupled 21 facial shape keys (smooth curved blink & smile!)
# ---------------------------------------------------------------------------

def _build_exact_human_shapekeys(
    obj: bpy.types.Object, tags_map: dict[str, list[int]],
    head_cz: float, mouth_z: float, eye_z: float, mouth_w: float, eye_h: float, s: float,
) -> dict[str, float]:
    me = obj.data
    obj.shape_key_add(name="Basis", from_mix=False)
    basis = me.shape_keys.key_blocks["Basis"]
    base_co = [v.co.copy() for v in me.vertices]

    cav = set(tags_map.get("mouth_cavity", []))
    lip_in = set(tags_map.get("lip_ring", []))
    lip_out = set(tags_map.get("lip_ring_out", []))
    teeth = set(tags_map.get("mouth_teeth", []))
    tongue = set(tags_map.get("mouth_tongue", []))
    lid_l, lid_r = set(tags_map.get("lid_L", [])), set(tags_map.get("lid_R", []))
    lash_l, lash_r = set(tags_map.get("lash_L", [])), set(tags_map.get("lash_R", []))
    brow_l, brow_r = set(tags_map.get("brow_L", [])), set(tags_map.get("brow_R", []))
    head_skin = set(tags_map.get("head_skin", []))
    mouth_all = cav | lip_in | lip_out
    hw = max(1e-4, mouth_w * 0.5)

    def mouth_pose(jaw: float, width_s: float, pucker: float, teeth_show: float = 0.0, tongue_up: float = 0.0, corner_lift: float = 0.0):
        deltas: dict[int, mathutils.Vector] = {}
        sx = max(0.42, 1.0 + width_s * 0.65)
        open_up = jaw * 0.0082 * s
        open_dn = jaw * 0.0148 * s
        for idx in mouth_all:
            p = base_co[idx]
            u = max(-1.0, min(1.0, p.x / hw))
            # Smooth rounded D-shape / oval opening weight (corners stay pinned together!)
            oval_w = math.sqrt(max(0.0, 1.0 - min(1.0, u * u * 0.94)))
            dz = p.z - mouth_z
            if idx in cav and abs(p.x) < 1e-5 and abs(dz) < 1e-5:
                # Deep cavity center pulls back slightly
                deltas[idx] = mathutils.Vector((0.0, 0.004 * s * jaw, -jaw * 0.003 * s))
                continue
            if dz >= 0.0:
                dy_z = open_up * (0.35 + 0.65 * oval_w)
            else:
                dy_z = -open_dn * (0.28 + 0.72 * oval_w)
            dy_z += corner_lift * 0.009 * s * (u * u)
            dy_y = -pucker * 0.0075 * s * (0.4 + 0.6 * oval_w)
            deltas[idx] = mathutils.Vector((p.x * (sx - 1.0), dy_y, dy_z))
        # Upper teeth stay tucked just inside upper inner margin
        for idx in teeth:
            p = base_co[idx]
            u = max(-1.0, min(1.0, p.x / hw))
            deltas[idx] = mathutils.Vector((p.x * (sx - 1.0) * 0.72, -teeth_show * 0.0018 * s, open_up * 0.56))
        # Tongue rests naturally inside lower half of oral cavity
        for idx in tongue:
            p = base_co[idx]
            deltas[idx] = mathutils.Vector((p.x * (sx - 1.0) * 0.58, -tongue_up * 0.0028 * s, -open_dn * 0.42 + tongue_up * 0.0055 * s))
        # Subtle soft chin/jaw tracking
        for idx in head_skin:
            p = base_co[idx]
            if p.y < -0.02 * s and p.z < mouth_z + 0.006 * s and p.z > head_cz - 0.16 * s:
                w = max(0.0, min(1.0, (mouth_z + 0.006 * s - p.z) / (0.09 * s))) * math.exp(-((p.x / (0.08 * s)) ** 2))
                if w > 0.06:
                    deltas[idx] = mathutils.Vector((0.0, jaw * 0.003 * s * w, -jaw * 0.010 * s * w))
        return deltas

    def blink(lids: set[int], lashes: set[int]):
        deltas: dict[int, mathutils.Vector] = {}
        # Full clean eyelid closure over the curved eye patch (zero peeking iris!)
        if lids:
            zs = [base_co[i].z for i in lids]
            z_lo, z_hi = min(zs), max(zs)
            span = max(1e-4, z_hi - z_lo)
            for idx in lids:
                p = base_co[idx]
                t = (p.z - z_lo) / span  # 0 bottom edge, 1 top eyebrow edge
                target_z = eye_z - eye_h * 0.68 + eye_h * 0.30 * t
                drop = max(0.0, p.z - target_z)
                deltas[idx] = mathutils.Vector((0.0, -0.0062 * s, -drop))
        for idx in lashes:
            p = base_co[idx]
            target_z = eye_z - eye_h * 0.38
            drop = max(0.0, p.z - target_z)
            deltas[idx] = mathutils.Vector((0.0, -0.0078 * s, -drop))
        return deltas

    def smooth_smile(side_sgn: float):
        """Smooth quadratic anime smile curve — NO sharp V-pinch!"""
        deltas: dict[int, mathutils.Vector] = {}
        for idx in mouth_all:
            p = base_co[idx]
            if p.x * side_sgn > -0.002 * s:
                u = max(0.0, min(1.0, (p.x * side_sgn) / hw))
                curve = u * u  # gentle smooth upward curve peaking at corner!
                deltas[idx] = mathutils.Vector((side_sgn * 0.0085 * s * u, 0.0018 * s * u, 0.0115 * s * curve))
        return deltas

    keys = [
        ("viseme_sil", {}),
        ("viseme_aa",  mouth_pose(1.00, -0.04, 0.05, teeth_show=0.9, tongue_up=0.0)),
        ("viseme_E",   mouth_pose(0.46,  0.34, 0.00, teeth_show=0.9, tongue_up=0.1, corner_lift=0.25)),
        ("viseme_I",   mouth_pose(0.24,  0.48, 0.00, teeth_show=1.0, tongue_up=0.1, corner_lift=0.35)),
        ("viseme_O",   mouth_pose(0.80, -0.44, 0.88, teeth_show=0.15, tongue_up=0.0)),
        ("viseme_U",   mouth_pose(0.44, -0.58, 1.00, teeth_show=0.05, tongue_up=0.0)),
        ("viseme_PP",  mouth_pose(-0.02, -0.10, 0.42, teeth_show=0.0, tongue_up=0.0)),
        ("viseme_FF",  mouth_pose(0.18,  0.14, 0.22, teeth_show=1.0, tongue_up=0.0)),
        ("viseme_TH",  mouth_pose(0.30,  0.08, 0.12, teeth_show=0.6, tongue_up=1.0)),
        ("viseme_DD",  mouth_pose(0.34,  0.12, 0.05, teeth_show=0.7, tongue_up=0.7)),
        ("viseme_kk",  mouth_pose(0.52,  0.04, 0.05, teeth_show=0.5, tongue_up=0.3)),
        ("viseme_CH",  mouth_pose(0.26, -0.22, 0.65, teeth_show=0.8, tongue_up=0.3)),
        ("viseme_SS",  mouth_pose(0.20,  0.32, 0.05, teeth_show=1.0, tongue_up=0.1)),
        ("viseme_nn",  mouth_pose(0.24,  0.08, 0.05, teeth_show=0.5, tongue_up=0.8)),
        ("viseme_RR",  mouth_pose(0.34, -0.18, 0.55, teeth_show=0.4, tongue_up=0.5)),
        ("jawOpen",         mouth_pose(1.00, -0.04, 0.05, teeth_show=0.9, tongue_up=0.0)),
        ("eyeBlinkLeft",    blink(lid_l, lash_l)),
        ("eyeBlinkRight",   blink(lid_r, lash_r)),
        ("mouthSmileLeft",  smooth_smile(1.0)),
        ("mouthSmileRight", smooth_smile(-1.0)),
        ("browInnerUp",     {idx: mathutils.Vector((0.0, 0.0, 0.017 * s)) for idx in (brow_l | brow_r)}),
    ]
    report: dict[str, float] = {}
    for kname, deltas in keys:
        kb = obj.shape_key_add(name=kname, from_mix=False)
        kb.value = 0.0
        mx = 0.0
        for idx, d in deltas.items():
            kb.data[idx].co = basis.data[idx].co + d
            mx = max(mx, d.length)
        report[kname] = round(mx, 5)
    return report


# ---------------------------------------------------------------------------
# Build Oryon_Bot (clip-free glossy white Astro chibi bot + glowing cyan ^ ^ eyes!)
# ---------------------------------------------------------------------------

def _build_chibi_bot(spec: dict) -> tuple[bpy.types.Object, bpy.types.Object, dict]:
    arm_obj, sk = _build_armature(spec["name"], spec["height"], build=1.0, chibi=True)
    h = sk["h"]
    m_white = _make_mat("Bot_White", spec["body_white"], roughness=0.14, metallic=0.06, coat=0.85, spec=0.6)
    m_dark = _make_mat("Bot_Dark", spec["joint_dark"], roughness=0.34, metallic=0.42)
    m_visor = _make_mat("Bot_Visor", spec["visor_black"], roughness=0.04, metallic=0.15, coat=1.0, spec=0.85)
    m_cyan = _make_mat("Bot_Cyan", spec["accent"], roughness=0.08, emission=spec["accent"], emit_strength=spec["accent_emit"])

    mb = MeshBuilder(spec["name"])
    head_c = mathutils.Vector((0, 0, h * 0.72))
    rx, ry, rz = h * 0.258, h * 0.228, h * 0.225
    # Glossy white rounded Astro helmet
    mb.add_sphere(head_c, rx, ry, rz, m_white, "Head", 32, 20)
    # Mathematically conformal dark glass visor shell strictly OUTSIDE the white ellipsoid (ZERO white clipping!)
    mb.add_sphere_cap_patch(
        head_c, rx, ry, rz, offset=h * 0.008,
        yaw_half=0.72, pitch_half=0.52, pitch_offset=-0.03,
        mat=m_visor, bone="Head", nx=28, nz=18, oval=True,
    )
    # Glowing cyan happy curved ^ ^ eyes sitting strictly proud of visor!
    for sgn, side in ((1.0, "L"), (-1.0, "R")):
        yaw_c = sgn * 0.31
        pts = []
        for i in range(9):
            t = (i / 8.0) * 2.0 - 1.0  # -1..1
            yaw = yaw_c + t * 0.16
            pitch = 0.08 + 0.105 * (1.0 - t * t)
            cp = math.cos(pitch)
            pts.append(head_c + mathutils.Vector((
                math.sin(yaw) * cp * (rx + h * 0.017),
                -math.cos(yaw) * cp * (ry + h * 0.017),
                math.sin(pitch) * (rz + h * 0.017),
            )))
        mb.add_ribbon_tube(pts, [(h * 0.013, h * 0.009)] * len(pts), m_cyan, {"Head": 1.0}, segs=8, ridge=0.0, point_tip=False, tag=f"bot_eye_{side}")
        # Ear headphone rings + cyan glow + cute tilted antennas!
        mb.add_sphere(head_c + mathutils.Vector((sgn * rx * 0.99, 0, 0)), h * 0.038, h * 0.078, h * 0.078, m_white, "Head", 16, 10)
        mb.add_sphere(head_c + mathutils.Vector((sgn * rx * 1.08, 0, 0)), h * 0.018, h * 0.050, h * 0.050, m_cyan, "Head", 14, 8)
        mb.add_ribbon_tube([head_c + mathutils.Vector((sgn * rx * 1.02, 0.01 * h, h * 0.06)),
                            head_c + mathutils.Vector((sgn * rx * 1.15, 0.03 * h, h * 0.18))],
                           [(0.011 * h, 0.011 * h), (0.008 * h, 0.008 * h)], m_white, {"Head": 1.0}, segs=8, ridge=0.0, point_tip=False)
        mb.add_sphere(head_c + mathutils.Vector((sgn * rx * 1.16, 0.032 * h, h * 0.185)), 0.014 * h, 0.014 * h, 0.014 * h, m_cyan, "Head", 10, 8)

    # Glowing cyan happy curved smile mouth ribbon on visor!
    mpts = []
    for i in range(9):
        t = (i / 8.0) * 2.0 - 1.0
        yaw = t * 0.24
        pitch = -0.24 + 0.065 * (t * t)
        cp = math.cos(pitch)
        mpts.append(head_c + mathutils.Vector((
            math.sin(yaw) * cp * (rx + h * 0.017),
            -math.cos(yaw) * cp * (ry + h * 0.017),
            math.sin(pitch) * (rz + h * 0.017),
        )))
    mb.add_ribbon_tube(mpts, [(h * 0.011, h * 0.008)] * len(mpts), m_cyan, {"Head": 1.0}, segs=8, ridge=0.0, point_tip=False, tag="bot_mouth")

    # Rounded sleek Astro torso + dark neck collar + glowing cyan chest core
    mb.add_loft([
        (mathutils.Vector((0, 0, h * 0.23)), h * 0.125, h * 0.105, {"Hips": 0.9, "Spine": 0.1}),
        (mathutils.Vector((0, 0, h * 0.38)), h * 0.165, h * 0.135, {"Chest": 1.0}),
        (mathutils.Vector((0, 0, h * 0.50)), h * 0.115, h * 0.100, {"Chest": 0.8, "Neck": 0.2}),
    ], segs=24, mat=m_white)
    mb.add_loft([
        (mathutils.Vector((0, 0, h * 0.49)), h * 0.110, h * 0.095, {"Neck": 1.0}),
        (mathutils.Vector((0, 0, h * 0.53)), h * 0.105, h * 0.090, {"Neck": 1.0}),
    ], segs=20, mat=m_dark)
    mb.add_sphere(mathutils.Vector((0, -h * 0.135, h * 0.39)), h * 0.044, h * 0.018, h * 0.044, m_cyan, "Chest", 16, 10)

    # Rounded stubby Astro limbs & rounded pill boots grounded at Z=0!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        mb.add_sphere(mathutils.Vector((sgn * h * 0.185, 0, h * 0.42)), h * 0.048, h * 0.048, h * 0.048, m_dark, f"UpperArm.{side}", 14, 10)
        mb.add_ribbon_tube(
            [mathutils.Vector((sgn * h * 0.21, 0, h * 0.40)),
             mathutils.Vector((sgn * h * 0.26, -0.02 * h, h * 0.25))],
            [(h * 0.046, h * 0.046), (h * 0.050, h * 0.050)], m_white, {f"UpperArm.{side}": 0.5, f"LowerArm.{side}": 0.5}, segs=14, ridge=0.0, point_tip=False,
        )
        mb.add_sphere(mathutils.Vector((sgn * h * 0.26, -0.02 * h, h * 0.22)), h * 0.048, h * 0.042, h * 0.052, m_white, f"Hand.{side}", 14, 10)
        mb.add_loft([
            (mathutils.Vector((sgn * h * 0.10, 0, h * 0.25)), h * 0.056, h * 0.056, {f"Thigh.{side}": 1.0}),
            (mathutils.Vector((sgn * h * 0.10, 0, h * 0.06)), h * 0.054, h * 0.054, {f"Shin.{side}": 1.0}),
        ], segs=16, mat=m_white)
        mb.add_rounded_box(mathutils.Vector((sgn * h * 0.10, -0.028 * h, 0.036)), h * 0.118, h * 0.172, 0.072, m_white, f"Foot.{side}", bevel_frac=0.42, segs=3)

    obj, tags_map = mb.finalize(arm_obj)
    obj.shape_key_add(name="Basis", from_mix=False)
    basis = obj.data.shape_keys.key_blocks["Basis"]
    bm_mouth = tags_map.get("bot_mouth", [])
    bm_eye_l, bm_eye_r = tags_map.get("bot_eye_L", []), tags_map.get("bot_eye_R", [])
    report: dict[str, float] = {}
    mz = head_c.z - rz * 0.24
    ez = head_c.z + rz * 0.14
    for kname, jaw, sx, blink_l, blink_r in (
        ("viseme_sil", 0.0, 1.0, 0.0, 0.0), ("viseme_aa", 0.95, 0.90, 0.0, 0.0), ("viseme_E", 0.48, 1.25, 0.0, 0.0),
        ("viseme_I", 0.28, 1.38, 0.0, 0.0), ("viseme_O", 0.85, 0.56, 0.0, 0.0), ("viseme_U", 0.54, 0.44, 0.0, 0.0),
        ("viseme_PP", 0.05, 0.84, 0.0, 0.0), ("viseme_FF", 0.22, 1.12, 0.0, 0.0), ("viseme_TH", 0.34, 1.04, 0.0, 0.0),
        ("viseme_DD", 0.36, 1.05, 0.0, 0.0), ("viseme_kk", 0.55, 0.95, 0.0, 0.0), ("viseme_CH", 0.30, 0.78, 0.0, 0.0),
        ("viseme_SS", 0.24, 1.22, 0.0, 0.0), ("viseme_nn", 0.26, 1.05, 0.0, 0.0), ("viseme_RR", 0.36, 0.82, 0.0, 0.0),
        ("jawOpen", 1.00, 0.96, 0.0, 0.0), ("eyeBlinkLeft", 0.0, 1.0, 1.0, 0.0), ("eyeBlinkRight", 0.0, 1.0, 0.0, 1.0),
        ("mouthSmileLeft", 0.15, 1.18, 0.0, 0.0), ("mouthSmileRight", 0.15, 1.18, 0.0, 0.0), ("browInnerUp", 0.1, 1.05, 0.0, 0.0),
    ):
        kb = obj.shape_key_add(name=kname, from_mix=False); kb.value = 0.0
        mx = 0.0
        for idx in bm_mouth:
            p = basis.data[idx].co
            new_p = mathutils.Vector((p.x * sx, p.y, mz + (p.z - mz) * (1.0 + jaw * 2.2)))
            kb.data[idx].co = new_p; mx = max(mx, (new_p - p).length)
        for idxs, bl in ((bm_eye_l, blink_l), (bm_eye_r, blink_r)):
            if bl > 0.0:
                for idx in idxs:
                    p = basis.data[idx].co
                    new_p = mathutils.Vector((p.x, p.y, ez + (p.z - ez) * 0.12))
                    kb.data[idx].co = new_p; mx = max(mx, (new_p - p).length)
        report[kname] = round(mx, 5)
    return arm_obj, obj, report


# ---------------------------------------------------------------------------
# Build Oryon_Shadow (draped Gothic hood + glowing violet V-runes & slanted eyes!)
# ---------------------------------------------------------------------------

def _build_shadow_hood(spec: dict) -> tuple[bpy.types.Object, bpy.types.Object, dict]:
    arm_obj, sk = _build_armature(spec["name"], spec["height"], build=1.10, chibi=False)
    h, s = sk["h"], sk["s"]
    m_cloak = _make_mat("Shadow_Cloak", spec["cloak_main"], roughness=0.78, spec=0.22)
    m_void = _make_mat("Shadow_Void", spec["skin"], roughness=0.98, spec=0.05)
    m_rune = _make_mat("Shadow_Rune", spec["cloak_trim"], roughness=0.14, emission=spec["cloak_trim"], emit_strength=spec["accent_emit"] * 0.65)
    m_eye = _make_mat("Shadow_Eye", spec["accent"], roughness=0.04, emission=spec["accent"], emit_strength=spec["accent_emit"])

    mb = MeshBuilder(spec["name"])
    # Flowing billowing layered cloak silhouette
    mb.add_loft([
        (mathutils.Vector((0, 0.02 * s, 0.04 * s)),  0.42 * s, 0.34 * s, {"Hips": 1.0}),
        (mathutils.Vector((0, 0.01 * s, h * 0.28)),  0.34 * s, 0.28 * s, {"Hips": 1.0}),
        (mathutils.Vector((0, 0.00,     h * 0.54)),  0.24 * s, 0.21 * s, {"Hips": 0.6, "Spine": 0.4}),
        (mathutils.Vector((0, 0.00,     h * 0.74)),  0.29 * s, 0.24 * s, {"Chest": 1.0}),
        (mathutils.Vector((0, 0.02 * s, h * 0.85)),  0.20 * s, 0.19 * s, {"Neck": 0.5, "Head": 0.5}),
    ], segs=26, mat=m_cloak)
    # Draped wide shoulder mantle + pointed Gothic overhanging OPEN hood!
    mb.add_open_coat_shell([
        (mathutils.Vector((0, 0.02 * s, h * 0.65)), 0.34 * s, 0.29 * s, {"Chest": 1.0}),
        (mathutils.Vector((0, 0.02 * s, h * 0.80)), 0.27 * s, 0.24 * s, {"Chest": 0.8, "Neck": 0.2}),
    ], segs=22, front_gap_rad=0.46, thickness=0.018 * s, mat=m_cloak, trim_mat=None)
    mb.add_open_coat_shell([
        (mathutils.Vector((0, 0.03 * s, h * 0.80)), 0.205 * s, 0.225 * s, {"Head": 1.0}),
        (mathutils.Vector((0, 0.01 * s, h * 0.91)), 0.195 * s, 0.22 * s, {"Head": 1.0}),
        (mathutils.Vector((0, 0.07 * s, h * 0.99)), 0.115 * s, 0.14 * s, {"Head": 1.0}),
    ], segs=20, front_gap_rad=0.72, thickness=0.022 * s, mat=m_cloak, trim_mat=None)
    mb.add_sphere(mathutils.Vector((0, 0.01 * s, h * 0.90)), 0.135 * s, 0.145 * s, 0.130 * s, m_void, "Head", 18, 12)
    # Sharp slanted glowing violet eyes shining cleanly out of the dark hood void!
    for sgn, side in ((1.0, "L"), (-1.0, "R")):
        mb.add_ribbon_tube(
            [mathutils.Vector((sgn * 0.026 * s, -0.148 * s, h * 0.892)),
             mathutils.Vector((sgn * 0.078 * s, -0.132 * s, h * 0.912))],
            [(0.015 * s, 0.009 * s), (0.006 * s, 0.005 * s)], m_eye, {"Head": 1.0}, segs=8, ridge=0.0, tag=f"bot_eye_{side}",
        )
    # Sleek violet hood & cloak front trim (no weird crossing X or floating collar triangles!)
    for sgn in (-1.0, 1.0):
        mb.add_ribbon_tube(
            [mathutils.Vector((sgn * 0.125 * s, -0.192 * s, h * 0.80)),
             mathutils.Vector((sgn * 0.148 * s, -0.228 * s, h * 0.62)),
             mathutils.Vector((sgn * 0.175 * s, -0.252 * s, h * 0.36)),
             mathutils.Vector((sgn * 0.225 * s, -0.312 * s, h * 0.09))],
            [(0.009 * s, 0.007 * s)] * 4, m_rune, {"Chest": 0.4, "Spine": 0.3, "Hips": 0.3}, segs=6, ridge=0.0, point_tip=False,
        )
        mb.add_ribbon_tube(
            [mathutils.Vector((sgn * 0.095 * s, -0.165 * s, h * 0.82)),
             mathutils.Vector((sgn * 0.128 * s, -0.155 * s, h * 0.92)),
             mathutils.Vector((0.0, -0.115 * s, h * 1.015))],
            [(0.008 * s, 0.006 * s)] * 3, m_rune, {"Head": 1.0}, segs=6, ridge=0.0, point_tip=False,
        )
    # Shrouded billowing sleeves & dark boots
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        mb.add_loft([
            (mathutils.Vector((sgn * 0.27 * s, 0.0, h * 0.77)), 0.118 * s, 0.118 * s, {f"UpperArm.{side}": 1.0}),
            (mathutils.Vector((sgn * 0.34 * s, -0.04 * s, h * 0.54)), 0.105 * s, 0.105 * s, {f"LowerArm.{side}": 1.0}),
        ], segs=16, mat=m_cloak)
        mb.add_rounded_box(mathutils.Vector((sgn * 0.12 * s, -0.04 * s, 0.045)), 0.115 * s, 0.24 * s, 0.09, m_void, f"Foot.{side}", bevel_frac=0.3)

    obj, tags_map = mb.finalize(arm_obj)
    obj.shape_key_add(name="Basis", from_mix=False)
    basis = obj.data.shape_keys.key_blocks["Basis"]
    report: dict[str, float] = {}
    for kname in (
        "viseme_sil", "viseme_aa", "viseme_E", "viseme_I", "viseme_O", "viseme_U",
        "viseme_PP", "viseme_FF", "viseme_TH", "viseme_DD", "viseme_kk", "viseme_CH",
        "viseme_SS", "viseme_nn", "viseme_RR", "jawOpen", "eyeBlinkLeft", "eyeBlinkRight",
        "mouthSmileLeft", "mouthSmileRight", "browInnerUp",
    ):
        kb = obj.shape_key_add(name=kname, from_mix=False); kb.value = 0.0
        mx = 0.0
        if "Blink" in kname or kname in ("viseme_aa", "viseme_O", "jawOpen"):
            eye_targets = tags_map.get("bot_eye_L", []) if "Left" in kname else (
                tags_map.get("bot_eye_R", []) if "Right" in kname else (tags_map.get("bot_eye_L", []) + tags_map.get("bot_eye_R", []))
            )
            scale_z = 0.15 if "Blink" in kname else 1.65
            ez = h * 0.90
            for idx in eye_targets:
                p = basis.data[idx].co
                np_co = mathutils.Vector((p.x, p.y, ez + (p.z - ez) * scale_z))
                kb.data[idx].co = np_co; mx = max(mx, (np_co - p).length)
        report[kname] = round(mx, 5)
    return arm_obj, obj, report


# ---------------------------------------------------------------------------
# Smooth looping animation clip generator (Blender 5.3 channelbags!)
# ---------------------------------------------------------------------------

def _author_clips(arm_obj: bpy.types.Object) -> list[str]:
    arm_obj.animation_data_create()
    clip_names = []

    def make_clip(name: str, length: int, pose_fn) -> bpy.types.Action:
        act = bpy.data.actions.new(name=f"{arm_obj.name}|{name}")
        act.use_fake_user = True
        arm_obj.animation_data.action = act
        slot = act.slots.new(id_type="OBJECT", name=arm_obj.name)
        arm_obj.animation_data.action_slot = slot
        bag = anim_utils.action_ensure_channelbag_for_slot(act, slot)

        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.scale = (1, 1, 1)

        # Key every frame from smooth periodic trig so seam velocity matches exactly (zero loop dips!)
        frames = list(range(1, length + 1))
        for f in frames:
            bpy.context.scene.frame_set(f)
            phase = 2.0 * math.pi * ((f - 1) / max(1, length - 1))
            pose_fn(arm_obj, phase)
            for pb in arm_obj.pose.bones:
                pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
                if pb.name == "Hips":
                    pb.keyframe_insert("location", frame=f, group=pb.name)
        for fc in bag.fcurves:
            if len(fc.keyframe_points) >= 2:
                fc.keyframe_points[-1].co.y = fc.keyframe_points[0].co.y
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
                fc.update()
        clip_names.append(act.name)
        return act

    def rot(arm, bname: str, rx=0.0, ry=0.0, rz=0.0):
        pb = arm.pose.bones.get(bname)
        if pb:
            pb.rotation_quaternion = mathutils.Euler((rx, ry, rz), "XYZ").to_quaternion()

    def idle_fn(arm, ph):
        s1 = math.sin(ph)
        rot(arm, "Chest", 0.024 * s1, 0, 0)
        rot(arm, "Head", -0.020 * s1, 0, 0.015 * math.sin(ph * 0.5))
        rot(arm, "UpperArm.L", 0.0, 0, 0.05 + 0.018 * s1)
        rot(arm, "UpperArm.R", 0.0, 0, -0.05 - 0.018 * s1)
        rot(arm, "LowerArm.L", -0.10, 0, 0)
        rot(arm, "LowerArm.R", -0.10, 0, 0)

    def walk_fn(arm, ph):
        s1 = math.sin(ph)
        pb_h = arm.pose.bones.get("Hips")
        if pb_h:
            pb_h.location = (0, 0, 0.016 * abs(s1))
        rot(arm, "Chest", 0.04, 0, -0.07 * s1)
        rot(arm, "Thigh.L", 0.42 * s1, 0, 0)
        rot(arm, "Thigh.R", -0.42 * s1, 0, 0)
        rot(arm, "Shin.L", max(0.0, -0.52 * math.cos(ph)), 0, 0)
        rot(arm, "Shin.R", max(0.0, 0.52 * math.cos(ph)), 0, 0)
        rot(arm, "UpperArm.L", -0.34 * s1, 0, 0.06)
        rot(arm, "UpperArm.R", 0.34 * s1, 0, -0.06)
        rot(arm, "LowerArm.L", -0.24, 0, 0)
        rot(arm, "LowerArm.R", -0.24, 0, 0)

    def run_fn(arm, ph):
        s1 = math.sin(ph)
        pb_h = arm.pose.bones.get("Hips")
        if pb_h:
            pb_h.location = (0, 0, 0.038 * abs(s1))
        rot(arm, "Chest", 0.16, 0, -0.11 * s1)
        rot(arm, "Thigh.L", 0.72 * s1, 0, 0)
        rot(arm, "Thigh.R", -0.72 * s1, 0, 0)
        rot(arm, "Shin.L", max(0.0, -0.92 * math.cos(ph)), 0, 0)
        rot(arm, "Shin.R", max(0.0, 0.92 * math.cos(ph)), 0, 0)
        rot(arm, "UpperArm.L", -0.66 * s1, 0, 0.06)
        rot(arm, "UpperArm.R", 0.66 * s1, 0, -0.06)
        rot(arm, "LowerArm.L", -0.82, 0, 0)
        rot(arm, "LowerArm.R", -0.82, 0, 0)

    def talk_fn(arm, ph):
        s1 = math.sin(ph); s2 = math.sin(ph * 2.0)
        rot(arm, "Chest", 0.03 * s1, 0.02 * math.cos(ph), 0.02 * s2)
        rot(arm, "Head", 0.07 * s2, 0.05 * s1, 0.04 * math.cos(ph))
        rot(arm, "UpperArm.R", -0.45 + 0.16 * s2, 0, -0.12)
        rot(arm, "LowerArm.R", -0.65 + 0.25 * s1, 0, 0.12)
        rot(arm, "UpperArm.L", -0.25 + 0.10 * s1, 0, 0.10)
        rot(arm, "LowerArm.L", -0.42 + 0.15 * s2, 0, -0.08)

    def wave_fn(arm, ph):
        w = math.sin(ph * 2.0)
        rot(arm, "Head", 0.0, 0.04 * math.sin(ph), 0.06)
        rot(arm, "UpperArm.R", -0.15, 0, -2.15)
        rot(arm, "LowerArm.R", 0, 0.35 * w, -0.45)

    def work_fn(arm, ph):
        s1 = math.sin(ph * 2.0)
        rot(arm, "Chest", 0.14, 0, 0.04 * s1)
        rot(arm, "Head", 0.16, 0, 0)
        rot(arm, "UpperArm.L", -0.58 + 0.18 * s1, 0, 0.15)
        rot(arm, "UpperArm.R", -0.58 - 0.18 * s1, 0, -0.15)
        rot(arm, "LowerArm.L", -0.70, 0, 0)
        rot(arm, "LowerArm.R", -0.70, 0, 0)

    idle_act = make_clip("Idle", 49, idle_fn)
    make_clip("Walk", 25, walk_fn)
    make_clip("Run", 19, run_fn)
    make_clip("Talk", 49, talk_fn)
    make_clip("Wave", 37, wave_fn)
    make_clip("Work", 41, work_fn)

    arm_obj.animation_data.action = idle_act
    arm_obj.animation_data.action_slot = idle_act.slots[0]
    bpy.context.scene.frame_set(1)
    return clip_names


# ---------------------------------------------------------------------------
# High-contrast AgX Studio Lighting & Preview/Contact-Sheet Renderer
# ---------------------------------------------------------------------------

def _setup_studio(cam_loc: tuple, target: mathutils.Vector, lens: float, res_x: int, res_y: int, key_e: float = 115.0) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = -0.05
    except Exception as exc:
        print(f"[build_oryon_cast] AgX color management unavailable: {exc}")
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA")]:
        bpy.data.objects.remove(o, do_unlink=True)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Studio")
    bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.028, 0.033, 0.048, 1.0)
        bg.inputs["Strength"].default_value = 0.42
    cd = bpy.data.cameras.new("Cam"); cd.lens = lens
    cam = bpy.data.objects.new("Cam", cd); scene.collection.objects.link(cam)
    cam.location = cam_loc
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    for nm, off, e, col, sz in (
        ("Key",  (1.8, -2.5, 1.45), key_e * 1.15, (1.00, 0.94, 0.88), 1.6),
        ("Fill", (-2.3, -1.9, 0.55), key_e * 0.42, (0.76, 0.86, 1.00), 2.2),
        ("RimL", (-1.8,  2.2, 1.55), key_e * 1.05, (0.72, 0.92, 1.00), 1.4),
        ("RimR", ( 1.8,  2.1, 1.45), key_e * 0.95, (0.94, 0.86, 1.00), 1.4),
    ):
        ld = bpy.data.lights.new(nm, type="AREA"); ld.energy = e; ld.color = col; ld.size = sz
        lo = bpy.data.objects.new(nm, ld); scene.collection.objects.link(lo)
        lo.location = (target.x + off[0], target.y + off[1], target.z + off[2])
        lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()


def _pose_hero_stance(arm_obj: bpy.types.Object, role: str) -> None:
    def rot(bn: str, rx=0.0, ry=0.0, rz=0.0):
        pb = arm_obj.pose.bones.get(bn)
        if pb:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = mathutils.Euler((rx, ry, rz), "XYZ").to_quaternion()

    if role == "leader":
        rot("UpperArm.L", -0.52, 0.25, 0.16); rot("LowerArm.L", -1.15, 0.35, -0.35)
        rot("UpperArm.R", -0.58, -0.25, -0.18); rot("LowerArm.R", -1.20, -0.35, 0.35)
        rot("Thigh.L", -0.06, 0, -0.07); rot("Thigh.R", 0.04, 0, 0.07)
    elif role == "confident":
        rot("UpperArm.R", -0.15, 0, -0.45); rot("LowerArm.R", -0.95, 0, 0.55)
        rot("UpperArm.L", 0.04, 0, 0.10); rot("Head", 0, 0, -0.06)
    elif role == "cheerful":
        rot("UpperArm.R", -0.45, 0, -0.32); rot("LowerArm.R", -1.05, 0, 0.18)
        rot("UpperArm.L", 0.05, 0, 0.14); rot("Head", -0.04, 0, 0.08)
    elif role == "playful":
        rot("UpperArm.R", -0.55, 0, -0.82); rot("LowerArm.R", -0.92, 0, 0.28)
        rot("Thigh.L", -0.05, 0, -0.10); rot("Shin.L", 0.14, 0, 0); rot("Head", 0, 0, 0.10)
    elif role == "nyx_pose":
        rot("UpperArm.R", -0.52, 0, -0.78); rot("LowerArm.R", -0.88, 0, 0.28)
        rot("Head", 0.0, 0, -0.08)
    elif role == "heavy":
        rot("UpperArm.L", -0.48, 0.20, 0.18); rot("LowerArm.L", -1.10, 0.28, -0.28)
        rot("UpperArm.R", -0.52, -0.20, -0.18); rot("LowerArm.R", -1.14, -0.28, 0.28)
    elif role == "bot_wave":
        rot("UpperArm.L", -0.25, 0, 1.35); rot("LowerArm.L", 0, 0, 0.45)
    elif role == "elder":
        rot("UpperArm.L", -0.10, 0, 0.10); rot("UpperArm.R", -0.30, 0, -0.12)
        rot("LowerArm.R", -0.55, 0, 0.0)


def _render_char_proofs(spec: dict, obj: bpy.types.Object, out_dir: Path) -> None:
    pv = out_dir / "previews"; pv.mkdir(parents=True, exist_ok=True)
    h = spec["height"]; s = h / 1.76
    _setup_studio((h * 0.44, -h * 2.30, h * 0.54), mathutils.Vector((0, 0, h * 0.48)), 48, 512, 640, key_e=125.0 * max(0.45, s * s))
    bpy.context.scene.render.filepath = str(pv / f"{spec['name']}_fullbody.png")
    bpy.ops.render.render(write_still=True)

    # Close-up face for ALL 10 characters!
    fz = h * (0.72 if spec["archetype"] == "chibi_bot" else (0.90 if spec["archetype"] == "shadow_hood" else 0.905))
    dist = h * (0.86 if spec["archetype"] == "chibi_bot" else (0.48 if spec["archetype"] == "shadow_hood" else 0.34))
    _setup_studio((0.04 * s, -dist, fz + 0.01 * s), mathutils.Vector((0, -0.05 * s, fz - 0.012 * s)), 58, 480, 480, key_e=44.0 * max(0.35, s))
    bpy.context.scene.render.filepath = str(pv / f"{spec['name']}_neutral.png")
    bpy.ops.render.render(write_still=True)

    if spec["id"] in ("hero", "tech_lead", "bot", "sage"):
        kbs = obj.data.shape_keys.key_blocks
        poses = [
            ("viseme_aa", {"viseme_aa": 1.0}),
            ("viseme_E", {"viseme_E": 1.0}),
            ("viseme_I", {"viseme_I": 1.0}),
            ("viseme_O", {"viseme_O": 1.0}),
            ("viseme_U", {"viseme_U": 1.0}),
            ("viseme_PP", {"viseme_PP": 1.0}),
            ("blink_smile", {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "mouthSmileLeft": 1.0, "mouthSmileRight": 1.0}),
        ]
        for tag, vals in poses:
            for k in kbs:
                if k.name != "Basis":
                    k.value = vals.get(k.name, 0.0)
            bpy.context.view_layer.update()
            bpy.context.scene.render.filepath = str(pv / f"{spec['name']}_{tag}.png")
            bpy.ops.render.render(write_still=True)
        for k in kbs:
            if k.name != "Basis":
                k.value = 0.0


def _build_and_export_one(spec: dict, out_dir: Path) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    if spec["archetype"] == "chibi_bot":
        arm_obj, obj, sk_report = _build_chibi_bot(spec)
    elif spec["archetype"] == "shadow_hood":
        arm_obj, obj, sk_report = _build_shadow_hood(spec)
    else:
        arm_obj, obj, sk_report = _build_human(spec)

    clips = _author_clips(arm_obj)
    _render_char_proofs(spec, obj, out_dir)

    bl_dir = out_dir / "blends"; bl_dir.mkdir(parents=True, exist_ok=True)
    ex_dir = out_dir / "exports"; ex_dir.mkdir(parents=True, exist_ok=True)
    blend_path = bl_dir / f"{spec['name']}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True); obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    fbx_path = ex_dir / f"{spec['name']}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=False,
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        use_armature_deform_only=False,
        bake_anim=True,
        bake_anim_use_all_actions=True,
        bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True,
        bake_anim_simplify_factor=0.0,
        path_mode="COPY",
        embed_textures=True,
    )

    glb_path = ex_dir / f"{spec['name']}.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_apply=False,
        export_morph=True,
        export_morph_normal=True,
        export_skins=True,
        export_animations=True,
    )

    tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    nz_sk = sum(1 for k, v in sk_report.items() if k != "viseme_sil" and v > 0.0005)
    return {
        "id": spec["id"], "name": spec["name"], "display": spec["display"],
        "height_m": spec["height"], "tris": tris, "bones": len(arm_obj.data.bones),
        "shape_keys": len(sk_report), "nonzero_shape_keys": nz_sk, "clips": clips,
        "blend": str(blend_path), "fbx": str(fbx_path),
        "fbx_kb": round(fbx_path.stat().st_size / 1024, 1), "glb": str(glb_path),
    }


def _render_group_lineup(out_dir: Path) -> str:
    """Assemble all 10 characters in expressive hero stances matching the uploaded concept sheet!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    placements = [
        ("Oryon_Kai",      (-2.65, -0.45, 0.0),  0.18, "cheerful"),
        ("Oryon_Titan",    (-1.95,  0.50, 0.0),  0.12, "heavy"),
        ("Oryon_Maya",     (-1.35, -0.58, 0.0),  0.10, "playful"),
        ("Oryon_Shadow",   (-0.78,  0.62, 0.0),  0.04, "heavy"),
        ("Oryon_Hero",     ( 0.00, -0.72, 0.0),  0.00, "leader"),
        ("Oryon_TechLead", ( 0.85, -0.35, 0.0), -0.06, "confident"),
        ("Oryon_Sage",     ( 1.65,  0.52, 0.0), -0.08, "elder"),
        ("Oryon_Bot",      ( 1.48, -0.96, 0.0), -0.10, "bot_wave"),
        ("Oryon_Nyx",      ( 2.28, -0.52, 0.0), -0.14, "nyx_pose"),
        ("Oryon_Nova",     ( 2.95,  0.42, 0.0), -0.18, "confident"),
    ]
    for cname, loc, yaw, role in placements:
        fp = out_dir / "blends" / f"{cname}.blend"
        if not fp.exists():
            continue
        with bpy.data.libraries.load(str(fp), link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)
        objs = [o for o in data_to.objects if o is not None and o.type in ("ARMATURE", "MESH")]
        for o in objs:
            bpy.context.scene.collection.objects.link(o)
        for o in objs:
            if o.type == "ARMATURE":
                o.location = loc
                o.rotation_euler = (0.0, 0.0, yaw)
                # Clear idle action so hero stance applies cleanly for the poster lineup!
                if o.animation_data:
                    o.animation_data.action = None
                _pose_hero_stance(o, role)
    bpy.context.view_layer.update()
    _setup_studio((0.05, -8.1, 1.38), mathutils.Vector((0.05, 0.0, 0.94)), 44, 1536, 864, key_e=360.0)
    lineup_path = out_dir / "previews" / "ORYON_CAST_LINEUP.png"
    bpy.context.scene.render.filepath = str(lineup_path)
    bpy.ops.render.render(write_still=True)
    return str(lineup_path)


def _stitch_contact_sheets(out_dir: Path) -> None:
    """Stitch Hero 2x4 viseme proof sheet & 2x5 all-cast face close-up sheet using Blender's built-in image API."""
    pv = out_dir / "previews"

    def make_sheet(paths: list[Path], cols: int, rows: int, tile: int, dst: Path) -> None:
        buf = [0.08] * (cols * tile * rows * tile * 4)
        for idx, p in enumerate(paths):
            if not p.exists():
                continue
            im = bpy.data.images.load(str(p))
            im.scale(tile, tile)
            px = list(im.pixels)
            r_i = rows - 1 - (idx // cols)
            c_i = idx % cols
            for y in range(tile):
                src_off = y * tile * 4
                dst_y = r_i * tile + y
                dst_off = (dst_y * cols * tile + c_i * tile) * 4
                buf[dst_off:dst_off + tile * 4] = px[src_off:src_off + tile * 4]
            bpy.data.images.remove(im)
        out_im = bpy.data.images.new(dst.stem, width=cols * tile, height=rows * tile, alpha=False)
        out_im.pixels.foreach_set(buf)
        out_im.filepath_raw = str(dst)
        out_im.file_format = "PNG"
        out_im.save()
        bpy.data.images.remove(out_im)

    hero_tags = ["neutral", "viseme_aa", "viseme_E", "viseme_I", "viseme_O", "viseme_U", "viseme_PP", "blink_smile"]
    make_sheet([pv / f"Oryon_Hero_{t}.png" for t in hero_tags], 4, 2, 320, pv / "ORYON_HERO_VISEMES.png")
    make_sheet([pv / f"{s['name']}_neutral.png" for s in ROSTER], 5, 2, 280, pv / "ORYON_CAST_CLOSEUPS.png")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=r"C:\Assistant\blender\work\oryon_cast")
    ap.add_argument("--only", default="", help="Optional comma-separated ids")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    only = {x.strip() for x in args.only.split(",") if x.strip()}

    results = []
    for spec in ROSTER:
        if only and spec["id"] not in only:
            continue
        print(f"=== Sculpting {spec['name']} ({spec['display']}) ===")
        res = _build_and_export_one(spec, out_dir)
        results.append(res)
        print(f"DONE {res['name']}: h={res['height_m']}m tris={res['tris']} bones={res['bones']} sk={res['nonzero_shape_keys']}/{res['shape_keys']-1} fbx={res['fbx_kb']}KB")

    lineup = ""
    if not only:
        lineup = _render_group_lineup(out_dir)
        _stitch_contact_sheets(out_dir)
    rep = out_dir / "cast_report.json"
    rep.write_text(json.dumps({"characters": results, "lineup": lineup}, indent=2), encoding="utf-8")
    print(f"LINEUP: {lineup}")
    print(f"WROTE {rep}")


if __name__ == "__main__":
    main()
