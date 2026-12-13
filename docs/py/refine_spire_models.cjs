// Final MDX800 pass after the per-hero builders. Re-running replaces the ornament in place.
const fs = require('node:fs');
const path = require('node:path');
const war = require('../../tools/vfx_toolkit/node_modules/war3-model');
const root = path.resolve(__dirname, '../../map/resource');
const f32 = values => new Float32Array(values);
const track = pairs => ({
    LineType: 1, GlobalSeqId: null,
    Keys: pairs.map(([Frame, value]) => ({Frame, Vector: f32([value])})),
});

function sample(keys, frame) {
    const i = keys.findIndex(k => k.Frame >= frame);
    if (i < 0) return keys.at(-1).Vector[0];
    if (!i) return keys[0].Vector[0];
    const a = keys[i - 1], b = keys[i];
    return a.Vector[0] + (b.Vector[0] - a.Vector[0]) * (frame - a.Frame) / (b.Frame - a.Frame);
}

// War3 samples tracks inside each sequence. A single key outside Stand cannot hold its
// brightness there. Keep the artist's peaks, delays and scrolling beam pulses intact.
function easeTrack(alpha, seq) {
    if (!alpha?.Keys || alpha.GlobalSeqId != null || alpha.LineType !== 1) return;
    const keys = alpha.Keys;
    const out = new Map(keys.map(k => [k.Frame, k.Vector[0]]));
    for (const {Name, Interval:[lo,hi]} of seq) {
        if (!out.has(lo)) out.set(lo, sample(keys, lo));
        if (!out.has(hi)) out.set(hi, sample(keys, hi));
        if (Name === 'Stand') continue;
        const frames = [...out.keys()].filter(t => t >= lo && t <= hi).sort((a,b) => a-b);
        if (frames.length >= 5) continue;
        for (let j = 1; j < frames.length; ++j) {
            const a = frames[j-1], b = frames[j];
            if (b - a < 35 || Math.abs(out.get(b)-out.get(a)) < .08) continue;
            for (const u of [.2,.4,.6,.8]) {
                out.set(Math.round(a + u*(b-a)), out.get(a)+(out.get(b)-out.get(a))*u*u*(3-2*u));
            }
        }
    }
    alpha.Keys = track([...out].sort(([a],[b]) => a-b)).Keys;
}

function polish(m, file) {
    // Preserve translucent edges on crossed plume planes and six overlapping meteor impacts.
    if (file === 'WhaleGeyserPlume.mdx') {
        for (const k of m.Materials[1].Layers[0].Alpha.Keys) k.Vector[0] = Math.min(.31,k.Vector[0]);
    }
    if (file === 'JinhsiNuclearBurst.mdx') m.Materials[1].Layers[0].Alpha=.33;
    for (const anim of m.GeosetAnims) easeTrack(anim.Alpha, m.Sequences);
    for (const mat of m.Materials) for (const layer of mat.Layers) easeTrack(layer.Alpha, m.Sequences);
    for (const p of m.ParticleEmitters2) {
        p.Alpha[2] = 0;
        if (/CoreFlash|Geyser4x4|ImpactFireball|MeteorTrailFire|RadialBlast4x4/.test(p.Name)) {
            p.Alpha[0] = Math.min(115,p.Alpha[0]);
            p.Alpha[1] = Math.min(118,p.Alpha[1]);
        }
        if (!p.Squirt && p.LifeSpan > .36) {
            p.Alpha[0] = Math.min(p.Alpha[0], p.FilterMode === 0 ? 62 : 85);
            p.Time = .28;
        }
        if (!p.Squirt && p.EmissionRate.Keys) {
            for (const k of p.EmissionRate.Keys) k.Vector[0] = Math.min(56, k.Vector[0]);
        }
    }
}

