# 《碎渊高塔 / Astral Spire》HUD 布局与视觉升级设计文档（方案 A）

> 日期：2026-12-08  
> 阶段定位：两阶段计划的**阶段二**（借助阶段一已落地的 `tools/ui_studio/` 伪实机编辑器完成设计与视觉回归验收）。  
> 核心路线：**方案 A**（保留 War3 原生小地图、6 格背包与 12 格技能栏安全契约，重塑顶部、右侧双折叠卡、左侧流派羁绊条与中下三层 HUD，并彻底修复首轮体检暴露的 4 处叠层/溢出缺陷）。

---

## 1. 目标与动机（Intent & Why）

通过阶段一 `War3 UI Studio` 对现有《碎渊高塔》12 个场景的伪实机渲染体检，明确了两类核心改进点：
1. **必须根治的现存视觉缺陷**：
   - `spire_battle_card` 遮挡 `draft_modal` 第 3 张卡片与 `spire_equip` 右上 `[X]` 关闭按钮；
   - `spire_lobby` 顶部与 `spire_hud_bar` 底部重叠；
   - 大厅状态下打开 `PanelMeta`（档案）时，`meta` 处于 `"drawer"` 组而 `spire_lobby` 处于 `"spire_modals"` 组导致无法互斥，大厅盖在档案弹窗上方；
   - `spire_equip` 中 4 个 `spire_eq_tier_*` 副标题框高偏紧触发 `TEXT_OVERFLOW`。
2. **吸收参考生存图 UI 的高价值空间与层级设计（全接现有真实数据）**：
   - 拆散臃肿的 `w=0.74` 顶部大横条，把屏幕顶部视野还给战斗；
   - 把战斗中原本不可见的 35 件已收集遗物（`Relics.list`）做成参考图同款**底栏上方悬浮遗物槽**（带品质色边框、层数角标与悬停 Tooltip）；
   - 把 5 大流派羁绊（`SpireSynergy`）独立成**左侧窄条可折叠徽章列**；
   - 把房间机制（精英限时悬赏、元素反应计数、生存倒计时、车轮波次、Boss 血条）升格为参考图同款**右中可折叠「当前目标/悬赏卡」**（含进度条、奖励图标预览与快捷交互钮）；
   - 将右上战报卡升级为带英雄头像、状态色与 `万/亿` 大数输出的表格卡片；
   - 将底部 `PanelHeroStatus` 属性区升级为更清晰的**2 列结构化属性（白字数值 + 绿字百分比乘区 + 大数格式化）**。

---

## 2. 范围界定（Goals / Non-Goals / Anti-Goals）

### Goals
1. **五层架构零越界**：
   - `L1 scripts/core/` 零改动；
   - `L2 scripts/ui_core/panel_hero_status.lua` 与 `panel_meta.lua` 保持 100% 玩法无关（通过 `configure()` 注入可选额外角标与互斥组，兼容 `archive_meta_spec.lua` 等全部旧单测）；
   - `L3 scripts/ui/spire_ui.lua` 承载《碎渊高塔》专属新 HUD 模块。
2. **全量 HUD 坐标配置化 + Studio 绑定**：所有新旧常驻 HUD 区块坐标统一声明于 `scripts/config/ui_layout_cfg.lua`，同步登记进 `tools/ui_studio/layout_writer.py`，支持在 Web Studio 拖拽微调并无损写回配置。
3. **100% 零遮挡、零告警基线**：所有 12 个场景经 `tools/ui_studio/render_preview.py` 离屏渲染与 `layout_audit.py` 自动体检达到 **`luaErrors = 0`、`auditErrors = 0`、`auditWarnings = 0`**，并且肉眼视觉复检确认弹窗与常驻 HUD 零重叠。
4. **贴图资产零新增风险**：完全复用现有 26 张「曜金黑曜 Sunlit Obsidian」无损 BLP1 贴图与现有英雄/遗物/装备图标（零 `imp.ini` 漏登记风险）。
5. **联机异步安全与单帧预创建铁律**：全部新 HUD 帧在 `SpireUI.init()` 一次性预创建，运行期仅 `setVisible / setText / setTexture / setSize`，严禁高频建帧；所有鼠标点击一律走现有 `UiSync.request`，所有悬停 Tooltip 仅改本机视觉帧。

