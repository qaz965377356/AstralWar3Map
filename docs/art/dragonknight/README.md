# 赤龙骑士双形态验收

打开 [Review.html](Review.html) 切换双形态和 Q、W、E、R、D 的同机位前后对照。技能图使用 VFX Studio 的真实 Lua 回放，固定斜坡、靶群、选点 (220, 0) 和战场距离。人形用 H005，龙形用 H005 加 `dragon_start=True`。H006 是变身模型。截图只用于离屏对照。

## 单独重建

从项目根目录执行下面的命令。模型入口沿用原有骨架、原生前摇和出手时点，专用造型、釉面鳞甲、翼膜和头部网格在 `docs/py/dragon_sculpt.py`。头像、按钮与禁用图标随本体导出。

```powershell
python docs/py/build_founders.py --hero 5
python docs/py/build_founders.py --hero 6
python docs/py/dragon_vfx.py
lua tests/spire_hero_combo_spec.lua
python tools/vfx_studio/test_vfx_studio.py -k dragon_volume
python tools/vfx_studio/vfx_audit.py
python docs/py/build_map.py --sync-only
```

`scripts/modules/spire_vfx_director.lua` 的 `playDragonKnight` 使用 `founders/vfx` 下的模型。只翻新龙骑士时用上面的独立入口，全量 `build_founder_vfx.py` 也会写入其他英雄的资源。H008 继续使用原 Talon。

| 技能 | 复核要点 |
|---|---|
| 人形 Q | DragonTalon 三道弧面绕选中目标斜扫。Kindle 跟随 Weapon Ref。 |
| 龙形 Q | Breath 沿局部 +X，判定距离 750，半宽从 55 增至 335。检查嘴部衔接、火流上扬和斜坡两侧。 |
| W | 人形 Spines 环身起刺，连携回蓝表现为 Recharge。龙形三颗 Molten 相隔 0.16 秒，在半径的 49% 处相隔 120°。 |
| E、D | Scales 贴身护甲，Unfurl 随朝向展翼。检查两次变身后的挂点和肖像。 |
| R | Caldera 起爆，六颗 Molten 相隔 0.15 秒。落点沿半径向外展开，保留一次伤害结算。 |

EmberSeal 表示范围边界。陨石落点和后续喷发属于视觉表现，未增加伤害次数。实机仍需检查 KKWE 单人变身、镜头遮挡、斜坡亮度和双端同时释放时的帧率与同步。
