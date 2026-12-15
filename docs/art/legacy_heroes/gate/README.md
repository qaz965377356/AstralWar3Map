# 首发英雄地图候选包验收

本次对照固定 A 为 1f551e1，B 为 f5a7971。两包均用 macOS arm64、StormLib 9.30 重建，已回读，**尚未在 Windows KKWE 1.27a 载入**。标准构建的测试和同步已通过，本机缺少 w3x2lni-lua.exe，未完成 Windows 后端打包。保留原 build_map.py 与正式发布流程。

| 版本 | 字节 | SHA-256 |
| --- | ---: | --- |
| A · build/AstralSpire-before.w3x（本地输出） | 31,581,724 | `7f09f604d49442a5b468b5ed8ea8ba15bb79045152f48f14d4706ba5854d10ad` |
| B · [AstralSpire.w3x](../../../../AstralSpire.w3x) 与本地 map.w3x | 32,949,129 | `9dd728a117f998195a87b312b2020530f307919400f96fc15d3384e454a68591` |

A → B 增加 1,367,405 字节（4.33%）。逐项回读后，821 项字节相同，新增 48，替换 24，无删除。差异为 [31 份人物资源](../models/sha256.json)、[37 份技能资源](../vfx/sha256.json)、3 份 Lua 和 war3map.imp。两包物编、地形、JASS 一致。业务差异仅涉及 spire_skills、spire_world 与 spire_vfx_director，检查了结算状态透传和有序目标遍历，未新增本地玩家分支或随机调用。无角色属性、技能配置或判定时钟改动。

## 构建与回读

仓库原包来自 ddc6466（30,131,465 字节），早于游侠重制，不能直接充当 A。专用[复现脚本](../../../py/pack_founder_candidate.py)按 Git 快照读取输入，工作区改动不会进入候选包。固定旧包 SHA-256，保留 HM3W、未变化的编译项与 64 KiB 扇区。核对自 ddc6466 起的物编源差异，仅将 A043–A045 的 aub1、H007 的 ua1m 和 ulpz 同步至两包。拒绝其他物编改动。重新生成导入表、全部资源和 Lua，写入 MPQ v1 后逐文件回读。B 共 893 项，其中 873 条导入含 800 条资源、72 个镜像和入口。小地图单独打包。已核对字体、许可、音乐及六形态的 umdl、uico、usca、ucpt、udp1。B 重复生成与双副本均逐字节一致。

在完整 Git 历史的仓库根运行。使用 Python 3.12.10、Lua 5.3.6、Pillow 13.0.0、NumPy 2.5.5、SciPy 1.18.1。以下路径适用于本次 macOS 构建，其他平台需调整动态库路径。压缩库和平台不同可能导致包散列变化。

```sh
python3 docs/py/build_map.py                 # 本机在同步后报告未找到 w3x2lni
python3 docs/py/build_map.py --sync-only
python3 docs/py/check_resource_imports.py
python3 tools/vfx_studio/vfx_audit.py --strict-vfx
python3 tools/damage_calc/cli.py verify
python3 tools/damage_calc/cli.py compare --floor 10 --target boss
for i in $(seq 1 20); do lua tests/astral_spire_spec.lua >/dev/null || exit 1; done

d=$(mktemp -d)
curl -fsSL https://codeload.github.com/ladislav-zezula/StormLib/tar.gz/refs/tags/v9.30 -o "$d/storm.tgz"
echo "a709a6b034d206404f5297d85e474371203ff5483639955195d99b737bbf7dfe  $d/storm.tgz" | shasum -a 256 -c - || exit 1
tar -xzf "$d/storm.tgz" -C "$d"
uvx --from 'cmake<4' cmake -S "$d/StormLib-9.30" -B "$d/storm" -DBUILD_SHARED_LIBS=ON -DCMAKE_BUILD_TYPE=Release
uvx --from 'cmake<4' cmake --build "$d/storm" -j6
lib="$d/storm/storm.framework/storm"
python3 docs/py/pack_founder_candidate.py "$lib" "$d/A.w3x" --before
python3 docs/py/pack_founder_candidate.py "$lib" "$d/B.w3x"
shasum -a 256 "$d/"*.w3x
cmp "$d/B.w3x" AstralSpire.w3x
```

## 回归与画面

