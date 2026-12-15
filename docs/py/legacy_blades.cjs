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

// H008's hand and five back swords now belong to founders_sculpt.py.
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
