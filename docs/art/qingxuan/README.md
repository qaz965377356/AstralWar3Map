# 青莲剑仙 · 清玄

[19 秒技能回放](Qingxuan.mp4)　[双剑待机](TwinJian.png)　[角色与动作](Qingxuan.png)

回放使用 H008 的正式 Lua 脚本和 MDX，按 0.75 倍速播放。左边的剑位时钟标注游戏内时间。待机镜头取自剑归位之后，两把剑由角色身后的两个独立特效句柄驱动。单独查看 SwordImmortal.mdx 只会看到手持剑。

## 玩法

| 指令 | 结算 |
|---|---|
| 双剑随心 · A050 | 青剑和金剑轮流出击。Q、W、R 在本次命中的存活敌人中选离圆心最近的一名，E 搜索自身 850 范围。平距按 handleId 排序。空地也会出剑，双剑都在外时只放主技能。 |
| 一剑开莲 · Q | 320 范围斩击，每第二次改为斜向巨剑，伤害提高 55%。W 后 4 秒内 Q 命中同一敌人也会触发巨剑。 |
| 两仪引潮 · W | 雷火交替，将 300 范围内可移动的非首领敌人向内拉近 65%。觉醒后同时发动雷火。 |
| 御风还真 · E | 5 秒护盾、攻速与移速增益。在此期间，每把归位的剑回复 12 法力。 |
| 万剑归宗 · R | 施法后可移动。固定半径 430，施法时、0.45 秒、1.05 秒各判定一次，分别按总伤害的 22%、26%、52% 结算。 |

飞剑在施法后 0.24 秒追击一次，46 基础伤害按对应技能等级和角色属性成长。剑在命中处停留，随后沿弧线飞回主人当下的肩后。每把剑在自己离身 3 秒时重新可用，返航没有第二次伤害。HUD 标出两剑的独立剩余时间。

## 重建与验证

在仓库根目录用 Python 3 和 Lua 5.3 执行。角色、飞剑和技能特效各自拥有独立的重建入口。物编脚本只写入 A046 至 A050 和对应图标。

~~~powershell
python docs/py/build_founders.py --hero 8
python docs/py/qingxuan_vfx.py
python docs/py/qingxuan_objects.py
python docs/py/sync_skill_aim.py --check
lua tests/spire_lotus_spec.lua
python tools/vfx_studio/render_preview.py --skill H008:wqer --terrain slope --dummy pack --out build/qingxuan/pack
python docs/py/preview_qingxuan.py --ffmpeg ffmpeg
python tools/damage_calc/cli.py verify
python tools/damage_calc/cli.py compare --floor 10 --target boss
python docs/py/build_map.py
~~~

KKWE 验收时先转身、绕坡、施法后移动，再连续使用 W、Q、E、R。以第 0 秒 W、第 0.6 秒 Q 为例，观察第 3 秒和 3.6 秒是否依次归位。双端各选剑仙时核对各自剑位与目标归属。死亡、复活、转职和结算后检查旧剑及剩余剑阵伤害是否清掉。
