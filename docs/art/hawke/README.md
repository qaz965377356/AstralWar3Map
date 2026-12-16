# H004 铁幕统帅·霍克

[本体、挂点和头像](Hawke.png) · [E 接 Q](EQ.png) · [绑定脸宽与动作采样](sections.json) · [30 组回放摘要](casts.json)

## 二版体型与动作

[全身转面和动作抽帧](Turn.png)　首版沿用了矮宽的公共身体，肩甲挤占颈部，披摆盖住腿部。二版转用 [霍克专用躯干和四肢](../../py/hawke_sculpt.py)。按绑定坐标，肩线从 78 提到 91，肩关节间距从 46 收到 34，髋高从 49 提到 57，膝高 32.5，腕高 52。以眼线附近为中心单独缩放头部，再调整头像视场。日冠翼尖属于外部装饰，检查脸宽时排除。面部 Geoset 7 的复核值见 sections.json。

主模型有 5,914 个三角面和 27 根骨，披风根骨和左右下摆分别滞后。待机与施法左脚在前、右脚在后，驱动骨盆前送时两腿各自求解。每 10 ms 对 Stand、Attack 和 Spell 各片段检查两脚底点，前后误差小于 0.35、高度误差小于 0.10 个模型单位。行走按物编移速另测。独立检查盾心挂点在 220 ms 施法接触和 285 ms 普攻接触的姿势。

## 四招拆分

[独立特效入口](../../py/hawke_vfx.py)生成 10 个 MDX，[作者贴图](../../py/hawke_brushes.py)生成 11 张 BLP。每个模型仅引用实际使用的贴图。地面层以地形采样调整俯仰和朝向，空中件保留原朝向。高度仅用于视觉。

| 招式 | 同场模型与时序 |
| --- | --- |
| Q 裂阵盾击 | BashAegisSeal 贴坡扩散，4×4 烟尘序列压低中心亮度。SunCrash 接收施法方向，独立控制盾徽、弧面、金屑和短闪。保留左盾 Glint 和连携 Daze。 |
| W 圣盾壁垒 | AegisSeal 的环形铭文与光幕在地面展开，Bulwark 父骨带两组子骨升起，六片曲面护盾叠加玻璃和盾纹。Mend 仍由实际治疗事件触发。 |
| E 威慑破甲 | AegisRend 的主裂纹向两侧分叉，SunShatter 的十枚碎片分别翻转、上抛和落回。Fracture 仍标记实际目标。 |
| R 不屈号令 | 三次 Edict 间隔 0.75 秒。SunMantle 只创建一次，跨过三拍，双翼、两层羽片和飘散星点各有时钟。金色日轮与 W 的蓝色铭文独立。 |

## 从仓库根目录复建

以下前两条命令会覆盖霍克当前资源。隔离重建时分别加 `--output build/hawke-v2/check/map` 和 `--output build/hawke-v2/check/map/resource/founders/vfx`。执行环境为 Python 3.12、Pillow、NumPy、SciPy 和 Lua 5.3.6。视频命令另需 ffmpeg。

```sh
python docs/py/build_founders.py --hero 4
python docs/py/hawke_vfx.py
python tools/vfx_studio/art_review.py --out build/hawke-v2/actor hero aegis/models/SunBastion.mdx --face 7 --center 2 0 105 --span 25 --levels 105.7 104.3 100.8 99.4 98 --clip "Attack - 1" --times 0 100 168 220 285 350 590
python tools/vfx_studio/art_review.py --out build/hawke-v2/layers fx H004:eq --target 240 90 --solo founders/vfx/SunShatter.mdx --solo founders/vfx/SunCrash.mdx
python docs/py/preview_hawke.py build/hawke-v2/replay --before docs/art/hawke
python docs/py/film_hawke.py
python tools/vfx_studio/test_vfx_studio.py TestHawke
lua tests/spire_hero_combo_spec.lua
python tools/vfx_studio/vfx_audit.py --strict-vfx
python docs/py/build_map.py --sync-only
python docs/py/check_resource_imports.py
```

## 证据边界

- 离屏使用 b9cdf1a 资源和玩法作为基准，前后均使用补有 EQ 的沙盒与相同相机。四招和 EQ 各跑玩家与 AI，分别用斜坡群靶、平地单靶、斜坡无靶。比较 8 秒内 hitEvents、castAreas、animEvents 与每帧 units 的摘要。30 组一致，未检测到句柄泄漏。每个生成器以同一环境重新输出，28 个资源逐字节一致。
- WebGL 工坊检查本体、CAMS、亮草坡地四招与 EQ。录像是离屏 20 Hz 采样、13 fps 播放，用于放慢观察。工坊与离屏都不能证明客户端帧耗、真实挂点和同步。
- 本地试测包 `build/hawke-v2/AstralSpire-Hawke-v2.w3x` 基于现有 AstralSpire.w3x，以 StormLib 9.30 更新霍克资产、特效导演及导入表。逐项回读 1,026 个文件，SHA-256 为 `b93005aecf4d24733fc0883aecfa26e4fbcc4758bb5f22170028455c1b9b54fc`。未覆盖正式包。正式出包仍按项目 Windows 发布流程。
- 待 Windows KKWE 单人复核头像转动、选择、左盾挂点、短距离与坡地 Q、W 治疗、E→Q 对首领免晕和 R 三拍。双端复核玩家与 AI 同屏、死亡与切房后的残留、帧耗和结算同步。
