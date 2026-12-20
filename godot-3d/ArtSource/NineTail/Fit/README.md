# 九尾狐仙 · 头部拟合版

[本次 GLB](../../../Review/NineTailFit/NineTailFit.glb) · [动作短片](../../../Review/NineTailFit/Motion.mp4) · [上一版](../Sculpt/README.md) · [几何检查](../../../Review/NineTailFit/check.json) · [像素测量](../../../Review/NineTailFit/registration.json)

**后续复评**　侧面造型已判返工。用户标出了正侧轮廓问题。复查发现鼻梁与眼窝几乎没有前后层次。保留下巴和后脑结构检查记录，后续处理见 [Profile](../Profile/README.md) 和[版本复盘](../../../Docs/九尾头部建模复盘.md)。

## 目标与依据

本次仅评审九尾的人形头部。近距离看紫瞳、分缝、短刘海、尖耳与铃饰，背面保留双束与扎口，俯视以耳尖、两束长发和白尾判断朝向。正面采样依据[棚光补图](../Concept-01.png)左侧头像，参考[正面](../Ref-Front.jpg)和[背面](../Ref-Back.jpg)。参照[岑霁复盘](../../../Docs/岑霁建模复盘.md)分离头脸和头发检查。无同机位侧面定稿，鼻唇深度、后脑尺寸属本轮造型选择。

以项目内 NineTailSculpt.glb 为源，保留原材质、贴图、骨架和动画。GLB 使用米，正面朝 +Z。眼睑、虹膜、眉、唇和脸共用连续变形函数。中性和目标表情分别变形后求差。下巴补过渡环，按实际面部边界重建后脑，发顶增加四束独立截面的弧形发束。未更改 Game/Assets/NineTailBattle.glb。

## 正面复测

使用同一 Blender 3.4.1 Cycles 正交镜头，跨度 0.508 米，720 × 720，沿用 Cel 的定光和材质。按设定图中心线、耳尖高度及间距固定对齐，两版共用比例 1.62。测量图像中紫色虹膜区域和唇线的纵向中位数、下颌 13 列与发顶 9 列的高度。参考下颌取嘴下的第一条墨线，渲染图取皮肤边缘。矩形范围和颜色阈值仅适用本角色这组正面图。描线和抗锯齿都会影响边界，亚像素数值仅供复测。

| 平均绝对纵向偏差，像素 | 上一版 | 本版 |
|---|---:|---:|
| 下颌 | 12.64 | 2.47 |
| 虹膜 | 10.83 | 0.58 |
| 唇线 | 11.82 | 0.18 |
| 发顶 | 3.96 | 2.43 |

## 离线验收记录

| 检查 | 结论 | 证据和限制 |
|---|---|---|
| 正面补图对齐 | 通过 | [原版](../../../Review/NineTailSculpt/Front.png) · [新版](../../../Review/NineTailFit/Front.png) · [斜侧](../../../Review/NineTailFit/Turn.png) |
| 侧面造型 | 返工 | [正侧回读](../../../Review/NineTailFit/Profile.png)显示眼睛贴近脸缘，鼻尖相对鼻根仅前突约 0.29 毫米（Battle） |
| 头壳接缝闭合 | 通过 | [侧面](../../../Review/NineTailFit/Profile.png) · [反向](../../../Review/NineTailFit/Reverse.png) · [隐藏头发](../../../Review/NineTailFit/OpenSide.png)。后脑和面部按相同坐标合并后每条边均有反向配对。若更换为露后脑发型，需要统一两种肤色和接缝法线 |
| 表面及附件 | 通过 | [俯看分缝](../../../Review/NineTailFit/Part.png) · [背面](../../../Review/NineTailFit/Hair.png) · [远景档侧脸](../../../Review/NineTailFit/FieldProfile.png)。沿用当前长发遮盖后脑材质接缝 |
| 全身体块 | 通过 | [站姿](../../../Review/NineTailFit/Full.png) · [背面](../../../Review/NineTailFit/Back.png) · [行走](../../../Review/NineTailFit/Step.png)。身体与服装沿用上一版 |
| 导出回读 | 通过 | 两档分别导入空场景。Battle 247749 三角形，增加 9611。Field 127651 三角形，增加 4483。为便于对照保留原缓冲区，候选文件约 39.1 MB |
| 绑定与表情 | 通过 | [眨眼](../../../Review/NineTailFit/Blink.png) · [微笑](../../../Review/NineTailFit/Joy.png)。两档各检查 9 段、287 个骨骼关键帧的编辑顶点坐标及权重，保留 Blink 和 Smile |
| 连续动作及接触 | 未验证 | 30 fps 短片 148 帧，抽查待机、背面、行走及斩击。未逐帧核对足底接触、全套动作穿插或循环 |
| 战斗视距、遮挡和引擎性能 | 未验证 | [离线俯角](../../../Review/NineTailFit/Arena.png)仅单体，未启动 Godot，未做多人同屏或地面预警测试 |

## 重建

从本目录运行，依赖 Python、NumPy、SciPy、Pillow、项目中上一版 GLB 与正面渲染图。Blender 仅作离线导入和出图。

```powershell
python fit.py
foreach ($mode in 'all','field','anatomy','movie') {
    & 'E:\war3_tools\blender-3.4.1\blender.exe' -b --factory-startup --python-exit-code 1 -P render.py -- $mode
    if ($LASTEXITCODE -ne 0) { throw $mode }
}
python verify.py
```

复测时先重建模型并刷新对应图片。调整参数后检查两档和侧面，再决定是否保留改动。候选版仅供本轮美术对照，正式资产和上一版均可直接沿用。
