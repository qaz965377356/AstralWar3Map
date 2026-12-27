# 资产检查与技能试装

在仓库根目录执行以下命令，默认地址为 `http://127.0.0.1:8776/`。

```powershell
python tools/vfx_studio/server.py --open
```

## 新角色和技能的分层检查

在仓库根目录运行 [art_review.py](art_review.py)，可在 `--out` 前加 `--root 资源根目录` 读取隔离成品。使用不同输出目录保留各版的 review.png 和 review.json。Lua 逻辑仍来自当前仓库。

- [脸型和动作](../../docs/角色独立建模与动作工作流.md#脸型偏差排查)　先用 `python tools/vfx_studio/art_review.py --out build/review/actor hero swordimmortal/models/SwordImmortal.mdx --clip Spell` 查 geosets 中的贴图和高度，再选脸部编号、截面和相机。peaks 是片内局部旋转峰值，不能判断美丑或自然度。
- [技能拆层](../../docs/特效与模型制作规范.md#用同一次回放拆层)　运行 `python tools/vfx_studio/art_review.py --out build/review/cast fx H007:q`，按 models 列表追加一个或多个 `--solo`。保留同一套时间点，比较底色、发光、粒子、丝带及完整合成。

## 如何判断战斗中的可读性

在「技能回放 / 试装」里点「战场 2380」，按当前地图的 `arena_main.cameraDistance` 固定距离。近看模式按施法区域自动取景，可用于检查几何。战场模式的俯角 56° 和垂直视场 34° 为近似值。切换暗石板、亮草地和斜坡，关闭标注后再检查箭锋、暗底和落点。客户端光照、环境雾、地形细节与其他单位的遮挡仍需实机核对。

WebGL 与离屏渲染均读取 BLP1 自带的缩小贴图、独立 UV 寻址标记和动画片段内的关键帧。离屏版按三角形估算纹理采样层级，技能分镜加入坡面深度测试。WebGL 的短促粒子按跨帧经过的发射键触发。缺失资源仍显示占位纹理。A/B 只临时替换混合模式 3，素材全为 4 时两侧应一致。

```sh
python3 tools/vfx_studio/render_preview.py --skill H007:ea --dummy pack --terrain slope --arena-camera --ground court --out /tmp/ranger
```

[游侠回放的模拟范围与验收](../../docs/art/kestrel/Design.md)包含原生主箭与脚本副伤的区别。

## 找模型

- **本图**读取 `map/resource/`，**工作区**读取仓库根目录的 `assets/`。外部研究库使用本机默认目录，也可用 `--d7rsc-dir <Extracted>` 指定。把原生贴图的解包目录传给 `--mpq-dir` 可以核对引擎依赖。
- 首次进入会一起显示本图、工作区、外部精选。打开「完整库 · 全部 MDX」后，同一搜索框可查 `wind_crease`、`wind_lance` 或原始路径。CVFX 是不同容器，仅显示索引。没有外部库时本图和工作区仍可独立浏览。
- 「工作区」和「外部库」各有英雄、Boss / 单位、特效与道具子分类。切到「全部」可以跨类别搜索。输入多个词时须全部匹配。高级筛选可限制动作名、贴图引用、材质、三角面与粒子发射器上限，输入 0 也生效。用途根据文件名推测。
- 工作区原名索引来自模型主体分块匹配，匹配时排除了 MODL 和 TEXS。只有当前文件 SHA-256 等于 `vault_aliases.csv` 记录时才显示对应历史名称。原始路径、当前路径和完整哈希可从右侧复制。
- 外部模型只在选中时体检。「待检查」代表尚无本次审计结果。贴图详情区分本地、已挂载的原生 MPQ、待核原生或外部依赖、引擎替换、文件缺失、格式不支持和损坏。检查调色板兼容性时可搜 `T14-B`，选 Spell Two，暂停在 466 ms，核对蓝色圆阵。

## 用真实回放比较搭配

1. 进入「技能回放 / 试装」，左侧可以直接选择游侠 Q、E、E → 普攻、W → Q 样例。也可以从资产检查页点「在技能中试装」，再选本体和特效。素材选择器最多列出前 180 项，可输入原名缩小范围。
2. 右侧指定替换轨道或「追加独立特效」，再选择本体动作和挂点。时间以录制起点为零，按 Lua 帧采样。多次触发同一轨道时，起止时间调整首次出现的位置和时长，后续触发保留相对间隔。挂点读取当前动画的 ATCH 骨骼位置。
3. A 和 B 复用同一份 Lua 战斗结果，保留相机、地形、进度和播放状态。切换试装不会重算伤害。工具栏的 DX9 / AddAlpha 按钮单独比较材质。切换地形、靶子或重新选点才会请求新的录制。
4. 点击底部时间标记可暂停到动作、材质起亮、锁定和命中时刻。材质起亮按 GEOA / MTLS 透明度阈值每 10 ms 采样，纯粒子显示触发时刻。金色虚线标出锁定区，蓝线显示回放中可还原的判定区，红圈标记实际受击位置。游侠 Q 的穿透走廊和落点圆、鸦翎的回切、弥萝的十字、爪击扇形均从 Lua 读数。左上角可隐藏标注观察原画面。
5. 展开「原作依据 · 本图改编 · 实机待验」查看各招式的动作出处、改动和待验项。今汐、叶瞬光和杀生丸的链接来自第二版设计稿，工坊只展示本地文本。鸦翎和弥萝标明原创技能及试装母版。修改后的草稿在当前页按英雄和技能分别保留。「保存搭配」写入当前浏览器，重新打开时优先显示保存过的文字。
6. 「载入搭配」可恢复目标、地形、机位、时间和试装参数，也可导入解压后的 `fitting.json`。素材缺失或指纹变化时，原版回放仍可使用。

## 导出边界

下载的 ZIP 包含 `fitting.json`，记录模型路径、来源、内容与依赖哈希、动作、时序、命中和改编说明。逐风游侠、鸦翎、弥萝和杀生丸可以导出本图已适配的本体、头像、核心特效及隔离生成的 `table/imp.ini`。解压后可用 `python tools/vfx_studio/server.py --resource-dir <解压目录>/resource` 检查模型。

工作区母版、外部库及原生资源只记录引用。修改许可备注不会自动把这些文件写入 ZIP。工具复用了 HeroPipeline 的导入表生成步骤，尚未自动执行任意母版的减面、重定向和头像制作。正式地图仍走项目模型制作和打包流程。WebGL 结果不能代替 KKWE 实机测试。

## 施法前后对照

翻新前、后在仓库根目录各运行一次 [replay_check.py](replay_check.py)。脚本直接调用工坊的 Lua 回放和场地演练，无需启动 HTTP 服务。JSON 记录事件和资源指纹。请另外保留原版资源或录像，以便同机位比较画面。

```sh
# 改前。省略 --skill 时覆盖工坊提供的全部英雄、连招、赤龙变身和场地演练
python tools/vfx_studio/replay_check.py --out build/review/before.json

# 改后。仅改画面时，加 --lock-cues 要求声音和角色动作事件也保持一致
python tools/vfx_studio/replay_check.py --baseline build/review/before.json --lock-cues --out build/review/after.json

# 局部复查。第二次自动沿用首轮选招、靶位、地形和假人设置
python tools/vfx_studio/replay_check.py --skill H009:r,H020:rw,H005:r-d,ARENA:stars --target 396,90 --terrain slope --dummy pack --out build/review/focus.json
python tools/vfx_studio/replay_check.py --baseline build/review/focus.json
```

- 默认英雄靶位为 `396,90`，地形 `slope`，假人 `pack`。赤龙的 `-d` 表示开场即龙形。场地演练有独立脚本，目标和走位由场景控制。驻守演练加速了场地时钟。
- `FAIL` 标出场景增减、目标、伤害事件或范围差异。施法失败、Lua 或审计错误、记录断帧、句柄未回收也会返回非零。命中按顺序比较，包括时刻、目标和数值。有意调整玩法时，核对预期差异并补玩法测试。修改靶位或阵容后重录对应基准。
- `REVIEW` 指出模型及所引贴图、相机、帧记录、特效数量、声音或动作的变化。只改视觉时重点复看这些招式。加 `--lock-cues` 后，声音触发、本地 WAV 和动作事件差异也会失败。引擎内置资源仅记录路径。警告按 `WARN` 提示复查。
- Lua 采样、实际显示帧率和伤害计时各有用途。记录相同仍需在[战斗镜头](../../docs/特效与模型制作规范.md#astral-的战斗镜头验收)连续看完整施法。离线演练无法测量联机同步、客户端混音或多人帧耗。

## 定向回归

```powershell
python tools/vfx_studio/test_vfx_studio.py -k AssetWorkshop -k d7rsc -k http_server
```
