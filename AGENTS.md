# AGENTS.md · astral_spire (roguelike) 协作入口（唯一规则源）

适用于在本项目改图的开发者与代码代理。**先定所在层、核对真实 API，再改代码并运行门禁。**

## 新对话 / 其他模型冷启动（3 步接手）

1. **先读手册**：核心规范、事件清单与多类型玩法示例见 [通用框架规范与新图工作流](docs/通用框架规范与新图工作流.md)；涉及 **3D 模型 / 技能特效 / 贴图 / 3D 光束旋转** 必读 [特效与模型制作规范](docs/特效与模型制作规范.md)。
2. **确认模式与层边界**：当前激活模式由 [mode_cfg.lua](scripts/config/mode_cfg.lua)（`active = "astral_spire"`）决定，模式入口位于 `scripts/modes/astral_spire.lua`。禁止反向跨层 `require`。
3. **测试与收口**：修改后补齐 `tests/*_spec.lua` 正反例，并在根目录跑通 `python3 docs/py/check_gameplay.py`。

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
   - War3 1.27a `MTLS` 发光材质**必须用 `AddAlpha (4)`**，严禁用 `Additive (3)`（后者 `SRC_COLOR*SRC_COLOR` 会压暗 70%～85% 且忽略 Alpha 淡出）；高冲击光束/爆点底层应垫暗色 `Blend (2)` 对比层；滚动 `TXAN` 贴图 U 轴必须无缝且严禁头尾渐隐。
   - 3D 指向光束严格按 `Reset → Size(1.0) → MatScale → RotateY(+pitch) → RotateZ(yaw)` 顺序变换并叠加 `getTerrainZ`（仅用于视觉）；持续大招必须单句柄 0.05s 复用并做 `ANcl` `0.20s` 动画保活。
   - `EVENT_PLAYER_UNIT_SPELL_EFFECT` 内施法者瞬步必须用 `Bridge.Unit.setXYKeepOrder`（`SetUnitX/Y`），严禁 `SetUnitPosition` 或 `DzSetUnitAbilityCool(..., nil)` 吞掉原生冷却。

## 门禁与交接模板

```sh
python3 docs/py/check_gameplay.py
```

交接请列明：**目标设计/改动与保留项 / 实跑命令与输出 / 待 Windows KKWE 单人或双端实机验证项**。
