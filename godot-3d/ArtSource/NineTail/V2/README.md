# 九尾狐仙 V2 · 静态造型评审

[三维模型](NineTail.V2.glb) · [Blender 源工程](NineTail.V2.blend) · [同机位切换对照](../../../Review/NineTail/V2/Compare.html) · [八秒转台](../../../Review/NineTail/V2/Turntable.mp4) · [结构报告](../../../Review/NineTail/V2/inspection.json) · [接触位置](../../../Review/NineTail/V2/fit.json)

![V2 导出后重新导入的胸像和全身](../../../Review/NineTail/V2/Plate.png)

## 资产与目标

- **阶段与用途**　人形，地面站立，空手，带长发、垂袖、飘带和一束外露白尾。当前为静态高模，可用于造型评审和后续拓扑制作。游戏没有切换到此版本。
- **依据**　[原始正面](../Ref-Front.jpg)定五官、发饰、衣装与左右腿饰，[原始背面](../Ref-Back.jpg)定背发、铃结和白尾。沿用已有的[正面补图](../Concept-01.png)与[三视图补图](../Turnaround.png)补足中性光颜色、侧面深度和鞋口。项目基准见[岑霁复盘](../../../Docs/岑霁建模复盘.md)。参考图没有投射到人物表面。
- **改动**　按原图重新塑造眼睑、下颌、偏分刘海、贴脸弯发和耳尖。将双束长发收至腰侧金铃，重裁宽袖、花瓣领、腰封和裙片，补齐紫带、花结、卷草刺绣与灰尾尖。保留角色右腿白袜配铃、左腿红绳、黑色高跟鞋、原站姿和基本身高。内层飘带用不透明渐变布面，侧后方能看见厚度和不同的折线。
- **局部精修**　重新分开左侧刘海末端，补上狐耳的尖绒和紫色虹膜下缘反光。花瓣领与袖口相接，内衬加入折片和小珠。腰间樱花分八片外瓣和五片内瓣，金叶沿腰封贴合，背面以玉扣和金线衔接尾根。
- **来源**　V2 脚本生成本次网格和材质。沿用仓库的 [Atelier](../../Atelier/studio.py)、[网格库](../../mesh.py)、[V1 部件库](../studio_nt.py)、[手脚与丝袜贴图](../limbs.py)及[棚灯](../studio_light.py)。没有新增外部网格、纹理或许可依赖。
- **尺度与相机**　建模使用毫米，Blender 场景单位米，Z 向上、正面朝 −Y。GLB 为 Y 向上、正面朝 +Z。足底到耳尖 1.96148 米，发顶高 1.85586 米。V1、V2 均使用原检查脚本的 Cycles 四面柔光、Standard 色彩和 −0.34 曝光。正背面原尺寸正交图 1200 × 1360，视野高 2.16 米。展板 1536 × 1024，右侧全身为同一模型等比 0.382 倍副本，左侧胸像保持原尺寸。转台使用 0.388 倍全身副本，正交视野宽 1.34 米，绕竖轴转一圈，仅用于展示。
- **版本**　[上一版工程与交接](../README.md)原样保留。V2 有 26 个网格、1,337,584 个三角面、62 个材质、26 张内嵌 PNG。交付 GLB 的 SHA-256 为 `5bbeb865ef14fe7368d50a4d10ef2e3ce9fb10a20a2c68a34f9bacc45239c57e`。

## 逐项复查

