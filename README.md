# 《碎渊高塔 / Astral Spire》(KKWE 1.27a Roguelike)

基于五层单向 War3 Lua 框架构建的魔兽争霸 III 1.27a（KKWE / Lua 5.3.6）肉鸽爬塔地图。

## 协作与参考文档

- 权威协作规则（冷启动必读）：[AGENTS.md](AGENTS.md)
- 五层架构与新图工作流：[docs/通用框架规范与新图工作流.md](docs/通用框架规范与新图工作流.md)
- War3 特效与模型制作避坑规范：[docs/特效与模型制作规范.md](docs/特效与模型制作规范.md)
- 本地工具链建设与环境恢复指南：[docs/工具链与环境配置指南.md](docs/工具链与环境配置指南.md)
- Antigravity 专属可复用 Skills：`.agents/skills/`（含特效翻新、VRM 建模、3D 光束/冷却联调、同步打包门禁、肉鸽数值平衡 5 套 Skill）

## 英雄与特效

可选英雄及技能以 [英雄配置](scripts/config/spire_balance_cfg.lua) 的 `heroOrder` 和 `skills` 为准。青溟剑主·叶瞬光（H012）用 Q、W 命中积攒剑势，满 6 点进入明心境，E 消耗剑势，R 直接充满并分段落剑。

- [叶瞬光角色预览](docs/art/shunguang/hero.png) · [QWER 分镜](docs/art/shunguang/QWER.png) · [原速回放](docs/art/shunguang/QWER.mp4) · [E、R 俯视与侧视慢放](docs/art/shunguang/ER-angles.mp4)
- [剑仙、破军三版同机位对照](docs/art/sword_wave/ThreeVersions.png) · [剑招动态对比](docs/art/sword_wave/SwordWave.mp4)
- 大肥鱼 H010 W「思维漩涡」 · [改造前后分镜](docs/art/fire_vortex/WhaleMaelstrom.png) · [原速与慢放](docs/art/fire_vortex/WhaleMaelstrom.mp4) · [收束、喷发与退潮的制作步骤](docs/art/特效历史案例库.md#五漩涡聚拢与贴地外爆大肥鱼-h010-w)
- [特效选型、局部重建与验收](docs/特效与模型制作规范.md) · [新英雄接入步骤](docs/通用框架规范与新图工作流.md)

### 红月之主·蕾咪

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
- 模型暂用鸦翎。把新模型和对应头像放入 `map/resource/wave/models/`，在 [英雄配置](scripts/config/spire_balance_cfg.lua) 中把 `H018.model` 改为模型文件名（不含扩展名），核对动画名和缩放，运行 `python3 docs/py/add_wave_obj.py --remi` 同时更新自机 H018 与首领 U0RM。不要直接替换鸦翎的模型文件。
- 首领资源已放在 `map/resource/Crimson/`。重建时运行 `python3 docs/py/remi_crimson.py "/路径/Crimson-WE-V2.zip"`，需要 NumPy、Pillow、Node、项目的 war3-model 和 ffmpeg 或 imageio-ffmpeg。脚本只读包内模型、音轨和贴图。蝠群结界、红翼掠地、红月审判和冈格尼尔的动画与声音同步调整节奏，去除全屏立绘，保留审判九次闪击。七个命中特效与三张贴图由 [remi_impact.py](docs/py/remi_impact.py) 生成到 wave 目录。神枪的蓄力和终点保持等比，飞行段按距离伸缩。原演示音轨混有语音，可能残留背景音乐。
- 自机特效、首领预警圈、贴图和按钮可用 `python3 docs/py/remi_vfx.py` 重建。特效工坊选 H018 的 QWER，或运行 `python3 tools/vfx_studio/render_preview.py --skill H018:qwer --arena-camera --ground court --out build/remi`。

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
