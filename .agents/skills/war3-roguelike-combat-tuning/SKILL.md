---
name: war3-roguelike-combat-tuning
description: >-
  Use this skill when designing or balancing roguelike dungeon combat mechanics, 3-choice draft
  pools (relics, tactical mechanism blessings, cursed contracts, hero awakenings), elite affixes,
  Boss multi-phase mechanics, or AI partner tankiness/healing/dodge tuning in Warcraft III maps.
---

# War3 Roguelike Combat Mechanics, 3-Choice Draft & AI Partner Balance

Use this workflow when expanding roguelike build variety, adding interactive room/Boss mechanics, or tuning AI companion survivability and combat curves.

## 1. Multi-Type 3-Choice Draft Architecture

Avoid monotonous flat-stat 3-choice pools. Structure drafts across rotating distinct pools:
1. **Core Relics / Items Pool**: Stat foundations, set synergies, and passive triggers.
2. **Tactical Mechanism & Cursed Contract Pool** (e.g. `spire_tactical`): Build-defining rules that actively modify combat via `EventBus` hooks (`ON_DAMAGE_PRE`, `ON_DAMAGE_POST`, `ON_SPELL_CAST`, `ON_UNIT_KILL`, defense watch, periodic tick):
   - *Active mechanisms*: chain lightning/prism bounce on cast, low-HP execution bonus, on-kill nova explosion, orbiting blades, kill-to-shield, boss-slayer amp, mana-cost reduction.
   - *High-risk / high-reward cursed contracts*: Glass Cannon (`+42%` dmg dealt / `+25%` dmg taken), Overclock (CD reduction at HP cost on cast), Thorns reflection.
3. **Hero Skill Awakenings**: Per-hero bespoke upgrades modifying Q/W/E/R behavior directly.

**Rule**: Every single blessing/affix key in config MUST have a verified runtime handler and a test case—never leave dead config keys or mismatched field names (`affix.key` vs `affix.id`).

## 2. Interactive Room Events, Elite Affixes & Boss Phases

- **Per-floor interactive room mechanics** (activate one per combat room, always tracked for clean room-exit destruction):
  - Beneficial zones (e.g. Mana/CDR Fountain circle, Shield Charging Pylon),
  - Movement-reward pickups (e.g. Power Resonance Orb granting timed amp + shield),
  - Shared telegraph hazards (e.g. Sky Lightning rings damaging both careless players and lured enemies).
- **Elite affixes**: Verify every configured affix key (`furious`, `swift`, `tough`, `elementshield`, `thorns`, `regenaura`) applies real combat effects on spawn / hit / tick.
- **Boss HP-threshold phase mechanics**:
  - E.g. at `<= 60%` HP, spawn 2 destructible Resonance Cores granting the Boss high damage reduction (`45%`) while alive.
  - Breaking all cores immediately triggers a rewarding burst window (`BuffManager.apply(..., { pausesUnit = true })` stun + `+35%` vulnerability + party recovery).
  - Always clean up leftover cores, zones, effects, and timers on room clear or reset.

## 3. Keeping AI Partners Helpful Yet Mortal

To prevent unkillable AI teammates that solo the map:
- Cap AI effective HP relative to the human hero via `aiScale` (`hp`, `armor`, `healPower`, `floorGrowth`) and assert `ai.ehp / hero.ehp` stays within `[0.75, 1.55]` in headless balance tests (`tests/spire_balance_spec.lua`).
- Dampen AI self-heal and self-shield multipliers (e.g. `* 0.55`) and enforce shield refresh + expiration (never additive stacking).
- **Forbid AI teleport cheats**: Never dodge Boss telegraphs with instant `Bridge.Unit.setXY`; issue real movement orders (`issueSafeMove`) so AI takes authentic risk like a human teammate.

## Verification

1. Add headless unit tests covering: tactical draft rolling, mechanism hook execution, room mechanic activation/cleanup, Boss core phase spawn + stagger pause on destroy.
2. Run `python3 tools/damage_calc/cli.py verify` and `python3 tools/damage_calc/cli.py compare --floor 10 --target boss` to verify 0 formula drift across all registered heroes, reactions, and damage hooks.
3. Run `python3 docs/py/check_gameplay.py` and verify 1–25F TTK, anti-oneshot, equipment weight share, AI EHP/DPS share bounds, and `test_damage_calc.py` all pass.
