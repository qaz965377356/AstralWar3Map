# 星穹圣女 · 露米娜 H009

[同机位头部对照](HeadComparison.png) · [成品转台与 Q/R 回放](Lumina.mp4) · [游戏模型和头像](Lumina.png) · [动作](Motion.png) · [面部](Face.png) · [可编辑母版](Lumina.blend)

## 造型和交付

本次使用内置 ImageGen 创作[三视图](Turnaround.png)和[面部基准图](FaceSource.png)。银紫编发、蓝宝石额冠、高领、象牙白袍、金线、深蓝后摆来自本次设定。背部收翼与展开之间的体积、星盘位置、头身比和遮挡处衣料由建模时确定。两张图的像素坐标同时用于量取截面、定位服装纹饰和分区采样。局部细节按战斗视距取舍，长发、袖摆与后裙用骨骼带动，没有实时布料碰撞。

- [曲面控制点](../../py/lumina_sculpt.py)以 +X 为前、+Y 为左，鞋底为 0。三视图身高换算采用 (956 − v) / 8，头部按头像和星冠高度独立校准。脸、发片、前襟、后背和金属细节分别设置 UV。
- [动作与导出](../../py/build_lumina.py)在相同控制点上生成两种密度。Blender 3.4.1 母版沿两个参数方向分别按三倍采样，11 个可编辑部件共 58,302 个三角面，贴图已打包。运行时保留关节和纹理边界上的控制点，主角 6,478 面、237,662 字节、27 骨、9 段动作、7 个挂点和选取球。3D 头像 3,678 面，有独立星空背景、镜头和两段动画。按钮与禁用图标由头像渲染。
- 两份模型从控制点和动作源生成。直接修改 Blender 场景的内容需要回写控制点或另行导出。Python 重建不会读取手工改过的 .blend 文件。
- 物编沿用 H009 的 usca 1.15、udp1 0.285、ucpt 0.22 和原模型、头像与按钮路径。原生 Q 用 attack，手持星盘在 220 ms 接近前方 40、高 92 的发光点。R 额饰在引导中保持高 126，光束向前约 4 码留出间隙。英雄脚底原地运动由真实游戏移动驱动。
- [Q 星芒折射](../../py/lumina_prism.py)沿用 680 码、半宽 135 的穿透判定及 400 码内逐跳选敌。光路立即亮起，75 ms 强闪后保留移动棱晶。折射只读取实际 links，空放没有命中爆点。四个 Q 模型与 R 共用两张直通 Alpha 贴图，E 继续使用 AstralPrismLance。

## 头部比例调整

保留面部原画和头像镜头。头部围绕额饰缩小，两鬓、耳饰与光环同步收窄，沿披发向肩背逐渐回到原宽。眼睛的纵向留白增加，下颌向耳侧上提，补齐下巴与衣领之间的过渡。后脑与头顶共用边缘位置，发片 UV 单独分区。

以导出的 MDX 绑定姿态测量，从鞋底到发髻的高度除以发髻到下巴的高度，不计光环和金饰，约从 5.76 头身调整到 7.01 头身。脸部网格最宽处从 13.02 缩至 10.15 码，头部发片在 Z > 101 的宽度从 19.22 缩至 14.70 码，均为物编缩放前的模型单位。对照图上下两行使用相同姿势、视距和投影。重做对照图时给 preview_lumina.py 增加 `--before <上一版的资源目录>` 参数。

## 重建

运行环境为 Python 3.12、NumPy、SciPy 和 Pillow。使用已安装的 Blender 3.4.1 与 FFmpeg 生成可编辑场景和回放。省略 --blender 或 --ffmpeg 时只生成地图资源或分镜。另加 --output <目录> 可隔离导出角色，--scene 指定 Blender 输出位置。旧 build_vrm_astral_maiden.py 和不带 --vfx-only 的 build_astral_maiden.py 会写入历史人物模型。

```sh
python3 docs/py/build_lumina.py --blender "$HOME/Applications/Blender-3.4.1.app/Contents/MacOS/Blender"
python3 docs/py/lumina_prism.py
python3 docs/py/preview_lumina.py --ffmpeg ffmpeg
python3 docs/py/preview_character_face.py --model astral/models/AstralMaiden.mdx --center 0 0 106 --span 31 --out docs/art/lumina/Face.png
lua tests/astral_spire_spec.lua
lua tests/spire_hero_combo_spec.lua
python3 tools/vfx_studio/test_vfx_studio.py TestLumina TestHeroAssetPipeline TestAstralCrown
python3 docs/py/check_gameplay.py
python3 docs/py/build_map.py --sync-only
python3 docs/py/check_resource_imports.py
```

