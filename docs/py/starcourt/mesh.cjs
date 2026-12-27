/** Warcraft III classic: authored surfaces, grouped skinning and emission bands.
 * All geometry in model-local space. Angles in radians unless named degrees.
 */
'use strict';
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../../..'), source=path.join(root,'map/resource');
const war=require(require.resolve('war3-model',{paths:[path.join(root,'tools/vfx_toolkit')]}));
const {PI,sin,cos,atan2,min,max,hypot,abs,sqrt,floor,ceil,round,exp}=Math;
const TAU=PI*2, DEG=PI/180, O=[0,0,0], X=[1,0,0], Y=[0,1,0], Z=[0,0,1];
const F=v=>Float32Array.from(v), U=v=>Uint32Array.from(v), B=v=>Uint8Array.from(v);
const add=(p,q)=>p.map((x,i)=>x+q[i]), sub=(p,q)=>p.map((x,i)=>x-q[i]);
const mul=(p,w)=>p.map(x=>x*w), dot=(p,q)=>p.reduce((a,x,i)=>a+x*q[i],0);
const cross=([x,y,z],[i,j,k])=>[y*k-z*j,z*i-x*k,x*j-y*i];
const unit=p=>mul(p,1/(hypot(...p)||1)), polar=(a,r,z)=>[cos(a)*r,sin(a)*r,z];
const sat=t=>max(0,min(1,t)), mix=(x,y,u)=>x+(y-x)*u, smooth=t=>sat(t)**2*(3-2*sat(t));
const S=(t,a,b)=>smooth((t-a)/(b-a)), bell=(t,a,w)=>exp(-(((t-a)/w)**2));
const fade=(t,a,b,c,d)=>S(t,a,b)*(1-S(t,c,d));
const hex=c=>Array.from(Buffer.from(c,'hex')),rgb=c=>F(hex(c).map(n=>n/255));
const palette='common\\textures\\CourtSilk.blp', pen='common\\textures\\CourtStroke.blp';
const mats={
 ink:0,gold:1,celadon:2,mint:3,dawn:4,red:5,amethyst:6,iris:7,sea:8,
 moon:9,snow:10,flame:11,ash:12,ruby:13,steel:14,onyx:15,
};
const ramps=[
 '04091a 0b1228 12233e 263e58 518297', // ink
 '561b15 954422 e08c3c f8cf74 fff4b3',
 '091933 084858 078680 32ccaf 96ffd2',
 '0a554f 1daca6 5cead2 bbffe0 f9fff3',
 '632d2a a25933 ffad44 ffe39b ffffdd',
 '28091e 641725 ab2933 f24a34 ff9972',
 '0c0823 221449 4c2d7e 8752c0 cca2ed',
 '281551 5b2eaa 8c55e4 dbabfe fff2ff',
 '080b26 102963 154689 367ad4 77bdec',
 '07224b 14669b 29aecf 80e7eb dbffff',
 '343061 655791 b1b5dd e2e8ff ffffff',
 '6f0f17 bd2912 fc651a ffb52e fff4a7',
 '0f0c1c 2a1422 502032 982c26 e25427',
 '33081c 8a0d31 d8204d ff6585 ffd4b8',
 '121928 384466 607da1 aacbe3 f9fbff',
 '030411 09091a 170e21 231e35 423e57'
].map(s=>s.split(' ').map(hex));
function writeFile(name,bytes){
 fs.mkdirSync(path.dirname(name),{recursive:true});
 if(!fs.existsSync(name)||!fs.readFileSync(name).equals(bytes))fs.writeFileSync(name,bytes);
}
function blp1(out,rel,N,colors,sample,H=N){
 const h=Buffer.alloc(1180);
 h.write('BLP1');[1,8,N,H,5,1].forEach((n,i)=>h.writeUInt32LE(n,4+4*i));
 for(let i=0;i<256;i++)for(let k=0;k<3;k++)h[156+4*i+2-k]=colors[i][k];
 let parts=[h],pos=h.length;
 for(let w=N,hg=H,i=0;i<=Math.log2(Math.max(N,H));i++,w=Math.max(1,w>>1),hg=Math.max(1,hg>>1)){
  const pixels=Buffer.alloc(w*hg*2);
  for(let y=0;y<hg;y++)for(let x=0;x<w;x++){
   const [index,alpha]=sample((x+.5)/w,(y+.5)/hg,w,hg);
   pixels[y*w+x]=index;pixels[y*w+x+w*hg]=round(sat(alpha)*255)
  }
  h.writeUInt32LE(pos,28+4*i);h.writeUInt32LE(pixels.length,92+4*i);parts.push(pixels);pos+=pixels.length
 }
 writeFile(path.join(out,rel.replaceAll('\\','/')),Buffer.concat(parts))
}
const stamps={line:[0,0],blade:[1,0],satin:[2,0],smoke:[3,0],
 star:[0,1],dot:[1,1],ember:[2,1],leaf:[3,1],plain:[0,2],slash:[1,2],burst:[2,2],throb:[3,2],
 spark:[0,3],dawn:[1,3],slit:[2,3],dust:[3,3]};
