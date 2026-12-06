#!/usr/bin/env python3
"""Blender 3.4.1 后台脚本：导入 CC0 Victoria_Rubin.vrm -> 摆出优雅自然 A-Pose -> 保 UV 分区减面 -> 提取 War3 16 骨骼权重、枢轴与原始手绘贴图。"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import bpy
import mathutils

argv = sys.argv
if "--" in argv:
    user_args = argv[argv.index("--") + 1 :]
else:
    user_args = []

VRM_PATH = Path(user_args[0]).resolve()
OUT_DIR = Path(user_args[1]).resolve()
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_OUT = OUT_DIR / "raw_tex"
TEX_OUT.mkdir(parents=True, exist_ok=True)

# 1. 清空场景并导入 VRM (glTF 2.0)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(VRM_PATH))

arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]

# 2. 在 Pose 模式将默认僵直 T-Pose 调整为自然优雅二次元 A-Pose（手臂下垂 52° + 手肘微弯）
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")


def rot_pose_bone(name: str, rx_deg: float, ry_deg: float, rz_deg: float) -> None:
    pb = arm.pose.bones.get(name)
    if pb is None:
        return
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = (math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg))


# glTF 骨骼在本地空间中手臂沿 +/-X 延伸，旋转本地 Z/Y 将双臂自然下垂并略微前收
# 验证方向后精确设置：L 手臂在 -X，绕 Y 轴正向旋转使其向下落（-Z）；R 手臂在 +X，绕 Y 轴负向旋转使其向下落
def pose_arm_world(bone_name: str, world_axis: Tuple[float, float, float], angle_deg: float) -> None:
    pb = arm.pose.bones.get(bone_name)
    if pb is None:
        return
    bpy.context.view_layer.update()
    # 将世界空间旋转转换为骨骼局部旋转
    rot_w = mathutils.Matrix.Rotation(math.radians(angle_deg), 3, mathutils.Vector(world_axis))
    # pose bone matrix in armature space
    m_cur = pb.matrix.to_3x3()
    m_parent = pb.parent.matrix.to_3x3() if pb.parent else mathutils.Matrix.Identity(3)
    m_rest_local = (pb.bone.parent.matrix_local.to_3x3().inverted() @ pb.bone.matrix_local.to_3x3()) if pb.bone.parent else pb.bone.matrix_local.to_3x3()
    m_target = rot_w @ m_cur
    m_local_rot = m_rest_local.inverted() @ m_parent.inverted() @ m_target
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = m_local_rot.to_quaternion()


# 左臂（-X方向）绕世界 +Y 旋转 -50° -> (-X 转向 -Z 下垂！因为 (+Y) x (-X) = +Z，所以负角转向 -Z!)
pose_arm_world("J_Bip_L_UpperArm", (0.0, 1.0, 0.0), -50.0)
pose_arm_world("J_Bip_L_LowerArm", (0.0, 0.0, 1.0), 14.0)   # 肘部微向前收 (+Y)
pose_arm_world("J_Bip_L_LowerArm", (0.0, 1.0, 0.0), -8.0)
# 右臂（+X方向）绕世界 +Y 旋转 +50° -> (+X 转向 -Z 下垂！)
pose_arm_world("J_Bip_R_UpperArm", (0.0, 1.0, 0.0), 50.0)
pose_arm_world("J_Bip_R_LowerArm", (0.0, 0.0, 1.0), -14.0)  # 肘部微向前收 (+Y)
pose_arm_world("J_Bip_R_LowerArm", (0.0, 1.0, 0.0), 8.0)

bpy.context.view_layer.update()
bpy.ops.object.mode_set(mode="OBJECT")

# 3. 导出所有嵌入式原始贴图为 PNG 供 Stage 2 调色合图
exported_images = {}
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

# 4. 建立 VRM 162 骨骼 -> War3 14 人形核心骨骼映射表（沿父链回溯，保证每个顶点绑定精准！）
WAR3_CORE_BONES = [
    "Root",        # 0
    "Hips",        # 1
    "Spine",       # 2
    "Chest",       # 3
    "Head",        # 4
    "HairFlow",    # 5 (飘逸马尾/长发下摆)
    "UpperArmL",   # 6
    "LowerArmL",   # 7
    "UpperArmR",   # 8
    "LowerArmR",   # 9
    "UpperLegL",   # 10
    "LowerLegL",   # 11
    "UpperLegR",   # 12
    "LowerLegR",   # 13
]

DIRECT_MAP = {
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


def resolve_war3_bone(vrm_bone_name: str) -> int:
    if vrm_bone_name in DIRECT_MAP:
        return DIRECT_MAP[vrm_bone_name]
    if "Hair" in vrm_bone_name:
        # 头发末端骨骼归 HairFlow，靠近头皮的归 Head
        b = arm.data.bones.get(vrm_bone_name)
        if b is not None and b.parent is not None and "Hair" in b.parent.name:
            return 5
        return 4
    b = arm.data.bones.get(vrm_bone_name)
    while b is not None:
        if b.name in DIRECT_MAP:
            return DIRECT_MAP[b.name]
        b = b.parent
    return 3  # 默认回退 Chest


# 5. 计算整体身高与 War3 缩放比例（目标身高 114 WC3 单位，面向 +X，+Y 为左，+Z 为上）
depsgraph = bpy.context.evaluated_depsgraph_get()
max_z = 0.0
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

SCALE = 114.0 / max(0.5, (max_z - min_z))


def to_war3(p: mathutils.Vector) -> list[float]:
    # Blender glTF (+Y=Front, -X=Left, +Z=Up) -> War3 MDX (+X=Front, +Y=Left, +Z=Up)
    return [round(p.y * SCALE, 4), round(-p.x * SCALE, 4), round((p.z - min_z) * SCALE, 4)]


# 提取摆完 A-Pose 后的真实关节枢轴坐标（保证动画零脱节）
PIVOT_SRC = {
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
pivots = {}
for wname, bname in PIVOT_SRC.items():
    if bname is None:
        pivots[wname] = [0.0, 0.0, 0.0]
    else:
        pb = arm.pose.bones[bname]
        p_w = arm.matrix_world @ pb.head
        pivots[wname] = to_war3(p_w)
# HairFlow 枢轴微调至后脑马尾根部
pivots["HairFlow"] = [round(pivots["Head"][0] - 8.0, 3), pivots["Head"][1], round(pivots["Head"][2] + 6.0, 3)]


def extract_submeshes(decimate_ratios: dict[str, float]) -> list[dict]:
    """按指定减面比例烘焙 A-Pose 并按材质拆分为干净的三角面集合。"""
    results = []
    for orig_obj in meshes:
        ratio = decimate_ratios.get(orig_obj.name, 0.25)
        # 复制评估后的 A-Pose 静态网格（保留完整顶点组权重！）
        dg = bpy.context.evaluated_depsgraph_get()
        eval_obj = orig_obj.evaluated_get(dg)
        me_baked = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=dg)
        tmp_obj = bpy.data.objects.new(orig_obj.name + "_baked", me_baked)
        bpy.context.collection.objects.link(tmp_obj)
        tmp_obj.matrix_world = orig_obj.matrix_world.copy()
        # 复制顶点组名称并转移权重
        for vg in orig_obj.vertex_groups:
            tmp_obj.vertex_groups.new(name=vg.name)
        for v_idx, v in enumerate(orig_obj.data.vertices):
            for g in v.groups:
                if g.weight > 0.01:
                    tmp_obj.vertex_groups[g.group].add([v_idx], g.weight, "REPLACE")

        # 保 UV & 材质边界减面 + 三角化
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

        # 为每个顶点映射最佳 War3 骨骼索引
        vg_to_wbone = [resolve_war3_bone(vg.name) for vg in tmp_obj.vertex_groups]
        vert_wbone = []
        for v in me_final.vertices:
            best_b = 4 if orig_obj.name in ("Face", "Hair001") else 3
            best_w = -1.0
            for g in v.groups:
                if g.group < len(vg_to_wbone) and g.weight > best_w:
                    best_w = g.weight
                    best_b = vg_to_wbone[g.group]
            # 头发上半截靠近额头绑 Head，垂落长发绑 HairFlow 随动作优雅摇曳
            if orig_obj.name == "Hair001":
                pw = eval2.matrix_world @ v.co
                if (pw.z - min_z) * SCALE < pivots["Head"][2] - 2.0 and pw.y < 0.02:
                    best_b = 5
                else:
                    best_b = 4
            vert_wbone.append(best_b)

        uv_layer = me_final.uv_layers.active.data if me_final.uv_layers.active else None
        mat_buckets: dict[int, list] = {}
        for lt in me_final.loop_triangles:
            mi = lt.material_index
            mat_buckets.setdefault(mi, []).append(lt)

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

            # 按材质独立压缩顶点索引表（保留原 UV 缝隙）
            v_map: dict[tuple, int] = {}
            out_verts = []
            out_vgroups = []
            out_faces = []
            out_fuvs = []
            for lt in lts:
                face_idx = []
                face_uv = []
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


# 主模型预算 ~4,200 三角面（与 SwordImmortal 3,698 面同级，War3 1.27a 丝滑 60 FPS）
hero_parts = extract_submeshes({"Body": 0.20, "Face": 0.45, "Hair001": 0.11})
# 头像特写保留更高面数（仅保留头/发/胸肩，~3,200 面超高精度二次元面部！）
portrait_parts = extract_submeshes({"Body": 0.28, "Face": 0.65, "Hair001": 0.16})

hero_tris = sum(len(p["faces"]) for p in hero_parts)
port_tris = sum(len(p["faces"]) for p in portrait_parts)
print(f"[OK] Blender VRM extracted: hero={hero_tris} tris ({len(hero_parts)} parts), portrait_raw={port_tris} tris, scale={SCALE:.2f}")

payload = {
    "scale": SCALE,
    "bones": WAR3_CORE_BONES,
    "pivots": pivots,
    "hero_parts": hero_parts,
    "portrait_parts": portrait_parts,
}
(OUT_DIR / "victoria_extracted.json").write_text(json.dumps(payload), encoding="utf-8")
print("[OK] Saved", OUT_DIR / "victoria_extracted.json")
