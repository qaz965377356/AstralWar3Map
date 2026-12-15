// Refit the project's skinned bases in bind space. No external model dependencies.
const fs = require('fs'), path = require('path');
const wm = require('../../tools/vfx_toolkit/node_modules/war3-model');
const root = path.resolve(__dirname, '../../map/resource');
const models = {
    H001:'warlord/models/RiftMarshal', H004:'aegis/models/SunBastion',
    H005:'dragonknight/models/EmberHeir', H006:'dragonknight/models/WyrmAscendant',
    H007:'ranger/models/WindKestrel', H008:'swordimmortal/models/SwordImmortal',
    H009:'astral/models/AstralMaiden', H010:'dafeiyu/models/DeepSeekWhale', H011:'jinhsi/models/Jinhsi'
};
const f32 = a => new Float32Array(a);
const tint = {H001:[1,.38,.31], H004:[.52,.78,1], H005:[1,.62,.28], H006:[1,.33,.16],
    H007:[.23,1,.71], H008:[.42,1,.76], H009:[.56,.65,1], H010:[.31,.93,1], H011:[1,.79,.48]};
const atlas = 'common\\textures\\CourtEnamel.blp';
const track = pairs => ({LineType:1,GlobalSeqId:null,Keys:pairs.map(([Frame,v])=>({Frame,Vector:f32([v])}))});

