---
name: war3-anime-vrm-model
description: >-
  Use this skill when creating, upgrading, re-skinning, or fixing Warcraft III 1.27a / KKWE 3D
  hero or unit character models (.mdx), 3D portraits (*_Portrait.mdx), and matching 64x64
  BTN/DISBTN icons, especially anime or stylized characters converted from CC0 VRM/glTF via
  headless Blender to MDX800.
---

# War3 1.27a high-detail character masters and MDX800 export

Start with an authorized master, character-specific mesh or VRM/Blender scene. Preserve the accepted game assets and record their hashes before changing the exporter.

## 高精母版 → 分部件减面 → 骨架重定向与动作烘焙 → War3 标准件注入 → 像素与动作双门禁

Read the [pipeline recipe and budgets](../../../docs/角色独立建模与动作工作流.md#高精母版到-mdx800). The Python modules live under `docs/py`. Use [H012](../../../docs/py/import_d7rs_shunguang.py) as an adapter example. Keep character-specific pose fixes and contact times in the adapter.

1. Declare `Part` and `HeroPlan` in `hero_asset_pipeline.py`. Use KMTF for UV-compatible texture swaps, GEOA for different geometry, and local BLP1 paths. Verify shared UV and index buffers on the masters. Single-form parts have no alternate texture or form flag.
2. Use `hero_mesh_optimizer.allocate_budget`, `optimize_part_mesh` and `summarize_budget` for face, fringe, body and accessories. Check actual counts after skinning. Install `meshoptimizer==0.2.30a0` in a virtual environment outside the repository only for over-budget pieces. Keep UV seams and skin IDs separate.
3. Use `hero_rig_retarget.calibrate` on bind-pose soles and a reference joint. Align +X forward, +Z up and Z=0 ground. Use `Rig` and `BoneMap` for 24–40 runtime bones, 1–4 distinct equal influences and at most 255 groups per Geoset. Reject cycles and missing ancestors.
4. Use `hero_motion_bake.bake_motion` with local XYZ degrees and integer milliseconds. Pin native `udp1`/`ucpt` contacts in seconds and supply local millisecond overrides for Lua handoffs. Check quaternion signs and loop seams, strip root XY and retain intentional vertical motion. Use `extract_clip` for the echo.
5. Call `HeroPipeline(...).build()` before `export(map_dir)`. It runs `hero_mdx_finalize.inject_standard_parts`, `finalize_mdx`, independent portrait motion, CAMS rendering and BTN/DISBTN generation. Verify animated MODL/SEQS/GEOS bounds, file budgets, texture closure and `imp.ini` after export.
6. Run `python tools/vfx_studio/test_vfx_studio.py TestHeroAssetPipeline` and the full gameplay gate. Compare fixed-camera eyes, fringe, profile, Alternate and portrait pixels. Check planted feet, contact, handoff, echo and death from the exported MDX. Record offline and in-client results separately.

## Architecture & Budget Targets

- **Distinct characters and turnaround-based rebuilds**: Follow [角色独立建模与动作工作流](../../../docs/角色独立建模与动作工作流.md). Compare existing silhouettes with `python docs/py/preview_character_face.py --roster`. Measure each character's profiles, build a dedicated mesh and rig, and inspect the unit face at fixed angles separately from the portrait camera. Astra's `sculpt()` and `rig()` illustrate the process. Recalibrate anatomy and timing per character.
- **Texture isolation and anatomy**: Fit width and depth independently at hips, thigh, knee, calf and ankle. Unwrap cylindrical surfaces by angle with duplicated seams. Sample only hair from dedicated hair sheets, scale V by strand length, and reserve separate UV islands for skin, embroidery and hardware. Test exported triangle UV bounds and limb profiles. Run `python docs/py/preview_character_details.py --before <old-resource-root>` for fixed-camera comparisons. Adjust VIEWS for other models and check moving poses, transformations and echoes.
- **Existing VRM pipeline**: CC0 VRM / glTF character mesh -> headless **Blender 3.4.1 Python script** (decimation, rest-pose adjustment, skeletal animation baking, UV-isolated texture restyling, luminous accessory attachment) -> binary **MDX800** exporter (reference: `docs/py/build_vrm_astral_maiden.py`).
- **Performance budget**: Main hero `4,500–6,500` triangles (`~180–240 KB`), keeping multiplayer combat stutter-free.
- **Separate 3D portrait**: Export a dedicated `<Hero>_Portrait.mdx` bust with higher eye detail, a `CAMS` close-up camera, and a clean backdrop.
- **Portrait-derived icons**: Render `64x64` `BTN*.blp` and `DISBTN*.blp` directly from the portrait render so the 3D model, portrait, and command-card icons stay 100% cohesive.

## Mandatory War3 Unit Structures

1. **Sequences (`SEQS`)**: `Stand`, `Walk`, `Attack`, `Spell`, `Spell Channel` (channeling/ult wing unfurl), `Death`, `Decay`.
2. **Attachment Points (`ATCH`)**: `Origin Ref`, `Chest Ref`, `Head Ref`, `Overhead Ref`, `Weapon Ref`, `Hand Left Ref`, `Hand Right Ref`.
3. **Collision Shape (`CLID`)**: Always emit a `CLID` collision sphere/box—without it, players cannot click-select the hero in-game.
4. **Glowing accessories**: Wings, halos, and forehead gems must use `MTLS FilterMode.AddAlpha (4)` (never `Additive (3)`).

## Image-based modeling and motion delivery

1. Read [从图像到技能动作的交付流程](../../../docs/角色独立建模与动作工作流.md#从图像到技能动作的交付流程). Align the front, profile and rear views. Label inferred details separately from user references. Use a per-character section table for the pelvis, ribcage and limbs. Inspect the profile in motion, including the waist seam and the far thigh.
2. Use the same pivots and MDX800 matrix-group weights for the editable scene and the game mesh. Blend joint rings, parent hands and attachments to the correct wrist, and solve the supporting legs in model units at the intended speed and scale. Bake local keys, quaternion continuity and secondary motion offline. Inspect idle, both sides of a stride, windup, contact and recovery.
3. Check native ucpt, udp1, aani and Ncl1, Lua cast, hit and cancellation times, and VFX events before assigning clip names. Verify the player pre-roll and AI direct cast separately. Do not restart the native clip at SPELL_EFFECT. Test the pose at handoffs and protect late callbacks against newer casts. Keep root motion distinct from in-game displacement.
4. Compare actor-only poses with a simultaneous real Lua replay. Check for sliding feet, body intersections and discontinuity at release. Include negative tests for stale callbacks and alternate forms. See [H012 motion](../../../docs/py/shunguang_motion.py), [pose checks](../../../docs/py/preview_shunguang_motion.py), and [skill replay](../../../docs/py/preview_shunguang_skills.py). Rebuild object data when aani changes. Keep these scripts and the exported Blender scene, portrait, echo, icons and game assets in sync.

## H012 and shared sword geometry

- `python docs/py/import_d7rs_shunguang.py --dry-run` validates the two read-only masters. Use `--output "$env:TEMP\H012-review"` for a separate map tree. Compare all 16 files to the accepted assets. The live `python docs/py/build_shunguang.py --hero-only` uses this importer. Only `--legacy-sculpt` uses the older sculpt and Blender export. Inspect both forms and transitions back after E.
- H012 has 6,081 triangles and 24 bones. Its dual-form hero, standalone portrait and echo must stay below 376, 448 and 240 KiB respectively. Keep the shared 280 KiB advisory visible. Never loosen other heroes’ limits to accommodate this asset.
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
