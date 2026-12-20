# 红月之夜 · Boss 角色、技能与声音验收

## 交付和重建

本地试玩使用项目已有的蕾米莉亚模型与本次上传的技能演示。原始模型与贴图保留在源工程中。绘影版使用 [ScarletVesper.glb](../../Game/Assets/ScarletVesper.glb)，[Scarlet.glb](../../Game/Assets/Scarlet.glb) 保留作首版对照。场景只加载 Godot 资源。内容含第三方人物、切镜、喊招与音效，未确认公开分发许可。

以玩家提供的 891eae6244cb5fe05a4ee690c0dcd797.mp4 为招式参考。开头 2–7 秒对应高速穿身与地面裂痕，25–32 秒对应蝠群扩张血环，约 62 秒对应落点血棘，96–102 秒对应蓄势、切镜、贯穿与残留地裂。直线与俯冲先定向，神枪切镜消失后仍有 58 帧可横移。余烬没有二次伤害。录像中的歌曲没有用作本关配乐。

[重构版模型回读](../../Review/Refit/Vesper/readback.json)记录了 28 根骨骼和 129,483 个顶点。服装、蝠翼和四肢使用[新网格](../Cel/regalia.py)，动作按[改版前的 GLB](../../Review/Refit/rig.json)逐通道核对。可对照[面部](../../Review/Refit/Vesper/Face.png)、[正面](../../Review/Refit/Vesper/Front.png)、[侧面](../../Review/Refit/Vesper/Side.png)、[背面](../../Review/Refit/Vesper/Back.png)、[施法](../../Review/Refit/Vesper/Cast.png)、[展翼](../../Review/Refit/Vesper/Dive.png)、[投枪](../../Review/Refit/Vesper/Lance.png)与[俯角](../../Review/Refit/Vesper/Court.png)。[上一版回读](../../Review/Vesper/readback.json)和[战斗录像](../../Review/Vesper/ScarletPrism.mp4)仍保留作对照，[上次四人改良](../../Docs/三渲二角色改良验收.md)与[这次实机验收](../../Review/Refit/README.md)分开记录。

从 godot-3d 目录执行。Windows 机器已备有 Blender 3.4.1、Python、NumPy、SciPy、Pillow 和 FFmpeg。离线重建模型需要本地的 map/resource/wave/models/Remilia.mdx、配套贴图和 tools/vfx_studio。重建切镜及语音时用 $video 指向原始录像，$ffmpeg 指向 FFmpeg 可执行文件。仓库已包含构建和运行所需的导出资源。若要复现首版模型，移除以下两条命令中的 --vespers 参数。

```powershell
python ArtSource/Scarlet/convert.py --vespers
& 'E:\war3_tools\blender-3.4.1\blender.exe' -b --factory-startup --python-exit-code 1 -P ArtSource/Scarlet/review.py -- --vespers
python ArtSource/Scarlet/music.py $ffmpeg
python ArtSource/Scarlet/score.py $ffmpeg
python ArtSource/Scarlet/strikes.py
python ArtSource/Scarlet/cues.py $ffmpeg $video
.\check.cmd
.\play.cmd -Verify
.\play.cmd -VerifyScarlet
.\play.cmd -VerifyScarlet -Hero CenJi
.\play.cmd -VerifyScarlet -Hero NineTail
```

