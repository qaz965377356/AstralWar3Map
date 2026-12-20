# 星穹回廊 3D · 红月钟庭

[遗珍版试玩与操作](DEMO.md) · [九件遗珍与离线验收](Review/Relics/README.md) · [战斗版烘焙和验收](ArtSource/Court/README.md) · [岑霁选角](Review/Court/SelectCenJi.png) · [赤蝶刀使选角](Review/Court/SelectRedwing.png)

## 遗珍版更新

- **战斗**　第一波结束后从九件遗珍中抽三件选一件，可换一组。第二波后遗珍自动进阶。岑霁收冰棱、赤蝶攒蝶刃、九尾蓄狐焰，破防时可追击。新增蓄力提示、命中停顿与分级音效。遗珍版完成了编译和 [972 组离线模拟](Review/Relics/results.csv)，尚未实测这一版的操作和声画。
- **游戏模型**　蕾米莉亚重建脸、服装和蝠翼，保留 28 根骨骼与 7 段动作。岑霁校正了选角转身时的固定头部倾斜，同步修正两套网格。模型改版时已在 Windows 版 Godot 复查选角、训练场和两阶段首领战，见[实机对照](Review/Refit/index.html)、[验收记录](Review/Refit/README.md)和[首领离线动作短片](Review/Refit/ScarletVesper.mp4)。
- **建模工作流**　[分件建模与回读检查](Docs/角色分件建模工作流.md)以九尾为例。[第一轮](ArtSource/NineTail/Study/README.md)试做细发、眨眼与微笑，[第二轮](ArtSource/NineTail/Sculpt/README.md)精修侧脸、后发、袖口和裙摆。两轮候选都放在 Review 下，游戏继续使用原版九尾。第二轮战斗网格新增 27,044 个三角面，尚未验证实机性能。

## 角色与场景资料

[上一轮四人模型改前改后](Review/CelCut/index.html) · [四人动作短片](Review/CelCut/Movement.mp4) · [四人离线验收](Docs/三渲二角色改良验收.md) · [渲染与特效笔记](ArtSource/绘影版渲染笔记.md)

[上一版战斗录像](Review/Vesper/ScarletPrism.mp4) · [前期三渲二角色建模研究](Docs/三渲二角色建模研究.md) · [法线和剪影试摆](Review/CelModel/index.html)。图板请保留同目录的图片后在本地打开。

![红月钟庭 · 首领入场](Review/Refit/Godot/After-Opening.png)

[角色建模最低标准](Docs/角色建模最低标准.md) · [验收记录模板](Docs/角色建模验收模板.md) · [项目视觉基准与岑霁复盘](Docs/岑霁建模复盘.md)

[岑霁独立静态精模与同机位新旧对照](ArtSource/Atelier/README.md) · [查看精模](Review/Atelier/Atelier.png) · [站姿与腿长对照](Review/Atelier/Stance.png)

[岑霁行走新旧对照](Review/Motion/Walk-01-02.mp4) · [岑霁基础动作说明](ArtSource/Motion/README.md) · [动作短片](Review/Motion/CenJi.mp4) · [四个关键姿势](Review/Motion/Keys.png) · [战斗俯角](Review/Motion/Overhead.png)

Godot 4.8 .NET / C# / Forward+。独立于 [2D 原型](../godot/README.md)。三名主角先后挑战暮色回廊、钟塔之门与双阶段蕾米莉亚，开场选星印，第一波后选遗珍，第二波后自动进阶，首领半血再选祝福。按 H 切换界面，按 T 进入原版训练。详见[钟庭场景和敌人验收](ArtSource/Watch/README.md)及[角色与声画记录](ArtSource/Scarlet/README.md)。当前版本是本机单人试玩，重试点仅在本次启动期间保留。

![岑霁 V6 静态精模，展示母版](Review/Atelier/Atelier.png)

以下为早期战斗原型存档。[原型展示](Review/Lineup.png) · [战斗版近景](Review/Battle/Portrait.png) · [格挡](Review/Battle/Guard.png) · [战斗视距](Review/Battle/AtScale.png) · [建模、特效及场景流程](Docs/制作与验收.md) · [环境说明](Tools/README.md)

## 两台电脑

在本目录使用。建议首次在家用 Windows 上手动测试。公司 Mac 未经用户明确要求不能打开游戏或编辑器，包括无窗口运行。

| 操作 | Mac Apple Silicon | Windows x64 |
| --- | --- | --- |
| 首次安装 | bash Tools/setup-mac.sh | setup-windows.cmd |
| 仅离线检查与编译 | bash Tools/check.sh | check.cmd |
| 手动启动，会导入并打开游戏 | bash Tools/play.sh | play.cmd |

安装不改系统 PATH，不替换已经安装的 Godot。用 Git 同步源码和资产时包含子目录里的隐藏文件，排除 .godot、bin、obj 及本机工具链。场景入口为 Game/Arena.tscn。

## 玩法与代码位置

[试玩说明](DEMO.md)列出选角、视角和键位。挑战模式使用[庭院](Core/Courtyard.cs)、[首领](Core/Scarlet.cs)、[三名角色的技能](Core/Techniques.cs)和[遗珍与专属蓄力](Core/Relics.cs)。独立训练场仍为一座攻击塔和五枚晶石。

- [纯战斗规则](Core/Duel.cs)以 60 Hz 运行。[输入与角色](Game/Arena.cs)读取战斗结果驱动模型和镜头，[场景](Game/Court.cs)负责光照、庭院和训练靶，[界面](Game/Hud.cs)绘制选角、生命和提示。
- 三名主角使用 Game/Assets 下的 CenJiBattle.glb、RedwingBattle.glb 和 NineTailBattle.glb。庭院使用 Garden.glb，小怪使用 Wing.glb、Bell.glb 与 Marshal.glb，首领使用 ScarletVesper.glb。早期 CenJi.glb 保留做离线回归。角色母版、动作源、成品回读与 Windows 截图见[烘焙说明和验收](ArtSource/Court/README.md)。
- Windows 的 `play.cmd -Verify` 会打开游戏、模拟输入、保存截图到 Dist 并退出。仅在用户明确选择启动时执行。Mac 本轮未经实机验证。
