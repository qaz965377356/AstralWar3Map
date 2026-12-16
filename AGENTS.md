# AGENTS.md · astral_spire (roguelike) 协作入口（唯一规则源）

适用于在本项目改图的开发者与代码代理。**先定所在层、核对真实 API，再改代码并运行门禁。**

## 新对话 / 其他模型冷启动（3 步接手）

1. **先读手册**：核心规范、事件清单与多类型玩法示例见 [通用框架规范与新图工作流](docs/通用框架规范与新图工作流.md)；模型、贴图与特效的技术细节按需查阅[制作手册](docs/特效与模型制作规范.md)。
2. **确认模式与层边界**：当前激活模式由 [mode_cfg.lua](scripts/config/mode_cfg.lua)（`active = "astral_spire"`）决定，模式入口位于 `scripts/modes/astral_spire.lua`。禁止反向跨层 `require`。
3. **测试与收口**：修改后补齐 `tests/*_spec.lua` 正反例，并在根目录跑通 `python3 docs/py/check_gameplay.py`（自动含 `tools/ui_studio/test_ui_studio.py` 全场景 UI 体检、`tools/vfx_studio/test_vfx_studio.py` 全模型 DX9/英雄体检与 `tools/damage_calc/test_damage_calc.py` 全量伤害验算）；涉及 UI 改动须用 `tools/ui_studio/render_preview.py --native-hud`、涉及特效/英雄模型改动须用 `tools/vfx_studio/render_preview.py` 离屏出图视觉复核，并运行 `python3 docs/py/build_map.py --sync-only` 同步镜像脚本。

