#!/usr/bin/env python3
"""Blender 3.4.1 headless extractor for H011 《岁华令尹 · 今汐》 (Jinhsi).

Supports .vrm / .glb / .gltf (glTF 2.0) and .fbx:
  1. Imports source model and poses arms into a graceful anime A-pose.
  2. Exports all embedded textures to <out_dir>/raw_tex/.
  3. Maps humanoid skeleton to 14 War3 core bones with parent-chain fallback.
  4. Dynamically classifies every material into semantic groups:
     - face_opaque (face skin, eye white, mouth)
     - face_alpha  (iris, highlight, eyelash, eyeline, brow, eye extra)
     - body_skin   (isolated skin so outfit recoloring never bleeds onto limbs)
     - outfit      (tops, bottoms, dress, shoes, accessories)
     - hair        (hair strands & back hair)
  5. Decimates cleanly preserving UV & material seams, normalizes into War3 space
     (+X=Front, +Y=Left, +Z=Up, feet z=0, height=112), and writes jinhsi_extracted.json.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Dict, List, Optional, Tuple

import bpy
import mathutils

argv = sys.argv
user_args = argv[argv.index("--") + 1 :] if "--" in argv else []
SRC_PATH = Path(user_args[0]).resolve()
OUT_DIR = Path(user_args[1]).resolve()
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_OUT = OUT_DIR / "raw_tex"
TEX_OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = SRC_PATH.suffix.lower()
if ext in (".vrm", ".glb", ".gltf"):
    bpy.ops.import_scene.gltf(filepath=str(SRC_PATH))
elif ext == ".fbx":
    bpy.ops.import_scene.fbx(filepath=str(SRC_PATH))
else:
    raise RuntimeError(f"Unsupported model extension: {ext}")

arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
assert meshes, f"No mesh objects found in {SRC_PATH}"

WAR3_CORE_BONES = [
    "Root",        # 0
    "Hips",        # 1
    "Spine",       # 2
    "Chest",       # 3
    "Head",        # 4
    "HairFlow",    # 5
    "UpperArmL",   # 6
    "LowerArmL",   # 7
    "UpperArmR",   # 8
    "LowerArmR",   # 9
    "UpperLegL",   # 10
    "LowerLegL",   # 11
    "UpperLegR",   # 12
    "LowerLegR",   # 13
]

DIRECT_MAP: Dict[str, int] = {
    "Root": 0,
    "J_Bip_C_Hips": 1,
    "J_Bip_C_Spine": 2,
    "J_Bip_C_Chest": 3,
    "J_Bip_C_UpperChest": 3,
    "J_Bip_C_Neck": 4,
    "J_Bip_C_Head": 4,
    "J_Bip_L_Shoulder": 3,
    "J_Bip_L_UpperArm": 6,
    "J_Bip_L_LowerArm": 7,
    "J_Bip_L_Hand": 7,
    "J_Bip_R_Shoulder": 3,
    "J_Bip_R_UpperArm": 8,
    "J_Bip_R_LowerArm": 9,
    "J_Bip_R_Hand": 9,
    "J_Bip_L_UpperLeg": 10,
    "J_Bip_L_LowerLeg": 11,
    "J_Bip_L_Foot": 11,
    "J_Bip_L_ToeBase": 11,
    "J_Bip_R_UpperLeg": 12,
    "J_Bip_R_LowerLeg": 13,
    "J_Bip_R_Foot": 13,
    "J_Bip_R_ToeBase": 13,
}

# Pose A-pose for VRM/standard humanoid rigs
if arm is not None:
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")

    def pose_arm_world(bone_name: str, world_axis: Tuple[float, float, float], angle_deg: float) -> None:
        pb = arm.pose.bones.get(bone_name)
        if pb is None:
            return
        bpy.context.view_layer.update()
        rot_w = mathutils.Matrix.Rotation(math.radians(angle_deg), 3, mathutils.Vector(world_axis))
        m_cur = pb.matrix.to_3x3()
        m_parent = pb.parent.matrix.to_3x3() if pb.parent else mathutils.Matrix.Identity(3)
        m_rest_local = (
            (pb.bone.parent.matrix_local.to_3x3().inverted() @ pb.bone.matrix_local.to_3x3())
            if pb.bone.parent
            else pb.bone.matrix_local.to_3x3()
        )
        m_target = rot_w @ m_cur
        m_local_rot = m_rest_local.inverted() @ m_parent.inverted() @ m_target
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = m_local_rot.to_quaternion()

    # Graceful poised anime A-pose: arms lowered ~48 deg, elbows slightly forward
    pose_arm_world("J_Bip_L_UpperArm", (0.0, 1.0, 0.0), -48.0)
    pose_arm_world("J_Bip_L_LowerArm", (0.0, 0.0, 1.0), 14.0)
    pose_arm_world("J_Bip_L_LowerArm", (0.0, 1.0, 0.0), -8.0)
    pose_arm_world("J_Bip_R_UpperArm", (0.0, 1.0, 0.0), 48.0)
    pose_arm_world("J_Bip_R_LowerArm", (0.0, 0.0, 1.0), -14.0)
    pose_arm_world("J_Bip_R_LowerArm", (0.0, 1.0, 0.0), 8.0)
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")

# Export embedded textures
exported_images: Dict[str, str] = {}
for im in bpy.data.images:
    if im.size[0] <= 0 or im.size[1] <= 0:
        continue
    safe_name = im.name.replace("/", "_").replace("\\", "_")
    if not safe_name.lower().endswith(".png"):
        safe_name += ".png"
    out_p = TEX_OUT / safe_name
    im.filepath_raw = str(out_p)
    im.file_format = "PNG"
    im.save()
    exported_images[im.name] = safe_name


def resolve_war3_bone(bone_name: str) -> int:
    if bone_name in DIRECT_MAP:
        return DIRECT_MAP[bone_name]
    low = bone_name.lower()
    if "hair" in low:
        if arm is not None:
            b = arm.data.bones.get(bone_name)
            if b is not None and b.parent is not None and "hair" in b.parent.name.lower():
                return 5
        return 4
    # Generic fallback matching for custom FBX/GLB rigs
    for key, idx in (
        ("hips", 1), ("pelvis", 1), ("spine2", 3), ("chest", 3), ("spine", 2),
        ("head", 4), ("neck", 4),
        ("upperarm_l", 6), ("arm_l", 6), ("forearm_l", 7), ("hand_l", 7),
        ("upperarm_r", 8), ("arm_r", 8), ("forearm_r", 9), ("hand_r", 9),
        ("thigh_l", 10), ("upleg_l", 10), ("calf_l", 11), ("leg_l", 11), ("foot_l", 11),
        ("thigh_r", 12), ("upleg_r", 12), ("calf_r", 13), ("leg_r", 13), ("foot_r", 13),
    ):
        if key in low:
            return idx
    if arm is not None:
        b = arm.data.bones.get(bone_name)
        while b is not None:
            if b.name in DIRECT_MAP:
                return DIRECT_MAP[b.name]
            b = b.parent
    return 3


def classify_material(mat_name: str, mesh_name: str) -> str:
    low = mat_name.lower()
    mlow = mesh_name.lower()
    if any(k in low for k in ("eyeiris", "iris", "eyehighlight", "highlight", "eyelash", "eyeline", "brow", "eyeextra", "lash")):
        return "face_alpha"
    if any(k in low for k in ("eyewhite", "facemouth", "mouth", "sclera")) or ("face" in low and "skin" in low):
        return "face_opaque"
    if "hair" in low or "hair" in mlow:
        return "hair"
    if "body" in low and "skin" in low:
        return "body_skin"
    if "skin" in low and "face" not in low:
        return "body_skin"
    if "face" in mlow:
        return "face_opaque"
    return "outfit"


# Compute height & scale into War3 1.27a space (height = 112.0)
depsgraph = bpy.context.evaluated_depsgraph_get()
max_z = -999.0
min_z = 999.0
for obj in meshes:
    eval_obj = obj.evaluated_get(depsgraph)
    me = eval_obj.to_mesh()
    for v in me.vertices:
        p = eval_obj.matrix_world @ v.co
        if p.z > max_z:
            max_z = p.z
        if p.z < min_z:
            min_z = p.z
    eval_obj.to_mesh_clear()

SCALE = 112.0 / max(0.5, (max_z - min_z))


def to_war3(p: mathutils.Vector) -> List[float]:
    # Blender glTF (+Y=Front, -X=Left, +Z=Up) -> War3 MDX (+X=Front, +Y=Left, +Z=Up)
    return [round(p.y * SCALE, 4), round(-p.x * SCALE, 4), round((p.z - min_z) * SCALE, 4)]


PIVOT_SRC: Dict[str, Optional[str]] = {
    "Root": None,
    "Hips": "J_Bip_C_Hips",
    "Spine": "J_Bip_C_Spine",
    "Chest": "J_Bip_C_Chest",
    "Head": "J_Bip_C_Head",
    "HairFlow": "J_Bip_C_Head",
    "UpperArmL": "J_Bip_L_UpperArm",
    "LowerArmL": "J_Bip_L_LowerArm",
    "UpperArmR": "J_Bip_R_UpperArm",
    "LowerArmR": "J_Bip_R_LowerArm",
    "UpperLegL": "J_Bip_L_UpperLeg",
    "LowerLegL": "J_Bip_L_LowerLeg",
    "UpperLegR": "J_Bip_R_UpperLeg",
    "LowerLegR": "J_Bip_R_LowerLeg",
}
DEFAULT_PIVOTS: Dict[str, List[float]] = {
    "Root": [0.0, 0.0, 0.0],
    "Hips": [0.0, 0.0, 56.0],
    "Spine": [0.0, 0.0, 64.0],
    "Chest": [0.0, 0.0, 74.0],
    "Head": [0.0, 0.0, 92.0],
    "HairFlow": [-8.0, 0.0, 98.0],
    "UpperArmL": [0.0, 10.0, 84.0],
    "LowerArmL": [2.0, 16.0, 68.0],
    "UpperArmR": [0.0, -10.0, 84.0],
    "LowerArmR": [2.0, -16.0, 68.0],
    "UpperLegL": [0.0, 6.0, 52.0],
    "LowerLegL": [0.0, 6.0, 28.0],
    "UpperLegR": [0.0, -6.0, 52.0],
    "LowerLegR": [0.0, -6.0, 28.0],
}

pivots: Dict[str, List[float]] = {}
for wname, bname in PIVOT_SRC.items():
    if bname is None:
        pivots[wname] = [0.0, 0.0, 0.0]
    elif arm is not None and bname in arm.pose.bones:
        pb = arm.pose.bones[bname]
        pivots[wname] = to_war3(arm.matrix_world @ pb.head)
    else:
        pivots[wname] = list(DEFAULT_PIVOTS[wname])
pivots["HairFlow"] = [round(pivots["Head"][0] - 8.0, 3), pivots["Head"][1], round(pivots["Head"][2] + 6.0, 3)]


def extract_submeshes(decimate_by_kind: Dict[str, float]) -> List[dict]:
    results: List[dict] = []
    for orig_obj in meshes:
        mlow = orig_obj.name.lower()
        if "face" in mlow:
            ratio = decimate_by_kind.get("face", 0.45)
        elif "hair" in mlow:
            ratio = decimate_by_kind.get("hair", 0.14)
        else:
            ratio = decimate_by_kind.get("body", 0.22)

        dg = bpy.context.evaluated_depsgraph_get()
        eval_obj = orig_obj.evaluated_get(dg)
        me_baked = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=dg)
        tmp_obj = bpy.data.objects.new(orig_obj.name + "_baked", me_baked)
        bpy.context.collection.objects.link(tmp_obj)
        tmp_obj.matrix_world = orig_obj.matrix_world.copy()
        for vg in orig_obj.vertex_groups:
            tmp_obj.vertex_groups.new(name=vg.name)
        for v_idx, v in enumerate(orig_obj.data.vertices):
            for g in v.groups:
                if g.weight > 0.01:
                    tmp_obj.vertex_groups[g.group].add([v_idx], g.weight, "REPLACE")

        if ratio < 0.99:
            dec = tmp_obj.modifiers.new("Decimate", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.delimit = {"MATERIAL", "UV"}
        tri = tmp_obj.modifiers.new("Triangulate", "TRIANGULATE")
        tri.quad_method = "BEAUTY"

        dg2 = bpy.context.evaluated_depsgraph_get()
        eval2 = tmp_obj.evaluated_get(dg2)
        me_final = eval2.to_mesh()
        me_final.calc_loop_triangles()

        vg_to_wbone = [resolve_war3_bone(vg.name) for vg in tmp_obj.vertex_groups]
        vert_wbone: List[int] = []
        for v in me_final.vertices:
            best_b = 4 if ("face" in mlow or "hair" in mlow) else 3
            best_w = -1.0
            for g in v.groups:
                if g.group < len(vg_to_wbone) and g.weight > best_w:
                    best_w = g.weight
                    best_b = vg_to_wbone[g.group]
            if "hair" in mlow:
                pw = eval2.matrix_world @ v.co
                if (pw.z - min_z) * SCALE < pivots["Head"][2] - 2.0 and pw.y < 0.02:
                    best_b = 5
                else:
                    best_b = 4
            vert_wbone.append(best_b)

        uv_layer = me_final.uv_layers.active.data if me_final.uv_layers.active else None
        mat_buckets: Dict[int, list] = {}
        for lt in me_final.loop_triangles:
            mat_buckets.setdefault(lt.material_index, []).append(lt)

        for mi, lts in sorted(mat_buckets.items()):
            mat = me_final.materials[mi] if mi < len(me_final.materials) else None
            mat_name = mat.name if mat else f"{orig_obj.name}_mat{mi}"
            blend_mode = mat.blend_method if mat else "OPAQUE"
            tex_name = None
            if mat and mat.node_tree:
                for n in mat.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        tex_name = exported_images.get(n.image.name)
                        break

            v_map: Dict[Tuple[int, int], int] = {}
            out_verts: List[List[float]] = []
            out_vgroups: List[int] = []
            out_faces: List[List[int]] = []
            out_fuvs: List[List[List[float]]] = []
            for lt in lts:
                face_idx: List[int] = []
                face_uv: List[List[float]] = []
                for li in lt.loops:
                    vi = me_final.loops[li].vertex_index
                    co = to_war3(eval2.matrix_world @ me_final.vertices[vi].co)
                    if uv_layer is not None:
                        uv = uv_layer[li].uv
                        u_w, v_w = round(float(uv.x), 5), round(1.0 - float(uv.y), 5)
                    else:
                        u_w, v_w = 0.5, 0.5
                    wb = vert_wbone[vi]
                    key = (vi, wb)
                    idx = v_map.get(key)
                    if idx is None:
                        idx = len(out_verts)
                        v_map[key] = idx
                        out_verts.append(co)
                        out_vgroups.append(wb)
                    face_idx.append(idx)
                    face_uv.append([u_w, v_w])
                out_faces.append(face_idx)
                out_fuvs.append(face_uv)

            results.append({
                "mesh": orig_obj.name,
                "material": mat_name,
                "group": classify_material(mat_name, orig_obj.name),
                "blend": blend_mode,
                "texture": tex_name,
                "verts": out_verts,
                "vgroups": out_vgroups,
                "faces": out_faces,
                "fuvs": out_fuvs,
            })

        eval2.to_mesh_clear()
        bpy.data.objects.remove(tmp_obj, do_unlink=True)
        bpy.data.meshes.remove(me_baked, do_unlink=True)
    return results


hero_parts = extract_submeshes({"body": 0.22, "face": 0.45, "hair": 0.14})
portrait_parts = extract_submeshes({"body": 0.30, "face": 0.65, "hair": 0.22})

hero_tris = sum(len(p["faces"]) for p in hero_parts)
port_tris = sum(len(p["faces"]) for p in portrait_parts)
print(
    f"[OK] Blender Jinhsi extractor: hero={hero_tris} tris ({len(hero_parts)} parts), "
    f"portrait_raw={port_tris} tris, scale={SCALE:.2f}"
)

payload = {
    "source": str(SRC_PATH),
    "scale": SCALE,
    "bones": WAR3_CORE_BONES,
    "pivots": pivots,
    "hero_parts": hero_parts,
    "portrait_parts": portrait_parts,
}
(OUT_DIR / "jinhsi_extracted.json").write_text(json.dumps(payload), encoding="utf-8")
print("[OK] Saved", OUT_DIR / "jinhsi_extracted.json")
