# H012 · 青溟剑主叶瞬光

根据用户提供的双形态宣传图制作。原图未展示的背面、靴子和完整尾部按已有造型延伸。[常态三视图](Turnaround.png)、[白发三视图](Silver.png) 和 [面部 UV](Face.png) 为 imagegen 生成的建模参考，提示词附后。实际导出结果见[模型展示](hero.png)、[脸部检查](FaceCheck.png)和 [12 秒动作演示](Forms.mp4)。早期 QWER 视频为旧版角色的技能录像。

## 生成源与形态切换

- [shunguang_surface.py](../../py/shunguang_surface.py) 在 1774 × 887 的两张图上复用前、侧、背和头部区域的坐标。以左侧正面中线 345、背面中线 1434、脚底 862 为标记，1 像素对应 0.14 模型单位。保留独立脸部、弧形刘海、折耳、发钗、长发、衣摆、流苏和尾部。换图后逐区域核对边界。
- [build_shunguang.py](../../py/build_shunguang.py) 的 skeleton 和 hero 生成 24 根骨骼和 26 段动作。髋部驱动三段尾骨，长发和左右红绸有独立的延迟。常态与 Alternate 使用同一组顶点和动作，后者时间轴偏移 20,000 毫秒。各序列首尾写入 KMTF 阶跃键，正面、侧面、背面、发结与头部同时换色。头像、头像按钮及 SwordEcho 固定使用常态。手持模型沿用项目原有的 Edict。
- [Blender 工程](YeShunguang.blend) 由同一批顶点、骨架与动作导出，按 30 fps 排列，白发形态从第 600 帧开始。手工改动请另存，生成脚本不会读回工程。游戏内动作衔接以 MDX 序列和 Lua 为准。视频是离屏演示，形态切换按演示时间排列。

## 动作与技能对表

[腰胯前后对照](HipProfiles.png) · [无特效姿势表](Motion.png) · [技能同步视频](SkillSync.mp4) · [四个时间点](SkillSync.png)

[动作源文件](../../py/shunguang_motion.py) 按原生施法点 220 ms 排四个独立起手，普攻保留 285 ms 接触点。下表以 SPELL_EFFECT 为零点。工坊的原生前摇由物编推算，AI 直接施法没有这段前摇，AI 的 W 不位移。技能数值、范围与伤害时间沿用原配置。

| 技能 | 片段 | 重点帧 |
| --- | --- | --- |
| Q 斩流光 | Attack Slam | 片内 220 ms 横切，随后 100 ms 展开，约 245 ms 回身 |
| W 踏影双飞 | Spell | 压低后踏出，片内 220 ms 到达，残影从这个姿势开始 |
| E 飞光剑阵 | Spell Throw | 事件时前手布阵，+330 ms 聚势，+450 ms 下压配合第二次伤害 |
| R 明心境 | Spell Channel → Spell Slam | +200 ms 无缝接段，+550 ms 剑雨，+800 ms 开始下降，+1150 ms 终击，随后屈膝回正 |

移动循环 560 ms。按 320 移速、1.15 缩放标定支撑期，35 ms 间隔的脚底后移约 9.74 模型单位。步态和技能都在构建时求解，游戏内没有新增逐帧骨骼运算。镜头左侧跟随角色，右侧使用 Lua 回放的施法位置和高度。采样步长 25 ms，以 24 fps 播放。演示中的技能为分别重置状态后录制的四次施放。

## 从项目根目录复现

需要 Python 的 NumPy、SciPy、Pillow，视频还需 imageio-ffmpeg。Blender 导出与项目其他模型共用本机工具链。仅改网格或姿势时可跳过原生物编步骤。

```powershell
python docs/py/build_shunguang.py --hero-only
python docs/py/add_shunguang_obj.py
python docs/py/preview_shunguang_motion.py
python docs/py/preview_shunguang_skills.py
python docs/py/preview_shunguang.py --movie
python docs/py/preview_character_face.py --model shunguang/models/YeShunguang.mdx --center 0 0 105 --span 39 --out docs/art/shunguang/FaceCheck.png
lua tests/spire_shunguang_spec.lua
python tools/vfx_studio/test_vfx_studio.py -k shunguang
python tools/vfx_studio/render_preview.py --skill H012:e,H012:r --terrain slope --dummy pack --out tools/vfx_toolkit/cache/ye_final
```

打包和工坊检查见[项目制作规范](../../特效与模型制作规范.md)。`--hero-only` 保留原有技能图标与其余 QWER 特效。视频需要 imageio-ffmpeg。H012-assets.zip 是资源快照，导入路径相对于 map/resource。

## 三视图和贴图生成记录

### 常态