function atlas(out){
 const colors=Array.from({length:256},(_,i)=>{
  const a=ramps[i>>4],v=(i%16)*4/15,k=floor(v);
  return a[k].map((x,j)=>round(mix(x,a[min(4,k+1)][j],v-k)))
 });
 // One texel per colour stop so the GPU interpolates over the whole ramp.
 // Repeating stops across a 256px row used to leave fifteen visible bands.
 // Vertical padding keeps separate hues isolated under minification.
 blp1(out,palette,16,colors,(x,y,n)=>[floor(y*16)*16+min(15,floor(x*16)),1],128);
 const white=Array.from({length:256},()=>[255,255,255]);
 blp1(out,pen,1024,white,(u,v,n)=>{
  const i=floor(u*4)+floor(v*4)*4;
  let x=u*8-1-2*floor(4*u),y=v*8-1-2*floor(v*4);
  const r=hypot(x,y),a=atan2(y,x),k=abs(x),l=abs(y);
  const wave=sin(11*y+2.1*sin(y*9))*.041+.068*sin(5*y+1);
  let alpha;
  switch(i){
   case 0: alpha=.68*bell(x,0,.091)+.41*bell(x,0,.367)+.095*bell(x,.17+.42*wave,.041);break;
   case 1: {
     const skew=wave*.43+.017*sin(23*y+5*x);
     alpha=.74*sat((.246-abs(x-skew))*23)+.37*bell(x,skew,.388)
      +.29*bell(x,-.36+skew*1.7,.024)*bell(y,-.16,.62)+.22*bell(x,.47+.72*wave,.043)*bell(y,.17,.42);
     break
    }
   case 2: alpha=(.49*bell(x,.24+wave,.17)+.21*bell(x,-.11,.54)+.77*bell(x,-.41+wave,.048)+.59*bell(x,.05+wave,.04))*(.8+.2*sin(9*y+5*x));break;
   case 3: alpha=bell(x,wave,.41)*(.52+.2*sin(23*x+sin(y*7)*6)+.07*sin(66*x+sin(15*y)*3)+.1*sin(7*x+16*y));break;
   case 4: alpha=.95*bell(x,0,.027)*bell(y,0,.56)+.89*bell(y,0,.028)*bell(x,0,.54)+.66*bell(r,0,.174)+.19*bell(r,0,.39)+.24*bell(x+y,0,.019)*bell(y,0,.18)+.15*bell(x-y,0,.02)*bell(x,0,.21);break;
   case 5: alpha=bell(r,0,.36)*.72+bell(r,0,.108)*.54;break;
   case 6: alpha=.83*bell(x,.09*y,.091)*bell(y,.16,.35)+.38*bell(k,0,.27)*bell(l,0,.55);break;
   case 7: alpha=sat((.65-abs(x-y*y*.34)*2.7-l*.91)*16);break;
   case 8: alpha=1;break;
   case 9: alpha=bell(x,-.18+.05*sin(4*y),.06)+.37*bell(x,0,.4)+.24*bell(x,.26,.025);break;
   case 10: alpha=sat(1-r)**2*(.63+.24*cos(9*a+2*r)+.19*sin(15*a-.5*r));break;
   case 11: alpha=.82*bell(r,.65,.022)+.23*bell(r,.61,.105);break;
   case 12: alpha=bell(x,0,.066)*bell(y,0,.54)+.6*bell(r,0,.13);break;
   case 13: alpha=bell(r,0,.49)*(.66+.25*cos(4*a+8*r));break;
   case 14: alpha=.72*bell(x,0,.06)+.24*bell(x,-.15,.32)+.36*bell(x,-.66,.05);break;
   default: alpha=bell(r,.45+.14*sin(a*3)+.064*cos(9*a),.19)*(.41+.23*sin(23*x+2*cos(8*y))+.17*cos(13*y+sin(x*9)))
  }
  // Each stamp has its own 3.2% inset, with transparent ends and
   // an additional gutter. Straight cut-offs remain visible from low angles.
   const edge=i===8?1:1-S(max(k,l),.725,.918);
   return [255,alpha*edge]
 })
}
function spline(ctrl,t){
 const q=sat(t)*(ctrl.length-1),i=min(ctrl.length-2,floor(q)),u=q-i;
 const a=ctrl[max(0,i-1)],b=ctrl[i],c=ctrl[i+1],d=ctrl[min(i+2,ctrl.length-1)];
 return b.map((v,j)=>v+.5*u*(c[j]-a[j]+u*(2*a[j]-5*v+4*c[j]-d[j]+u*(3*(v-c[j])+d[j]-a[j]))))
}
function quat(x,y,z){
 let a=x*DEG*.5,b=y*DEG*.5,c=z*DEG*.5;
 return [sin(a)*cos(b)*cos(c)-cos(a)*sin(b)*sin(c),cos(a)*sin(b)*cos(c)+sin(a)*cos(b)*sin(c),
  cos(a)*cos(b)*sin(c)-sin(a)*sin(b)*cos(c),cos(a)*cos(b)*cos(c)+sin(a)*sin(b)*sin(c)]
}
const value=(arg,...args)=>typeof arg==='function'?arg(...args):arg;
function weight(j,u){
 const k=round(sat(u)*(j.length-1)*2);
 return k%2?[j[floor(k/2)],j[ceil(k/2)]]:j[k/2]
}
function anim(entries,type=1){
 const times=new Map(entries.map(([t,v])=>[round(t),F(typeof v==='number'?[v]:v)]));
 return {LineType:type,GlobalSeqId:null,Keys:[...times.entries()].sort((a,b)=>a[0]-b[0]).map(([Frame,Vector])=>({Frame,Vector}))}
}
function samples(start,end,fn,step=45,extra=[]){
 const n=max(1,ceil((end-start)/step));
 const times=Array.from({length:n+1},(_,i)=>round(mix(start,end,i/n)));
 for(const t of extra)if(t>start&&t<end)times.push(t);
 return times.map(t=>[t,fn(t,(t-start)/(end-start))])
}
class Mesh{
 constructor(){this.v=[];this.uv=[];this.ids=[];this.faces=[]}
 get size(){return this.ids.length}
 place(p,b,u,v){assert(b!=null);this.ids.push(b);this.v.push(...p.slice(0,3));this.uv.push(u,v);return this.ids.length-1}
 color(p,b,c,l){this.place(p,b,.034+.932*sat(l),(c+.5)/16)}
 ef(p,b,shape,u,v){const [i,j]=stamps[shape];this.place(p,b,(i+.032+.936*u)/4,(j+.032+.936*v)/4)}
 quad(a,b,c,d){this.faces.push(a,b,c,a,c,d)}
 link(a,b){this.quad(a,a+1,b+1,b)}
 // Swept surfaces with a true varying normal. u=0 and u=1 may use different joints.
 band(b,path,width,axis,style='line',n=20,lamp=null){
  let prev;
  for(let k=0;k<=n;k++){
   const u=k/n,p=path(u),d=unit(sub(path(sat(u+.002)),path(sat(u-.002))));
   let side=cross(d,value(axis,u));
   if(hypot(...side)<.002)side=cross(d,abs(d[1])>.87?X:Y);
   if(prev&&dot(side,prev)<0)side=mul(side,-1);
   prev=side;
   const w=mul(unit(side),max(.012,value(width,u))),id=value(b,u,p),i=this.size;
   if(k)this.link(i-2,i);
   for(const s of [-1,1]){
    const h=add(p,mul(w,s));
    if(typeof style==='number')this.color(h,id,style,value(lamp,u,s));
    else this.ef(h,id,style,(s+1)*.5,.045+.91*u)
   }
  }
  return this
 }
 disc(b,c,w,h,style='dot',x=X,y=Y){
  const k=this.size;
  for(const j of [-1,1])for(const i of [-1,1])
   this.ef(add(add(c,mul(x,w*i)),mul(y,h*j)),b,style,(i+1)/2,(j+1)/2);
  this.link(k,k+2);return this
 }
 star(b,c,r,style='star'){return this.disc(b,c,1.16*r,r,style).disc(b,c,.91*r,r,style,X,Z)}
 // Flat engraving or cut foil. The polygon may be convex or fan-shaped.
 sheet(b,points,mat,light=.75){
  const id=this.size;
  for(const [i,p] of points.entries())this.color(p,value(b,i,p),mat,Array.isArray(light)?light[i%light.length]:value(light,i,p));
  for(let j=2;j<points.length;j++)this.faces.push(id,id+j-1,id+j);
  return this
 }
 globe(b,p,r,mat,N=10,K=6){
  const o=this.size;
  for(let k=0;k<=K;k++)for(let i=0;i<N;i++){
   const q=PI*(k/K-.5),a=TAU*i/N,v=polar(a,cos(q),sin(q));
   this.color(add(p,v.map((d,j)=>d*r[j])),b,mat,.49+.29*v[2]-.22*v[1]+.11*cos(2*a));
   if(k){const j=o+N*k+i,n=o+N*k+(i+1)%N;this.quad(j-N,n-N,n,j)}
  }
  return this
 }
 gem(b,c,x,y,z,mat,l=1){
  const corners=[add(c,x),add(c,y),sub(c,x),sub(c,y)];
  for(const s of [-1,1])for(let i=0;i<4;i++)
   this.sheet(b,[corners[i],corners[(i+1)%4],add(c,mul(z,s))],mat,[.4*l,(i%2?.19:.84)*l,(s>0?1:.59)*l]);
  return this
 }
 pipe(b,path,rad,mat,n=12,sides=6){
  const o=this.size;let prev;
  for(let k=0;k<=n;k++){
   let u=k/n,d=unit(sub(path(sat(u+.002)),path(sat(u-.002)))),p=path(u);
   let x=prev?unit(sub(prev,mul(d,dot(prev,d)))):unit(cross(d,abs(d[2])>.9?Y:Z));
   let y=cross(d,x);prev=x;
   for(let i=0;i<sides;i++){
    const a=i*TAU/sides,v=add(mul(x,cos(a)),mul(y,sin(a)));
    this.color(add(p,mul(v,max(.018,value(rad,u)))),value(b,u,p),mat,.56+.25*v[2]-.21*v[1]+.13*cos(2*a));
    if(k){const j=o+k*sides+i,l=o+k*sides+(i+1)%sides;this.quad(j-sides,l-sides,l,j)}
   }
  }
  return this
 }
 tube(b,ctrl,c,n=9,sides=6){return this.pipe(b,u=>spline(ctrl,u).slice(0,3),u=>spline(ctrl,u)[3],c,n,sides)}
 // Creased, double-sided hand-painted facets. No interpolation across atlas rows.
 leaf(b,ctrl,axis,mat,edge=mat,n=12){
  const rings=[];
  for(let k=0;k<=n;k++){
   let u=k/n,p=spline(ctrl,u),d=unit(sub(spline(ctrl,u+.003).slice(0,3),spline(ctrl,u-.003).slice(0,3)));
   let side=unit(cross(d,value(axis,u))),normal=unit(cross(side,d));
   const point=(a,h)=>add(add(p.slice(0,3),mul(side,max(.02,p[3])*a)),mul(normal,h*min(5,max(.02,p[3])*.38)));
   rings.push([point(-1,0),point(-.79,.29),point(-.16,1),point(.81,.3),point(1,0),point(.02,-.71)])
  }
  for(let k=0;k<6;k++){
   let s=(k+1)%6,c=k===0||k===3?edge:mat,br=[.95,.54,.9,.77,.42,.53][k];
   for(let i=0;i<=n;i++){
    const start=this.size,t=i/n,id=value(b,t,rings[i][2]);
    this.color(rings[i][k],id,c,br+.13*sin(t*8));
    this.color(rings[i][s],id,c,br*.56+.16*sin(t*7+.4));
    if(i)this.link(start-2,start)
   }
  }
  return this
 }
}

