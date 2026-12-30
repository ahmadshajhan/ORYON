"""Headless Blender 5.3 pipeline: build 3 REAL distinct Puranadu humans with facial shape keys.

Visual audit caught that Leela.glb/George.glb/Ped_Mike.glb/Ped_Stan.glb are Quaternius MECH ROBOTS!
The 3 real distinct human bases (never touching D:\\3d originals) are:
  - Puranadu_Kuttan (Ped_Male.glb,    1.74m, bearded Kerala coconut farmer, cream cotton & kasavu gold)
  - Puranadu_Leela  (Ped_Female.glb,  1.65m, Kerala village host, warm emerald & gold sari-inspired outfit)
  - Puranadu_Meera  (D:\\3d\\quaternius_cc0-female-character-1349.glb, 1.66m, relay engineer, teal & khaki)

Every character gets:
  - Stray Icosphere helper stripped
  - Clean metric height normalization (exact adult meters, grounded at Z=0, object-scale F-curves cleared)
  - Valid UV layer (Smart UV Project if missing)
  - 21 real deforming facial shape keys (15 speech visemes + jawOpen + left/right blink + smile + browInnerUp)
  - Smooth looping `Talk` gesture clip authored in Blender 5.3 channelbags
  - Loop seam closure on Idle/Walk/Run/Talk
  - Full-body 3/4 + close-up facial expression PNG proofs (neutral, jawOpen, viseme_O, blink_smile)
  - Unity-ready FBX (no leaf bones, no bake_space_transform, shape keys preserved) + GLB side-by-side

Run:
    blender --background --factory-startup --python tools/blender/build_puranadu_characters.py -- \
        --out-dir C:\\Assistant\\blender\\work\\puranadu
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import mathutils
from bpy_extras import anim_utils

CHARACTER_SPECS = [
    {
        "id": "kuttan",
        "name": "Puranadu_Kuttan",
        "source": r"C:\OryonUnity\Assets\ThirdParty\NPCs\Ped_Male.glb",
        "target_height": 1.74,
        "palette": {
            "Skin":       (0.46, 0.27, 0.16, 1.0),
            "Shirt":      (0.92, 0.90, 0.82, 1.0),  # Crisp Kerala cotton cream
            "Pants":      (0.86, 0.82, 0.70, 1.0),  # Kasavu off-white mundu tone
            "TieTexture": (0.76, 0.56, 0.14, 1.0),  # Kasavu gold border accent
            "Details":    (0.30, 0.20, 0.12, 1.0),  # Warm brown belt/sandals
            "Hair":       (0.58, 0.56, 0.54, 1.0),  # Distinguished silver-grey elder hair/beard
        },
        "source_licence": "Quaternius CC0 (Ped_Male.glb)",
    },
    {
        "id": "leela",
        "name": "Puranadu_Leela",
        "source": r"C:\OryonUnity\Assets\ThirdParty\NPCs\Ped_Female.glb",
        "target_height": 1.65,
        "palette": {
            "Skin":    (0.48, 0.29, 0.17, 1.0),
            "Shirt":   (0.10, 0.44, 0.28, 1.0),     # Kerala emerald blouse/tunic
            "Pants":   (0.84, 0.68, 0.24, 1.0),     # Warm kasavu gold lower drape
            "Details": (0.72, 0.48, 0.12, 1.0),
            "Hair":    (0.035, 0.025, 0.020, 1.0),  # Dark natural hair (replaces pink streak)
            "HairBase":(0.035, 0.025, 0.020, 1.0),
            "Shoes":   (0.24, 0.15, 0.09, 1.0),
            "Socks":   (0.75, 0.62, 0.36, 1.0),
            "Belt":    (0.68, 0.48, 0.14, 1.0),
        },
        "source_licence": "Quaternius CC0 (Ped_Female.glb / quaternius_cc0-female-character-1348.glb)",
    },
    {
        "id": "meera",
        "name": "Puranadu_Meera",
        "source": r"D:\3d\quaternius_cc0-female-character-1349.glb",
        "target_height": 1.66,
        "palette": {
            "Skin":     (0.50, 0.30, 0.18, 1.0),
            "Shirt":    (0.08, 0.38, 0.48, 1.0),    # Deep teal relay engineer shirt
            "Pants":    (0.28, 0.24, 0.19, 1.0),    # Utility khaki trousers
            "Shoes":    (0.12, 0.09, 0.07, 1.0),
            "Socks":    (0.76, 0.74, 0.70, 1.0),
            "Hair":     (0.04, 0.03, 0.022, 1.0),
            "HairBase": (0.04, 0.03, 0.022, 1.0),
        },
        "source_licence": "Quaternius CC0 (quaternius_cc0-female-character-1349.glb)",
    },
]


def _gaussian(d: float, sigma: float) -> float:
    if sigma <= 1e-6:
        return 0.0
    t = d / sigma
    return math.exp(-0.5 * t * t)


def _strip_helper_meshes() -> None:
    for obj in [o for o in list(bpy.data.objects) if o.type == "MESH" and "icosphere" in o.name.lower()]:
        bpy.data.objects.remove(obj, do_unlink=True)


def _find_main_mesh_and_arm() -> tuple[bpy.types.Object, bpy.types.Object]:
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if not meshes or not arms:
        raise RuntimeError(f"Expected mesh + armature, got meshes={len(meshes)} arms={len(arms)}")
    return max(meshes, key=lambda o: len(o.data.vertices)), arms[0]


def _ensure_uv(mesh_obj: bpy.types.Object) -> bool:
    if len(mesh_obj.data.uv_layers) > 0:
        return False
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    return True


def _restyle_materials(spec: dict, mesh_obj: bpy.types.Object) -> list[str]:
    palette = spec.get("palette", {})
    mat_names = []
    for mat in mesh_obj.data.materials:
        if not mat:
            continue
        mat_names.append(mat.name)
        if not getattr(mat, "node_tree", None):
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        low = mat.name.lower()
        if "roughness" in bsdf.inputs and not bsdf.inputs["Roughness"].is_linked:
            bsdf.inputs["Roughness"].default_value = 0.25 if "eye" in low else (0.58 if "hair" in low else 0.74)
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.65 if "eye" in low else 0.35
        # Match exact or substring key in palette so Leela's hair/outfit mats all update cleanly!
        chosen = palette.get(mat.name)
        if chosen is None:
            for k, col in palette.items():
                if k.lower() in low and "eye" not in low:
                    chosen = col
                    break
        if chosen is not None:
            col_in = bsdf.inputs.get("Base Color")
            if col_in:
                for lnk in list(col_in.links):
                    mat.node_tree.links.remove(lnk)
                col_in.default_value = chosen
    return mat_names


def _compute_world_bounds(mesh_obj: bpy.types.Object) -> tuple[mathutils.Vector, mathutils.Vector]:
    deps = bpy.context.evaluated_depsgraph_get()
    eo = mesh_obj.evaluated_get(deps)
    me = eo.to_mesh()
    mw = eo.matrix_world
    xs, ys, zs = [], [], []
    for v in me.vertices:
        w = mw @ v.co
        xs.append(w.x); ys.append(w.y); zs.append(w.z)
    eo.to_mesh_clear()
    return mathutils.Vector((min(xs), min(ys), min(zs))), mathutils.Vector((max(xs), max(ys), max(zs)))


def _compute_face_landmarks(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> dict:
    hi = mesh_obj.vertex_groups["Head"].index
    head_pts: list[tuple[int, mathutils.Vector]] = []
    eye_vset: set[int] = set()
    eye_idxs = {i for i, m in enumerate(mesh_obj.data.materials) if m and "eye" in m.name.lower()}
    for p in mesh_obj.data.polygons:
        if p.material_index in eye_idxs:
            eye_vset.update(p.vertices)

    eye_pts: list[mathutils.Vector] = []
    for v in mesh_obj.data.vertices:
        if any(g.group == hi and g.weight > 0.30 for g in v.groups):
            wco = mesh_obj.matrix_world @ v.co
            head_pts.append((v.index, wco))
            if v.index in eye_vset:
                eye_pts.append(wco)

    xs = [p.x for _, p in head_pts]
    ys = [p.y for _, p in head_pts]
    zs = [p.z for _, p in head_pts]
    hw = max(xs) - min(xs)
    hd = max(ys) - min(ys)
    hh = max(zs) - min(zs)

    eye_z = sum(p.z for p in eye_pts) / len(eye_pts)
    eye_y = min(p.y for p in eye_pts)
    eye_cx = (max(p.x for p in eye_pts) + min(p.x for p in eye_pts)) * 0.5
    eye_sep = max((max(p.x for p in eye_pts) - min(p.x for p in eye_pts)) * 0.5 * 0.62, hw * 0.14)
    # Slightly lower mouth_z so the mouth sits anatomically below the mustache/nose bridge (not under the nose!)
    mouth_z = eye_z - hh * 0.295
    mouth_y = eye_y
    brow_z = eye_z + hh * 0.105

    return {
        "head_indices": [idx for idx, _ in head_pts],
        "eye_vset": eye_vset,
        "head_cx": eye_cx,
        "head_min_z": min(zs),
        "head_max_z": max(zs),
        "head_w": hw,
        "head_d": hd,
        "head_h": hh,
        "eye_z": eye_z,
        "eye_y": eye_y,
        "eye_sep": eye_sep,
        "mouth_z": mouth_z,
        "mouth_y": mouth_y,
        "brow_z": brow_z,
    }


def _add_facial_shapekeys(mesh_obj: bpy.types.Object, lm: dict) -> dict[str, float]:
    """Create 21 real deforming facial shape keys aligned directly to the character's head/eyes."""
    if mesh_obj.data.shape_keys is None:
        mesh_obj.shape_key_add(name="Basis", from_mix=False)
    basis = mesh_obj.data.shape_keys.key_blocks["Basis"]
    mw = mesh_obj.matrix_world
    inv_mw = mw.inverted()
    head_indices: list[int] = lm["head_indices"]
    eye_vset: set[int] = lm["eye_vset"]

    cx, ez, ey, esep = lm["head_cx"], lm["eye_z"], lm["eye_y"], lm["eye_sep"]
    mz, my, bz = lm["mouth_z"], lm["mouth_y"], lm["brow_z"]
    hw, hd, hh = lm["head_w"], lm["head_d"], lm["head_h"]
    u = hw

    base_world = {idx: mw @ basis.data[idx].co for idx in head_indices}

    def mouth_delta(jaw_drop: float, width_scale: float, pucker: float, lip_part: float, upper_lift: float = 0.0) -> dict[int, mathutils.Vector]:
        deltas: dict[int, mathutils.Vector] = {}
        for idx in head_indices:
            if idx in eye_vset:
                continue
            p = base_world[idx]
            if p.y > my + hd * 0.42:
                continue
            front_w = _gaussian(p.y - my, hd * 0.34)
            dx = p.x - cx
            dz_m = p.z - mz
            jaw_w = 0.0
            if dz_m < hh * 0.06 and p.z >= lm["head_min_z"] + hh * 0.02:
                below_t = max(0.0, min(1.0, (mz + hh * 0.05 - p.z) / max(1e-4, hh * 0.24)))
                jaw_w = math.sin(below_t * math.pi * 0.5) * _gaussian(dx, hw * 0.34) * front_w
            lip_w = _gaussian(dx, hw * 0.20) * _gaussian(dz_m, hh * 0.095) * front_w
            mx_d = dx * width_scale * lip_w * 0.70
            my_d = (-pucker * u * 0.095) * lip_w + (jaw_drop * u * 0.038) * jaw_w
            mz_d = (-jaw_drop * u * 0.165) * jaw_w + (-lip_part * u * 0.052 if dz_m < 0 else (upper_lift * u * 0.038)) * lip_w
            if abs(mx_d) + abs(my_d) + abs(mz_d) > 1e-6:
                deltas[idx] = mathutils.Vector((mx_d, my_d, mz_d))
        return deltas

    def blink_delta(side_sign: float) -> dict[int, mathutils.Vector]:
        deltas: dict[int, mathutils.Vector] = {}
        ecx = cx + side_sign * esep
        for idx in head_indices:
            if idx in eye_vset:
                continue
            p = base_world[idx]
            if p.y > ey + hd * 0.25:
                continue
            w = _gaussian(p.x - ecx, hw * 0.145) * _gaussian(p.y - ey, hd * 0.20)
            if w < 0.04:
                continue
            dz = p.z - ez
            if -hh * 0.015 <= dz <= hh * 0.115:
                lid = _gaussian(dz - hh * 0.045, hh * 0.052) * w
                deltas[idx] = mathutils.Vector((0.0, -u * 0.010 * lid, -u * 0.068 * lid))
            elif -hh * 0.08 <= dz < -hh * 0.015:
                lid = _gaussian(dz + hh * 0.04, hh * 0.038) * w
                deltas[idx] = mathutils.Vector((0.0, -u * 0.004 * lid, u * 0.020 * lid))
        return deltas

    def smile_delta(side_sign: float) -> dict[int, mathutils.Vector]:
        deltas: dict[int, mathutils.Vector] = {}
        corner_x = cx + side_sign * (hw * 0.14)
        for idx in head_indices:
            if idx in eye_vset:
                continue
            p = base_world[idx]
            if p.y > my + hd * 0.30:
                continue
            w = _gaussian(p.x - corner_x, hw * 0.12) * _gaussian(p.z - mz, hh * 0.095) * _gaussian(p.y - my, hd * 0.24)
            if w > 0.04:
                deltas[idx] = mathutils.Vector((side_sign * u * 0.058 * w, u * 0.016 * w, u * 0.068 * w))
        return deltas

    def brow_up_delta() -> dict[int, mathutils.Vector]:
        deltas: dict[int, mathutils.Vector] = {}
        for idx in head_indices:
            if idx in eye_vset:
                continue
            p = base_world[idx]
            if p.y > ey + hd * 0.26:
                continue
            w = _gaussian(p.x - cx, hw * 0.19) * _gaussian(p.z - bz, hh * 0.075) * _gaussian(p.y - ey, hd * 0.22)
            if w > 0.04:
                deltas[idx] = mathutils.Vector((0.0, -u * 0.010 * w, u * 0.075 * w))
        return deltas

    # Add subtle front-face dark mouth accent strip (weighted 100% to Head) for readable lip-sync on stylized faces
    mouth_front_y = min(
        (base_world[i].y for i in head_indices if i not in eye_vset and abs(base_world[i].x - cx) < hw * 0.12 and abs(base_world[i].z - mz) < hh * 0.08),
        default=my,
    )
    mouth_mat = bpy.data.materials.new(name="MouthInner")
    mbsdf = next((n for n in mouth_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if mbsdf:
        mbsdf.inputs["Base Color"].default_value = (0.10, 0.032, 0.030, 1.0)
        mbsdf.inputs["Roughness"].default_value = 0.88
    mesh_obj.data.materials.append(mouth_mat)
    mouth_mat_idx = len(mesh_obj.data.materials) - 1
    mouth_start_idx = len(mesh_obj.data.vertices)
    m_w = hw * 0.145
    m_h_rest = hh * 0.0085
    my_off = mouth_front_y - hw * 0.012
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    ring_verts = []
    segs = 12
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        vx = cx + math.cos(ang) * m_w
        # Slight pleasant smile arc upward at outer corners
        vz = mz + math.sin(ang) * m_h_rest + (math.cos(ang) ** 2) * hh * 0.005
        vy = my_off + (abs(math.cos(ang)) * hw * 0.018)
        co_local = inv_mw @ mathutils.Vector((vx, vy, vz))
        ring_verts.append(bm.verts.new(co_local))
    face = bm.faces.new(ring_verts)
    face.material_index = mouth_mat_idx
    bm.to_mesh(mesh_obj.data)
    bm.free()
    hi_grp = mesh_obj.vertex_groups["Head"]
    mouth_indices = list(range(mouth_start_idx, len(mesh_obj.data.vertices)))
    hi_grp.add(mouth_indices, 1.0, "REPLACE")
    # Rebuild Basis after adding mouth verts
    if mesh_obj.data.shape_keys is not None:
        bpy.ops.object.select_all(action="DESELECT")
        mesh_obj.select_set(True)
        bpy.context.view_layer.objects.active = mesh_obj
        bpy.ops.object.shape_key_remove(all=True)
    mesh_obj.shape_key_add(name="Basis", from_mix=False)
    basis = mesh_obj.data.shape_keys.key_blocks["Basis"]
    mouth_base_world = {idx: mw @ basis.data[idx].co for idx in mouth_indices}

    def mouth_inner_delta(jaw_drop: float, width_scale: float, lip_part: float) -> dict[int, mathutils.Vector]:
        md: dict[int, mathutils.Vector] = {}
        sx = max(0.45, 1.0 + width_scale * 0.65)
        open_z = max(0.0, jaw_drop * hh * 0.026 + lip_part * hh * 0.012)
        for idx in mouth_indices:
            p = mouth_base_world[idx]
            dx = p.x - cx
            dz = p.z - mz
            new_x = cx + dx * sx
            new_z = mz + (dz * (1.0 + open_z / max(1e-4, m_h_rest))) - jaw_drop * hh * 0.006
            md[idx] = mathutils.Vector((new_x - p.x, -u * 0.004 * jaw_drop, new_z - p.z))
        return md

    def _merge(d1: dict[int, mathutils.Vector], d2: dict[int, mathutils.Vector]) -> dict[int, mathutils.Vector]:
        out = dict(d1)
        out.update(d2)
        return out

    key_specs = [
        ("viseme_sil", {}),
        ("viseme_aa", _merge(mouth_delta(0.95, -0.05, 0.05, 0.75, 0.25), mouth_inner_delta(0.95, -0.05, 0.75))),
        ("viseme_E",  _merge(mouth_delta(0.44,  0.40,-0.08, 0.45, 0.18), mouth_inner_delta(0.44,  0.40, 0.45))),
        ("viseme_I",  _merge(mouth_delta(0.22,  0.54,-0.12, 0.32, 0.14), mouth_inner_delta(0.22,  0.54, 0.32))),
        ("viseme_O",  _merge(mouth_delta(0.72, -0.45, 0.80, 0.52, 0.12), mouth_inner_delta(0.72, -0.45, 0.52))),
        ("viseme_U",  _merge(mouth_delta(0.36, -0.58, 1.00, 0.28, 0.05), mouth_inner_delta(0.36, -0.58, 0.28))),
        ("viseme_PP", mouth_delta(0.04, -0.12, 0.30, -0.25, -0.15)),
        ("viseme_FF", _merge(mouth_delta(0.14,  0.18, 0.16, 0.20, 0.35), mouth_inner_delta(0.14,  0.18, 0.20))),
        ("viseme_TH", _merge(mouth_delta(0.26,  0.12, 0.05, 0.35, 0.20), mouth_inner_delta(0.26,  0.12, 0.35))),
        ("viseme_DD", _merge(mouth_delta(0.30,  0.15, 0.00, 0.32, 0.15), mouth_inner_delta(0.30,  0.15, 0.32))),
        ("viseme_kk", _merge(mouth_delta(0.50,  0.05, 0.00, 0.40, 0.12), mouth_inner_delta(0.50,  0.05, 0.40))),
        ("viseme_CH", _merge(mouth_delta(0.22, -0.32, 0.60, 0.30, 0.18), mouth_inner_delta(0.22, -0.32, 0.30))),
        ("viseme_SS", _merge(mouth_delta(0.16,  0.46,-0.05, 0.25, 0.12), mouth_inner_delta(0.16,  0.46, 0.25))),
        ("viseme_nn", _merge(mouth_delta(0.20,  0.08, 0.05, 0.22, 0.10), mouth_inner_delta(0.20,  0.08, 0.22))),
        ("viseme_RR", _merge(mouth_delta(0.28, -0.24, 0.50, 0.30, 0.10), mouth_inner_delta(0.28, -0.24, 0.30))),
        ("jawOpen",         _merge(mouth_delta(1.08, -0.08, 0.00, 0.82, 0.20), mouth_inner_delta(1.08, -0.08, 0.82))),
        ("eyeBlinkLeft",    blink_delta(side_sign=1.0)),
        ("eyeBlinkRight",   blink_delta(side_sign=-1.0)),
        ("mouthSmileLeft",  smile_delta(side_sign=1.0)),
        ("mouthSmileRight", smile_delta(side_sign=-1.0)),
        ("browInnerUp",     brow_up_delta()),
    ]

    max_offsets: dict[str, float] = {}
    for kname, deltas in key_specs:
        kb = mesh_obj.shape_key_add(name=kname, from_mix=False)
        kb.value = 0.0
        mx = 0.0
        for idx, dworld in deltas.items():
            ref_co = mouth_base_world[idx] if idx in mouth_base_world else base_world[idx]
            target_local = inv_mw @ (ref_co + dworld)
            diff = (target_local - basis.data[idx].co).length
            kb.data[idx].co = target_local
            if diff > mx:
                mx = diff
        max_offsets[kname] = round(float(mx), 5)
    return max_offsets


def _strip_object_scale_fcurves(arm_obj: bpy.types.Object) -> int:
    """Remove any object-level scale keyframes on the armature so height normalization holds across all clips."""
    removed = 0
    for act in bpy.data.actions:
        for slot in act.slots:
            bag = anim_utils.action_get_channelbag_for_slot(act, slot)
            if bag is None:
                continue
            for fc in list(bag.fcurves):
                if fc.data_path == "scale":
                    bag.fcurves.remove(fc)
                    removed += 1
    return removed


def _ensure_talk_action(arm_obj: bpy.types.Object) -> str:
    """Create a smooth looping Talk gesture clip in Blender 5.3 channelbags."""
    idle = next((a for a in bpy.data.actions if "idle" in a.name.lower() and "jump" not in a.name.lower()), None)
    talk = idle.copy() if idle else bpy.data.actions.new(name=f"{arm_obj.name}|Talk")
    talk.name = f"{arm_obj.name}|Talk"
    talk.use_fake_user = True
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    arm_obj.animation_data.action = talk
    slot = talk.slots[0] if talk.slots else talk.slots.new(id_type="OBJECT", name=arm_obj.name)
    arm_obj.animation_data.action_slot = slot
    bag = anim_utils.action_ensure_channelbag_for_slot(talk, slot)

    for bname, amp_x, amp_y, amp_z, freq in (
        ("Head",       0.075, 0.040, 0.050, 2.0),
        ("Neck",       0.032, 0.018, 0.022, 1.0),
        ("Torso",      0.022, 0.010, 0.018, 1.0),
        ("LowerArm.R", 0.160, 0.065, 0.045, 2.0),
        ("LowerArm.L", 0.095, 0.045, 0.030, 1.0),
    ):
        pb = arm_obj.pose.bones.get(bname)
        if pb is None:
            continue
        pb.rotation_mode = "QUATERNION"
        base_q = pb.rotation_quaternion.copy()
        for frame in (1, 7, 13, 19, 25, 31, 37, 43, 49):
            phase = 2.0 * math.pi * ((frame - 1) / 48.0)
            rx = amp_x * math.sin(phase * freq)
            ry = amp_y * math.sin(phase)
            rz = amp_z * math.cos(phase * freq)
            pb.rotation_quaternion = base_q @ mathutils.Euler((rx, ry, rz), "XYZ").to_quaternion()
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=bname)
    for fc in bag.fcurves:
        if len(fc.keyframe_points) >= 2:
            fc.keyframe_points[-1].co.y = fc.keyframe_points[0].co.y
            fc.update()
    return talk.name


def _close_action_loops() -> list[str]:
    fixed = []
    for act in bpy.data.actions:
        low = act.name.lower()
        if not any(k in low for k in ("idle", "walk", "run", "talk")):
            continue
        if any(ex in low for ex in ("jump", "holding", "tall", "death", "hit", "punch")):
            continue
        for slot in act.slots:
            bag = anim_utils.action_get_channelbag_for_slot(act, slot)
            if bag is None:
                continue
            for fc in bag.fcurves:
                if len(fc.keyframe_points) >= 2:
                    fc.keyframe_points[-1].co.y = fc.keyframe_points[0].co.y
                    fc.update()
        fixed.append(act.name)
    return fixed


def _setup_preview_rig(cam_loc: tuple[float, float, float], target: mathutils.Vector, lens: float, energy: float) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA")]:
        bpy.data.objects.remove(o, do_unlink=True)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("PreviewWorld")
    bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.20, 0.26, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    cam.location = cam_loc
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    for name, offset, en, col in (
        ("Key",  (1.1, -1.6, 0.9), energy,       (1.0, 0.96, 0.90)),
        ("Fill", (-1.3, -1.0, 0.4), energy * 0.45, (0.82, 0.90, 1.0)),
        ("Rim",  (0.0,  1.6, 0.9), energy * 0.70, (1.0, 0.98, 0.92)),
    ):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = en
        ld.color = col
        ld.size = 1.4
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = (target.x + offset[0], target.y + offset[1], target.z + offset[2])
        lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()


def _render_proofs(mesh_obj: bpy.types.Object, out_dir: Path, name: str) -> None:
    """Render full-body 3/4 + close-up face proofs from evaluated world bounds (never between legs!)."""
    bpy.context.view_layer.update()
    mn, mx = _compute_world_bounds(mesh_obj)
    h = mx.z - mn.z
    center = (mn + mx) * 0.5

    # Full-body 3/4 proof
    _setup_preview_rig(
        cam_loc=(center.x + h * 0.55, center.y - h * 2.0, center.z + h * 0.08),
        target=center,
        lens=50,
        energy=140.0,
    )
    scene = bpy.context.scene
    scene.render.filepath = str(out_dir / f"{name}_fullbody.png")
    bpy.ops.render.render(write_still=True)

    # Close-up face proofs (compute directly from evaluated head top!)
    face_target = mathutils.Vector((center.x, mn.y + (mx.y - mn.y) * 0.25, mx.z - h * 0.09))
    _setup_preview_rig(
        cam_loc=(face_target.x + 0.09, face_target.y - 0.62, face_target.z + 0.02),
        target=face_target,
        lens=65,
        energy=75.0,
    )
    kbs = mesh_obj.data.shape_keys.key_blocks
    for tag, vals in (
        ("neutral", {}),
        ("jawOpen", {"jawOpen": 1.0}),
        ("viseme_O", {"viseme_O": 1.0}),
        ("blink_smile", {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "mouthSmileLeft": 1.0, "mouthSmileRight": 1.0}),
    ):
        for k in kbs:
            if k.name != "Basis":
                k.value = vals.get(k.name, 0.0)
        bpy.context.view_layer.update()
        scene.render.filepath = str(out_dir / f"{name}_{tag}.png")
        bpy.ops.render.render(write_still=True)
    for k in kbs:
        if k.name != "Basis":
            k.value = 0.0
    bpy.context.view_layer.update()


def build_character(spec: dict, out_dir: Path) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=spec["source"])
    _strip_helper_meshes()
    mesh_obj, arm_obj = _find_main_mesh_and_arm()
    mesh_obj.name = spec["name"]
    arm_obj.name = f"{spec['name']}_Rig"

    uv_created = _ensure_uv(mesh_obj)
    mats = _restyle_materials(spec, mesh_obj)

    lm = _compute_face_landmarks(mesh_obj, arm_obj)
    max_offsets = _add_facial_shapekeys(mesh_obj, lm)
    removed_scale_fc = _strip_object_scale_fcurves(arm_obj)
    talk_action = _ensure_talk_action(arm_obj)
    closed_loops = _close_action_loops()

    # Keep active action on Idle & frame 1
    bpy.context.scene.frame_set(1)
    idle_act = next((a for a in bpy.data.actions if "idle" in a.name.lower() and "jump" not in a.name.lower()), None)
    if idle_act and arm_obj.animation_data:
        arm_obj.animation_data.action = idle_act
        if idle_act.slots:
            arm_obj.animation_data.action_slot = idle_act.slots[0]

    # Normalize height via clean uniform scale on armature root (no scale F-curves left to override it!)
    bpy.context.view_layer.update()
    mn0, mx0 = _compute_world_bounds(mesh_obj)
    cur_h = max(1e-4, mx0.z - mn0.z)
    scale = spec["target_height"] / cur_h
    arm_obj.scale = (scale, scale, scale)
    arm_obj.location.z -= mn0.z * scale
    bpy.context.view_layer.update()
    mn1, mx1 = _compute_world_bounds(mesh_obj)
    final_h = round(mx1.z - mn1.z, 3)

    # Curate NLA tracks for clean multi-clip export
    for a in bpy.data.actions:
        a.use_fake_user = True
    if arm_obj.animation_data:
        for tr in list(arm_obj.animation_data.nla_tracks):
            arm_obj.animation_data.nla_tracks.remove(tr)
        for a in sorted(bpy.data.actions, key=lambda x: x.name):
            low = a.name.lower()
            if not any(k in low for k in ("idle", "walk", "run", "talk", "clapping", "standing", "sitting", "hello", "wave", "yes", "no")):
                continue
            if any(ex in low for ex in ("tall", "holding", "jump", "death", "punch", "sword")):
                continue
            tr = arm_obj.animation_data.nla_tracks.new()
            tr.name = f"CLIP_{a.name.split('|')[-1]}"
            strip = tr.strips.new(a.name, max(0, int(a.frame_range[0])), a)
            if a.slots:
                strip.action_slot = a.slots[0]
            tr.mute = True

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    preview_dir = out_dir / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    _render_proofs(mesh_obj, preview_dir, spec["name"])

    blend_dir = out_dir / "blends"
    exp_dir = out_dir / "exports"
    blend_dir.mkdir(parents=True, exist_ok=True)
    exp_dir.mkdir(parents=True, exist_ok=True)

    blend_path = blend_dir / f"{spec['name']}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    fbx_path = exp_dir / f"{spec['name']}.fbx"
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

    glb_path = exp_dir / f"{spec['name']}.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_apply=False,
        export_morph=True,
        export_morph_normal=True,
        export_skins=True,
        export_animations=True,
        export_nla_strips=True,
    )

    tris = sum(max(0, len(p.vertices) - 2) for p in mesh_obj.data.polygons)
    nonzero_keys = [k for k, v in max_offsets.items() if k != "viseme_sil" and v > 0.0005]
    return {
        "name": spec["name"],
        "source": spec["source"],
        "licence": spec["source_licence"],
        "blend": str(blend_path),
        "fbx": str(fbx_path),
        "fbx_bytes": fbx_path.stat().st_size,
        "glb": str(glb_path),
        "glb_bytes": glb_path.stat().st_size,
        "tris": tris,
        "height_m": final_h,
        "min_z_m": round(mn1.z, 4),
        "scale_applied": round(scale, 5),
        "removed_scale_fcurves": removed_scale_fc,
        "uv_created": uv_created,
        "materials": mats,
        "shape_key_count": len(max_offsets),
        "nonzero_shape_keys": len(nonzero_keys),
        "max_offsets": max_offsets,
        "talk_action": talk_action,
        "closed_loops": closed_loops,
        "nla_clips": [t.name for t in arm_obj.animation_data.nla_tracks] if arm_obj.animation_data else [],
    }


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=r"C:\Assistant\blender\work\puranadu")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for spec in CHARACTER_SPECS:
        print(f"=== Building {spec['name']} ===")
        res = build_character(spec, out_dir)
        results.append(res)
        print(f"DONE {spec['name']}: h={res['height_m']}m minZ={res['min_z_m']} tris={res['tris']} sk={res['nonzero_shape_keys']}/20 fbx={res['fbx_bytes']//1024}KB clips={len(res['nla_clips'])}")
    rep = out_dir / "characters_report.json"
    rep.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"WROTE {rep}")


if __name__ == "__main__":
    main()
