---
name: war3-vfx-mdx800-craft
description: >-
  Use this skill when creating, refurbishing, brightening, or debugging Warcraft III 1.27a / KKWE
  MDX800 VFX models, BLP1 VFX textures, laser beams, ground impact eruptions, shockwave ripples,
  slashes, or elemental effects, or when diagnosing why in-game DX9 VFX look dimmer or washed out
  compared to offscreen renders.
  Includes vortex timing and slope checks for 漩涡、聚怪、水柱、退潮.
---

# War3 1.27a / KKWE VFX (MDX800 + BLP1) Craft Workflow

Use this procedure whenever authoring or upgrading Warcraft III 1.27a / KKWE `.mdx` VFX assets and `.blp` textures.

## Non-Negotiable DX9 & MDX800 Rules

1. **Always use `MTLS FilterMode.AddAlpha (4)` for glowing layers — NEVER `Additive (3)`**:
   - In War3 1.27a DX9 (verified against `war3-model`), `MTLS FilterMode.Additive (3)` runs `blendFunc(SRC_COLOR, ONE)` (`dst + src * src`), darkening midtones by 70–85% and ignoring layer alpha fades.
   - `FilterMode.AddAlpha (4)` runs `blendFunc(SRC_ALPHA, ONE)` (`dst + src * alpha`), giving full linear glow brightness and honoring alpha keyframes.
   - *Exception*: `PRE2` particle emitters already map `FilterMode = 1 (Additive)` to `SRC_ALPHA, ONE`; only `MTLS` layers must use `AddAlpha (4)`.
2. **Pair bright `AddAlpha (4)` cores with dark `Blend (2)` contrast under-layers**:
   - On bright grass/stone terrain, pure additive VFX wash out. Put a dark semi-transparent `Blend (2)` sheath/scorch crater underneath (e.g. dark violet sheath on beams, charred crater on impacts), then stack pure-white core + saturated neon `AddAlpha (4)` layers on top.
3. **Prevent white-out blowout (`GEOA` / `RIBB` colors)**:
   - When reusing white textures on meshes/ribbons, write explicit colors into `GEOA` / `RIBB` or bake saturated gradients into the `.blp`. Note (verified against `4eb0da/war3-model` & `flowtsohg/mdx-m3-viewer`): binary MDX800 static `GEOA.color`, `RIBB.color`, and `PRE2.SegmentColor` are **RGB**; only MDL text and animated `KGAC` keyframes are **BGR**.
4. **Keep scrolling `TXAN` U-axis textures 100% seamless**:
   - Never multiply a U-axis head/tail fade (`u_fade`) onto scrolling beam/stream textures—it creates periodic dark gaps mid-beam. Fade only along V edges or via `MTLS` alpha tracks.
5. **Match geometry to silhouette (avoid visual artifacts)**:
   - Never map ring textures onto crossed vertical planes for eruptions/explosions (reads as a floating wireframe gyroscope). Use bespoke vertical plume textures for vertical geysers, flat horizontal animated discs + `XYQuad` particles for ground shockwaves, and a lightweight ground-scorch wake model spawned every `0.15s` along sweeping beams.
   - Sample orbital ribbons / slash arcs with **>= 24–28 steps** to eliminate polygonal kinks.
   - Make small projectiles **>= 2.5x** tapered comet/spear silhouettes (never flat rectangular cards).
   - When spawning multiple core burst/refraction effects near the same point via `Bridge.Effect.timed`, pass `{ core = true }` to bypass spatial cell deduplication.

## Match each skill's motion

Read the target, area, direction and hit times in `spire_skills.lua` or `spire_elite_ai.lua`. Check the complete effect stack in `spire_vfx_director.lua` before changing a mesh. See [the production guide](../../../docs/特效与模型制作规范.md) and [the three-version comparison](../../../docs/art/sword_wave/ThreeVersions.png).

- A planted giant sword supplies its own vertical silhouette. Keep its point fixed at contact and spread a low wake around it. A forward cut can carry an upright arc with the ground wake attached to its foot. Keep short sweeps near the target and jumps centred on the landing.
- Use `python docs/py/sword_wave.py` for the three impact and slash models. Use `python docs/py/build_shunguang.py` for H012, including the hero. Check the wider scope of `rebuild_sword_models.py` before running it.
- Compare normal speed first, then scrub contact frames in side and combat views. Keep target, camera and terrain fixed between versions. Run `lua tests/spire_sword_wave_spec.lua` and `python tools/vfx_studio/test_vfx_studio.py -k sword` for the relevant regressions. Verify that real combo cues occur once and that regular casts stay readable.

## Separate vortex pull, lift and release

For vortex and pull effects, compare [the two casts](../../../docs/art/fire_vortex/FireVortex.jpg) with [漩涡聚拢与贴地外爆](../../../docs/特效与模型制作规范.md#漩涡聚拢与贴地外爆). Anchor the dark footprint at the target. Tighten the low spiral arms independently while the upper plume still turns. For an outward blast, switch to radial streaks and let the centre darken while the broken rim keeps expanding. Scrub the last wide spiral, tightest base, flash and fading rim.

Match the actual displacement and hit times. H010 W pulls immediately and shows a geyser at 0.42 s. Avoid suggesting knockback. Rebuild its independent [WhaleMaelstrom](../../../docs/py/whale_maelstrom.py) and check [the slope replay](../../../docs/art/fire_vortex/WhaleMaelstrom.png). R retains WhaleVortexRing and WhaleGeyserPlume.

Follow the [existing skill workflow](../../../docs/通用框架规范与新图工作流.md#用参考录像翻新已有技能). Save a baseline before editing, keep the camera and targets fixed, and compare unit positions in both replays. Check the uphill edge in WebGL on bright grass even when the offline sheet looks clean. For H010 run `lua tests/dafeiyu_assets_spec.lua` and `python3 tools/vfx_studio/test_vfx_studio.py -k dafeiyu`, then replay both W and R.

## Step-by-Step Authoring & Verification

1. **Edit or add builders**:
   - Common/elemental/hero/loot VFX: `docs/py/vfx_model_forge.py`
   - Hero-specific VFX (e.g. `H009`): `docs/py/build_astral_maiden.py` (`--vfx-only` for fast iteration)
   - Codec / BLP1 / preview renderer: `docs/py/mdx800_codec.py`
2. **Generate assets and contact-sheet previews**:
   - Run `python docs/py/vfx_model_forge.py` or `python docs/py/build_astral_maiden.py --vfx-only`.
3. **Run pixel-level Visual QA & DX9 Studio Audit (mandatory)**:
   - Inspect in real-time WebGL2 (`python3 tools/vfx_studio/server.py --open`, checking dark slate + bright grass + live DX9 vs AddAlpha A/B toggle) and generate DX9-faithful offscreen sheets (`python3 tools/vfx_studio/render_preview.py --model <rel.mdx> --out /tmp/vfx_preview`).
   - Check brightness/saturation, contrast on dark & light ground, absence of rectangular card edges, absence of wireframe/ring misuse, and smooth nose/tail tapers. Iterate until clean `PASS`.
4. **Verify MDX800 binary, `FilterMode`, BLP1, and imports**:
   - Run `python3 tools/vfx_studio/vfx_audit.py --model <rel.mdx> --strict-vfx` (or full repo `python3 tools/vfx_studio/vfx_audit.py`) asserting `Version === 800`, glowing `MTLS` layers have `FilterMode === 4`, seamless U-scroll, and valid `BLP1` headers.
   - Run `python3 docs/py/build_map.py --sync-only` (or `python docs/py/build_map.py` on Windows) and `python3 docs/py/check_resource_imports.py`.
