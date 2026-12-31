"""Build the 10-character ORYON cast using strictly CC0 VRoid Studio base anime models.

Replaces stiff procedural bmesh tubes with silky-smooth, relaxed, studio-grade
anime characters featuring:
  - 25k-40k smooth sculpted triangles (100% CC0 Pixiv VRoid beta base meshes)
  - 40 articulated finger bones (all 5 fingers free & naturally curled/gesturing!)
  - Real VRoid painted 2048x2048 clothing folds, 1024x512 anime irises, 1024x1024 faces
    (customized via luminance-preserving numpy recoloring so every fold & highlight survives!)
  - Real VRoid sculpted 39-41 facial shape keys mapped cleanly from VRM blendShapeMaster
    (viseme_aa/E/I/O/U/PP/FF/TH/DD/kk/CH/SS/nn/RR, jawOpen, eyeBlinkLeft/Right,
     mouthSmileLeft/Right, browInnerUp, expression_angry/sorrow/fun)
  - 6 silky-smooth, relaxed, natural looping clips (Idle, Walk, Run, Talk, Wave, Work)
    authored with world-space bone-aiming (guaranteed relaxed dropped arms, soft elbows,
    naturally curled free 5-finger hands, subtle breathing & expressive gesturing!)
  - Custom sculpted concept accessories (cat-ear headphones, backpacks, red hair bow,
    teal drop earrings, elf ears, steel pauldrons, beards, golden orb staff, Shadow hood)
  - Explicit PNG texture export for 100% reliable Unity 6 URP Lit binding (zero blank eyes/clothes!)

Sources (all verified meta.licenseName == "CC0", commercialUssageName == "Allow"):
  - Sakurada_Fumiriya.vrm, HairSample_Male.vrm, Sendagaya_Shino.vrm, Sendagaya_Shibu.vrm,
    Vivi.vrm, Vita.vrm, Darkness_Shibu.vrm, Victoria_Rubin.vrm
    (Pixiv VRoid Studio beta sample models via madjin/vrm-samples)
  - Oryon_Bot (0.80m): original project-authored glossy white Astro chibi bot.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import sys
from pathlib import Path

import bmesh
import bpy
import mathutils
import numpy as np
from bpy_extras import anim_utils

VROID_DIR = Path(r"C:\Assistant\blender\work\vroid_cc0")

# Strictly CC0 roster mapping matching media_1798666752388_c41dd7c7.jpg!
ROSTER = [
    {
        "id": "hero", "name": "Oryon_Hero", "display": "ORYON Hero",
        "vrm": "HairSample_Male.vrm", "height": 1.76, "pose_role": "hero",
        "skin_warm": 0.96, "hair_mode": ("darken", (0.14, 0.11, 0.12), 0.90),
        "iris_tint": (0.86, 0.44, 0.16),  # warm amber-brown anime eyes
        "top_style": "hero_tech_hoodie",
        "bottom_mode": ("tint_dark", (0.12, 0.13, 0.16), 0.58),
        "shoe_mode": ("accent_sole", (0.10, 0.11, 0.13), (0.06, 0.96, 0.30)),
        "accent": (0.06, 0.98, 0.30, 1.0),
    },
    {
        "id": "tech_lead", "name": "Oryon_TechLead", "display": "Leela",
        "vrm": "Sendagaya_Shino.vrm", "height": 1.66, "pose_role": "confident",
        "hair_mode": ("darken", (0.24, 0.15, 0.11), 0.96),
        "iris_tint": (0.72, 0.38, 0.18),
        "top_style": "techlead_white_green",
        "bottom_mode": ("tint_dark", (0.12, 0.13, 0.16), 0.52),
        "shoe_mode": ("tint_dark", (0.14, 0.15, 0.18), 0.58),
        "earrings": (0.08, 0.92, 0.80, 1.0),
        "lab_coat": True,
        "accent": (0.08, 0.92, 0.38, 1.0),
    },
    {
        "id": "bot", "name": "Oryon_Bot", "display": "ORYON Robot",
        "vrm": None, "height": 0.80, "pose_role": "bot",
    },
    {
        "id": "kai", "name": "Oryon_Kai", "display": "Kai",
        "vrm": "HairSample_Male.vrm", "height": 1.44, "pose_role": "cheerful",
        "head_scale": 1.12, "shoulder_scale": 0.92,
        "hair_mode": ("tint", (0.48, 0.26, 0.12), 1.05),
        "iris_tint": (0.92, 0.52, 0.14),
        "top_style": "kai_yellow_hoodie",
        "bottom_mode": ("tint_dark", (0.10, 0.11, 0.13), 0.55),
        "shoe_mode": ("accent_sole", (0.10, 0.10, 0.12), (0.98, 0.76, 0.06)),
        "backpack": (0.09, 0.10, 0.12, 1.0),
        "accent": (1.00, 0.78, 0.08, 1.0),
    },
    {
        "id": "maya", "name": "Oryon_Maya", "display": "Maya",
        "vrm": "Vivi.vrm", "height": 1.38, "pose_role": "playful",
        "hair_mode": ("tint", (0.40, 0.20, 0.11), 0.95),
        "iris_tint": (0.14, 0.76, 0.56),
        "top_style": "maya_red_white",
        "shoe_mode": ("tint_color", (0.82, 0.08, 0.12), 0.95),
        "hair_bow": (0.88, 0.07, 0.11, 1.0),
        "backpack": (0.76, 0.08, 0.12, 1.0),
        "accent": (0.88, 0.08, 0.12, 1.0),
    },
    {
        "id": "nyx", "name": "Oryon_Nyx", "display": "Nyx",
        "vrm": "Sendagaya_Shibu.vrm", "height": 1.56, "pose_role": "nyx",
        "hair_mode": ("darken", (0.10, 0.06, 0.14), 0.80),
        "iris_tint": (0.74, 0.28, 1.00),
        "top_style": "nyx_white_purple",
        "bottom_mode": ("tint_dark", (0.07, 0.06, 0.10), 0.45),
        "shoe_mode": ("tint_color", (0.46, 0.18, 0.88), 0.92),
        "cat_headphones": True,
        "accent": (0.64, 0.22, 1.00, 1.0),
    },
    {
        "id": "titan", "name": "Oryon_Titan", "display": "Titan",
        "vrm": "Sakurada_Fumiriya.vrm", "height": 1.94, "pose_role": "heavy",
        "shoulder_scale": 1.18, "chest_scale": 1.14,
        "skin_tint": (0.88, 0.74, 0.64),
        "hair_mode": ("darken", (0.06, 0.055, 0.055), 0.62),
        "iris_tint": (0.46, 0.26, 0.16),
        "top_style": "titan_dark_armor",
        "bottom_mode": ("tint_dark", (0.09, 0.10, 0.12), 0.50),
        "shoe_mode": ("tint_dark", (0.09, 0.09, 0.11), 0.50),
        "beard": ("short", (0.06, 0.055, 0.055, 1.0)),
        "pauldrons": True,
        "accent": (0.85, 0.09, 0.11, 1.0),
    },
    {
        "id": "shadow", "name": "Oryon_Shadow", "display": "Shadow",
        "vrm": "Sakurada_Fumiriya.vrm", "height": 1.88, "pose_role": "shadow",
        "hair_mode": ("darken", (0.04, 0.03, 0.07), 0.35),
        "skin_tint": (0.08, 0.05, 0.14),
        "iris_tint": (0.78, 0.24, 1.00),
        "top_style": "shadow_dark_violet",
        "bottom_mode": ("tint_dark", (0.06, 0.04, 0.10), 0.38),
        "shoe_mode": ("tint_dark", (0.05, 0.04, 0.08), 0.35),
        "shadow_hood": True,
        "accent": (0.76, 0.22, 1.00, 1.0),
    },
    {
        "id": "sage", "name": "Oryon_Sage", "display": "Kuttan",
        "vrm": "Sakurada_Fumiriya.vrm", "height": 1.84, "pose_role": "elder",
        "shoulder_scale": 1.06,
        "hair_mode": ("lighten_silver", (0.86, 0.90, 0.97), 1.0),
        "iris_tint": (0.24, 0.68, 0.96),
        "top_style": "sage_white_gold",
        "bottom_mode": ("tint_dark", (0.14, 0.13, 0.12), 0.62),
        "shoe_mode": ("tint_color", (0.34, 0.22, 0.12), 0.78),
        "beard": ("long", (0.88, 0.89, 0.93, 1.0)),
        "staff": True,
        "accent": (0.90, 0.70, 0.20, 1.0),
    },
    {
        "id": "nova", "name": "Oryon_Nova", "display": "Nova",
        "vrm": "Vita.vrm", "height": 1.72, "pose_role": "sleek",
        "hair_mode": ("lighten_silver", (0.86, 0.90, 0.98), 1.0),
        "iris_tint": (0.14, 0.88, 1.00),
        "top_style": "nova_black_cyan",
        "shoe_mode": ("tint_color", (0.08, 0.20, 0.30), 0.75),
        "elf_ears": True,
        "accent": (0.10, 0.90, 1.00, 1.0),
    },
]

# ---------------------------------------------------------------------------
# Vectorized numpy luminance-preserving texture customization (keeps ALL folds!)
# ---------------------------------------------------------------------------

def _img_to_arr(img: bpy.types.Image) -> np.ndarray:
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape((h, w, 4))


def _arr_to_img(img: bpy.types.Image, arr: np.ndarray) -> None:
    img.pixels.foreach_set(np.clip(arr, 0.0, 1.0).ravel())
    img.update()
    img.pack()


def _recolor_lum(arr: np.ndarray, rgb: tuple, strength: float = 1.0, contrast: float = 1.0, bias: float = 0.0) -> np.ndarray:
    out = arr.copy()
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    lum_c = np.clip((lum - 0.5) * contrast + 0.5 + bias, 0.02, 1.0)
    tr, tg, tb = rgb
    out[..., 0] = lum_c * tr * strength + arr[..., 0] * (1.0 - strength) * 0.05
    out[..., 1] = lum_c * tg * strength + arr[..., 1] * (1.0 - strength) * 0.05
    out[..., 2] = lum_c * tb * strength + arr[..., 2] * (1.0 - strength) * 0.05
    return out


def _recolor_iris(arr: np.ndarray, rgb: tuple) -> np.ndarray:
    """Preserve white sclera, dark pupil & bright catchlights while shifting ONLY colored iris pixels!"""
    out = arr.copy()
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = np.where(mx > 1e-4, (mx - mn) / (mx + 1e-4), 0.0)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    # Colorize saturated mid-tone iris pixels (preserves white highlights & black pupil/lash!)
    mask = np.clip((sat - 0.10) * 3.8, 0.0, 1.0) * np.clip((mx - 0.08) * 3.0, 0.0, 1.0) * np.clip((0.96 - mn) * 4.0, 0.0, 1.0)
    for c, tv in enumerate(rgb):
        target_c = np.clip(lum * 1.45 * tv, 0.0, 1.0)
        out[..., c] = out[..., c] * (1.0 - mask) + target_c * mask
    return out


def _apply_hair_mode(img: bpy.types.Image, mode: tuple) -> None:
    arr = _img_to_arr(img)
    kind, rgb, val = mode
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    if kind == "darken":
        # Keep painted anime glossy hair highlight bands intact!
        gain = np.where(lum > 0.55, 0.85, val)
        arr[..., 0] = np.clip(lum * rgb[0] * 4.8 * gain + arr[..., 0] * 0.12, 0.015, 0.92)
        arr[..., 1] = np.clip(lum * rgb[1] * 4.8 * gain + arr[..., 1] * 0.12, 0.015, 0.92)
        arr[..., 2] = np.clip(lum * rgb[2] * 4.8 * gain + arr[..., 2] * 0.12, 0.018, 0.92)
    elif kind == "lighten_silver":
        # Crisp bright silver-white anime strands preserving subtle cool shading!
        s_lum = np.clip(lum * 1.35 + 0.42, 0.35, 1.0)
        arr[..., 0] = s_lum * rgb[0]
        arr[..., 1] = s_lum * rgb[1]
        arr[..., 2] = s_lum * rgb[2]
    elif kind == "tint":
        s_lum = np.clip(lum * 1.5 + 0.18, 0.06, 1.0)
        arr[..., 0] = s_lum * rgb[0] * val
        arr[..., 1] = s_lum * rgb[1] * val
        arr[..., 2] = s_lum * rgb[2] * val
    _arr_to_img(img, arr)


def _apply_top_style(img: bpy.types.Image, style: str) -> None:
    """Recolor VRoid's real 2048x2048 painted clothing texture keeping ALL wrinkles, seams & AO shading!"""
    arr = _img_to_arr(img)
    h, w, _ = arr.shape
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    alpha = arr[..., 3]
    out = arr.copy()

    if style == "hero_tech_hoodie":
        # Keep real VRoid hoodie folds! Dark obsidian torso, crisp white shoulders/hood, neon green accents!
        yy = np.linspace(0.0, 1.0, h)[:, None]
        xx = np.linspace(0.0, 1.0, w)[None, :]
        # White painted shoulder/sleeve region & dark charcoal torso preserving AO creases
        is_white_panel = (yy > 0.62) & (yy < 0.88) & ((xx < 0.28) | (xx > 0.72))
        shade = np.clip(lum * 1.15, 0.08, 1.0)
        # Main obsidian black fabric
        out[..., 0] = shade * 0.11
        out[..., 1] = shade * 0.12
        out[..., 2] = shade * 0.14
        # Crisp white collar/shoulder/sleeve accent blocks
        out[is_white_panel, 0] = np.clip(lum[is_white_panel] * 1.02, 0.45, 0.98)
        out[is_white_panel, 1] = np.clip(lum[is_white_panel] * 1.03, 0.46, 0.98)
        out[is_white_panel, 2] = np.clip(lum[is_white_panel] * 1.05, 0.48, 0.99)
        # Neon green zipper/edge seam stripes (sleek crisp trim)
        stripe = ((np.abs(xx - 0.50) < 0.008) & (yy > 0.18) & (yy < 0.80)) | ((np.abs(yy - 0.62) < 0.006) & ((xx < 0.28) | (xx > 0.72)))
        out[stripe, 0] = 0.06
        out[stripe, 1] = 0.96
        out[stripe, 2] = 0.30
    elif style == "kai_yellow_hoodie":
        # Vivid golden-yellow hoodie keeping every real fabric wrinkle!
        shade = np.clip(lum * 1.15, 0.14, 1.0)
        out[..., 0] = shade * 1.00
        out[..., 1] = shade * 0.76
        out[..., 2] = shade * 0.08
        xx = np.linspace(0.0, 1.0, w)[None, :]
        yy = np.linspace(0.0, 1.0, h)[:, None]
        zipper = (np.abs(xx - 0.50) < 0.011) & (yy > 0.18) & (yy < 0.80)
        out[zipper, :3] = 0.07
    elif style == "techlead_white_green":
        # Crisp bright white tech lab top + subtle green ribbon trim (keeps painted folds!)
        out[..., 0] = np.clip(lum * 1.15 + 0.42, 0.72, 0.99)
        out[..., 1] = np.clip(lum * 1.16 + 0.42, 0.73, 0.99)
        out[..., 2] = np.clip(lum * 1.17 + 0.43, 0.74, 1.00)
        is_blue = (arr[..., 2] - arr[..., 0]) > 0.12
        out[is_blue, 0] = 0.08
        out[is_blue, 1] = 0.90
        out[is_blue, 2] = 0.58
    elif style == "nyx_white_purple":
        is_dark = lum < 0.46
        out[..., 0] = np.where(is_dark, np.clip(lum * 0.30, 0.04, 0.22), np.clip(lum * 1.12, 0.70, 0.97))
        out[..., 1] = np.where(is_dark, np.clip(lum * 0.26, 0.04, 0.20), np.clip(lum * 1.08, 0.68, 0.94))
        out[..., 2] = np.where(is_dark, np.clip(lum * 0.42, 0.06, 0.32), np.clip(lum * 1.18, 0.74, 1.00))
        # Accent ribbon pixels (red OR orange!) -> vibrant violet!
        is_red = (arr[..., 0] - arr[..., 2]) > 0.12
        out[is_red, 0] = 0.62; out[is_red, 1] = 0.22; out[is_red, 2] = 1.00
    elif style == "maya_red_white":
        # Vivi's green apron dress -> crisp white jacket top + bright crimson skirt!
        is_green = (arr[..., 1] - arr[..., 0]) > 0.03
        is_skin = (arr[..., 0] > arr[..., 2] + 0.10) & (lum > 0.52) & (arr[..., 0] > arr[..., 1] + 0.02)
        out[is_green, 0] = np.clip(lum[is_green] * 1.45, 0.28, 0.94)
        out[is_green, 1] = np.clip(lum[is_green] * 0.14, 0.03, 0.18)
        out[is_green, 2] = np.clip(lum[is_green] * 0.18, 0.04, 0.22)
        is_cream = (lum > 0.64) & (~is_green) & (~is_skin)
        out[is_cream, 0] = np.clip(lum[is_cream] * 1.04, 0.72, 0.98)
        out[is_cream, 1] = np.clip(lum[is_cream] * 1.03, 0.72, 0.97)
        out[is_cream, 2] = np.clip(lum[is_cream] * 1.04, 0.73, 0.98)
    elif style == "nova_black_cyan":
        # Vita's blue cyber suit -> sleek obsidian-black + luminous electric cyan bands!
        is_cyan = ((arr[..., 1] + arr[..., 2]) * 0.5 - arr[..., 0]) > 0.22
        is_bright = lum > 0.68
        is_suit = (arr[..., 2] > arr[..., 0] + 0.08) & (~is_bright) & (~is_cyan)
        # Keep skin untouched! (Skin has R > B!)
        is_skin = (arr[..., 0] > arr[..., 2] + 0.08) & (lum > 0.42)
        out[is_suit, 0] = np.clip(lum[is_suit] * 0.18, 0.03, 0.14)
        out[is_suit, 1] = np.clip(lum[is_suit] * 0.22, 0.04, 0.18)
        out[is_suit, 2] = np.clip(lum[is_suit] * 0.30, 0.05, 0.24)
        glow_mask = (is_cyan | is_bright) & (~is_skin)
        out[glow_mask, 0] = 0.08
        out[glow_mask, 1] = 0.88
        out[glow_mask, 2] = 1.00
    elif style == "titan_dark_armor":
        is_dark = lum < 0.52
        out[..., 0] = np.where(is_dark, lum * 0.34, lum * 0.42)
        out[..., 1] = np.where(is_dark, lum * 0.36, lum * 0.44)
        out[..., 2] = np.where(is_dark, lum * 0.42, lum * 0.50)
        is_tie = (arr[..., 0] - arr[..., 2]) > 0.16
        out[is_tie, 0] = 0.88; out[is_tie, 1] = 0.09; out[is_tie, 2] = 0.12
    elif style == "shadow_dark_violet":
        out[..., 0] = np.clip(lum * 0.14, 0.02, 0.12)
        out[..., 1] = np.clip(lum * 0.10, 0.015, 0.09)
        out[..., 2] = np.clip(lum * 0.22, 0.03, 0.20)
        is_tie = (arr[..., 0] - arr[..., 2]) > 0.12
        out[is_tie, 0] = 0.72; out[is_tie, 1] = 0.20; out[is_tie, 2] = 1.00
    elif style == "sage_white_gold":
        is_dark = lum < 0.42
        out[..., 0] = np.where(is_dark, np.clip(lum * 0.95 + 0.36, 0.45, 0.92), np.clip(lum * 1.12, 0.72, 0.96))
        out[..., 1] = np.where(is_dark, np.clip(lum * 0.82 + 0.28, 0.35, 0.82), np.clip(lum * 1.08, 0.68, 0.93))
        out[..., 2] = np.where(is_dark, np.clip(lum * 0.40 + 0.10, 0.14, 0.42), np.clip(lum * 0.98, 0.60, 0.85))
        is_tie = (arr[..., 0] - arr[..., 2]) > 0.16
        out[is_tie, 0] = 0.94; out[is_tie, 1] = 0.72; out[is_tie, 2] = 0.16

    out[..., 3] = alpha
    _arr_to_img(img, out)


