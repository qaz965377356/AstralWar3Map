// Crimson V2 has a single unparented bone and one animated layer per geoset.
// Edit the supplied binary, without executing the demo's generators or JASS.
const fs = require('fs');
const assert = require('assert');
const {parseMDX, generateMDX} = require('../../tools/vfx_toolkit/node_modules/war3-model');
const [name, cuts, part] = JSON.parse(process.argv[2]);
const bytes = fs.readFileSync(0);
const model = parseMDX(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length));
const [stand, death] = model.Sequences;
const [base, end] = stand.Interval;
assert(model.Version === 800 && stand.NonLooping && stand.Name === 'Stand' && death.Name === 'Death');
const points = cuts || [[0, 0], [end - base, end - base]];
const [stop, duration] = points.at(-1);
const start = points[0][0];
assert(start === 0 && stop === end - base, "The complete V2 animation must be retained");
stand.Interval[1] = base + duration;
death.Interval.set([base + duration + 100, base + duration + 200]);

// Sample at edit boundaries as well as the original keys. This preserves the
// pose across a speed change, including the hold immediately before release.
function sample(keys, t, rotation) {
    const j = keys.findIndex(k => k.Frame >= base + t);
    if (j <= 0) return keys[j < 0 ? keys.length - 1 : j].Vector.slice();
    const a = keys[j-1], b = keys[j];
    const u = (base + t - a.Frame) / (b.Frame - a.Frame);
    const flip = rotation && a.Vector.reduce((s,x,i) => s + x*b.Vector[i], 0) < 0;
    let v = a.Vector.map((x,i) => x*(1-u) + b.Vector[i]*u*(flip ? -1 : 1));
    if (rotation) {
        const length = Math.hypot(...v);
        v = v.map(x => x / length);
    }
    return v;
}

function edit(track, kind) {
    assert(track.LineType === 1 && track.GlobalSeqId === null);
    const times = new Set(points.map(p => p[0]));
    for (const k of track.Keys) if (k.Frame > base + start && k.Frame < base + stop)
        times.add(k.Frame - base);
    const keys = new Map();
    for (const t of [...times].sort((a,b) => a-b)) {
        const i = Math.max(1, points.findIndex(p => p[0] >= t));
        const [a, x] = points[i-1], [b, y] = points[i];
        const ms = Math.round(x + (t-a)*(y-x)/(b-a));
        const v = sample(track.Keys, t, kind === 'Rotation');
        if (kind === 'Translation' && name === 'Nightfall') {
            v[0] -= part === "Charge" ? -525 : 610;
        }
        keys.set(ms, {Frame: base + ms, Vector: v});
    }
    if (kind === 'Alpha') for (const Frame of death.Interval)
        keys.set(Frame, {Frame, Vector: new Float32Array([0])});
    track.Keys = [...keys.values()];
}

// The original cone showed a solid circular top in the steeper arena camera.
// Open its silhouette into twisting ink ribbons on the same descending bone.
function tearFunnel(geo) {
    const vertices = [], faces = [], uv = [];
    for (let j=0; j<19; j++) {
        const angle = j * 2*Math.PI/19;
        const length = 670 + 285*Math.cos(j*3.52) + (j%4)*85;
        for (let i=0; i<=9; i++) {
            const t=i/9;
            const radius = (24 + t*(193+117*Math.sin(j*2.57)) + t*t*175);
            const width = (.132 + (j%3)*.112)*Math.sin(Math.PI*t)**.62;
            const k = vertices.length/3;
            for (const side of [-1,1]) {
                const a = angle + .81*t + side*width + .15*Math.sin(6*t+j);
                vertices.push(radius*Math.cos(a),radius*Math.sin(a),t*length);
                uv.push(t, .5+side*.47);
            }
            if (i) faces.push(k-2,k-1,k+1,k-2,k+1,k);
        }
    }
    geo.Vertices = new Float32Array(vertices);
    geo.TVertices[0] = new Float32Array(uv);
    geo.Faces = new Uint16Array(faces);
    geo.Normals = new Float32Array(vertices.length);
    for (let i=2;i<vertices.length;i+=3) geo.Normals[i]=1;
    geo.VertexGroup = new Uint8Array(vertices.length/3);
}

