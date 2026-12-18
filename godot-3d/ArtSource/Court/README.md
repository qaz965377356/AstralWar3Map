# 月下演武场 · 三角色动作验收

## 当前战斗版

[赤蝶刀使 · 攻速与刀光 04](Redwing-Game.md) · [原速及慢放对照](../../Review/Court/Redwing-Tempo.mp4)

三名角色的战斗包均使用选角与战斗两档网格。赤蝶的普攻间隔为 16 个逻辑帧，重建请按上方记录执行。旧版图板、面数和实机记录仅对应各自制作阶段。

本轮交付三人各九段原地动作。角色身高、持物侧和静态母版不变。岑霁保留白发侧辫、鹭纹后裙和朱伞，赤蝶保留红瞳、蝶簪和右刀左鞘，九尾以狐耳、双束长发、垂袖和白尾呈现正背轮廓。[参考动画、CC0 许可和文件校验值](../Motion/SOURCES.md)随制作源保留。

| 角色与来源 | 交付 GLB · SHA-256 前 12 位 | 三角面 / 骨 / 嵌图 | 走 / 跑支点最大偏移（毫米） | 回读证据 |
| --- | --- | --- | --- | --- |
| [岑霁](../Motion/CenJi.Motion.blend) | [e1ddb0846256](../../Game/Assets/CenJiBattle.glb) | 148426 / 34 / 3 | 0.0022 / 3.6322 | [正背与动作](../../Review/Court/CenJi.png) · [连招](../../Review/Court/CenJi-Combo.png) · [俯角](../../Review/Court/CenJi-Overhead.png) · [视频](../../Review/Court/CenJi-Demo.mp4) · [数据](../../Review/Court/CenJi.json) |
| [赤蝶刀使](../Redwing/V4/Redwing.V4.blend) | [a68aefc51417](../../Game/Assets/RedwingBattle.glb) | 211989 / 29 / 24 | 0.0029 / 5.5692 | [正背与动作](../../Review/Court/Redwing.png) · [连招](../../Review/Court/Redwing-Combo.png) · [俯角](../../Review/Court/Redwing-Overhead.png) · [视频](../../Review/Court/Redwing-Demo.mp4) · [数据](../../Review/Court/Redwing.json) |
| [九尾狐仙](../NineTail/V2/NineTail.V2.blend) | [4ce25292a679](../../Game/Assets/NineTailBattle.glb) | 205706 / 47 / 26 | 0.0008 / 0.3132 | [正背与动作](../../Review/Court/NineTail.png) · [连招](../../Review/NineTail/Battle/Combo.png) · [俯角](../../Review/NineTail/Battle/Overhead.png) · [视频](../../Review/NineTail/Battle/NineTail-Demo.mp4) · [数据](../../Review/NineTail/Battle/audit.json) |

## 离线制作与回读

在 `godot-3d` 下用 Blender 3.4.1 后台执行。若要生成[岑霁对照](../../Review/Motion/CenJi-BeforeAfter.mp4)与[赤蝶对照](../../Review/Court/Redwing-BeforeAfter.mp4)，先将 `b1db474` 中的两份同名战斗 GLB 放入本地 `Dist/prev_baseline/`。该目录不随 Git 分发，缺少旧文件时只生成对应角色的新版演示。对照片左旧右新，金线大刻度为一米，小刻度为二十厘米。

```sh
blender -b --factory-startup --python-exit-code 1 -P ArtSource/Court/bake.py -- CenJi Redwing NineTail
blender -b --factory-startup --python-exit-code 1 -P ArtSource/Court/review.py -- CenJi Redwing NineTail
blender -b --factory-startup --python-exit-code 1 -P ArtSource/Court/review.py -- --check
./check.cmd
```

支持 OptiX 的设备可在第二条命令末尾追加 `--cycles-device OPTIX`。演示按 30 帧每秒播放，待机 96 帧、行走两个 28 帧周期、奔跑两个 20 帧周期、闪避 22 帧、格挡 32 帧，四连招各 18、18、20、24 帧。视频在 Blender 内按原始片长拼接，游戏中会按出招节奏调速。

