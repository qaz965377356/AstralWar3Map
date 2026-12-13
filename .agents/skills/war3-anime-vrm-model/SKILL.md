---
name: war3-anime-vrm-model
description: >-
  Use this skill when creating, upgrading, re-skinning, or fixing Warcraft III 1.27a / KKWE 3D
  hero or unit character models (.mdx), 3D portraits (*_Portrait.mdx), and matching 64x64
  BTN/DISBTN icons, especially anime or stylized characters converted from CC0 VRM/glTF via
  headless Blender to MDX800.
---

# War3 1.27a Anime & High-Quality Character Model Pipeline (VRM / Blender -> MDX800)

Use this workflow instead of assembling primitive spheres/cones by hand whenever building or upgrading a Warcraft III 1.27a hero/unit model.

## Architecture & Budget Targets

- **Preferred pipeline**: CC0 VRM / glTF character mesh -> headless **Blender 3.4.1 Python script** (decimation, rest-pose adjustment, skeletal animation baking, UV-isolated texture restyling, luminous accessory attachment) -> binary **MDX800** exporter (reference: `docs/py/build_vrm_astral_maiden.py`).
- **Performance budget**: Main hero `4,500–6,500` triangles (`~180–240 KB`), keeping multiplayer combat stutter-free.
- **Separate 3D portrait**: Export a dedicated `<Hero>_Portrait.mdx` bust with higher eye detail, a `CAMS` close-up camera, and a clean backdrop.
- **Portrait-derived icons**: Render `64x64` `BTN*.blp` and `DISBTN*.blp` directly from the portrait render so the 3D model, portrait, and command-card icons stay 100% cohesive.

## Mandatory War3 Unit Structures

1. **Sequences (`SEQS`)**: `Stand`, `Walk`, `Attack`, `Spell`, `Spell Channel` (channeling/ult wing unfurl), `Death`, `Decay`.
2. **Attachment Points (`ATCH`)**: `Origin Ref`, `Chest Ref`, `Overhead Ref`, `Head Ref`, `Weapon Ref`.
3. **Collision Shape (`CLID`)**: Always emit a `CLID` collision sphere/box—without it, players cannot click-select the hero in-game.
4. **Glowing accessories**: Wings, halos, and forehead gems must use `MTLS FilterMode.AddAlpha (4)` (never `Additive (3)`).

## H012 and shared sword geometry

- `docs/py/build_shunguang.py` reuses the Victoria extract. Edit the procedural library in `docs/py/shunguang_sculpt.py` to regenerate the Blender file and mesh cache together. Inspect both base and Alternate sequences, including transitions back after E.
- Check the central blade silhouette at gameplay scale with glow isolated, then restore the aura. Preserve differences between heavy and light silhouettes. Keep the hero attachment, bone weights and animation intact during mesh replacements.
- See [asset rebuild scope](../../../docs/特效与模型制作规范.md) for the difference between rebuilding an individual effect, a hero and all sword meshes.

## Common Pitfalls to Avoid

1. **Anime face / bangs z-fighting**: Keep bangs and eyelash alpha clean (`Transparent (1)` or ordered `Blend (2)`) so black fringes never occlude irises/highlights.
2. **Texture recolor bleed across UV islands**: Strictly isolate skin, hair, outfit, and metal-trim materials/UV regions before hue-shifting so thighs/arms never sample gold trim and turn bright yellow.
3. **Headgear / tiara occluding eyes in Ult pose**: Keep forehead crowns small and seated on the hairline in `Spell Channel`; never scale oversized pods over the brow.
4. **Stiff T-pose or arm-hair clipping**: Bake graceful A-pose arms for `Stand`/`Walk` and raised casting arms for `Spell Channel`, sweeping twin-tails/long hair clear of shoulders.
5. **Exact head/beam anchor synchronization**: Record the scaled model's actual forehead height (e.g. `126` at `usca=1.15`) so Lua beam skills anchor cleanly at the crown without clipping the face.

## Validation Checklist

1. Render a 4-panel preview (`Front 3/4 Stand`, `WC3 Isometric View`, `Ult Channel`, `3D Portrait Close-up`) to `docs/art/`.
2. Run strict visual QA (delegate to a read-only `research` subagent in long sessions) inspecting eyes/face clarity, limb weights, hair/outfit shading, accessory alignment, and portrait framing.
3. Verify both `<Hero>.mdx` and `<Hero>_Portrait.mdx` parse cleanly with `war3-model` (`Version === 800`), verify all `.blp` headers are `BLP1`, sync object data (`war3map.w3u` / `war3map.w3a`), and run `python docs/py/build_map.py` + `python docs/py/check_resource_imports.py`.
