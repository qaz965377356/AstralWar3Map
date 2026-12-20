# 九尾狐仙 · 正面与转面联合检查

[本轮 GLB](../../../Review/NineTailPortrait/NineTailPortrait.glb) · [转面视频](../../../Review/NineTailPortrait/ProfileOrbit.mp4) · [正脸近景](../../../Review/NineTailPortrait/Portrait.png) · [上一版近景](../../../Review/NineTailPortrait/BeforePortrait.png) · [离线报告](../../../Review/NineTailPortrait/audit.json)

本轮参考[原始正面](../Ref-Front.jpg)与[棚光补图左侧头像](../Concept-01.png)调整。沿用[上轮侧面候选](../Profile/README.md)的鼻梁、嘴唇、眼窝及下巴深度。近看以眼神、短刘海和脸颊弧线辨认，背面保留双束铃结，战斗俯角以耳尖、长发与白尾辨向。模型仅供离线对照，游戏仍加载原有 NineTailBattle.glb。

**当前结论**　正脸与转面造型未验证，等待复评。参见[版本复盘与同机位对照](../../../Docs/九尾头部建模复盘.md)和[头脸返修工作流](../../../Docs/角色分件建模工作流.md#头脸返修与转面复查)。

## 观察与应用

- [AnimeOutline 正脸拆解](https://www.animeoutline.com/how-to-draw-a-beautiful-anime-girl-step-by-step/)把轮廓和五官拆开比较。上一轮过于关注纵向位置，漏掉了两侧鬓发后移时脸颊露出的宽度。这次隐藏头发看颊线，再恢复鬓发调整它与眼尾之间的空隙。
- [CLIP STUDIO 立体眼睛教程](https://www.clipstudio.net/oekaki/archives/156114)关注眼球、眼睑与眼神。上眼睑覆盖量、眼白和外眼角走向在正面一起看。将眼白、虹膜、睫毛和眼部高光纳入同一变形函数，分别处理中性和表情顶点，再算出新形态键。珠饰反光与眼睛共用材质，按空间区域单独处理。
- [CGWORLD 的角色建模案例](https://cgworld.jp/article/202410-cedec-imas.html)讨论了视角变化下的脸部修正。本轮采用一套静态基础几何，面部只调整横向与高度，保留原有深度。参考[法线转移示例](https://cgworld.jp/special/masterclass-online/vol15/ginneko3d/)局部混入平缓曲面的法线，减少颊下阴影的断层。没有添加运行时镜头修正。

## 离线验收

| 项目 | 结论与证据 |
|---|---|
| 正脸与眼神 | 未验证。[正面](../../../Review/NineTailPortrait/Front.png)、[18°](../../../Review/NineTailPortrait/Quarter.png)、[37°](../../../Review/NineTailPortrait/Turn.png)、[64°](../../../Review/NineTailPortrait/Face.png)同光照回读。右侧短发尖和刘海末端的分束仍有棱角 |
| 侧脸保留 | 数值通过。[90°](../../../Review/NineTailPortrait/Profile.png)、[反侧](../../../Review/NineTailPortrait/Left.png)。对两档脸、眉、眼、唇逐顶点核对 Z 坐标及表情深度。头发与高光另行调整 |
| 结构与表面 | 回读检查。[隐藏头发](../../../Review/NineTailPortrait/OpenFront.png)用来查颊线，两侧保留的珠饰反光点属附件。后脑与脸的材质分界仍需长发遮盖 |
| 全身与背面 | [站姿](../../../Review/NineTailPortrait/Full.png)和[背面](../../../Review/NineTailPortrait/Back.png)沿用原身体及服装。[俯角](../../../Review/NineTailPortrait/Arena.png)为离线单体，未验证战斗遮挡 |
| 导出与绑定 | 通过。分别重导两档，三角形数仍为 247749 和 127651。拓扑、UV、蒙皮、贴图与片段不变，调整唇线、眉睫色值。9 段动作每档检查 287 个骨骼关键帧。检查坐标有限性和权重，未做全身碰撞测试 |
| 动态与实机 | [眨眼](../../../Review/NineTailPortrait/Blink.png)、[微笑](../../../Review/NineTailPortrait/Joy.png)、[远景档近看](../../../Review/NineTailPortrait/FieldPortrait.png)。转面使用 97 帧正交相机和已有待机表情。未验证全部动作的接触点、循环或 Godot 实机表现 |

## 重建

依赖本地 Profile GLB、既有建模脚本、NumPy、SciPy、Pillow 及 Blender 3.4.1。GLB 单位为米，正面朝 +Z，建模时换算至毫米。离线 Cycles 720 × 720，正面半身取景跨度 0.508 米，脸部特写 0.345 米。旧版与本轮采用同一机位、灯光和取样数。进入本目录执行。

```powershell
python portrait.py
foreach ($mode in 'before','all','field','anatomy','orbit') {
    & 'E:\war3_tools\blender-3.4.1\blender.exe' -b --factory-startup --python-exit-code 1 -P render.py -- $mode
    if ($LASTEXITCODE -ne 0) { throw $mode }
}
python validate.py
```
