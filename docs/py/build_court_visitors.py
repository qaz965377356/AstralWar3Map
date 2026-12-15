"""Adapt the two ambient court visitors from the local workshop vault."""
import subprocess
from pathlib import Path

import add_astral_maiden_obj as units

ROOT = Path(__file__).resolve().parents[2]
VISITORS = (
    ("nDoe", "灵鹿·狄安娜", "Saga044", 174, 0.83),
    ("nFox", "天狐空幻", "Saga156", 158, 0.87),
)

# Restrict automatic animation selection to the ambient loops. Keep the rig,
# global sequences and original keyframe times intact.
ADAPT = r"""
const fs = require('fs');
const wm = require('./tools/vfx_toolkit/node_modules/war3-model');
const out = 'map/resource/visitors/';
fs.mkdirSync(out, {recursive:true});
for (const id of process.argv.slice(1)) {
    const b = fs.readFileSync('assets/heroes/SpireHero_' + id + '.mdx');
    const m = wm.parseMDX(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
    if (m.Version !== 800) throw Error(id);
    m.Sequences = ['Stand', 'Walk'].map(name => {
        const seq = m.Sequences.find(s => s.Name === name && !s.NonLooping);
        if (!seq || seq.Interval[1] <= seq.Interval[0]) throw Error(id + name);
        return seq;
    });
    for (const e of m.ParticleEmitters2) {
        if (typeof e.EmissionRate !== 'number') throw Error(e.Name);
        e.EmissionRate = Math.max(1, Math.round(e.EmissionRate * 0.25));
    }
    for (const t of m.Textures) {
        if (!t.Image && t.ReplaceableId) continue;
        const name = t.Image.split('\\').pop();
        if (!/^SpireTex_Heroes_\d+\.blp$/i.test(name)) throw Error(t.Image);
        const tex = fs.readFileSync('assets/textures/heroes/' + name);
        if (tex.toString('ascii',0,4) !== 'BLP1') throw Error(name);
        t.Image = 'visitors\\' + name;
        fs.writeFileSync(out + name, tex);
    }
    fs.writeFileSync(out + id + '.mdx', Buffer.from(wm.generateMDX(m)));
}
"""


def build():
    version, tables = units.parse_w3u(units.W3U_PATH.read_bytes())
    for rawcode, name, model, speed, scale in VISITORS:
        entry = next((e for e in tables[1] if e["cust"] == rawcode), None)
        if entry is None:
            entry = dict(orig="hfoo", cust=rawcode, mods=[])
            tables[1].append(entry)
        fields = dict(unam=name, umdl=rf"visitors\{model}.mdx", uabi="Aloc,Avul",
                      umvt="foot", umvs=speed, usca=scale, ucol=0., uacq=0.,
                      uaen=0, ufoo=0, usid=0, usin=0, usnd="", upoi=0)
        if entry["orig"] != "hfoo" or any(k == "umdl" and v != fields[k]
                                         for k, _, v, _ in entry["mods"]):
            raise ValueError(f"Unit ID already in use: {rawcode}")
        for field, value in fields.items():
            kind = 2 if field in ("ucol", "uacq") else {str: 3, float: 1, int: 0}[type(value)]
            units.set_u_mod(entry["mods"], field, value, vt=kind)
    subprocess.run(["node", "-e", ADAPT, *(v[2] for v in VISITORS)], cwd=ROOT, check=True)
    units.W3U_PATH.write_bytes(units.encode_w3u(version, tables))


if __name__ == "__main__":
    build()