const styles = {
    // Local-space curves swoop out behind the shoulders. Avoid the face and weapon anchors.
    SwordImmortal: {color:[.28,1,.74], height:68, spread:36, drop:25, waves:1, eye:85, fov:.71},
    AstralMaiden: {color:[.48,.76,1], height:79, spread:45, drop:20, waves:2, eye:102, fov:.55},
    DeepSeekWhale: {color:[.18,.83,1], height:42, spread:47, drop:24, waves:1.5, eye:73, fov:.54},
    Jinhsi: {color:[1,.78,.28], height:76, spread:32, drop:34, waves:2.5, eye:102, fov:.55},
};

// Retain Spell Slam. Give the sword rain its own raised-arm wind-up, then stagger
// the five flying blades out and back over the delayed waves of the ultimate.
function swordChannel(m) {
    if (m.Sequences.some(s => s.Name === 'Spell Channel')) return;
    const slam = m.Sequences.findIndex(s => s.Name === 'Spell Slam');
    const start=20666, end=start+1480;
    m.Sequences.push({...m.Sequences[slam], Name:'Spell Channel', Interval:new Uint32Array([start,end])});
    for (const g of m.Geosets) g.Anims.push(g.Anims[slam]);
    for (const b of m.Bones) {
        for (const name of ['Rotation','Translation','Scaling']) {
            const channel=b[name];
            if (!channel || channel.GlobalSeqId != null) continue;
            const source=channel.Keys.filter(k=>k.Frame>=9833 && k.Frame<=11000);
            if (!source.length) continue;
            const blade=/FlySword(\d)/.exec(b.Name);
            const delay=blade ? Number(blade[1])*68 : 0;
            const target=source.map(k => ({
                Frame: start+Math.round((k.Frame-9833)*(1050+delay)/1167),
                Vector:k.Vector
            }));
            if (blade && name==='Translation') {
                const sign=Number(blade[1])%2 ? 1:-1;
                target[1].Vector=f32([12,sign*12,24+Number(blade[1])*4]);
            }
            target.push({Frame:end,Vector:source[0].Vector});
            channel.Keys.push(...target);
        }
    }
    for (const g of m.GeosetAnims) {
        if (g.Alpha.Keys) g.Alpha.Keys.push(...track([[start,1],[end,1]]).Keys);
    }
}