**美术任务**　先明确想让玩家看到什么，自由选择做法，再用成品对照目标。按任务查[角色](.agents/skills/war3-anime-vrm-model/SKILL.md)、[特效](.agents/skills/war3-vfx-mdx800-craft/SKILL.md)或[地形](.agents/skills/war3-playable-terrain/SKILL.md)。创作手段不限于纯 Python 程序化生成，可按表现上限选用 Blender 建模/烘焙、外部手绘或 AI 辅助纹理转 BLP1、或授权母版改造，最终合入合规 MDX800/BLP1 并通过[战斗视角联合验收](docs/通用框架规范与新图工作流.md#战斗视角联合验收)即可。手册里的造型、参数和[历史案例](docs/art/特效历史案例库.md)仅供参考；翻新旧资产时允许同步更新或替换该资产专属的造型/动作/粒子回归断言（仅全局引擎完整性、无泄露与不改变玩法判定为不可破红线）；`vfx_audit.py` 的 `error` 须修复，`warning`/`info` 若有明确艺术意图可保留并在交接说明，不必为清零告警牺牲表现力。

## 五层单向架构与职责

| 层级与目录 | 责任 / 严格禁区 |
|---|---|
| `L0` `scripts/xg/` | KKWE 1.27a 原生 Lua 5.3.6 底层适配；禁止导入上层与 `config`。 |
| `L0.5` `scripts/bridge/` | KKWE 白名单门面（`engine_bridge.lua`）；只引 `xg`，禁止业务层直接用 `jass.*`。 |
| `L1` `scripts/core/` | 玩法无关微内核（`entity / team / procedure / projectile / attr_manager / stat_applier / combat_native / archive / event_bus / match_state / damage_pipeline / element_system / buff_manager / cdr_manager / ui_sync / hot_reload / unit_marker`）；禁止导入 `systems`、`ui_core`、`modules`、`modes`、`ui`、`config`。 |
| `L2` `scripts/systems/`、`scripts/ui_core/` | 可插拔系统与纯净 UI 组件；禁止导入 `modules`、`modes`、`ui`。 |
| `L3` `scripts/modes/`、`scripts/modules/`、`scripts/ui/` | 本图具体玩法与面板；`modes/<x>` 禁止导入其他 `modes.<y>`；支持 `Mode.start()` 自主入口。 |

## 编码与防错红线

1. 模块用 `local`，对外函数用 `lowerCamelCase`，代码须兼容 **KKWE Lua 5.3.6**（禁用 `bit32`、裸 `unpack`、`<const>`/`<close>`）。
2. **玩家 1 的 `pid` 是 `0`**，严禁将 `0` 当作无效值。
3. 会影响命中顺序、掉落/抽卡与奖励的遍历必须使用有序数组或按 `Bridge.Unit.handleId` 排序，禁止直接依赖 `pairs` 顺序。
4. UI 点击经 `UiSync.request` 上行，`GetLocalPlayer` 分支仅作本地表现；局外存档降级与 `-meta_win` / `-meta_reset` 严格限单人 `DEBUG_MODE`。
5. 常用真实 API：`Bridge.Player.localPlayer()`、`Bridge.Player.msg(p, text, dur)`、`Bridge.Player.get(12)`、`Bridge.Unit.getXY(u)`、`Bridge.Unit.setXYKeepOrder(u, x, y)`、`Bridge.Unit.resetAbilityCooldown(u, abilId)`、`Bridge.Unit.reviveHero(u, x, y, fx)`、`Bridge.Effect.getTerrainZ(x, y)`、`EventBus.on(eventStr, fn, numericPriority)`、`Match.onFinish(fn)`、`Team.getSpawnPoint(pid)`（返回 `x, y`）、`Entity.clearScope(scope, { keepTags = { hero = true }, removeUnits = true })`、`Projectile.launch` 的 `onHit(proj, target)`。
6. **特效、模型与原生冷却红线**（详见 [特效与模型制作规范](docs/特效与模型制作规范.md)）：
   - 使用 MDX800、BLP1。网格与丝带的 `MTLS` 发光层用 `AddAlpha (4)` 和直通 Alpha，禁用 `Additive (3)`。`PRE2` 粒子的加亮模式是 `Additive (1)`。连续滚动的 `TXAN` 贴图沿滚动轴无缝衔接。
   - 3D 指向光束按 `Reset → Size(1.0) → MatScale → RotateY(+pitch) → RotateZ(yaw)` 顺序变换，`getTerrainZ` 只用于表现。持续效果复用各自的句柄。涉及 `ANcl` 引导姿态时，按[光束与引导技能](.agents/skills/war3-kkwe-3d-beam-skill/SKILL.md)处理动画保活。
   - `EVENT_PLAYER_UNIT_SPELL_EFFECT` 内施法者瞬步必须用 `Bridge.Unit.setXYKeepOrder`（`SetUnitX/Y`），严禁 `SetUnitPosition` 或 `DzSetUnitAbilityCool(..., nil)` 吞掉原生冷却。
   - 技能表现与实际范围、方向、时序和取消条件一致。持续特效在结束、死亡和切房时回收。
   - 改动任何 `.mdx` 特效、英雄/3D头像模型或 `spire_skills.lua` / `spire_vfx_director.lua` 技能编排后，用 `python3 tools/vfx_studio/server.py --open` 在 WebGL2 60fps 伪实机工坊（支持资产/英雄检查与真 Lua 技能连招 3D 回放双模式、DX9/AddAlpha A/B 对比、4 种地面底衬、CAMS 头像与 ATCH/CLID 诊断）交互检查，并用 `python3 tools/vfx_studio/render_preview.py`（`--model` / `--all-heroes` / `--skill H009:r`）+ `python3 tools/vfx_studio/vfx_audit.py` 做离屏复核与结构审计。

7. **UI 布局与伪实机验证红线**（工具位于 `tools/ui_studio/`）：
   - 所有常驻 HUD 根帧坐标须收口至 `scripts/config/ui_layout_cfg.lua` 并在 `tools/ui_studio/layout_writer.py` 登记绑定，禁止在 `spire_ui.lua` 散落不可维护的魔法坐标；弹窗开启时须通过 `UiPool.onModalStateChanged` 自动隐藏四周常驻 HUD，严禁战报/任务卡遮挡弹窗或 `[X]` 关闭按钮。
   - 改动任何 UI 后，先用 `python3 tools/ui_studio/server.py --open` 所见即所得交互/拖拽验证，或用 `python3 tools/ui_studio/render_preview.py --native-hud --out /tmp/ui_preview` 批量渲染全部场景并确保 **0 越界 / 0 重叠 / 0 文本溢出**，禁止盲改 UI。

8. **伤害体系与数值计算器验证红线**（工具位于 `tools/damage_calc/`）：
   - 改动 `damage_pipeline.lua`、`element_system.lua`、`attr_manager.lua`、`spire_skills.lua`、`spire_synergy.lua`、`spire_equip.lua`、`spire_balance_cfg.lua`、`spire_content_cfg.lua` 或 `astral_spire.lua` 伤害钩子后，须运行 `python3 tools/damage_calc/cli.py verify` 与 `python3 tools/damage_calc/cli.py compare --floor 10 --target boss`（或启动 `python3 tools/damage_calc/server.py --open` 交互验算），确保 0 公式漂移、属性上限截断正确与全英雄平衡守线。

## 门禁与交接模板

```sh
python3 docs/py/check_gameplay.py
python3 docs/py/build_map.py --sync-only
```

交接请列明：**目标设计/改动与保留项 / 实跑命令与输出 / 待 Windows KKWE 单人或双端实机验证项**。