| 项目 | 结论 | 证据与观察 |
| --- | --- | --- |
| 近景与设定 | 通过 | [初版](../../../Review/NineTail/V1/Plate.png)和[新版](../../../Review/NineTail/V2/Plate.png)使用相同机位。眼尾收缓，露出单侧眉形，腰花下方两条紫带完整可见。原画手绘发丝与模型高光仍有差别，相似度留待美术确认。 |
| 体块与支撑 | 通过 | [正面](../../../Review/NineTail/V2/Front.png)、[侧面](../../../Review/NineTail/V2/Profile.png)、[背面](../../../Review/NineTail/V2/Back.png)、[俯视](../../../Review/NineTail/V2/Top.png)。耳尖和侧翼轮廓独立，发顶封口，脚跟、前掌均落地，飘带最低点距地约 69 毫米。 |
| 头脸和分束 | 通过 | [裸头](../../../Review/NineTail/V2/Cranium.png)、[覆发](../../../Review/NineTail/V2/Head.png)、[斜侧](../../../Review/NineTail/V2/Angle.png)。重新贴合眉骨并让鬓发绕开眼尾。 |
| 衣装和接点 | 通过 | [领口和腰饰](../../../Review/NineTail/V2/Detail.png)、[手袖](../../../Review/NineTail/V2/Hands.png)、[尾根](../../../Review/NineTail/V2/Tail.png)。袋袖下缘落到手后，双束发在金铃处收紧，白尾沿后腰向外卷。 |
| 腿饰、鞋袜与细织物 | 通过 | [髋膝踝](../../../Review/NineTail/V2/Legs.png)、[前掌](../../../Review/NineTail/V2/ShoesFront.png)、[鞋跟](../../../Review/NineTail/V2/Shoes.png)。导出后白袜颜色、法线、粗糙度三张 1024 × 2048 贴图和切线绑定通过校验。 |
| 目标视距 | 通过 | [离线演武场镜头](../../../Review/NineTail/V2/AtScale.png)使用 1440 × 810、垂直视场 38°、相机高 12.06 米、水平距 8.9 米、对准 0.46 米。能分辨粉色双耳、白袖和绯裙，预警圈外沿可读。 |
| 导出与回读 | 通过 | 清空场景后从 GLB 重载。尺寸、材质、UV、单位法线、索引和内嵌图像通过。截断、坐标 NaN、异常法线、无穷切线、缺失白袜法线贴图五项负例均被拒绝。 |
| 骨骼、变形、走跑与攻击 | 不适用 | 本轮保留静态母版，转台只旋转展示对象，没有骨骼动画。 |
| Godot 实机切换、性能、动态遮挡 | 未验证 | 未启动引擎，未修改运行时资源和角色选择。 |

## 接触与异常复查

| 部件 | 预期与实测 | 结论 |
| --- | --- | --- |
| 眉睫与发束、双手与袖口 | 回读后用三角形 BVH 检查。眉眼与前发、袖子与双臂、左右手及指甲均无交叉。 | 通过 |
| 裙、尾、垂带与腿 | 裙摆、白尾、垂带分别对双腿，左右腿彼此，尾巴对垂带均无交叉。 | 通过 |
| 肩与臂、腕与掌、后发与金铃、腰封与尾根 | 固定端应贴合。相交均有记录，结合侧面和部件近景核对。 | 通过 |
| 脚与鞋、腿与系带 | 内衬、鞋口内侧和缠绕饰件允许贴合。局部接触材质和范围见接触报告。正面、后跟和侧视无可见穿出。 | 通过 |

Blender 3.4.1 回读时在 `KHR_materials_specular` 色调换算处提示除零和无效除法。检查了全部回读材质的数值输入和图像像素，结果均有限。其他引擎的镜面亮度仍需实测。Windows 后台进程另有 TBBmalloc 初始化提示，导出和回读退出码均为 0。

## 离线重建

在 `godot-3d` 下使用 Blender 3.4.1 和含 NumPy 的 Python。重建时需保留仓库里的 [ArtSource/Textures](../../Textures/README.md)，共用的 Atelier 生成器会先读取此目录的三张基础贴图。打开交付的 GLB 和 Blender 母版无需另找贴图。以下命令不会启动游戏。转台使用 OptiX 渲染，在无相应显卡的环境下可去掉最后的 `-- optix` 使用 CPU。

```powershell
$blender = 'E:/war3_tools/blender-3.4.1/blender.exe'
$src = 'ArtSource/NineTail'
& $blender -b --factory-startup --python-exit-code 1 -P "$src/V2/make.py"
python "$src/check_nt.py" "$src/V2/NineTail.V2.glb" --self-test
& $blender -b --factory-startup --python-exit-code 1 -P "$src/inspect_model.py" -- "$src/V2/NineTail.V2.glb"
& $blender -b --factory-startup --python-exit-code 1 -P "$src/V2/fit.py"
& $blender -b --factory-startup --python-exit-code 1 -P "$src/V2/spin.py" -- optix
```

## 提交前复核

- 用 Git 暂存内容单独运行 `Tools/check.ps1`，45 项纯 .NET 检查和 4 个已有模型校验通过，编译 0 警告、0 错误。狐娘静态母版另用 `check_nt.py --self-test`、`inspect_model.py` 和 `V2/fit.py` 检查。
- 在独立目录仅取暂存的建模脚本与共用基础贴图重建。两次导出的 GLB 描述、顶点索引、UV 和 26 张图像内容一致，顶点位置分量最大差约 3.73 × 10⁻⁹ 米，法线和切线的分量差均小于 0.00009。重新导出的文件哈希会不同，本文哈希只对应交付文件。
- 解码转台成片，核对 1280 × 864、24 帧每秒、192 帧。抽看第 1、49、97、145、192 帧，检查两侧袖口、花饰接点和尾尖。

## 交付结论

V2 可供静态造型评审。源模型和对照图独立保存。后续绑定前需另做实时拓扑，在角色动作中复核刘海、袖口、发尾和飘带。
