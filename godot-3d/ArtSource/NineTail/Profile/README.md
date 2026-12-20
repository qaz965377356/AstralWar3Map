# 九尾狐仙 · 正侧脸返修

[本轮候选](../../../Review/NineTailProfile/NineTailProfile.glb) · [侧面近景](../../../Review/NineTailProfile/Close.png) · [旧侧面](../../../Review/NineTailProfile/BeforeClose.png) · [转面短片](../../../Review/NineTailProfile/ProfileOrbit.mp4) · [检查记录](../../../Review/NineTailProfile/audit.json)

上一轮正面采样无法判断侧脸质量，撤回对侧面造型的通过结论。本轮根据用户标记的 90° 侧脸重做。角色造型参照[原始正面](../Ref-Front.jpg)和[棚光补图](../Concept-01.png)，没有同角度官方侧稿。参照 [CLIP STUDIO 的女性侧脸教程](https://www.clipstudio.net/oekaki/archives/176083)检查额头、鼻根、鼻尖和嘴唇到下巴的连续轮廓，结合 [AnimeOutline 的正侧面比例图](https://www.animeoutline.com/how-to-draw-anime-face-side-view-with-proportions/)检查侧眼与面部外沿的距离。外部插图仅供观察。

## 造型与复测

沿用 [Fit](../Fit/README.md) 的正视布局、下颌环与后脑结构，从上一轮相同的 Sculpt 母版生成，坐标单位为毫米，导出 GLB 为米，+Z 朝前。通过分段三次曲线控制鼻唇深度，眼球、眼睑与脸部同步调整，重算 Blink 与 Smile 位移。鬓发后让，珠饰跟随发束。正面脸颊保留原来的平缓明暗。两档拓扑、面数、骨架和动画片段保持不变。

- **后续复评**　用户反馈侧脸改善，正脸返工。保留本版鼻唇、眼窝和下巴深度作为对照，后续见 [Portrait](../Portrait/README.md) 和[版本复盘](../../../Docs/九尾头部建模复盘.md)。
- 近景对照。优先比较[正侧](../../../Review/NineTailProfile/Profile.png)、[反侧](../../../Review/NineTailProfile/Left.png)、[斜侧](../../../Review/NineTailProfile/Face.png)、[闭眼](../../../Review/NineTailProfile/BlinkSide.png)和[正面](../../../Review/NineTailProfile/Front.png)。两版均从 GLB 回读，使用相同 Cycles 灯光、720 像素正交画面。头部跨度 508 毫米，侧脸特写跨度 216 毫米。
- 几何与导出检查通过。按模型高度 1650 至 1663 毫米区间的最前点与 1678 至 1682 毫米区间的最前点计算鼻尖突出量。该值仅用于定位侧面过平的问题。正面沿用原有采样范围，另核对双侧眼睛可见性和下颌。
- [全身](../../../Review/NineTailProfile/Full.png)、[背面](../../../Review/NineTailProfile/Back.png)和[俯角](../../../Review/NineTailProfile/Arena.png)供复核。后脑材质分界在[隐藏头发](../../../Review/NineTailProfile/OpenSide.png)时仍可见。当前使用原长发。
- 绑定数值检查通过。两档各抽查 9 段动作的 287 个骨骼关键帧。未逐帧排查全身接触和穿插，未在 Godot 内确认材质、多人遮挡与性能。正式资产未覆盖。

## 离线重建

保留 Fit、Sculpt 及原始项目依赖。在本目录运行以下命令。

```powershell
python side.py
foreach ($mode in 'all','field','anatomy','before','orbit') {
    & 'E:\war3_tools\blender-3.4.1\blender.exe' -b --factory-startup --python-exit-code 1 -P render.py -- $mode
    if ($LASTEXITCODE -ne 0) { throw $mode }
}
python audit.py
```
