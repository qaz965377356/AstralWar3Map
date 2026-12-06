---
name: war3-vfx-mdx800-craft
description: >-
  Use this skill when creating, refurbishing, brightening, or debugging Warcraft III 1.27a / KKWE
  MDX800 VFX models, BLP1 VFX textures, laser beams, ground impact eruptions, shockwave ripples,
  slashes, or elemental effects, or when diagnosing why in-game DX9 VFX look dimmer or washed out
  compared to offscreen renders.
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
3. **Prevent white-out blowout (`GEOA` / `RIBB` BGR colors)**:
   - When reusing white textures on meshes/ribbons, write explicit colors into `GEOA` / `RIBB` (note: MDX800 stores color triplets in **BGR byte order**, not RGB) or bake saturated gradients into the `.blp`.
4. **Keep scrolling `TXAN` U-axis textures 100% seamless**:
   - Never multiply a U-axis head/tail fade (`u_fade`) onto scrolling beam/stream textures—it creates periodic dark gaps mid-beam. Fade only along V edges or via `MTLS` alpha tracks.
5. **Match geometry to silhouette (avoid visual artifacts)**:
   - Never map ring textures onto crossed vertical planes for eruptions/explosions (reads as a floating wireframe gyroscope). Use bespoke vertical plume textures for vertical geysers, flat horizontal animated discs + `XYQuad` particles for ground shockwaves, and a lightweight ground-scorch wake model spawned every `0.15s` along sweeping beams.
   - Sample orbital ribbons / slash arcs with **>= 24–28 steps** to eliminate polygonal kinks.
   - Make small projectiles **>= 2.5x** tapered comet/spear silhouettes (never flat rectangular cards).
   - When spawning multiple core burst/refraction effects near the same point via `Bridge.Effect.timed`, pass `{ core = true }` to bypass spatial cell deduplication.

## Step-by-Step Authoring & Verification

1. **Edit or add builders**:
   - Common/elemental/hero/loot VFX: `docs/py/vfx_model_forge.py`
   - Hero-specific VFX (e.g. `H009`): `docs/py/build_astral_maiden.py` (`--vfx-only` for fast iteration)
   - Codec / BLP1 / preview renderer: `docs/py/mdx800_codec.py`
2. **Generate assets and contact-sheet previews**:
   - Run `python docs/py/vfx_model_forge.py` or `python docs/py/build_astral_maiden.py --vfx-only`.
3. **Run pixel-level Visual QA (mandatory)**:
   - Inspect generated `docs/art/*_preview.png` sheets. (In long sessions `>150k` tokens or for multi-sheet audits, delegate inspection to a read-only `research` subagent returning text-only findings.)
   - Check brightness/saturation, contrast on dark & light ground, absence of rectangular card edges, absence of wireframe/ring misuse, and smooth nose/tail tapers. Iterate until clean `PASS`.
4. **Verify MDX800 binary, `FilterMode`, BLP1, and imports**:
   - Parse every `.mdx` with `tools/vfx_toolkit/node_modules/war3-model` (`parseMDX`) asserting `Version === 800` and glowing `MTLS` layers have `FilterMode === 4`.
   - Confirm all `.blp` files start with `BLP1`.
   - Run `python docs/py/build_map.py` and `python docs/py/check_resource_imports.py`.
