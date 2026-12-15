# 逐风游侠 · 希尔维娅 H007

[模型与头像](Sylvia.png) · [动作接触帧](Motion.png) · [贯穿普攻分镜](Pierce.png) · [可编辑场景](Sylvia.blend)

## 实战机制

E「逐风步」起手向选点附近至多三名敌人发射分裂箭，攻速和移速提高 4.5 秒。E 等级 1、3、5 分别装填 4、5、6 发。加速结束仍可用完余箭，重新施放补满，死亡、切房和换英雄清空。专属栏显示余箭和加速时间。

普通攻击实际造成至少 1 点主目标伤害时消耗一发。以命中时射手和主目标的连线为准，向前 1000 码，半宽 68 码。主目标的普攻倍率提高 20%。射线上的其他敌人各吃一次 75% 物理派生伤害，包含主目标前方和后方的敌人。沿用这次暴击结果，各自计算普通怪或精英倍率、抗性和护盾。按投影距离、句柄 ID 依次结算。技能、派生伤害和第三击齐射不消耗余箭。

Q 保持即时走廊和选点爆发，箭锋沿走廊推进。W 保持霜印与 W → Q 碎霜。R 在施法时结算一次，五轮金色箭影表现余波。原生主箭由引擎飞行，贯穿在主箭命中后即时判定，后续箭迹仅作表现。

## 角色和资源

[三视图](Turnaround.png) 与 [面部纹理原稿](Face.png) 由本次原创设定生成。长弓、弓弦、箭筒和披风动作由建模脚本设计。角色按躯干、四肢、面部和发束的独立截面构造，使用 26 根骨骼、5008 个三角面。左右手按双节逆向运动学求解，弓随左手，右手在 285 ms 松弦，技能前摇 220 ms。独立头像有 2822 个三角面。沿用原模型、头像与图标路径，物编只更新 H007 的射弹和发射高度，以及游侠技能说明。

| 资源 | 用途 |
| --- | --- |
| KestrelFlight | 原生普攻箭，箭头位于模型原点 |
| KestrelPierce、KestrelHit | Q 与强化普攻的推进箭锋、命中火花 |
| KestrelDraw | E 起手向内收束的风羽 |
| KestrelRime、KestrelSunfall | W 冰箭与 R 金箭 |

## 重建与复核

在仓库根目录用 Python 3.12、Pillow、NumPy、SciPy 和 Lua。脚本复用项目的 Surface、Crown、HeroPipeline 及已导入的 CrownAurora 和 CrownStar 贴图。角色生成器可加 `--blender <Blender 3.4.1 可执行文件>` 同步导出可编辑母版。仅试做模型时可加 `--output <临时目录>`。

```sh
python3 docs/py/build_kestrel.py
python3 docs/py/kestrel_fx.py
python3 docs/py/kestrel_objects.py
python3 docs/py/preview_kestrel.py
python3 tools/vfx_studio/render_preview.py --skill H007:ea --terrain slope --dummy pack --cell 384 --arena-camera --ground court --out /tmp/kestrel
lua tests/spire_ranger_spec.lua
python3 tools/vfx_studio/test_vfx_studio.py -k Kestrel
python3 docs/py/build_map.py --sync-only
python3 docs/py/check_resource_imports.py
```

工坊「E → 普攻」以三级 E 模拟一次普通攻击，读取物编出手点、速度、发射高度和抛物线参数。靶子受击高度暂取 58，主箭飞行时间按水平距离估计。工坊不模拟引擎主箭扣血，受击记录只含起手分裂和实际 Lua 贯穿副伤。伤害计算器的 E 强化普攻选项只计算主目标。

Windows KKWE 单人需核对发射点、移动中换靶、攻击取消、第三击、原生冷却、浅色地面亮度和坡面遮挡。双端分别核对同一波怪物的命中顺序、各自余箭和死亡切房清理。工坊不模拟客户端的日夜光照、雾、完整场景遮挡和帧率波动。
