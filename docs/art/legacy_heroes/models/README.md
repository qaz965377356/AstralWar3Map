# 首发英雄模型交接

[同机位对照](Comparison.png) 每行依次为正前斜视、56° 俯视、56° 引导动作，各组左旧右新。基线资源取自 1f551e1，与 [06680b6 的模型散列](../06680b6/baseline.json) 一致。相同机位使用相同焦距和物编缩放，龙翼、挥剑与死亡另留取景空间。图中动作是本体姿态，战场距离 2380 的技能叠层要在后续特效步骤复录。

## 资产与接入

按[首发清单](../../../specs/2026-12-15-老英雄模型与技能特效升级.md)重构四人五套。自绘曲面、纹理、骨架和动作均在 [founders_sculpt.py](../../../py/founders_sculpt.py) 和 [build_founders.py](../../../py/build_founders.py)。旧版仅作身份、配色与剪影参照。脸型、面甲细节、侧背结构、下颌和尾链是本次原创设计，未引入外部角色或 VRM。点击编号查看导出后三视图、步态、接触和回收、施法、死亡与独立头像。

| 形态 | 设计与接入 | 三角面 / 骨 | 本体 KiB | Weapon Ref 父骨 | Attack - 1 在 220 ms 的坐标 |
|---|---|---:|---:|---|---|
| [H001](H001.png) 破军 | 黑甲赤缨、尖肩、双层肩缘、屈膝下劈 | 4930 / 24 | 187.9 | MainSword 护手 | 60.31, −15.58, 77.18 |
| [H004](H004.png) 霍克 | 厚躯干、栅格面甲、前送左盾 | 5218 / 24 | 198.9 | HandL 盾心 | 62.80, 38.55, 82.44 |
| [H005](H005.png) 赤龙骑士 | 铜甲角盔、短翼、右手出刃 | 5746 / 26 | 217.5 | MainSword 护手 | 54.80, −19.38, 76.48 |
| [H006](H006.png) 真龙 | 低头前倾、张口、展翼、长尾配重，保留双足 | 6320 / 28 | 241.7 | Head 口前 | 57.83, 4.02, 73.33 |
| [H007](H007.png) 希尔维娅 | 复核弦、手腕、披风、发梢，未见稳定复现的穿弦，保留原件 | 5008 / 26 | 174.0 | Bow 握把 | 35.02, −5.47, 117.45 |
| [H008](H008.png) 清玄 | 高髻、分片长袍、青金袖、独立五剑扇 | 5310 / 27 | 202.5 | MainSword 护手 | 57.01, −6.12, 90.48 |

[完整挂点](sockets.json) 从 MDX 回读。bind 为父骨与未缩放的绑定坐标，posed 为动作局部时刻经父骨矩阵和 usca 变换的坐标。+X 朝前、+Y 朝左、+Z 朝上。H001、H004 为 1.22，其余 1.15。按单位朝向旋转 XY 后叠加单位位置，Z 只加一次地形和飞行高度。优先直接挂接。地面用 Origin，贴身用 Chest，头顶用 Overhead，左右手用 Hand Left / Hand Right。新模型 Origin 在常规动作中固定，Death、Decay 和 Dissipate 跟随退场。霍克右手和左盾、真龙头心和口部要分开。表中仅列一个攻击变体，切勿将姿态坐标写入判定。

保持 war3map.w3u 的 umdl、uico、ussi、尺寸和战斗参数，以及 war3map.w3a 的施法字段。原路径替换 5 本体、5 独立 CAMS 头像、10 张同源 64×64 BTN/DISBTN，新增 11 张局部 BLP1 并更新 imp.ini。原有共享纹理留存。旧 spire_regalia.cjs 跳过首发角色，跨英雄剑形脚本改为调用新源重建整套。请勿用老批次脚本覆盖地图。游侠源见 [build_kestrel.py](../../../py/build_kestrel.py) 与 [Sylvia.blend](../../kestrel/Sylvia.blend)。