### Non-Goals
- 不隐藏或挪动 War3 原生小地图（`x:0.010..0.150`）、原生 6 格物品栏（`x:0.514..0.600`）与原生 12 格指令栏（`x:0.604..0.796`）。
- 不新增需要美术手绘的新 2D 立绘资源（英雄头像继续复用各自已有高清 `.blp` 图标）。
- 不改动战斗平衡、掉率、存档结构或技能机制代码。

### Anti-Goals
- 任意弹窗打开时被常驻 HUD 遮挡或盖住关闭按钮；
- 破坏 `tests/archive_meta_spec.lua`、`tests/spire_ui_world_spec.lua` 等任何现有 6 套测试或 `check_gameplay.py` 五层边界；
- 在非战斗/大厅阶段残留一堆空白或无意义战斗挂件。

---

## 3. 架构方案对比（Approaches）

| 方案 | 做法 | 取舍 | 结论 |
|---|---|---|---|
| **方案 A（已选定）** | 保留原生小地图/6格背包/12格技能栏安全契约；顶部拆成居中胶囊+右上资源条；右侧双折叠卡（战报+目标悬赏）；左侧窄条流派羁绊；中下三层（升级底栏 + 悬浮遗物槽/快捷功能带 + 上移 Buff 带） | 全分辨率与多版本 KKWE 实机兼容性最稳，零原生底栏黑边风险；底栏宽度维持 `0.314` 靠紧凑双列排版保证高可读。 | **采用** |
| **方案 B** | 隐藏左下原生小地图，把左下与中下打通成一体加宽底栏 | 横向空间更宽，最接近参考图底栏比例；但隐藏小地图与原生底栏遮罩在多分辨率 KKWE 实机需额外适配且失去小地图视野。 | 放弃 |

---

## 4. 全屏 `0.80 × 0.60` 布局坐标系与模块明细

### 4.1 区域坐标总表（全部收口至 `UiLayoutCfg.hud`）

| 区块 | 配置键（`UiLayoutCfg.hud.*`） | 根 Frame 名称 | 坐标（`0.80×0.60` 左下原点） | 避让校验 |
|---|---|---|---|---|
| **顶部居中状态胶囊** | `spireTopBanner` | `spire_top_banner` | `anchor=TOP, x=0.400, y=0.572, w=0.284, h=0.030` (`X:0.258..0.542, Y:0.542..0.572`) | 低于原生顶条 `0.576`；大厅隐藏 |
| **顶中折叠/选门胶囊钮** | `spireTopToggle` | `spire_top_toggle` | `anchor=TOP, x=0.400, y=0.539, w=0.092, h=0.020` (`X:0.354..0.446, Y:0.519..0.539`) | 紧贴顶栏下缘；弹窗打开时隐藏 |
| **顶部右侧资源条** | `spireResStrip` | `spire_res_strip` | `right=0.794, top=0.572, w=0.214, h=0.026` (`X:0.580..0.794, Y:0.546..0.572`) | 与顶中胶囊间隔 `0.038`；低于原生顶条 `0.576` |
| **右上可折叠战报卡** | `battleCard` | `spire_battle_card` | `right=0.794, top=0.540, w=0.214, fullH=0.172, miniH=0.024` (`X:0.580..0.794, Y:0.368..0.540`) | 弹窗打开自动隐藏 |
| **右中可折叠目标/悬赏卡** | `questCard` | `spire_quest_card` | `right=0.794, top=0.362, w=0.214, fullH=0.116, miniH=0.024` (`X:0.580..0.794, Y:0.246..0.362`) | 战报折叠时自动上移贴紧 `top=0.510`；下缘距技能栏 `0.154` 余 `0.092`；弹窗打开自动隐藏 |
| **左侧窄条流派羁绊列** | `synergyDock` | `spire_synergy_dock` | `left=0.006, top=0.486, w=0.096, fullH=0.162, miniH=0.024` (`X:0.006..0.102, Y:0.324..0.486`) | 下缘距小地图 `0.146` 余 `0.178`；弹窗打开自动隐藏 |
| **底栏上方悬浮遗物槽** | `relicBar` | `spire_relic_bar` | `left=0.196, bottom=0.149, w=0.190, h=0.032` (`X:0.196..0.386, Y:0.149..0.181`) | 紧贴底栏上缘 `0.145`（隙 `0.004`）；弹窗打开自动隐藏 |
| **底栏上方快捷功能带** | `actionDock` | `spire_action_dock` | `left=0.390, bottom=0.149, w=0.210, h=0.032` (`X:0.390..0.600, Y:0.149..0.181`) | 下缘 `0.149 >` 原生背包顶 `0.146`；右缘 `0.600 <` 原生技能栏左 `0.604`；弹窗打开自动隐藏 |
| **升级版英雄状态栏** | `heroStatus.dock` | `hero_status_root` | `left=0.196, bottom=0.000, w=0.314, h=0.145` (`X:0.196..0.510, Y:0.000..0.145`) | 保持 `detectDockWidth()` 严密避让小地图与背包 |
| **16 槽浮动 Buff 带** | `heroStatus.buffBottom` | `hero_buff_slot_*` | `left=0.196, bottom=0.186`, `buffSize=0.024, buffGap=0.004, buffCols=10` | 位于遗物槽 `0.181` 上方（隙 `0.005`），2 行顶 `0.238` |

