# 红月钟庭角色验收 · 蕾米莉亚与岑霁

[实机同机位对照](index.html) · [蕾米莉亚离线短片](ScarletVesper.mp4) · [动作数据对比](rig.json) · [肉鸽设计视频与战斗测试笔记](Study/README.md)

## 资产与目标

Windows 本机单人试玩。本轮以游戏实际载入的 [ScarletVesper.glb](../../Game/Assets/ScarletVesper.glb) 和 [CenJiBattle.glb](../../Game/Assets/CenJiBattle.glb) 为交付物。源 GLB 以米计，Y 向上，正面朝 +Z。改前取自提交 `83bf4d6`。首版 Scarlet、岑霁 V6 静模、动作母版、头像图标、技能时序和战斗规则保持原样。沿用项目提供的角色与切镜素材，未核验对外发行许可。

**蕾米莉亚**　参照项目[原有切镜](../../Game/Assets/ScarletCard.png)的红瞳、蓝灰短发、红结和暗色蝠翼，调整颌线和眼睑曲线，扩大侧结，重建帽檐、肩袖、手指、裙片、鞋和翼膜。背面靠翼骨弧线与后腰缎带辨认朝向。远景将高对比的翼纹收至边缘，避免叠在背景钟盘上。沿用 28 根骨骼，7 段动作。新网格 129,483 个顶点、243,400 个三角面、8 个材质槽。

**岑霁**　[原始定稿](../../../godot/concepts/02-cen-ji/01-cen-ji.png)的眉眼、眼下痣、侧辫、长发和朱伞保留。母版为构图把头部姿态写入顶点。沿用这一姿态绕模型转身时，近侧眼睛和下巴显得偏斜。[烘焙步骤](../../ArtSource/Cel/heroes.py)在原枢轴消除固定侧倾和偏转，保留轻微俯视与动画，随头一起处理耳饰、眼睫、发根和法线，在肩颈处过渡。训练场合并材质单独核对。高精版和训练版各保留 34 根骨骼、9 段动作。

## 逐项复查

| 检查项 | 结论 | 证据与范围 |
| --- | --- | --- |
| 设定与近景 | 通过，限当前试玩镜头 | [首领正面](Scarlet/ScarletVesper-Front.png)、[侧转](Scarlet/ScarletVesper-Turn.png)、[自然光](Vesper/Face.png)、[岑霁正面](CenJi/CenJi-Front.png)、[侧面](CenJi/CenJi-Profile.png)、[训练版](Training/CenJi-field-Front.png)。修过帽带、腰饰和小腿露出袜面的问题。审美取舍留给玩家确认。 |
| 体块、背面与动作 | 通过，限取样 | [全身](Scarlet/ScarletVesper-Figure.png)、[背面](Scarlet/ScarletVesper-Back.png)、[侧面](Vesper/Side.png)、[岑霁背面](CenJi/CenJi-Back.png)。首领飞行，足底锁定不适用。 |
| 目标视距 | 通过 | Godot 4.8 .NET，Forward+，1440 × 810。选角和星印预览用游戏自带 30° 相机及场景灯光，战斗为 38°。对照[旧](Godot/Before-Plan.png)和[新](Godot/After-Plan.png)的星印预览、[展翼](Godot/After-Spread.png)、[开场](Godot/After-Opening.png)、[长条预警](Godot/After-Tell.png)。 |
| 转身与面部 | 通过 | 用游戏鼠标输入从默认方向向两侧各转 90°，每隔 30° 取一帧，再回到默认方向。[旧版](Godot/Before-Turn.png)与[新版](Godot/After-Turn.png)。新两级网格内眼角在绑定姿态下的高度差均约 0.004 mm。旧版作为反例会被新检查拒绝。 |
| 导出、权重与动作保留 | 通过 | [导出核对](rig.json)逐项比较节点、骨架、逆绑定矩阵、采样时刻和关键帧值。首领 217 条通道、岑霁 918 条通道相同。glTF Validator 两者均 0 错误。岑霁沿用两条蒙皮节点非根节点警告，改前改后均在 34 和 36 号节点。 |
| 连续动作与接触 | 通过，限指定项目 | [首领回读](Vesper/readback.json)每段 41 点，悬停与滑行循环端点位移均为零，最低离地 0.186 m 和 0.432 m。[岑霁高精](Audit/Court/CenJi-Detail.json)和[训练版](Audit/Court/CenJi.json)各 287 个整帧、28 个走路半帧，跑步支撑漂移峰值 3.63 mm。短片为 Blender 离线回放。 |
| 游戏实测 | 通过 | 源码与重新打包的 Windows 试玩版均完成[训练场](Godot/court.txt)和[岑霁两阶段战斗](Godot/cen.txt)。RTX 5080 上试玩包该次战斗用时 49.6 秒，排除截图读取的渲染间隔 p95 为 9.97 ms。训练场测试改为等待到达实际边界后再检查停步，场地与角色速度不变。 |
| 其他机型、任意动作混合中的全部衣饰接触 | 未验证 | 近景抽查与预设路线无法覆盖所有自由视角、过渡和设备。 |

## 复查方法

在 godot-3d 根目录执行。制作输入由仓库历史读取，先输出到独立目录，不覆盖游戏。首领也可用[原料转换命令](../../ArtSource/Scarlet/README.md)重建，本次验证产物哈希与游戏一致。

```powershell
python ArtSource/Cel/baseline.py
python ArtSource/Cel/retouch.py CenJi ScarletVesper --source Dist/CelCut/Base --out Dist/Refit/Trial
python ArtSource/Cel/check_refit.py --assets Dist/Refit/Trial
python ArtSource/Cel/check_refit.py --report Review/Refit/rig.json
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/Scarlet/review.py -- --vespers
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/Court/review.py -- --check --review-root=Review/Refit/Audit CenJi
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/Cel/review.py -- --names CenJi ScarletVesper --shots head figure --out Dist/Refit/Plates
& $blender -b --factory-startup --python-exit-code 1 -P ArtSource/Cel/reel.py -- ScarletVesper
.\check.cmd
```

Windows 实机入口为 `.\play.cmd -VerifyScarlet -Hero CenJi` 和 `.\play.cmd -Verify`。前者在 Dist 中生成转身、星印、展翼与战斗截图，后者验证训练场。两项均会启动游戏，并在验证结束时退出。
