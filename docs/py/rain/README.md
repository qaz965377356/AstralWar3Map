# 渡雨使 · 听澜

听澜是《碎渊高塔》的第 17 位可选英雄。她用站位决定交点，用格挡时机决定能否再挥一刀。演示脚本以 0.05 秒推进技能，伤害不依赖渲染帧率。

## 试玩路径

在整备大厅第二排选择听澜。1 级用 Q 清线，2 级解锁 W，4 级解锁 E，6 级解锁 R。先在敌群侧方踏镜，再将 Q 的准星指向同一目标。接着放 R，听到珠响后按 W，伞反发生时再按一次 Q。

| 键位 | 技能 | 使用要点 |
| --- | --- | --- |
| Q | 剪雨 | 水刃在 0.15 至 0.35 秒分五步扫过 640 码。每道刃对每名敌人只结算一次。 |
| W | 回澜伞 | 开伞 0.55 秒，首次有效受击先减伤 85%，再扣护盾。格挡或接雨使水浪增伤 65%，并刷新 Q。未成功仍有基础水浪。 |
| E | 踏镜 | 最远突进 440 码，在起点留影 4 秒。倒影跟随下次 Q 的准星出刃，伤害为本体的 65%。不要求先击中才能留影。 |
| R | 天河开阙 | 施法距离 675，范围半径 400。在 0.25、0.90 和 2.25 秒分别结算 18%、22% 和 60%。 |
| 被动 | 集露 | 三次有效施法命中后获得最大生命 6% 的护盾，持续 3 秒，E 冷却缩短 1 秒。一次施法最多积一层。 |

金珠在 R 后的 1.05 秒亮起，1.60 秒落下。W 的实际施法事件处于这个左闭右开的窗口时，可接雨并追加全招基础伤害的 35%。初潮可刷新开阙前已经在冷却的 W。提前开伞不能接雨。W 即使没有受到伤害也能接珠。

「并流」将倒影倍率提高到 100%。「龙门」将成功接雨的追加倍率提高到 60%。接雨和格挡同帧只结算一次伞反。

## 设计参考