### 4.2 各模块视觉与交互设计细节

#### A. 顶部减负双件套（`spire_top_banner` + `spire_top_toggle` + `spire_res_strip`）
- **`spire_top_banner`**：暗黑曜底（`fillObsidianHud`）+ 曜金框（`borderGold`），顶沿加一条 `h=0.002` 亮金饰条（`borderGoldBright`）。
  - 居中单行高对比文本：`第 7/15 层 · 古庭石阵 | 剩怪 8`；特殊房型右侧用语义色附加关键读数（精英悬赏橙字 `21s`、元素青字 `4/6`、生存绿字 `35s`、Boss 红字 `首领 72%`）。
- **`spire_top_toggle`**：暗金/翡翠小胶囊钮，挂在顶中条正下方（参考图 `战报 V` 位置）：
  - 正常战斗期：显示 `战报 ∨`（若右侧战报已收起）或 `战报 ∧`（点击一键同时切换右侧战报卡的折叠态）；
  - 清房待选门期（`portals` 可用）：切为亮绿/亮金高亮 `选门 (3)` 或 `待选 (1)`，点击直接打开路线选门面板。
- **`spire_res_strip`**：右上 3 段紧凑读数条（`fillObsidianHud` + `borderSlate`）：
  - `星尘 <大数>`（金） | `命数 <N>`（绿/红） | `Lv.<L> · N<D>`（青/白）。
  - 大厅阶段（`phase == "hub"`）仅显示必要信息，且当 `spire_lobby` 或其他全屏模态打开时，**`spire_top_banner` / `spire_top_toggle` / `spire_res_strip` 在大厅态一并隐藏**，确保大厅画面干净无重影。

#### B. 右上「队伍战报」卡片升级（`spire_battle_card`）
- 参考截图「玩家信息」表结构：
  - **标题栏**（`h=0.024`，`fillHeader`）：左 `队伍战报`，中右显示当前难度徽标（如 `N2 噩梦`），最右 `收/展` 按钮（`w=0.024, h=0.017`）。
  - **列头行**（`h=0.014`）：对齐显示 `玩家` · `状态` · `击杀` · `总输出`。
  - **4 行玩家条**（每行 `h=0.026`，交替暗色行底 `fillSlate` / `fillInset` 提升扫视对齐度）：
    - 左侧微型英雄头像 `0.020×0.020`（读取该玩家当前所选英雄的 `Balance.heroes[hid].icon`）；
    - 玩家标号与本机高亮（`P1(你)` 亮金 / `P2` 象牙白）；
    - 状态列（`82%` 绿 / `倒地60%` 闪烁红 / `阵亡` 灰）；
    - 击杀列（`24`）；
    - 总输出列（用 `UiKit.FormatNumber` 缩写，如 `4.83万` / `5.10亿`）。
  - **底部状态栏**（`h=0.018`）：有队友倒地时红底/红字醒目提示 `队友倒地！靠近墓碑 2.5s 拉起`，否则显示本层用时与总 DPS。
  - **联动布局**：折叠/展开战报卡时，动态重算下方 `spire_quest_card` 的 `top` 位置，保证双卡之间始终保持 `0.006` 紧致间距不留尴尬大空洞。