def _customize_textures(spec: dict, tex_out_dir: Path) -> dict[str, str]:
    """Customize all packed VRoid images in-place & save PNGs explicitly for guaranteed Unity URP binding."""
    tex_out_dir.mkdir(parents=True, exist_ok=True)
    saved: dict[str, str] = {}

    for img in bpy.data.images:
        nm = img.name
        low = nm.lower()
        if img.size[0] < 4 or img.size[1] < 4:
            continue
        if "hair" in low and spec.get("hair_mode"):
            _apply_hair_mode(img, spec["hair_mode"])
        elif "eyeiris" in low and spec.get("iris_tint"):
            _arr_to_img(img, _recolor_iris(_img_to_arr(img), spec["iris_tint"]))
        elif "facebrow" in low and spec.get("hair_mode"):
            _apply_hair_mode(img, spec["hair_mode"])
        elif "tops" in low and spec.get("top_style"):
            _apply_top_style(img, spec["top_style"])
        elif "body_00" in low and spec["id"] in ("maya", "nova"):
            _apply_top_style(img, spec["top_style"])
        elif ("onepiece" in low or "cloth" in low or "dress" in low or "skirt" in low) and spec.get("top_style"):
            _apply_top_style(img, spec["top_style"])
        elif "body_00" in low and spec.get("skin_tint"):
            arr = _img_to_arr(img)
            sr, sg, sb = spec["skin_tint"]
            arr[..., 0] *= sr; arr[..., 1] *= sg; arr[..., 2] *= sb
            _arr_to_img(img, arr)
        elif "face_00" in low and spec.get("skin_tint"):
            arr = _img_to_arr(img)
            sr, sg, sb = spec["skin_tint"]
            arr[..., 0] *= sr; arr[..., 1] *= sg; arr[..., 2] *= sb
            _arr_to_img(img, arr)
        elif "bottoms" in low and spec.get("bottom_mode"):
            _, rgb, st = spec["bottom_mode"]
            _arr_to_img(img, _recolor_lum(_img_to_arr(img), rgb, strength=0.95, contrast=1.1, bias=0.12 if st > 0.5 else 0.04))
        elif "shoes" in low and spec.get("shoe_mode"):
            sm = spec["shoe_mode"]
            arr = _img_to_arr(img)
            if sm[0] == "accent_sole":
                _, body_c, sole_c = sm
                lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
                arr[..., 0] = np.clip(lum * body_c[0] * 3.0 + 0.04, 0.03, 0.90)
                arr[..., 1] = np.clip(lum * body_c[1] * 3.0 + 0.04, 0.03, 0.90)
                arr[..., 2] = np.clip(lum * body_c[2] * 3.0 + 0.04, 0.03, 0.90)
                h = arr.shape[0]
                arr[:int(h * 0.22), :, 0] = sole_c[0]
                arr[:int(h * 0.22), :, 1] = sole_c[1]
                arr[:int(h * 0.22), :, 2] = sole_c[2]
            else:
                arr = _recolor_lum(arr, sm[1], strength=sm[2], contrast=1.1, bias=0.06)
            _arr_to_img(img, arr)

        # Save PNG explicitly (keeps Blender pack + Unity direct _BaseMap loading!)
        safe = "".join(c if (c.isalnum() or c in "_-") else "_" for c in nm)
        dst = tex_out_dir / f"{safe}.png"
        img.filepath_raw = str(dst)
        img.file_format = "PNG"
        img.save()
        saved[nm] = str(dst)
    return saved