根据附图中的叶瞬光（Ye Shunguang）棕发常态，制作游戏建模用高精度标准三视图原画。请把右下方大人物的容貌、发型、服装、颜色和标志配件严格保留下来。只出常态，不画左上方白发形态。清爽的日系二次元高端游戏官方角色设定稿，精致锐利的线条、原图同款赛璐璐光影，轮廓有细线，三个人物各占宽度的三分之一，在宽高比2:1的横构图上从左至右分别为正面、严格90度朝画面左的全侧面、纯背面。同一人全身等大、自然直立，手臂向外分开约20度，五指微微展开，双脚微分。脚底及头顶对齐，发梢、飘带、尾巴完整可见，头顶到脚底占满92%高度，人物之间不重叠。背景纯浅中性暖灰，禁止任何文字、标题、Logo、武器、摆拍、道具或其他视角。

成年女性，约七头半身修长体型，肩窄，脸小，面容精致秀气，红宝石色微微上挑杏仁眼、黑色细长睫毛，温柔微笑。请一定注意参考图造型特殊的向两侧斜下方垂落并外翻的超长毛茸茸犬耳，耳根仅在头顶折起很小的三角，耳尖下垂外翘到肩，切忌竖起猫耳或尖狐耳。白色金属发带，金棕色圆弧刘海，头顶有细长的弯弯呆毛，脸两侧的发束渐变为炭黑色并弯曲收尖垂至胸口，两侧太阳穴是红色小三瓣梅花结加两片白色垂带，脑后红色大蝴蝶结，长发棕色外层黑色内层，长至大腿下方。只有一条蓬松的金棕色大犬尾巴从后腰伸出，下垂并向外弯，尾尖略浅色。衣服忠实还原图中白色无袖修身改良旗袍，金色立领，胸前黑色小云肩配银色横排中式盘扣、金色中条及白色斜裁，窄腰，侧腰深灰腰封，银色云纹刺绣，金色滚边，腰侧金黄细长流苏，银色圆形云纹胯饰。肩膀露出，大臂双银环扣连接朱红长飘带，贴身白色分离式长手套露出手指。短裤打底，前后各一片白色绣银色云纹窄长旗袍衣摆垂到膝盖，朱红色火焰纹的下缘，侧开衩，金色点缀。腿部修长，一侧大腿有红色云纹印记，配白色金黑拼接修身及膝中式高跟战靴。红色长飘带尾端有金色纹样。不要古装大袖、高领红裙、百褶裙或蓬裙。

### 白发

请对第一张角色三视图做严格局部换色，作为游戏同一套模型的第二张纹理。以第二张海报左上角的白发叶瞬光为准，保持第一张三视图的画布大小、姿势、身高、脸型、衣服、飘带、发型轮廓、视角、背景位置完全不变。把三个人物的金棕色毛发（包括刘海、头顶、耳朵、长发的外层和大尾巴）全部换成冰雪白银发和浅淡蓝灰阴影，原有的两侧黑发与底层黑发保持纯黑，在脸侧发束各点缀一缕鲜红挑染，眼睛依旧是明亮红色，头顶呆毛尖端染朱红，三瓣发饰保持红色。衣服的金色部分改为银灰。只保留三个视图，不要增加任何内容。禁止任何字、水印、武器。

### 五官

基于用户提供海报的右侧棕发叶瞬光，生成一张游戏专用标准正方形 1:1 无缝面部 UV 五官贴图。只画脸中央的五官，整个画幅是平坦均匀的非常浅的暖白色皮肤，四角也是皮肤，不要留白，不可有脸型边缘，绝不出现刘海头发、耳朵、装饰、衣物、文字、外轮廓、头颅，不能有透视或角度。完美正视，两只宝石绯红色眼睛向正前方看，眼尾微微上挑，深黑偏茶色的清晰锐利长睫毛，虹膜深酒红到红宝石色的渐变，有清晰星光反射和细小亮点，温柔又自信的眼神，还原原画杏眼和淡淡笑容。眉毛是纤细的深棕色，鼻尖用浅色小高光和一笔浅棕点，嘴画成细细的略向上弯的淡红色微笑线条，白皙暖肤色和极淡的粉色腮红。双眼瞳孔中心位置在画布宽度的26%与74%，从顶向下45%处，每只眼睛宽度约为图宽32%，高度14%，眉毛在自顶向下29%，鼻尖在61%，嘴唇在76%，嘴唇宽度约画布宽度20%。高级二次元立绘，精致干净的日式赛璐璐，眼间距左右对称一致，四周平坦的白皙浅奶油色肌肤。

## 局部材质