## 特效对时

- 所有形态 udp1 为 285 ms，ucpt 为 220 ms。玩家以 SPELL_EFFECT 为零点，届时动作已走过 220 ms，勿重播。AI 直接施放从零帧起手，不能推迟已有伤害等待接触。Q 共用 Attack - 1 / 2，220 ms 与 285 ms 均保留采样。破军、霍克、双龙的本体接触光在 170–380 ms 内，285 ms 峰值，无额外 Lua 句柄。游侠保留 263 ms 满弓、285 ms 发射、308 ms 回弦。
- 破军、霍克、赤龙双形态和清玄的 W/E/R 依次为 Spell Slam、Spell、Spell Channel。游侠 W/E/R 均为 Spell。D A033 为 Spell，AI 直接 D 在变身分支返回。Ncl1 除 A008/A020/A032/A038 为 150 ms、A049 为 180 ms 外均为 200 ms。Ncl1 不用作命中时间。各技能命中点、持续与连携仍以实际 Lua 回放为准。
- 工坊侧在模拟 A039/A040 时切换模型。Python 调用 SkillReplayClient.record_skill("H005", "q", dragon_start=True) 从已变身状态录制，另加 direct_ai=True 走直接施法。两项默认关闭。该选项仅供 Python 回放，界面可直接看 H005 D。模拟切模未验证客户端原生变身、耗蓝强退、死亡复活和冷却。

## 复建与检查

项目根执行，实测 Python 3.12.10、NumPy 2.5.5、SciPy 1.18.1、Pillow 13.0.0。输出路径是 map 目录。去掉 --output 写回当前地图，--hero 6 只重建真龙。每套可从 1f551e1 取回原本体、头像与图标，新增文件按[资源散列清单](sha256.json)定位。回滚后重新同步 imp.ini。

```sh
review=$(mktemp -d)
git archive 1f551e1 map/resource | tar -xf - -C "$review"
run_model_python() {
  uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy==1.18.1 --with pillow==13.0.0 python "$@"
}
run_model_python docs/py/build_founders.py --output "$review/new"
run_model_python docs/py/preview_founders.py --before "$review/map/resource"
run_model_python tools/vfx_studio/test_vfx_studio.py TestHeroAssetPipeline TestMdxParserAndColors.test_founder_rigs_and_foot_contact TestPhase2SkillChoreographyReplay.test_founder_native_and_ai_handoffs
run_model_python tools/vfx_studio/vfx_audit.py --strict-vfx
run_model_python docs/py/build_map.py --sync-only
run_model_python docs/py/check_resource_imports.py
```

- **离屏**　31 个重建文件逐字节匹配地图。6 套 render_preview 检查图零错误零警告。双侧支撑脚按原生移速和缩放采样，重构模型各测支撑点前后 50 ms。核对 31 组基线的 hits、areas、创建量、峰值、泄漏和警告，均相同。新增 52 组原生预滚和 AI 直放测试覆盖双形态四键及双向 D，八秒末零特效残留。未穷举全角度、攻速和中断下的穿插。
- **工坊**　WebGL2 切换六套本体动作，抽看暗石板、草地、挂点、点选球和 H001 Q、H004 Q、H005 Q/D、H007 WQ、H008 R。D 录制确认切入 WyrmAscendant。浏览器显示帧率不代表客户端性能。
- **资源与地图**　war3-model 4.0.1 回读 249 个 MDX800，511 个 BLP1，导入闭合。全库严格审计仅 H012 原有体积告警。运行 astral_spire_spec.lua 连续 20 次通过。地图同步成功。build_map.py 打包因本机缺 w3x2lni-lua.exe 停止，仓库旧 w3x 未更新。
- **待 Windows KKWE 1.27a**　单机核对头像、点选、步速、盾沿与口部挂接、原生前摇和中断、切房与变身复活。双端比对位置、判定、冷却、掉落与终局。四人同屏压力、完整地图构建、HM3W 与双副本散列留给后续验收。