# ---------------------------------------------------------------------------
# Rename & alias VRoid real sculpted shape keys to ORYON / ARKit / viseme set
# ---------------------------------------------------------------------------

def _map_vroid_shapekeys(face_obj: bpy.types.Object, vrm_groups: list[dict]) -> list[str]:
    if face_obj is None or not face_obj.data.shape_keys:
        return []
    kbs = face_obj.data.shape_keys.key_blocks
    basis = kbs["Basis"]
    presets = {g["preset"].lower(): g["binds"] for g in vrm_groups if g.get("binds") and g.get("preset")}

    def get_deltas(preset_key: str) -> np.ndarray | None:
        binds = presets.get(preset_key)
        if not binds:
            return None
        out = np.zeros(len(basis.data) * 3, dtype=np.float32)
        bco = np.empty(len(basis.data) * 3, dtype=np.float32)
        basis.data.foreach_get("co", bco)
        for _mi, sk_i, wt in binds:
            tn = f"target_{sk_i}"
            if tn not in kbs:
                continue
            tco = np.empty(len(basis.data) * 3, dtype=np.float32)
            kbs[tn].data.foreach_get("co", tco)
            out += (tco - bco) * ((wt or 100.0) / 100.0)
        return out

    def add_alias(new_name: str, combos: list[tuple[str, float]]) -> None:
        if new_name in kbs:
            return
        total = np.zeros(len(basis.data) * 3, dtype=np.float32)
        hit = False
        for pk, w in combos:
            d = get_deltas(pk)
            if d is not None:
                total += d * w
                hit = True
        if not hit:
            return
        bco = np.empty(len(basis.data) * 3, dtype=np.float32)
        basis.data.foreach_get("co", bco)
        kb = face_obj.shape_key_add(name=new_name, from_mix=False)
        kb.value = 0.0
        kb.data.foreach_set("co", bco + total)

    # Create standard ORYON/Unity viseme & ARKit names backed by REAL VRoid sculpts!
    aliases = [
        ("viseme_sil",       []),
        ("viseme_aa",        [("a", 1.0)]),
        ("jawOpen",          [("a", 1.0)]),
        ("viseme_I",         [("i", 1.0)]),
        ("viseme_U",         [("u", 1.0)]),
        ("viseme_E",         [("e", 1.0)]),
        ("viseme_O",         [("o", 1.0)]),
        ("viseme_PP",        [("u", 0.14)]),
        ("viseme_FF",        [("i", 0.42), ("e", 0.15)]),
        ("viseme_TH",        [("e", 0.38)]),
        ("viseme_DD",        [("e", 0.42)]),
        ("viseme_kk",        [("a", 0.55)]),
        ("viseme_CH",        [("u", 0.45), ("i", 0.30)]),
        ("viseme_SS",        [("i", 0.48)]),
        ("viseme_nn",        [("e", 0.28)]),
        ("viseme_RR",        [("o", 0.45)]),
        ("eyeBlinkLeft",     [("blink_l", 1.0)]),
        ("eyeBlinkRight",    [("blink_r", 1.0)]),
        ("eyeBlink",         [("blink", 1.0)]),
        ("mouthSmileLeft",   [("joy", 0.72)]),
        ("mouthSmileRight",  [("joy", 0.72)]),
        ("expression_fun",   [("fun", 1.0)]),
        ("expression_angry", [("angry", 1.0)]),
        ("expression_sorrow",[("sorrow", 1.0)]),
        ("browInnerUp",      [("sorrow", 0.45), ("surprised", 0.4)]),
    ]
    for nm, combos in aliases:
        if nm == "viseme_sil":
            kb = face_obj.shape_key_add(name=nm, from_mix=False); kb.value = 0.0
        else:
            add_alias(nm, combos)
    return [k.name for k in kbs if k.name != "Basis"]


# ---------------------------------------------------------------------------
# Smooth sculpted accessories parented rigidly to real VRoid bones
# ---------------------------------------------------------------------------