[CloudMark](CloudMark.png) 左半为无纹肤色，右半只用于左大腿正面。[BrocadePanels](BrocadePanels.png) 左右分配给刺绣和袖料。[Ornaments](Ornaments.png) 四格依次用于靴饰、腰扣、腰封、尾毛。尾毛在白发序列切换为从白发背视图单独裁出的 FrostPlume。 [同机位对照](../MaterialComparison.png)由模型渲染产生。下列贴图使用 imagegen 制作，重建模型可直接复用同目录 PNG。

### CloudMark

Create one square 1:1 game UV atlas image divided into EXACTLY TWO uninterrupted flat rectangular vertical bands of equal width. NO people, no anatomy, no objects, no borders or lines, no text, no presentation, no folds. Each band is a flat diffuse color material swatch for a cel-shaded fantasy game, full bleed. LEFT HALF from x=0 to x=50%: a seamless warm porcelain pale peach matte material, faint blush light pink shadow on lateral edges, peach-ivory near-white subtle highlight at center, extremely smooth very delicate hand painted shading, full bleed, completely blank with zero symbols. RIGHT HALF from x=50% to x=100%: an identical copy of the warm porcelain peach material gradient. The only difference: on this right half, centered at 75% of the entire canvas width and 34% of canvas height, paint one bold small vermilion crimson red graphic insignia of elegant stylized curling Chinese 祥云 fiery cloud flames with clean tapered swirls and undulating shapes. This single graphic runs diagonally from lower left to upper right just like the flame symbol in the supplied picture, width 27% of the total canvas, height 20% of canvas. Only a very clean hard edged silhouette in scarlet red ink. No other decoration. The ENTIRE square is filled with the soft light porcelain peach swatch colors, no space or division line between the halves. No lit sphere or cylinder. This is a flat texture map.

### BrocadePanels

Based on this user's fantasy costume reference, draw a production game UV diffuse texture, NOT an illustration, NO PERSON. A square 1:1 image of TWO adjacent vertical RECTANGULAR fabric swatches filling the ENTIRE image from edge to edge. Each is half the width of the square and the entire height. No silhouette or empty spaces, no outline outside the swatches, no text, no templates. Beauty, clarity, crispness and usability at 512 px. Sophisticated fine anime cel shading in warm ivory, light grey shading, delicate dark fine outlining, small touches of pale champagne gold, silver and scarlet.
LEFT HALF: Close-up of JUST the front white silk dress panel, unwrapped into a straight rectangular cloth swatch to fill this half, with very slender champagne-metal and dark piping along both left and right edges, and a few beautiful and legible fine curling Chinese lucky cloud embroideries in pale silver thread running vertically down its center, little gold teardrops and thread detailing, saturated scarlet flame-shaped stylized curling cloud graphic flying DIAGONALLY up right across the bottom 1/4 of the white silk. Keep the overall base fabric WHITE. No dangling accessories, no people, no anatomy! 
RIGHT HALF: same width, full height, plain pearlescent ivory white gently shaded fine satin with pale grey cel shaded long vertical soft folds mostly near edges. Pure clean white silk. No patterns except for decorative metallic champagne gold & dark graphite horizontal triple trim bands near the TOP (10% down) and very bottom (94% down), emphasizing quiet luxury. Two side by side independent material textures, orthographic perfectly flat.

### Ornaments

Create a square custom UV texture page for the costume in the supplied art, as a clean square 2x2 sheet of FOUR equal sized full bleed SQUARE fabric swatches. NO body parts or character. Anime detailed cel shading with dark charcoal fine outlines and ivory silk and champagne gold metal studs like the illustration. No writing. Exactly 2 columns and 2 rows, NO margins/spacers.
TOP LEFT square: draw a closeup of the FRONT embroidery of her white boot, completely flattened out into a full rectangular swatch, no boot silhouette. fill entire area edge to edge with white pearly silk, ornate black and antique gold V-shaped trim with silver engravings running from left and right edges at 10% down to middle at 30% down. A black diamond charm near the point of the V with a straight gold hairline down the middle. At bottom 10%, a thin gold and black horizontal band with a tiny gold stud in the middle. 
TOP RIGHT square: fill with just one large round silver metallic decorative engraved Chinese cloud medallion in perfectly straight-on view like the two on her hips. A little gold boss in its middle. Full circle with dark engraved border occupying nearly the whole square. Plain dark grey background in corners.
BOTTOM LEFT square: a crisp close-up of her deep charcoal silk corset, flattened out, rich brocade silk fabric with thin horizontal raised seams, very subtle elegant black cloud pattern. Thin silver and gold piping along top edge and along bottom edge. Fill the whole square.
BOTTOM RIGHT square: rich warm chestnut brown softly flowing long fur like her fluffy fox tail cropped to fill the ENTIRE square full bleed edge to edge, flowing DOWN in tufts, cel shaded, chestnut brown, slightly lighter tawny ends at bottom. No silhouette. NO person or figures.
