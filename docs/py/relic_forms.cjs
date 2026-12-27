/** Sculpted spell props. Bind-pose space is the existing Warcraft model's
 * own local space, so the original rig, tip and impact point stay intact. */
'use strict';
const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const F=a=>Float32Array.from(a),{PI,sin,cos,abs,min,max,round,sqrt,hypot}=Math,TAU=PI*2;
const add=(a,b)=>a.map((x,i)=>x+b[i]),sub=(a,b)=>a.map((x,i)=>x-b[i]);
const mul=(a,s)=>a.map(x=>x*s),unit=a=>mul(a,1/(hypot(...a)||1));
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const clamp=v=>min(1,max(0,v)),mix=(x,y,t)=>x+(y-x)*t;
const paint='common\\textures\\SpireInlay.blp';
// Dark enamel, antiqued gold, polished steel, celadon, sapphire, violet,
// pearl, ruby, midnight, sea glass, vermilion and luminous accents.
const stops=[
 '070a18 10162e 242e4b 464e73 889abe','4b2118 9f5427 e5a246 ffdf82 fff9cd',
 '1c2857 426798 88badf c8ebfc ffffff','063537 0b716a 14ab99 62ebc9 d8fff2',
 '060f42 122c83 175abf 37b9f8 c0faff','140b39 452476 7655aa c59af8 fcdeff',
 '504361 968ba0 ccc4c6 f0e6cc ffffec','420a2a 801438 c32551 ff5881 ffd6c8',
 '040611 081031 122458 1b4878 3187b2','055678 119cbe 63def1 a4fafa e8ffff',
 '451620 8f2b19 dd4420 ff8e3e ffe691','6b400d f48413 ffc348 fff2a8 fffff3',
 '301747 542677 933bbf e88aff ffffff','110f2e 141928 27202e 3d3146 635578',
 '181a36 3b3e56 727e9a a2b7cd e4eef6','020512 090b1c 151724 1d2536 323948'
].map(s=>s.split(' ').map(h=>Array.from(Buffer.from(h,'hex'))));
function atlas(out){
 // One stop per texel. Adjacent palette entries interpolate continuously
 // in the direction of lighting, with padded rows between different hues.
 const {blp1}=require('./starcourt/mesh.cjs');
 const colors=Array.from({length:256},(_,i)=>{
  const c=stops[i>>4],v=(i%16)*4/15,a=Math.floor(v);
  return c[a].map((x,k)=>round(mix(x,c[min(4,a+1)][k],v-a)))
 });
 blp1(out,paint,16,colors,(u,v)=>[Math.floor(v*16)*16+Math.floor(u*16),1],128);
}
class Solid{
 constructor(){this.xyz=[];this.uv=[];this.idx=[];}
 vert(p,c,b){
  const i=this.xyz.length/3;
  this.xyz.push(...p);this.uv.push(.024+.952*clamp(b),(c+.5)/16);return i;
 }
 face(...v){this.idx.push(v[0],v[1],v[2]);if(v.length===4)this.idx.push(v[0],v[2],v[3])}
 grid(n,k,fn,close=true){
  const first=this.xyz.length/3,step=close?k:k+1;
  for(let i=0;i<=n;i++)for(let j=0;j<step;j++)this.vert(...fn(i/n,j/k,i,j));
  for(let i=0;i<n;i++)for(let j=0;j<k;j++){
   const a=first+i*step+j,b=first+i*step+(j+1)%step;
   this.face(a,b,b+step,a+step);
  }
 }
 oval(p,r,c,k=12,n=7){
  this.grid(n,k,(t,s)=>{
   const q=(t-.5)*PI,a=s*TAU,v=[cos(q)*cos(a),cos(q)*sin(a),sin(q)];
   const br=.51+.27*v[2]-.18*v[1]-.12*v[0]+.17*max(0,v[2]-.04)**6;
   return [add(p,r.map((x,i)=>x*v[i])),c,br]
  })
 }
 tube(points,c,sides=7,subdiv=2){
  const n=(points.length-1)*subdiv,at=t=>spline(points,t);
  let rings=[];
  for(let i=0;i<=n;i++){
   let t=i/n,pt=at(t),dir=unit(sub(at(t+.002).slice(0,3),at(t-.002).slice(0,3)));
   const w=unit(cross(dir,abs(dir[2])>.94?[0,1,0]:[0,0,1]));
   let x=w;
   if(i){const prev=rings[i-1][1];x=unit(sub(prev,mul(dir,prev[0]*dir[0]+prev[1]*dir[1]+prev[2]*dir[2])))}
   rings.push([pt,x,cross(dir,x)])
  }
  this.grid(n,sides,(t,s,i)=>{
   const [v,x,y]=rings[i],d=add(mul(x,cos(s*TAU)),mul(y,sin(s*TAU)));
   return [add(v.slice(0,3),mul(d,max(.03,v[3]))),c,.52+.34*d[2]-.29*d[1]+.1*sin(5*t)]
  })
 }
 // Flattened loft. Rails have separate bevel, enamel and reflective ridge.
 leaf(points,axis,base,edge,n=10){
  const profile=[[-1,0],[-.79,.38],[-.20,.87],[.02,1],[.78,.49],[1,0],[.7,-.46],[-.14,-.67],[-.84,-.3]];
  this.grid(n,profile.length,(u,v,i,j)=>{
   const p=spline(points,u),d=unit(sub(spline(points,u+.01).slice(0,3),spline(points,u-.01).slice(0,3)));
   const side=unit(cross(d,axis)),norm=unit(cross(side,d)),[a,h]=profile[j];
   let w=max(.034,p[3]),depth=min(w*.32,4.6);
   const b=[.94,.25,.41,.89,.53,.99,.59,.26,.43][j];
   return [add(add(p.slice(0,3),mul(side,w*a)),mul(norm,h*depth)),j===0||j===5?edge:base,b+.08*sin(9*u)]
  })
 }
 torus(p,rx,ry,tube,c,rot=0,n=20){
  this.grid(n,5,(u,v)=>{
   let a=TAU*u,b=TAU*v;
   const y=(ry+tube*cos(b))*sin(a),z=tube*sin(b);
   return [add(p,[(rx+tube*cos(b))*cos(a),y*cos(rot)-z*sin(rot),z*cos(rot)+y*sin(rot)]),c,.61+.31*sin(b)+.13*sin(5*a)]
  })
 }
 change(fn){for(let i=0;i<this.xyz.length;i+=3){let p=fn(this.xyz.slice(i,i+3));for(let j=0;j<3;j++)this.xyz[i+j]=p[j]}return this}
}
function spline(p,u){
 const q=clamp(u)*(p.length-1),i=min(p.length-2,Math.floor(q)),s=q-i;
 const a=p[max(0,i-1)],b=p[i],c=p[i+1],d=p[min(p.length-1,i+2)];
 return b.map((v,j)=>v+.5*s*(c[j]-a[j]+s*(2*a[j]-5*v+4*c[j]-d[j]+s*(3*(v-c[j])+d[j]-a[j]))))
}
function mount(m){
 function material(fm){
  let id=m.Textures.findIndex(t=>t.Image===paint);
  if(id<0)id=m.Textures.push({Image:paint,ReplaceableId:0,Flags:0})-1;
  let mid=m.Materials.findIndex(mat=>mat.Layers[0].TextureID===id&&mat.Layers[0].FilterMode===fm);
  if(mid<0)mid=m.Materials.push({PriorityPlane:fm===4?3:0,RenderMode:1,Layers:[{
   Shading:49|(fm===1?0:128),FilterMode:fm,TextureID:id,TVertexAnimId:null,CoordId:0,Alpha:1
  }]})-1;
  return mid
 }
 return (id,mesh,fm=1,level=1)=>{
  assert(mesh.idx.length&&mesh.xyz.every(Number.isFinite)&&mesh.xyz.length/3<65535);
  // Split colour boundaries so interpolation never samples a different metal.
  const copies=new Map();
  for(let i=0;i<mesh.idx.length;i+=3){
   const rows=mesh.idx.slice(i,i+3).map(j=>mesh.uv[2*j+1]);
   const v=rows[1]===rows[2]?rows[1]:rows[0];
   rows.forEach((y,k)=>{
    if(v===y)return;
    const j=mesh.idx[i+k],key=j+':'+v;
    if(!copies.has(key)){
     copies.set(key,mesh.xyz.length/3);
     mesh.xyz.push(...mesh.xyz.slice(3*j,3*j+3));mesh.uv.push(mesh.uv[2*j],v);
    }
    mesh.idx[i+k]=copies.get(key)
   })
  }
  const g=m.Geosets[id],verts=mesh.xyz,n=verts.length/3;
  assert((g.Groups.length===1||m.Nodes[g.Groups[0][0]].Name==='joint1')&&n<65535,m.Info.Name+' different rig '+id);
  const normals=Array(n*3).fill(0);
  for(let i=0;i<mesh.idx.length;i+=3){
   let ids=mesh.idx.slice(i,i+3),[a,b,c]=ids.map(j=>verts.slice(3*j,3*j+3));
   const q=cross(sub(b,a),sub(c,a));
   for(let h of ids)for(let j=0;j<3;j++)normals[3*h+j]+=q[j]
  }
  for(let j=0;j<n;j++){
   let q=normals.slice(3*j,3*j+3);q=hypot(...q)<.001?[0,0,1]:unit(q);
   for(let i=0;i<3;i++)normals[3*j+i]=q[i];
  }
  Object.assign(g,{Vertices:F(verts),Normals:F(normals),TVertices:[F(mesh.uv)],Faces:new Uint16Array(mesh.idx),VertexGroup:new Uint8Array(n),MaterialID:material(fm)});
  if(g.Groups.length===2) g.VertexGroup.fill(id===1?1:0);
  const points=[0,1,2].map(j=>g.Vertices.filter((_,i)=>i%3===j));
  for(const extent of [g,...(g.Anims||[])]){
   extent.MinimumExtent=F(points.map(q=>min(...q)));
   extent.MaximumExtent=F(points.map(q=>max(...q)));
   extent.BoundsRadius=hypot(...points.map(q=>max(...q.map(abs))));
  }
  const anim=m.GeosetAnims.find(x=>x.GeosetId===id);
  if(anim){anim.Flags|=2;anim.Color=F([level,level,level]);}
 }
}
function brand(g,height,theme,thin=false){
 // Sword points to z=0. A double edge, central fuller and gemstone run
 // down a solid diamond cross-section. Avoid a white luminous rectangle.
 const [metal,enamel,gem]=theme,W=thin?14:27;
 const stops=[[0,0,0],[.072,.42,.51],[.235,.73,.75],[.55,.92,.84],[.60,.75,.88],[.637,1,.87],[.69,.82,1],[.72,1.04,1]];
 const profile=[[-1,0,2,.98],[-.765,.40,2,.67],[-.58,.54,metal,.88],[-.32,.88,metal,.64],[-.27,.69,0,.2],[-.12,.92,enamel,.42],[0,1,gem,.9],[.12,.92,enamel,.48],[.27,.69,0,.07],[.32,.88,metal,.27],[.58,.55,metal,.52],[.765,.4,2,.96],[1,0,2,.68]];
 const crossSection=profile.concat(profile.slice(1,-1).reverse().map(([x,y,c,l])=>[x,-y,c,l]));
 g.grid(stops.length-1,crossSection.length,(_,v,i,j)=>{
  const [q,w,d]=stops[i],[x,y,c,b]=crossSection[j];
  return [[y*d*W*.38,x*w*W,height*q],c,b+.093*sin(17*q)]
 });
 for(let sign of [-1,1]){
  for(let j=0;j<5;j++){
   const z=(.26+.067*j)*height;
   g.tube([[sign*W*.32,-.065*W,z,.34],[sign*W*.34,-.195*W,z+7,1.14],[sign*W*.32,0,z+15,.37],[sign*W*.34,.195*W,z+7,1.14],[sign*W*.32,-.065*W,z,.34]],1,4,1)
  }
 }
 const base=height*.708,span=thin?height*.105:height*.175;
 for(let s of [-1,1]){
  for(let j=0;j<3;j++){
   const tip=span*(1-.171*j),h=(.47-.47*j)*span;
   g.leaf([[0,s*4,base,4],[j*1.5,s*tip*.31,base+span*(.18-.15*j),span*(.113-.012*j)],[0,s*tip*.67,base+h*.39,span*.076],[0,s*tip,base+h,.12]],
    [1,0,0],j===1?enamel:1,j===1?gem:11,7)
  }
  g.tube([[0,s*span*.15,base,2],[1,s*span*.44,base+.21*span,3.3],[0,s*span*.72,base+.13*span,1],[0,s*span*.87,base-.08*span,.13]],11,6);
 }
 g.tube([[0,0,base,13],[0,0,base+17,10],[0,0,height*.767,7],[0,0,height*.905,6],[0,0,height*.927,8]],0,10);
 for(let z of [.692,.74,.763,.793,.823,.853,.883,.912]){
  const r=z<.75?13:7.3;
  g.torus([0,0,z*height],r,r,z<.75?2.8:1.32,1,0,10)
 }
 for(let side of [-1,1]){
  g.oval([side*9,0,base],[6,thin?15:19,27],1,8,5);
  g.oval([side*14,0,base+1],[5,thin?9:13,19],gem,8,4);
 }
 g.oval([0,0,.94*height],[10,13,.04*height],1,8,5);
 g.oval([0,0,.954*height],[11,8,.046*height],gem,8,4);
 return g
}
function shaftGlow(g,h,c){
 for(let s of [-1,1])g.tube([[0,s*.8,h*.09,.2],[0,s*6,h*.29,1.9],[0,s*9,h*.59,2.1],[0,s*14,h*.665,.18]],c,5,2);
 return g
}
function steel(m,name,put){
 const ice=name==='LotusVerdict',gold=name==='H019_Judgement',high=name==='MirrorVerdict';
 if(ice||gold||high){
  const h=ice?542:high?540:437;
  const g=brand(new Solid(),h,ice?[3,0,9]:high?[2,0,5]:[2,8,11],high);
  if(gold)g.change(([x,y,z])=>[x*.43+y*1.19,y*.43-x*1.19,z]);
  if(ice)g.change(([x,y,z])=>[y,-x,z]);
  put(ice?8:gold?5:78,g);
  if(gold){
   const edge=shaftGlow(new Solid(),h,9);
   put(6,edge.change(([x,y,z])=>[x*.43+y*1.19,y*.43-x*1.19,z]),4,.29);
   for(let i=7;i<20;i++){
    const a=m.GeosetAnims.find(a=>a.GeosetId===i);a.Flags|=2;a.Color=F([.048,.093,.14]);
   }
  }
  if(high){
   const g2=new Solid();
   for(const s of [-1,1]){
    g2.leaf([[3,s*4,383,1],[4,s*22,403,4],[4,s*48,406,3],[2,s*55,425,.09]],[1,0,0],5,9);
    // The matching aura follows the original Qingming bone.
   }
   put(82,shaftGlow(g2,h,9),4,.59);
  }
 }
 if(name==='SkyRuin'){
  const g=brand(new Solid(),505,[0,10,11]).change(([x,y,z])=>[x+.117*z,y*1.29,z+6]);
  put(9,g);for(let i=10;i<=17;i++){let a=m.GeosetAnims.find(a=>a.GeosetId===i);a.Flags|=2;a.Color=F([.49,.25,.13])}
 }
}
module.exports={atlas};
module.exports.extras=['dafeiyu/models/WhaleSpiritUlt.mdx','jinhsi/models/JadeHerald.mdx','jinhsi/models/Yearfall.mdx','wave/vfx/SoulLantern.mdx','ranger/models/KestrelSunfall.mdx'];
function cetacean(put){
 const g=new Solid(),lights=new Solid();
 const curve=[[157,-32,.5,.6],[151,-19,32,33],[136,-3,49,51],[111,17,59,60],[80,30,60,58],[38,42,58,55],[-6,44,52,48],[-48,36,42,38],[-86,20,30,27],[-118,-2,20,18],[-146,-26,12,11],[-170,-46,9,7],[-177,-50,2,1]];
 function skin(t,a,o=0){
  const [x,z,r,h]=spline(curve,t);
  return [x,(r+o)*sin(a),z+(h+o)*cos(a)]
 }
 // Dorsal ridge, blue flanks, pale underbelly. Separate vertices along the waterline.
 for(let [a,b,c] of [[-1.13,1.13,8],[1.13,2.08,4],[-2.08,-1.13,4],[2.08,TAU-2.08,6]]){
  g.grid(42,10,(u,v)=>{
   const w=mix(a,b,v),l=cos(w),glint=max(0,cos(w+.48))**12;
   return [skin(u,w),c,(c===6?.9+.29*l:.41+.23*l+.29*glint)+.09*sin(11*u+3*w)]
  },false)
 }
 g.leaf([[40,0,94,4],[16,0,101,17],[-7,0,120,10],[-35,0,135,.2]],[0,-1,0],4,9);
 for(const s of [-1,1]){
  const fin=[[72,s*46,19,8],[55,s*72,12,24],[17,s*107,3,20],[-22,s*128,2,11],[-57,s*148,18,.2]];
  const fluke=[[-148,s*3,-28,2],[-175,s*20,-44,20],[-187,s*50,-38,19],[-198,s*75,-23,10],[-213,s*92,-2,.1]];
  for(let f of [fin,fluke]){
   g.leaf(f,[0,0,1],4,9,16);
   g.tube(f.map(([x,y,z,r])=>[x,y,z+min(5,r*.31),max(.2,r*.066)]),1,5,4)
  }
  const spot=skin(.237,2.04*s,0);
  g.oval(spot,[11,6,8],1);
  g.oval(add(spot,[1,2*s,-.2]),[8,6,6.2],15);
  lights.oval(add(spot,[4,7*s,1]),[2.6,1.8,2.9],9,8,4);
  const lip=[0,.03,.08,.13,.17,.206].map((t,i)=>[...skin(t,s*(2.43-.34*t),1.12),i===5?.34:1.6]);
  g.tube(lip,0,6,4);
  g.tube(lip.map(([x,y,z,r])=>[x,y,z-2.6,r]),1,5,3);
  for(let k=0;k<4;k++){
   const pts=Array.from({length:8},(_,j)=>[...skin(.065+.065*j,s*(3.04-k*.17+.08*sin(j*.6)),.37),j===7?.08:.68]);
   g.tube(pts,2,4,2);
  }
  for(let k=0;k<2;k++){
   const pts=Array.from({length:17},(_,j)=>[...skin(.083+.05*j,s*(1.17+.51*k+.19*sin(j*.63+2*k)),.8),.27+1.22*sin(PI*j/16)]);
   g.tube(pts,k?1:9,5,2);
   for(let j=2;j<16;j+=2){
    const r=(j===6?4:2.5)*(1-j*.027);
    lights.oval(pts[j].slice(0,3),[r*1.63,r,r],k?11:9,7,4)
   }
  }
  // Constellations follow the curved back, away from the silhouette.
  const pts=Array.from({length:9},(_,i)=>[...skin(.18+.055*i,s*(.65+.21*sin(i*2.17)),1.5),.62]);
  lights.tube(pts,9,4,1);
  for(let [i,p] of pts.entries()){
   const r=i%3===1?3.8:2; lights.oval(p.slice(0,3),[r,r,r],9,6,3)
  }
 }
 put(1,g,1);put(2,lights,4,.94)
}
function loong(put,coil){
 const body=new Solid(),head=new Solid(),silk=new Solid(),filigree=new Solid(),light=new Solid();
 const path=t=>coil?[-94-184*sin(6.06*t),184*(1-cos(6.06*t)),27-196*t+23*sin(10*t)]:
  [-94-535*t,105*sin(6.9*t)*sin(PI*t),26+122*sin(5.2*t)+40*t];
 const at=(u,a,r=1)=>{
  const tangent=unit(sub(path(u+.0008),path(u-.0008))),side=unit(cross(tangent,[0,0,1]));
  const normal=unit(cross(side,tangent)),w=(34-33.6*u**1.54)*r;
  return add(path(u),add(mul(normal,w*cos(a)),mul(side,w*sin(a))))
 };
 for(let [p,q,c,k] of [[-2.18,2.18,3,14],[2.18,TAU-2.18,6,5]]){
  body.grid(coil?83:63,k,(u,v)=>{
   const a=mix(p,q,v),s=cos(u*TAU*19+abs(a)*2.3);
   return [at(u,a,1+s*.025),c,.53+.21*cos(a)-.16*sin(a)+.12*s]
  },false)
 }
 // Scalloped spine and two continuous gold veins ride the changing tangent.
 for(const s of [-1,1]){
  for(let [angle,c,r] of [[2.18,1,1.55],[.99,9,1.2]]){
   const arc=Array.from({length:31},(_,i)=>[...at(i/31,s*(angle+.04*cos(i*1.9)),1.03),r*(1-i/33)]);
   filigree.tube(arc,c,4,2)
  }
  for(let i=0;i<14;i++){
   const t=.035+i*.064,k=(1-t)*9;
   silk.leaf([[...at(t,.4*s,.8),1],[...at(t+.024,.37*s,1.37),k],
    [...at(t+.055,.24*s,1.72),k*.49],[...at(t+.094,.36*s,1.67),.08]], [0,1,0],i%3===0?1:3,9,5);
   if(i%2===0)light.oval(at(t+.022,.99*s,1.05),[k*.36,k*.33,k*.34],11,6,3)
  }
 }
 const profile=[[-141,23,9,9],[-112,25,33,35],[-91,28,44,45],[-68,27,43,41],[-52,21,33,26],[-35,17,27,17],[-14,20,28,16],[-4,22,19,12],[1,22,1,1]];
 head.grid(26,20,(u,v)=>{
  const [x,z,r,h]=spline(profile,u),a=v*TAU;
  return [[x,sin(a)*r,z+cos(a)*h],3,.49+.25*cos(a)-.22*sin(a)+.09*sin(u*19)]
 });
 head.tube([[-84,0,6,29],[-53,0,-1,17],[-31,0,-11,12],[-11,0,-14,8]],6,12,3);
 head.oval([-13,0,-15],[8,19,6.3],6);
 filigree.oval([-71,0,67],[17,13,9],1);
 light.oval([-69,0,73],[12,9,8],9);
 for(const s of [-1,1]){
  const pt=(x,y,z,r)=>[x,y*s,z,r];
  const fan=(v,c=3)=>silk.leaf(v.map(a=>pt(...a)),[0,s,.2],c,6,8);
  const gold=v=>filigree.tube(v.map(a=>pt(...a)),1,7,3);
  // Swept brows, recessed eye, muzzle, fang and a double-tined antler.
  head.oval([-58,32*s,30],[14,7,9],0,10,5);
  light.oval([-54,37*s,30],[8,4,5.5],11,10,4);
  silk.oval([-52,40*s,30],[1.8,2,4],15,6,4);
  head.oval([-11,15*s,32],[5,3,4],0,7,4);
  gold([[-37,23,31,1],[-59,35,43,6],[-96,46,57,4],[-134,56,66,.12]]);
  gold([[-87,22,52,10],[-109,32,75,8],[-141,33,87,5],[-168,41,116,3],[-205,55,129,.2]]);
  gold([[-117,33,80,6],[-133,42,101,4],[-134,44,126,.1]]);
  gold([[-145,34,93,5],[-171,32,92,3],[-198,39,101,.1]]);
  for(let k=0;k<5;k++)fan([[-62,28,28,1],[-93,41+k,42-13*k,13],[-126,54+k*2,52-17*k,11],[-178+k*8,58,77-30*k,.08]],k%2?3:9);
  head.tube([pt(-8,18,9,4.2),pt(-7,19,3,3.3),pt(-13,17,-6,.28)],6,7,3);
  gold([[-30,21,10,3.4],[-14,34,11,3],[-2,61,27,2.7],[-31,86,32,2.2],[-91,113,20,1.8],[-135,140,44,.08]]);
  fan([[-19,9,-13,3],[-27,17,-25,7],[-66,16,-37,6],[-97,29,-63,.1]],9);
  const tail=path(1);
  for(let i=0;i<3;i++){
   const d=unit(sub(tail,path(.97))),w=unit(cross(d,[0,0,1]));
   const end=(x,y,z,r)=>[...add(add(add(tail,mul(d,x)),mul(w,y*s)),[0,0,z]),r];
   silk.leaf([end(-28,0,0,1),end(4,8,0,6),end(37,13+i*7,6-i*7,8),end(98-i*18,18+i*14,25-i*19,.15)],[0,0,1],i===1?1:3,9,7);
  }
 }
 ;[body,head,silk,filigree,light].forEach((g,i)=>put(i,g,i===4?4:1))
}
module.exports.refine=(m,name)=>{
 const put=mount(m);
 steel(m,name,put);
 if(name==='WingEcho')wing(put);
 if(name==='SoulLantern')lantern(put);
 if(name==='H017_NineTails'){
  kitsune(put);
  const anim=id=>m.GeosetAnims.find(a=>a.GeosetId===id);
  for(const id of [1,2,3])anim(id).Alpha=structuredClone(anim(0).Alpha)
 }
 if(name==='H016_Axe')cleaver(put);
 if(['H019_Lance','H019_Return','KestrelPierce','KestrelRime','KestrelSunfall'].includes(name)){
  arrows(put,name);
  for(const id of name.startsWith('H019')?[4,5,6,11,12]:name==='KestrelPierce'?[1,2,3,4]:[1,2,3,5,6,7,9,10,11]){
   const a=m.GeosetAnims.find(k=>k.GeosetId===id);
   if(a){a.Flags|=2;a.Color=F([.19,.25,.37])}
  }
 }
 if(name==='WhaleSpiritUlt')cetacean(put);
 if(['JadeHerald','Yearfall','JadeAscent'].includes(name))loong(put,name==='JadeAscent');
};
function wing(put){
 const g=new Solid(),coat=new Solid(),tips=new Solid();
 for(let row=0;row<3;row++){
  const k=[10,9,7][row];
  for(let i=0;i<k;i++){
   const t=i/(k-1),l=1-.26*row,x=t*81,y=7+20*t-row*3,z=20+89*t-28*t*t;
   const dx=(32+66*t)*l,dz=(-56+86*t+26*t*t)*l;
   const p=[[x,y,z,2],[x+.25*dx,y-8,z+dz*.42+7,7.8],[x+.58*dx,y-11,z+.68*dz+6,9-row],[x+.86*dx,y-6,z+.89*dz+5,4],[x+dx,y,z+dz,.05]];
   (row?coat:g).leaf(p,[0,-1,.15],row===1?5:0,row===1?12:5,9);
   coat.tube(p.map(([x,y,z,w])=>[x,y-2.4,z,max(.115,w*.092)]),row===2?1:5,4,2);
   if(i%2===0)tips.tube(p.slice(2).map(([x,y,z,w])=>[x,y-2.7,z,max(.06,w*.15)]),row===2?11:12,4,2);
  }
 }
 coat.tube([[-8,0,15,2],[9,-1,46,7],[44,4,87,6],[85,17,108,3],[115,15,133,.1]],1,8,4);
 coat.oval([28,-7,57],[13,6,16],1);
 tips.oval([28,-11,57],[8,5,12],12);
 put(0,g,1);put(1,coat,1);put(2,tips,4,.9)
}
function lantern(put){
 const g=new Solid(),flame=new Solid(),profile=[[0,5],[7,9],[9,16],[15,13],[22,17],[36,21],[49,17],[54,14],[58,23],[66,9],[69,5],[78,.1]];
 for(let i=0;i<profile.length-1;i++){
  g.grid(1,12,(t,v,j,k)=>{
   const [z,r]=profile[i+j],b=v*TAU;
   return [[r*cos(b),r*sin(b),z+((i+j===8&&k%2===0)?6:0)],i>2&&i<7?3:i%2?1:0,(k%2?.96:.29)-.08*sin(b)]
  })
 }
 for(let j=0;j<6;j++){
  const a=j*TAU/6,p=(r,z,w)=>[cos(a)*r,sin(a)*r,z,w];
  g.tube([p(8,8,1),p(16,13,1.9),p(22,36,1.4),p(16,53,1.7),p(25,64,.28)],1,6,2);
  g.tube([p(3,73,1),p(11,66,1.7),p(21,62,1),p(29,66,.2)],1,5,3);
  g.tube([p(14,12,.54),p(18,5,.4),p(18,-4,1.8),p(19,-14,.06)],7,5,3);
  flame.leaf([p(17,16,.1),p(20,28,4),p(21,36,6),p(20,43,3),p(17,51,.15)],[cos(a),sin(a),0],9,11);
 }
 for(let [z,r] of [[8,14],[15,14],[53,16],[58,21],[69,6]])g.torus([0,0,z],r,r,1.43,1,0,12);
 g.torus([0,0,78],6,6,1.2,1,PI/2);
 flame.oval([0,0,76],[4,4,7],11);
 put(0,g);put(1,flame,4,.74)
}
function kitsune(put){
 const g=new Solid(),ink=new Solid(),eyes=new Solid(),gold=new Solid();
 // Convex ceramic face tapers into a raised snout.
 const skull=[[0,-17,-64],[19,-18,-47],[44,-8,-24],[61,-4,2],[59,1,26],[43,5,47],[0,7,57]];
 g.grid(25,32,(t,u)=>{
  const [r,y,z]=spline(skull,t),a=TAU*u;
  return [[r*sin(a),y-.57*r*cos(a)-9*max(0,cos(a))**6,z],6,.49+.28*cos(a)+.13*t-.2*sin(a)]
 });
 for(const s of [-1,1]){
  const b=(mesh,ps,c=7,e=c)=>mesh.leaf(ps.map(([x,y,z,w])=>[x*s,y,z,w]),[0,-1,0],c,e);
  b(g,[[30,2,15,14],[49,2,40,26],[65,-3,67,16],[82,-9,94,.24]],6,1);
  b(ink,[[44,-9,35,1],[53,-11,48,14],[63,-11,62,9],[78,-12,87,.1]]);
  b(ink,[[5,-43,-10,.1],[23,-41,-5,8],[40,-35,2,8],[58,-23,23,.12]],0,7);
  b(eyes,[[9,-45,-9,.1],[24,-43,-5,3.7],[40,-37,4,3],[51,-30,14,.1]],11,10);
  b(ink,[[4,-44,6,.1],[19,-43,14,4],[37,-36,21,6],[51,-21,36,.1]]);
  for(let j=0;j<2;j++){
   b(ink,[[9+j*4,-46,-43+13*j,.15],[22,-37,-29+10*j,3],[41,-29,-18+9*j,4],[57,-18,-8+7*j,.18]]);
   b(g,[[27,-5,-20+9*j,11],[56,-11,-15+j*18,12],[73,-11,-2+j*15,.1]],6,1)
  }
  gold.tube([[s*58,-1,11,1.5],[s*68,0,-26,1.2],[s*66,-3,-42,1.9],[s*70,-4,-75,.1]],1,6);
  gold.oval([s*66,-3,-42],[6,5,9],7);
 }
 g.oval([0,-42,-37],[11,7,6],0);
 gold.oval([0,-42,25],[11,4,17],1);
 eyes.oval([0,-46,25],[6,4,12],7);
 put(0,g);put(1,ink);put(2,eyes,4);put(3,gold)
}
function cleaver(put){
 const g=new Solid();
 g.tube([[9,0,66,7],[35,0,66,11],[134,0,66,7],[232,0,66,13],[281,0,66,10],[317,0,66,.3]],13,10);
 for(let i=0;i<11;i++)g.tube([[26+17*i,0,66,10],[30+17*i,0,66,10]],i%3?14:1,8,1);
 for(let s of [-1,1]){
  const edge=(t,x)=>[x+41*sin(t*PI)-44*t,150*t*s,68+27*t];
  for(const [l,r,c,br] of [[0,.23,1,.6],[.23,.69,13,.39],[.69,.77,10,.9],[.77,1,2,.97]]){
   g.grid(14,4,(t,v,i,j)=>{
    const u=j%3===0?l:r,w=(1-t**1.6),th=(1-u*.88)*19*w;
    return [add(edge(t,mix(201+43*sin(PI*t),338,mix(u,1,t**7))),[0,0,j<2?th:-th]),c,br-.18*(j%2)+.19*sin(8*t)]
   })
  }
  g.leaf([[236,0,83,13],[219,44*s,88,16],[178,92*s,100,11],[144,159*s,127,.14]],[0,0,1],1,10);
  g.oval([250,0,68+23*s],[27,25,12],1);
  g.oval([250,0,68+32*s],[19,19,10],10);
 }
 put(0,g,2)
}
function arrows(put,name){
 const volley=['KestrelRime','KestrelSunfall'].includes(name),bow=name==='KestrelPierce';
 const color=name==='KestrelRime'?9:1,metal=bow?2:color;
 for(let j=0;j<(volley?3:1);j++){
  const g=new Solid();
  for(let i=0;i<(volley?4:1);i++){
   const r=[72,174,267][j],a=(i+j/3)*PI/2;
   const p=([x,y,z])=>volley?[r*cos(a)+x+.19*z,r*sin(a)+y,8+z]:bow?[-z*.78,y,65+x]:[680-z*1.72,1.36*y,48+1.36*x];
   const first=g.xyz.length;
   g.tube([[0,0,32,3.8],[0,0,57,3],[0,0,134,2.8],[0,0,170,2.2]],0,7,1);
   g.tube([[0,0,0,.15],[0,0,33,9],[0,0,46,4],[0,0,52,4.5]],metal,6,1);
   for(const s of [-1,1]){
    g.leaf([[0,0,3,.1],[0,7*s,29,6],[0,14*s,42,5],[0,19*s,58,.12]],[1,0,0],2,metal,4);
    for(let axis=0;axis<2;axis++){
     const u=axis?s:0,v=axis?0:s;
     g.leaf([[0,0,115,.2],[u*6,v*6,133,6],[u*11,v*11,154,7],[u*17,v*17,169,.05]],[v,-u,0],metal,2,4)
    }
   }
   for(let k=first;k<g.xyz.length;k+=3)g.xyz.splice(k,3,...p(g.xyz.slice(k,k+3)))
  }
  put(volley?j*4:bow?0:3,g)
 }
}
// [original Birth end, fixed contact through, new Birth end] in ms.
// Hero movement, PRE2 bursts, damage callbacks and looping clips keep their clocks.
const timing={
 SunRend:[630,90,880],
 Earthfall:[745,135,1060],
 BloodNova:[470,60,690],
 SkyRuin:[1360,126,1770],
 // Two shield bursts have strict 700 / 720 ms presentation budgets.
 SunCrash:[660,120,680],
 SunShatter:[686,85,700],
 Sunfall:[560,160,848],
 KestrelSunfall:[610,160,808],
 KestrelRime:[610,160,768],
 LotusStorm:[680,185,884],
 LotusVerdict:[845,92,1270],
 TidalCut:[540,128,785],
 JadeAscent:[855,100,1310],
 JadeHerald:[715,165,1125],
 SunBloom:[615,94,862],
 Yearfall:[920,650,1140],
 Yearburst:[680,100,1060],
 PetalCut:[710,162,975],
 CrossingEchoes:[740,175,1010],
 WingArc:[410,70,652],
 LampMark:[520,74,806],
 H015_VenomClaw:[810,140,1055],
 H015_WindHit:[548,68,731],
 H015_FangBreak:[1340,164,1650],
 H016_Axe:[650,79,945],
 H016_Crater:[950,120,1220],
 H016_Sunfire:[740,105,1050],
 H017_Foxfire:[840,130,1120],
 H017_Knot:[840,116,1090],
 H017_NineTails:[960,154,1480],
 H018_Vesper:[1080,174,1360],
 H018_Briar:[880,114,1170],
 H018_Coronation:[1360,192,1840],
 H019_Nova:[840,135,1130],
 H019_Judgement:[1480,166,2080],
};
module.exports.retime=function(m,name,invert=false){
 if(!timing[name])return;
 const [old,hit,end]=timing[name],from=invert?end:old,to=invert?old:end;
 const s=m.Sequences[0];
 if(s.Interval[1]===to)return;
 assert(s.Interval[0]===0&&s.Interval[1]===from&&s.Name.startsWith('Birth'),name+' unexpected interval');
 const warp=t=>t<=hit?t:t>=from?t+to-from:hit+round((t-hit)*(to-hit)/(from-hit));
 const seen=new Set();
 function visit(o){
  if(!o||typeof o!=='object'||ArrayBuffer.isView(o)||seen.has(o))return;
  seen.add(o);
  if(Array.isArray(o.Keys)){
   if(o.GlobalSeqId==null)for(const key of o.Keys)key.Frame=warp(key.Frame);
  }else for(const x of Object.values(o))visit(x)
 }
 for(const prop of ['GeosetAnims','Materials','TextureAnims','Bones','Helpers'])visit(m[prop]);
 for(const seq of m.Sequences)seq.Interval=seq.Interval.map(warp)
};
