# 星穹回廊 3D · 月下演武场

[试玩与操作](DEMO.md) · [战斗版烘焙和验收](ArtSource/Court/README.md) · [岑霁选角](Review/Court/SelectCenJi.png) · [赤蝶刀使选角](Review/Court/SelectRedwing.png)

![Windows 实机演武场](Review/Court/Combat.png)

[角色建模最低标准](Docs/角色建模最低标准.md) · [验收记录模板](Docs/角色建模验收模板.md) · [项目视觉基准与岑霁复盘](Docs/岑霁建模复盘.md)

[岑霁独立静态精模与同机位新旧对照](ArtSource/Atelier/README.md) · [查看精模](Review/Atelier/Atelier.png) · [站姿与腿长对照](Review/Atelier/Stance.png)

[岑霁行走新旧对照](Review/Motion/Walk-01-02.mp4) · [岑霁基础动作说明](ArtSource/Motion/README.md) · [动作短片](Review/Motion/CenJi.mp4) · [四个关键姿势](Review/Motion/Keys.png) · [战斗俯角](Review/Motion/Overhead.png)

Godot 4.8 .NET / C# / Forward+。独立于 [2D 原型](../godot/README.md)，不需要魔兽资源。本版可从岑霁和赤蝶刀使中选择一位，在月下庭院移动、攻击、闪避并击破晶石。正式肉鸽关卡、完整 Boss、多人和存档仍未实现。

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

[试玩说明](DEMO.md)列出选角、视角和键位。两名角色的动作、武器、普通攻击距离和节奏不同，技能共用训练场规则。场内有一座攻击塔和五枚晶石，击破后可重开或重新选人。

- [纯战斗规则](Core/Duel.cs)以 60 Hz 运行。[输入与角色](Game/Arena.cs)读取战斗结果驱动模型和镜头，[场景](Game/Court.cs)负责光照、庭院和训练靶，[界面](Game/Hud.cs)绘制选角、生命和提示。
- 运行时使用 Game/Assets 下的 CenJiBattle.glb、RedwingBattle.glb、Garden.glb 和 Court.png。早期 CenJi.glb 保留做离线回归。角色母版、动作源、成品回读与 Windows 截图见[烘焙说明和验收](ArtSource/Court/README.md)。
- Windows 的 `play.cmd -Verify` 会打开游戏、模拟输入、保存截图到 Dist 并退出。仅在用户明确选择启动时执行。Mac 本轮未经实机验证。