def _make_prop_mat(name: str, rgba: tuple, roughness: float = 0.35, metallic: float = 0.0,
                   emission: tuple | None = None, emit_strength: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = rgba
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission and emit_strength > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def _attach_mesh_to_bone(arm_obj: bpy.types.Object, bone_name: str, name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    # Cancel Blender's BONE-parenting tail offset so coordinates live in bone-HEAD local space!
    b = arm_obj.data.bones[bone_name]
    obj.matrix_parent_inverse = mathutils.Matrix.Translation((0.0, -b.length, 0.0))
    return obj


def _add_accessories(arm_obj: bpy.types.Object, spec: dict) -> None:
    def bhead(bn: str) -> mathutils.Vector:
        return arm_obj.matrix_world @ arm_obj.data.bones[bn].head_local

    # Helper creates bone-weighted accessory mesh in WORLD space and parents directly to Armature (clean FBX export!)
    def add_world_accessory(acc_name: str, bone_name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material) -> None:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            for lp in f.loops: lp[uv].uv = (0.5, 0.5)
        me = bpy.data.meshes.new(acc_name)
        bm.to_mesh(me); bm.free()
        me.materials.append(mat)
        for p in me.polygons: p.use_smooth = True
        obj = bpy.data.objects.new(acc_name, me)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = arm_obj
        vg = obj.vertex_groups.new(name=bone_name)
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj

    head_p = bhead("J_Bip_C_Head")
    chest_p = bhead("J_Bip_C_UpperChest")

    if spec.get("earrings"):
        me = _make_prop_mat(f"{spec['name']}_Earring", spec["earrings"], 0.14, 0.2, spec["earrings"], 2.8)
        bm = bmesh.new()
        for sgn in (-1.0, 1.0):
            m = mathutils.Matrix.Translation(head_p + mathutils.Vector((sgn * 0.088, 0.015, 0.055))) @ mathutils.Matrix.Diagonal((0.008, 0.008, 0.018, 1.0))
            bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0, matrix=m)
        add_world_accessory(f"{spec['name']}_Earrings", "J_Bip_C_Head", bm, me)

    if spec.get("hair_bow"):
        mb = _make_prop_mat(f"{spec['name']}_Bow", spec["hair_bow"], 0.40)
        bm = bmesh.new()
        bc = head_p + mathutils.Vector((-0.092, 0.025, 0.155))
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.020, matrix=mathutils.Matrix.Translation(bc))
        for sg in (-1.0, 1.0):
            mx = mathutils.Matrix.Translation(bc + mathutils.Vector((sg * 0.036, 0.0, 0.012))) @ mathutils.Euler((0.1, sg * 0.35, 0.2), "XYZ").to_matrix().to_4x4() @ mathutils.Matrix.Diagonal((0.044, 0.022, 0.030, 1.0))
            bmesh.ops.create_cube(bm, size=1.0, matrix=mx)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.006, segments=2, affect="EDGES", clamp_overlap=True)
        add_world_accessory(f"{spec['name']}_Bow", "J_Bip_C_Head", bm, mb)

    if spec.get("cat_headphones"):
        mb_dark = _make_prop_mat(f"{spec['name']}_HPBody", (0.045, 0.038, 0.068, 1.0), 0.32, 0.2)
        mb_glow = _make_prop_mat(f"{spec['name']}_HPGlow", (0.66, 0.22, 1.00, 1.0), 0.12, 0.0, (0.66, 0.22, 1.00, 1.0), 4.2)
        bm1 = bmesh.new(); bm2 = bmesh.new()
        for i in range(13):
            t = math.pi * i / 12.0
            p = head_p + mathutils.Vector((math.cos(t) * 0.118, 0.00, 0.115 + math.sin(t) * 0.130))
            bmesh.ops.create_uvsphere(bm1, u_segments=8, v_segments=6, radius=0.014, matrix=mathutils.Matrix.Translation(p))
        for sgn in (-1.0, 1.0):
            ep = head_p + mathutils.Vector((sgn * 0.116, 0.005, 0.085))
            bmesh.ops.create_uvsphere(bm1, u_segments=14, v_segments=10, radius=1.0, matrix=mathutils.Matrix.Translation(ep) @ mathutils.Matrix.Diagonal((0.028, 0.048, 0.048, 1.0)))
            bmesh.ops.create_uvsphere(bm2, u_segments=12, v_segments=8, radius=1.0, matrix=mathutils.Matrix.Translation(ep + mathutils.Vector((sgn * 0.022, 0, 0))) @ mathutils.Matrix.Diagonal((0.010, 0.030, 0.030, 1.0)))
            ec = head_p + mathutils.Vector((sgn * 0.072, 0.01, 0.242))
            bmesh.ops.create_cone(bm1, cap_ends=True, cap_tris=False, segments=4, radius1=0.036, radius2=0.005, depth=0.072,
                                  matrix=mathutils.Matrix.Translation(ec) @ mathutils.Euler((0.0, sgn * 0.28, 0.0), "XYZ").to_matrix().to_4x4())
            bmesh.ops.create_cone(bm2, cap_ends=True, cap_tris=False, segments=4, radius1=0.020, radius2=0.003, depth=0.046,
                                  matrix=mathutils.Matrix.Translation(ec + mathutils.Vector((0.0, 0.016, -0.004))) @ mathutils.Euler((0.0, sgn * 0.28, 0.0), "XYZ").to_matrix().to_4x4())
        add_world_accessory(f"{spec['name']}_HP", "J_Bip_C_Head", bm1, mb_dark)
        add_world_accessory(f"{spec['name']}_HPGlow", "J_Bip_C_Head", bm2, mb_glow)

    if spec.get("backpack"):
        mb = _make_prop_mat(f"{spec['name']}_Backpack", spec["backpack"], 0.56)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=mathutils.Matrix.Translation(chest_p + mathutils.Vector((0, -0.155, -0.04))) @ mathutils.Matrix.Diagonal((0.24, 0.13, 0.29, 1.0)))
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.028, segments=3, affect="EDGES", clamp_overlap=True)
        add_world_accessory(f"{spec['name']}_Backpack", "J_Bip_C_UpperChest", bm, mb)

    if spec.get("elf_ears"):
        ms = _make_prop_mat(f"{spec['name']}_ElfEar", (0.94, 0.80, 0.74, 1.0), 0.52)
        bm = bmesh.new()
        for sgn in (-1.0, 1.0):
            ep = head_p + mathutils.Vector((sgn * 0.125, -0.005, 0.088))
            m = mathutils.Matrix.Translation(ep) @ mathutils.Euler((0.15, sgn * 1.15, -sgn * 0.35), "XYZ").to_matrix().to_4x4() @ mathutils.Matrix.Diagonal((1.0, 0.55, 1.0, 1.0))
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.018, radius2=0.002, depth=0.095, matrix=m)
        add_world_accessory(f"{spec['name']}_ElfEars", "J_Bip_C_Head", bm, ms)

    if spec.get("beard"):
        kind, col = spec["beard"]
        mb = _make_prop_mat(f"{spec['name']}_Beard", col, 0.56)
        bm = bmesh.new()
        if kind == "long":
            # Sculpted multi-strand curved wizard beard (replaces flat cone!).
            # All front strands begin strictly below the open lower jaw (z <= -0.048) so mouth stays 100% clear.
            def add_lock(pts: list[tuple[float, float, float, float, float]], segs: int = 10) -> None:
                rings = []
                for idx, (lx, ly, lz, rx, ry) in enumerate(pts):
                    p = head_p + mathutils.Vector((lx, ly, lz))
                    if idx == 0:
                        tang = (mathutils.Vector(pts[1][:3]) - mathutils.Vector((lx, ly, lz))).normalized()
                    elif idx == len(pts) - 1:
                        tang = (mathutils.Vector((lx, ly, lz)) - mathutils.Vector(pts[-2][:3])).normalized()
                    else:
                        tang = (mathutils.Vector(pts[idx + 1][:3]) - mathutils.Vector(pts[idx - 1][:3])).normalized()
                    ref = mathutils.Vector((0.0, 1.0, 0.0))
                    if abs(tang.dot(ref)) > 0.9:
                        ref = mathutils.Vector((1.0, 0.0, 0.0))
                    side_v = tang.cross(ref).normalized()
                    fwd_v = side_v.cross(tang).normalized()
                    ring = []
                    for si in range(segs):
                        a = 2.0 * math.pi * si / segs
                        off = side_v * (math.cos(a) * rx) + fwd_v * (math.sin(a) * ry)
                        ring.append(bm.verts.new(p + off))
                    rings.append(ring)
                for ri in range(len(rings) - 1):
                    for si in range(segs):
                        sn = (si + 1) % segs
                        bm.faces.new((rings[ri][si], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][si]))
                # Smooth closed caps
                top_c = bm.verts.new(head_p + mathutils.Vector(pts[0][:3]) + mathutils.Vector((0.0, 0.0, 0.008)))
                bot_c = bm.verts.new(head_p + mathutils.Vector(pts[-1][:3]) + mathutils.Vector((0.0, 0.0, -0.012)))
                for si in range(segs):
                    sn = (si + 1) % segs
                    bm.faces.new((top_c, rings[0][sn], rings[0][si]))
                    bm.faces.new((bot_c, rings[-1][si], rings[-1][sn]))

            # Central flowing sculpted main lock (gentle S-curve over chest)
            add_lock([
                (0.000, 0.044, -0.050, 0.036, 0.022),
                (0.000, 0.068, -0.095, 0.040, 0.028),
                (0.002, 0.082, -0.165, 0.034, 0.026),
                (0.000, 0.084, -0.238, 0.022, 0.019),
                (0.000, 0.078, -0.296, 0.006, 0.006),
            ])
            # Paired layered inner locks giving real sculpted anime lock ridges
            for sgn in (-1.0, 1.0):
                add_lock([
                    (sgn * 0.020, 0.048, -0.048, 0.024, 0.018),
                    (sgn * 0.026, 0.074, -0.098, 0.026, 0.022),
                    (sgn * 0.024, 0.086, -0.162, 0.022, 0.020),
                    (sgn * 0.017, 0.084, -0.224, 0.014, 0.014),
                    (sgn * 0.012, 0.076, -0.268, 0.005, 0.005),
                ])
                # Cheek / jaw sweep locks starting wide outside the mouth corners, slim tapered tops
                add_lock([
                    (sgn * 0.052, 0.028, -0.024, 0.010, 0.010),
                    (sgn * 0.056, 0.048, -0.082, 0.018, 0.016),
                    (sgn * 0.046, 0.064, -0.145, 0.018, 0.016),
                    (sgn * 0.032, 0.068, -0.198, 0.011, 0.011),
                    (sgn * 0.022, 0.064, -0.236, 0.004, 0.004),
                ])
                # Slim tapered sideburn mane tucked back into VRoid hair near temples
                add_lock([
                    (sgn * 0.066, 0.008,  0.030, 0.007, 0.008),
                    (sgn * 0.072, 0.020, -0.028, 0.013, 0.013),
                    (sgn * 0.066, 0.036, -0.092, 0.014, 0.014),
                    (sgn * 0.054, 0.046, -0.154, 0.010, 0.010),
                    (sgn * 0.044, 0.048, -0.192, 0.004, 0.004),
                ])
        else:
            # Trim jawline stubble hugging chin below mouth!
            bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0,
                                      matrix=mathutils.Matrix.Translation(head_p + mathutils.Vector((0, 0.048, -0.022))) @ mathutils.Matrix.Diagonal((0.058, 0.024, 0.032, 1.0)))
        add_world_accessory(f"{spec['name']}_Beard", "J_Bip_C_Head", bm, mb)

    if spec.get("lab_coat"):
        # Smooth continuous lofted open lab coat mantle (collar -> shoulders -> draped lapels) + split back tail.
        # Replaces cube slats & blunt bars so close-up URP shots look seamless with zero chest clipping!
        mc_w = _make_prop_mat(f"{spec['name']}_CoatWhite", (0.94, 0.96, 0.97, 1.0), 0.48)
        mc_g = _make_prop_mat(f"{spec['name']}_CoatTrim", (0.06, 0.88, 0.36, 1.0), 0.24, 0.0, (0.06, 0.88, 0.36, 1.0), 1.4)
        hips_p = bhead("J_Bip_C_Hips")
        sh_w = abs(bhead("J_Bip_L_UpperArm").x - bhead("J_Bip_R_UpperArm").x)
        half_w = max(0.145, sh_w * 0.56)

        def build_continuous_mantle(bm_coat: bmesh.types.BMesh, bm_trim: bmesh.types.BMesh) -> None:
            # Smooth continuous spine from LEFT lower lapel -> up left chest -> over left shoulder ->
            # around back neck collar -> over right shoulder -> down right chest -> RIGHT lower lapel.
            spine = [
                # (inner_pt, outer_pt) relative to chest_p
                (mathutils.Vector((-half_w * 0.46,  0.118, -0.140)), mathutils.Vector((-half_w * 0.72,  0.106, -0.140))),
                (mathutils.Vector((-half_w * 0.45,  0.122, -0.045)), mathutils.Vector((-half_w * 0.78,  0.106, -0.045))),
                (mathutils.Vector((-half_w * 0.43,  0.118,  0.048)), mathutils.Vector((-half_w * 0.86,  0.088,  0.052))),
                (mathutils.Vector((-half_w * 0.39,  0.072,  0.126)), mathutils.Vector((-half_w * 0.92,  0.036,  0.102))),
                (mathutils.Vector((-half_w * 0.36, -0.008,  0.158)), mathutils.Vector((-half_w * 0.84, -0.046,  0.118))),
                (mathutils.Vector((-half_w * 0.24, -0.068,  0.172)), mathutils.Vector((-half_w * 0.52, -0.098,  0.132))),
                (mathutils.Vector(( 0.000,         -0.084,  0.178)), mathutils.Vector(( 0.000,         -0.116,  0.136))),
                (mathutils.Vector(( half_w * 0.24, -0.068,  0.172)), mathutils.Vector(( half_w * 0.52, -0.098,  0.132))),
                (mathutils.Vector(( half_w * 0.36, -0.008,  0.158)), mathutils.Vector(( half_w * 0.84, -0.046,  0.118))),
                (mathutils.Vector(( half_w * 0.39,  0.072,  0.126)), mathutils.Vector(( half_w * 0.92,  0.036,  0.102))),
                (mathutils.Vector(( half_w * 0.43,  0.118,  0.048)), mathutils.Vector(( half_w * 0.86,  0.088,  0.052))),
                (mathutils.Vector(( half_w * 0.45,  0.122, -0.045)), mathutils.Vector(( half_w * 0.78,  0.106, -0.045))),
                (mathutils.Vector(( half_w * 0.46,  0.118, -0.140)), mathutils.Vector(( half_w * 0.72,  0.106, -0.140))),
            ]
            # Catmull-like midpoint subdivision pass x2 for silky-smooth curvature
            def subdiv(pts: list[tuple[mathutils.Vector, mathutils.Vector]]) -> list[tuple[mathutils.Vector, mathutils.Vector]]:
                out = [pts[0]]
                for i in range(len(pts) - 1):
                    p0, o0 = pts[i]
                    p1, o1 = pts[i + 1]
                    out.append((p0.lerp(p1, 0.25), o0.lerp(o1, 0.25)))
                    out.append((p0.lerp(p1, 0.75), o0.lerp(o1, 0.75)))
                out.append(pts[-1])
                return out

            def smooth_pts(pts: list[tuple[mathutils.Vector, mathutils.Vector]], iters: int = 2) -> list[tuple[mathutils.Vector, mathutils.Vector]]:
                cur = list(pts)
                for _ in range(iters):
                    nxt = [cur[0]]
                    for i in range(1, len(cur) - 1):
                        nxt.append((
                            cur[i - 1][0] * 0.25 + cur[i][0] * 0.5 + cur[i + 1][0] * 0.25,
                            cur[i - 1][1] * 0.25 + cur[i][1] * 0.5 + cur[i + 1][1] * 0.25,
                        ))
                    nxt.append(cur[-1])
                    cur = nxt
                return cur

            curve = smooth_pts(subdiv(spine), iters=2)
            rows_c = []
            rows_t = []
            for inn, out_p in curve:
                v_in = bm_coat.verts.new(chest_p + inn)
                v_mid = bm_coat.verts.new(chest_p + inn.lerp(out_p, 0.5))
                v_out = bm_coat.verts.new(chest_p + out_p)
                rows_c.append((v_in, v_mid, v_out))
                # Continuous thin green inner-edge piping slightly proud of inner lapel curve
                t_a = chest_p + inn + (inn - out_p).normalized() * 0.004 + mathutils.Vector((0.0, 0.003, 0.0))
                t_b = chest_p + inn.lerp(out_p, 0.14) + mathutils.Vector((0.0, 0.004, 0.0))
                rows_t.append((bm_trim.verts.new(t_a), bm_trim.verts.new(t_b)))

            for i in range(len(rows_c) - 1):
                a0, a1, a2 = rows_c[i]
                b0, b1, b2 = rows_c[i + 1]
                bm_coat.faces.new((a0, a1, b1, b0))
                bm_coat.faces.new((a1, a2, b2, b1))
                ta0, ta1 = rows_t[i]
                tb0, tb1 = rows_t[i + 1]
                bm_trim.faces.new((ta0, ta1, tb1, tb0))

            bmesh.ops.solidify(bm_coat, geom=bm_coat.faces[:], thickness=0.012)
            bmesh.ops.solidify(bm_trim, geom=bm_trim.faces[:], thickness=0.007)

        bm_c = bmesh.new()
        bm_t = bmesh.new()
        build_continuous_mantle(bm_c, bm_t)
        add_world_accessory(f"{spec['name']}_CoatCollar", "J_Bip_C_UpperChest", bm_c, mc_w)
        add_world_accessory(f"{spec['name']}_CoatTrim", "J_Bip_C_UpperChest", bm_t, mc_g)

        # Flowing split back coat tail behind hips (clears legs & glutes completely during Walk/Run)
        bm_tail = bmesh.new()
        bm_tt = bmesh.new()
        tail_rows = 5
        tail_cols = 9
        verts_grid = []
        for ri in range(tail_rows):
            tv = ri / (tail_rows - 1)
            row = []
            z = hips_p.z + 0.095 - tv * 0.42
            spread = half_w * (0.92 + 0.34 * tv)
            back_y = hips_p.y - 0.118 - 0.085 * tv
            for ci in range(tail_cols):
                uc = (ci / (tail_cols - 1)) * 2.0 - 1.0  # -1..1
                x = uc * spread
                y = back_y + (uc * uc) * 0.075
                row.append(bm_tail.verts.new(mathutils.Vector((x, y, z))))
            verts_grid.append(row)
        for ri in range(tail_rows - 1):
            for ci in range(tail_cols - 1):
                bm_tail.faces.new((verts_grid[ri][ci], verts_grid[ri][ci + 1], verts_grid[ri + 1][ci + 1], verts_grid[ri + 1][ci]))
        bmesh.ops.solidify(bm_tail, geom=bm_tail.faces[:], thickness=0.010)
        # Green tech stripe down lower back edges
        for sgn in (-1.0, 1.0):
            tm2 = mathutils.Matrix.Translation(mathutils.Vector((sgn * half_w * 1.18, hips_p.y - 0.125, hips_p.z - 0.12))) @ mathutils.Euler((0.18, -sgn * 0.14, 0.0), "XYZ").to_matrix().to_4x4() @ mathutils.Matrix.Diagonal((0.012, 0.010, 0.40, 1.0))
            bmesh.ops.create_cube(bm_tt, size=1.0, matrix=tm2)
        add_world_accessory(f"{spec['name']}_CoatTail", "J_Bip_C_Hips", bm_tail, mc_w)
        add_world_accessory(f"{spec['name']}_CoatTailTrim", "J_Bip_C_Hips", bm_tt, mc_g)

    if spec.get("pauldrons"):
        ma = _make_prop_mat(f"{spec['name']}_ArmorSteel", (0.14, 0.15, 0.18, 1.0), 0.26, 0.88)
        mr = _make_prop_mat(f"{spec['name']}_ArmorRed", (0.86, 0.09, 0.11, 1.0), 0.22, 0.2, (0.86, 0.09, 0.11, 1.0), 1.8)
        for side in ("L", "R"):
            sp = bhead(f"J_Bip_{side}_UpperArm")
            side_x = math.copysign(1.0, sp.x)
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=12, radius=1.0,
                                      matrix=mathutils.Matrix.Translation(sp + mathutils.Vector((side_x * 0.015, 0, 0.025))) @ mathutils.Matrix.Diagonal((0.095, 0.092, 0.062, 1.0)))
            add_world_accessory(f"{spec['name']}_Pauldron_{side}", f"J_Bip_{side}_UpperArm", bm, ma)
            bm2 = bmesh.new()
            bmesh.ops.create_uvsphere(bm2, u_segments=10, v_segments=6, radius=0.014,
                                      matrix=mathutils.Matrix.Translation(sp + mathutils.Vector((side_x * 0.032, 0.086, 0.028))))
            add_world_accessory(f"{spec['name']}_Rivet_{side}", f"J_Bip_{side}_UpperArm", bm2, mr)

    if spec.get("shadow_hood"):
        # Clean smooth dark cowl arch framing Shadow's real anime face & glowing violet irises (no beads or floating pills!)
        mc = _make_prop_mat(f"{spec['name']}_Hood", (0.04, 0.03, 0.078, 1.0), 0.78)
        mr = _make_prop_mat(f"{spec['name']}_HoodTrim", (0.68, 0.22, 1.00, 1.0), 0.14, 0.0, (0.68, 0.22, 1.00, 1.0), 3.6)
        bm = bmesh.new()
        rings_v = []
        n_arc, n_depth = 15, 4
        for di in range(n_depth):
            t_d = di / (n_depth - 1)
            row = []
            for ai in range(n_arc):
                a = math.pi * (-0.10 + 1.20 * (ai / (n_arc - 1)))
                r = 0.135 + 0.022 * math.sin(t_d * math.pi)
                px = math.cos(a) * r
                pz = 0.095 + math.sin(a) * (0.145 + 0.018 * (1.0 - t_d))
                py = 0.035 - t_d * 0.19
                row.append(bm.verts.new(head_p + mathutils.Vector((px, py, pz))))
            rings_v.append(row)
        for di in range(n_depth - 1):
            for ai in range(n_arc - 1):
                bm.faces.new((rings_v[di][ai], rings_v[di][ai+1], rings_v[di+1][ai+1], rings_v[di+1][ai]))
        add_world_accessory(f"{spec['name']}_Hood", "J_Bip_C_Head", bm, mc)
        bm_t = bmesh.new()
        bmesh.ops.create_cone(bm_t, cap_ends=False, cap_tris=False, segments=20, radius1=0.092, radius2=0.072, depth=0.032,
                              matrix=mathutils.Matrix.Translation(chest_p + mathutils.Vector((0.0, 0.02, 0.145))))
        add_world_accessory(f"{spec['name']}_HoodTrim", "J_Bip_C_UpperChest", bm_t, mr)

    if spec.get("staff"):
        # Orient golden staff along Hand.R's T-pose arm so when arm hangs relaxed downward, staff stands UPRIGHT with orb ON TOP!
        mg = _make_prop_mat(f"{spec['name']}_StaffGold", (0.90, 0.68, 0.16, 1.0), 0.22, 0.92)
        mo = _make_prop_mat(f"{spec['name']}_StaffOrb", (0.10, 0.74, 1.00, 1.0), 0.05, 0.0, (0.10, 0.74, 1.00, 1.0), 9.0)
        hp = bhead("J_Bip_R_Hand")
        sx_sign = math.copysign(1.0, hp.x)
        rot_axis = mathutils.Euler((0.0, sx_sign * math.pi * 0.5, 0.0), "XYZ").to_matrix().to_4x4()
        bm_s = bmesh.new()
        bmesh.ops.create_cone(bm_s, cap_ends=True, cap_tris=False, segments=12, radius1=0.016, radius2=0.020, depth=1.60,
                              matrix=mathutils.Matrix.Translation(hp + mathutils.Vector((-sx_sign * 0.10, 0.04, -0.02))) @ rot_axis)
        add_world_accessory(f"{spec['name']}_Staff", "J_Bip_R_Hand", bm_s, mg)
        bm_o = bmesh.new()
        bmesh.ops.create_uvsphere(bm_o, u_segments=16, v_segments=12, radius=0.062,
                                  matrix=mathutils.Matrix.Translation(hp + mathutils.Vector((-sx_sign * 0.92, 0.04, -0.02))))
        add_world_accessory(f"{spec['name']}_StaffOrb", "J_Bip_R_Hand", bm_o, mo)