本机工坊按实装 MDX 和 Lua 回放，视频每秒 20 帧。Q 有原速和 0.35 倍慢放，R 展示三级。Windows KKWE 仍需验证头像框、点选、移动、同屏多人和实机亮度。

## 调整头部前 SHA-256

```
8a6852b3475e25b4e4124fd8bef3dee7f89a994a26f6d36f814691e226f84f10  AstralMaiden.mdx
d1b143e0cb11d32aa7016ee28418eec4e7a46ed911fd3739207abce0fe217956  AstralMaiden_Portrait.mdx
1a48a4dee31d57869a00906b611c2f9d9a554f61e37f8736667f41cd4168db36  BTNAstralMaidenHero.blp
42cc014a17bb05871faf25620d0eccbf9db8da9cb679db0d7d387e93674971cb  DISBTNAstralMaidenHero.blp
```

## 最初替换前 SHA-256

```
27d9c45fb82348cb1d05f3012cd6f818f830031d5f8217f3871aefed099eb27b  AstralMaiden.mdx
d20a596e9b6fbe402735151381845b03a1e4b4220bd3f220d9139ebcc1c40ba7  AstralMaiden_Portrait.mdx
20dedfd763860cb846419e9ddcfad7f8362fbc861f2e3f58a34faec8d3d1bd91  BTNAstralMaidenHero.blp
0c0d5c6f426d4e55b831d3210e3852c98db5dd14f4366f94c480ae738d4778cf  DISBTNAstralMaidenHero.blp
```

## ImageGen 设定提示词

### 三视图

Production character turnaround for an ORIGINAL adult celestial oracle, Lumina. Wide landscape 3:2 canvas. A meticulous high-budget Chinese anime fantasy RPG character design sheet, fine elegant ink lineart, rich painterly cel shadows, excellent anatomy, mature refined expressive face and regal posture. On perfectly plain pale grey studio background. THREE separate aligned orthographic full-length views of the same tall adult woman in relaxed A pose, perfectly front (left third), strict side profile (middle third), perfectly back (right third), head to toe same height, shoes visible, no overlap. Only 3 figures, NO lettering, no labels. Beautiful long silver white hair in a detailed layered half-up waterfall with ink lavender shadows, gently wavy pointed wisps reaching the waist, side-swept bangs and fine braids; luminous jade turquoise eyes, gold filigree V tiara with teardrop turquoise gem at center of forehead, elaborate temple ornaments, elegant slim arc of a gold halo floating just behind her crown. Stately ceremonial ivory and midnight blue dress, fitted ornate high neck bodice, gold embroidered sun and stars, triangular lapels, draped detached flowing bell sleeves, sculpted gold pendant and blue jewel on chest, cinched natural waist, midnight undergown visible through ivory front split long overcoat, two tapered navy long floating side trains with intricate gold edges sweeping backwards, staggered ivory petal skirt knee length in front, longer behind, gold-trimmed elegant white and navy knee-high boots. Detailed blue and pale gold feather mantle attached to upper back, kept folded and compact to show costume design. Keep shoulders readable, hands open and relaxed, no weapons or props, no scenery, no magic FX, no floor shadow. Full professional turnaround, shared eye line, hip line and ground.

### 面部特写

Use the attached character sheet as the definitive design. Create a square, highly detailed production facial texture reference, a SINGLE perfectly frontal orthographic close-up portrait of this adult woman. Exact same character, costume, centered calm fine featured face, symmetrical head, exactly horizontal eye line, painted turquoise irises with luminous star-shaped glints, fine dark upper eyeliner, defined eyelashes, soft peach skin with naturally rendered restrained blush and slight rose lips with a serene gentle smile, same long silver lavender hair and arching middle part above the brow, same delicate gold tiara centered with a tiny blue pendant between her brows, same filigree temple ornaments and gold dangling sapphire earrings. Straight-on NO turn or tilt. Face is fully illuminated in painterly anime RPG style, fine crisp lines and highlights as on the sheet. Fill the square from the top of the silver hair at the upper margin down to the base of the neck at the bottom. Plain pale grey background. No labels, no borders, no text, no additional figures.