function ornament(m, style) {
    const {color,height,spread,drop,waves} = style;
    const vertices = [], faces = [], uv = [];
    const chest = m.Bones.find(b => b.Name.endsWith('Chest')).ObjectId;
    for (const side of [-1,1]) {
        const base = vertices.length / 3;
        for (let j=0; j<=32; j++) {
            const t=j/32, bend=Math.sin(Math.PI*t);
            const y=17+(spread-17)*Math.sin(t*2.2)+5*Math.sin(Math.PI*waves*t);
            const z=height+9*Math.sin(2*Math.PI*t)-drop*t;
            const x=-11-18*t-4*Math.sin(waves*Math.PI*t);
            for (const sign of [-1,1]) {
                vertices.push(x,side*(y+sign*(.65+bend*1.50)),z+sign*(.55+bend*1.27));
                uv.push(t, .5+.34*sign);
            }
            const k=base+2*j;
            if (j) faces.push(k-2,k-1,k,k,k-1,k+1);
        }
        // Faceted pendant at the end of each thread.
        const [x,y,z]=vertices.slice(-3), k=vertices.length/3;
        vertices.push(x,y,z+6, x,y,z-10);
        uv.push(.5,.12,.5,.88);
        for (let j=0;j<5;j++) {
            const a=j*Math.PI*2/5;
            vertices.push(x+3*Math.cos(a),y+3*Math.sin(a),z);
            uv.push(.13+.17*j,.5);
            faces.push(k,k+2+j,k+2+(j+1)%5,k+1,k+2+(j+1)%5,k+2+j);
        }
    }
    const image='common\\textures\\OpalFacet.blp';
    let id=m.Textures.findIndex(t => t.Image === image);
    if (id === -1) id=m.Textures.push({Image:image, ReplaceableId:0, Flags:0})-1;
    let mat=m.Materials.findIndex(a => a.Layers[0].TextureID === id);
    if (mat === -1) mat=m.Materials.push({PriorityPlane:1, RenderMode:1, Layers:[
        {FilterMode:4,Shading:145,TextureID:id,TVertexAnimId:null,CoordId:0,Alpha:.88}
    ]})-1;
    m.Materials[mat].RenderMode |= 1;
    let idx=m.Geosets.findIndex(g => g.MaterialID === mat);
    if (idx === -1) idx=m.Geosets.length;
    const normals=f32(vertices.map((_,i) => i%3===2?1:0));
    m.Geosets[idx]={...m.Geosets[0],Vertices:f32(vertices),Normals:normals,
        VertexGroup:new Uint8Array(vertices.length/3),Groups:[[chest]],TotalGroupsCount:1,
        TVertices:[f32(uv)],Faces:new Uint16Array(faces),MaterialID:mat,Unselectable:true,
        MinimumExtent:f32([-80,-70,0]),MaximumExtent:f32([0,70,105]),BoundsRadius:150};
    const alpha=[], rate=[];
    for (const s of m.Sequences) {
        const [start,end]=s.Interval, mid=Math.floor((start+end)/2);
        const spell=s.Name.startsWith('Spell'), death=s.Name==='Death';
        const off=death || /Dissipate|Decay|Portrait/.test(s.Name);
        const rest=off ? 0 : .50;
        alpha.push([start,death ? .5 : rest],[mid,off?0:spell?1:.76],[end,rest]);
        rate.push([start,off?0:4],[mid,off?0:spell?19:7],[end,off?0:4]);
    }
    m.GeosetAnims=m.GeosetAnims.filter(a => a.GeosetId!==idx);
    m.GeosetAnims.push({GeosetId:idx,Flags:2,Color:f32(color),Alpha:track(alpha)});
    const p=m.ParticleEmitters2[0];
    p.EmissionRate=track(rate);
    p.Alpha=new Uint8Array([0,190,0]);
    p.Time=.35;
    p.PivotPoint[0]=-18;
    p.PivotPoint[2]=height-8;
    m.PivotPoints[p.ObjectId]=p.PivotPoint;
}

let count=0;
for (const dir of ['astral','dafeiyu','dragonknight','jinhsi','ranger','swordimmortal','warlord']) {
    const folder=path.join(root,dir,'models');
    for (const file of fs.readdirSync(folder).filter(f=>f.endsWith('.mdx'))) {
        if (process.argv[2] && dir !== process.argv[2]) continue;
        if (process.argv.includes('--vfx-only') && file.startsWith('DeepSeekWhale')) continue;
        const dest=path.join(folder,file);
        const buf=fs.readFileSync(dest);
        const m=war.parseMDX(buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength));
        const style=styles[file.replace(/(_Portrait)?\.mdx$/,'')];
        if (file.startsWith('Jinhsi') && style) {
            // Tone the unlit base skin only. Eyelashes, iris highlights and hair use separate layers.
            const face = m.Geosets.findIndex(g => g.MaterialID === 0);
            m.Materials[0].RenderMode |= 1;
            let tint = m.GeosetAnims.find(g => g.GeosetId === face);
            if (!tint) {
                tint = {GeosetId:face, Alpha:1};
                m.GeosetAnims.push(tint);
            }
            tint.Flags=2;
            tint.Color=f32([.94,.895,.89]);
        }
        if (file.endsWith('_Portrait.mdx')) {
            const cam=m.Cameras[0];
            cam.TargetPosition[2]=style.eye;
            cam.FieldOfView=style.fov;
        } else if (style) {
            if (file === 'SwordImmortal.mdx') swordChannel(m);
            if (dir !== 'dafeiyu') ornament(m,style);
        } else {
            polish(m, file);
        }
        const result=war.generateMDX(m);
        const parsed=war.parseMDX(result);
        if (parsed.Version!==800 || parsed.Nodes.length!==m.Nodes.length) throw Error(dest);
        fs.writeFileSync(dest,Buffer.from(result));
        count++;
    }
}
console.log('Rebuilt hero, portrait and skill assets:',count);
