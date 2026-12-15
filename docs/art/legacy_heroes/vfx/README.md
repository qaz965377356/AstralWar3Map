# 首发五人技能特效复核

图中上排为 312f5fb，下排为本次接入版。两排都使用第二步重构后的英雄，分别录制真实 Lua。固定战场机位、坡地群靶、选点 (220, 0)，关闭标注。横向按时间读，帧下数字是秒数与同时存活的特效数。H006 图内的 H005 指英雄注册号，开场已变身。

| 英雄与对照图 | 重点帧与保留项 | 同屏峰值，依次为 Q、W、E、R |
| --- | --- | --- |
| 破军 [断岳](H001-q.png) · [破阵](H001-w.png) | 首拍短切，0.16 秒续前劈。W 沿起点方向出势，执行拉近时才内收。E 低级仅贴身血甲。R 双切缩短尾迹，保留 0、0.27、0.54 秒三拍。浴血有实际回血才给暖光。 | 10 / 6 / 13 / 11 → 10 / 6 / 10 / 11 |
| 霍克 [盾击](H004-q.png) · [号令](H004-r.png) | 左盾 Weapon 出光，金色盾沿与蓝色边界共用句柄。W 标出至多三位实际受疗队友，E 裂纹跟随至多三位存活目标。连携眩晕仅标记非首领。R 三次阵纹固定半径，亮度依次下降。 | 10 / 4 / 6 / 14 → 10 / 2 / 4 / 10 |
| 赤龙骑士 [炎刃](H005-q.png) · [变身](H005-d.png) | 人形 Q 保留选中目标周围 330 码判定，接触亮点靠近中心。W 环身突刺，焰心回蓝用蓝色内收。E 鳞盾贴身，R 主爆后六颗低焰陨石。D 进入龙形才展翼。 | 14 / 11 / 4 / 17 → 14 / 10 / 2 / 14 |
| 真龙 [龙息](H006-q.png) · [陨石](H006-w.png) | 口前 Weapon 短闪。按 [挂点表](../models/sockets.json) 的 220 ms 姿态与 1.15 倍缩放取喷口约 X 66.5、Z 84.3，双攻击共用中轴。边线由施法者起算，半宽 55 → 335，长度 750，沿坡面俯仰。W 三颗陨石，焰心在交点标出增伤。 | 14 / 15 / 4 / 17 → 11 / 12 / 2 / 14 |
| 希尔维娅 [碎霜](H007-wq.png) · [星陨](H007-r.png) | 保留即时走廊、推进箭锋、0.12 秒普通选点爆发和 E 实际普攻击中后贯穿。霜印在碎霜前收尾，连携只播一次交点。R 首拍金纹，五轮箭影沿用原结算。 | 3 / 15 / 16 / 7 → 3 / 15 / 15 / 4 |
| 清玄 [剑雷火](H008-w.png) · [万剑](H008-r.png) | 普通剑雨与巨剑分纹，巨剑保留原剑尖和低浪。W 用短尾迹区分雷火，觉醒双剑共用移动句柄。E 青、金两层按血量连续变化。R 即时亮出落点，保留四轮及 1.02 秒中轴巨剑。 | 8 / 18 / 3 / 18 → 8 / 16 / 2 / 17 |

## 核对结果

- [源文件](../../../py/build_founder_vfx.py)可隔离重建 36 个 MDX800 与一张独立透明通道的 BLP1，合计 1,592,138 字节，与地图逐字节相同。[散列](sha256.json)按文件名记录。新增模型使用 Blend 暗衬和 AddAlpha 亮边，无新增粒子发射器。原共享资源留存。保持物编、伤害、目标、资源消耗和施法时钟。仅从结算分支向表现层传递状态。
- **离屏与 Lua**　36 份模型检查图零错误零警告。war3-model 回读新增模型通过。全库 285 个 MDX800，512 个 BLP1，严格审计仅 H012 原有体积告警。[35 组记录](runs.json)覆盖原 31 组及龙形四键，命中、区域、警告与泄漏均与 312f5fb 相同。每组 8 秒，50 ms 采样。27 组首发场景含 D、EA、WQ，累计创建 319 → 285，最高采样峰值 18 → 17，逐组均未增加。EA 峰值 16 → 15，WQ 18 → 15。末帧允许元素状态标记，清理后零泄漏。句柄数不衡量帧耗。
- **逐帧回归**　[156 组散列](casts.json)覆盖玩家原生时序与 AI 直放、正向群靶、斜后方单靶、空放、双形态四键和双向 D。每组动画、逐命中事件、施法区域及所有单位帧（位置、血量、动作等）与 312f5fb 相同。额外 Lua 用例见 [组合测试](../../../../tests/spire_hero_combo_spec.lua)。
- **WebGL2 工坊**　抽查暗石板、亮草地、原材质及模拟 AddAlpha 开关，斜坡群靶检查破军 Q、霍克 Q/R、赤龙 D/R、游侠 WQ/EA、清玄 W/R。真龙起始 Q/W 由 Python 离屏录制。沙盒对挂点高度作近似处理，不能验证客户端真实 Weapon 跟随。
- **地图同步**　101 个 Lua 文件、28 套 Lua 测试、地形 41、UI 25、特效 61、伤害 14 全过。伤害验算 123 项最大差值为 0。astral_spire_spec.lua 连续 20 次通过。同步 72 个 Lua 镜像、800 条导入，引用闭合。
- **留给 Windows KKWE 1.27a**　未更新 w3x。检查真实盾沿与口部挂点、不同坡度和朝向、变身及耗蓝回变、打断与死亡、切房清场、双端同步和四人同屏预警可读性及帧时间。沿用[验收方案](../../../specs/2026-12-15-老英雄模型与技能特效升级.md)的同机交替测量。工坊和离屏均未验证客户端性能。

## 复现

在仓库根用 Python 3.12、Pillow 13.0.0、NumPy 2.5.5、SciPy 1.18.1 和本地 Lua 运行。去掉生成器的 --output 参数可写回地图。旧版导出到临时目录，避免切换分支。比较脚本从各自工作目录加载工坊和脚本。

```sh
review=$(mktemp -d)
mkdir "$review/old"
git archive 312f5fb scripts map/resource map/map map/table configs docs/py tools/vfx_studio tools/ui_studio/json_codec.lua | tar -xf - -C "$review/old"
python3 docs/py/build_founder_vfx.py --output "$review/models"
diff -qr "$review/models" map/resource/founders/vfx
script="$PWD/docs/py/preview_founder_vfx.py"
(cd "$review/old" && python3 "$script" "$review/A" && python3 "$script" "$review/A" --matrix)
python3 "$script" "$review/B" --before "$review/A"
python3 "$script" "$review/B" --before "$review/A" --matrix
python3 tools/vfx_studio/render_preview.py --dir founders/vfx --cell 192 --out "$review/sheets"
python3 tools/vfx_studio/vfx_audit.py --strict-vfx
python3 tools/damage_calc/cli.py verify
python3 tools/damage_calc/cli.py compare --floor 10 --target boss
python3 docs/py/check_gameplay.py
python3 docs/py/build_map.py --sync-only
python3 docs/py/check_resource_imports.py
```