#### C. 右中新增「当前目标 / 悬赏卡」（`spire_quest_card`）
- 直接吸收参考截图右中「任务卡片」的三段式结构：
  - **标题栏**（`h=0.024`，`fillHeader`）：左 `当前目标`，右显示房型品质色标签（`精英悬赏` 紫 / `首领讨伐` 红 / `元素试炼` 青 / `生存防线` 绿 / `常规清剿` 银）+ `收/展` 折叠钮。
  - **目标与进度区**（`h=0.044`）：
    - 目标主标题（如 `35s 内击杀精英` / `触发元素反应` / `击败区域首领` / `清剿全部敌人`）+ 右侧进度读数（`剩 21s` / `4/6` / `HP 72%` / `剩 8`）；
    - 下方一条紧凑语义进度条（`UiKit.CreateProgressBar`，`h=0.009`：精英橙条、元素青条、Boss 红条、清怪金条）。
  - **奖励预览与快捷操作区**（`h=0.042`，暗凹槽 `fillInset`）：
    - 左侧品质边框奖励图标 `0.026×0.026`（按房型映射现有宝箱/遗物/星尘图标）+ 两行短文（`完成奖励` / `三选一遗物 + 星尘`）；
    - 右侧上下文动作按钮（`w=0.056, h=0.024`）：有 AI 伙伴战斗时显示 `AI:随行`（一键切换随行/突击/集火）；无 AI 战斗时显示 `装备`；清房后变为亮金 `选门`！

#### D. 左侧窄条「流派羁绊徽章列」（`spire_synergy_dock`）
- **标题栏**（`h=0.024`，`fillHeader`）：`羁绊` + `收/展` 折叠钮。
- **5 行流派条**（`flame / thunder / frost / blood / arcane`，每行 `h=0.025`）：
  - 品质边框图标 `0.019×0.019`（复用 `SYNERGY_BTN_ICONS`）；
  - 流派短名（`炽焰 / 疾雷 / 极寒 / 嗜血 / 秘法`）+ 右侧计数阶位（未激活 `0/2` 灰、2 阶 `2/4` 冰青、4 阶 `4/6` 史诗紫、6 阶 `6/6` 耀金）；
  - 透明 `BUTTON` 覆盖每行，**悬停触发 `UiKit.ShowTooltip`** 展示该流派当前件数与 2/4/6 阶共鸣效果说明（鼠标移开 `HideTooltip`）。

#### E. 底栏上方悬浮拓展双区（`spire_relic_bar` + `spire_action_dock`）
- **左侧 6 格悬浮遗物栏（`spire_relic_bar`，`w=0.190, h=0.032`）**：
  - 暗黑曜框底板（`fillObsidianHud` + `borderSlate`），内置 6 个均匀分布的 `0.026×0.026` 遗物槽（间距 `0.004`）：
    - 空槽以暗凹槽 `fillInset` + `borderDim` 呈现；
    - 有遗物时按 `rarity`（1~5）切换品质边框贴图（`UiLayoutCfg.rarityTex`），贴真实遗物 `icon`，右下角显示叠加层数（`x2`，单层留空）；
    - 拥有超过 6 件遗物时，第 6 槽显示最近获得的遗物并在左上角标 `+N` 汇总角标；
    - 每个槽位挂 `ENTER/LEAVE` 回调，**悬停弹出 `UiKit.ShowTooltip`** 展示遗物名（品质着色）、所属流派标签、叠层与详细效果（第 6 槽超 6 件时同时列出其余遗物简表）。
- **右侧 5 键快捷功能带（`spire_action_dock`，`w=0.210, h=0.032`）**：
  - 暗黑曜框底板 + 5 个紧凑精炼按钮（每钮 `w=0.038, h=0.024`，间距 `0.003`）：
    1. `闪步`（绿风格，CD 中动态显示 `2.4s`，点击发 `spire_dash`）
    2. `技能`（有未分配技能点时亮金高亮并显示 `技+2`，点击开 `spire_skills`）
    3. `装备`（板岩风格，点击开 `spire_equip`）
    4. `天赋`（暗金风格，点击开 `spire_talents`）
    5. `档案`（板岩风格，点击调用 `PanelMeta.toggle()`）