- [convert.py](convert.py) 只在离线制作时读取项目本地提供的骨架、网格、动作和贴图。绑定单位换算为 0.014 米，正面朝 +Z，Y 向上。[atelier.py](atelier.py) 提供旧版网格和材质槽。带 `--vespers` 时，[regalia.py](../Cel/regalia.py) 在原骨架上重建躯干、四肢、蝠翼、帽子与裙装，[vesper.py](../Cel/vesper.py) 制作头脸、眼睫、发束和曲面红瞳。内嵌 256 像素的肤色渐变与 512 像素的虹膜图。不要让导入器自动减面。
- [review.py](review.py) 在空场景回读 GLB，按每段 41 个采样点检查，记录骨骼、权重、动作端点和高度。[首版回读报告](../../Review/Scarlet/readback.json)中的 loopGap 仅用于悬停与滑行。死亡片段按原始动作下沉，游戏在第 48 帧隐藏模型。
- [music.py](music.py) 生成选人音乐和基础音效。[score.py](score.py) 与 [orchestra.py](orchestra.py) 离线合成三首独立循环的原创乐曲。庭院使用长笛、键盘与钟声，首领上半场用长音铜管与切分节奏，速度在 145–151 BPM 之间。下半场重排主题和转调，速度在 150–158 BPM 之间。过门插入短小节。系统 GM 音色库没有放入游戏。编曲研究参考[乐曲结构与创作说明](https://w.atwiki.jp/tohomusicdb/pages/142.html)和[ZUN 对铜管音色的访谈](https://en.touhougarakuta.com/article/specialtaidan_zun_hiroyuki_3-en/)，旋律重新创作。
- [strikes.py](strikes.py) 生成刀、伞、狐火各自的挥动和命中音，另有重击、碎甲、格挡、闪身、处决及关卡提示音。命中音从实际伤害事件触发，群攻合并短时间内重复的声音。使用总线峰值限制器保护多声部叠加。
- [cues.py](cues.py) 从用户提供的演示截取两张切镜和八段语音或冲击声。部分喊招与原来的撞击声已经混在一起。宫殿和樱花仍由 [garden.py](../Court/garden.py) 生成，花簇改用独立 UV 和五瓣花着色器。

## 原版验收存档

以下截图保留首版庭院与战斗界面。新版的构图、实机截图和技能调整见[红月钟庭](../Watch/README.md)。

| 检查 | 结论 | 依据 |
| --- | --- | --- |
| 设定与近景 | 通过，限本地战斗版 | [面部与饰件](../../Review/Scarlet/Face.png)、[游戏内构筑画面](../../Review/Scarlet/Plan.png)。脸部仍沿用原来的 128 像素贴图，超近景的五官、手指细度有上限。 |
| 全身多视图、支撑与衣饰 | 通过 | [正面](../../Review/Scarlet/Front.png)、[侧面](../../Review/Scarlet/Side.png)、[背面](../../Review/Scarlet/Back.png)。移除旧平面蝴蝶结，翼膜与翼缘使用相同权重，帽檐、袖口及三层裙摆分别成形。 |
| 飞行、动作与极限姿态 | 通过，抽样 | [展翼](../../Review/Scarlet/Dive.png)、[投枪](../../Review/Scarlet/Lance.png)、[俯角](../../Review/Scarlet/Court.png)。悬停最低点约 0.175 米，滑行约 0.426 米，循环端点差均为零。飞行单位不适用步态足滑测试。 |
| 导出与蒙皮 | 通过 | 55,381 顶点、102,340 三角形、28 根骨骼、7 段动作、5 组材质。权重归一，未检出非有限坐标。 |
| 两阶段战斗视距 | 通过 | [血环](../../Review/Scarlet/Bats.png)、[血棘](../../Review/Scarlet/Thorns.png)、[神枪切镜](../../Review/Scarlet/CutIn.png)、[贯穿](../../Review/Scarlet/Spear.png)。相机 38°，1440×810，按双方距离动态取景。重合时给主角补青色轮廓和判定点。 |
| 角色技能 | 通过，Windows 自动输入 | [朱伞格挡](../../Review/Scarlet/Guard.png)、[冰环与冰鸟](../../Review/Scarlet/Snow.png)、[灵火](../../Review/Scarlet/Fox.png)、[螺旋弹幕](../../Review/Scarlet/Spiral.png)。 |
| 实机 | 通过，Windows x64 | Godot 4.8 .NET、Vulkan Forward+、RTX 5080。固定模拟 60 Hz，正常运行上限 120 FPS。回放用自动按键，手感仍需玩家判断。其他 GPU、Mac、手柄、多人未验证。 |

运行完整门禁后可执行 `Tools/package-player.ps1 -Destination Dist/新目录`。这是带已编译程序集、导入资源和运行环境的本地 Windows 预览包。没有使用官方发行导出模板。运行 `play.cmd -Record` 会由 Godot Movie Maker 写出带声 AVI。使用绝对路径以免引擎在相对目录未解析时崩溃。
