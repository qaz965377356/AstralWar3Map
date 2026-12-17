# 星穹回廊 3D · 岑霁训练场

[角色建模最低标准](Docs/角色建模最低标准.md) · [验收记录模板](Docs/角色建模验收模板.md) · [项目视觉基准与岑霁复盘](Docs/岑霁建模复盘.md)

[岑霁独立静态精模与同机位新旧对照](ArtSource/Atelier/README.md) · [查看精模](Review/Atelier/Atelier.png) · [站姿与腿长对照](Review/Atelier/Stance.png)

[岑霁行走新旧对照](Review/Motion/Walk-01-02.mp4) · [岑霁基础动作说明](ArtSource/Motion/README.md) · [动作短片](Review/Motion/CenJi.mp4) · [四个关键姿势](Review/Motion/Keys.png) · [战斗俯角](Review/Motion/Overhead.png)

Godot 4.8 .NET / C# / Forward+。独立于 [2D 原型](../godot/README.md)，不需要魔兽资源。当前里程碑是首位角色与训练场骨架，尚未实现正式肉鸽关卡、完整 Boss、美术场景、多人或存档。

![岑霁 V6 静态精模，展示母版](Review/Atelier/Atelier.png)

训练场仍使用早期战斗原型。[原型展示](Review/Lineup.png) · [战斗版近景](Review/Battle/Portrait.png) · [格挡](Review/Battle/Guard.png) · [战斗视距](Review/Battle/AtScale.png) · [建模、特效及场景流程](Docs/制作与验收.md) · [环境说明](Tools/README.md)

## 两台电脑

在本目录使用。建议首次在家用 Windows 上手动测试。公司 Mac 未经用户明确要求不能打开游戏或编辑器，包括无窗口运行。

| 操作 | Mac Apple Silicon | Windows x64 |
| --- | --- | --- |
| 首次安装 | bash Tools/setup-mac.sh | setup-windows.cmd |
| 仅离线检查与编译 | bash Tools/check.sh | check.cmd |
| 手动启动，会导入并打开游戏 | bash Tools/play.sh | play.cmd |

安装不改系统 PATH，不替换已经安装的 Godot。用 Git 同步源码和资产时包含子目录里的隐藏文件，排除 .godot、bin、obj 及本机工具链。场景入口为 Game/Arena.tscn。

## 玩法与代码位置

训练场有一座攻击塔和五个静止靶，清空后回车重置。每三秒一次攻击，先雷击后地伤，最后一秒锁定落点。雷击可朝向攻击塔开伞，地伤须离开或闪避。

- WASD 移动，鼠标瞄准，左键折枝，Q 掠雪，E 听雪，F 留冬，R 千羽归霁。空格闪避，Esc 暂停，Enter 重开。
- 不用格挡也可积雪。F 命中、Q 命中、普攻第四刀命中各得一层；满层重置 Q。下一次 Q 留下回切并消费三层。
- Core/Duel.cs 是独立的战斗规则。Game/Arena.cs 处理输入、俯视相机、训练靶与角色动作。Game/Effects 读取战斗事件。Tests 包含独立规则断言与 GLB 结构验证。
- 源工程 ArtSource/CenJi.blend、展示版 ArtSource/CenJi.high.glb 和战斗版 Game/Assets/CenJi.glb。展示版与战斗版共用三张内嵌纹理。Review 仅为离线渲染。动作仍为原型，训练靶和技能特效为验证用占位。

目前验证范围为 Mac 上 .NET 编译、纯逻辑、静态结构和 Blender 回读。Windows 安装、两端引擎内效果、运行与性能均待实测。
