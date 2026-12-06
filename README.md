# 《碎渊高塔 / Astral Spire》(KKWE 1.27a Roguelike)

基于五层单向 War3 Lua 框架构建的魔兽争霸 III 1.27a（KKWE / Lua 5.3.6）肉鸽爬塔地图。

## 协作与参考文档

- 权威协作规则（冷启动必读）：[AGENTS.md](AGENTS.md)
- 五层架构与新图工作流：[docs/通用框架规范与新图工作流.md](docs/通用框架规范与新图工作流.md)
- War3 特效与模型制作避坑规范：[docs/特效与模型制作规范.md](docs/特效与模型制作规范.md)
- 本地工具链建设与环境恢复指南：[docs/工具链与环境配置指南.md](docs/工具链与环境配置指南.md)
- Antigravity 专属可复用 Skills：`.agents/skills/`（含特效翻新、VRM 建模、3D 光束/冷却联调、同步打包门禁、肉鸽数值平衡 5 套 Skill）

## 常用验证与打包命令

```sh
# 架构边界 + Lua 5.3.6 兼容 + 地形审计 + 全量 5 组玩法测试
python docs/py/check_gameplay.py

# 资源与 imp.ini 闭环校验
python docs/py/check_resource_imports.py

# 全量校验 + 同步脚本与导入表 + 打包 AstralSpire.w3x（需按指南配置 tools/w3x2lni）
python docs/py/build_map.py
```
