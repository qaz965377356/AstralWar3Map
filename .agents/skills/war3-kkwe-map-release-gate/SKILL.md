---
name: war3-kkwe-map-release-gate
description: >-
  Use this skill when auditing multiplayer synchronization, checking KKWE Lua 5.3.6 compatibility
  or 5-layer architecture boundaries, verifying MDX800/BLP1/imp.ini resource closure, packing a
  .w3x map with w3x2lni, or running full pre-release verification gates.
---

# War3 / KKWE Map Sync Audit, Packing & Release Gate

Run this end-to-end verification and packing runbook before handing off any gameplay, UI, asset, or balance change in a KKWE 1.27a Lua map.

## 1. Static & Multiplayer Sync Audit

Before packing, confirm zero violations of these sync and compatibility rules:
- **Five-layer unidirectional boundary**: `L0 xg` -> `L0.5 bridge` -> `L1 core` -> `L2 systems/ui_core` -> `L3 modes/modules/ui`. Never edit `map/scripts/` directly (it is a build mirror of `scripts/`).
- **KKWE Lua 5.3.6 syntax**: No `bit32`, bare `unpack` (use `table.unpack`), `setfenv`, or Lua 5.4+ `<const>`/`<close>`.
- **Player 1 is `pid = 0`**: Never treat `0` as falsy/invalid.
- **Deterministic iteration**: Any loop affecting hit order, targeting, loot, draft rolls, or rewards must iterate an ordered array or sort by `Bridge.Unit.handleId` (never raw `pairs`).
- **Synced RNG & UI**: Combat crits and draft/loot rolls must route through synced `Bridge.Random` (never raw `math.random` in local branches). UI clicks travel via `UiSync.request`; `GetLocalPlayer()` branches are strictly visual/audio only.
- **Debug/Archive guards**: Local file fallback and `-meta_win` / `-meta_reset` are strictly restricted to single-player `DEBUG_MODE`.

## 2. Full Build & Automated Gate Sequence

Run from the repository root. Check the [Python environment](../../../docs/工具链与环境配置指南.md#美术门禁环境预检) first and report skipped suites.

1. **Build & pack map (runs gameplay, layer, Lua 5.3.6, terrain, balance & UI suites, syncs `imp.ini`, mirrors `scripts/`, packs `.w3x`)**:
   ```powershell
   python docs/py/build_map.py
   ```
2. **Verify asset closure (`imp.ini` <-> `.mdx` / `.blp`)**:
   ```powershell
   python docs/py/check_resource_imports.py
   ```
3. **Parse MDX800 with `war3-model` and audit materials separately.** The Node check below reads model versions. Use the Python audit to reject MTLS mode 3, review warnings, and verify intended glow layers use MTLS mode 4. PRE2 has its own filter modes.
   ```powershell
   python tools/vfx_studio/vfx_audit.py --strict-vfx
   node -e "const fs=require('fs'),path=require('path');const wm=require('./tools/vfx_toolkit/node_modules/war3-model');let cnt=0;function walk(d){for(const e of fs.readdirSync(d,{withFileTypes:true})){const p=path.join(d,e.name);if(e.isDirectory())walk(p);else if(e.name.toLowerCase().endsWith('.mdx')){const b=fs.readFileSync(p);const m=wm.parseMDX(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));if(m.Version!==800)throw new Error('Bad version '+p);cnt++;}}}walk('map/resource');console.log('ALL_MDX_OK count='+cnt);"
   ```
4. **Verify ALL `.blp` headers (`BLP1`) and `.w3x` header (`HM3W`) + mirror parity**:
   ```powershell
   python -c "import pathlib,hashlib;blps=list(pathlib.Path('map/resource').rglob('*.blp'));bad=[str(p) for p in blps if p.read_bytes()[:4]!=b'BLP1'];assert not bad,bad;w1=pathlib.Path('AstralSpire.w3x').read_bytes();w2=pathlib.Path('map.w3x').read_bytes();assert w1[:4]==b'HM3W' and w1==w2;print('BLP1_OK',len(blps),'W3X_OK',len(w1),hashlib.sha256(w1).hexdigest()[:12])"
   ```
5. **Run 20x headless determinism/stability stress test**:
   ```powershell
   python -c "import subprocess,shutil;lua=shutil.which('lua') or 'lua';[subprocess.run([lua,'tests/astral_spire_spec.lua'],check=True,stdout=subprocess.DEVNULL) for _ in range(20)];print('STABILITY_20X_OK')"
   ```
6. **Verify Live-Lua UI Studio full scene layout audit & offscreen visual QA (mandatory for any UI change)**:
   ```sh
   python3 tools/ui_studio/test_ui_studio.py
   python3 tools/ui_studio/render_preview.py --native-hud --aspect 4:3 --out /tmp/ui_qa_43
   python3 tools/ui_studio/render_preview.py --native-hud --aspect 16:9-stretch --out /tmp/ui_qa_169
   ```
   Confirm `luaErr=0`, `auditErr=0`, `auditWarn=0` across all rendered scenes and visually inspect the rendered PNGs before handoff.

## 3. Handoff Report Template

For visual changes, include the [combat camera review](../../../docs/通用框架规范与新图工作流.md#战斗视角联合验收). Link the fixed-camera evidence for the affected assets. Report offline, studio and client results separately, including any untested combinations.

Always conclude with:
1. Goal design / exact changes & preserved invariants.
2. Actual commands run with real outputs (never fabricated).
3. Concrete Windows KKWE single-player and 2-client LAN verification checklist.
