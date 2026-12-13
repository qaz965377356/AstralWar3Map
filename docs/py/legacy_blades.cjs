// Fit legacy MDX bases in bind space. Retain animation, materials and skin weights.
const fs = require('fs');
const path = require('path');
const wm = require('../../tools/vfx_toolkit/node_modules/war3-model');
const root = path.resolve(__dirname,'../../map/resource');
const parse = data => wm.parseMDX(data.buffer.slice(data.byteOffset,data.byteOffset+data.length));
function patch(name, change) {
    const file=path.join(root,name+'.mdx');
    const m=parse(fs.readFileSync(file));
    change(m);
    const data=Buffer.from(wm.generateMDX(m));
    if(parse(data).Version!==800) throw Error(file);
    fs.writeFileSync(file,data);
}

const sub = (a,b) => a.map((x,i)=>x-b[i]);
const dot = (a,b) => a.reduce((sum,x,i)=>sum+x*b[i],0);
const unit = v => v.map(x=>x/Math.hypot(...v));

function lotus(g) {
    // Original 45-vertex mesh has duplicated UV seams. Project all coincident
    // vertices onto the same cross-section using the blade's own local axes.
    if(g.Vertices.length!==135) throw Error('unexpected lotus topology');
    const point=i=>Array.from(g.Vertices.slice(i*3,i*3+3));
    const center=[0,0,0], tip=point(40);
    for(let i=0;i<8;i++) point(i).forEach((a,j)=>center[j]+=a/8);
    const axis=unit(sub(tip,center));
    const base=center.map((a,j)=>a-axis[j]*5.25);
    const length=Math.hypot(...sub(tip,base));
    const z=unit(sub(tip,base)), x=unit(sub(point(29),point(26))), y=unit(sub(point(22),point(25)));
    if(Math.abs(dot(x,z))+Math.abs(dot(y,z))>.001) throw Error('invalid sword frame');
    const width=length*.031;
    if(Math.abs(Math.hypot(...sub(point(29),point(26)))-2*width)<.0001) return;
    const start=dot(sub(point(22),base),z);
    const profile=[
        [start,width], [start+.32*(length-start),width*.96],
        [start+.68*(length-start),width*.89], [start+.875*(length-start),width*.74]
    ];
    for(let i=0;i<45;i++) {
        const p=sub(point(i),base);
        let u=dot(p,x), v=dot(p,y), h=dot(p,z);
        if(i>=22&&i<=42) {
            if(i===40) continue;
            const level = i>=34?3:i>=30?2:[22,25,26,29].includes(i)?0:1;
            const [height,w]=profile[level];
            h=height;
            u=Math.abs(u)>.1?Math.sign(u)*w:0;
            v=Math.abs(v)>.1?Math.sign(v)*w*.36:0;
        } else if(Math.abs(u)>3) {
            u=Math.sign(u)*length*(h<start-1?.08:.094);
            v*=.64;
        } else {
            u*=.8;
            v*=.8;
        }
        g.Vertices.set(base.map((s,k)=>s+x[k]*u+y[k]*v+z[k]*h),3*i);
    }
}

patch('swordimmortal/models/SwordImmortal',m=>{
    const group=m.Geosets.filter(g=>g.Groups.length===1&&/^Bone_(MainSword|FlySword\d)$/.test(m.Nodes[g.Groups[0][0]].Name));
    if(group.length!==6) throw Error('missing sword group');
    group.forEach(lotus);
});

patch('common/models/CommonRuneSword',m=>{
    const [core,light]=m.Geosets;
    if(core.Vertices.length!==567||light.Vertices.length!==66) throw Error('unexpected rune topology');
    if(Math.abs(core.Vertices[140*3+1])<5) return;
    for(let i=0;i<core.Vertices.length;i+=3) {
        const z=core.Vertices[i+2];
        if(i>=135*3) {
            core.Vertices[i]*=.46;
            core.Vertices[i+1]*=.47;
            if(z===108)core.Vertices[i+2]=120;
        } else {
            core.Vertices[i]*=.64;
            core.Vertices[i+1]*=.67;
        }
    }
    for(let i=0;i<light.Vertices.length;i+=3) {
        const k=light.Vertices[i+2]>=24?.29:.62;
        light.Vertices[i]*=k;
        light.Vertices[i+1]*=k;
    }
});

// Transplant only the generated meshes. The live models carry additional
// motion tracks and particle edits from the project's finishing passes.
const dir=process.argv[2];
const slots={
    Jinhsi:[8,9], JinhsiSwordRain:[0,1,2,3,4,5], JinhsiJuSpiritUlt:[7,8,9,10],
    JinhsiSwordBolt:[0,1,2], JinhsiCrescentSlash:[4],
    SwordImmortalRain:[2,3,4,5,6],
    SwordImmortalMyriadUlt:[3,4], SwordImmortalQiBolt:[0],
    SwordImmortalBoomerangFire:[0],SwordImmortalBoomerangThunder:[0]
};
for(const [name,indices] of Object.entries(slots)) {
    const folder=name.startsWith('Jinhsi')?'jinhsi':'swordimmortal';
    const src=parse(fs.readFileSync(path.join(dir,name+'.mdx')));
    patch(folder+'/models/'+name,m=>{
        for(const [j,i] of indices.entries()) {
            const dst=m.Geosets[i], g=src.Geosets[name==='Jinhsi'?j:i];
            if(name!=='Jinhsi' && (dst.MaterialID!==g.MaterialID || JSON.stringify(dst.Groups)!==JSON.stringify(g.Groups)))
                throw Error(name+' geoset '+i);
            if(name==='Jinhsi' && m.Nodes[dst.Groups[0][0]].Name!=='Broadblade') throw Error('Broadblade');
            for(const key of ['Vertices','Normals','Faces','TVertices','VertexGroup']) dst[key]=g[key];
        }
    });
}
