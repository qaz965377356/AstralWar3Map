/** node docs/py/starcourt/build.cjs [--part lantern] [--out map/resource] [--manifest out.json] */
'use strict';
const {fs,path,source,writeFile,atlas,encode,assert}=require('./mesh.cjs');
const parts={
 regents:['wave/units',require('./regents.cjs')],
 infernal:['starcourt/vfx',require('./infernal.cjs')],
 prison:['wave/units',require('./prison.cjs')],
 descent:['starcourt/vfx',{DawnBlade:require('./verdict.cjs').descent}],
 gale:['starcourt/vfx',require('./gale.cjs')],
 wardens:['starcourt/vfx',require('./wardens.cjs')],
 meridian:['astral/models',require('./meridian.cjs')],
 zone:['starcourt/vfx',require('./zone.cjs')],
 hazard:['starcourt/vfx',require('./hazard.cjs')],
 elements:['elements/models',require('./elements.cjs')],
 inferno:['founders/vfx',require('./inferno.cjs')],
 raven:['wave/vfx',require('./raven.cjs')],
 lantern:['wave/vfx',require('./lantern.cjs')]
};
const dest=new Map();
for(const [part,[dir,registry]]of Object.entries(parts)){
 for(const [name,build] of Object.entries(registry)){
  const rel=dir+'/'+name+'.mdx';assert(!dest.has(rel));dest.set(rel,{part,build})
 }
}
function make(rel,out){
 const job=dest.get(rel);
 if(!job)return;
 const {m}=job.build();
 if(!rel.startsWith('wave/units/'))require('./phrases.cjs').orchestrate(m,rel);
 const buf=encode(m),file=path.join(out,rel);
 const geo=m.Geosets.length,vertices=m.Geosets.reduce((s,g)=>s+g.Vertices.length/3,0),tris=m.Geosets.reduce((s,g)=>s+g.Faces.length/3,0);
 writeFile(file,buf);
 return {rel,part:job.part,geo,emit:m.ParticleEmitters2.length,bytes:buf.length,vertices,tris,bones:m.Bones.length}
}
module.exports={make,available:rel=>dest.has(rel),atlas};
if(require.main===module){
 const arg=(key,d=null)=>process.argv.includes(key)?process.argv[process.argv.indexOf(key)+1]:d;
 const base=path.resolve(arg('--out',source)),subset=arg('--part'),only=arg('--only'),items=[];
 atlas(base);
 for(const [rel,{part}] of dest){
  if((subset&&subset!==part)||(only&&path.basename(rel,'.mdx')!==only))continue;
  items.push(make(rel,base))
 }
 assert(items.length>0,'no matching assets');
 if(arg('--manifest'))writeFile(arg('--manifest'),Buffer.from(JSON.stringify(items,null,2)+'\n'));
 console.log('Starcourt',items.length,'models,',items.reduce((t,r)=>t+r.tris,0),'triangles,',items.reduce((t,r)=>t+r.bytes,0),'bytes')
}
