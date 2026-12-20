# 九尾狐仙 · NineTail V1 静态展示母版与验收记录

[头部返修复盘与版本关系](../../Docs/九尾头部建模复盘.md) · [最新正脸候选，待复评](Portrait/README.md)

[查看 V2 精修版](V2/README.md) · [同机位对照](../../Review/NineTail/V2/Compare.html) · [V2 转台](../../Review/NineTail/V2/Turntable.mp4)

[原始正面参考](Ref-Front.jpg) · [原始背面参考](Ref-Back.jpg) · [正面棚光补图](Concept-01.png) · [三视图补图](Turnaround.png) · [源工程](NineTail.V1.blend) · [静态 GLB](NineTail.V1.glb) · [回读报告](../../Review/NineTail/V1/inspection.json)

![NineTail V1 从交付 GLB 空场景回读渲染的胸像与全身](../../Review/NineTail/V1/Plate.png)

## 资产与目标

| 字段 | 本次记录 |
| --- | --- |
| 资产名、版本、用途、交付阶段 | `NineTail`（九尾狐仙），`V1`，高模静态造型评审母版与后续绑定/减面源资产，当前交付阶段：**阶段 1 · 静态造型** |
| 形体、移动方式、装备与特殊状态 | 成年女性人形（高耸狐耳、蓬松大狐尾），双足高跟站姿；空手自然微张仙气站姿（截图右侧悬浮黑折扇与脚部橙球已甄别为原游戏 HUD/场景元素，未误建为实体模型） |
| 主参考图、已确认的特征和项目视觉基准 | 主参考为用户提供的两张游戏实机截图（[Ref-Front.jpg](Ref-Front.jpg) 定五官表情、正面发型、狐耳、发饰、颈环、樱花胸印、花瓣抹胸、振袖、腰封短裙与左右不对称袜饰；[Ref-Back.jpg](Ref-Back.jpg) 定背部樱粉长发、低位双大金铃同心结束发、背部樱花青珠、雪白大狐尾、双长暗红金云纹樱花飘带与黑高跟鞋金心后跟）。视觉完成度对标[岑霁 V6](../../Docs/岑霁建模复盘.md)与赤蝶刀使 V4 |
| 补图用途、推定部分和有意差异（左右按角色自身） | 使用内置图像生成补绘[正面棚光样张](Concept-01.png)与[正交三视图](Turnaround.png)，仅用于补全原图缺失的严格 90° 侧面狐耳倾角、双束发厚度、狐尾侧面弧度与前脚面鞋口造型。左右严格按角色自身校核且与原始截图一致：**角色右腿**（正面画面左、背面画面右）为纯白过膝丝袜配暗金祥云袜口与右脚踝红绳小金铃；**角色左腿**（正面画面右、背面画面左）为暖瓷裸腿配深红双股编织绳腿环与小樱花。内侧浅粉云纹轻纱飘带以不透明 PBR 高光渐变表现轻盈感，避免实时透明排序错误 |
| 本轮反馈、改动部位及须保留的特征 | 经历“初稿小样（`DraftV1`）→ 7 项结构精修（消除后脑发帽露顶、修正刘海长度与包脸侧鬓法向、重塑狐耳与内耳柔白绒毛、消除胸口红片凸起并抬高腰封、扩展前短后长宽振袖、抬高背部双大金铃并重塑无刺狐尾、改纤巧浅口细跟配细踝带）→ 回读近景排障（修复白丝端环 UV 截断导致的切线退化、重写鞋底拱形中轴封底消除鞋口正中黑竖纹与外底穿插、外扩内衬白裙清零大腿接触、修正主展板狐耳裁切）”三轮迭代。保留已认可的甜美微笑紫瞳面容、高耸黑尖白毛狐耳、双束大金铃发尾与左右不对称袜饰 |
| 近景、背面和目标视距下的识别点 | **近景**：圆润微笑鹅蛋脸、紫罗兰渐层星瞳、黑尖白绒狐耳、耳侧红结金铃流苏、锁骨下粉色樱花胸印与白丝金云纹针织质感；**背面**：樱粉长发低位双大金铃红同心结束发、背部白色樱花青珠、巨大雪白银尖蓬松狐尾、双条垂地暗红金云纹樱花长飘带与高跟鞋金色心形后跟扣；**战斗视距**：高耸粉白狐耳、宽大红白樱花振袖、不对称右白丝/左裸腿及后拖长红飘带 |
| 源工程、贴图来源、许可及重建方法 | 源工程 [NineTail.V1.blend](NineTail.V1.blend)，全部网格与 21 张内嵌 PNG 贴图均由本目录 Python 脚本（`studio_nt.py`、`head.py`、`body.py`、`limbs.py`、`make.py`）与项目既有 `ArtSource/Atelier/studio.py`、`ArtSource/mesh.py` 纯程序化计算生成，未投影原画、未引入外部第三方网格或贴图，许可归属本项目。重建方法见文末命令 |
| 实际导出文件、版本标识或哈希、游戏加载路径 | 交付文件 [NineTail.V1.glb](NineTail.V1.glb)（SHA-256：`5724769b51f32d2540b8e032309c169ce5bdcd01ee5e607c5161dd91c28beeb1`，前 12 位 `5724769B51F3`）；26 个独立网格、1,098,710 个三角面、52 种材质、21 张内嵌 PNG 贴图。当前仅处于静态母版评审阶段，**未接入 `Game/Assets`**，未改动既有训练场角色 |
| 原画构图展示图及摆姿、缩放说明 | [主展板 Plate.png](../../Review/NineTail/V1/Plate.png)（1536×1024）由交付 GLB 空场景回读渲染：左侧为胸像正面近景，右侧为同一导出网格按 `0.382×` 原比例缩小并配摄影棚接触阴影的全身副本，未改变人物姿态与比例 |
| 同机位原尺寸对照图、版本顺序与局部近景 | [初稿与终版对照](../../Review/NineTail/V1/Comparison.png)（左列初稿 `DraftV1`、右列交付回读 `V1`）；局部近景含[头面](../../Review/NineTail/V1/Head.png)、[去发裸头](../../Review/NineTail/V1/Cranium.png)、[胸像](../../Review/NineTail/V1/Detail.png)、[斜侧](../../Review/NineTail/V1/Angle.png)、[后背狐尾与双铃](../../Review/NineTail/V1/Tail.png)、[手腕与袖口](../../Review/NineTail/V1/Hands.png)、[白丝与腿环](../../Review/NineTail/V1/Legs.png)、[高跟鞋前口](../../Review/NineTail/V1/ShoesFront.png)、[高跟鞋后跟](../../Review/NineTail/V1/Shoes.png) |
| 相机、灯光、分辨率、单位、朝向 | 毫米建模、场景单位米；Blender `Z` 向上、正面朝 `-Y`，GLB 导出 `+Y` 向上、正面朝 `+Z`。Blender 3.4.1 Cycles 中性四面柔光棚灯（Standard 色彩变换、曝光 `-0.34`）；正面/背面 `1200×1360`、主展板 `1536×1024`、模拟演武场视距 `1440×810`（纵向视场角 `38°`，相机高 `12.06m`、水平 `8.9m` 对准离地 `0.46m`） |