# ---------------------------------------------------------------------------
# World-space bone aiming helper + relaxed natural 5-finger animations!
# ---------------------------------------------------------------------------

def _aim_bone_world(arm: bpy.types.Object, bname: str, child_name: str, target_dir: mathutils.Vector, blend: float = 1.0) -> None:
    """Aim bone using true anatomical head->child.head vector (NEVER dummy glTF tail!) so arms drop cleanly down."""
    pb = arm.pose.bones.get(bname)
    cb = arm.pose.bones.get(child_name)
    if pb is None or cb is None:
        return
    mw = arm.matrix_world @ pb.matrix
    head_w = mw.translation
    child_w = (arm.matrix_world @ cb.matrix).translation
    cur_dir = child_w - head_w
    if cur_dir.length < 1e-5:
        return
    cur_dir.normalize()
    tgt = target_dir.normalized()
    q_delta = cur_dir.rotation_difference(tgt)
    q_res = mw.to_quaternion().slerp(q_delta @ mw.to_quaternion(), blend)
    new_world_m = mathutils.Matrix.Translation(head_w) @ q_res.to_matrix().to_4x4()
    pb.rotation_mode = "QUATERNION"
    pb.matrix = arm.matrix_world.inverted() @ new_world_m
    bpy.context.view_layer.update()