function bounds(lo,hi) {
 return {MinimumExtent:F(lo),MaximumExtent:F(hi),BoundsRadius:ceil(hypot(...lo.map((v,i)=>max(abs(v),abs(hi[i])))))}
}
function blank(name,span,lo,hi,loop){
 const m=war.parseMDL('Version { FormatVersion 800, } Model "'+name+'" { BlendTime 0, }');
 const ext=bounds(lo,hi),a=loop?1:0,z=a+span;
 Object.assign(m.Info,ext);
 m.Sequences.push({Name:loop?'Stand':'Birth',Interval:U([a,z]),MoveSpeed:0,NonLooping:!loop,Rarity:0,...ext},
  {Name:'Death',Interval:U([z+10,z+110]),MoveSpeed:0,NonLooping:true,Rarity:0,...ext});
 return m
}
function bin(buf){return buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength)}
// These materials are unshaded. Vertices can only be shared across identical UVs
// and identical matrix groups. Keep UV seams and independently moving edges.
function weld(mesh){
 const indices=new Map(),out=new Mesh(),table=[];
 for(let i=0;i<mesh.size;i++){
  const p=mesh.v.slice(3*i,3*i+3),uv=mesh.uv.slice(2*i,2*i+2),b=mesh.ids[i];
  const key=[...p,...uv].map(x=>Math.round(x*1e6)).join(',')+'/'+b;
  if(!indices.has(key))indices.set(key,out.place(p,b,...uv));
  table.push(indices.get(key))
 }
 for(let i=0;i<mesh.faces.length;i+=3){
  const ids=mesh.faces.slice(i,i+3).map(k=>table[k]);
  if(new Set(ids).size===3)out.faces.push(...ids)
 }
 return out
}
function geo(mesh,mid,m,select=false){
 mesh=weld(mesh);
 const n=mesh.size;
 assert(n>0&&n<65535&&n*3===mesh.v.length&&n*2===mesh.uv.length&&mesh.v.every(Number.isFinite)&&mesh.uv.every(Number.isFinite));
 const ids=new Map(),groups=[];
 const assignment=B(mesh.ids.map(b=>{
  let v=Array.isArray(b)?b:[b];assert(v.length<5&&v.every(i=>Number.isInteger(i)&&m.Nodes[i]));
  const key=v.join(',');
  if(!ids.has(key)){ids.set(key,groups.length);groups.push(v)}
  return ids.get(key)
 }));
 assert(groups.length<256);
 const normals=Array.from({length:3*n},()=>0);
 for(let i=0;i<mesh.faces.length;i+=3){
  const ids=mesh.faces.slice(i,i+3);assert(ids.every(x=>x<n&&x>=0));
  const [a,b,c]=ids.map(j=>mesh.v.slice(3*j,3*j+3)),normal=cross(sub(b,a),sub(c,a));
  for(const j of ids)for(let k=0;k<3;k++)normals[j*3+k]+=normal[k]
 }
 for(let i=0;i<n;i++){
  const v=normals.slice(i*3,i*3+3),p=hypot(...v)<.00001?Z:unit(v);
  for(let j=0;j<3;j++)normals[i*3+j]=p[j]
 }
 const xyz=[0,1,2].map(j=>mesh.v.filter((_,i)=>i%3===j));
 const ext=bounds(xyz.map(q=>min(...q)),xyz.map(q=>max(...q)));
 return {Vertices:F(mesh.v),Normals:F(normals),TVertices:[F(mesh.uv)],Faces:new Uint16Array(mesh.faces),
  Groups:groups,TotalGroupsCount:groups.reduce((a,b)=>a+b.length,0),VertexGroup:assignment,MaterialID:mid,
  ...ext,SelectionGroup:0,Unselectable:!select,Anims:m.Sequences.map(s=>({...ext}))}
}
class Rig{
 constructor(m,actor=false){
  this.m=m;this.actor=actor;this.start=m.Sequences[0].Interval[0];this.duration=m.Sequences[0].Interval[1]-this.start;
  this.events=[];this.serial=0;this.mats=new Map()
 }
 modelTex(Image){
  const m=this.m;let i=m.Textures.findIndex(t=>t.Image===Image);
  if(i<0)i=m.Textures.push({Image,ReplaceableId:0,Flags:0})-1;
  return i
 }
 track(data,kind,after,step=45,interpolate=1,extra=[]){
  const span=this.duration,start=this.start;
  let values=typeof data==='function'?samples(0,span,data,step,[...this.events,...extra]):data;
  const encode=v=>kind==='ang'?quat(...v):kind==='s'&&typeof v==='number'?[v,v,v]:v;
  values=values.map(([t,v])=>[start+min(span,max(0,round(t))),encode(v)]);
  if(values[0][0]>start)values.unshift([start,values[0][1]]);
  if(values.at(-1)[0]<span+start)values.push([start+span,values.at(-1)[1]]);
  for(const Frame of this.m.Sequences[1].Interval)values.push([Frame,encode(after)]);
  return anim(values,interpolate)
 }
 node(label,parent,pivot=O,flags=256){
  const m=this.m,id=m.Nodes.length;
  assert(id===m.PivotPoints.length&&id<255,'object id budget: '+m.Info.Name);
  const obj={Name:label,ObjectId:id,Parent:parent==null?null:parent,Flags:flags,PivotPoint:F(pivot)};
  m.Nodes.push(obj);m.PivotPoints.push(obj.PivotPoint);
  return obj
 }
 bone(name,parent=null,pivot=O,action={}){
  const b=this.node('SC_'+name,parent,pivot);
  b.GeosetId=b.GeosetAnimId=null;
  if(action.rot)b.Rotation=this.track(action.rot,'ang',O,action.step,1,action.times);
  if(action.move)b.Translation=this.track(action.move,'p',O,action.step,1,action.times);
  if(action.scale)b.Scaling=this.track(action.scale,'s',1,action.step,1,action.times);
  this.m.Bones.push(b);
  return b.ObjectId
 }
 layer(mesh,options={}){
  const m=this.m;
  const {fm=4,priority=(fm===4?2:0),tex=(fm===4?pen:palette),shade=(fm===1?49:177),color='ffffff',alpha,visible=true,select=false}=options;
  const key=[tex,fm,priority,shade].join('/');
  if(!this.mats.has(key)){
   const layer={Shading:shade,FilterMode:fm,TextureID:this.modelTex(tex),TVertexAnimId:null,CoordId:0,Alpha:1};
   this.mats.set(key,m.Materials.push({PriorityPlane:priority,RenderMode:1,Layers:[layer]})-1)
  }
  const g=geo(mesh,this.mats.get(key),m,select);
  let a=alpha??1;
  if(a?.Keys==null){
   if(!this.actor){
    if(typeof a==='number'){
     a=this.m.Sequences[0].NonLooping?[[0,a],[this.duration*.65,a],[this.duration,0]]:[[0,a],[this.duration,a]]
    }
    a=this.track(a,'a',0,options.step??39,1,options.times)
   }
  }
  const id=m.Geosets.push(g)-1;
  if(visible)m.GeosetAnims.push({GeosetId:id,Alpha:a,Flags:2,Color:typeof color==='string'?rgb(color):F(color)});
  return id
 }
 solid(mesh,alpha,opts={}){return this.layer(mesh,{fm:1,tex:palette,alpha,...opts})}
 veil(mesh,alpha,opts={}){return this.layer(mesh,{fm:2,tex:palette,alpha,...opts})}
 glow(mesh,color,alpha,opts={}){return this.layer(mesh,{fm:4,tex:pen,color,alpha,...opts})}
 burst(at,num,life,origin,col,opts={}){
  assert(at>0&&at+life<this.duration-2, 'outside birth: '+this.m.Info.Name);
  const tile=opts.tile??12,uv=U([tile,tile+1,1]);
  const b=this.node('SC_Dust'+(++this.serial),opts.parent,origin,4096|32768|262144);
  Object.assign(b,{
   Speed:opts.speed??150,Variation:opts.variation??.57,Latitude:opts.latitude??83,Gravity:opts.gravity??90,
   Visibility:this.track([[0,1],[at+life,1],[at+life+1,0]],'a',0,30,0),
   Squirt:true,LifeSpan:life/1000,EmissionRate:this.track([[0,0],[at,num],[at+6,0]],'a',0,30,0),
   Width:opts.width??30,Length:opts.length??30,FilterMode:1,Rows:4,Columns:4,FrameFlags:1,TailLength:0,Time:.26,
   SegmentColor:col.map(rgb),Alpha:B(opts.alpha??[245,202,0]),ParticleScaling:F(opts.sizes??[6,11,1]),
   LifeSpanUVAnim:uv,DecayUVAnim:uv,TailUVAnim:U([0,1,1]),TailDecayUVAnim:U([0,1,1]),
   TextureID:this.modelTex(pen),ReplaceableId:0,PriorityPlane:3});
  this.m.ParticleEmitters2.push(b);return b
 }
}
function effect(name,d,r,h,loop=false,minZ=-55){
 const lo=typeof r==='number'?[-r,-r,minZ]:r[0],hi=typeof r==='number'?[r,r,h]:r[1];
 return new Rig(blank(name,d,lo,hi,loop))
}
// war3-model writes a white GEOA static field when KGAC is animated.
// Preserve the paint for consumers that display a bind pose or omit KGAC.
// Color keys are BGR. The 12-byte fallback starts at offset 12 and is RGB.
function preserveTint(data,geosetAnims){
 const fallback=new Map(geosetAnims.filter(a=>a.staticRGB).map(a=>[a.GeosetId,a.staticRGB]));
 if(!fallback.size)return;
 for(let pos=4;pos+8<=data.length;){
  const end=pos+8+data.readUInt32LE(pos+4);
  assert(end<=data.length,'truncated MDX chunk');
  if(data.toString('ascii',pos,pos+4)==='GEOA'){
   for(let g=pos+8;g<end;){
    const size=data.readUInt32LE(g);
    assert(size>=28&&g+size<=end,'bad GEOA record');
    const id=data.readUInt32LE(g+24),color=fallback.get(id);
    if(color){
     assert(color.length===3&&(data.readUInt32LE(g+8)&2));
     for(let i=0;i<3;i++)data.writeFloatLE(color[i],g+12+4*i);
     fallback.delete(id);
    }
    g+=size
   }
  }
  pos=end;
 }
 assert(!fallback.size,'missing animated GEOA')
}
function encode(m){
 Object.assign(m.Info,{NumGeosets:m.Geosets.length,NumGeosetAnims:m.GeosetAnims.length,NumBones:m.Bones.length,NumParticleEmitters2:m.ParticleEmitters2.length});
 const data=Buffer.from(war.generateMDX(m));
 preserveTint(data,m.GeosetAnims);
 const out=war.parseMDX(bin(data));
 assert(out.Version===800&&out.Geosets.length===m.Geosets.length&&out.PivotPoints.length===out.Nodes.length);
 return data
}
module.exports={fs,path,assert,root,source,war,writeFile,bin,atlas,blp1,palette,pen,mats,hex,rgb,
 PI,sin,cos,atan2,min,max,hypot,abs,sqrt,floor,ceil,round,exp,TAU,DEG,O,X,Y,Z,F,U,B,
 add,sub,mul,dot,cross,unit,polar,sat,mix,smooth,S,bell,fade,spline,quat,weight,anim,samples,Mesh,bounds,geo,Rig,effect,encode};
