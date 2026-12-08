# War3 Live-Lua UI Studio（伪实机 UI 编辑器）设计文档

> 日期：2026-12-08  
> 阶段定位：两阶段计划的**阶段一**（阶段一构建伪实机 UI 编辑器并验证现有界面；阶段二再借助本工具吸收参考生存图设计，重构《碎渊高塔 / Astral Spire》HUD）。  
> 工具目录：`tools/ui_studio/`（纯本地开发工具，不进入 `scripts/` 运行时与 `.w3x` 打包）。

---

## 1. 目标与动机（Intent & Why）

当前在 macOS 上迭代 Warcraft III 1.27a / KKWE 的 `DzFrame` UI 存在两个核心痛点：
1. **肉眼验收成本高**：每次调整坐标、字号、配色或重构 HUD 都需要打包 `.w3x` 并切到 Windows KKWE 实机进图查看，反馈周期长。
2. **AI 闭环验证缺失**：AI 修改 Lua UI 代码后无法直接看到真实渲染效果，容易遗漏控件重叠、文字溢出、与原版底栏/背包/技能栏冲突等视觉缺陷。

**核心意图**：基于项目全量 UI 均已收口至 `Bridge.UI`（共 28 个封装调用、零自定义 FDF）且全量贴图均位于 `map/resource/` 的现状，构建一套**直接执行真实 Lua UI 代码**的本地所见即所得（WYSIWYG）伪实机 UI 编辑器与离屏验证工具，让**人类直观交互与拖拽微调**和**AI 命令行秒级出图与布局体检**共用同一份真实 `DzFrame` 渲染真源。

---

## 2. 范围界定（Goals / Non-Goals / Anti-Goals）

### Goals（必须达成）
1. **零侵入跑通真实 Lua 代码**：不修改 `scripts/` 业务代码与五层架构，直接运行真实的 `modules.main`、`modes.astral_spire`、`ui.spire_ui`、`ui_core.panel_hero_status`、`ui_core.panel_draft`、`ui_core.panel_meta`、`ui_core.ui_kit`、`ui_core.ui_pool`、`config.ui_layout_cfg`。
2. **精准 War3 `0.80 × 0.60` 布局解算**：完整支持左下原点 `0.80 × 0.60` 坐标系、全部 9 锚点（`TOP_LEFT..BOTTOM_RIGHT`）、`setAbsPos` / `setRelPos` / `DzFrameSetAllPoints` / `setSize` / `setVisible`（父级联显隐） / `setAlpha`（级联透明） / `setTexture` / `setText`（含 `|cffRRGGBB...|r` 与 `\n`） / `setIgnoreTrackEvents` / `onEvent`（`CLICK`/`ENTER`/`LEAVE`/`UP`）。
3. **原生 War3 控件参考与真实现有探测兼容**：在沙箱内构造真实坐标的 War3 原生参考框架（小地图、3D 头像、`SimpleInfoPanelUnitDetail`、6 格物品栏 `InventoryButton_0..5`、12 格指令栏、顶部资源条），既能作为画布底图参考，也能让 `panel_hero_status.lua` 内的 `detectDockWidth()` 与 `resolveNativeHidden()` 真实执行而不走假分支。
4. **真实 `.blp` 贴图解码**：复用 `docs/py/war3_art_lib.py` 的 `decode_blp1_to_rgba` 实时解码 `map/resource/**/*.blp`（路径大小写不敏感、反斜杠归一化、mtime 缓存）；对于未解包的 War3 内置 `ReplaceableTextures\*` 图标，自动生成带短名称标识的 64×64 清晰占位图，绝不出现裂图。
5. **12 个一键场景预设**：通过真实 `UiSync` / 游戏模块状态切换驱动，覆盖《碎渊高塔》全部界面状态（大厅、单人战斗、4 人联机战斗、三选一、选门、装备、技能、黑市商店、虚空奇遇、塔魂天赋、局外档案、15F 凯旋抉择）。
6. **浏览器双模式（交互模式 + 编辑模式）**：
   - 交互模式：点击按钮真正触发 Lua `CLICK` 回调与 `UiSync` 状态迁移，悬停触发 `ENTER`/`LEAVE` 显示真实 Tooltip。
   - 编辑模式：点选画布元素或左侧 Frame 树，实时查看坐标/锚点/贴图/源码创建位置（`file:line`）；支持拖拽位移、拉边缩放、中心线/原生底栏边缘自动吸附；支持切换 `4:3 基准` / `16:9 实机拉伸` / `16:9 等比留边` 视口，并支持加载外部游戏截图作为半透明参考底图。