- 门禁通过 101 个 Lua 文件、28 套 Lua 测试，地形 41、UI 25、特效 61、伤害 14。伤害 123/123，maxDiff=0.0，10F 首领横评 11 人。稳定性 20/20。war3-model 解析 285 个 MDX800，512 个 BLP1 文件头通过，导入闭合。36 个新特效均有 AddAlpha 4，全库无模式 3。严格审计 0 错，H012 既有 HERO_SIZE_BUDGET 警告 1 条。
- 离屏重建六套动作及头像，[挂点表](../models/sockets.json)逐字节一致。施法点 220 ms，攻击点 285 ms。玩家原生预滚和 AI 从零起手的 [156 组结果](../vfx/casts.json)在两版完全相同，含双向 D、群靶、斜后单靶与空放。35 组八秒回放命中、区域、警告及泄漏一致，清理后无泄漏。首发 27 组创建 319 → 285，50 ms 采样峰值 18 → 17。句柄数量不能推算 FPS。36 张特效检查图 0 错 0 警。
- WebGL2 工坊在战场 2380、斜坡四靶、暗石板和亮草地抽查破军 Q/W、霍克 Q/R、赤龙 Q/D、游侠 EA/WQ、清玄 R。D 切至 WyrmAscendant。真龙起手的 Q/W 由离屏回放覆盖。工坊模拟挂点高度，窄而高的窗口可能裁掉施法者，复核使用 1540×880 视口。

以下为 **Lua 离屏战场机位**，上排升级前，下排升级后。取配置视距 2380、俯角 56°、视场 34°、坡地群靶、选点 (220, 0)。沿用同一套录制器，分别载入各版资源和运行脚本。每图四列按秒数读。另见[本体对照](../models/Comparison.png)和[仅换特效的对照](../vfx/README.md)。

| 画面 | 观察 |
| --- | --- |
| [破军 Q](H001-q.png) | 首拍短斩指向前方，后续两道刃光与命中点可分辨。 |
| [霍克 Q](H004-q.png) | 蓝色边界与金色盾弧分开，目标亮点在退光时仍可见。 |
| [赤龙 D](H005-d.png) | 0.15–0.35 秒展开翼光，原金环遮住的龙身可见。 |
| [真龙 Q](H006-q.png) | 火束与锥形边线分开，0.45 秒可读到四个命中点。图内 H005 是注册号。 |
| [希尔维娅 WQ](../vfx/H007-wq.png) | 霜环淡出后仍保留贯穿方向。本体未换，本轮重录与该图逐字节一致。 |
| [清玄 R](H008-r.png) | 首帧已标落点，后段保留中轴巨剑。 |

```sh
d=$(mktemp -d)
mkdir "$d/old"
git archive 1f551e1 scripts map/resource map/map map/table configs docs/py | tar -xf - -C "$d/old"
git archive f5a7971 tools | tar -xf - -C "$d/old"
script="$PWD/docs/py/preview_founder_vfx.py"
(cd "$d/old" && python3 "$script" "$d/A" && python3 "$script" "$d/A" --matrix)
python3 "$script" "$d/B" --before "$d/A"
python3 "$script" "$d/B" --before "$d/A" --matrix
python3 docs/py/preview_founders.py --before "$d/old/map/resource" --out "$d/models"
cmp "$d/models/sockets.json" docs/art/legacy_heroes/models/sockets.json
python3 tools/vfx_studio/render_preview.py --dir founders/vfx --cell 192 --out "$d/sheets"
python3 tools/vfx_studio/server.py --host 127.0.0.1 --port 18742
```

## 尚未实测的 Windows KKWE 1.27a 项目

1. 在 Windows 用标准后端另行构建并检查包内导入，记录哈希。加载两版，核对头像、选取、脚速、坡面和不同朝向下左盾与龙口 Weapon 跟随、原生冷却、变身打断及耗蓝回变。死亡、复活、切房和重开后检查残留与局外继承。
2. 双端比对单位位置、伤害、冷却、掉落、存档、波次和终局，确认多人拒绝 -meta_win 与 -meta_reset。
3. 按[验收方案](../../../specs/2026-12-15-老英雄模型与技能特效升级.md)在同机位补录客户端 A/B，单人及四人各交替三轮 60 秒，记录平均 FPS、P95 帧时间、同屏预警遮挡与清场。尚无客户端截图或帧耗结论。
