# 杀生丸 H015 · Blender 技能特效组

![Blender 特效组总览](SesshomaruSkills_Blender.png)

本目录记录一套 **Blender 3.4.1** 制作、导出为 War3 MDX800 的杀生丸（H015）技能特效组。
所有刀光、鞭体、晶簇、裂隙都以带厚度的 3D 网格制作，贴图为自绘/解析生成的 BLP1；
`AddAlpha(4)` 发光层配暗色 `Blend(2)` 底鞘，未使用 `Additive(3)`。

## 包含的 10 个特效

| 招式 | 工作区文件 | 通用运行副本 | 三角面 | 时长 | 说明 |
| --- | --- | --- | ---: | ---: | --- |
| Q 毒华爪 | `assets/vfx/sesshomaru/SesshomaruVenomClaw.mdx` | `wave/vfx/VenomClaw.mdx` | 2,986 | 720 ms | 3 道带体积的毒爪刀光 + 毒池 + 酸晶飞溅 |
| Q 觉醒「腐毒」 | `SesshomaruVenomFan.mdx` | `VenomFan.mdx` | 4,114 | 720 ms | 5 道环形展开的宽扇刀刃 |
| Q 侵蚀 | `SesshomaruVenomBite.mdx` | `VenomBite.mdx` | 3,292 | 480 ms | 地面毒池、螺旋毒棘、毒泉与酸滴 |
| W 光鞭 | `SesshomaruLightWhip.mdx` | `LightWhip.mdx` | 4,364 | 780 ms | S 形立体光鞭、鞭梢金星、三层拖尾刀光 |
| E 风之伤 | `SesshomaruWindScar.mdx` | `WindScar.mdx` | 2,134 | 890 ms | 月牙风暴墙 + 水平风刃 + 地面风痕（760 长度） |
| E 风切命中 | `SesshomaruWindHit.mdx` | `WindHit.mdx` | 1,834 | 440 ms | 三向风刃交叉，命中反馈与风之伤共用青色风系 |
| R 崩裂斩 | `SesshomaruFangCut.mdx` | `FangCut.mdx` | 3,340 | 650 ms | 紫红斜劈月牙 + 爆碎晶簇 |
| R 崩坏路径 | `SesshomaruFangPath.mdx` | `FangPath.mdx` | 2,040 | 820 ms | 600 长度地面裂谷、两侧獠牙与能量唇 |
| R 崩坏 | `SesshomaruFangCrack.mdx` | `FangCrack.mdx` | 2,804 | 550 ms | 放射裂纹、晶冠与环状冲击 |
| R 终爆 | `SesshomaruFangBreak.mdx` | `FangBreak.mdx` | 4,662 | 980 ms | 巨型獠牙晶柱、双层冲击环与碎晶风暴 |

所有文件都在 `tools/vfx_studio` 工坊的 **工作区** 中登记为中文名，搜索「杀生丸」即可看到。
工坊仍可通过「技能回放 / 试装」对单个模型、本体动作和挂点做组合验证。

## Blender 工程

- 总工程：`SesshomaruVFX.blend`（10 个独立 Scene，贴图已打包进文件）
- 单场景工程：`blender/<VenomClaw|VenomFan|VenomBite|LightWhip|WindScar|WindHit|FangCut|FangPath|FangCrack|FangBreak>.blend`
- 每个场景都含有：真实网格、UV、以 `Bone_*` 空物体驱动的骨骼变换关键帧、摄像机、摄影棚地面与灯光。
- 建模约定：War3 坐标 `+X` 向前、`+Y` 向左、`+Z` 向上，30 fps；关键帧单位换算为毫秒。
- 刀光网格：`lens` 菱形截面（上下两面、带脊线）实现“有刃口”的体积，外层用更宽的暗鞘、中层为 `SessBrush`
  拉丝、内层为 `SessEdge` 高光刀刃；每个部件都是一个独立的 `geoset`，按 `AddAlpha` / `Blend` 材质分层。
- 贴图：`assets/textures/sesshomaru/Sess*.blp`（8 张，256×256 / 128×128，BLP1 调色板+Alpha）。
  UV 的非滚动轴向端部已做透明收边，使用到的中心线网格在端点同步收尖。

## 预览

- `blender_stills/*.png`：Blender Cycles 单帧美术渲染（10 张）
- `models/vfx__sesshomaru__*.png`：工坊 DX9 离屏胶片条（10 张，暗石板 / 亮草地对比）
- `replay/H015_q_slope.png`、`H015_w_slope.png`、`H015_e_slope.png`、`H015_r_slope.png`：
  以本组资源接入 H015 技能时序后的真 Lua 沙盒回放（地形 slope，靶子 pack，目标 220,0）
- `SesshomaruSkills_Replay.png`：Q/W/E/R 四联回放总览
- `SesshomaruCombo_WQR.png`：光鞭 → 毒华爪 → 爆碎牙连招回放

> 回放是在隔离资源目录中把本组 10 个模型临时映射到当前 H015 使用的 `H015_*` 名称后录制的；
> 未改写项目 Lua 或工坊代码。
> 当前 H015 的 Lua 编排实际引用 `wave/vfx/H015_*.mdx` 文件；该套文件与本组工作区资产互为独立套件，
> 本组没有替换或修改它们。

## 验收记录

- `python tools/vfx_studio/vfx_audit.py --dir wave --strict-vfx`：0 error / 0 warning，MDX800 与 `AddAlpha(4)` 通过。
- `python tools/vfx_studio/render_preview.py --resource-dir assets --model ...`：10 张胶片条全部 `err=0 warn=0`。
- 真 Lua 技能回放：Q/W/E/R 与 WQR 均为 `err=0`，`maxTipErr` 0.34–0.87u。
- `assets/catalog.json` 已登记 10 个模型（工作区 219 个模型，特效 140 项）。
- `map/table/imp.ini` 已登记工作区副本对应的通用运行版文件与 8 张贴图。

## 约束

本组制作没有修改任何 `.lua` / `.py` / `.js` / `.html` / `.css` / `.cjs` 文件。
只新增了美术资源、Blender 工程、预览图以及工作区/运行版资源清单数据。