#### F. 底部英雄状态栏升级（L2 `scripts/ui_core/panel_hero_status.lua`）
- **保持 L2 玩法无关与原有安全契约**：`dock = { left = 0.196, bottom = 0.000, w = 0.314, h = 0.145 }` 与 `detectDockWidth()` 不变。
- **可选配置扩展**：`Panel.configure` 新增 `getExtraBadge(pid) -> string|nil`（《碎渊高塔》注入 `"命数 " .. reviveTokens`，其他模式不传时默认显示原有职业徽章）。
- **视觉与数据可读性升级**：
  - 血条数值改用 `UiKit.FormatNumber` 大数格式化（`<1万` 显示整数，`>=1万` 显示 `万/亿`），当 `total.regen > 0` 时在血条文本右侧附加绿字 `+<regen>/s`；
  - 压缩蓝条高度为 `0.013`（留出垂直空间给 2 行结构化属性区），专属机制条保持清晰可见（`h = 0.022`）；
  - 核心属性盒（`_coreBox`，`h = 0.034`）升级为 **2 行 3 列紧凑排版**：
    - 第 1 行：`攻 <值>(<绿字+dmgPct%>)`  |  `甲 <值>(<绿字+armorPct%> 或 <冰青减dmgReduce%>)`  |  `速 <值>`
    - 第 2 行：`力 <值>`  |  `敏 <值>`  |  `智 <值>`
    - 乘区显示规则（保持 L2 跨模式通用）：`dmgPct > 0` 显示 `(+X%)`；护甲旁优先显示 `armorPct > 0` 的 `(+X%)`，否则若 `dmgReduce > 0`（《碎渊高塔》冰霜流派/护盾遗物核心防御属性）显示 `(减X%)`（若两者皆有，则 `dmgReduce` 同时入底行扩展属性 `减伤 X%`）；为 0 时省略括号保持清爽！
  - `buffBottom` 在 `ui_layout_cfg.lua` 更新为 `0.186`（`buffSize = 0.024, buffGap = 0.004`），干净错开悬浮遗物槽（`y: 0.149..0.181`）。

#### G. 现存 4 处缺陷、大厅入口与模态联动收口
1. **全局模态避让 + 大厅防卡死回弹**：在 `SpireUI.init()` 注册 `UiPool.onModalStateChanged(isOpen)` 并在 `SpireUI.refresh()` 同步判定 `local modalOpen = UiPool.topModal() ~= nil`：
   - 凡有模态开启时，自动隐藏 `spire_battle_card`、`spire_quest_card`、`spire_synergy_dock`、`spire_relic_bar`、`spire_action_dock`、`spire_top_toggle`；
   - 大厅阶段（`floor <= 0` 或 `phase == "hub"`）同步隐藏 `spire_top_banner` 与 `spire_res_strip`，进入战斗后立即恢复；
   - **大厅防卡死回弹**：因为 `UiPool.open()` 组内切换模态时不会触发瞬时 `isOpen=false`，只有玩家主动点 `[X]` 关闭 `spire_talents` 或 `PanelMeta` 使全部模态清空时才会收到 `onModalStateChanged(false)`——此时若仍处于 `phase == "hub"` 且局未结束，自动重新打开 `spire_lobby`，彻底避免关闭子面板后大厅无入口软锁。
2. **大厅底部补齐「局外档案」按钮 + `PanelMeta` 互斥组配置化**：
   - `spire_lobby` 底部操作栏改为 4 键均衡排布：`准备就绪`（多人显示）、`踏入碎渊高塔 (1F)`（亮金主按钮）、`塔魂天赋`、`局外档案`（点击 `PanelMeta.toggle()`），确保开局前即可直接查看永久荣耀存档；
   - `PanelMeta.configure(opts)` 支持可选 `group`（默认仍为 `"drawer"`，100% 兼容 `tests/archive_meta_spec.lua`）；`SpireUI.init()` 传入 `group = "spire_modals"`，并在 `UiPool.registerGroup("spire_modals", ...)` 包含 `"meta"`，大厅点「局外档案」自动关闭大厅不叠窗。