## 逐项复查

| 检查项 | 结论 | 证据链接或不适用原因 | 问题位置、修正与复查结果 |
| --- | --- | --- | --- |
| 设定还原与近景细节 | 通过 | [Plate](../../Review/NineTail/V1/Plate.png)、[Head](../../Review/NineTail/V1/Head.png)、[Detail](../../Review/NineTail/V1/Detail.png)、[Cranium](../../Review/NineTail/V1/Cranium.png)、[Angle](../../Review/NineTail/V1/Angle.png) | 初稿刘海偏长遮眼、包脸侧鬓法向侧偏显细、胸口红片浮突；精修后五官柔和微笑、自定义球面面部法线顺滑、樱花胸印与花瓣抹胸还原度高，裸头颅形与五官起伏正常 |
| 全身多视图、体块与支撑 | 通过 | [Front](../../Review/NineTail/V1/Front.png)、[Profile](../../Review/NineTail/V1/Profile.png)、[Back](../../Review/NineTail/V1/Back.png)、[Top](../../Review/NineTail/V1/Top.png) | 发顶高 `1.85609 m`，含高耸狐耳总高 `1.96505 m`；双鞋底最低点均为 `0.000000 m`，后长飘带最低离地 `0.06349 m`，站姿重心稳定无内八 |
| 表面层次、材质与附件连接 | 通过 | [Tail](../../Review/NineTail/V1/Tail.png)、[Hands](../../Review/NineTail/V1/Hands.png)、[Legs](../../Review/NineTail/V1/Legs.png)、[ShoesFront](../../Review/NineTail/V1/ShoesFront.png)、[Shoes](../../Review/NineTail/V1/Shoes.png) | 修正背面头顶发帽露底、落肩袖肩缝、鞋底中轴封底引发的鞋口黑竖纹及手腕衔接；发饰、颈环、腰封、青珠、狐尾与鞋跟心形金扣均具清晰立体层次 |
| 目标视距与遮挡 | 通过 | [AtScale](../../Review/NineTail/V1/AtScale.png)、[Top](../../Review/NineTail/V1/Top.png) | 按演武场实际相机（高 11.6m + 目标 0.46m、水平 8.9m、FOV 38°、1440×810）离线模拟，在关闭粒子与描边下可清晰辨认朝向、狐耳、宽振袖、右白丝与地面红预警圈 |
| 细节材质的近远景及导出后贴图绑定 | 通过 | [Legs](../../Review/NineTail/V1/Legs.png)、[inspection.json](../../Review/NineTail/V1/inspection.json) | 右腿白丝携带 3 张独立 `1024×2048` 内嵌 PNG（底色、针织法线、粗糙度），全段单调 UV 使 MikkTSpace 切线长度 `> 0.99` 且与法线正交误差 `< 0.002`；21 张内嵌贴图 100% 被引用，0 孤立冗余 |
| 结构专项（人形头面/长发/广袖/狐尾/高跟鞋） | 通过 | [Cranium](../../Review/NineTail/V1/Cranium.png)、[Tail](../../Review/NineTail/V1/Tail.png)、[Hands](../../Review/NineTail/V1/Hands.png)、[Shoes](../../Review/NineTail/V1/Shoes.png) | 隐藏外发与狐耳复核颅形五官通过；大狐尾与背部双金铃发尾贴合无顶部尖刺；宽振袖口与纤手间隙清晰；高跟鞋贴合脚背且后跟心形金扣居中稳固 |
| 导出回读与版本对照 | 通过 | [inspection.json](../../Review/NineTail/V1/inspection.json)、[Comparison](../../Review/NineTail/V1/Comparison.png) | 独立 Python 校验 `check_nt.py --self-test` 通过且 5 项损坏反例（截断、NaN 坐标、错法线、无穷切线、缺白丝法线图）全部拒绝；空场景回读 `NineTail.V1.glb` 核对 26 网格/52 材质/22 图像块像素全有限；原有 `check.cmd` 45 项纯 .NET 断言与 4 份既有 GLB 回归 0 警告通过 |
| 绑定、权重与极限姿势 | 未验证 | 本轮为阶段 1 静态造型评审母版，尚未派生减面动作网格与骨骼权重 | 后续静态签收后需派生战斗减面网，配置狐耳、双束发尾、宽振袖、大狐尾与长飘带的次级骨骼与极限姿势防穿插验证 |
| 连续动作、接触点与循环 | 未验证 | 未制作待机/行走/跑步/闪避/攻击/格挡动作片段 | 待阶段 2 绑定完成后按项目标准查支点防滑移与循环接缝 |
| 实机画面、切换与性能（Windows / Mac） | 未验证 | 按 [AGENTS.md](../../AGENTS.md) 规范未启动任何 Godot 进程，未接入 `Game` | 需待绑定与战斗版烘焙完成后在目标平台执行实机渲染、纹理过滤与帧时验证 |

