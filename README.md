# 《碎渊高塔 / Astral Spire》(KKWE 1.27a Roguelike)

基于五层单向 War3 Lua 框架构建的魔兽争霸 III 1.27a（KKWE / Lua 5.3.6）肉鸽爬塔地图。

## 协作与参考文档

- 权威协作规则（冷启动必读）：[AGENTS.md](AGENTS.md)
- 五层架构与新图工作流：[docs/通用框架规范与新图工作流.md](docs/通用框架规范与新图工作流.md)
- [技能特效制作流程](docs/特效与模型制作规范.md#从参考动作到战斗回放) · [本轮翻新复盘](docs/art/特效历史案例库.md#连续动作与全图翻新) · [施法前后对照命令](tools/vfx_studio/README.md#施法前后对照)
- 本地工具链建设与环境恢复指南：[docs/工具链与环境配置指南.md](docs/工具链与环境配置指南.md)
- [项目技能](.agents/skills/)覆盖特效、角色、地形、光束、发布检查和战斗调校。

## 英雄与特效

可选英雄及技能以 [英雄配置](scripts/config/spire_balance_cfg.lua) 的 `heroOrder` 和 `skills` 为准。青溟剑主·叶瞬光（H012）用 Q、W 命中积攒剑势，满 6 点进入明心境，E 消耗剑势，R 直接充满并分段落剑。

- [叶瞬光角色预览](docs/art/shunguang/hero.png) · [QWER 分镜](docs/art/shunguang/QWER.png) · [原速回放](docs/art/shunguang/QWER.mp4) · [E、R 俯视与侧视慢放](docs/art/shunguang/ER-angles.mp4)
- [剑仙、破军三版同机位对照](docs/art/sword_wave/ThreeVersions.png) · [剑招动态对比](docs/art/sword_wave/SwordWave.mp4)
- 大肥鱼 H010 W「思维漩涡」 · [改造前后分镜](docs/art/fire_vortex/WhaleMaelstrom.png) · [原速与慢放](docs/art/fire_vortex/WhaleMaelstrom.mp4) · [收束、喷发与退潮的制作步骤](docs/art/特效历史案例库.md#五漩涡聚拢与贴地外爆大肥鱼-h010-w)
- [特效选型、局部重建与验收](docs/特效与模型制作规范.md) · [新英雄接入步骤](docs/通用框架规范与新图工作流.md)

### 星庭特效与听澜

从战斗距离看一整招，再到近景查结构。工坊 `python tools/vfx_studio/server.py --open` 可选露米娜 H009 R 的持续增压、清玄 H008 R 的落剑与回旋、听澜 H020 RW 的落瀑与接雨。场地演练可复看首领预警、多人分摊和救援。听澜的 EQ、WA 和 EQRWQ 见[渡雨使说明](docs/py/rain/README.md)。

- 翻新前后分别保存一份 [Lua 施法记录](tools/vfx_studio/README.md#施法前后对照)，同机位复看发生变化的招式。视觉调整和玩法变化分开核对。
- [星庭重建](docs/特效与模型制作规范.md#星庭资源重建)和[听澜重建](docs/py/rain/README.md#重建与复查)均支持 `--verify`。普通检出用 `python docs/py/rain/rebuild.py --effects-only --verify`，完整角色重建另需本地母版。单独运行早期生成器可能覆盖后续加工的模型，请核对最终写入顺序。
- 技能音效分开生成。前 16 位英雄由 `python docs/py/build_skill_audio.py` 写入 64 条 QWER 和 18 条分段音。听澜重建另写入 15 条。星庭重建负责 `CourtAudio`，蕾咪首领保留 `Crimson` 的独立音效。用 `lua tests/spire_skill_audio_spec.lua` 查出手、命中、拒绝施法和取消。

### 红月之主·蕾咪

首领出场时额外放大到自机的 1.72 倍。两者物编缩放均为 0.74，首领倍率由 `Balance.survival.remi.scale` 控制，预警圈和伤害范围保持独立。

战场没有主线首领时，队长输入 `-remi` 邀战，每局一次。建议击败第二位首领后挑战。输入 `-remi off` 可送别她，下一位主线首领到点时她也会退场。击败蕾咪给全队每人 850 金币和一次首领遗物选择，主线仍为四位首领。

看白齿外圈判断伤害范围，亮色内圈收至中心时爆发。双阵之间留有走廊，沿着面向蕾咪的方向进退。看到六个小圈排成一线就往侧面走。半血后走出大星阵，爆发后的 2.5 秒内蕾咪多承受 20% 伤害。每次施法对每名角色最多造成一次伤害。

| 首领判定 | 预警时间 | 招式 |
| --- | --- | --- |
| 单阵，半径 220 | 1.40 秒 | 蝠群结界、绯月旋斩、猩红绞旋、瞬影 |
| 六连爆，各半径 96 | 1.40 秒后首爆，间隔 0.083 秒 | 红翼掠地 |
| 双阵，各半径 195 | 1.55 秒 | 绯棘绽放、暗影坠击、崩月 |
| 半血大阵，半径 335 | 1.95 秒 | 冈格尼尔、红月审判 |

任意难度通关一次后，下局可选蕾咪，无需击败她。Q 留印，W 穿身，E 在 0.45 秒后引爆血印，R 展翼后落柱。每三次施法命中回复 6% 最大生命，群体和多段各按一次施法计。

- [首领冲击效果改动前后对比](docs/art/remi/Remi-Compare.mp4) · [绯月十招走位回放](docs/art/remi/Crimson-Boss.mp4) · [自机连招与大招近景](docs/art/remi/Remi-QWER.mp4) · [斜坡战斗视角](docs/art/remi/QWER.png)。均为离屏渲染。首领回放使用 Lua 记录的特效时点和位置，固定战斗镜头。新版按每秒 275 单位模拟走位并检查每次结算，省略招式间的等待和重复演出。
- 自机 H018 和挑战首领 U0RM 共用 [Remilia 模型与头像](docs/art/remi/Remilia.png)，粉裙、红结、黑翼，物编缩放为 0.74。旧视频录制于换模前。重建时在有本地储备库的机器上运行 `node docs/py/wave_assets.cjs --remi`，读取 Saga170 和 0769、0770 两张贴图。再运行 `python3 docs/py/remi_vfx.py --hero-icon` 从头像渲染选人按钮，运行 `python3 docs/py/add_wave_obj.py --remi` 同步两个单位。正式资源随地图源码提供，构建地图无需储备库。
- 首领资源已放在 `map/resource/Crimson/`。重建时运行 `python3 docs/py/remi_crimson.py "/路径/Crimson-WE-V2.zip"`，需要 NumPy、Pillow、Node、项目的 war3-model 和 ffmpeg 或 imageio-ffmpeg。脚本只读包内模型、音轨和贴图。蝠群结界、红翼掠地、红月审判和冈格尼尔的动画与声音同步调整节奏，去除全屏立绘，保留审判九次闪击。七个命中特效与三张贴图由 [remi_impact.py](docs/py/remi_impact.py) 生成到 wave 目录。神枪的蓄力和终点保持等比，飞行段按距离伸缩。原演示音轨混有语音，可能残留背景音乐。
- 自机特效、首领预警圈、贴图和按钮可用 `python3 docs/py/remi_vfx.py` 重建。特效工坊选 H018 的 QWER，或运行 `python3 tools/vfx_studio/render_preview.py --skill H018:qwer --arena-camera --ground court --out build/remi`。

### 苍穹圣剑·瑟蕾娅（H019）

模型来自工作区工坊的「苍穹圣剑·妖精骑士」高精母版，剔除未使用的备用礼服与 Morph 动作后压到 4,455 三角面 / 274 KiB，保留原骨架、贴图与 11 段常驻动作。模型、头像、图标、特效和音轨全部随 `map/resource/` 提供，首局即可选择，无需通关解锁。

| 技能 | 定位 | 数值与判定 |
| --- | --- | --- |
| Q 逐星回枪 | 回旋叠层 | 向选定方向掷出 680 码星枪（宽 270），去程立即结算；0.4 秒后从远端沿直线回到施法者当前位置再判一次。每程各叠 1 层星痕，最多 3 层，持续 6 秒。 |
| W 星翼裁断 | 位移叠层 | 突进至多 480 码，斩过路径两侧 95 码并叠 1 层星痕。 |
| E 星陨环 | 延迟引爆 | 0.4 秒后在目标点半径 260 码引爆，对命中者消耗全部星痕，每层 +25% 伤害。 |
| R 天穹圣裁 | 延迟爆发 | 0.7 秒后巨剑贯落半径 420 码，每层星痕 +10% 伤害但不消耗星痕；觉醒【天裁】后每层 +20%。 |

星痕每层使敌人受到瑟蕾娅的技能伤害额外提高 7%（3 层 +21%）；Q→E 连招优先叠层后引爆。被动「星辉」额外提供智力 +16、法力 +60。E/R 的预兆由 `H019_Omen` 独立持有，可重叠施放，转职、死亡和切场时统一回收。

- 重建模型：`node docs/py/wave_assets.cjs <python解释器路径> --serea`；重建图标、特效与贴图：`python docs/py/serea_vfx.py`；重建音轨：`python docs/py/build_skill_audio.py`；更新物编：`python docs/py/add_wave_obj.py`。
- 工坊回放选 H019 的 QWER，或运行 `python tools/vfx_studio/render_preview.py --skill H019:qwer,H019:r,H019:e --target 460,210 --terrain slope --dummy pack --ground court --cell 300 --out docs/art/wave`。分镜见 [QWER](docs/art/wave/skill__H019_qwer_slope.png)、[Q](docs/art/wave/skill__H019_q_slope.png)、[W](docs/art/wave/skill__H019_w_slope.png)、[E](docs/art/wave/skill__H019_e_slope.png)、[R](docs/art/wave/skill__H019_r_slope.png)。
- 回归：`lua tests/spire_serea_spec.lua`、`lua tests/wave_skills_spec.lua`、`lua tests/spire_skill_audio_spec.lua`；伤害验算 `python tools/damage_calc/cli.py verify` 与 `compare --floor 10 --target boss`。10F 首领标准构筑下瑟蕾娅甲后 DPS 约 1,460（相对中位 1.16x，与杀生丸、剑仙同档），20 分钟生存仿真可通关且无空蓝。

## 常用验证与打包命令

```sh
# 架构边界 + Lua 5.3.6 兼容 + 地形审计 + 全量玩法测试及 UI、VFX、伤害验算
python docs/py/check_gameplay.py

# 同步脚本镜像与资源导入表，再检查引用闭环
python docs/py/build_map.py --sync-only
python docs/py/check_resource_imports.py

# 全量校验 + 同步脚本与导入表 + 打包 AstralSpire.w3x（需按指南配置 tools/w3x2lni）
python docs/py/build_map.py
```
