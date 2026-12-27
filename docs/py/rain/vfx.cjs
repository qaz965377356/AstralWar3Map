'use strict';
const M=require('../starcourt/mesh.cjs');
const {fs,path,source,writeFile,assert,effect,encode}=M;
const carp=require('./carp.cjs');
const entries=[
 ['Mantle',630,199,218,require('./parry.cjs').guard],
 ['Pearl',630,212,386,require('./surge.cjs').pearl],
 ['Rainfall',895,437,475,require('./torrent.cjs').pour],
 ...['Reversal','OpenFan'].map(k=>[k,779,376,277,require('./parry.cjs').turn]),
 ...['Ripple','Cloudbreak','Cascade'].map(k=>[k,k==='Ripple'?583:1110,491,524,require('./surge.cjs').crash]),
 ['Shear',741,[[ -146,-184,-33 ],[747,184,189]],0,require('./fold.cjs').blade],
 ['Refraction',741,[[-146,-184,-33],[747,184,189]],0,require('./fold.cjs').blade],
 ['Slip',650,[[-62,-149,-73],[569,149,220]],0,require('./fold.cjs').step],
 ['Brocade',737,216,246,require('./imprint.cjs').split],
 ...['Nick','Dew','Shatter'].map(k=>[k,596,193,237,require('./fold.cjs').contact]),
 ['RainCourt',3060,461,294,require('./flood.cjs').water],
 ['MoonGate',3010,436,403,require('./gate.cjs').portico,false,-348],
 ['Pilgrims',1820,515,432,carp.school],
 ['Aureate',1020,615,620,carp.sovereign]
];
function create(out=source,only=[]){
  const built=[];
  for(const [key,duration,radius,z,fn,loop=false,minZ=-97] of entries){
    if(only.length&&!only.includes(key))continue;
    const r=effect('Rain'+key,duration,radius,z,loop,minZ);
    fn(r,key);
    const contact=require("./contact.cjs")[key];
    if(contact)contact(r.m);
    else if(key==='Cascade')require('./contact.cjs').Cloudbreak(r.m);
    else require('../starcourt/phrases.cjs').orchestrate(r.m,'rain/vfx/'+key+'.mdx');
    const m=r.m,data=encode(m);
    assert(m.Geosets.length&&m.Nodes.length<256);
    const tris=m.Geosets.reduce((s,g)=>s+g.Faces.length/3,0);
    for(const tex of m.Textures){
      const file=tex.Image.replace(/\\/g,'/');
      assert(fs.existsSync(path.join(out,file))||fs.existsSync(path.join(source,file)),tex.Image);
    }
    writeFile(path.join(out,'rain/vfx',key+'.mdx'),data);
    console.log(key,tris,'tris',m.Nodes.length,'nodes',m.Geosets.length,'meshes',data.length,'bytes');
    built.push(key)
  }
  assert(!only.length||only.length===built.length,'unknown VFX requested')
}
if(require.main===module)create(process.argv[2]||source,process.argv.slice(3));
module.exports={create,entries};