## 接触与异常复查

使用空场景回读 `NineTail.V1.glb` 后的 `BVHTree` 对 14 组关键部件对执行精确三角面相交审计（编号对应网格物体名前两位，完整数据见 [inspection.json](../../Review/NineTail/V1/inspection.json)）：

| 部件与姿势 | 预期关系与允许区域 | 观察角度、证据及实际结果 | 结论 |
| --- | --- | --- | --- |
| 应避开项：`02-05`（眼睫毛 vs 前刘海） | 严格留空，0 相交 | [Head](../../Review/NineTail/V1/Head.png)、[Angle](../../Review/NineTail/V1/Angle.png)；审计交叉数 `0` | 通过 |
| 应避开项：`11-24`、`11-25`（宽振袖 vs 右/左手） | 袖口与手掌留空，0 相交 | [Hands](../../Review/NineTail/V1/Hands.png)、[Front](../../Review/NineTail/V1/Front.png)；审计交叉数 `0` / `0` | 通过 |
| 应避开项：`13-16`、`13-17`（三层短裙 vs 右/左腿） | 裙摆与大腿留空，0 相交 | [Legs](../../Review/NineTail/V1/Legs.png)；已扩宽白衬裙消除初版碰腿，复查交叉数 `0` / `0` | 通过 |
| 应避开项：`15-16`、`15-17`（大狐尾 vs 右/左腿） | 狐尾垂于腿后，0 相交 | [Profile](../../Review/NineTail/V1/Profile.png)、[Back](../../Review/NineTail/V1/Back.png)；审计交叉数 `0` / `0` | 通过 |
| 应避开项：`14-16`、`14-17`（后长飘带 vs 右/左腿） | 飘带位于外后侧，0 相交 | [Back](../../Review/NineTail/V1/Back.png)、[Legs](../../Review/NineTail/V1/Legs.png)；审计交叉数 `0` / `0` | 通过 |
| 应避开项：`16-17`（右腿 vs 左腿） | 双腿微张站姿，0 相交 | [Front](../../Review/NineTail/V1/Front.png)、[Legs](../../Review/NineTail/V1/Legs.png)；审计交叉数 `0` | 通过 |
| 应接触项：`16-20`、`17-21`（右/左脚 vs 高跟鞋） | 仅允许脚背/鞋腔接触内衬与鞋口包边，严禁穿透外底或外鞋面 | [ShoesFront](../../Review/NineTail/V1/ShoesFront.png)、[Shoes](../../Review/NineTail/V1/Shoes.png)；外底 `shoe_sole` 穿透已归零，剩余接触为鞋口内衬 `shoe_lining` 与鞋口包边 `shoe_lacquer`（778 / 776 对），近景鞋面与脚背完全平滑无露穿 | 通过 |
| 应接触项：`16-18`、`17-19`（腿部 vs 袜口金饰/红绳腿环） | 紧贴大腿与右踝曲面，无悬空 | [Legs](../../Review/NineTail/V1/Legs.png)、[ShoesFront](../../Review/NineTail/V1/ShoesFront.png)；贴合稳固（2103 / 1473 对），无悬空或穿陷 | 通过 |

