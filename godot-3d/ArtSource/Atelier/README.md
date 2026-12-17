# 岑霁 · 持伞静态精模 V6

[设定](../../../godot/concepts/02-cen-ji/01-cen-ji.png) · [精模](../../Review/Atelier/Atelier.png) · [头部对照](../../Review/Atelier/Heads.png) · [全身对照](../../Review/Atelier/Comparison.png) · [GLB 回读](../../Review/Atelier/Glb.png)

精模有 16 个网格部件、29 种材质、1,920,836 个三角面。含鞋跟和头发高约 1.911 米，约 7.59 头身。

CenJi.Atelier.blend 是可分部件编辑的展示母版，带灯光、相机和三张打包贴图。CenJi.Atelier.glb 只含静态人物与收拢的伞。沿用原先的五官底色、发丝和织锦纹理，见[贴图来源](../Textures/README.md)。本版重建网格，不沿用战斗版的骨架、动作或减面设置。展示姿态参照设定图正面，刀收在伞中的造型未制作独立刀身。

## V6 站姿与腿长

[同机位对照](../../Review/Atelier/Stance.png)从左至右依次为第五版、仅调整站姿、采用新站姿并加长腿部的第六版。左右两人来自各自导出的 GLB。中间一人用第五版原身高、伞及服饰，配上撤销长度增量的新版双腿。三个人物脚底共用地面，不做等高缩放。

第五版站立时膝盖比足踝明显靠内。第六版把支撑脚收至重心下方，持伞侧脚稍后撤，膝盖顺着腿部走向打开。下表为正面投影的截面中心间距。膝部取 V5 离地 545 毫米及 V6 离地 561 毫米，踝部均取 150 毫米。

| 位置 | V5 | 只改姿势 | V6 |
| --- | ---: | ---: | ---: |
| 双膝 | 136.1 mm | 172.6 mm | 172.6 mm |
| 双踝 | 216.5 mm | 189.8 mm | 189.8 mm |

[stance.py](stance.py) 控制髋、膝、踝位置和鞋尖角度。小腿增加 16 毫米，大腿增加 20 毫米。保留第五版腿部截面，脚踝以下保持原尺寸。头、躯干、衣裙与手臂整体上移 36 毫米。握伞处同步抬高，伞尖高度保持不变。第六版是独立展示模型，训练场继续使用原战斗版。

## V4 与 V5 下半身调整记录

[同机位对照，左 V4、右 V5](../../Review/Atelier/Proportions.png)。两份原始尺寸 GLB 同时放进一个场景，只做横向平移。V5 保留原头脸、发型、上衣、手臂和伞。调整了腰封下缘、胯部衣褶、裙片搭接和两条腿的截面。小腿肚和膝盖分别塑形，保留靴筒至脚踝的收束。没有改换训练场的角色资产。

导出后逐个比较了 12 个未调整部件的顶点位置及物体变换。以下为两个静态 GLB 在指定离地高度的水平截面左右宽度，单位为毫米，取支撑腿数据。靴筒和脚踝处计入鞋靴外形。

| 位置 | 离地高度 | V4 | V5 |
| --- | ---: | ---: | ---: |
| 大腿 | 780 | 146.4 | 185.3 |
| 膝上 | 600 | 109.0 | 130.5 |
| 小腿靴筒 | 375 | 110.4 | 130.6 |
| 脚踝上方 | 205 | 69.3 | 74.7 |

## 观察要点

- 01 至 08 为头面和头发。眉眼和嘴的色彩来自脸部 UV，眼睑边线与上睫毛是独立几何，未做可动眼球。关掉 03 至 08 可单看头脸。对照同一机位的[头脸](../../Review/Atelier/Cranium.png)与[覆发效果](../../Review/Atelier/Study.png)，再检查[侧面](../../Review/Atelier/Profile.png)和[俯视](../../Review/Atelier/Top.png)。
- 10 至 17 为上衣、腰封、裙、腿和靴、左右臂和伞。肩与髋反向倾斜，扶腰侧腿承重，另一脚略后撤。模型空间使用米，建模脚本内使用毫米。身高计入发顶与鞋跟，姿态下的头身比按最低点到发顶除以下巴到发顶计算。
- [战斗原型与精模对比](../../Review/Atelier/Comparison.png)用同一正交相机、同一套灯光、原始尺寸。旧版取 Idle 第一帧并微调朝向，精模使用定姿。两版均从 GLB 读取。主图三视展示使用 Blender 原材质，近景使用同一网格的放大实例。GLB 无法完整保留母版里的织物凹凸、头发各向异性和皮肤次表面散射。
- 本版为独立造型研究。手指与伞柄、衣摆内外层和发束之间仍有相交。未做动画拓扑、绑定、布料模拟或运行时优化，保留 Game/Assets/CenJi.glb 作为原训练场角色。

## 后台重建

Blender 3.4.1，从 godot-3d 目录运行。将 blender 换成可执行文件路径。第一条会重写此目录的同名模型及对应预览，手改母版前先另存。脚本依赖上一级 mesh.py、sculpt.py 和 Textures。第三条读取战斗原型展示版 CenJi.high.glb。第四条读取第六版资源包中的 V5 文件生成站姿对照，也可指定另存的 V5 静态 GLB 路径。若要重做历史身形对照，依次传入 V4 和 V5 两个 GLB 路径。

```sh
blender -b --factory-startup --python-exit-code 1 -P ArtSource/Atelier/make.py -- final
blender -b --factory-startup --python-exit-code 1 -P ArtSource/Atelier/inspect_glb.py
blender -b --factory-startup --python-exit-code 1 -P ArtSource/Atelier/compare.py
blender -b --factory-startup --python-exit-code 1 -P ArtSource/Atelier/proportions.py -- Reference/V5/CenJi.Atelier.glb
```

inspect_glb.py 重新打开母版检查贴图，检查 GLB 中的网格、UV、内嵌纹理和浮点数据，在同一灯光下删除母版人物并导入 GLB 渲染。全部步骤只使用 Blender 后台。
