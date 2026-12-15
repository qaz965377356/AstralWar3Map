# 地形工坊

首次制作或交接地图请从[地形工作流](地形工作流.md)开始，按顺序完成编辑、通行检查、打包和实机验收。

**优先交付精简包**　新建地图默认开启「精简导出」。已有 RPG 蓝图用 `--compact`，预算和压缩顺序见[新地形默认精简交付](地形工作流.md#新地形默认精简交付)。需要试玩工程时只发 `TerrainWalk-source.zip`，预览图留在独立目录。

**从概念图落到可走地形**　[冰封王冠 · 七曜霜庭](blueprint_frozen_crown.json)演示先判别当前模型的生图与看图能力，再制作地形底稿、组合装饰和同机位对照。打开[制作与验证说明](冰封王冠概念验证.md)查看原图、提示词、无生图回退和侧路检查。工坊内置 22 个冰雪构件与 15 个组合模板。

**学习装饰组合**　[沉日遗庭](blueprint_sunken_ruins.json)从空白 96 × 96 蓝图搭出悬日殿、沉阶池、断柱廊和覆根碑园。内置 18 个可复用组合。按[遗迹装饰组合与接地](遗迹装饰组合与接地.md)打开近景，可以在同一机位切换实际摆放与全部贴地的效果。

默认样例为 [暴风城 · 双河谷 II](blueprint_stormwind.json)，在 160 × 160 的原生地形上组合了 16 座客户端建筑、原生装饰和 20 种自制建筑构件。[雾河群岭](blueprint_riverlands.json) 演示 128 × 128 地图及外部装饰包。[白鹭湾 · 一河两城](blueprint_egret_bay.json) 用 192 × 192 地图演示逐点调宽、山路整平和渡口检查，详见[手工地形读图笔记](白鹭湾地形笔记.md)。[星庭蓝图](blueprint_astral_spire.json)保留专用生成流程。

## 暴风城 · 双河谷 II

```powershell
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_stormwind.json --sandbox --preview --out build/terrain/stormwind
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_stormwind.json --lite --sandbox --preview --out build/terrain/stormwind-lite
```

进入单人试玩图后，在聊天中输入下列命令切换镜头。低负载版保留手工布局和主路，替换 13 种构件为简化网格，减少自动散布并关闭静态接地阴影。城镇中心的固定建筑仍会占用模型预算。

| 机位 | 设计 |
|---|---|
| `-castle`、`-home` | 开场对准高台内堡，蓝顶宫楼、双塔与御阶围绕原生城堡。`-home` 回到出生广场 |
| `-gate`、`-market`、`-south` | 南门拱廊、喷泉与市集。四门只在两侧门柱阻挡通行，墙体和角塔封住其余边界 |
| `-village` | 西侧小村庄，风车、麦畦、篱笆和酒馆围绕集市 |
| `-orc`、`-orcgate` | 东南兽族营地，堡垒、战鼓、火塘与红帐，外围为木寨和獠牙门 |
| `-undead`、`-shrine`、`-crypt`、`-graves` | 东侧荒芜之地，黑色城堡、符阵、魂灯、墓室和骨墙 |
| `-ice` | 东北冰山和冰川源湖，积雪主要集中在这一区域 |
| `-forest`、`-river` | 西南森林与西河桥 |

在「摆件」中可以放置原生建筑。编号见 [landmarks.py](../../tools/terrain_studio/landmarks.py)。蓝图使用 `props`，例如 `{"id":"hcas","at":[0,864],"scale":2.18,"angle":270}`。建筑按实际单位类型生成，以保留升级后的外观，禁止通过散布层随机刷建筑。建筑足迹写入 WPM，显示成本按对应模型全部网格的三角面估算。所有原生模型由客户端按 ID 加载。地貌图的图标只示意布局与阵营。区域可用 `"marker":false` 隐藏辅助检查点的常驻标注。

带原生建筑的地形包还包含 `map/war3mapUnits.doo` 和 `TerrainLandmarks.j`。前者按[经典版单位记录](https://github.com/flowtsohg/mdx-m3-viewer/blob/master/src/parsers/w3x/unitsdoo/unit.ts)写入供编辑器查看，后者在试玩图初始化时以中立被动玩家创建布景、设置阵营色并暂停单位。移植到已有地图时先合并单位记录，避免覆盖现有预放单位。若编辑器已经据此生成单位初始化代码，勿再重复调用 `CreateTerrainLandmarks`。

构件由 [build_districts.py](../../tools/terrain_studio/build_districts.py) 生成。修改造型后运行 `python tools/terrain_studio/build_districts.py` 重建 MDX800 和目录表，再重新烘焙地图。两版共用 `Districts/StoneAndSilk.blp`。移植时合并 W3D、DOO 和导入表，保留资源相对路径，避免与已有物编 ID 冲突。

亡灵地界用带 `"blight":true` 的地表层绘制。导出同时写入 W3E 顶点和 [WPM 荒芜位](https://867380699.github.io/blog/2019/05/09/W3X_Files_Format) `0x20`，保留通行位并排除水面。脚本将相邻地格合并为矩形，在建筑创建完毕后调用 `SetBlightRect`。移植到已有地图时，合并 `TerrainBlight.j` 并在初始化末尾调用一次 `ApplyTerrainBlight()`。未画荒芜区的地图不会生成这段脚本。

### 近景检查

传入本机经典版游戏安装目录可启用「近景」。切换机位检查模型比例、城墙接缝与地表覆盖。命令行可按同一蓝图批量输出 PNG。

```powershell
python tools/terrain_studio/server.py --game "D:\Warcraft III" --open
python tools/terrain_studio/render_districts.py --game "D:\Warcraft III" --width 1500 --span 3580 --views castle,gate,orc,undead --out build/terrain/districts
```

近景从本机读取模型、地砖与贴图，只用于离线构图检查。荒芜范围取自生成的 WPM。预览省略粒子和水面，光照、阴影、透视及遮挡与实机可能不同。地图包不含从游戏安装目录读取的原生美术文件。未指定游戏目录时，其余视图与地图导出仍可用。

## 开始编辑

在仓库根目录执行。环境与 VFX Studio 共用 Python、NumPy 和 Pillow。打包试玩图和加载原生模型近景需要本地 w3x2lni。只用工坊内置的 Ruins、Districts 和 Grove 时可省略 `--game` 查看构件实模。

```powershell
python tools/terrain_studio/server.py --open
```

默认打开 [本机编辑器](http://127.0.0.1:8973/)。可用 `--port` 换端口，用 `--blueprint 路径` 载入自己的 rpg-v1 蓝图。编辑器仅绑定到本机。工作内容保存在当前页面内，刷新前用「保存 JSON」下载。导出地形包会下载 ZIP，包含蓝图、报告和原生地形文件。精简模式单独保留预览，关闭后 ZIP 另含六张检查图。

1. 打开示例，或点「新建」继承当前尺寸和地砖表。用右下角「全图参数与路线 JSON」修改地图名、尺寸、种子、坡度阈值和单位半径。
2. 在「图层」中添加山丘、平台、阶地、河流、道路或多边形。圆点控制启用状态，箭头调整顺序。右侧修改数值，复杂条件用「编辑 JSON」。先塑山、挖河，再修路、整平广场。
3. 地貌、俯瞰、等高线、坡度和通行视图中，拖动橙色节点移动位置。路径选「按节点调宽」后，右侧编号对应图中各点，虚线圆直径表示该点全宽。双击追加节点，继承末点宽度和高度，Shift 单击同步删除。选「统一为首点宽度」会丢弃其他点的宽度，可用 Ctrl+Z 撤销、Ctrl+Y 重做。滚轮缩放，拖空白平移，点百分比复位。立体视图只供检查。
4. 「区域」添加出生点、任务点等区域，用下拉框选择两端并指定连通或隔离。点击检查结果左侧的 × 移除该约束。选中另一种关系会替换同一对端点的旧关系。删除区域同时移除引用它的关系。
5. 「摆件」用于手动摆放、旋转和缩放村屋、遗迹、旗帜、雕像等。大面积森林和碎石用「图层 → 装饰」。自动散布会避开道路、湿地、区域中心和已放置的道具。
6. 用「通行」看最终 WPM，再检查右侧约束。将风铃村拖入雾河可试验错误提示。撤销后应恢复通过。错误时仍能保存 JSON，原生包导出会被阻止。

### 雪线、阴影与装饰负载

「地砖」视图按本机 1.27a 纹理不透明像素的平均颜色显示原始地砖，用来核对 ID。未采样的砖显示为粉色。它省略了光照、水面和装饰。地貌图、立体图和小地图则使用便于阅读的示意色。雪峰采用冬季积雪 `Wsnw`、岩雪 `Nsnr`、融雪草地 `Wsng` 和冬岩 `Wrok`。`Ywmb` 是自带砖边的城市白色大理石。

「阴影」视图显示实际写入 SHD 的格子。默认 `shadows: "contact"` 仅为较大的静态装饰写入接地阴影。按[经典 SHD 文件格式](https://corepunch.github.io/open-realm/games/warcraft-3/file-docs/shd-wpm/)使用 0 和 255 两种值。地形明暗交给引擎光照，原生树木保留自带投影。点「接地阴影」可切换为 `off`。该选项只影响 SHD，不会关闭游戏光照或树木自身阴影。

- 图层参数 `patch: [下限,上限]` 根据噪声值选取斑块，适合草泥变化和残雪。`road.shoulder` 可为路面过渡带另选地砖。散布层的 `cluster` 指定成簇尺度，`slope` 约束坡度，`limit` 控制该层最多布置多少件。道路和水面周围预留落脚空间。
- 全图 `budget` 支持 `total` 总装饰数、`peak` 局部件数、`triangles` 局部三角面上限。自动散布达到上限后跳过候选。超限的手动摆件保留并报错。报告以 128 码为步长，扫描 3072 × 2304 码窗口。根据各变体 MDX 的 PVTX 索引数估算三角面，未计入材质次数、粒子、视锥裁剪或硬件开销，不能从该值推算 FPS。
- 点「转低负载」可保留手工地标、约束和地形，减少自动装饰并关闭静态接地阴影。可撤销。若低负载版移除阻挡物导致隔离泄漏，应补充明确的 `block` 层。
- 5 个额外装饰来自 [Quaternius Ultimate Nature Pack](https://quaternius.com/packs/ultimatenature.html)。工程提供减面后的独立 MDX800 和一张共用 BLP1。来源、授权与重建方法见 [CREDITS.md](../../tools/terrain_studio/assets/CREDITS.md)。工具按实际使用的 ID 输出 `map/war3map.w3d`、`resource/Grove/` 和署名文件。没有引用时省略。合并到其他工程时，先确认自定义 ID 可用，合并物编与导入表，保留目标图原有物编。改变素材集合时宜输出到新目录，以免夹带上次导出的文件。

## 命令行与自动化

```powershell
# 只读检查蓝图和路线，不依赖已有地图文件
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_riverlands.json --verify-only

# 查询石堤的高度、坡度、地砖、水域和所在 32 码格通行性
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_riverlands.json --probe 1024 -768

# 只输出预览，失败时也可用 report.json 排查断路
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_riverlands.json --preview --out build/terrain/riverlands

# 写入独立地形包，并逐文件回读
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_riverlands.json --bake --preview --out build/terrain/riverlands

# 增加独立单人试玩图 TerrainWalk.w3x，自动包含 --bake
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_riverlands.json --sandbox --preview --out build/terrain/riverlands

# 仅关闭静态接地阴影，保持标准版装饰相同
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_riverlands.json --sandbox --no-shadows --out build/terrain/riverlands-noshadow

# 减少装饰，关闭静态接地阴影
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_riverlands.json --sandbox --lite --preview --out build/terrain/riverlands-lite

# 指定 --out 时同时核对已有原生文件与当前蓝图。对照版加上对应的 --lite 或 --no-shadows
python docs/py/spire_terrain_baker.py --blueprint docs/terrain/blueprint_riverlands.json --verify-only --out build/terrain/riverlands

# 正式星庭只读检查及高度预览
python docs/py/spire_terrain_baker.py --verify-only
python docs/py/spire_terrain_baker.py --preview --out build/terrain/court
```

RPG 烘焙要求明确的独立目录，禁止输出到本工程的 `map/`。相同目录的同名产物会被替换。只生成预览时保留上次烘焙的文件，发布前应重新烘焙和校验。单独执行无参数蓝图的 `--bake` 仍会更新正式星庭。请保留这个区别。

| 产物 | 说明 |
| --- | --- |
| `terrain.png` / `perspective.png` | 北朝上的地貌图、斜视三角网格示意图。颜色和摆件为示意，立体图放大高差 |
| `overview.png` | RPG 俯瞰构图示意。林冠、屋顶和投影方便检查疏密、地标及留白，独立于 WPM、SHD 和小地图 |
| `height.png` / `slope.png` / `pathing.png` | 128 码间隔等高线、坡度阈值、逐 32 码格通行图 |
| `report.json` | 高度范围、通行率、装饰数、约束结果、四方向最短路径长度和问题 |
| `map/war3map.*` | W3E 地形、WPM 通行、DOO 装饰、W3R 区域、SHD 阴影 |
| `resource/war3mapMap.blp` | 256 × 256 BLP1 小地图 |
| `Terrain.zip` | `--compact --bake` 的独立地形包，不含检查图 |
| `TerrainWalk-source.zip` | `--sandbox-source` 的单人试玩工程。精简模式把编辑资料放在包根目录，地图文件只放在 `TerrainWalk` 下 |
| `w3i-terrain.ini` | 镜头和地形尺寸片段，合并到目标工程时保留其玩家和场景数据 |
| `TerrainWalk.w3x` | 可选单人测试包，第一处可玩区域生成一个可操控单位并打开全图视野。打包后从 MPQ 回读地形、单位、脚本、尺寸和镜头边界 |

独立测试包使用原生资源、蓝图引用的装饰模型和独立 JASS 入口，不加载星庭的模型、玩法和 Lua。正式接入另一张地图时要同步该图的出生点、镜头、区域逻辑、已有单位和自定义地砖覆盖。原生文件按整张地图导出，不会合并旧 DOO、W3R、W3D 或 WPM。

雾河群岭试玩图固定正午光照，聊天输入 `-snow`、`-forest`、`-ford`、`-home` 可切到雪山、森林、渡口、出生地。命令只移动镜头。可在蓝图 `views` 中配置其他定点。对比时先比较标准版与无 SHD 版，观察同一位置的暗斑，再比较无 SHD 版与低负载版，观察树木密度与卡顿。

## rpg-v1 蓝图约定

世界中心为 (0, 0)，北为 +Y，长度和高度统一用游戏世界坐标。地图半宽为 `cells × 64`。一格地形 128 码，一格通行 32 码。以下最小蓝图可以直接保存为 JSON。

```json
{
  "format":"rpg-v1", "name":"渡口", "seed":42, "radius":32,
  "grid":{"cells":64, "tile_size":128, "tileset":"L", "height":32, "ground_tiles":["Lgrs","Ldrt","Vcbp"], "cliff_tiles":["CLdi"], "max_slope":0.65, "margin":512},
  "layers":[
    {"id":"河", "op":"water", "shape":"path", "points":[[0,-4300],[0,4300]], "width":768, "level":0, "depth":150, "feather":256, "tile":"Ldrt"},
    {"id":"堤", "op":"road", "shape":"path", "points":[[-1408,0],[0,0],[1408,0]], "heights":[32,80,32], "width":480, "feather":320, "tile":"Vcbp"}
  ],
  "props":[{"id":"YOlp","at":[384,192],"scale":1,"angle":0}],
  "regions":[{"id":"west","center":[-1408,0]},{"id":"east","center":[1408,0]}],
  "routes":[["west","east"]], "separate":[]
}
```

- `grid.cells` 为 32 到 256 之间的 32 倍数。当前支持正方形、L 地形组，首个地砖为底色。地砖表最多 16 项，可用 ID 见[原生调色板](../py/spire_terrain_baker.py)。高度按 0.25 码量化，地表限制为 [-2048, 2048)。`seed` 为非负 32 位整数。
- 每层有唯一 `id`。可设 `enabled:false`。默认 `shape:"all"`。椭圆和矩形用 `ellipse/rect`、`center`、全宽全高 `size` 和角度 `angle`。多边形 `polygon` 用 `points`，自动闭合。路径 `path` 用 `points` 加全宽 `width`，`smooth:true` 在控制点间生成平滑曲线。
- 路径在 `width` 和 `widths` 中二选一。后者与 `points` 一一对应，每项为至少 1 码的全宽。相邻点之间线性插值半径，按圆形笔刷扫过的范围取并集。山脊、河流、道路、禁行和散布共用这个形状。较大的圆会覆盖相邻细段，收口处要给两点留出距离。平滑路径只对平面位置做曲线插值。
- 道路的 `verge` 是「单侧路基外扩」，单位为码，默认 0。增大它会扩大高度整平与自动摆件避让范围，保留原有铺砖和路肩范围。只铺砖的道路没有目标高度，设置 `height` 或 `heights` 后才能整平斜坡。跨水使用时也会拓宽实体堤道，须复核岸线和通行。
- 高度与地砖按列表顺序叠加。`raise` 叠加高度，负值下挖。`level` 设绝对高度。`terrace` 以 `step` 将已有山坡塑造成阶地。`paint` 配置地砖或 `blight`。可用 `altitude:[下限,上限]`、`slope:[下限,上限]` 筛选当前地表。`feather` 控制外侧过渡，`jitter` 控制边界扰动，`noise` 控制起伏，`scale` 为噪声尺度，`seed` 为本层种子偏移。
- `water` 以 `level` 和 `depth` 指定水面与水深。L 地形组的编码按 [W3E 水位说明](https://corepunch.github.io/open-realm/games/warcraft-3/file-docs/w3e/)补偿水面偏移。`road` 允许统一 `height`，或给每个控制点指定一个 `heights` 值。留空时只铺路。跨河段要将路面抬至水面上方，形成实体堤道。
- `block` 在地形结束后按形状封锁通行。`scatter` 在最终地表按 `kinds`、`spacing`、`density`、`sizes` 生成装饰，可选 `tiles` 和 `altitude`。散布带有独立种子，图层 ID 参与生成。手动 `props` 优先。高度取所在位置的双线性近似值。
- `reserve` 为「散布留白」。用椭圆、矩形、多边形或路径从全部散布层中留出轮廓保护区。仅限制自动摆件，不修改高程、地砖、手摆或区域。移除带阻挡的自动摆件后，最终 WPM 会随之更新。
- `reserve` 可加 `"liteOnly": true`，仅在低负载版留白。`"compact": true` 是蓝图顶层的精简导出选项，可与 `--lite` 一起使用。体积预算由 `budget.assetsKiB` 和 `budget.zipKiB` 指定。工具按实际文件计算并在超限时停止导出。
- `concept` 为可选的正方形对照镜头。`center` 是世界坐标，`span` 是画面覆盖的水平宽度，`pitch` 是 25 到 90 度俯角。未填写时按全图取景。参考图只在查看时使用，蓝图和资源包均不嵌入图片。
- `assemblies` 按名称保存普通摆件数组。用 `props` 中的 `assembly` 引用，和单件的 `id` 二选一。成员 `at` 为局部坐标，默认共用中心地面，`ground:true` 让该件独立贴地。实例与成员分别支持 `angle`、`scale`、`dz`。成员及单件另有 `scaleZ`，工坊自带模型可用 `blocking:false` 取消该件足迹。原生建筑保留独立放置。见[字段与导出规则](遗迹装饰组合与接地.md#组合如何落到地图上)。
- 双河谷用 `plantings` 记录各散布层已选中的点位和外观。在 Python 中用 `bp["plantings"] = terrain.pin_plantings(bp, compiled)` 保存一次编译结果。局部改城镇时复用点位，仍会检查地表、阻挡与负载。更改种子或该层的密度等散布参数后会重新生成。删除指定层的记录可以解除固定。
- `regions` 中每项有唯一 `id`、`center`，可选 `label`、`size`、`clear`、`color` (RGBA)。默认检查区域中心，纯标记可设 `playable:false`。只检查显式 `routes` 和 `separate` 约束，分岔、回环和孤岛需要分别设计检查点。
- 水域、过陡地格、边界、禁行层和装饰足迹写入 WPM。坡度采用相邻顶点高度差与水平距离的比值。连通检查按 `radius` 向上取整到 32 码格，以方形足迹保守收缩可行区域。隔离检查使用未经收缩的网格，连窄缝也会报告。检查的是四方向可达性，不能保证单位一定经过指定景点，需在沿途加检查点。

## 实机验收

工具用原生高度场塑形，同一水平坐标只有一层可走地面。真立交、可从桥下通过的桥洞、多层室内等场景仍需另配模型和区域切换逻辑。工具不生成原生悬崖模型。装饰阻挡采用估计半径。引擎的真实碰撞、地砖混合、水岸裁切与镜头遮挡需要在 KKWE 内确认。

双河谷从城堡广场分别走到西村、亡灵营地、兽族营地和北侧冰山山口，检查城门净宽、建筑的升级外观与配色、冰山镜头和过河点。雾河群岭从风铃村走到石堤、断崖营地和王座，试走修院支线，验证湖心岛不能直接步行进入。整合进多人图后再用双端验证出生位置、区域触发与寻路一致性。

```powershell
python tools/terrain_studio/test_terrain_studio.py
python docs/py/check_gameplay.py
python docs/py/build_map.py --sync-only
```