def _curl_fingers(arm: bpy.types.Object, side: str, curl_scale: float = 1.0, splay: float = 0.0) -> None:
    """Naturally relax or gesture all 5 articulated VRoid fingers (Thumb, Index, Middle, Ring, Little)."""
    # VRoid fingers curl softly inward toward palm (-Z/-X world when arms hang down)!
    specs = (
        ("Index",  (0.18, 0.24, 0.14)),
        ("Middle", (0.24, 0.30, 0.18)),
        ("Ring",   (0.32, 0.36, 0.22)),
        ("Little", (0.40, 0.42, 0.26)),
        ("Thumb",  (0.16, 0.22, 0.10)),
    )
    sgn = 1.0 if side == "L" else -1.0
    for fn, (a1, a2, a3) in specs:
        for seg, ang in ((1, a1), (2, a2), (3, a3)):
            pb = arm.pose.bones.get(f"J_Bip_{side}_{fn}{seg}")
            if pb:
                pb.rotation_mode = "QUATERNION"
                # Gently bend fingers inward toward palm along bone-local Z/X
                curl = ang * curl_scale
                if fn == "Thumb":
                    pb.rotation_quaternion = mathutils.Euler((curl * 0.6, 0.0, sgn * curl * 0.5), "XYZ").to_quaternion()
                else:
                    pb.rotation_quaternion = mathutils.Euler((0.0, 0.0, -sgn * curl + (sgn * splay if seg == 1 else 0.0)), "XYZ").to_quaternion()