| 检查项 | 结论 | 检查方式与限制 |
| --- | --- | --- |
| 设定、近景与全身轮廓 | 通过 | 回读 GLB 后重渲头像与正背、侧视、俯角图板。[赤蝶面部](../../Game/Assets/RedwingIcon.png)保留面部拓扑，使用 576 像素、96 采样，关闭头像降噪。 |
| 绑定、材质及权重 | 通过 | 检查嵌图、索引、归一化、浮点与局部平移。旧版岑霁 Slash4 第 3 帧右腕偏移约 179 毫米，改为两段手臂求解，侧辫在头部空间跟随。除髋、裙片与振袖外逐帧限位 10 毫米。 |
| 连续动作、受力与支点 | 通过 | 走跑按 1.6、4.6 米每秒抵消前进量，奔跑检查至前掌蹬离。四个循环首尾闭合。连招在相邻片段间共享姿势，检查网格接缝、抬脚高度、支撑脚滑移。 |
| 指定部位穿插 | 通过 | 每人 287 个采样帧，按母版坐标与主权重筛选三角面。检查伞面与裙袖、发辫和手臂，鞘身与腿、裙及躯干，垂袖与躯干及指尖。九尾 Walk 第 0、27、28 帧袖摆触指和 Run 第 19 帧飘带入地已修正。 |
| 极限混合与目标视距 | 未验证 | 筛选范围外的网格、帧间混合、手指握点微调、演武场危险区遮挡和实时弹簧碰撞需单独检查。 |
| Windows 实机与性能 | 未验证 | 本轮仅离线验证。待授权后用 `play.cmd -Verify` 检查首次导入、真实过渡和三角色操作，人工复看选角、战斗距离、转向和物理摆动。其他平台未测。 |

原有双角色资料保留在下方。其截图、帧数、哈希和 Windows 记录均对应旧版本。三人战斗版首次提交为 `1adb444`，可按提交对照本轮返工。

---

## 历史记录 · 双角色战斗版

[试玩与操作](../../DEMO.md) · [角色制作标准](../../Docs/角色建模最低标准.md) · [岑霁静态母版](../Atelier/README.md) · [岑霁动作 02](../Motion/README.md) · [赤蝶刀使 V4](../Redwing/V4/Redwing.V4.glb)

![Windows 选角页](../../Review/Court/SelectCenJi.png)

## 交付文件与制作范围

两名角色均以人形双足步态、原有身高、原有左右手持物出场。Blender 以米计，Z 向上、−Y 向前，GLB 转为 Y 向上、+Z 向前。首轮优先检查拉远后的武器剪影、手与握点、落脚位置及地面危险区。沿用项目母版和内嵌贴图，没有引入额外人物、在线素材或新贴图许可。母版的授权范围不变。

| 项目 | 岑霁 | 赤蝶刀使 |
| --- | --- | --- |
| 来源 | [V6 持伞动作 02](../Motion/CenJi.Motion.blend) | [V4 静模](../Redwing/V4/Redwing.V4.blend)和[确认稿](../Redwing/Concept-01.png) |
| 游戏实际加载文件 | [CenJiBattle.glb](../../Game/Assets/CenJiBattle.glb) | [RedwingBattle.glb](../../Game/Assets/RedwingBattle.glb) |
| 本轮 SHA-256 前 12 位 | BEA6CC23450A | A69D50EF21BA |
| 游戏版 | 148426 三角面，29 骨，3 张内嵌图 | 195919 三角面，21 骨，24 张内嵌图 |
| 近景、背面与远景特征 | 眼下痣和侧辫、白发与鹭纹后裙、朱伞和折袖 | 红瞳与蝶簪、深色长发与酒红内层、右刀左鞘 |
| 造型对照 | [母版](../../Review/Atelier/Atelier.png)、[回读近景](../../Game/Assets/CenJiIcon.png)、[正背和动作](../../Review/Court/CenJi.png) | [母版](../../Review/Redwing/V4/Plate.png)、[回读近景](../../Game/Assets/RedwingIcon.png)、[正背和动作](../../Review/Court/Redwing.png) |
| Windows 正背面 | [选角](../../Review/Court/SelectCenJi.png)、[拖动后](../../Review/Court/RearCenJi.png) | [选角](../../Review/Court/SelectRedwing.png)、[拖动后](../../Review/Court/RearRedwing.png) |
| 战斗同机位 | [持伞横扫](../../Review/Court/Combat.png) | [刀斩](../../Review/Court/Blade.png)、[场边与预警](../../Review/Court/Boundary.png) |

游戏保留同一尺寸与光照下的人物视图。选角只绕原点旋转，在 1440 × 810 下使用 30° 纵向视场角。战斗镜头以 38° 纵向视场角俯视，高差 11.6 米、水平距离 8.9 米。离线对照使用同一工作室灯光和正交镜头，每张依次展示正面、背面、跑步、攻击与格挡。界面头像也由回读模型渲染。

## 如何重建

从 godot-3d 目录运行。前三步使用 Blender 3.4.1 后台模式，最后一步用装有 NumPy 和 Pillow 的 Python。项目固定引擎版本和启动权限见 [AGENTS.md](../../AGENTS.md)。离线烘焙无需运行 Godot。

```sh
blender -b --python-exit-code 1 -P ArtSource/Court/bake.py
blender -b --python-exit-code 1 -P ArtSource/Court/review.py
blender -b --python-exit-code 1 -P ArtSource/Court/garden.py
python ArtSource/Court/court.py
```

