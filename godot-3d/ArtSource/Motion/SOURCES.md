# 外部开源动捕与动画参考来源登记（SOURCES）

本文件登记 `godot-3d/ArtSource/Motion/Reference/` 中引入的所有外部动捕/动画参考资产及其许可边界。

> **合规红线**：
> 1. 仅引入许可清晰、允许商业修改与再分发的 CC0 1.0 Universal（公共领域）参考源。
> 2. 原始参考文件仅存放于离线制作目录 `ArtSource/Motion/Reference/`，供 Blender 无头重定位脚本 `retarget.py` 读取骨骼运动规律与曲线；`Game/Assets/` 仅输出最终烘焙的角色战斗版 GLB，不直接打包任何原始外部文件。

## 已引入参考源清单

| 来源名称 | 原始作者 | 许可协议 | 获取地址 | 本地路径 | SHA-256 | 使用范围 |
| --- | --- | --- | --- | --- | --- | --- |
| Universal Animation Library (Godot Standard glTF) | Quaternius（经 J-Ponzo 仓库仅保留官方 itch.io 2025-06-10 免费版 glTF 镜像） | CC0 1.0 Universal（详见同目录 `LICENSE`） | `https://quaternius.itch.io/universal-animation-library` / `https://github.com/J-Ponzo/gltf-universal-animation-library` | `ArtSource/Motion/Reference/Quaternius/AnimationLibrary_Godot_Standard.gltf` | `0FF075C7AD6855C5C2C37A171592EE8F0D6AB2F58259E2BE77A9B63DD8027765` | Blender 无头提取人形步态重心、骨盆-脊柱-胸腔反相扭转、锁骨肩臂延迟、颈头稳定、闪避重心与挥砍发力包络，经重定位与风格化精修后驱动 CenJi / Redwing / NineTail 三角色 |
| Universal Animation Library Binary Buffer | Quaternius | CC0 1.0 Universal | 同上 | `ArtSource/Motion/Reference/Quaternius/AnimationLibrary_Godot_Standard.bin` | `6E65377D81558333C4093DBB144A48FD19019343D82B1A3A7992A98EC0E0543C` | `AnimationLibrary_Godot_Standard.gltf` 配套二进制采样缓冲 |

## 选用的参考片段映射

| 游戏动作槽位 | 岑霁（CenJi · 朱伞）参考片段 | 赤蝶刀使（Redwing · 长刀）参考片段 | 九尾狐仙（NineTail · 空手灵袖）参考片段 |
| --- | --- | --- | --- |
| `Idle` | `Idle_Loop_Rig`（叠加伞尖接地约束） | `Sword_Idle_Rig`（低重心戒备呼吸） | `Spell_Simple_Idle_Loop_Rig` + `Idle_Loop_Rig`（仙狐轻灵呼吸） |
| `Walk` | `Walk_Formal_Loop_Rig`（端庄提伞步态） | `Walk_Loop_Rig`（稳健武者巡步） | `Walk_Formal_Loop_Rig`（莲步轻曳 + 宽袖尾羽延迟） |
| `Run` | `Jog_Fwd_Loop_Rig`（优雅疾行合伞后收） | `Sprint_Loop_Rig`（低重心凌厉疾奔） | `Jog_Fwd_Loop_Rig`（轻身疾掠舒展摆袖） |
| `Dodge` | `Roll_Rig` 重心下沉曲线 + 侧滑旋身 | `Roll_Rig` 爆发垫步闪切 | `Roll_Rig` 轻盈旋步飘闪 |
| `Guard` | `Sword_Idle_Rig` 沉肩稳姿 + 横伞护胸 | `Sword_Idle_Rig` 立刀斜架 | `Spell_Simple_Idle_Loop_Rig` 双袖交叠护身 |
| `Slash1` ~ `Slash4` | `Sword_Attack_Rig` + `Punch_Cross_Rig` 发力曲线重定时为 4 段朱伞连招 | `Sword_Attack_Rig` + `Punch_Jab_Rig` + `Punch_Cross_Rig` 4 段刀法连斩 | `Spell_Simple_Shoot_Rig` + `Punch_Jab_Rig` + `Punch_Cross_Rig` 4 段灵袖连招 |
