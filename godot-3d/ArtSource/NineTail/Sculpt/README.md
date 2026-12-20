# 九尾狐仙 · 第二轮几何精修

[上一轮](../Study/README.md) · [候选 GLB](../../../Review/NineTailSculpt/NineTailSculpt.glb) · [回读动画](../../../Review/NineTailSculpt/Review.mp4) · [数值报告](../../../Review/NineTailSculpt/check.json)

## 目标与适用范围

本轮测试[本地分件建模工作流](../../../Docs/角色分件建模工作流.md)在已有蒙皮角色上的局部改造。沿用[正面](../Ref-Front.jpg)的额前分缝、狐耳与铃饰，以及[背面](../Ref-Back.jpg)在铃结上部蓬松、下部外展的双束轮廓。侧脸厚度和花瓣状下摆是本次造型选择。依据[岑霁视觉基准](../../../Docs/岑霁建模复盘.md)检查轮廓、支撑、表面和导出一致性。原作未提供同角度侧脸，不能将新侧脸认定为定稿。

全程使用项目内已有模型、材质与动作。原版和第一次试验都未覆盖。造型变化来自 GLB 三维顶点、截面与蒙皮，未使用新的纹理、外部模型或云端生成。世界单位为米，GLB 正面朝 +Z，脚底落点与原版一致。

| 观察点 | 第一轮 | 第二轮 |
| --- | --- | --- |
| 鼻唇、下巴、鬓发 | ![原侧转](../../../Review/NineTailSculpt/BeforeFace.png) | ![新侧转](../../../Review/NineTailSculpt/Face.png) |
| 发束走向、铃结、发尾 | ![原双束](../../../Review/NineTailSculpt/BeforeHair.png) | ![新双束](../../../Review/NineTailSculpt/Hair.png) |
| 袖口厚度、裙摆层次 | ![原衣缘](../../../Review/NineTailSculpt/BeforeRim.png) | ![新衣缘](../../../Review/NineTailSculpt/Rim.png) |
| 斩击俯角 | ![原俯角](../../../Review/NineTailSculpt/BeforeArena.png) | ![新俯角](../../../Review/NineTailSculpt/Arena.png) |

## 造型与回读检查

| 项目 | 结果 | 证据及限制 |
| --- | --- | --- |
| 脸部几何 | 本轮离线通过 | 鼻尖向内收，调整唇下起伏与下巴，脸部最大位移约 5.8 毫米。保留眼睛与颈部，法线和切线随局部变形更新，嘴线在微笑状态下重新求差。最初 64° 视角下巴下面有尖角，追到远侧鬓发末端，缩短后重新回读。[去前发侧面](../../../Review/NineTailSculpt/Gray/BareProfile.png) · [侧面](../../../Review/NineTailSculpt/Profile.png) · [微笑闭眼](../../../Review/NineTailSculpt/Joy.png) |
| 发束、附件 | 本轮离线通过 | 刘海重新分缝，后发按左右各九条曲线增加实体束，发尾沿斜向散开。使用原后发邻域权重，最多四个骨骼影响。近景末端仍保留原母版的圆切发芯。新增发梢依赖原发骨动作，未模拟发丝碰撞。[全身背面](../../../Review/NineTailSculpt/Back.png) · [训练网格](../../../Review/NineTailSculpt/FieldHair.png) |
| 衣料与层次 | 本轮离线通过 | 沿袖口和外裙现有边界生成滚边、金线和花瓣状底层。每个横截面取对应布边顶点的关节与权重。保留内衬和宽袖，不重绑肩部。[衣装](../../../Review/NineTailSculpt/Dress.png) · [摆臂](../../../Review/NineTailSculpt/Step.png) |
| 全身与目标视距 | 局部离线通过 | [全身](../../../Review/NineTailSculpt/Full.png) · [灰模](../../../Review/NineTailSculpt/Gray/BodyLeft.png) · [挥刀](../../../Review/NineTailSculpt/Slash.png)。主要变化在背面和衣缘，战斗俯角中面部变化较小。没有与其他角色及预警同框复测 |
| 绑定和导出回读 | 离线通过 | 47 个关节、9 段动画、材质和贴图沿用第一轮。原有网格的 UV、索引和蒙皮保持。glTF Validator 0 错误，2 条既有非根蒙皮节点警告。新关节索引曾有零权重填充值告警，已清除并复查 |
| 动作与接触 | 局部通过 | 两级网格逐一验证新增顶点在 287 个骨骼采样时刻坐标有限且位于尺度范围内。短片为 30 fps、720 × 720，共 148 帧。0–47 看脸，48–95 看背发，96–123 走路，124–147 挥刀。镜头切换直接切换动作，不评估游戏混合。没有重新测足底漂移或穷举衣料互穿 |
| 实机与性能 | 未验证 | 战斗网格增加 27,044 三角面，训练网格增加 11,696，文件由 27,719,948 增至 32,670,648 字节。保留可追溯源数据会占空间。建议先降低远景发束截面采样，去除俯角看不到的细线，再决定是否入游戏 |

静帧使用 Blender 3.4.1 后台 Cycles，第一、二轮共用相机与相机空间主光。正交头部宽 0.508 米、背发 1.13 米、全身 2.38 米。灰模为 600 方图，材质为 720 方图。俯角用 1440 × 810、纵向视场角 38° 的 480 × 448 原像素裁区。正式游戏仍使用[原版](../../../Game/Assets/NineTailBattle.glb)，无须回滚。通用查看器建议一次只显示 Battle 或 Field。

## 重建

在 godot-3d 根目录执行。需先保留或[重建第一轮 GLB](../Study/README.md)，Python 使用 NumPy 与 SciPy，检查脚本需要开启断言。脚本按该角色材质和服装版型编写，不能套用到其他拓扑。

```powershell
python ArtSource/NineTail/Sculpt/sculpt.py
python ArtSource/NineTail/Sculpt/check.py
$blender = 'E:\war3_tools\blender-3.4.1\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/NineTail/Sculpt/render_sculpt.py -- all
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/NineTail/Sculpt/render_sculpt.py -- movie
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/Cel/gray_views.py -- Review/NineTailSculpt/NineTailSculpt.glb NineTailBattle Review/NineTailSculpt/Gray --head 0 -.025 1.724 .508 --body 0 0 .98 2.4 --hide-prefix hair_
```