const out = {Geosets: [], Materials: [], Bones: [], PivotPoints: [], Textures: []};
for (const [i, geo] of model.Geosets.entries()) {
    const mat = model.Materials[i], bone = model.Bones[i], layer = mat.Layers[0];
    assert(geo.MaterialID === i && geo.Groups[0][0] === i && bone.ObjectId === i &&
           bone.Parent === null && mat.Layers.length === 1 && [2,4].includes(layer.FilterMode));
    // Drop the screen-wide portrait and its two border strokes, leaving the battle visible.
    if (mat.PriorityPlane === 14 || mat.PriorityPlane === 15) continue;
    if (name === 'Nightfall') {
        // The flight stretches with target distance. The two seals stay round.
        const keys = bone.Translation.Keys;
        const x = keys[0].Vector[0], t = keys[0].Frame - base;
        const group = (x <= -490 && t < 2300) ? 'Charge' :
                      (t >= 2745 || x === 610) ? 'Impact' : '';
        if (group !== part) continue;
    }
    // The stage used a solid screen-sized rectangle. The original Shade
    // brush darkens the battleground without exposing the edge of that quad.
    const tex = mat.PriorityPlane === -7
        ? {Image: 'Crimson\\TEX\\Shade.tga', ReplaceableId: 0, Flags: 0}
        : model.Textures[layer.TextureID];
    edit(layer.Alpha, 'Alpha');
    for (const kind of ['Translation','Rotation','Scaling']) edit(bone[kind], kind);
    // Hold the atmospheric ring inside the teeth until contact. Its full diameter
    // is the outgoing wave, not a second danger zone.
    if (name === 'Eclipse' && mat.PriorityPlane === 2 && /(Corona|Veil)[.](tga|blp)$/.test(tex.Image)) {
        for (const track of [bone.Scaling, layer.Alpha]) {
            const contact = 1400;
            const after = contact + 182;
            const release = sample(track.Keys, after, false);
            const anchor = track.Keys.findIndex(k => k.Frame === base + contact);
            assert(anchor >= 0);
            track.Keys.splice(anchor+1, 0, {Frame: base + after, Vector: release});
            for (const key of track.Keys.slice(0, anchor+1)) {
                if (track === layer.Alpha) key.Vector[0] *= .42;
                else for (let axis=0; axis<2; axis++) key.Vector[axis] *= .39;
            }
        }
    }
    // Nightfall has three more orbiting strips in its original afterglow.
    // Narrow each vertex pair about its centreline, retaining its pitch and UVs.
    if (name === 'Nightfall' && mat.PriorityPlane === 16) {
        const v = geo.Vertices;
        assert(v.length % 6 === 0);
        for (let j=0; j<v.length; j+=6) {
            for (let axis=0; axis<3; axis++) {
                const i = j + axis;
                const inset = (v[i+3] - v[i]) * .32;
                v[i] += inset;
                v[i+3] -= inset;
            }
        }
        for (const k of bone.Scaling.Keys)
            for (let i=0; i<3; i++) k.Vector[i] = Math.min(k.Vector[i], 1.12);
    }
    // Keep the stabbing silhouette tall as two casts share the available floor space.
    if (name === 'Thorns' && mat.PriorityPlane === 3)
        for (const k of bone.Scaling.Keys) k.Vector[2] *= 1.65;
    if (name === 'Rupture' && mat.PriorityPlane === 3) {
        tearFunnel(geo);
        for (const k of bone.Scaling.Keys) {
            k.Vector[0] *= .78;
            k.Vector[1] *= .78;
            k.Vector[2] *= 1.48;
        }
    }
    // Let the dark rotating blades cut through the light between successive pulses.
    if (name === 'Judgment' && /Rays[.](tga|blp)$/.test(tex.Image))
        for (const k of layer.Alpha.Keys) k.Vector[0] *= .79;
    if (!out.Textures.includes(tex)) {
        assert(/^Crimson\\TEX\\[A-Za-z]+\.tga$/.test(tex.Image));
        tex.Image = tex.Image.replace(/\.tga$/, '.blp');
        out.Textures.push(tex);
    }
    layer.TextureID = out.Textures.indexOf(tex);
    const id = out.Geosets.length;
    geo.MaterialID = geo.Groups[0][0] = bone.GeosetId = bone.ObjectId = id;
    out.Geosets.push(geo);
    out.Materials.push(mat);
    out.Bones.push(bone);
    out.PivotPoints.push(bone.PivotPoint);
}
Object.assign(model, out, {Nodes: out.Bones});
model.Info.Name = name + part;
const data = generateMDX(model);
assert(out.Geosets.length && parseMDX(data).Geosets.length === out.Geosets.length);
process.stdout.write(Buffer.from(data));