7. **安全配置写回与 Lua 片段导出**：
   - 已绑定到 `scripts/config/ui_layout_cfg.lua` 的布局块，支持「保存写回配置」——只精确替换目标数值字段、完整保留注释和缩进，写入前强制通过 `lua` 语法加载校验并原子替换。
   - 尚未收口到配置表的内联定位控件（标注为“内联 Lua”），支持画布实时覆盖预览，并提供一键复制精确 `Bridge.UI.setAbsPos / setRelPos / setSize` 代码补丁。
8. **AI 同源离屏渲染与自动布局体检（CLI）**：通过同一套 Lua 沙箱输出 + Python Pillow 一键批量渲染多场景高清 PNG，并同步输出 JSON/终端布局审计报告（越界、遮挡原生背包/技能栏、同级可点击按钮重叠、文本溢出启发式告警）。

### Non-Goals（本期不做）
- 不做“从零拖入未知组件生成全新业务逻辑代码”的无代码拼装器。
- 不做 3D MDX 模型或地形实时渲染（底层游戏画面用深色竞技场底图或用户导入的实机截图代替）。
- 不在本阶段修改《碎渊高塔》现有 HUD 视觉与业务布局（那是阶段二的工作）。
- 不引入 Node/npm 打包工具链或额外第三方 Python 包（仅依赖系统已有 `lua`、`python3` 与已安装的 `Pillow 11.3.0`）。

### Anti-Goals（绝不能发生）
- 浏览器预览与真实 Lua 代码脱节（出现双份手工维护的假 HTML 面板）。
- 写回 `ui_layout_cfg.lua` 时破坏注释、格式或引入 Lua 5.3.6 不兼容语法。
- 工具文件导致 `python3 docs/py/check_gameplay.py` 或 `docs/py/build_map.py` 失败，或被误打入 `.w3x`。

---

## 3. 架构方案对比（Approaches）

在讨论中评估了三种实现路径：

| 方案 | 做法 | 优缺点与取舍 | 结论 |
|---|---|---|---|
| **方案 1（已选定）** | **真实 `lua` 沙箱子进程 + 零依赖 Python Web 编辑器 + 同源 Pillow 离屏渲染与布局体检** | 零外部构建依赖；浏览器编辑与 AI CLI 离屏截图共用同一套真实 Lua 沙箱和 `0.80×0.60` 几何解算器；AI 无需开浏览器即可秒级批量出图与自动检错。取舍：需维护约 200 行 Pillow 绘制代码。 | **采用** |
| **方案 2** | 真实 `lua` 沙箱 + Python Web 编辑器，AI 自检改为调用 Playwright/Chromium 截屏 | 浏览器与 AI 渲染引擎完全一致；但依赖无头浏览器环境，批量截图慢，且不便做纯命令行布局门禁。 | 放弃 |
| **方案 3** | 在地图 Lua 内写 KKWE 实机拖拽调试界面 | 仍须打包 `.w3x` 并切 Windows KKWE 运行，AI 在 macOS 上完全无法闭环验证，违背初衷。 | 排除 |

---

## 4. 系统架构与数据流