- 前两条可加 `-- CenJi` 或 `-- Redwing` 单独制作。只检查已导出动作、不重出头像时，运行 `blender -b --python-exit-code 1 -P ArtSource/Court/review.py -- --check`。报告写入 Review/Court。
- [bake.py](bake.py)从单独打开的母版减面、绑定、按 30 Hz 采样，并用网格包围体层次结构在每个顶点投射 16 条短射线，向 COLOR_0 烘焙环境遮蔽。首帧移至零，消除循环额外停顿。待机、走、跑、闪避、斩击、格挡各有 96、26、18、21、10、24 个采样间隔。重建可能因边折叠顺序产生少量三角面与哈希差异。
- [movement.py](movement.py)沿用岑霁的步态基准，为赤蝶刀使建立独立关节位置、蒙皮、手和持物绑定。刀与刀柄跟随右手，鞘跟随左手。两个角色都有攻击和格挡。当前格挡保持合伞或架刀姿势，不含伞面展开动画。
- [garden.py](garden.py)生成门廊、楼阁、灯笼、樱树和栏杆，向场景顶点烘入灯笼反光。[court.py](court.py)生成 2048² 石板、铜饰、暖光与接触暗部。[游戏场景](../../Game/Court.cs)叠加实时方向光和投影。水纹、落花与战斗提示由着色器动态绘制。
- Godot 从 GLB 内嵌图片取材质。保留 .import 文件，避免把内嵌贴图再次解包到项目目录。旧 [CenJi.glb](../../Game/Assets/CenJi.glb) 与 [CenJi.high.glb](../CenJi.high.glb) 继续用于原型回归。当前训练场不加载旧角色。

## 验收记录

| 检查项 | 结论 | 范围与证据 |
| --- | --- | --- |
| 设定、近景、全身及背部轮廓 | 通过 | 见上表回读图与选角页。保持原身高、发色和双手分工，未重新设计角色 |
| 表面层次、材质与附件连接 | 通过 | 已重建减面后的法线、统一 UV 层名、保护岑霁的面部拓扑。窗口中修正过曝，补了纹理多级采样 |
| 游戏目标视距与遮挡 | 通过 | [场边预警](../../Review/Court/Boundary.png)可辨识目标、角色和红圈。9 米边界限制角色中心，武器可越过栏杆，平地不模拟栏杆碰撞 |
| 导出回读与皮肤权重 | 通过 | 两个 GLB 逐顶点检查索引、权重、必需属性和有限浮点。六段逐帧检查，见[岑霁](../../Review/Court/CenJi.json)、[赤蝶刀使](../../Review/Court/Redwing.json) |
| 行走、跑步与支点 | 通过 | 以 1.6 和 4.6 米/秒抵消位移，走路查脚跟和前掌，跑步查平踩段踝点。两人最大标记漂移均低于 0.01 毫米。仅为导出采样数据，不覆盖运行时混合、侧移和中途转身 |
| 手与持物、脚底及衣摆 | 通过 | 持物和手在所列姿势中同步。修复赤蝶步行蹬地时角度单位和鞋底旋转顺序。最深网格入地约 2.09 毫米，出现在岑霁侧闪。赤蝶最低约 0.18 毫米 |
| 所有极限混合姿势下的网格交叉 | 未验证 | 未对长发、裙摆与双腿、武器和身体做全组合三角面相交检测。手指保持固定握姿 |
| Windows 实机交互 | 通过 | RTX 5080、Godot 4.8 .NET、Vulkan Forward+。实测窗口通过选角、移动、连击、闪避、格挡、技能、重开、暂停、边界与[胜利](../../Review/Court/Clear.png)回选。测试通过引擎事件注入，不含人工长时间试玩 |
| 持续性能、其他平台 | 未验证 | 窗口测试限 120 FPS，结束前一次采样 120 FPS，不代表稳定帧率。Mac 未运行，低配显卡、其他比例和长时性能未测 |

### 已知日志和复查

- Windows 的 `check.cmd` 运行 45 条规则断言、4 份角色 GLB 检查和 C# 编译。经用户明确选择的 `play.cmd -Verify` 在真实游戏窗口运行 21 项检查并退出，记录在 Dist/verify.log。打包后的独立试玩目录也验证过一次。
- 本机 Godot 在普通无窗口编辑器导入时发生过原生崩溃。Windows 启动脚本仅在导入阶段使用恢复模式，游戏照常运行。导入日志仍报告 GodotTools.HotReloadAssemblyWatcher 计时器尚未进树，导入退出码为 0，实际游戏日志中没有错误或警告。
- Blender 3.4.1 回读赤蝶部分高光材质时曾给出 KHR_materials_specular 除零警告。GLB 浮点与逐帧变形检查通过，仍需留意不同渲染器下高光的差异。角色与场景都只用于本轮单人演武演示。
