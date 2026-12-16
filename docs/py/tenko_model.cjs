// Build H017 from the supplied visitor. No external vault or writes to visitors/.
const fs = require('fs');
const path = require('path');
const wm = require('../../tools/vfx_toolkit/node_modules/war3-model');
const res = path.resolve(__dirname, '../../map/resource');
const input = fs.readFileSync(path.join(res, 'visitors/Saga156.mdx'));
const parse = b => wm.parseMDX(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
const m = parse(input);
const vec = (...xs) => new Float32Array(xs);
const bounds = {MinimumExtent:vec(-185,-155,-40),MaximumExtent:vec(170,155,241),BoundsRadius:320};
const stand = m.Sequences[0];
const clips = [
    ['Stand',1000,2000], ['Walk',14010,14950], ['Attack',17010,17800],
    ['Spell',4100,4852], ['Spell One',26000,27000], ['Spell Two',16010,17000],
    ['Spell Channel',33000,34000], ['Death',20010,21300], ['Decay',21400,22010],
];
const seq = ([Name,a,b]) => ({...stand,...bounds,Name,Interval:new Uint32Array([a,b]),
    NonLooping:!['Stand','Walk','Portrait'].includes(Name), MoveSpeed:Name==='Walk'?285:0});
m.Sequences = clips.map(seq);
Object.assign(m.Info,bounds);
const track = Keys => ({LineType:1,GlobalSeqId:null,Keys});
const key = (Frame,...v) => ({Frame,Vector:vec(...v)});
const trim = s => s.replace(/\s+/g,' ').trim().replace('Head - Ref','Head Ref');
for (const a of m.Attachments) a.Name=trim(a.Name);
function node(list, Name, Parent, pivot, data) {
    const ObjectId=m.PivotPoints.length;
    const n={Name,Parent,ObjectId,PivotPoint:pivot,...data};
    m.Nodes[ObjectId]=n;
    m.PivotPoints.push(pivot);
    m[list].push(n);
    return ObjectId;
}
node('Attachments','Weapon Ref',23,vec(3,-29,93),{Flags:2048,Path:'',AttachmentID:m.Attachments.length});
// Keep only the rig, face and robes. Replace the two old handheld props with
// a vermilion bell and streamers. The three tails follow the hips independently.
m.Geosets.length = 4;
m.GeosetAnims.length = 4;
for (const b of m.Bones) { b.GeosetId=null; b.GeosetAnimId=null; }
m.EventObjects=[];
m.Textures[5].Image='wave\\textures\\TenkoSilk.blp';
m.Materials[1].Layers[0].Shading=17;
const vertices=[],normals=[],faces=[],uv=[],weights=[],groups=[];
function surface(steps,sides,make) {
    const start=vertices.length/3;
    for(let i=0;i<=steps;i++) for(let j=0;j<=sides;j++) {
        const [pos,norm,id,u,v]=make(i/steps,2*Math.PI*j/sides);
        let group=groups.findIndex(g=>g[0]===id);
        if (group===-1) group=groups.push([id])-1;
        vertices.push(...pos); normals.push(...norm); weights.push(group); uv.push(u,v);
        if(i&&j) {
            const k=start+i*(sides+1)+j;
            faces.push(k-sides-2,k-sides-1,k, k-sides-2,k,k-1);
        }
    }
}
const {sin,cos,PI}=Math;
for (let lane=-1; lane<=1; lane++) {
    const bones=[];
    for(let part=0;part<3;part++){
        const keys=[];
        for(const [name,a,b] of clips) {
            for(let i=0;i<=8;i++) {
                const t=i/8,phase=t*2*PI-part*.85+lane*.8;
                const cast=name.startsWith('Spell')?sin(PI*t)**2:0;
                const sway=(name==='Walk'? .102 : .054);
                const y=sway*sin(phase)+cast*.12, z=sway*cos(phase)+lane*cast*.11;
                keys.push(key(Math.round(a+(b-a)*t),-sin(y/2)*sin(z/2),sin(y/2)*cos(z/2),
                    cos(y/2)*sin(z/2),cos(y/2)*cos(z/2)));
            }
        }
        keys.sort((a,b)=>a.Frame-b.Frame);
        const p=part/3;
        bones.push(node('Bones','Plume_'+(lane+1)+'_'+part,part?bones[part-1]:38,
            vec(-9-87*p,lane*(6+51*p),108-27*sin(PI*p)+p*(22-24*Math.abs(lane))),
            {Flags:256,Rotation:track(keys),GeosetId:4,GeosetAnimId:null}));
    }
    surface(16,9,(t,a)=>{
        const r=.55+Math.pow(sin(PI*t),.72)*(8+12*t);
        const y=lane*(6+51*t), z=108-27*sin(PI*t)+t*(22-24*Math.abs(lane))+25*t**5;
        return [[-9-87*t,y+r*cos(a),z+r*sin(a)],[0,cos(a),sin(a)],bones[Math.min(2,Math.floor(t*3))],
            .01+.98*t,.02+.55*a/(PI*2)];
    });
}
function bead(id,x,y,z,r,h,v) {
    surface(7,10,(t,a)=>{
        const d=sin(PI*t);
        return [[x+r*d*cos(a),y+r*d*sin(a),z-h*cos(PI*t)],[d*cos(a),d*sin(a),-cos(PI*t)],id,t*.94+.03,v];
    });
}
for(const side of [-1,1]) {
    bead(0,9,side*11,177,2.65,2.5,.66);
    bead(0,10,side*11,172,1.6,3.3,.82);
    bead(0,10,side*11,165,1,5,.96);
}
bead(23,2,-29,94,3,6,.96);
bead(23,4,-30,87,6,6,.82);
for(const sign of [-1,1]) surface(8,4,(t,a)=>[
    [4-18*t+3*sin(a),-30+sign*(2+8*t)+cos(a),83-29*t+3*sin(t*7)],
    [sin(a),cos(a),0],23,t*.96+.02,sign===1?.66:.96]);
m.Geosets.push({...m.Geosets[0],...bounds,MaterialID:1,Vertices:vec(...vertices),Normals:vec(...normals),
    TVertices:[vec(...uv)],Faces:new Uint16Array(faces),VertexGroup:new Uint8Array(weights),
    Groups:groups,TotalGroupsCount:groups.length});
m.GeosetAnims.push({Flags:0,Color:vec(1,1,1),GeosetId:4,Alpha:1});
for(const ga of m.GeosetAnims) {
    const keys=[];
    for(const [name,a,b] of clips) keys.push(key(a,1),key(b,name==='Decay'?0:1));
    ga.Alpha=track(keys.sort((a,b)=>a.Frame-b.Frame));
}
// Keep the 285 ms native damage point. Shorten the wind-up, preserve the
// actual sweep and give the right hand time to return to rest.
function attackTime(frame) {
    const t=frame-17010;
    return 17010+Math.round(t<=465 ? t*190/465 : t<=640 ? 190+(t-465) : 365+(t-640)*425/350);
}
function pose(keys,t) {
    const a=keys.filter(k=>k.Frame<=t).at(-1) || keys[0];
    const b=keys.find(k=>k.Frame>=t) || keys.at(-1);
    if(a===b) return {...a,Frame:t};
    const f=(t-a.Frame)/(b.Frame-a.Frame);
    const quat=a.Vector.length===4;
    const sign=quat && a.Vector.reduce((s,x,i)=>s+x*b.Vector[i],0)<0 ? -1 : 1;
    const v=a.Vector.map((x,i)=>x*(1-f)+sign*b.Vector[i]*f);
    const length=quat ? Math.hypot(...v) : 1;
    return key(t,...v.map(x=>x/length));
}
// Keep the last prone pose during the fade. Establish both boundaries for
// sparse keys so the client never interpolates across unrelated clips.
for(const b of [...m.Bones,...m.Helpers]) {
    for (const field of ['Rotation','Translation','Scaling']) {
        const tr=b[field];
        if (!tr || tr.GlobalSeqId!=null && tr.GlobalSeqId>=0) continue;
        const old=tr.Keys;
        const keys=[];
        for (const [name,a,end] of clips) {
            const original=b.ObjectId<39;
            let block=old.filter(k=>k.Frame>=a && k.Frame<=(original && name==='Attack'?18000:end));
            if(original && block.length && name==='Attack'){
                for(const t of [17475,17570,17650]) {
                    if (!block.some(k=>k.Frame===t)) block.push(pose(block.slice().sort((x,y)=>x.Frame-y.Frame),t));
                }
                block=block.map(k=>({...k,Frame:attackTime(k.Frame)}));
            }
            if(original && block.length && name==='Spell'){
                // The visitor's wave started and ended with the left arm already up.
                // Ease it in from Stand, then settle before the next command.
                const rest=old.find(k=>k.Frame===1000);
                if(rest) {
                    block=block.map(k=>({...k,Frame:a+160+Math.round((k.Frame-a)*412/752)}));
                    block.push({...rest,Frame:a},{...rest,Frame:end});
                }
            }
            if(name==='Decay'||name==='Death'){
                const last=old.filter(k=>k.Frame>=20010 && k.Frame<=22010 && k.Frame<=a).at(-1);
                if(last&&!block.some(k=>k.Frame===a))block.unshift({...last,Frame:a});
                if(block.length && block.at(-1).Frame!==end)block.push({...block.at(-1),Frame:end});
            }
            keys.push(...block);
        }
        if(keys.length) b[field]=track(keys.sort((a,b)=>a.Frame-b.Frame)); else delete b[field];
    }
}
// Removing ambient events (and the portrait's selection volumes) changes
// object ids. Reindex the pivot table and every skin group together.
function compactNodes() {
    const nodes=[...m.Bones,...m.Helpers,...m.Attachments,...m.CollisionShapes];
    const ids=new Map(nodes.map((n,i)=>[n.ObjectId,i]));
    m.PivotPoints=nodes.map(n=>m.PivotPoints[n.ObjectId]);
    m.Nodes=nodes;
    for(const [i,n] of nodes.entries()) {
        n.ObjectId=i;
        if(n.Parent!=null) n.Parent=ids.get(n.Parent);
    }
    for(const geo of m.Geosets) geo.Groups=geo.Groups.map(group=>group.map(id=>ids.get(id)));
}
function save(name) {
    compactNodes();
    m.Info.Name=name;
    for(const g of m.Geosets) g.Anims=m.Sequences.map(()=>({...bounds}));
    const raw=Buffer.from(wm.generateMDX(m));
    const out=parse(raw);
    if(out.Version!==800||out.Sequences.length!==m.Sequences.length) throw Error(name);
    fs.writeFileSync(path.join(res,'wave/models',name+'.mdx'),raw);
    console.log(name,raw.length,'bytes',out.Geosets.reduce((n,g)=>n+g.Faces.length/3,0),'triangles');
}
m.Cameras=[{Name:'Portrait',Position:vec(73,7,176),TargetPosition:vec(1,0,174),
    FieldOfView:.76,NearClip:1,FarClip:1200}];
save('Tenko');
m.Sequences=[seq(['Portrait',1000,2000])];
m.Attachments=[]; m.CollisionShapes=[];
for(const ga of m.GeosetAnims)ga.Alpha=1;
for(const n of [...m.Bones,...m.Helpers])for(const field of ['Translation','Rotation','Scaling']){
    if(!n[field]) continue;
    n[field].Keys=n[field].Keys.filter(k=>k.Frame>=1000&&k.Frame<=2000);
    if(!n[field].Keys.length)delete n[field];
}
save('Tenko_Portrait');