```text
                ┌───────────────────────────────────────────────────────┐
                │            scripts/ (真实游戏 Lua 代码，只读加载)          │
                │  ui_layout_cfg / ui_kit / ui_pool / panel_* / spire_ui │
                └───────────────────────────┬───────────────────────────┘
                                            │ require()
                                            ▼
┌───────────────────────────────────────────────────────────────────────────────────┐
│  tools/ui_studio/lua_sandbox.lua  (长驻 lua 子进程，JSON-Line RPC over stdin/stdout) │
│  • 完整 Mock Bridge.UI (28 API) + Bridge.japi + 原生 OriginFrame 树                 │
│  • 12 套场景 Seeder（通过真实 UiSync / Mode / Buff / Equip / Coop 状态驱动）         │
│  • 锚点几何解算器 (0.80×0.60) + 帧覆盖层 (Edit Overrides) + 点击/悬停派发器           │
└──────────────────────────┬─────────────────────────────────┬──────────────────────┘
                           │ Frame Snapshot JSON             │ Frame Snapshot JSON
                           ▼                                 ▼
     ┌───────────────────────────────────────┐  ┌────────────────────────────────────┐
     │  tools/ui_studio/server.py            │  │ tools/ui_studio/render_preview.py  │
     │  • HTTP API + 静态 Web 编辑器          │  │ • CLI 批量渲染多场景 PNG (Pillow)    │
     │  • blp_resolver.py (BLP1->PNG 缓存)   │  │ • 复用 blp_resolver.py 解码真实贴图  │
     │  • layout_writer.py (写回配置表)       │  │ • layout_audit.py 输出体检报告      │
     │  • layout_audit.py (实时问题标记)      │  └────────────────────────────────────┘
     └───────────────────┬───────────────────┘
                         │ HTTP / JSON / PNG
                         ▼
     ┌───────────────────────────────────────┐
     │  tools/ui_studio/web/ (纯原生 HTML/JS) │
     │  • 交互模式 / 编辑模式一键切换          │
     │  • 4:3 / 16:9 视口 + 原生底栏 + 垫底图  │
     │  • 拖拽改位置/尺寸 + 吸附 + 写回配置     │
     └───────────────────────────────────────┘
```

### 目录结构（全部隔离在 `tools/ui_studio/`）
```text
tools/ui_studio/
├── json_codec.lua          # 轻量纯 Lua 5.3/5.4 JSON 编解码器（零依赖）
├── lua_sandbox.lua         # 真实 Lua UI 伪实机内核 + 12 场景驱动 + RPC 循环
├── blp_resolver.py         # map/resource/**/*.blp 索引、BLP1->PNG 缓存、内置图标占位生成
├── sandbox_client.py       # lua 子进程封装（启动/RPC/超时保护/热重载/错误捕获）
├── layout_audit.py         # 布局体检器（越界/原生底栏碰撞/同级按钮重叠/文本溢出估算）
├── layout_writer.py        # 配置绑定清单 + ui_layout_cfg.lua 注释无损写回 + Lua 补丁生成
├── render_preview.py       # AI & 命令行离屏 PNG 渲染与体检 CLI
├── server.py               # 本地 Web 编辑器后端服务（ThreadingHTTPServer）
├── web/
│   ├── index.html          # 三栏工作台骨架
│   ├── style.css           # 暗色工具栏与高对比画布样式
│   └── app.js              # 画布渲染、|cff...|r 富文本、交互派发、拖拽缩放、吸附与保存
└── test_ui_studio.py       # 自动化自测套件（unittest）
```

---

## 5. 关键模块详细契约