### 导出与回读日志说明

- 导出时仅对含五边形及以上封口的临时求值网格挂载 `TRIANGULATE(min_vertices=5, keep_custom_normals=True)`，导出后移除，源工程 `NineTail.V1.blend` 完整保留可编辑网格与面部自定义法线。
- Blender 3.4.1 glTF 导入器在换算 `KHR_materials_specular` 时与赤蝶 V4 同样存在已知镜面色调除零告警；`audit_nt.py` 已在回读后对全部 52 种材质数值槽与 22 个图像数据块像素逐项执行 `np.isfinite` 校验并全部通过。

## 后台重建

在 `godot-3d` 根目录运行，使用 Blender 3.4.1 与含 NumPy/Pillow 的 Python（全流程离线，不调用 Godot）：

```sh
blender -b --factory-startup --python-exit-code 1 -P ArtSource/NineTail/make.py
python ArtSource/NineTail/check_nt.py --self-test
blender -b --factory-startup --python-exit-code 1 -P ArtSource/NineTail/inspect_model.py
```

## 交付结论

- **本次通过的阶段与可用范围**：**阶段 1 · 静态造型（V1）**全部适用检查项均已通过，可作为九尾狐仙角色造型评审与后续派生动作/战斗减面版的静态母版。
- **仍需返工的项目与复查方式**：当前无静态阻断项；若后续主美对脸型神态、狐耳比例或振袖宽度提出微调意见，可基于本目录独立派生 `V2` 并用同机位 `Comparison.png` 复查。
- **未验证的阶段、平台与限制**：阶段 2（绑定、减面、骨骼权重、连续动作循环与布料/长发/狐尾动态防穿插）与阶段 3（Windows / Mac Godot 4.8 Forward+ 实机渲染、纹理过滤与帧时）均未验证，暂不替换训练场既有角色。
- **保留的母版、上一版对照与回退位置**：既有 `Atelier`（岑霁 V6）、`Redwing`（赤蝶刀使 V3/V4）与 `Game/Assets` 全部原样未动；九尾狐仙首轮小样归档于 `Review/NineTail/DraftV1/`，正式静模母版与交付件归档于 `ArtSource/NineTail/NineTail.V1.blend` 与 `ArtSource/NineTail/NineTail.V1.glb`。
