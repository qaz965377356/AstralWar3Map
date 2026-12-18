# 赤蝶刀使 · 攻速与刀光 04

[19.5 秒离线对照](../../Review/Court/Redwing-Tempo.mp4) · [战斗网格回读](../../Review/Court/Redwing.json) · [选角网格回读](../../Review/Court/Redwing-Detail.json)

## 游戏参数

| 普攻 | 修改前 | 本版 |
| --- | ---: | ---: |
| 两次输入获准的间隔 | 13 帧 | 16 帧 |
| 每刀用时 | 0.217 秒 | 0.267 秒 |
| 连续四刀回到下一轮 | 0.867 秒 | 1.067 秒 |
| 每轮伤害 | 121 | 121 |
| 持续全命中时每秒普攻伤害 | 139.6 | 113.4 |

[战斗逻辑](../../Core/Duel.cs)的 `RedwingCutFrames` 同时决定普攻冷却及动画播放速度。每秒 60 个逻辑帧，第一刀从第 1 帧开始时，其余三刀分别在第 17、33、49 帧开始，第 65 帧可进入下一轮。18 帧方案未能通过原训练关胜利测试，16 帧通过。保留每刀 22、22、22、55 的伤害、2.25 米判定距离、52 帧续接窗口和移动速度。岑霁与九尾仍为 17 和 15 帧。

[刀光](../../Game/Effects/RedwingTrail.cs)根据最终刀骨姿势，在骨架空间采样刀身曲线。亮线沿刀身朝向镜头，单次采样就能显示。最近 5 个逻辑帧的轨迹生成弧光，按采样间隔衰减。[材质](../../Game/Effects/RedwingBlade.gdshader)以加色混合叠加红色光晕和暖色刃线，保留深度测试。各段生效区间如下，按每刀第 0 帧起算。

| 刀次 | 亮线可见窗口 | 复看点 |
| --- | --- | --- |
| 拔刀横斩 | 4–12 | 离鞘后点亮，避免整段刀鞘发光 |
| 双手斜切 | 2–12 | 由高至低的动作方向 |
| 低位回斩 | 2–12 | 前进时轨迹不因角色平移而拉长 |
| 举刀下劈 | 2–10 | 刃线在纵向投影下仍可辨认，收刀前熄灭 |

## 离线验收

| 检查项 | 结果和范围 |
| --- | --- |
| 资产与识别 | [赤蝶 V4 母版](../Redwing/V4/Redwing.V4.blend)与 02 握刀设计。沿用项目模型和贴图，走跑参考见 [SOURCES](../Motion/SOURCES.md)。[交付 GLB](../../Game/Assets/RedwingBattle.glb) 的 SHA-256 前缀为 `df17ad654f38`。双手握柄时右手近刀镡、左手近柄尾。 |
| 姿势与接触 | 延续 03 版九段动作，31 骨、24 张嵌入图。精模 213121 面，战斗模型 106880 面。已从 GLB 分档回读正侧背、全身和动作。每档斩击 164 个整数帧与半帧采样，指定持物接触、循环和四刀交接检查通过。普通攻击时仅调整播放速率和视觉效果。 |
| 战斗视距 | Blender 按游戏镜头模拟。1440 × 810、垂直视场 38°、俯角约 52.5°，方向光与场地贴图。站定及每秒前进 4.6 米两段每秒采样 30 次，同屏对照每秒采样 60 次。左边按旧节奏和旧残影计算，右边按新节奏和新刀光计算。两者同时起手，刀次标记跟随右侧。 |
| 构建与逻辑 | Windows 独立目录内执行离线检查，210 次纯 .NET 断言通过。覆盖按住攻击时的触发帧、冷却期间重复输入、移动位移、判定方向、训练胜利及失败。三角色资产通过检查，Debug 编译零警告、零错误。 |
| 未验证 | 未启动 Godot。离线回放使用简化训练目标和加色材质模拟，不含 HUD、地面范围提示及引擎后处理。实际着色器编译、动画树混合、低帧率和性能、侧移、倒退、急转及打断效果待实机验证。已在 [CourtCheck](../../Game/CourtCheck.cs) 增加四刀显示及闪避清除检查。 |

## 重建

在 `godot-3d` 下执行。若重新从单网格制作，先由 `finish.py` 生成双网格包，再执行 `redwing_motion.py`。后者识别已升级的刀骨和鞘骨，可重复烘焙。仅调整攻速与刀光时不必再次导出模型。

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 -P ArtSource/Court/redwing_motion.py
blender --background --factory-startup --disable-autoexec --python-exit-code 1 -P ArtSource/Court/review.py -- Redwing --check
blender --background --factory-startup --disable-autoexec --python-exit-code 1 -P ArtSource/Court/redwing_study.py -- --combat
```

可编辑回放输出到 `Dist/Redwing-Tempo/Redwing-Tempo.blend`，保留源动作采样，用 NLA 在每秒 60 帧的时间线上显示普攻节奏。刀光和移动分层在回放脚本与游戏代码中实现。对照视频直接读取同一份战斗 GLB，不依赖旧版备份。最后一条命令可追加支持 libass 的 FFmpeg 路径。

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 -P ArtSource/Court/redwing_game.py -- field,run half
blender --background --factory-startup --disable-autoexec --python-exit-code 1 -P ArtSource/Court/redwing_game.py -- pair all
python ArtSource/Court/redwing_game_reel.py
```
