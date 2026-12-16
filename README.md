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
