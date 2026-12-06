---
name: war3-kkwe-3d-beam-skill
description: >-
  Use this skill when implementing or debugging Warcraft III 1.27a / KKWE Lua hero skills involving
  3D aimed/aerial sweeping laser beams (EXEffectMat*), flying/channeling ultimates (ANcl), instant
  blinks, native ability cooldowns (war3map.w3a / acdn), shields, or hitting native engine summons
  and spell-immune enemies.
---

# KKWE 1.27a 3D Beam, Channeling Ult & Native Cooldown Engineering

Follow these verified engine laws whenever scripting hero abilities, 3D aimed beams, blinks, shields, or summon-safe targeting in KKWE 1.27a (Lua 5.3.6).

## 1. 3D Directed Beam Matrix Order (`scripts/xg/effect.lua`)

KKWE/YDWE `C33Matrix` uses **left-multiplication** (`M = T_call * M`). Model all directional beams/projectiles along local **`+X`** and ALWAYS transform in this exact order:

```lua
EXEffectMatReset(fx)
EXSetEffectSize(fx, 1.0)             -- Reset uniform scale to 1.0 before MatScale (prevents double-scaling!)
EXEffectMatScale(fx, sx, sy, sz)     -- sx = dist3D / MODEL_BASE_LEN; keep sy = sz = 1.0
EXEffectMatRotateY(fx, pitchDeg)     -- Positive pitch = downward tilt: math.deg(math.atan(srcZ - dstZ, horizDist))
EXEffectMatRotateZ(fx, yawDeg)       -- World yaw in DEGREES (0..360, not radians)
```

- **Never swap `RotateY` and `RotateZ`** (breaks angled trajectories across 360 degrees).
- **Terrain Z**: Add `Bridge.Effect.getTerrainZ(x, y)` to both beam origin Z and ground impact Z for accurate visual landing. **NEVER feed `GetLocationZ` into damage, range, or gameplay decisions** (can differ across clients and desync multiplayer).
- Keep Lua's `BEAM_BASE_LEN` strictly equal to the `.mdx` geometry length along `+X` so the beam tip lands within `< 2` units of the ground impact effect.

## 2. Channeling / Aerial Ultimates (Zero Leak + `ANcl` Keepalive)

- **Single-handle reuse**: Allocate persistent handles once on cast (e.g. beam + ground impact + foot aura = 3 handles), then update every `0.05s` via `move` + `setTransform` only. Destroy all handles and restore `flyHeight = 0` on completion, caster death, or room transition.
- **Sweeping ground trail**: Spawn a lightweight timed wake effect (e.g. `AstralBeamWake.mdx`) every `0.15s` along the impact trajectory to carve continuous scorch & shockwave ripples.
- **`ANcl` animation keepalive**: `ANcl` abilities reset unit animation to `stand` right after their `Ncl1` follow-through (`~0.14–0.18s`). Re-assert `Bridge.Unit.setAnimation(unit, "spell channel")` around `0.20s` (frame 4 of a `0.05s` timer) and periodically thereafter so wings/casting poses stay active.

## 3. Native Cooldowns, Blinks & Refreshing Shields

1. **Never move the caster with `SetUnitPosition` inside `EVENT_PLAYER_UNIT_SPELL_EFFECT`**:
   - Calling `SetUnitPosition(caster, x, y)` synchronously during `SPELL_EFFECT` cancels the cast order before War3 starts `ANcl`'s cooldown.
   - Always clamp blink destinations to the walkable arena and call **`Bridge.Unit.setXYKeepOrder(caster, x, y)`** (`SetUnitX` + `SetUnitY`).
2. **Never call `DzSetUnitAbilityCool(u, id, cd, nil)` during cast**:
   - Passing `nil` as `maxCool` wipes War3's native cooldown to `0`. Let `war3map.w3a` `acdn` run naturally (verify `alev = 1` and `acdn > 0` for every hero skill).
   - When CDR or room clear reduces cooldowns, schedule a deterministic timer calling `Bridge.Unit.resetAbilityCooldown(u, abilId)` (`UnitRemoveAbility + UnitAddAbility`).
   - Keep Lua-side cooldown validation enabled (e.g. `0.25s` tolerance on `fromNative = true`) as a second lock against 0-CD exploits.
3. **Shields refresh and expire—never stack infinitely**:
   - Route all shields through a single helper using `math.max(curShield, newAmount)` and `math.max(curRemain, durSec)`, decaying `shieldRemain` to `0` in `tick(dt)`.

## 4. Summon-Safe & Spell-Immunity-Safe Targeting

- Always collect spell/synergy/AI targets as the deduplicated union of `Entity.listByTag("enemy")` AND `Bridge.Unit.enumInRange(...)` (alive, non-structure, hostile), sorted deterministically by `Bridge.Unit.handleId` so native engine summons always take skill damage in deterministic order.
- Route magical skill damage through `DAMAGE_TYPE_ENHANCED` (instead of `DAMAGE_TYPE_MAGIC` which deals 0 to spell-immune units), avoid placing spell-immune units (like `ninf` Infernal) in normal mob pools, and strip `ACmi / Amim / ACm2 / ACm3` on spawned mobs.

## Verification

Add positive and negative tests in `tests/*_spec.lua` verifying: 3D beam tip convergence across 360 degrees (`err < 2.0`), zero handle leaks on mid-beam abort, `fromNative = true` cooldown enforcement, shield refresh + expiration, and damage to unregistered native summons. Run `python docs/py/check_gameplay.py`.
