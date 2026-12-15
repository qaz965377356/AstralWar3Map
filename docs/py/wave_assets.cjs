// Prepare the selected project masters without changing the vault. Keep original
// vertex groups, node IDs, pivots and animation clocks. Run via build_wave_heroes.py.
const fs = require('fs');
const path = require('path');
const cp = require('child_process');
const wm = require('../../tools/vfx_toolkit/node_modules/war3-model');
const root = path.resolve(__dirname, '../..');
const src = path.join(root, 'assets');
const dst = path.join(root, 'map/resource/wave');
const catalog = new Map(JSON.parse(fs.readFileSync(path.join(src, 'catalog.json'), 'utf8')).assets.map(a => [a.id, a]));
const vec = (...x) => new Float32Array(x);
const parse = b => wm.parseMDX(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
const read = id => parse(fs.readFileSync(path.join(src, catalog.get(id).path)));
for (const dir of ['models', 'textures', 'vfx', 'units']) fs.mkdirSync(path.join(dst, dir), {recursive:true});

function save(m, dir, name) {
    m.Info.Name = name;
    for (const t of m.Textures) {
        if (!t.Image || t.Image.startsWith('wave\\')) continue;
        const file = path.resolve(src, t.Image.replace(/\\/g, '/'));
        if (!file.startsWith(src+path.sep) || !fs.existsSync(file)) throw Error('Missing '+file);
        const local = path.basename(file);
        fs.copyFileSync(file, path.join(dst, 'textures', local));
        t.Image = 'wave\\textures\\' + local;
    }
    for (const mat of m.Materials) for (const layer of mat.Layers) {
        if (layer.FilterMode === 3) layer.FilterMode = 4;
    }
    for (const a of m.GeosetAnims) if (a.Color && m.Geosets[a.GeosetId]) {
        m.Materials[m.Geosets[a.GeosetId].MaterialID].RenderMode |= 1;
    }
    const raw = Buffer.from(wm.generateMDX(m));
    if (parse(raw).Version !== 800) throw Error(name);
    fs.writeFileSync(path.join(dst, dir, name+'.mdx'), raw);
    console.log(name, raw.length, 'bytes', m.Geosets.reduce((n,g)=>n+g.Faces.length/3,0), 'triangles');
}

// Reduce animation keys by maximum interpolation error within each clip.
// Quaternion interpolation takes the short arc. Don't cross a sequence boundary.
function compact(track, intervals, eps) {
    if (!track || !track.Keys || track.GlobalSeqId != null && track.GlobalSeqId >= 0) return;
    const keys = track.Keys;
    const keep = new Set();
    function split(a,b) {
        keep.add(a); keep.add(b);
        if (a+1 >= b) return;
        const u=keys[a].Vector, v=keys[b].Vector, rot=u.length===4;
        const sign=rot && u.reduce((s,x,i)=>s+x*v[i],0)<0 ? -1 : 1;
        let worst=eps*eps, at=-1;
        for (let i=a+1;i<b;i++) {
            const k=keys[i], f=(k.Frame-keys[a].Frame)/(keys[b].Frame-keys[a].Frame);
            const value=u.map((x,j)=>x+(sign*v[j]-x)*f);
            const norm=rot ? Math.hypot(...value)||1 : 1;
            const flip=rot && value.reduce((s,x,j)=>s+x*k.Vector[j],0)<0 ? -1 : 1;
            const err=value.reduce((s,x,j)=>s+(x/norm-flip*k.Vector[j])**2,0);
            if (err>worst) { worst=err; at=i; }
        }
        if (at>=0) { split(a,at); split(at,b); }
    }
    for (const [start,end] of intervals) {
        const a=keys.findIndex(k=>k.Frame>=start);
        if (a<0 || keys[a].Frame>end) continue;
        let b=a;
        while (b+1<keys.length && keys[b+1].Frame<=end) b++;
        if (track.LineType===1) split(a,b);
        else for(let i=a;i<=b;i++) keep.add(i);
    }
    if (keep.size) track.Keys=keys.filter((_,i)=>keep.has(i));
}

function trim(m) {
    const intervals=m.Sequences.map(s=>s.Interval);
    for (const node of m.Nodes) if (node) {
        // Nearly identical scale/translation samples on every frame are
        // redundant. Identity is MDX's default when a track is absent.
        for(const [field,value] of [['Translation',0],['Scaling',1]]) {
            const tr=node[field];
            if(tr && tr.Keys.every(k=>k.Vector.every(v=>Math.abs(v-value)<.0005))) delete node[field];
        }
        compact(node.Translation,intervals,.20);
        compact(node.Rotation,intervals,m.Info.Name.includes('AstralSentinel') ? .020 : .012);
        compact(node.Scaling,intervals,.006);
    }
}

function node(m, field, parent, pivot, props) {
    const id=m.PivotPoints.length;
    const n={ObjectId:id, Parent:parent, PivotPoint:pivot, ...props};
    m.PivotPoints.push(pivot);
    m.Nodes[id]=n;
    m[field].push(n);
}
function attach(m,name,parent,pivot) {
    node(m,'Attachments',parent,pivot,{Name:name+' Ref',Flags:2048,Path:'',AttachmentID:m.Attachments.length});
}

function adaptHero(id, name, budget, height) {
    const m=read(id);
    if (budget) {
        const request=m.Geosets.map((g,i)=>({
            pos:Array.from(g.Vertices),uv:Array.from(g.TVertices[0]),skin:Array.from(g.VertexGroup),
            faces:Array.from(g.Faces),budget:budget[i]
        }));
        const data=cp.execFileSync(process.argv[2],[path.join(__dirname,'build_wave_heroes.py'),'--reduce'],
            {input:JSON.stringify(request),encoding:'utf8',maxBuffer:8*1024*1024});
        JSON.parse(data).forEach(({indices,faces},i)=>{
            const g=m.Geosets[i];
            const pick=(v,size)=>new v.constructor(indices.flatMap(idx=>Array.from(v.subarray(idx*size,idx*size+size))));
            g.Vertices=pick(g.Vertices,3);
            g.Normals=pick(g.Normals,3);
            g.VertexGroup=pick(g.VertexGroup,1);
            g.TVertices=g.TVertices.map(uv=>pick(uv,2));
            g.Faces=new Uint16Array(faces);
        });
    }
    for (const a of m.Attachments) a.Path='';
    for (const s of m.Sequences) s.Name=s.Name.trim();
    if (name==='Kotori') {
        m.Attachments.find(a=>a.Name==='Hend Ref').Name='Head Ref';
        // Saga020 has a zero-length, empty alternate after the portrait.
        if (m.Sequences.at(-1).Name.startsWith('Stand Alternate')) {
            m.Sequences.pop();
            for (const g of m.Geosets) g.Anims=g.Anims.slice(0,m.Sequences.length);
        }
        m.Sequences[9].Name='Spell Four';
        for (const e of m.ParticleEmitters2) e.EmissionRate=Math.min(32,e.EmissionRate);
        // Preserve authored keys. Quaternion interpolation uses the short arc.
        for (const n of m.Nodes) if (n) for (const tr of [n.Translation,n.Rotation,n.Scaling]) {
            if (tr && tr.LineType===2) tr.LineType=1;
        }
        m.Cameras=[{Name:'Portrait',Position:vec(73,7,145),TargetPosition:vec(0,0,142),FieldOfView:.68,NearClip:1,FarClip:1000}];
    } else if (name==='Lamplighter') {
        for (const [label,idx] of [['Head',24],['Chest',22],['Hand Right',41],['Hand Left',46],['Weapon',46]]) {
            attach(m,label,idx,m.PivotPoints[idx]);
        }
        attach(m,'Overhead',24,vec(0,0,98));
        m.Cameras=[{Name:'Portrait',Position:vec(43,-4,78),TargetPosition:vec(0,1,74),FieldOfView:.68,NearClip:1,FarClip:1000}];
        const clips=['Stand','Walk','Death','Spell 1','Spell 2','Attack 1','Spell 3'];
        const take=m.Sequences.map((s,i)=>clips.includes(s.Name)?i:-1).filter(i=>i>=0);
        m.Sequences=take.map(i=>m.Sequences[i]);
        for(const g of m.Geosets) g.Anims=take.map(i=>g.Anims[i]);
    } else {
        const hand=m.Attachments.find(a=>a.Name==='Weapon Right Ref'||a.Name==='Hand Right Ref');
        attach(m,'Weapon',hand.Parent,hand.PivotPoint);
        if (name==='Nocturne') {
            m.Cameras=[{Name:'Portrait',Position:vec(98,-6,137),TargetPosition:vec(0,-3,131),FieldOfView:.67,NearClip:1,FarClip:1000}];
            // The master uses legacy Hermite keys. Preserve authored poses at
            // every sample and use native linear/spherical interpolation.
            for (const n of m.Nodes) if(n) for (const tr of [n.Translation,n.Rotation]) {
                if (tr && tr.LineType===2) tr.LineType=1;
            }
        } else {
            const over=m.Attachments.find(a=>a.Name==='Overhead Ref');
            m.PivotPoints[over.ObjectId]=over.PivotPoint=vec(0,0,135);
            m.Cameras[0].TargetPosition[2]-=2;
        }
    }
    if (!m.CollisionShapes.length) node(m,'CollisionShapes',null,vec(0,0,0),{
        Name:'Selection',Flags:8192,Shape:2,Vertices:vec(0,0,height*.5),BoundsRadius:height*.42
    });
    const span=height*.92;
    Object.assign(m.Info,{MinimumExtent:vec(-span,-span,-12),MaximumExtent:vec(span,span,height*1.4),BoundsRadius:height*1.6});
    const stand=m.Sequences.find(s=>s.Name==='Stand');
    const spell=m.Sequences.find(s=>s.Name==='Spell') || m.Sequences.find(s=>s.Name.startsWith('Spell'));
    const death=m.Sequences.find(s=>s.Name==='Death');
    function alias(label, source) {
        if (m.Sequences.some(s=>s.Name===label)) return;
        m.Sequences.push({...source,Name:label});
        for(const g of m.Geosets) if (g.Anims.length) g.Anims.push(g.Anims[m.Sequences.indexOf(source)]||g.Anims[0]);
    }
    alias('Spell',spell);
    alias('Spell Slam',m.Sequences.find(s=>/Spell (Three|3)/.test(s.Name))||spell);
    alias('Spell Channel',m.Sequences.find(s=>s.Name==='Stand Channel')||spell);
    if (!m.Sequences.some(s=>s.Name==='Dissipate')) {
        alias('Decay',death);
        const decay=m.Sequences.at(-1);
        decay.Interval=new Uint32Array([death.Interval[1]-100,death.Interval[1]]);
    }
    trim(m);
    save(m,'models',name);
    // Portrait playback has a single quiet cycle and no combat effects.
    const portrait=m.Sequences.find(s=>s.Name==='Portrait') || stand;
    m.Sequences=[{...portrait,Name:'Portrait'}];
    m.RibbonEmitters=[];
    for(const g of m.Geosets) g.Anims=g.Anims.slice(0,1);
    m.Attachments=[]; m.CollisionShapes=[]; m.ParticleEmitters2=[]; m.EventObjects=[];
    trim(m);
    save(m,'models',name+'_Portrait');
}

adaptHero('SpireHero_Saga020','Kotori',[740,620,1310,1160,850,112,190,196,216,945,2,4],168);
if (process.argv.includes('--kotori')) process.exit(0);
adaptHero('SpireHero_StarAcolyte','Nocturne',null,145);
adaptHero('SpireHero_AstralSentinel','Lamplighter',[600,4300],92);
adaptHero('SpireBoss_SilverFangLord','Sesshomaru',[1630,1010,108,955,1200,540,555,12,128,94,76],116);

for(const [id,name] of [['BroodMatriarch','SilkQueen'],['FrostLich','Hoarfrost'],['ShadowArachnid','Webling']]){
    const m=read('SpireUnit_'+id);
    trim(m);
    save(m,'units',name);
}
for (const [id,name] of [['SpireProp_SoulLantern','SoulLantern'],['SpireVfx_BladeSlice_02','WindCrease'],
    ['SpireVfx_BossBreak_10','LampBloom']]) {
    const m=read(id);
    if (m.Sequences[0].Name.toLowerCase()==='death') m.Sequences[0].Name='Birth';
    for (const e of m.ParticleEmitters2) {
        if (typeof e.EmissionRate==='number') e.EmissionRate=Math.min(32,e.EmissionRate);
        else for (const k of e.EmissionRate.Keys) k.Vector[0]=Math.min(k.Vector[0],15);
    }
    save(m,'vfx',name);
}
