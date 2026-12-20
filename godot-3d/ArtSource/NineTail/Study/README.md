# 九尾狐仙 · 分件建模与表情试验 01

[返回工作流](../../../Docs/角色分件建模工作流.md) · [打开候选 GLB](../../../Review/NineTailStudy/NineTailStudy.glb) · [待机短片](../../../Review/NineTailStudy/Idle.mp4) · [回读报告](../../../Review/NineTailStudy/audit.json)

## 范围与视觉基准

本轮验证已有角色的局部翻修。沿用[正面](../Ref-Front.jpg)、[背面](../Ref-Back.jpg)和[原模型](../../../Game/Assets/NineTailBattle.glb)的粉发、狐耳、铃结和单束白尾。细发的弧度及眨眼节奏为本次设计。原画没有给出闭眼和完整侧脸，侧面用现有头部体积约束。按[岑霁基准](../../../Docs/岑霁建模复盘.md)进行近景、回读和动作对照。没有重新生成参考图或整身网格。

| 原版近景 | 新版中性 | 新版闭眼微笑 |
| --- | --- | --- |
| ![原版](../../../Review/NineTailStudy/BaseFront.png) | ![新版](../../../Review/NineTailStudy/Front.png) | ![组合](../../../Review/NineTailStudy/Joy.png) |

| 过渡 | 闭合 | 微笑 |
| --- | --- | --- |
| ![过渡](../../../Review/NineTailStudy/Half.png) | ![闭合](../../../Review/NineTailStudy/Closed.png) | ![微笑](../../../Review/NineTailStudy/Smile.png) |

| 部件 | 装配与材质 | 运动与回退 |
| --- | --- | --- |
| 刘海、脸侧与外层发梢 | 新增十束渐细的椭圆截面发束，复用 hair_bang 和原贴图，战斗与训练分别增加 5400、1920 个三角面 | 仅随 Head，发根嵌入原发型。增补件位于两套网格最后一个图元，可从原版重建 |
| 眼白、虹膜、眼部高光、眼线、睫毛及眼褶 | 复用原有几何与六个材质，按脸部表面深度制作 Blink。排除共用高光材质的垂饰 | 第 21 帧检查半闭，第 22 帧检查闭合。第一版虹膜内退过早，已将终点移到眼线后方，分开眼白、虹膜和高光深度 |
| 眉眼与嘴线 | Smile 复用眼周和 carmine 嘴线，沿表面提升嘴角 | 第 54 帧单独检查，第 67 帧检查叠加。切换至非待机动作时，运行端需确认权重回零 |
| 身体、裙、尾、装备 | 原 GLB 的材质、UV、法线、权重、47 个关节与全部原二进制流保留 | 9 段原动作的骨骼采样未改变，只给 Idle 的两级网格追加表情轨道。未增加弹簧物理 |

## 逐项验收

| 项目 | 结论 | 复核记录 |
| --- | --- | --- |
| 近景造型与表情 | 离线通过 | [侧转](../../../Review/NineTailStudy/Turn.png)与[原版](../../../Review/NineTailStudy/BaseTurn.png)对照可见刘海尖端、脸侧细发和两侧不等长的发束。[斜侧闭眼](../../../Review/NineTailStudy/ClosedTurn.png)未见明显露白。快速眨眼采用眼部各层收拢，慢放能看出虹膜压缩，不适合作长时间半闭眼表情 |
| 灰模与体块 | 离线通过 | [头部正面](../../../Review/NineTailStudy/Gray/HeadFront.png)、[侧面](../../../Review/NineTailStudy/Gray/HeadRight.png)、[背面](../../../Review/NineTailStudy/Gray/HeadBack.png)、[隐藏前发](../../../Review/NineTailStudy/Gray/BareTurn.png)、[全身](../../../Review/NineTailStudy/Gray/BodyFront.png)。隐藏 hair_ 材质后仍保留后层、铃饰与发结 |
| 全身与表面 | 离线通过 | [正](../../../Review/NineTailStudy/Body.png) · [背](../../../Review/NineTailStudy/Back.png) · [侧](../../../Review/NineTailStudy/Side.png)。保留原衣装、双垂带与尾部轮廓 |
| 战斗视距 | 局部离线通过 | [行走](../../../Review/NineTailStudy/Walk.png)与[斩击](../../../Review/NineTailStudy/Slash2.png)未见新增发束遮挡身形。细发在该视距下很难辨认，主要收益在近景。未测技能预警、其他角色同框 |
| 导出与绑定 | 离线通过 | 两套网格均有 Blink 和 Smile。[训练版闭眼](../../../Review/NineTailStudy/FieldClosed.png)。glTF Validator 新旧均 0 错误、2 条原有非根蒙皮节点警告。Blender 3.4 对表情节点生成同名空物体，回读脚本按网格类型和层级名称定位 |
| 连续动作与接触 | 表情循环通过，足底未重测 | 30 fps、3.2 秒，96 帧正常速度短片，解码抽看。Idle 首尾表情权重均为零，期间眨眼两次。走跑支点、极限姿态与碰撞没有重新验收 |
| Godot 运行与性能 | 未验证 | 游戏仍加载原版。候选文件从 24,361,348 增至 27,719,948 字节。切换动作、表情轨道、材质、加载开销和帧率需在目标端验证 |

项目单位为米，GLB 正面 +Z。Blender 3.4.1 后台 Cycles，三渲二预览同一相机空间主光，正交头部宽 0.508 米、全身宽 2.4 米，彩色静帧 680 方图，灰模 600 方图。战斗裁区取 1440 × 810、纵向视场角 38° 的 480 × 448 原尺寸区域。短片 480 方图。试验通过范围为近景发束与待机表情，未批准替换游戏版本。

## 重建

在 godot-3d 目录运行，Python 需要 NumPy 与 SciPy。输出只写入 Review/NineTailStudy，重复执行会更新试验结果。不要用 Python 的 -O 选项关闭断言。

```powershell
python ArtSource/NineTail/Study/build.py
python ArtSource/NineTail/Study/verify.py
python ArtSource/NineTail/Study/test_study.py
$blender = 'E:\war3_tools\blender-3.4.1\blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/NineTail/Study/render.py -- all
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/NineTail/Study/render.py -- movie
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/Cel/gray_views.py -- Review/NineTailStudy/NineTailStudy.glb NineTailBattle Review/NineTailStudy/Gray --head 0 -.025 1.724 .508 --body 0 0 .98 2.4 --hide-prefix hair_
```

保留原版即可回退。新版 GLB 同时包含 Battle 与 Field，通用查看器若显示双层重叠，应分别查看其中一个网格。
