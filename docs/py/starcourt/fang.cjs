// Draw the inner ridge along the original, deformed cutting arc. Sampling
// by UV retains the authored variation in direction and attack speed.
'use strict';
const {O,X,Y,Z,PI,TAU,Mesh,mats:C,add,sub,mul,polar,min,max,sin,cos,sat,mix,spline,fade,S,bell,abs}=require('./mesh.cjs');
const {Veil,ease}=require('./vellum.cjs');
const {temper,crest}=require('./legends.cjs');
function rail(m,j){
 const g=m.Geosets.find(g=>g.Groups.length===1&&g.Groups[0].length===1&&g.Groups[0][0]===j);
 if(!g)return;
 const sections=new Map(),uv=g.TVertices[0],v=g.Vertices;
 for(let i=0;i<v.length/3;i++){
  const t=Math.round(uv[i*2]*1000),centre=sections.get(t)||[0,0,0,0];
  if(centre[3]>0&&abs(uv[2*i+1]-.5)>.01)continue;
  sections.set(t,[v[i*3],v[i*3+1],v[i*3+2],1])
 }
 const keys=[...sections.keys()].sort((a,b)=>a-b);
 if(keys.length<7)return;
 return keys.map(t=>sections.get(t).slice(0,3))
}
function claws(r,name){
 const lash=name.endsWith('Whip'),wind=name.includes('Wind'),cut=name.endsWith('Cut'),path=name.endsWith('Path');
 const selected=r.m.Bones.filter(b=>/^(Whip|Wake[013]|Front|Talon\d|Downstroke|Hook0|Surge)$/.test(b.Name));
 const ink=new Mesh(),glow=new Veil(),spec=new Veil(),pin=new Veil();
 const cold=wind?'86eaff':lash?'ffc364':cut||path?'ff6dc6':'58ff8f';
 const warm=wind?'daffff':lash?'fffac5':cut||path?'ffe2ff':'e8ffbf';
 for(let i=0;i<selected.length;i++){
  const b=selected[i].ObjectId,key=selected[i].Name;
  let ps=rail(r.m,b);
  if(wind)ps=Array.from({length:18},(_,k)=>{const u=k/17;return [618+119*sin(PI*u),55*sin(2*u*PI),9+u*(name.endsWith('Scar')?240:178)]});
  if(path)ps=Array.from({length:22},(_,k)=>{const u=k/21;return [11+568*u,16*sin(TAU*u),25+27*sin(3*u)+21*cos(13*u)]});
  if(!ps)throw Error('no path '+key+' in '+name);
  const f=u=>spline(ps,u).slice(0,3),cam=wind?X:Z;
  const off=(u,s)=>add(f(u),mul([sin(9*u),cos(13*u+s),sin(8*u+s)+.7],s*9*sin(PI*u)));
  if(!wind||name.endsWith('Scar')){
   const ctrl=Array.from({length:13},(_,k)=>[...f(k/12),.06+(lash&&i===0?6:4)*sin(PI*k/12)**.49]);
   ink.leaf(b,ctrl,cam,wind?C.sea:lash?C.gold:cut||path?C.ruby:C.celadon,C.moon,29)
  }
  for(const s of [-1,1]){
   spec.stroke(b,u=>off(u,s),u=>1.45*sin(PI*u)**.49,cam,32);
   if(!path&&i>0)continue;
   glow.stroke(b,u=>off(u,1.4*s),u=>6.3*sin(PI*u)**.52,cam,32)
  }
  for(let j=0;j<7;j++){
   const u=.18+j*.109,f0=off(u,1.31*sin(5*j));
   const p=add(f0,[-6,11*sin(i+j),15]);
   const d=r.bone('Spray'+i+'_'+j,b,p,{move:(t,u)=>[-11*u,27*u*cos(i+j),23*sin(PI*u)+24*sin(j*8)*u],step:79});
   pin.glint(d,p,4+4*abs(cos(j*7)));
   const v=[-7,12*sin(j),7+6*cos(j*7)];
   if(j%2)ink.leaf(d,[[...sub(p,v),.04],[...p,3.5],[...add(p,v),.1]],Z,lash?C.dawn:C.moon,C.snow,5)
  }
 }
 const show=(t,u)=>fade(u,0,.08,wind?.47:.29,wind?.76:.78);
 temper(r,ink,(t,u)=>show(t,u)*.65);glow.light(r,'Nib',cold,show);spec.light(r,'Nib',warm,show);pin.light(r,'Aster',warm,show)
}
function bite(r,name){
 const large=name.endsWith('Break'),R=large?159:61,T=r.duration;
 const ivory=new Mesh(),edge=new Veil(),trace=new Veil(),star=new Veil(),haze=new Veil(),cut=new Veil();
 const scale=R/159;
 for(const s of [-1,1]){
  const a=s*PI*.5-.26;
  const parent=r.bone('Jaw'+s,r.root,O,{
   rot:(t,u)=>[s*(37*bell(u,.11,.079)-7*bell(u,.24,.089)),0,s*24*S(u,0,.2)-s*49*S(u,.22,.65)],
   move:(t,u)=>polar(a,scale*(34-72*bell(u,.256,.09)+51*S(u,.32,.61)),R*.29*S(u,.27,.57)),
   scale:(t,u)=>{const k=.051+.97*fade(u,-.07,.081,.34,.68);return [k,k,k]},step:33});
  const rootline=u=>polar(a+(u-.5)*2.16,R*(.73+.26*sin(PI*u)),R*(.04+.16*sin(PI*u)));
  const ridge=Array.from({length:9},(_,i)=>[...rootline(i/8),.05+scale*13*sin(PI*i/8)**.64]);
  ivory.leaf(parent,ridge,Z,large?C.amethyst:C.celadon,C.gold,17);
  trace.stroke(parent,rootline,u=>scale*16*sin(PI*u)**.54,Z,24);
  const count=large?7:4;
  for(let j=0;j<count;j++){
   const u=(j+.33)/(count-.34),q=a+(u-.5)*2.34,root=rootline(u),long=j===1||j===count-2,h=R*(long?1.72:.77+.27*cos(6*u));
   const axis=polar(q+1.57,1,.28),forward=polar(q,1,-.4);
   const b=r.bone('Tusk'+s+'_'+j,parent,root,{rot:(t,v)=>[s*13*sin(v*12+j*.48),5*sin(v*15+j),18*sin(v*9+q)],step:41});
   const p=(v,k=0)=>add(add(root,polar(q+.21*sin(3*v),R*(.24*sin(PI*v)-.53*v*v),h*v)),mul(axis,k*scale*sin(PI*v)));
   const ctrl=Array.from({length:7},(_,i)=>[...p(i/6),.08+scale*(long?19:13)*(1-i/6)**.63]);
   ivory.leaf(b,ctrl,forward,long?C.iris:large?C.amethyst:C.mint,large?C.amethyst:C.mint,long?14:8);
   if(long)ivory.pipe(b,v=>p(v,13),v=>scale*1.66*sin(v*PI),C.gold,14,5);
   for(const k of [-1,1])edge.stroke(b,v=>p(v,k*9),v=>scale*2.35*sin(v*PI)**.36,forward,21);
   trace.stroke(b,v=>p(v),v=>scale*(long?17:11)*sin(v*PI)**.56,axis,24);
   star.glint(b,p(.93),scale*(long?19:11));
   if(long||!large)haze.grid(b,(v,w)=>p(v,(w-.5)*87),19,6)
  }
 }
 const hit=(t,u)=>fade(u,0,.069,.245,.53),after=(t,u)=>fade(u,.12,.216,.31,.58);
 temper(r,ivory,(t,u)=>.93*hit(t,u));edge.light(r,'Nib',large?'ffdeff':'d9ffa0',hit);
 trace.light(r,'Nib',large?'854ad4':'48ffae',hit);star.light(r,'Aster','fff9dd',hit);
 haze.light(r,'Foam',large?'823dd1':'14bdac',hit);
 if(!large)return;
 // Two opposed incisions accelerate together, then leave a thin dark split.
 for(let s of [-1,1]){
  const b=r.bone('Rend'+s,r.root,O,{scale:(t,u)=>[.03+ease((u-.119)/.135),1,1],rot:(t,u)=>[0,0,12*s-14*S(u,.191,.36)]});
  cut.stroke(b,u=>[473*(u-.5),s*26*sin(u*6),54+129*u],u=>8*sin(PI*u)**.53,Z,28)
 }
 cut.light(r,'Nib','fff1e2',after);
 crest(r,'Break',194,146,198,649,'aa75ee',.62,.29)
}
module.exports={claws,bite};
