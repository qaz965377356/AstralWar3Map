# War3 1.27a / KKWE 特效与英雄模型伪实机工坊（`tools/vfx_studio/`）设计文档

> 日期：2026-12-08  
> 适用项目：AstralWar3Map（碎渊高塔 · Warcraft III 1.27a / KKWE Lua 5.3.6）  
> 关联规范：[AGENTS.md](../../../AGENTS.md) · [特效与模型制作规范.md](../../特效与模型制作规范.md) · [War3 UI 伪实机工坊设计](2026-12-08-war3-ui-studio-design.md)

---

## 1. 背景与目标（Intent & Why）

在魔兽争霸 III 1.27a / KKWE 地图开发中，3D 技能特效（VFX）与二次元/风格化英雄模型存在四类高频返工痛点：

1. **离线看亮、进魔兽发暗**：现有 [mdx800_codec.py](../../py/mdx800_codec.py#L1552) 离屏渲染器把 `MTLS FilterMode.Additive (3)` 和 `AddAlpha (4)` 混作同一公式，掩盖了 War3 DX9 中 `Additive (3)` 执行 `blendFunc(SRC_COLOR, ONE)`（中亮度压暗 70%～85% 且忽略 Alpha 淡出）的真实表现。实测仓库当前 78 个 `.mdx` 中仍有 **33 个文件（55 个材质层）** 处于 `FilterMode = 3`。
2. **浅色地形吃光与动画穿帮看不出**：静态暗底单帧图无法观察 `TXAN` UV 滚动接缝断层、`RIBB` 拖尾段数折角、`PRE2` 粒子重力/发射速率，也无法验证在亮草地/浅石板上的轮廓可读性。
3. **英雄模型与 3D 头像结构缺一体化体检**：角色模型需要逐项验证动作序列（`SEQS`）、挂点高度（`ATCH`）、点选碰撞球（`CLID`）、3D 头像相机取景（`CAMS`，避免头饰遮眼穿帮）、面数预算与双骨骼蒙皮变形。
4. **Lua 技能连招与 3D 变换依赖 Windows 实机试错**：`spire_skills.lua` / `spire_vfx_director.lua` 驱动的多特效编排（如 `AstralBeamRay` 3D 指向光束 `Reset → Scale → RotateY → RotateZ`、落点喷柱、0.15s 扫射焦痕、飞弹与 `ANcl` 动作保活）目前无法在 macOS 或无 War3 环境下直观回放和量化精度。

本工具（`tools/vfx_studio/`）旨在建立与 `tools/ui_studio/` 同源的 **零 npm、即开即用、伪实机保真** 3D 预览、自动体检与离屏视觉回归闭环，既供开发者在浏览器里 60fps 所见即所得调试，也供 AI 代理在修改模型/特效/技能后自动出图与体检自证。

---

## 2. 目标、非目标与反目标

### Goals（必须达成）
- **G1 · 真实二进制解析**：直接读取 `map/resource/` 下全部 78 个 `.mdx` 与 220 张 `.blp`（及未来任意 MDX800 文件），无需依赖 `vfx_model_forge.py` 的内存构建字典。
- **G2 · War3 1.27a DX9 混合保真**：WebGL2 实时视口与 NumPy 离屏渲染器均精确实现 War3 全部 7 种 `MTLS FilterMode`（特别精确区分 `Additive (3) = SRC_COLOR, ONE` 与 `AddAlpha (4) = SRC_ALPHA, ONE`），并提供一键 **「真实 DX9 vs 模拟改为 AddAlpha(4)」实时 A/B 切换**。
- **G3 · 英雄模型与 3D 头像验证**：支持多骨骼蒙皮（`MTGC` 等权平均，最多 4 骨/组）、全 `SEQS` 动作播放与逐帧拖拽、`CAMS` 3D 头像取景框直连、`ATCH` 挂点三维标注、`CLID` 碰撞球/盒线框、骨骼层级、线框/背面剔除诊断及 War3 比例参考体。
- **G4 · 自动化 VFX & 英雄模型体检**：静态 + 贴图像素级规则审计，涵盖二进制越界安全、贴图闭合、英雄必需 `SEQS/ATCH/CLID/CAMS`、面数预算、`MTLS Additive(3)` 暗化红线、`TXAN` 滚动 U 轴接缝/暗带检测、白膜过曝风险等。
- **G5 · 跨平台无头离屏渲染**：纯 Python（NumPy + Pillow）输出多帧 VFX 胶片条（支持暗石板 / 亮草地分屏对比）与英雄多视角/动作/头像体检表，无需外部浏览器或 GPU 驱动即可让 AI 与 CI 稳定看图复核。
- **G6 · 二期真 Lua 技能编排 3D 回放**：运行真实 `lua` 沙盒加载 `xg/effect.lua`、`engine_bridge.lua`、`projectile.lua`、`spire_skills.lua`、`spire_vfx_director.lua`，将英雄施法动作、精确 KKWE 3D 光束变换、飞弹、地面焦痕与飘字在同一个 WebGL2 3D 战场与离屏故事板中回放，并自动审计句柄泄露、光束末端 3D 落点误差与 `ANcl` 保活。

### Non-Goals（明确不做）
- 不做 3D 建模/雕刻/蒙皮权重编辑或 `.mdx` 二进制回写器（模型与特效生成仍归 `docs/py/*forge*.py` 与 Blender 脚本）。
- 不内置魔兽原版 MPQ 解包器（当前项目 78 个模型 0 个外部缺失贴图；若未来引入原版路径，通过可选 `--mpq-dir` 挂载外部解包目录或占位贴图处理）。
- 不追求模拟 War3 的水面折射、动态阴影贴图或全地形高度场编辑器（二期仅支持平地 + 可选斜坡高差以验证 `getTerrainZ` 与 3D 俯仰角）。

### Anti-Goals（绝不可犯的失败形态）
- **绝不粉饰 DX9 暗化**：默认模式绝对禁止把 `FilterMode = 3` 渲染成 `SRC_ALPHA, ONE`，否则工具会重复旧预览器“离线很亮、实机很暗”的误导。
- **绝不引入 npm / webpack / Node 构建链**：必须保持纯 Python 3.9+ 标准库 + Pillow/NumPy + 原生浏览器 WebGL2 ES Modules，确保开箱即用。
- **绝不让历史遗留的 33 个 `FilterMode = 3` 模型直接阻断现有主线 CI**：体检分级区分阻断级 `error`（二进制损坏、索引越界、贴图缺失）与视觉质量 `warning`（如历史 `FilterMode = 3`），并提供 `--strict-vfx` 供定向严审或后续全面升级后收紧。

---

## 3. 仓库现状与约束（已实测）

- **资产规模**：`map/resource/` 共 **78 个 `.mdx`**、**220 张 `.blp`**，**0 个缺失/外部 MPQ 贴图**。
- **Chunk 实测分布**：仅使用 15 类标准 MDX800 chunk：
  `VERS(78)`, `MODL(78)`, `SEQS(78)`, `MTLS(78)`, `TEXS(78)`, `GEOS(78)`, `BONE(78)`, `PIVT(78)`, `GEOA(74)`, `PRE2(71)`, `RIBB(60)`, `TXAN(30)`, `ATCH(11)`, `CLID(7)`, `CAMS(4)`。（解析器额外兼容跳过/解析 `GLBS`、`HELP`、`LITE`、`EVTS` 以支持未来第三方模型。）
- **蒙皮与材质标志实测**：
  - `GEOS` 最大单组骨骼数 `max(MTGC) = 2`（WebGL 与 NumPy 实现统一支持最多 4 骨等权平均）；
  - `MTLS` `FilterMode` 分布：`0(None):27`, `1(Transparent):4`, `2(Blend):44`, `3(Additive):55`, `4(AddAlpha):109`；
  - `MTLS` `ShadingFlags` 分布：`0x0`, `0x1(Unshaded)`, `0x10(TwoSided)`, `0x11`, `0x81(NoDepthSet+Unshaded)`, `0x90`, `0x91`；
  - `PRE2` 节点标志：`0x19000`, `0x59000`, `0x159000`（含 `0x100000 XYQuad` 贴地冲击波粒子、`0x8000 Unshaded`、`0x10000 SortPrimitivesFarZ`、`0x40000 Unfogged`）。
- **英雄与头像样本**：
  - 英雄主体：`astral/models/AstralMaiden.mdx`（207 KB）、`dafeiyu/models/DeepSeekWhale.mdx`（217 KB）、`swordimmortal/models/SwordImmortal.mdx`（140 KB）；
  - 3D 头像：`AstralMaiden_Portrait.mdx`、`DeepSeekWhale_Portrait.mdx`、`SwordImmortal_Portrait.mdx`（均含 `CAMS`）；
  - 交互道具/建筑：`CommonLootChest`、`CommonPotionShop`、`CommonRelicAltar`、`CommonWeaponShop` 等（含 `ATCH` + `CLID`）。
- **环境与兼容性**：Python 3.9+（须使用 `from __future__ import annotations`，禁用 f-string 表达式内反斜杠）、Pillow 11.3+、NumPy 2.0+、本地 `lua`（兼容 KKWE Lua 5.3.6）；`.gitignore` 须增补 `!tools/vfx_studio/`。

---

## 4. 方案对比与选型（Approaches）

| 方案 | 简述 | 权衡 | 结论 |
|---|---|---|---|
| **方案 A（已选）：WebGL2 伪实机工坊 + 离屏体检（两期联合架构）** | 一期覆盖全部 `.mdx/.blp` 资产级 60fps WebGL2 实时预览、DX9 精准混合、英雄/头像诊断、自动体检与 NumPy 离屏出图；二期复用同一视口与渲染器接入真 Lua 技能编排 3D 回放。 | 需实现完整 MDX800 解析与 WebGL2/NumPy 渲染器，但一次解决单模型、英雄模型与技能连招三大痛点，与 `tools/ui_studio/` 体验高度一致。 | **采用**（用户已确认按 A 执行并含英雄模型验证） |
| 方案 B：仅做一期资产级 WebGL 预览 | 不规划 Lua 技能编排回放层。 | 交付略快，但后续接 3D 光束和技能连招时可能需重构场景多实例接口。 | 舍弃（按统一多实例场景架构设计，分期交付无返工） |
| 方案 C：仅升级 Python 命令行离屏渲染 | 无浏览器交互视口，纯 CLI 出 PNG 与审计日志。 | 开发最省，但无法交互旋转视角、调慢放、看动态拖尾与实时 A/B 切换混合模式。 | 舍弃（将离屏能力作为方案 A 的无头子模块内置） |

### 分期实施节奏与本次实现边界（已明确）
为保证尽早可用且每期均可独立闭环验收，整个方案按**同构目录、两期独立计划**顺序推进：
- **Phase 1（本次实现计划范围，优先落地验收）**：完整 `mdx_parser.py` + `blp_cache.py` + `vfx_audit.py` + `software_eval.py` + `render_preview.py`（NumPy DX9 离屏出图）+ `server.py` + `web/`（WebGL2 60fps 实时视口，含 VFX 调试 + 英雄/3D 头像验证 + 实时 A/B 混合切换）+ `test_vfx_studio.py`（Phase 1 套件 #1～#5）+ `.gitignore` 与文档更新。
- **Phase 2（Phase 1 验收后的下一份实现计划，零重构扩展）**：`lua_vfx_sandbox.lua` + `skill_replay.py`（驱动 `spire_skills.lua` / `spire_vfx_director.lua` / `xg/effect.lua`）+ Web 端「技能连招 3D 回放」模式 + 5 项技能编排审计 + 离屏故事板导出 + `test_vfx_studio.py` 用例 #6。

> 前端 WebGL2 场景管理器从 Phase 1 起就按 **`SceneInstance[]`（多模型实例 + 独立 4×4 变换矩阵 + 独立时间偏移）** 设计，Phase 1 默认放置 1 个待检模型实例，Phase 2 零重构直接推入英雄 + 光束 + 爆点 + 焦痕 + 靶子多个实例。

---

## 5. 目录结构与模块职责

```text
tools/vfx_studio/
├── __init__.py
├── mdx_parser.py         # 权威 MDX800 二进制解析器（15+ chunks，统一服务于审计、离屏与 WebGL）
├── blp_cache.py          # BLP1 解码缓存（复用 docs/py/war3_art_lib.py + 贴图接缝/色度统计 + 可选 mpq 目录）
├── vfx_audit.py          # 自动化体检引擎（二进制安全 + 英雄/头像规范 + VFX DX9 混合/接缝/过曝审计）
├── software_eval.py      # 共享动画求值引擎（SEQS/BONE/TXAN/GEOA/PRE2/RIBB 采样，供 NumPy 离屏与测试共用）
├── render_preview.py     # 无头离屏 CLI（NumPy+Pillow 精确 DX9 软光栅：VFX 多帧分屏图 / 英雄多视角头像表 / 二期技能故事板）
├── lua_vfx_sandbox.lua   # [Phase 2] 真 Lua 沙盒（加载 xg/effect + bridge + projectile + spire_skills + spire_vfx_director）
├── skill_replay.py       # [Phase 2] Python 技能回放客户端与 3D 变换/句柄泄露/ANcl 保活审计器
├── server.py             # 零 npm Python ThreadingHTTPServer（--port --open --mpq-dir，热更新检测）
├── test_vfx_studio.py    # 自动化回归测试套件（解析全部 78 MDX、DX9 混合像素断言、审计单测、离屏出图与 HTTP 接口）
└── web/
    ├── index.html        # 三栏布局：左侧资产/技能浏览器 + 中央 WebGL2 3D 视口与时间轴 + 右侧体检/材质/英雄面板
    ├── style.css         # 与 ui_studio 一致的深色暗金工具主题
    ├── mdx_scene.js      # 前端 MDX 动画求值器（骨骼树、插值、TXAN、GEOA、PRE2 粒子模拟、RIBB 丝带历史点）
    ├── webgl_renderer.js # 原生 WebGL2 多实例渲染器（精确 DX9 7 种 FilterMode、阴影/光照、地面底衬、ATCH/CLID/骨骼叠加）
    └── app.js            # 交互控制（轨道/War3战斗/CAMS头像相机、时间轴、A/B 切换、热重载、二期技能回放条）
```

---

## 6. Phase 1 详细设计：资产与英雄模型伪实机工坊

### 6.1 权威 MDX800 解析器（`mdx_parser.py`）
- **解析范围**：严格按 War3 MDX800 小端二进制格式解析：
  - `VERS`（校验 `== 800`）、`MODL`（名称、boundsRadius、min/max extent、blendTime）、`SEQS`（序列名、`[start, end]` ms、nonLooping、moveSpeed、extent）、`GLBS`（全局序列时长数组，兼容第三方模型）；
  - `TEXS`（`replaceableId`、路径、`flags`）；
  - `MTLS`（每层 `filterMode 0..6`、`shadingFlags`、`textureId`、`tvertexAnimId`、`coordId`、`alpha`、`KMTA` 透明度轨、`KMTF` 切图轨）；
  - `TXAN`（`KTAT` UV 平移、`KTAR` UV 旋转、`KTAS` UV 缩放）；
  - `GEOS`（`VRTX`, `NRMS`, `PTYP`, `PCNT`, `PVTX`, `GNDX`, `MTGC`, `MATS`, `materialId`, `selectionGroup`, `UVAS`/`UVBS`；额外记录边界检查结果而非静默崩溃）；
  - `GEOA`（`geosetId`, `alpha`, `flags`, `color`, `KGAO`, `KGAC`；经核对 `4eb0da/war3-model`、`flowtsohg/mdx-m3-viewer` 与本项目 `mdx800_codec.py` 确认：**MDX800 二进制静态 `GEOA.color` 按 `[R, G, B]` 原样读取**，仅动态色轨 **`KGAC` 关键帧按 `[B, G, R]` → `[R, G, B]` 反转**，避免误将火/水特效红蓝互换）；
  - `BONE` / `HELP`（Node 头：`name`, `objectId`, `parentId`, `flags`, `KGTR`, `KGRT` 四元数 XYZW, `KGSC`；正确跳过/解析 Hermite 与 Bezier 入出切线）；
  - `PIVT`（每个 `objectId` 的枢轴 3D 坐标）；
  - `PRE2`（完整解析发射速率/重力/速度/发散角/寿命/长宽/行列翻页 `rows, cols`/三段颜色 **`SegmentColor` 按 MDX800 二进制 `[R, G, B]` 原样读取** /三段 Alpha/三段缩放/Head+Tail UV 区间/`filterMode`/节点标志 `XYQuad`、`Unshaded`、`ModelSpace`、`LineEmitter` 与动态轨 `KP2E/KP2S/KP2V/KP2G/KP2L/KP2W/KP2N`）；
  - `RIBB`（`heightAbove`, `heightBelow`, `alpha`, `color` **按 MDX800 二进制 `[R, G, B]` 原样读取**, `lifespan`, `textureSlot`, `emissionRate`, `rows`, `cols`, `materialId`, `gravity` 与动态轨 `KRHA/KRHB/KRAL/KRCO/KRTX/KRVS`）；
  - `ATCH`（Node 头 + `attachmentId` + `path` + `KATV`）；
  - `CLID`（Node 头 + `shape 0=Box / 2=Sphere` + 顶点与半径）；
  - `CAMS`（相机名、`position`, `fov` 弧度, `farClip`, `nearClip`, `targetPosition` + 动态轨 `KCTR/KCRL/KTTR`）。
- **传输格式**：`/api/model?path=...` 返回 JSON 元数据（`assetType` 自动分类为 `hero` / `portrait` / `prop` / `vfx`、`seqs`、`materials`、`bones`、`emitters`、`ribbons`、`attachments`、`collisions`、`cameras`、`stats`），其中 `GEOS` 顶点/法线/UV/索引以 base64 编码的 `Float32Array` / `Uint16Array` / `Uint8Array` 随 JSON 返回，200 KB 英雄模型单次请求 < 40 ms 解析 + 传输。

### 6.2 War3 1.27a DX9 精确渲染规格（WebGL2 与 NumPy 双端一致）

#### 1. 混合模式（`MTLS FilterMode`）与 A/B 覆盖
| FilterMode | 名称 | War3 1.27a DX9 真实混合（WebGL / NumPy） | 深度写入 (`depthMask`) | 备注 |
|---|---|---|---|---|
| `0` | `None (Opaque)` | 关闭混合 | `true`（受 `NoDepthSet` 覆盖） | 角色主网格默认 |
| `1` | `Transparent` | 关闭混合，片元 `alpha < 0.75` 丢弃 (`discard`) | `true` | 角色头发/睫毛/镂空 |
| `2` | `Blend` | `blendFunc(SRC_ALPHA, ONE_MINUS_SRC_ALPHA)` | `false` | 暗色底鞘/焦土/浓烟 |
| `3` | `Additive` | **`blendFunc(SRC_COLOR, ONE)`**（`dst + src * src`；忽略 Alpha 淡出，仅当 `alpha <= 0.004` 跳过绘制以匹配隐藏轨） | `false` | **真实复现 70%～85% 压暗与断层** |
| `4` | `AddAlpha` | **`blendFunc(SRC_ALPHA, ONE)`**（`dst + src * alpha`） | `false` | 推荐的线性全亮发光 |
| `5` | `Modulate` | `blendFunc(ZERO, SRC_COLOR)` | `false` | 正片叠底阴影 |
| `6` | `Modulate2x` | `blendFunc(DST_COLOR, SRC_COLOR)` | `false` | 双倍调制 |

- **`PRE2` 粒子发射器独立混合映射**（按 War3 实机规范）：`PRE2 FilterMode = 0 (Blend) → SRC_ALPHA, ONE_MINUS_SRC_ALPHA`，`1 (Additive) → SRC_ALPHA, ONE`（注意与 `MTLS 3` 不同，不平方压暗！），`2 (Modulate) → ZERO, SRC_COLOR`，`4 (AlphaKey) → alpha test`。
- **实时 A/B 切换开关（Web 视口工具栏）**：
  - 默认：**`War3 DX9 真实`**（按上表严格渲染）；
  - 切换：**`模拟 FilterMode 3→4 (AddAlpha)`**（仅在前端渲染阶段将 `MTLS FilterMode == 3` 临时映射为 `SRC_ALPHA, ONE`，方便直观对比修复前后的实机提亮收益）。
- **光照与阴影标志**：
  - 当 `shadingFlags & 0x01 (Unshaded)` 为 0（如英雄身体/盔甲/建筑）：启用 War3 风格主方向光（太阳光从前上斜射 + 柔和环境光 + 半球背光），避免角色变成一团纯平色块，并能清楚检验法线是否翻转；
  - 当 `Unshaded` 为 1：输出纯自发光颜色（`tex.rgb * geoTint * alpha`）；
  - 当 `shadingFlags & 0x10 (TwoSided)` 为 0：开启 `CULL_FACE`（背面剔除），并在前端提供「高亮背面片元（洋红）」诊断开关，秒查反转法线；
  - 当 `shadingFlags & 0x80 (NoDepthSet)` 为 1：强制 `depthMask(false)`；当 `shadingFlags & 0x40 (NoDepthTest)` 为 1：关闭深度测试。
- **渲染排序**：
  1. 地面底衬 + 网格 + 比例参照；
  2. 不透明与 AlphaTest 几何体（`FilterMode 0, 1`）；
  3. 透明 `Blend (2)` / `Modulate (5, 6)` 几何体与粒子（按距相机深度从远到近排序）；
  4. 加法发光 `Additive (3)` / `AddAlpha (4)` 几何体、丝带 `RIBB` 与粒子 `PRE2`（先绘制暗色 `Blend` 底衬，再叠亮色发光层，严格呈现双层对比法）；
  5. 诊断叠加层（`ATCH`、`CLID`、`BONE` 骨骼、`+X` 朝向轴）。

#### 2. 相机预设、底衬与英雄验证叠加层
- **相机预设（一键切换 + 鼠标左键轨道/右键平移/滚轮缩放）**：
  - **`War3 战斗俯视`（默认）**：俯角 `56°`（War3 标准默认视角）、方位角 `-90°`（正对南向）、距离 `1650`（对应默认中景缩放，并可一键切近景 `900` / 特写 `450`）、FOV `34°`；
  - **`正面 / 侧面 / 顶视`**：快速检查投射物沿 `+X` 轴方向、刀光弧度、人物站姿对称性；
  - **`CAMS 3D头像`**：当模型包含 `CAMS` 块（如 `*_Portrait.mdx` 或 `SwordImmortal.mdx`）时亮起，严格按 `CAMS` 的 `position`、`targetPosition`、`fov`、`near/far` 与 War3 头像框 `4:5` 裁切框预览，直接检查头冠/刘海遮眼或出框问题。
- **4 种地形底衬（一键切换）**：
  - **暗色星渊石板**（默认主场景风格，RGB ~32/38/48 带石砖纹理）
  - **明亮青草地**（RGB ~112/142/74 带斑驳草纹，专查“浅地吃光发白”）
  - **浅灰亮石砖**（RGB ~148/152/158，专查纯白光束过曝）
  - **纯黑校准底**（RGB 0/0/0，专查贴图黑边/矩形卡片硬边）
- **英雄与定向特效辅助叠加层（独立复选开关）**：
  - `128×128 地形网格` + `+X 基准尺`（标注 0 / 200 / 400 / 760 单位，验证光束基准长度与施法距离）；
  - `War3 比例参考体`（90 单位高半透明标准英雄轮廓盒 + 脚底选择圈）；
  - `ATCH 挂点`（3D 十字准星 + 屏幕浮标显示 `Origin / Chest / Head / Overhead / Weapon / Hand` 名称与 Z 高度）；
  - `CLID 碰撞体`（青色线框球/盒，验证点击判定区）；
  - `BONE 骨骼层级`（父子连线 + 枢轴点，排查骨骼脱节）；
  - `网格线框 / 反转背面洋红着色`（排查穿模、多余面数与法线反转）。

### 6.3 自动化体检引擎（`vfx_audit.py`）
执行单文件或全仓 78 文件体检，返回结构化 JSON `[{code, severity, category, target, message, suggestion}]`：

| 类别 | 规则代码 | 级别 | 检查内容 |
|---|---|---|---|
| **通用安全** | `MDX_PARSE_ERROR` / `MDX_VERSION_INVALID` | `error` | 文件损坏或 `VERS != 800` |
| **通用安全** | `GEOS_INDEX_OUT_OF_BOUNDS` | `error` | `PVTX` / `GNDX` / `MATS` / `materialId` / `boneId` 越界（进魔兽必闪退） |
| **通用安全** | `TEX_MISSING_OR_NOT_BLP1` | `error` | `TEXS` 贴图文件不存在或非 `BLP1` 魔数头 |
| **通用安全** | `BOUNDS_EXTENT_INVALID` | `warning` | `MODL` boundsRadius ≤ 0 或极小导致视角边缘闪隐 |
| **通用安全** | `SEQ_EMPTY_OR_INVALID` | `error` | 无 `SEQS` 或区间 `end <= start` |
| **VFX 红线** | `MTLS_ADDITIVE_DARKENING` | `warning`（`--strict-vfx` 升 `error`） | `MTLS` 层使用 `FilterMode = 3 (Additive)`，提示精确层号与改为 `4 (AddAlpha)` |
| **VFX 红线** | `TXAN_U_SEAM_GAP` | `warning` | 带 `TXAN` U 轴滚动的材质，像素级检测解码后 BLP1 左/右边界列均值差异与 U 首尾 5% 渐隐暗带 |
| **VFX 红线** | `WHITE_BLOWOUT_RISK` | `warning` | `AddAlpha/Additive` 几何体或丝带贴图近纯白（RGB 均值 > 235 且色度 < 12）却未在 `GEOA/RIBB` 设置非白染色 |
| **VFX 红线** | `PRE2_EXCESSIVE_RATE` | `warning` | 单模型总峰值粒子数估算 > 180（多人同屏掉帧风险） |
| **英雄规范** | `HERO_TRI_BUDGET` | `warning` (>6500) / `error` (>12000) | 主角色三角面超预算 |
| **英雄规范** | `HERO_SIZE_BUDGET` | `warning` (>280 KB) | 主角色文件体积过大 |
| **英雄规范** | `HERO_REQUIRED_SEQS` | `warning` | 缺少 `Stand / Walk / Attack / Spell / Death`（及信息提示 `Spell Channel` / `Decay|Dissipate`） |
| **英雄规范** | `HERO_REQUIRED_ATCH` | `warning` | 缺少 `Origin Ref / Chest Ref / Overhead Ref / Head Ref / Weapon Ref` |
| **英雄规范** | `HERO_MISSING_CLID` | `error` | 英雄或可点击建筑缺少 `CLID` 碰撞体（实机无法鼠标点选） |
| **英雄规范** | `HERO_MISSING_PORTRAIT` | `warning` | 英雄既无同名 `*_Portrait.mdx` 也无内嵌 `CAMS` 头像相机 |
| **头像规范** | `PORTRAIT_MISSING_CAMS` | `error` | `*_Portrait.mdx` 缺少 `CAMS` 相机 |
| **头像规范** | `PORTRAIT_CAMS_MISALIGNED` | `warning` | `CAMS` 目标点落在模型包围盒之外或视锥裁剪异常 |

> **自动资产类型判定（可在 UI 手动覆盖）**：文件名含 `_Portrait` → `portrait`；含 `CLID` 且（含 `Stand`+`Walk`+`Attack` 或面数 ≥ 1000）→ `hero`；含 `CLID` 或位于 `common/models/Common*Shop|Altar|Chest` → `prop`；其余 → `vfx`。

### 6.4 无头离屏渲染与视觉回归 CLI（`render_preview.py`）
复用 `mdx_parser.py` + `software_eval.py` + **NumPy 向量化软光栅**（不依赖浏览器、跨 macOS/Windows/Linux 确定性出图）：
- **VFX 预览模式**：`python3 tools/vfx_studio/render_preview.py --model astral/models/AstralBeamRay.mdx --out /tmp/vfx_preview`
  - 默认输出 **4 帧时间胶片条**（如序列 15%、40%、65%、85%）× **双底衬分屏（上排暗石板 / 下排亮草地）**，页眉自动标注模型名、三角面数、混合模式分布与体检红/黄警数；
  - 支持 `--ab-addalpha` 参数同图并排渲染「左：真实 DX9 `FilterMode 3` vs 右：模拟改用 `AddAlpha 4`」，直观量化亮度差异。
- **英雄模型体检表模式**：`python3 tools/vfx_studio/render_preview.py --model astral/models/AstralMaiden.mdx --out /tmp/vfx_preview`
  - 自动输出 **英雄全检拼图**：
    - 上排 4 格：War3 56° 战斗视角、正视图（叠加 `ATCH` 挂点与 `CLID` 碰撞圈）、侧视图（含 90 单位身高标尺）、背面/顶视图；
    - 下排 4 格：关键动作帧（`Stand`、`Attack`、`Spell`、`Spell Channel`）+ 若存在同名 `*_Portrait.mdx` 自动附带其 **`CAMS` 3D 头像取景图**！
- **批量体检与导出**：`--all-heroes`、`--dir astral/models`、`--audit-only`（全仓 78 个模型 < 2 秒出完整审计报告，支持 `--json` 与 `--strict-vfx`）。

---

## 7. Phase 2 详细设计：真 Lua 技能编排与 3D 光束回放

Phase 2 直接复用 Phase 1 的 `mdx_parser.py`、WebGL2 多实例 `SceneInstance[]` 引擎与 `render_preview.py`，仅新增两个轻量模块和一个前端模式页签：

### 7.1 真 Lua 特效沙盒（`lua_vfx_sandbox.lua`）
- 参照 `tools/ui_studio/lua_sandbox.lua` 的沙盒模式，桩化 `jass.common` / `jass.japi` / `jass.dzapi`，**原封不动加载游戏真实代码**：
  - `scripts/xg/effect.lua`（直接执行真实 `applyEffectOpts` / `setTransform` / `setYaw` 与左乘顺序）；
  - `scripts/bridge/engine_bridge.lua`、`scripts/core/entity.lua`、`scripts/core/projectile.lua`、`scripts/core/damage_pipeline.lua`、`scripts/core/buff_manager.lua`；
  - `scripts/modules/spire_skills.lua`、`scripts/modules/spire_vfx_director.lua`。
- 拦截底层 `japi` 调用并按真实左乘矩阵语义精确记录每一帧状态：
  - `AddSpecialEffect / AddSpecialEffectTarget / DestroyEffect`
  - `EXSetEffectXY / EXSetEffectZ / EXSetEffectSize / EXSetEffectSpeed`
  - `EXEffectMatReset / EXEffectMatScale / EXEffectMatRotateX / EXEffectMatRotateY / EXEffectMatRotateZ`（在桩内按 KKWE 实机左乘 `M = T_call * M` 实时维护 3×3 变换矩阵并随帧快照输出，同时记录原始调用序列供审计！）
  - `SetUnitX / SetUnitY / SetUnitPosition / SetUnitFlyHeight / SetUnitFacing / SetUnitAnimation`
  - `GetLocationZ`（支持可配置的平地 `z=0` 或斜坡地形函数 `z(x,y)`，验证地形高差下的 3D 俯冲光束精度！）
- 输入请求 `{cmd: "record_skill", heroId: "H009", slot: "R", targetX: 600, targetY: 220, terrainMode: "slope", duration: 4.5, dt: 0.05}` → 输出完整 90 帧 `ReplayTimeline` JSON（含所有单位位置/动作、所有特效实例的逐帧位置/4×4 矩阵/存活区间、飘字事件及技能审计结果）。

### 7.2 技能编排自动审计（`skill_replay.py`）
自动检测 [特效与模型制作规范](../../特效与模型制作规范.md) 第三章的全部 KKWE 红线：
1. **`SKILL_EFFECT_HANDLE_LEAK`**：技能结束 + 宽限期后仍有未销毁的持久特效句柄；
2. **`SKILL_BEAM_AIM_DRIFT`**：
   - **适用范围**：仅对带俯仰角（`pitchDeg ~= nil`）的 3D 指向光束（如 `H009:R` `AstralBeamRay`）做 3D 落点误差检验；对水平固定射程光束（`pitchDeg == nil`，如 `H010:Q` `WhaleHydroJet`、`H009:E` 闪现残影）仅校验 `yawDeg` 朝向与矩阵调用顺序，不做固定距离误报。
   - **落点基准**：将光束模型本地 `+X` 基准长度向量乘以记录到的真实左乘矩阵 `M`，计算末端世界坐标 `origin + M * [MODEL_LEN, 0, 0]`，与同帧动态配对的地面落点特效（`impactFx`）坐标比对（阈值 > 35 单位告警）；在单靶固定验证场景下同时校验落点收敛至锁定靶子坐标。
   - **矩阵调用序**：首次 `Effect.create`（继承 `AddSpecialEffect` 单位矩阵，不要求前置 `Reset`）须满足 `[Size(1.0) →] MatScale → RotateY → RotateZ`；后续 `Effect.setTransform` 刷新须满足 `EXEffectMatReset → [Size(1.0) →] MatScale → RotateY → RotateZ`。
3. **`SKILL_ANCL_ANIM_DROP`**：持续引导技能超过 `0.25s` 未重新保活 `spell channel` 动画；
4. **`SKILL_SETUNITPOS_SWALLOW`**：在 `cast` 同步调用栈内对施法者误调 `SetUnitPosition`（会吞掉 `ANcl` 原生冷却）；
5. **`SKILL_DEDUP_COLLISION`**：同一 0.1s 窗口、同一空间格子内触发 ≥2 次未带 `{ core = true }` 的 `Bridge.Effect.timed` 导致视觉被吞。

### 7.3 WebGL2 3D 技能战场回放与故事板
- 在浏览器顶部模式栏切换 **`[资产/英雄检查]` ↔ `[技能连招回放]`**：
  - 选择英雄（H001～H010，其中无自定义模型的英雄使用标准参照模型）、选择技能槽（`Q / W / E / R / D`）、拖拽目标靶子坐标与朝向（实时重录 360° 各个角度！）、切换平地/斜坡地形；
  - WebGL2 同屏渲染施法者英雄模型 + 动态动作 + 实时 3D 光束/飞弹/爆点/焦痕 + 目标靶子 + 光束理想瞄准激光辅助线（肉眼一眼看出光束尖端是否精准打在靶子身上！）。
- `render_preview.py --skill H009:R --target 600,220 --out /tmp/skill_preview` 导出 5 帧技能故事板 PNG，供 AI 改完技能脚本后自检。

---

## 8. 测试策略、门禁接入与工作流收口

- **`tools/vfx_studio/test_vfx_studio.py`（全自动 unittest 套件）**：
  1. 解析全部 78 个 `.mdx` 与 220 张 `.blp`，断言 0 解析异常、0 越界索引；
  2. DX9 混合公式像素级单测：构造已知 RGBA 合成测试图，验证 `FilterMode = 3 (Additive)` 精确产生 `dst + src * src` 压暗且忽略 `alpha = 0.25`，而 `FilterMode = 4 (AddAlpha)` 精确产生 `dst + src * alpha`；
  3. 审计规则单测：覆盖 `MTLS_ADDITIVE_DARKENING`、`TXAN_U_SEAM_GAP`、`WHITE_BLOWOUT_RISK`、`HERO_MISSING_CLID`、`PORTRAIT_MISSING_CAMS` 正反例；
  4. 无头离屏出图单测：分别渲染 1 个 VFX（`AstralBeamRay.mdx`）、1 个英雄（`AstralMaiden.mdx`）、1 个 3D 头像（`AstralMaiden_Portrait.mdx`），验证输出非纯色 PNG 与预期尺寸；
  5. HTTP 服务接口单测：启动临时端口验证 `/api/models`、`/api/model`、`/api/texture`、`/api/audit`；
  6. [Phase 2] 技能回放单测：在单静止靶子（`(480, 220)`，位于 680 索敌半径内）与可选斜坡地形夹具上录制 `H009:R`（3D 扫射光束）、`H008:Q/R`、`H010:Q/W/R`，断言 0 句柄泄露、`H009:R` 光束末端与配对 `impactFx` 3D 误差 < 25 单位、0 Lua 报错。
- **工作流与门禁接入**：
  - `.gitignore` 追加 `!tools/vfx_studio/`；
  - `docs/py/check_gameplay.py` 在检测到 NumPy + Pillow 时自动执行 `tools/vfx_studio/test_vfx_studio.py`；
  - 更新 `AGENTS.md`、`docs/特效与模型制作规范.md`、`docs/工具链与环境配置指南.md` 与 `.agents/skills/war3-vfx-mdx800-craft/SKILL.md`，将 `vfx_studio` 设为特效/英雄模型改动的标准预览与视觉回归步骤。

---

## 9. 设计决策说明（供确认）与留给实现的弹性项

### 我已做出的默认技术决策（如有异议可直接调整）
1. **默认分两期顺序落地（同构目录、零返工）**：先落地并验收 Phase 1（78 模型/英雄/头像 WebGL2 实时预览 + DX9 真实混合 + A/B 切换 + 自动体检 + NumPy 离屏图），再落地 Phase 2（真 Lua 技能连招与 3D 光束回放）。
2. **默认端口 `8776`**（避开 `ui_studio` 的 `8765`，两个工坊可同时并行开在浏览器两个标签页里）。
3. **无头离屏渲染采用 NumPy + Pillow 软光栅而非调用本机 Chrome**：保证 macOS/Windows/无界面 CI 环境 100% 确定性跑通且零外部进程脆弱性；交互体验则由浏览器原生 WebGL2 承担 60fps。
4. **33 个历史 `FilterMode = 3` 模型默认报 `warning` 而非阻断 `error`**：避免立刻红掉现有门禁，同时在工坊 UI 与 `--strict-vfx` 报告里高亮度列出清单，方便后续按批升级为 `AddAlpha (4)`。

### 留给实现阶段的合理自由度
- Web 端三栏面板的细微 CSS 间距、快捷键绑定（如 Space 播放/暂停、`[`/`]` 逐帧、1~5 切相机）与资产树搜索过滤交互细节；
- NumPy 软光栅的三角形批处理分块大小与纹理双线性/近邻采样性能权衡；
- `lua_vfx_sandbox.lua` 中辅助靶子单位的默认血量、站位间距与预设技能快捷列表。