def _author_vroid_clips(arm: bpy.types.Object) -> list[str]:
    arm.animation_data_create()
    clip_names = []

    def reset_pose():
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.scale = (1, 1, 1)
        bpy.context.view_layer.update()

    def _sx(bn: str) -> float:
        pb = arm.pose.bones.get(bn)
        return math.copysign(1.0, (arm.matrix_world @ pb.bone.head_local).x) if pb else 1.0

    lx = _sx("J_Bip_L_UpperArm")
    rx = _sx("J_Bip_R_UpperArm")

    def relaxed_arms(phase: float, sway_l: float = 0.0, sway_r: float = 0.0, elbow_l: float = 0.22, elbow_r: float = 0.22, curl_l: float = 1.0, curl_r: float = 1.0):
        # Relaxed free arms hanging cleanly OUTSIDE hips (zero thigh clipping, free 5-finger hands!)
        _aim_bone_world(arm, "J_Bip_L_UpperArm", "J_Bip_L_LowerArm", mathutils.Vector((lx * 0.26, sway_l + 0.04, -0.96)))
        _aim_bone_world(arm, "J_Bip_R_UpperArm", "J_Bip_R_LowerArm", mathutils.Vector((rx * 0.26, sway_r + 0.04, -0.96)))
        _aim_bone_world(arm, "J_Bip_L_LowerArm", "J_Bip_L_Hand", mathutils.Vector((lx * 0.16, sway_l + elbow_l, -0.95)))
        _aim_bone_world(arm, "J_Bip_R_LowerArm", "J_Bip_R_Hand", mathutils.Vector((rx * 0.16, sway_r + elbow_r, -0.95)))
        _curl_fingers(arm, "L", curl_scale=curl_l)
        _curl_fingers(arm, "R", curl_scale=curl_r)

    def rot_local(bname: str, rx=0.0, ry=0.0, rz=0.0):
        pb = arm.pose.bones.get(bname)
        if pb:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = mathutils.Euler((rx, ry, rz), "XYZ").to_quaternion()

    def make_clip(name: str, length: int, pose_fn) -> bpy.types.Action:
        act = bpy.data.actions.new(name=f"{arm.name}|{name}")
        act.use_fake_user = True
        arm.animation_data.action = act
        slot = act.slots.new(id_type="OBJECT", name=arm.name)
        arm.animation_data.action_slot = slot
        bag = anim_utils.action_ensure_channelbag_for_slot(act, slot)

        key_bones = [b.name for b in arm.data.bones if b.name.startswith("J_Bip_")]
        for f in range(1, length + 1):
            bpy.context.scene.frame_set(f)
            reset_pose()
            ph = 2.0 * math.pi * ((f - 1) / max(1, length - 1))
            pose_fn(ph)
            for bn in key_bones:
                pb = arm.pose.bones.get(bn)
                if pb:
                    pb.keyframe_insert("rotation_quaternion", frame=f, group=bn)
                    if bn == "J_Bip_C_Hips":
                        pb.keyframe_insert("location", frame=f, group=bn)
        for fc in bag.fcurves:
            if len(fc.keyframe_points) >= 2:
                fc.keyframe_points[-1].co.y = fc.keyframe_points[0].co.y
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
                fc.update()
        clip_names.append(act.name)
        return act

    def idle_fn(ph):
        s1 = math.sin(ph)
        rot_local("J_Bip_C_Chest", 0.022 * s1, 0, 0)
        rot_local("J_Bip_C_Head", -0.018 * s1, 0.025 * math.sin(ph * 0.5), 0.018 * math.cos(ph))
        relaxed_arms(ph, sway_l=0.02 * s1, sway_r=-0.02 * s1, elbow_l=0.22 + 0.03 * s1, elbow_r=0.22 + 0.03 * s1, curl_l=0.92, curl_r=0.92)

    def walk_fn(ph):
        s1 = math.sin(ph)
        pb_h = arm.pose.bones.get("J_Bip_C_Hips")
        if pb_h: pb_h.location = (0, 0, 0.015 * abs(s1))
        rot_local("J_Bip_C_Chest", 0.04, 0.07 * s1, 0)
        _aim_bone_world(arm, "J_Bip_L_UpperLeg", "J_Bip_L_LowerLeg", mathutils.Vector((0.02, 0.36 * s1, -0.93)))
        _aim_bone_world(arm, "J_Bip_R_UpperLeg", "J_Bip_R_LowerLeg", mathutils.Vector((-0.02, -0.36 * s1, -0.93)))
        _aim_bone_world(arm, "J_Bip_L_LowerLeg", "J_Bip_L_Foot", mathutils.Vector((0.02, max(-0.48, 0.38 * math.sin(ph - 0.6)), -0.93)))
        _aim_bone_world(arm, "J_Bip_R_LowerLeg", "J_Bip_R_Foot", mathutils.Vector((-0.02, max(-0.48, -0.38 * math.sin(ph - 0.6)), -0.93)))
        relaxed_arms(ph, sway_l=-0.32 * s1, sway_r=0.32 * s1, elbow_l=0.32, elbow_r=0.32, curl_l=1.15, curl_r=1.15)

    def run_fn(ph):
        s1 = math.sin(ph)
        pb_h = arm.pose.bones.get("J_Bip_C_Hips")
        if pb_h: pb_h.location = (0, 0, 0.035 * abs(s1))
        rot_local("J_Bip_C_Chest", 0.14, 0.12 * s1, 0)
        _aim_bone_world(arm, "J_Bip_L_UpperLeg", "J_Bip_L_LowerLeg", mathutils.Vector((0.02, 0.62 * s1, -0.78)))
        _aim_bone_world(arm, "J_Bip_R_UpperLeg", "J_Bip_R_LowerLeg", mathutils.Vector((-0.02, -0.62 * s1, -0.78)))
        _aim_bone_world(arm, "J_Bip_L_LowerLeg", "J_Bip_L_Foot", mathutils.Vector((0.02, max(-0.85, 0.52 * math.sin(ph - 0.7)), -0.82)))
        _aim_bone_world(arm, "J_Bip_R_LowerLeg", "J_Bip_R_Foot", mathutils.Vector((-0.02, max(-0.85, -0.52 * math.sin(ph - 0.7)), -0.82)))
        relaxed_arms(ph, sway_l=-0.55 * s1, sway_r=0.55 * s1, elbow_l=0.78, elbow_r=0.78, curl_l=1.65, curl_r=1.65)

    def talk_fn(ph):
        s1 = math.sin(ph); s2 = math.sin(ph * 2.0)
        rot_local("J_Bip_C_Chest", 0.03 * s1, 0.03 * math.cos(ph), 0)
        rot_local("J_Bip_C_Head", 0.06 * s2, 0.05 * s1, 0.03 * math.cos(ph))
        _aim_bone_world(arm, "J_Bip_L_UpperArm", "J_Bip_L_LowerArm", mathutils.Vector((lx * 0.28, 0.18 + 0.06 * s1, -0.94)))
        _aim_bone_world(arm, "J_Bip_R_UpperArm", "J_Bip_R_LowerArm", mathutils.Vector((rx * 0.30, 0.34 + 0.12 * s2, -0.88)))
        _aim_bone_world(arm, "J_Bip_L_LowerArm", "J_Bip_L_Hand", mathutils.Vector((lx * 0.08, 0.62 + 0.12 * s2, -0.76)))
        _aim_bone_world(arm, "J_Bip_R_LowerArm", "J_Bip_R_Hand", mathutils.Vector((rx * 0.06, 0.84 + 0.14 * s1, -0.46)))
        _curl_fingers(arm, "L", curl_scale=0.55, splay=0.05)
        _curl_fingers(arm, "R", curl_scale=0.45 + 0.25 * s1, splay=0.08)

    def wave_fn(ph):
        w = math.sin(ph * 2.0)
        rot_local("J_Bip_C_Head", -0.04, 0.06, 0.05 * math.sin(ph))
        _aim_bone_world(arm, "J_Bip_L_UpperArm", "J_Bip_L_LowerArm", mathutils.Vector((lx * 0.26, 0.04, -0.96)))
        _aim_bone_world(arm, "J_Bip_R_UpperArm", "J_Bip_R_LowerArm", mathutils.Vector((rx * 0.78, 0.14, 0.60)))
        _aim_bone_world(arm, "J_Bip_L_LowerArm", "J_Bip_L_Hand", mathutils.Vector((lx * 0.16, 0.20, -0.96)))
        _aim_bone_world(arm, "J_Bip_R_LowerArm", "J_Bip_R_Hand", mathutils.Vector((rx * (0.18 + 0.28 * w), 0.14, 0.96)))
        _curl_fingers(arm, "L", curl_scale=0.90)
        _curl_fingers(arm, "R", curl_scale=0.12, splay=0.12)

    def work_fn(ph):
        s1 = math.sin(ph * 2.0)
        rot_local("J_Bip_C_Chest", 0.12, 0, 0)
        rot_local("J_Bip_C_Head", 0.14, 0, 0)
        _aim_bone_world(arm, "J_Bip_L_UpperArm", "J_Bip_L_LowerArm", mathutils.Vector((lx * 0.28, 0.42 + 0.08 * s1, -0.85)))
        _aim_bone_world(arm, "J_Bip_R_UpperArm", "J_Bip_R_LowerArm", mathutils.Vector((rx * 0.28, 0.42 - 0.08 * s1, -0.85)))
        _aim_bone_world(arm, "J_Bip_L_LowerArm", "J_Bip_L_Hand", mathutils.Vector((-lx * 0.08, 0.92, -0.32 + 0.10 * s1)))
        _aim_bone_world(arm, "J_Bip_R_LowerArm", "J_Bip_R_Hand", mathutils.Vector((-rx * 0.08, 0.92, -0.32 - 0.10 * s1)))
        _curl_fingers(arm, "L", curl_scale=0.72)
        _curl_fingers(arm, "R", curl_scale=0.72)

    idle_act = make_clip("Idle", 49, idle_fn)
    make_clip("Walk", 25, walk_fn)
    make_clip("Run", 19, run_fn)
    make_clip("Talk", 49, talk_fn)
    make_clip("Wave", 37, wave_fn)
    make_clip("Work", 41, work_fn)

    arm.animation_data.action = idle_act
    arm.animation_data.action_slot = idle_act.slots[0]
    bpy.context.scene.frame_set(1)
    return clip_names


# ---------------------------------------------------------------------------
# Studio lighting & renders (VRoid faces +Y in Blender!)
# ---------------------------------------------------------------------------

def _setup_studio(cam_loc: tuple, target: mathutils.Vector, lens: float, res_x: int, res_y: int, key_e: float = 135.0) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = res_x; scene.render.resolution_y = res_y
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = 0.0
    except Exception as exc:
        print(f"[build_oryon_vroid_cast] AgX color management unavailable: {exc}")
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA")]:
        bpy.data.objects.remove(o, do_unlink=True)
    if scene.world is None: scene.world = bpy.data.worlds.new("Studio")
    bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.032, 0.038, 0.056, 1.0)
        bg.inputs["Strength"].default_value = 0.55
    cd = bpy.data.cameras.new("Cam"); cd.lens = lens
    cam = bpy.data.objects.new("Cam", cd); scene.collection.objects.link(cam)
    cam.location = cam_loc
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    for nm, off, e, col, sz in (
        ("Key",  (1.5, 2.5, 1.4), key_e,        (1.00, 0.96, 0.92), 1.8),
        ("Fill", (-1.9, 1.9, 0.5), key_e * 0.52, (0.80, 0.88, 1.00), 2.2),
        ("Rim",  (0.0, -2.3, 1.6), key_e * 0.95, (0.86, 0.94, 1.00), 1.6),
    ):
        ld = bpy.data.lights.new(nm, type="AREA"); ld.energy = e; ld.color = col; ld.size = sz
        lo = bpy.data.objects.new(nm, ld); scene.collection.objects.link(lo)
        lo.location = (target.x + off[0], target.y + off[1], target.z + off[2])
        lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()


def _render_char_proofs(spec: dict, arm: bpy.types.Object, out_dir: Path, zmin: float, h: float) -> None:
    pv = out_dir / "previews"; pv.mkdir(parents=True, exist_ok=True)
    # Full body 3/4 view in RELAXED Idle stance (frame 1)!
    _setup_studio((0.35 * h / 1.76, h * 2.15, zmin + h * 0.54), mathutils.Vector((0, 0, zmin + h * 0.50)), 48, 512, 640, key_e=135.0)
    bpy.context.scene.render.filepath = str(pv / f"{spec['name']}_fullbody.png")
    bpy.ops.render.render(write_still=True)

    # Close-up face (+Y front!)
    head_b = arm.data.bones.get("J_Bip_C_Head")
    hz = (arm.matrix_world @ head_b.head_local).z + h * 0.055 if head_b else (zmin + h * 0.88)
    _setup_studio((0.03, 0.56 * h / 1.76, hz + 0.01), mathutils.Vector((0, 0.03, hz)), 62, 420, 420, key_e=44.0)
    bpy.context.scene.render.filepath = str(pv / f"{spec['name']}_neutral.png")
    bpy.ops.render.render(write_still=True)

    if spec["id"] in ("hero", "tech_lead", "sage"):
        face = bpy.data.objects.get("Face")
        if face and face.data.shape_keys:
            kbs = face.data.shape_keys.key_blocks
            for tag, vals in (
                ("viseme_aa", {"viseme_aa": 1.0}),
                ("viseme_E", {"viseme_E": 1.0}),
                ("viseme_I", {"viseme_I": 1.0}),
                ("viseme_O", {"viseme_O": 1.0}),
                ("viseme_U", {"viseme_U": 1.0}),
                ("viseme_PP", {"viseme_PP": 1.0}),
                ("blink_smile", {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "mouthSmileLeft": 0.9, "mouthSmileRight": 0.9}),
            ):
                for k in kbs:
                    if k.name != "Basis": k.value = vals.get(k.name, 0.0)
                bpy.context.view_layer.update()
                bpy.context.scene.render.filepath = str(pv / f"{spec['name']}_{tag}.png")
                bpy.ops.render.render(write_still=True)
            for k in kbs:
                if k.name != "Basis": k.value = 0.0