function load(file) {
    const b = fs.readFileSync(file);
    const m = wm.parseMDX(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));
    if (m.Textures.at(-1).Image === 'common\\textures\\LightFoil.blp') {
        m.Textures.pop();
        m.Materials.pop();
        m.Geosets.pop();
        m.GeosetAnims.pop();
    }
    // Strip only our own terminal batches, so iterative exports never accumulate geometry.
    if (m.Textures.at(-1).Image === atlas) {
        m.Textures.pop();
        m.Materials.splice(-2);
        m.Geosets.splice(-2);
        m.GeosetAnims = m.GeosetAnims.filter(g=>g.GeosetId < m.Geosets.length);
    }
    return m;
}
function keep(m,indices) {
    m.Geosets = indices.map(i=>m.Geosets[i]);
    m.GeosetAnims = m.GeosetAnims.filter(a=>indices.includes(a.GeosetId));
    for (const a of m.GeosetAnims) a.GeosetId = indices.indexOf(a.GeosetId);
    for (const r of m.RibbonEmitters) r.Visibility = track([[0,0]]);
}
function batch(m,glow,id,portrait) {
    const vs=[], uv=[], group=[], faces=[], bones=[];
    function strip(bone, color, rows) {
        if(!bones.includes(bone)) bones.push(bone);
        for (let i=0; i<rows.length; i++) {
            const row=rows[i], n=row.length, base=vs.length/3;
            for (let j=0;j<n;j++) {
                vs.push(...row[j]);
                group.push(bones.indexOf(bone));
                uv.push((color+.5)/16, [.88,.22,.64,.37][j%4]);
                if (i && j) faces.push(base+j-n-1,base+j-n,base+j,base+j,base+j-1,base+j-n-1);
            }
        }
    }
    function finish(tex) {
        const mat=m.Materials.push({PriorityPlane:glow?2:0,RenderMode:1, Layers:[
            {FilterMode:glow?4:0,Shading:glow?145:17,TextureID:tex,TVertexAnimId:null,CoordId:0,Alpha:1}
        ]})-1;
        const ext={MinimumExtent:f32([-100,-110,-30]),MaximumExtent:f32([112,110,153]),BoundsRadius:202};
        const i=m.Geosets.push({...m.Geosets[0], ...ext, Vertices:f32(vs),TVertices:[f32(uv)],
            Normals:f32(vs.map((_,k)=>k%3===2?1:0)),Faces:new Uint16Array(faces),VertexGroup:new Uint8Array(group),
            Groups:bones.map(b=>[b]),TotalGroupsCount:bones.length,MaterialID:mat,Unselectable:true,
            Anims:m.Sequences.map(()=>ext)})-1;
        const keys=[];
        for(const {Name,Interval:[lo,hi]} of m.Sequences) {
            const rest=glow?.53:1, peak=glow?(/^Spell/.test(Name)?1:.78):1;
            const off=/Death|Decay|Dissipate/.test(Name);
            keys.push([lo,off&&Name!=='Death'?0:rest],[Math.floor((lo+hi)/2),off?0:peak],[hi,off?0:rest]);
        }
        m.GeosetAnims.push({GeosetId:i,Flags:2,Color:f32(glow?tint[id]:[1,1,1]),
            Alpha:portrait?(glow?.66:1):track(keys.sort((a,b)=>a[0]-b[0]))});
    }
    return {strip,finish};
}
function dress(m,id,portrait) {
    const male=['H001','H004','H005','H006','H008'].includes(id);
    const chest=male?2:3, head=male?3:4;
    const marshal=id==='H001', guard=id==='H004', dragon=id==='H005'||id==='H006', asc=id==='H006';
    const steel={H001:3,H004:5,H005:4,H006:3,H007:6,H008:7,H009:8,H010:9,H011:10}[id];
    const base=male&&id!=='H008';
    if (base) keep(m,portrait?[0,1]:[0]);
    if(id==='H007') keep(m,portrait?[0,1,2,3,8]:[0,1,2,3]);
    m.Info.Name=path.basename(models[id])+(portrait?'_Portrait':'');
    const paint=(i,values)=>{
        let a=m.GeosetAnims.find(a=>a.GeosetId===i);
        if(!a) m.GeosetAnims.push(a={GeosetId:i,Alpha:1});
        a.Flags=2; a.Color=f32(values);
        m.Materials[m.Geosets[i].MaterialID].RenderMode |= 1;
    };
    if(base) paint(portrait?1:0,guard?[.71,.82,.97]:marshal?[.86,.38,.42]:[1,.57,.32]);
    if(id==='H007') {paint(0,[.31,.8,.63]);paint(2,[.7,1,.38]);paint(3,[.38,.54,.56]);}
    if(id==='H009') {paint(0,[.76,.78,1]);paint(3,[.88,.94,1]);}

    if(id==='H011') paint(0,[1,.89,.81]);
    if (portrait) {
        const bg=m.Geosets.findIndex(g=>/PortraitBg/.test(m.Textures[m.Materials[g.MaterialID].Layers[0].TextureID].Image));
        if (bg>=0) paint(bg,tint[id].map(c=>.27+c*.54));
        if(male) {
            m.Cameras[0].FieldOfView=base?.86:.72;
            m.Cameras[0].TargetPosition[2]=base?87:85;
        }
    } else {
        for (const p of m.ParticleEmitters2) p.SegmentColor=[f32([1,.94,.81]),f32(tint[id]),f32(tint[id].map(c=>c*.4))];
        const diss=m.Sequences.findIndex(s=>s.Name==='Dissipate');
        if(diss>=0 && !m.Sequences.some(s=>s.Name==='Decay')) {
            // Hero dissipate and unit decay share the same fall-away motion.
            m.Sequences.push({...m.Sequences[diss],Name:'Decay'});
            for(const g of m.Geosets) g.Anims.push(g.Anims[diss]);
        }
    }
    // H010 already wears the lace band and a rigged fluke. Keep the combat pass only.
    if(id==='H010') return;
    const solid=batch(m,false,id,portrait), light=batch(m,true,id,portrait);
    // Ridged, tapered panels. Cross section is normal to y (plumes), z (shoulders), or x (mantles).
    function blade(b,c,rows,axis=1,depth=1,lit=false) {
        const ridge=axis===0?1:0;
        (lit?light:solid).strip(b,c,rows.map(([x,y,z,w])=>[-1,0,1].map(s=>{
            const p=[x,y,z]; p[axis]+=s*w; if(!s)p[ridge]+=Math.min(w,depth);return p;
        })));
    }
    function jewel(b,x,y,z,w,h) {
        blade(b,1,[[x,y,z-h,.06],[x,y,z,w],[x,y,z+h,.06]],1,1.2);
        blade(b,2,[[x+1.4,y,z-.7*h,.03],[x+1.4,y,z,.65*w],[x+1.4,y,z+.7*h,.03]],1,1,true);
    }
    if(base) {
        // Sculpted closed war masks with a separate luminous eye slit.
        const shell=(rings,c)=>solid.strip(head,c,rings.map(([z,rx,ry])=>Array.from({length:13},(_,i)=>{
            const a=i*Math.PI/6;
            return [11+rx*Math.cos(a),ry*Math.sin(a),z];
        })));
        shell([[79,5,4],[83,9,7],[91,9.4,8],[96,8,7],[102,3,3],[103,.2,.2]],guard?11:0);
        shell([[91.6,9.8,8.4],[93,10,8.6],[94,9.4,8.2]],1);
        if (guard) {
            // Open sun rays behind the silver helm, visible above the shield.
            for(let i=-5;i<=5;i++) {
                const a=i*.275;
                const ray=(r,w)=>[-1,r*Math.sin(a),87+r*Math.cos(a),w];
                blade(head,i%2?1:11,[ray(11,1),ray(16,2.3),ray(i%2?24:29,.1)],Math.abs(i)>3?2:1);
            }
        }
        if (dragon) {
            // Layered swept muzzle, lower jaw and flared ear scales.
            for(const s of [-1,1]) {
                blade(head,1,[[14,s*8,89,3],[21,s*6,87,2],[27,s*3,85,1.5],[29,0,84,.2]],2,1);
                blade(head,steel,[[13,s*8,88,2],[19,s*6,85,3],[26,s*3,83,2],[29,0,83,.2]],2);
                for(let j=0;j<3;j++) blade(head,j===1?1:steel,[[14,s*6,87+j*2,1],[6,s*13,86+j*4,3],[-8,s*(19-j),84+j*7,.1]],2);
            }
            blade(head,steel,[[17,0,97,1.3],[22,0,91,1.5],[28,0,86,2.5],[30,0,83,.2]]);
        }
        if(!dragon)blade(head,1,[[20,0,82,.2],[21,0,91,1.25],[19,0,97,3],[14,0,104,.1]]);
        jewel(head,21,0,94,1.65,3);
        for(const s of [-1,1]) {
            blade(head,2,[[23,s*.9,89.4,.4],[22.6,s*4,90.1,1.25],[18,s*9,91.7,.15]],2,.2,true);
            blade(head,steel,[[19,s*1,82,.15],[20,s*3,86,2.1],[17,s*7,88,2.3],[12,s*10,93,.1]],2,1.2);
            if(dragon)blade(head,1,[[13,s*6,91,2],[11,s*10,96,3],[7,s*(guard?12:17),103,2],[-3,s*(guard?11:23),guard?114:108,.06]],1,3);
            if(marshal)blade(head,3,[[11,s*1,99,2],[4,s*3,113,5],[-13,s*5,116,5],[-34,s*8,104,3],[-45,s*12,88,.1]],2);
            // Overlapping pauldrons, trim and cape panels.
            for(let k=0;k<(dragon?2:3);k++) {
                const y=s*(15+4*k), z=77-k*5;
                blade(chest,k===1?1:steel,[[20,y,z-6,2],[17,y,z,9],[8,y,z+4,11],[-6,y,z+1,10],[-17,y,z-5,.1]],1,3);
            }
            jewel(chest,20,s*17,74,3,6);
            for(let k=0;k<3;k++){
                const y=13+k*6;
                blade(chest,k===2?1:steel,[[-4,s*y,72,3],[-10,s*y,55,5],[-18,s*(y+5),31,6],
                    [-25,s*(y+9),guard?7+4*k:9+9*k,.12]],1,2);
            }
            if(dragon) {
                // Each sail has a dark web, gilt leading edge and hot inner spine.
                const scale=asc?.92:.42;
                for(let k=0;k<(asc?5:3);k++) {
                    const y=scale*(78-k*5), z=scale*(76-24*k);
                    const wing=(dx,w)=>[[-6+dx,s*13,69,1],[-16+dx,s*(14+y*.42),73+z*.69,9*w],
                        [-30+dx,s*(16+y*.78),75+z*.88,10*w],[-48+dx,s*(15+y),65+z,.08]];
                    blade(asc?(s>0?11:12):chest,k===0?1:steel,wing(0,1),2,2);
                    blade(asc?(s>0?11:12):chest,4,wing(2,.34),2,1,true);
                }
            }
        }
        if(!portrait) {
            // Hand, guard and tip stay on the existing animation axis. A narrow
            // diamond section keeps both edges visible when the wrist turns.
            const width=marshal?3.22:guard?2.65:2.31;
            const at=(x,w)=>[x,-28-(x-9)*9/67,46+(x-9)*26/67,w];
            const edge=(x,y,z,w)=>[[x,y,z-w],[x,y-.44*w,z],[x,y,z+w],[x,y+.44*w,z],[x,y,z-w]];
            const loft=(color,rows)=>solid.strip(10,color,rows.map(r=>edge(...r)));
            loft(1,[at(8,1.56),at(12,1.03),at(24,1.05)]);
            loft(11,[at(24,width),at(56,width*.89),at(70,width*.69),at(77,.045)]);
            for(const side of [-1,1]) {
                const rim=(x,s)=>{const [p,y,z,w]=at(x,s*width);return [[p,y-.155*w,z+side*.72*w],[p,y-.012*w,z+side*w]]};
                solid.strip(10,1,[[24,1],[56,.89],[70,.69],[77,.015]].map(r=>rim(...r)));
            }
            const rib=(x,s)=>{const [p,y,z,w]=at(x,s*width);return [[p,y-.48*w,z-w*.19],[p,y-.48*w,z+w*.19]]};
            light.strip(10,2,[[25,1],[56,.89],[70,.69],[77,.015]].map(r=>rib(...r)));
            const span=marshal?9:7.9;
            solid.strip(10,1,[-1,-.61,0,.61,1].map(s=>{
                const x=24-s*span*.39+2.1*Math.abs(s), z=51.8+s*span;
                const w=2.05-1.87*Math.abs(s);
                return [[x-w,-30,z],[x,-30-w,z],[x+w,-30,z],[x,-30+w,z],[x-w,-30,z]];
            }));
            if(guard) {
                for(const [x,c,w] of [[31,1,24],[33,5,20],[35,11,15]]) {
                    blade(5,c,[[x,27,17+20-w,.1],[x,27,44,w],[x,27,68,w],[x,27,81-20+w,.1]],1,5);
                }
                jewel(5,41,27,54,8,20);
            }
        }
    } else {
        for(const s of [-1,1]) {
            if(id==='H007'){
                jewel(head,5.8,s*5,111,1.7,3);
                for(let k=0;k<3;k++) {
                    blade(head,k===0?1:6,[[3,s*8,104,1],[-5,s*14,111-k*4,4],[-19,s*(21+k*3),126-10*k,.1]],2);
                    blade(chest,k===0?6:7,[[-5,s*9,87,2],[-12,s*16,70,7],[-21,s*(22+k*9),52,7],[-32,s*(26+k*11),8+k*9,.1]]);
                }
                if(!portrait){
                    const b=9;
                    blade(b,1,[[0,-24,71,2],[6,-24,71+s*14,3],[8,-24,71+s*29,2],[-6,-24,71+s*43,.1]],0);
                    blade(b,6,[[-6,-24,71+s*43,.4],[-6,-24,71,.4]],0,1,true);
                    jewel(b,6,-24,71+s*14,3,6);
                }
            } else if(id==='H008') {
                // Five jade lotus petals framing the sword array.
                for(let k=0;k<5;k++) {
                    const y=18+k*7;
                    blade(chest,k%2?1:7,[[-9,s*10,59,1],[-14,s*(y*.8),77-k*3,6],[-22,s*y,108-k*9,.1]]);
                    blade(chest,7,[[-7,s*10,62,.2],[-11,s*(y*.8),77-k*3,1.4],[-20,s*y,108-k*9,.1]],1,1,true);
                }
                jewel(head,14,s*6,95,1.55,4);
            } else {
                const star=id==='H009', b=star?(s>0?14:15):(s>0?16:17);
                for(let k=0;k<4;k++) {
                    const y=star?65-7*k:39+5*k, z=star?127-19*k:103-16*k;
                    blade(b,k===0?1:steel,[[-7,s*9,83,1],[-14,s*(y*.57),.5*(z+83),5],[-30,s*y,z,.05]],2);
                    blade(b,2,[[-5,s*11,84,.1],[-11,s*(y*.57),.5*(z+83),1.3],[-28,s*y,z,.06]],2,1,true);
                }
                jewel(head,5,s*9,110,2,5);
                blade(head,1,[[2,s*8,108,1],[-1,s*11,116,2.3],[-5,s*(star?13:20),126,.1]]);
            }
        }
    }
    const tex=m.Textures.push({Image:atlas,ReplaceableId:0,Flags:0})-1;
    solid.finish(tex); light.finish(tex);
}
// Rebuild only the dress batches containing the revised hand-held models.
if (process.argv[2]==='--blades') {
    for (const id of ['H001','H004','H005','H006']) {
        const file=path.join(root,models[id]+'.mdx');
        const raw=fs.readFileSync(file);
        const m=wm.parseMDX(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength));
        const next=load(path.join(root,models.H008+'.mdx'));
        dress(next,id,false);
        for (const i of [1,2]) {
            const material=m.Materials[m.Geosets[i].MaterialID];
            if (m.Textures[material.Layers[0].TextureID].Image!==atlas) throw Error(file);
            m.Geosets[i]={...next.Geosets[i],MaterialID:m.Geosets[i].MaterialID,Anims:m.Geosets[i].Anims};
        }
        fs.writeFileSync(file,Buffer.from(wm.generateMDX(m)));
    }
}
for (const [id,name] of Object.entries(models)) {
    if (id==='H007') continue; // Dedicated mesh and rig: build_kestrel.py
    if (process.argv[2] && id!==process.argv[2]) continue;
    for (const portrait of [false,true]) {
        const suffix=(portrait?'_Portrait':'')+'.mdx';
        const src=id<'H007'?'H008':id;
        const m=load(path.join(root,models[src]+suffix));
        dress(m,id,portrait);
        if (!portrait) require('./spire_motion.cjs')(m,id,tint[id]);
        const out=Buffer.from(wm.generateMDX(m));
        const dest=path.join(root,name+suffix);
        fs.mkdirSync(path.dirname(dest),{recursive:true});
        fs.writeFileSync(dest,out);
        console.log(id,portrait?'portrait':'unit',m.Geosets.reduce((a,g)=>a+g.Faces.length/3,0),out.length);
    }
}