3. **`spire_equip` 副标题防溢出**：将 `spire_eq_tier_*` 字号调为 `UiLayoutCfg.fonts.badge`（`0.0094`）、高度调为 `0.020`、微调纵向位置，消除全部 4 条 `TEXT_OVERFLOW` 告警。
4. **`spire_lobby` 垂直位置居中**：将大厅弹窗面板 `pos = { anchor = CENTER, x = 0.40, y = 0.315 }`，四周留白舒展且不压任何边栏。
5. **保持 `SpireUI.getSnapshot(pid)` 向下兼容**：原快照字段全部保留，仅新增只读展示字段（`relics`、`synergyCounts`、`synergyTiers`、`difficultyName`）供新 HUD 渲染。

---

## 5. 与 `tools/ui_studio/` 的同步联动

1. `tools/ui_studio/layout_writer.py` 的 `LAYOUT_BINDINGS` 同步登记全部 8 个常驻 HUD 根帧：
   - `spire_top_banner` → `UiLayoutCfg.hud.spireTopBanner`
   - `spire_top_toggle` → `UiLayoutCfg.hud.spireTopToggle`
   - `spire_res_strip` → `UiLayoutCfg.hud.spireResStrip`
   - `spire_battle_card` → `UiLayoutCfg.hud.battleCard`
   - `spire_quest_card` → `UiLayoutCfg.hud.questCard`
   - `spire_synergy_dock` → `UiLayoutCfg.hud.synergyDock`
   - `spire_relic_bar` → `UiLayoutCfg.hud.relicBar`
   - `spire_action_dock` → `UiLayoutCfg.hud.actionDock`
   - `hero_status_root` → `UiLayoutCfg.hud.heroStatus.dock`
2. `tools/ui_studio/lua_sandbox.lua` 的 `combat` / `combat_coop4` 场景补充调用 `SpireSynergy.grantRelic(0, ...)` 授予 4~5 件真实遗物（激活 2 阶/4 阶流派羁绊并带来 `dmgPct/armorPct` 乘区加成），确保伪实机预览能真实呈现遗物槽、流派激活态和属性绿字加成。
3. `tools/ui_studio/test_ui_studio.py` 同步升级断言（覆盖新战报/目标/羁绊折叠交互、遗物槽 Tooltip 悬停与 12 场景 `auditErrors == 0`、`auditWarnings == 0` 验收门禁）。

---

## 6. 验证方案

1. **全仓门禁**：`python3 docs/py/check_gameplay.py` 必须 100% 通过（五层隔离 + Lua 5.3.6 兼容 + 地形审计 + 全 6 套 Lua 回归测试，含新增的 `PanelMeta` `group` 互斥与 `SpireUI` 新快照字段断言）。
2. **UI Studio 自动化测试**：`python3 tools/ui_studio/test_ui_studio.py` 全绿（新增遗物悬停 Tooltip、战报+目标卡联动折叠、大厅点档案互斥测试）。
3. **12 场景离屏视觉 QA + 自动布局体检**：
   - 运行 `python3 tools/ui_studio/render_preview.py --native-hud --out <baseline_v2>`，同时跑 `4:3` 与 `16:9-stretch` 两套画幅；
   - 门禁要求：**全部 12 场景 `luaErr = 0`、`auditErr = 0`、`auditWarn = 0`**；
   - 逐张肉眼检查 `combat`、`combat_coop4`、`lobby`、`draft`、`equip`、`meta` 渲染 PNG，并与阶段一旧版图左右对照交付用户审阅。
4. **待 Windows KKWE 实机验证清单**（交接时列出）：单人/双端进图检查原版小地图/背包/技能栏无遮挡、悬停遗物与羁绊 Tooltip 不卡顿不吞 QWER 热键、16:9 宽屏下文字清晰无截断。

---

## 7. 留给实现者自行决断的细节

- 右侧战报卡在 1 人单机模式下的行高与留白处理（可紧凑显示本机 + AI 搭档或保持固定 4 行槽位，以视觉协调为准）。
- 悬浮遗物槽与快捷功能带内部的细微内边距、角标字号与悬停高光色。
- `spire_quest_card` 在各房型（`combat` / `elite` / `elemental` / `survival` / `gauntlet` / `boss` / `miniboss` / `shop` / `event`）下的具体中文短文案与奖励图标挑选（均从现有 `map/resource/common/icons/` 挑选）。