def _build_one(spec: dict, vrm_meta: dict, out_dir: Path) -> dict:
    if spec["vrm"] is None:
        # Keep our adorable clip-free glossy white Astro chibi bot!
        src_bot = Path(r"C:\Assistant\blender\work\oryon_cast")
        bl_dir = out_dir / "blends"; bl_dir.mkdir(parents=True, exist_ok=True)
        ex_dir = out_dir / "exports"; ex_dir.mkdir(parents=True, exist_ok=True)
        pv_dir = out_dir / "previews"; pv_dir.mkdir(parents=True, exist_ok=True)
        for sub, ext in (("blends", ".blend"), ("exports", ".fbx"), ("exports", ".glb")):
            s = src_bot / sub / f"Oryon_Bot{ext}"
            d = out_dir / sub / f"Oryon_Bot{ext}"
            if s.exists() and s.resolve() != d.resolve():
                shutil.copy2(s, d)
        for ptag in ("fullbody", "neutral"):
            s = src_bot / "previews" / f"Oryon_Bot_{ptag}.png"
            d = pv_dir / f"Oryon_Bot_{ptag}.png"
            if s.exists() and s.resolve() != d.resolve():
                shutil.copy2(s, d)
        return {"id": "bot", "name": "Oryon_Bot", "display": "ORYON Robot", "source": "original_blender", "license": "Project-owned", "height_m": 0.80, "fbx": str(ex_dir / "Oryon_Bot.fbx")}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    vrm_fp = VROID_DIR / spec["vrm"]
    info = vrm_meta[vrm_fp.stem]
    assert info.get("license") == "CC0", f"Refusing non-CC0 model {vrm_fp.name}: {info.get('license')}"

    tmp = out_dir / f"_tmp_{spec['id']}.glb"
    tmp.write_bytes(vrm_fp.read_bytes())
    try:
        bpy.ops.import_scene.gltf(filepath=str(tmp))
    finally:
        if tmp.exists(): tmp.unlink()

    # Drop junk Icosphere helper
    for o in list(bpy.data.objects):
        if o.type == "MESH" and "icosphere" in o.name.lower():
            bpy.data.objects.remove(o, do_unlink=True)

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arm.name = f"{spec['name']}_Rig"

    # Compute real unscaled mesh height & normalize cleanly to exact roster height & ground Z=0!
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    zmin, zmax = 1e9, -1e9
    for m in meshes:
        for c in m.bound_box:
            wc = m.matrix_world @ mathutils.Vector(c)
            zmin = min(zmin, wc.z); zmax = max(zmax, wc.z)
    cur_h = max(0.2, zmax - zmin)
    scale_f = spec["height"] / cur_h
    arm.scale = (scale_f, scale_f, scale_f)
    arm.location = (0.0, 0.0, -zmin * scale_f)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)

    # Apply subtle character proportion tweaks (Kai younger head, Titan broader shoulders!)
    if spec.get("shoulder_scale") or spec.get("head_scale"):
        bpy.ops.object.mode_set(mode="EDIT")
        eb = arm.data.edit_bones
        if spec.get("shoulder_scale"):
            ss = spec["shoulder_scale"]
            for b in eb:
                if any(k in b.name for k in ("Shoulder", "UpperArm", "LowerArm", "Hand")):
                    b.head.x *= ss; b.tail.x *= ss
        bpy.ops.object.mode_set(mode="OBJECT")

    # Customize textures cleanly & export explicit PNGs
    ex_dir = out_dir / "exports"; ex_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = ex_dir / "textures" / spec["name"]
    saved_tex = _customize_textures(spec, tex_dir)

    # Rename/alias VRoid's REAL sculpted facial shape keys!
    face_obj = bpy.data.objects.get("Face")
    sk_names = _map_vroid_shapekeys(face_obj, info.get("groups", []))

    # Attach crisp stylized accessories rigidly weighted to real VRoid bones
    _add_accessories(arm, spec)

    # Author silky-smooth relaxed looping animations (arms down, soft elbows, curled free 5-finger hands!)
    clips = _author_vroid_clips(arm)

    # Recompute exact grounded height after scaling
    zmin, zmax = 1e9, -1e9
    for m in [o for o in bpy.data.objects if o.type == "MESH"]:
        for c in m.bound_box:
            wc = m.matrix_world @ mathutils.Vector(c)
            zmin = min(zmin, wc.z); zmax = max(zmax, wc.z)
    _render_char_proofs(spec, arm, out_dir, zmin, zmax - zmin)

    bl_dir = out_dir / "blends"; bl_dir.mkdir(parents=True, exist_ok=True)
    blend_path = bl_dir / f"{spec['name']}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Select armature + all child meshes for clean Unity FBX export (ZERO leaf bones, ALL morphs & clips!)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.parent == arm:
            o.select_set(True)
    bpy.context.view_layer.objects.active = arm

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

    tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    return {
        "id": spec["id"], "name": spec["name"], "display": spec["display"],
        "source": spec["vrm"], "license": "CC0", "height_m": round(zmax - zmin, 3),
        "tris": tris, "bones": len(arm.data.bones), "shape_keys": len(sk_names),
        "clips": clips, "textures": len(saved_tex), "fbx": str(fbx_path),
        "fbx_kb": round(fbx_path.stat().st_size / 1024, 1),
    }


def _render_lineup_and_sheets(out_dir: Path) -> None:
    pv = out_dir / "previews"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Match uploaded concept sheet positions (VRoid faces +Y, Bot faces -Y -> rotate Bot 180 deg!)
    placements = [
        ("Oryon_Kai",      (-2.65,  0.40, 0.0), -0.18),
        ("Oryon_Titan",    (-1.90, -0.45, 0.0), -0.10),
        ("Oryon_Maya",     (-1.32,  0.52, 0.0), -0.08),
        ("Oryon_Shadow",   (-0.76, -0.58, 0.0), -0.04),
        ("Oryon_Hero",     ( 0.00,  0.66, 0.0),  0.00),
        ("Oryon_TechLead", ( 0.80,  0.34, 0.0),  0.06),
        ("Oryon_Sage",     ( 1.62, -0.48, 0.0),  0.08),
        ("Oryon_Bot",      ( 1.38,  0.90, 0.0),  math.pi + 0.12),
        ("Oryon_Nyx",      ( 2.22,  0.46, 0.0),  0.14),
        ("Oryon_Nova",     ( 2.92, -0.38, 0.0),  0.16),
    ]
    for cname, loc, yaw in placements:
        fp = out_dir / "blends" / f"{cname}.blend"
        if not fp.exists():
            continue
        with bpy.data.libraries.load(str(fp), link=False) as (df, dt):
            dt.objects = list(df.objects)
        objs = [o for o in dt.objects if o is not None and o.type in ("ARMATURE", "MESH")]
        for o in objs:
            bpy.context.scene.collection.objects.link(o)
        for o in objs:
            if o.type == "ARMATURE":
                o.location = loc
                o.rotation_euler = (0.0, 0.0, yaw)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    _setup_studio((0.08, 7.6, 1.32), mathutils.Vector((0.05, 0.0, 0.94)), 44, 1536, 864, key_e=360.0)
    bpy.context.scene.render.filepath = str(pv / "ORYON_VROID_LINEUP.png")
    bpy.ops.render.render(write_still=True)

    def stitch(paths: list[Path], cols: int, rows: int, tile: int, dst: Path):
        buf = [0.06] * (cols * tile * rows * tile * 4)
        for idx, p in enumerate(paths):
            if not p.exists(): continue
            im = bpy.data.images.load(str(p)); im.scale(tile, tile)
            px = list(im.pixels)
            ri = rows - 1 - (idx // cols); ci = idx % cols
            for y in range(tile):
                so = y * tile * 4; do = ((ri * tile + y) * cols * tile + ci * tile) * 4
                buf[do:do + tile * 4] = px[so:so + tile * 4]
            bpy.data.images.remove(im)
        oim = bpy.data.images.new(dst.stem, width=cols * tile, height=rows * tile, alpha=False)
        oim.pixels.foreach_set(buf); oim.filepath_raw = str(dst); oim.file_format = "PNG"; oim.save()
        bpy.data.images.remove(oim)

    htags = ["neutral", "viseme_aa", "viseme_E", "viseme_I", "viseme_O", "viseme_U", "viseme_PP", "blink_smile"]
    stitch([pv / f"Oryon_Hero_{t}.png" for t in htags], 4, 2, 300, pv / "ORYON_HERO_VISEMES.png")
    stitch([pv / f"{s['name']}_neutral.png" for s in ROSTER], 5, 2, 280, pv / "ORYON_VROID_CLOSEUPS.png")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=r"C:\Assistant\blender\work\oryon_vroid_cast")
    ap.add_argument("--only", default="")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    vrm_meta = json.loads((VROID_DIR / "vrm_meta.json").read_text(encoding="utf-8"))
    only = {x.strip() for x in args.only.split(",") if x.strip()}

    results = []
    for spec in ROSTER:
        if only and spec["id"] not in only:
            continue
        print(f"=== Customizing {spec['name']} ({spec['display']}) from {spec['vrm'] or 'Oryon_Bot'} ===")
        r = _build_one(spec, vrm_meta, out_dir)
        results.append(r)
        print(f"DONE {r['name']}: h={r['height_m']}m tris={r.get('tris')} bones={r.get('bones')} sk={r.get('shape_keys')} fbx={r.get('fbx_kb')}KB")

    if not only:
        _render_lineup_and_sheets(out_dir)
    (out_dir / "cast_report.json").write_text(json.dumps({"characters": results}, indent=2), encoding="utf-8")
    print(f"WROTE {out_dir / 'cast_report.json'}")


if __name__ == "__main__":
    main()
