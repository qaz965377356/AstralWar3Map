'use strict';
const {fs,path,war,assert,bin,source,writeFile,atlas,encode}=require('./mesh.cjs');
const a=require('./actors.cjs');
const faces={Lamplighter:24,Nocturne:3,EmberHeir:4,WyrmAscendant:4};
const units=[
 ['wave/units/Hoarfrost',a.lich],
 ['wave/units/SilkQueen',a.queen],
 ['wave/units/Webling',a.web],
 ['dragonknight/models/EmberHeir',a.heir],
 ['dragonknight/models/WyrmAscendant',a.wyrm],
 ['wave/models/Nocturne',a.nocturne],
 ['wave/models/Lamplighter',a.milo],
];
function equip(input,out,filter=''){
 atlas(out);
 const items=[];
 for(const [slug,design] of units){
  const who=path.basename(slug),rel=slug+'.mdx';
  if(filter&&filter!==who)continue;
  const data=fs.readFileSync(path.join(input,rel)),m=war.parseMDX(bin(data));
  const r=a.begin(m);
  if(who==='Lamplighter'){
   require('./gaze.cjs').atlas(out);require('./gaze.cjs').attach(r);
   require('./phrasing.cjs').lamp(m)
  }
  design(r);
  assert(m.Nodes.length<=255,who);
  const buffer=encode(m);
  const tris=m.Geosets.reduce((s,g)=>s+g.Faces.length/3,0),bytes=buffer.length;
  assert(tris<12000);
  const geo=m.Geosets.length,nodes=m.Nodes.length,bones=m.Bones.length;
  writeFile(path.join(out,rel),buffer);
  items.push({rel,tris,bytes,geo,nodes,bones});
  if(faces[who]){
   const relFace=slug+'_Portrait.mdx',face=war.parseMDX(bin(fs.readFileSync(path.join(input,relFace))));
   // Reduced portraits keep the pivots of stripped socket nodes. Discard only the unreferenced tail.
   assert(face.Nodes.every((n,i)=>n.ObjectId===i)&&face.PivotPoints.length>=face.Nodes.length);
   face.PivotPoints.length=face.Nodes.length;
   const portrait=a.begin(face);
   if(who==='Lamplighter')require('./gaze.cjs').attach(portrait,true);
   a.portrait(portrait,r,faces[who]);
   const payload=encode(face);
   writeFile(path.join(out,relFace),payload);
   items.push({rel:relFace,tris:face.Geosets.reduce((s,g)=>s+g.Faces.length/3,0),
    bytes:payload.length,geo:face.Geosets.length,nodes:face.Nodes.length,bones:face.Bones.length})
  }
 }
 assert(items.length>0);
 return items
}
module.exports={units,equip};
if(require.main===module){
 const arg=(key,d=null)=>process.argv.includes(key)?process.argv[process.argv.indexOf(key)+1]:d;
 const items=equip(path.resolve(arg('--base',source)),path.resolve(arg('--out',source)),arg('--only',''));
 console.table(items);
 if(arg('--manifest'))writeFile(arg('--manifest'),Buffer.from(JSON.stringify(items,null,2)+'\n'));
}