按作者主页和视频发布者核对了[波刚技能制作](https://space.bilibili.com/70475335)的公开作品。观察对象是静音画面。下表中的时间属于作者的原片。复核时先顺着一次动作看完，再分段看轮廓、落点与残留。地图使用本项目的模型和声音，不包含参考视频、原片音轨或作者的模型文件。

| 原片 | 观察到的处理 | 听澜中的做法 |
| --- | --- | --- |
| [昔涟 · 光柱爆炸](https://www.bilibili.com/video/BV142S7zBEFk/?t=2) 2.4–3.1 秒 | 空中亮纹让位给地面小亮点，短闪后能看见深色碎片 | 月门从 1.75 秒开始退光，水纹向内收，落点在 2.25 秒接管画面。短闪局限在池心。 |
| [昔涟爆炸](https://www.bilibili.com/video/BV11rSVzxEpw/?t=4) 4.5–6.2 秒 | 低处细线先聚拢，冷色水浪围住暖色高光 | 接雨版取金鲤与青潮，普通版保留翻出门口的立体水瀑。两条分支使用相同的伤害时钟。 |
| [绯雪全技能展示](https://www.bilibili.com/video/BV12Nbh63EfT/?t=23) 23–25.8 秒 | 双弧扫过后，交叉冰棱还能指认命中位置 | 两刃确实命中同一目标才触发交叉水痕，约 0.7 秒内退去。 |
| [巨剑术](https://www.bilibili.com/video/BV1je6FBhEiU/?t=7) 7.3–9.5 秒 | 明亮的剑弧离开后，深色地痕指示去向 | 水滴正面与背面分色，碎浪后方保留短暂深色水纹。 |
| [龙卷风](https://www.bilibili.com/video/BV1vA2jzMEFh/?t=1) 1.9–4.2 秒 | 细线、内旋与断续外圈依次出现，消散也有先后 | 护面合拢、长短刃错位弹开、外侧双弧晚退，始终给施法者留出空间。 |
| [草帽红发全技能演示](https://www.bilibili.com/video/BV1ReH96NEfR/?t=2) 1.8–3.8 秒 | 亮刃、暗面和尾迹有不同方向和寿命 | 朱色本体与青色倒影在各自的飞行前沿带出收尖的尾迹。 |
| [剑类](https://www.bilibili.com/video/BV1a1421q7tq/?t=1) 1.1–2.6 秒 | 重叠斩击间保留暗面和停顿 | 合刃短闪后在地上读交点。成群敌人处于同一小片区域时共享视觉冲击，命中独立结算。 |

补看了[月神](https://www.bilibili.com/video/BV1p1SVzXE6p/)和[冰之女皇安娜丝塔](https://www.bilibili.com/video/BV1brmUzxEv2/)的模型动作，以及[极鬼剑术](https://www.bilibili.com/video/BV15Vz1BUEFw/)、[地爆天星天堕](https://www.bilibili.com/video/BV1HpUfzGEnj/)和[新宿决战](https://www.bilibili.com/video/BV1VxU8zmEon/)的范围、蓄势及多人画面。

## 资产与实现

- 工程提供的母版位于 `assets/heroes/SpireHero_CrystalArcher.mdx`。实际骨架带伞。使用项目内已有母版开发，仅能确认本地来源，公开分发前请核实母版许可。
- `motion.py` 求解手掌坐标、肩肘旋转和伞面扫掠避让。`hero.cjs` 建立十六片伞面和伞骨，主模型 11 段动作，另有带相机的肖像模型。待机半收伞，格挡时撑满。选人肖像保持完全打开。
- `pigment.py` 与 `scales.py` 生成角色、伞面和鱼鳞贴图。`commands.png` 是依据本项目角色和技能画面生成的原创技能图集，`commands.py` 将六个分格编译为正常及禁用两套 BLP1。
- `fold.cjs`、`imprint.cjs`、`parry.cjs` 负责小技能。`gate.cjs`、`carp.cjs`、`flood.cjs`、`torrent.cjs`、`pressure.cjs`、`surge.cjs` 分别负责月门、鱼群、池面、水瀑、收束与冲击、水花及金珠。鱼身按样条弧长回溯摆尾，坡度只传给贴地层。
- `foley/` 中的三个母带来自为听澜生成的无音乐动作拟音。`audio.py` 切分和混合为 15 个单声道技能声音，脚本只在真实命中和相应阶段触发。
- `scripts/modules/spire_tinglan.lua` 负责判定及状态，`spire_vfx_director.lua` 接收阶段事件。`spire_fang_aim.lua` 在本地复用已分配的第二条预瞄线，正式施法重新从同步事件计算，预瞄从不写回战斗状态。
- 单位 `H020` 对应 `A110` 到 `A114`。施法前摇 0.035 秒，普攻伤害点 0.235 秒。前 16 位英雄的战绩位置保留，听澜使用最后两位。伙伴会避开危险落点并留 W 接雨。

## 重建与复查

**只做特效**时，在工程根目录运行 `python docs/py/rain/rebuild.py --effects-only --verify`。它直接读取版本库中的 `map/resource/rain/models/Tinglan.mdx` 烘焙倒影，校验 20 个特效、3 张鱼鳞贴图和 15 条音效。去掉 `--verify` 也只更新这 38 项中的差异文件，角色、头像、图标和物编保持原样。需要项目的 Python 和 Node 依赖及现有笔触材质。

**重做角色**时，另需本机 `assets/heroes/SpireHero_CrystalArcher.mdx` 和配套原图。素材库由本地管理，普通检出不包含它。完整核验用 `python docs/py/rain/rebuild.py --verify`，覆盖 57 项游戏资产和两张物编表。地图打包直接使用已提交的成品。

标题字体使用工程的 [Noto Serif SC 字体源](https://github.com/google/fonts/tree/main/ofl/notoserifsc)及原有字重，字形表增补后由 `docs/py/build_spire_type.py` 生成。字体许可在 `map/resource/ui/OFL.txt`。

```powershell
python docs/py/rain/rebuild.py --effects-only --verify
lua tests/spire_tinglan_spec.lua
python tools/damage_calc/cli.py verify
python tools/damage_calc/cli.py compare --floor 10 --target boss
python tools/vfx_studio/vfx_audit.py --strict-vfx --json
python docs/py/check_gameplay.py
```

去掉 `--verify` 会用暂存目录重建并写回差异文件。完成改动后使用 `python docs/py/build_map.py` 执行检查、同步和封包。只想复看技能时，可以在战斗工坊中选择 H020 的 Q、W、E、R、EQ、WA、RW 和 EQRWQ。WA 以一次模拟受击验证减伤与反击，空场时不会模拟来袭。

## 客户端待验

1. 在 Windows KKWE 1.27a 检查选人、指令卡灰态、头像说话、普攻出手和转向。确认八向待机时的头肩可见，移动时没有飘伞。
2. 在平地、斜坡、靠墙处尝试 E，再向斜后方 Q。在普通挥空、单次命中和双命中时分别核对声音与水痕。
3. 在首领起手时用 W，核对减伤与刷新。试 R 不接、提前按、听珠接、超时再按。观察实际客户端按键到施法事件的延迟。
4. 双端局同时选听澜，在不同位置接雨，交叉检查两边的血量、技能冷却、护盾及残影清理。转房、阵亡和转职时检查提示及延迟命中。
5. 四人同屏叠放终极技能时记录帧时间和音效并发。静态面数与离线渲染无法替代客户端测量。