### 5.1 Lua 伪实机沙箱（`lua_sandbox.lua`）
- **Bridge Mock 完备性**：
  - 完整实现当前 UI 用到的全部 28 个接口，并额外预留阶段二可能会用到的原生帧控制接口（`DzFrameGetCommandBarButton`、`DzFrameGetItemBarButton`、`DzFrameGetMinimap`、`DzFrameGetPortrait`、`DzFrameSetLevel`、`DzFrameSetVertexColor`）。
  - **原生 OriginFrame 树**：在启动时预建以下真实 War3 基准坐标的原生参考框：
    - `top_bar`（顶部资源条）：`x=0.000, y=0.576, w=0.800, h=0.024`
    - `minimap`（左下小地图）：`x=0.010, y=0.006, w=0.140, h=0.140`
    - `portrait`（3D 头像）：`x=0.200, y=0.018, w=0.060, h=0.088`（父节点为 `SimpleInfoPanelUnitDetail`）
    - `unit_detail`（底部信息槽）：`x=0.196, y=0.000, w=0.314, h=0.145`（含 `SimpleNameValue` 等 13 个可按名隐藏的子 SimpleFrame）
    - `inventory`（2×3 物品栏，`InventoryButton_0..5`）：`x=0.514, y=0.000, w=0.086, h=0.146`
    - `command_bar`（4×3 指令技能栏）：`x=0.604, y=0.000, w=0.192, h=0.154`
  - 当业务 Lua 调用 `setPortraitVisible(false)` 或 `setSimpleFrameVisible(f, false)` 时，同步更新对应原生框可见状态，并在快照 `nativeFrames` 中如实反映。
  - **调试溯源**：每次创建 Frame 时记录 `debug.getinfo` 找到的首个 `scripts/` 调用栈 `file:line`，随快照输出为 `sourceTag`，便于定位硬编码位置。
- **锚点解算规则**：
  - 坐标系：`X ∈ [0.0, 0.80]`（左→右），`Y ∈ [0.0, 0.60]`（下→上）。
  - 9 锚点归一化系数 `(ax, ay)`：`LEFT=0 / CENTER=0.5 / RIGHT=1`，`BOTTOM=0 / CENTER=0.5 / TOP=1`。
  - `abs(anchor, px, py)` → `left = px - ax * w`，`bottom = py - ay * h`。
  - `rel(anchor, relFrame, relAnchor, ox, oy)` → 先递归解算 `relFrame`（防环保护），再取参考点 `(rel.left + rax * rel.w + ox, rel.bottom + ray * rel.h + oy)` 计算自身 `(left, bottom)`。
  - `all(relFrame)` → 直接继承 `relFrame` 的 `(left, bottom, w, h)`。
  - 若某 Frame 存在编辑态 `override`（`{ left, bottom, w, h }` 或 `{ ox, oy, w, h }`），在解算该 Frame 时优先应用覆盖值，且所有以它为父级或相对参考的子 Frame 自动联动更新（做到真正所见即所得）。
- **12 个内置场景预设（`set_scene`）**：
  1. `lobby`：启动态大厅（6 英雄选择、AI 伙伴、N1~N4、起手流派）。
  2. `combat`：执行 `spire_start` 进入 1F 常规战斗，选中本机英雄（青莲剑仙或指定英雄），注入 4 个测试 Buff 与星尘/击杀数据，刷新 `SpireUI` 与 `PanelHeroStatus`。
  3. `combat_coop4`：4 人类玩家联机环境（`activeUsers = {0,1,2,3}`），造出 4 名玩家实时输出与 1 名倒地队友进度、精英悬赏/生存房倒计时、8 个活跃 Buff，充分压测多行战报与 Buff 换行。
  4. `draft`：进入战斗后触发真实 `Draft.roll` + `SpireUI.showDraft(..., canReroll=true)`，展示 3 张带品质色与图标的三选一卡牌 + 重随按钮。
  5. `portals`：清完当前房并完成选卡，打开 3 扇不同房型（战斗/精英/商店或奇遇）的能量门面板。
  6. `equip`：为玩家装备 4 个部位（2~5 阶不同品质武器/护甲/饰品/机动）后打开 2×2 装备面板。
  7. `skills`：设置英雄 Lv.6 + 2 技能点，打开技能加点面板（覆盖已解锁可升、已解锁等级不足、未解锁状态）。
  8. `shop`：切到黑市营地阶段，打开 3 卡商品 + 底部 5 按钮商店弹窗。
  9. `event`：切到虚空奇遇阶段，打开 3 选 1 奇遇/诅咒契约弹窗。
  10. `talents`：注入局外 `soulShards = 120` 与部分天赋等级，打开塔魂永久天赋弹窗。
  11. `meta`：注入通关 12 次与最高无尽 24 层存档记录，打开 `PanelMeta` 局外档案弹窗。
  12. `victory`：模拟 15F 通关后进入 `post_victory`，打开凯旋/无尽二选一弹窗。
