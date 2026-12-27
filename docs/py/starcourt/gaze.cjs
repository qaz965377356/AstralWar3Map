/**
 * Original SD anime face paint evaluated in the symmetric head chart.
 * No enlargement or sampling of the old color map. This is deliberately a
 * palette vector shader, including mips, for the game's unlit MDX material.
 */
'use strict';
const {Mesh,assert,blp1,hex,F,abs,min,max,cos,sin,sat,sqrt,PI}=require('./mesh.cjs');
const open='wave\\textures\\MiloGaze.blp',shut='wave\\textures\\MiloRest.blp';
const colors=['ffe6df','ffebe2','ffefe8','fad5cf','ecb9b5','ffd6cf','f49794','ee8f88','ffc3c1','e9a49b',
 'c38875','b96d60','bd6261','804244','624053','452c48','25213d','171c39','202758','364685',
 'fcf9f6','c0b3cc','9d8cb2','214383','1e63a8','1092bb','31c6dd','89f5f3','cbfff7','ffffff',
 'f4c157','bd7040','5d2a33','103653','0b7979','40edc4','ffdf85','92643f','ffe1d6','fba0a0'].map(hex);
const pal=Array.from({length:256},(_,i)=>colors[i%colors.length]);
function paint(x,y,closed){
 const step=(a,b,t)=>sat((t-a)/(b-a));
 const ellipse=(u,v,w,h)=>((x-u)/w)**2+((y-v)/h)**2<=1;
 const u=abs(x-.56);
 let c=y<26?5:u>16||y>50?0:2;
 if(y<12+u*.57||y<27&&u>7.7+.56*(y-16))c=3;
 if(y<9+u*.57||u>21)c=4;
 if(y>36&&y<40&&u<1.17*step(36,40,y))c=0;
 if(ellipse(.56,40.9,.65,.32))c=9;
 if(ellipse(.56,39.8,.51,.34))c=29;
 // Soft pink cheek and tiny brush marks, drawn underneath lashes.
 if(ellipse(13,37,5.4,1.69))c=0;
 if(ellipse(12.6,37,4.4,1.34))c=5;
 if(ellipse(12.6,37,2.9,.85))c=8;
 for(let i=0;i<3;i++)if(abs(u-11.1-i*.91-.37*(37.1-y))<.116&&abs(y-37.1)<.48)c=6;
 if(u<2.61&&abs(y-(43.93-.35*(u/2.6)**2))<.19+.11*sin(u*1.14))c=12;
 if(ellipse(.56,44.81,1.14,.17))c=5;
 const brow=26.3-.94*sin((u-4)/11*PI);
 if(u>3.61&&u<15.37&&abs(y-brow)<.44*max(0,sin((u-3.61)/11.76*PI))**.41)c=10;
 const dx=u-8.63,w=6.71,ux=dx/w;
 const arch=sqrt(max(0,1-ux*ux));
 const mx=32.86-ux*.52;
 const top=mx-3.28*arch,low=mx+3.2*arch;
 if(closed){
  if(u>2.44&&u<16.65&&abs(y-(33.36+.96*sin((u-2.45)*PI/13.71)-.48*ux))<.48*arch+.12)c=15;
  if(u>12.3&&u<15&&abs(y-(33.89-(u-12.3)*.9))<.29)c=14
 }else{
  if(abs(ux)<1&&y>top-.16&&y<low){
   c=y-top<1.01?21:20;
   const i=u-8.34,j=y-32.61,ir=(i/3.95)**2+(j/4.21)**2;
   if(ir<1){
    c=j<-.87?18:j<.1?23:j<1.32?24:j<2.24?25:26;
    if(j>1.29&&ir<.74&&ir>.44)c=27;
    if(ir>.83)c=19;
    if((i/1.79)**2+(j/2.68)**2<1)c=17;
    if((i/1.31)**2+((j-.4)/2.14)**2<1)c=16;
    if(abs(i)*.86+abs(j-1.48)<.68)c=28;
    if(abs(i+.32)<.11&&j>1.02&&j<2.6)c=29;
    if(ellipse(7.17,30.91,.96,.75)||ellipse(10.5,34.22,.53,.36)||ellipse(10.93,31.85,.33,.24))c=29;
    if(ellipse(6.61,34.12,.38,.25))c=28
   }
   if(y>low-.22&&ux>.17)c=12
  }
  if(abs(ux)<1&&y<top+.53+.2*ux&&y>top-.47-.51*ux)c=16;
  if(abs(ux)<.98&&abs(y-top+1.41)<.126&&u>5.7)c=9;
  if(u>12.15&&u<16.62&&abs(y-(31.42-.69*(u-13.5)))<.66*step(16.75,13.07,u))c=15;
  if(u>12.58&&u<14.65&&abs(y-(30.87-.96*(u-13.12)))<.28)c=15;
  if(u>13&&u<16&&abs(y-(32.09-.18*(u-13.38)))<.29)c=16
 }
 // A lacquer and celadon clasp, with a negative-space keyhole at the centre.
 const d=u*.87+abs(y-18)*.68;
 if(y>15&&y<24.58&&u<.79)c=32;
 if(y>15&&y<24.13&&u<.41)c=30;
 if(y>22.85&&y<24.29&&u<1.47)c=31;
 if(d<3.09)c=32;
 if(d<2.76)c=y<18?36:31;
 if(d<2.26)c=33;
 if(d<1.52)c=34;
 if(d<1.26)c=35;
 if(d<.48)c=29;
 if(u>3.41&&u<4.93&&abs(y-18)<.64*(1-abs(4.17-u)/.76))c=31;
 return c
}
function atlas(out){
 for(const closed of [false,true])blp1(out,closed?shut:open,closed?128:256,pal,(x,y,n)=>{
  // Conservative mattes in the 1–4 pixel mips. No neighbouring UV islands.
  if(n<8)return [1,1];
  const count=n>=128?2:n>=32?3:6;
  let r=0,g=0,b=0;
  for(let i=0;i<count;i++)for(let j=0;j<count;j++){
   const u=44*(x+((i+.5)/count-.5)/n)-3,v=66*(y+((j+.5)/count-.5)/n)-4;
   const col=pal[paint(u,v,closed)];
   r+=col[0];g+=col[1];b+=col[2]
  }
  const k=count*count;
  let pick=1,dist=Infinity;
  for(let i=0;i<colors.length;i++){
   const [a,d,e]=colors[i],err=(a-r/k)**2+(d-g/k)**2+(e-b/k)**2;
   if(err<dist){pick=i;dist=err}
  }
  return [pick,1]
 })
}
function prune(g){
 const ids=[...new Set(g.Faces)].sort((a,b)=>a-b);
 if(ids.length===g.VertexGroup.length)return;
 const remap=new Map(ids.map((k,j)=>[k,j]));
 const retain=(v,n)=>new v.constructor(ids.flatMap(k=>Array.from(v.subarray(k*n,k*n+n))));
 g.Faces=g.Faces.map(k=>remap.get(k));
 g.Vertices=retain(g.Vertices,3);g.Normals=retain(g.Normals,3);
 g.VertexGroup=retain(g.VertexGroup,1);g.TVertices=g.TVertices.map(v=>retain(v,2))
}
function attach(r,portrait=false){
 const m=r.m;
 if(portrait){
  const c=m.Cameras[0];c.Position=F([51,-4,80]);c.TargetPosition=F([0,.35,76.7]);c.FieldOfView=.73
 }
 if(m.Textures.some(t=>t.Image===open)){prune(m.Geosets[1]);return}
 const g=m.Geosets[1],s=new Mesh(),original=[],lookup=new Map();
 const face=i=>g.TVertices[0][2*i]*128<38&&g.TVertices[0][2*i+1]*256<58&&g.Vertices[3*i+2]>70;
 for(let j=0;j<g.Faces.length;j+=3){
  const idx=Array.from(g.Faces.subarray(j,j+3));
  if(!idx.every(face)){original.push(...idx);continue}
  for(const i of idx){
   if(!lookup.has(i)){
    const p=Array.from(g.Vertices.subarray(3*i,3*i+3));
    const [x,y]=g.TVertices[0].subarray(2*i,2*i+2);
    lookup.set(i,s.place(p,g.Groups[g.VertexGroup[i]],(x*128+3)/44,(y*256+4)/66))
   }
   s.faces.push(lookup.get(i))
  }
 }
 assert(s.faces.length>=300&&s.faces.length<400,'changed face chart, inspect donor');
 g.Faces=new Uint16Array(original);prune(g);
 const id=r.layer(s,{fm:1,tex:open,shade:17,visible:false,select:true});
 const layer=m.Materials[m.Geosets[id].MaterialID].Layers[0];
 const x=r.modelTex(open),z=r.modelTex(shut),loop=m.GlobalSequences.push(3780)-1;
 layer.TextureID={LineType:0,GlobalSeqId:loop,Keys:[[0,x],[1020,z],[1114,x],[3780,x]].map(([Frame,value])=>({Frame,Vector:new Int32Array([value])}))};
 // Persist the new face material as part of the skin, below the replaceable costume.
 const mark=m.Nodes[r.marker],counts=mark.Name.split(' ');
 counts[3]=m.Materials.length;counts[4]=m.Textures.length;counts[5]=m.Geosets.length;
 mark.Name=counts.join(' ');r.mats.clear()
}
module.exports={atlas,attach};