- **RPC 协议（单行 JSON 请求 → 单行 JSON 响应）**：
  - 支持命令：`set_scene`（含可选 `heroId`、`roomKind`）、`get_snapshot`、`click`（按 `frameId` 触发真实 `CLICK` 回调并刷新）、`hover`（`frameId` 或 `nil`，自动触发旧帧 `LEAVE` 与新帧 `ENTER`）、`set_override` / `clear_overrides`、`tick`（推进模拟计时器 `dt` 秒，便于测冷却/倒计时）、`reload`（由 Python 重启子进程完成完全干净的 Lua 重载）。

### 5.2 快照 Schema（Lua → Python & Web 共用）
```json
{
  "ok": true,
  "meta": {
    "scene": "combat",
    "floor": 1,
    "phase": "room_combat",
    "heroId": "H001",
    "luaErrors": []
  },
  "nativeFrames": [
    { "id": "native_minimap", "name": "Minimap", "rect": { "x": 0.010, "y": 0.006, "w": 0.140, "h": 0.140 }, "visible": true }
  ],
  "frames": [
    {
      "id": 12,
      "name": "spire_hud_bar",
      "parentId": 0,
      "tag": "BACKDROP",
      "visible": true,
      "effectiveVisible": true,
      "alpha": 255,
      "effectiveAlpha": 255,
      "ignoreTrack": false,
      "level": 0,
      "rect": { "x": 0.030, "y": 0.524, "w": 0.740, "h": 0.046 },
      "point": { "kind": "abs", "anchor": 1, "x": 0.40, "y": 0.570 },
      "texture": "ui\\border_gold.blp",
      "text": null,
      "fontSize": null,
      "align": null,
      "hasClick": false,
      "hasHover": false,
      "sourceTag": "scripts/ui/spire_ui.lua:233",
      "overridden": false
    }
  ]
}
```
> 渲染顺序严格按 `frames` 数组顺序（父先于子、同级按 `level` 升序 + 创建顺序升序）。

### 5.3 BLP1 贴图与图标解析（`blp_resolver.py`）
- 启动时递归扫描 `map/resource/` 建立 `normalized_lower_path -> real_path` 索引表。
- 收到路径（如 `ui\fill_obsidian.blp`、`common\icons\BTNCommonLongsword.blp`、`ReplaceableTextures\CommandButtons\BTNTome.blp`）：
  1. 统一将 `\` 转为 `/` 并转小写查本地索引。
  2. 命中本地 `.blp`：调用 `docs/py/war3_art_lib.py` 的 `decode_blp1_to_rgba()` 解码，转 RGBA PNG 缓存（按 `(path, mtime)` 失效，修改贴图后立即可见）。
  3. 若未命中（War3 客户端内置 `ReplaceableTextures\*`）：按路径哈希生成固定配色 + 精简图标名（如 `BTNTome` → `Tome`）的 64×64 带细边框占位 RGBA 图，保证布局尺寸、留白和辨识度清晰可见，并在检视器里标注 `内置占位`。

### 5.4 配置写回与补丁导出（`layout_writer.py`）
- **显式绑定表**：维护 `frameName -> ui_layout_cfg.lua 路径与字段映射`，首批内置：
  - `spire_battle_card` → `hud.battleCard`（`right`、`top`、`w`、`fullH`）
  - `hero_status_root` → `hud.heroStatus.dock`（`left`、`bottom`、`w`、`h`）
  - 后续阶段二重构时新增到 `ui_layout_cfg.lua` 的每个 HUD 模块（顶部状态条、悬浮遗物栏、任务卡等）都统一走配置表并登记于此。
- **注释无损写回算法**：
  - 用轻量括号深度状态机定位 `UiLayoutCfg.hud` 下对应嵌套表块（如 `battleCard = { ... }` 或 `heroStatus = { ... dock = { ... } }`），仅对表内目标键的数值字面量做精确区间替换（保留 3~4 位小数与原注释、对齐风格）。
  - 写入临时内容后调用本地 `lua` 加载执行该配置表并断言返回 `table` 且关键字段等于预期值；校验通过后原子覆盖原文件，失败则拒绝写入并返回明确报错。
- **未绑定 Frame 支持**：对尚为硬编码的控件（如当前 `spire_hud_bar`），检视器提供“复制 Lua 定位补丁”按钮，根据当前锚点生成可直接贴入代码的 `Bridge.UI.setAbsPos / setRelPos / setSize` 语句。

### 5.5 离屏 PNG 渲染器与自动布局体检（`render_preview.py` + `layout_audit.py`）
- **Pillow 渲染**：
  - 画布默认分辨率：`4:3` 为 `1280×960`，`16:9 拉伸` 为 `1600×900`，`16:9 等比留边` 为 `1600×900`（中央 `1200×900` 绘制 `0.80×0.60`，两侧标出宽屏安全扩展带）。
  - 字体回退链（自动探测本机可用文件）：`Hiragino Sans GB.ttc` → `PingFang.ttc` → `STHeiti Medium.ttc` → `Arial Unicode.ttf` → Pillow 默认字体。字号换算 `px = max(9, round(fontSize / 0.60 * canvasH * 0.88))`（与 War3 实际字高匹配，支持微调缩放系数）。
  - 完整解析 War3 `|cffRRGGBB` / `|r` 富文本、`\n` 强制换行与按宽度自动折行、9 种 `Bridge.UI.Align` 对齐及 1px 暗影描边。
  - 支持 `--native-hud`（叠画原生底栏/背包/技能栏/小地图轮廓与标签）与 `--debug-audit`（在 PNG 上直接红框标出体检告警控件）。
- **自动布局体检规则（`layout_audit.py`）**：
  1. `OUT_OF_BOUNDS`：可见 Frame 矩形超出 `[0, 0.80] × [0, 0.60]`（容差 `0.001`）。
  2. `NATIVE_COLLISION`：无模态弹窗打开时，非遮罩可见 Frame 与仍处于可见状态的原生 `inventory` 或 `command_bar` 或 `minimap` 交叠超过面积 5%（排除故意覆盖 `unit_detail` 的 `hero_status_root` 及其子孙）。
  3. `BUTTON_OVERLAP`：两个无祖先关系的可见可点击 `BUTTON`（或带 `hasClick` 的 Frame）交叠面积超过较小按钮面积 15%。
  4. `TEXT_OVERFLOW`：对可见 `TEXT` 帧按实际字体度量估算换行后高度（在 `render_preview.py` 使用精确字体宽度，在纯无字体环境使用等宽启发式系数），超出文本框高度 > 15% 时报 `warning`。
- **CLI 示例**：
  ```sh
  # 启动交互式 Web UI 编辑器
  python3 tools/ui_studio/server.py --port 8765

  # AI 一键批量渲染并做布局体检
  python3 tools/ui_studio/render_preview.py \
    --scenes lobby,combat,combat_coop4,draft,portals,equip,skills,shop,event,talents,meta,victory \
    --native-hud --out /tmp/ui_preview
  ```

### 5.6 浏览器前端工作台（`tools/ui_studio/web/`）
- **三栏布局**：
  - **左栏**：12 场景一键切换列表 + 可搜索/可过滤“仅可见”的 Frame 层级树 + 实时布局体检告警列表（点击告警直接高亮对应控件）。
  - **中栏**：
    - 顶工具条：`交互模式 / 编辑模式` 切换、视口比例（`4:3` / `16:9 拉伸` / `16:9 等比`）、开关（原生底栏轮廓、辅助网格、告警红框、参考底图与透明度滑条）、`热重载 Lua`、`导出当前画面 PNG`。
    - 主画布：按 War3 坐标精确渲染全部可见 Frame（`BACKDROP` 显示真实解码 `.blp` PNG，`TEXT` 解析 `|cff...|r` 富文本与对齐）；编辑态提供选中蓝框、8 方向缩放手柄、拖拽移动、吸附线（画布中线、原生底栏边缘、兄弟控件边缘）与方向键 `0.001` 微调。
  - **右栏（属性检视器）**：
    - 选中 Frame 名称、类型、创建源码位置（`file:line`）、绑定状态（已绑定配置项 / 内联 Lua）；
    - 数值精调输入框（`x / y / w / h / alpha / fontSize`，实时同步画布）；
    - 贴图预览与路径、原始文本内容；
    - 操作按钮：`保存写回 ui_layout_cfg.lua`（仅绑定帧启用）、`复制 Lua 定位补丁`、`撤销本帧修改`、`清空全部临时覆盖`。

---

## 6. 质量约束与验证方案

1. **隔离性验证**：运行现有门禁 `python3 docs/py/check_gameplay.py`，确认 0 新增报错、6 套原有 Lua 测试全部通过。
2. **工具自测套件（`tools/ui_studio/test_ui_studio.py`）**：
   - Lua 沙箱遍历全部 12 场景，断言 `luaErrors == []`、每个场景均产出有效可见 Frame 树；
   - 锚点几何解算单元测试（覆盖 9 锚点、`setRelPos` 链式父子、`DzFrameSetAllPoints`、父隐藏级联）；
   - 交互事件测试（在 `lobby` 点击切换英雄、`combat` 点击展开/折叠战报与切换弹窗、`draft` 点击卡片选卡并验证真实状态变化）；
   - BLP 解码与内置图标占位测试（确认 `ui\fill_obsidian.blp` 与 `ReplaceableTextures\...` 均返回合法 RGBA PNG）；
   - `layout_writer.py` 临时副本往返测试（写回后注释完整保留、Lua 解析值精确一致、非法修改被拦截拒绝）；
   - `render_preview.py` 端到端出图与 `layout_audit.py` 正反例测试（造出越界/按钮重叠帧必被检出）。
3. **视觉首验**：工具完工后，立即用 `render_preview.py` 渲染当前《碎渊高塔》全部核心界面给用户审阅，直接作为阶段二 HUD 重构的基线对照图。

---

## 7. 留给实现者自行决断的细节与已落定的工程约定

- **已落定的工程约定（本轮审查补充）**：
  - **场景切换零脏状态**：每次 `set_scene` 在独立 Lua 模块环境（复用 `tests/spire_ui_world_spec.lua` 的沙箱 `loadfile` 模式）初始化，避免 `spire_ui` / `panel_*` 单例状态（`_inited` / `_built`）在场景间串扰。
  - **富文本换行兼容**：Web 画布与 Pillow 离屏渲染同时兼容 `\n` 与 War3 原生 `|n` 换行符。
  - **`UiKit` 组合控件编辑体验**：`CreateBox` / `CreateButton` 由外框 + `_fill` + `_hit` 组成；编辑模式在画布点选时默认优先选中逻辑容器父帧（同时保留 Frame 树中精确选子帧的能力），拖拽缩放外框时联动同步 `_fill` 尺寸预览。
  - **运行环境兼容**：本机环境为 `Python 3.9.6` + `Pillow 11.3.0` + `Lua 5.5.1`；所有 Python 脚本均遵循 Python 3.9 语法（加 `from __future__ import annotations`），所有 Lua 代码保持 Lua 5.3.6 兼容写法。
- **实现阶段可自主决断的细节**：
  - Web 工作台暗色配色、快捷键绑定（建议 `E` 切交互/编辑、`G` 网格、`R` 重载、`Cmd/Ctrl+S` 保存）与参考底图上传实现方式（本地文件拖拽 `FileReader` 或服务端临时缓存均可）。
  - 原生 War3 底栏轮廓的视觉样式（线框 + 半透色块 + 标注字样，确保不抢自定义 UI 视觉焦点）。
  - 12 个场景 Seeder 中具体的英雄测试数值、Buff 列表与 4 人战报模拟伤害（贴近《碎渊高塔》中后期真实数值量级即可）。
