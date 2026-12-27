// Paper lamps, travelling souls and silk tails share the motion of the old
// skeletons. Each of the nine tails gets a different parting and pale tuft.
'use strict';
const {O,X,Y,Z,PI,TAU,Mesh,mats:C,add,sub,mul,polar,min,max,sin,cos,sat,mix,spline,fade,S,bell,abs,weight,unit,cross}=require('./mesh.cjs');
const {Veil,ease}=require('./vellum.cjs');
const {temper}=require('./legends.cjs');
function chains(r){
 const groups=new Map();
 for(const b of r.m.Bones){
  const k=b.Name.match(/^(Pearl\d|Flame\d|Return\d|Wisp\d|Knot\d+|Twist\d)_(\d+)$/);
  if(!k)continue;
  if(!groups.has(k[1]))groups.set(k[1],[]);
  groups.get(k[1])[+k[2]]=b.ObjectId
 }
 // Legacy ribbon joints scale a unit-wide stroke up to 43 times. The new
 // geometry is already in world units: inherit translation, never thickness.
 for(const [name,source]of groups){
  const tails=/^(Pearl|Flame)/.test(name),n=tails?7:Math.min(12,source.length);
  groups.set(name,Array.from({length:n},(_,j)=>{
   const id=source[Math.round(j*(source.length-1)/(n-1))],b=r.m.Nodes[id];
   const k=r.bone('Silk'+name+'_'+j,b.Parent,Array.from(r.m.PivotPoints[id]));
   if(b.Translation)r.m.Nodes[k].Translation=b.Translation;
   return k
  }))
 }
 return groups
}
function tails(r){
 const fur=new Mesh(),gold=new Veil(),mist=new Veil(),edge=new Veil(),tufts=new Veil(),lights=new Veil();
 const alpha=t=>fade(t,14,168,717,1145);
 for(const [idx,ids]of chains(r)){
  const pearl=idx.startsWith('Pearl'),j=+idx.at(-1)*2+Number(!pearl);
  const ctrl=ids.map(b=>Array.from(r.m.PivotPoints[b]));
  const bind=u=>weight(ids,u);
  const f=u=>spline(ctrl,u);
  const W=u=>(pearl?27:21)*(.21+.79*sin(PI*u*.96)**.67)*(.9+.26*sin(5.4*u-.93));
  const lateral=u=>unit(cross(Y,sub(f(min(1,u+.01)),f(max(0,u-.01)))));
  const p=(u,off=0,d=0)=>add(add(f(u),mul(lateral(u),W(u)*off)),mul(Y,W(u)*d));
  // Multiple interleaved tufts close the volume. All joints remain free to
  // deflect. Never turn nine moving paths into one billboarding fan.
  for(let i=0;i<3;i++){
   const s=i===0?0:i===1?-1:1,k=i===0?1:.72;
   const path=u=>p(u,s*(.29+.43*sin(7*u+j*.5)),.37*cos(8*u+i+j));
   const strand=Array.from({length:13},(_,x)=>{
    const u=x/12,w=.07+k*W(u)*sin(PI*u)**.41;
    return [...path(u),w]
   });
   fur.leaf(bind,strand,i===0?Y:u=>unit(add(Y,mul(lateral(u),s*1.7))),pearl?C.dawn:C.red,pearl?C.gold:C.dawn,21);
   edge.stroke(bind,u=>add(path(u),[0,-4*sin(PI*u),0]),u=>1.68*sin(PI*u)**.65,Y,26)
  }
  // The pale terminal tuft breaks into three points. Darker negative space
  // between tips keeps each individual tail countable from the arena camera.
  for(let k=-1;k<=1;k++){
   const t=u=>.58+.411*u-.034*abs(k);
   const w=u=>.09+(.42-.1*abs(k))*W(t(u))*sin(PI*u)**.54;
   const loc=u=>add(p(t(u),k*(.63-.4*u)+.28*sin(5*u+j),-.31-.29*sin(PI*u)),mul(Y,-6*u));
   fur.leaf(u=>bind(t(u)),Array.from({length:8},(_,j)=>[...loc(j/7),w(j/7)]),Y,pearl?C.snow:C.dawn,C.gold,13);
   tufts.stroke(u=>bind(t(u)),loc,u=>2*sin(PI*u)**.51,Y,18)
  }
  for(let side of [-1,1]){
   const path=u=>p(u,side*(.75+.28*sin(9*u+j)),.77*sin(9*u+j));
   mist.stroke(bind,path,u=>14*sin(PI*u)**.68,Y,32);
   gold.stroke(bind,u=>add(path(u),[0,-5,2]),u=>2.13*sin(u*PI)**.37,Y,34);
   for(let i=0;i<6;i++){
    const u=.29+.121*i+.018*sin(j+i);
    lights.glint(bind(u),add(path(u),[side*5,7,13*sin(13*u+j)]),i===4?11:5)
   }
  }
  const mote=new Veil();
  const tip=ids.at(-1),b=r.bone('Willow'+j,tip,p(.94),{rot:t=>[7*sin(t*.0067+j),16*sin(t*.013+j),18*cos(t*.0072+2*j)],step:65});
  for(let k=0;k<3;k++){
   const start=p(.94,.36*k);
   const strand=u=>add(start,[(j-4)*9*u+18*sin(k+5*u)*u,33*sin(j+k+2*u)*u,43*u+14*sin(k+3*u)]);
   mote.stroke(b,strand,u=>(k+1)*1.9*sin(PI*u)**.6,Y,14);
   lights.glint(b,strand(.76),8)
  }
  mote.light(r,'Nib',pearl?'ffda82':'ed685e',t=>alpha(t)*(.41+.48*bell(t,331+57*j,141)))
 }
 temper(r,fur,t=>.94*alpha(t));
 gold.light(r,'Nib','ffc653',alpha);mist.light(r,'Nib','fb5939',t=>.63*alpha(t));
 edge.light(r,'Nib','fff5b3',alpha);tufts.light(r,'Nib','ffebc7',alpha);
 lights.light(r,'Aster','fff3d4',t=>.78*fade(t,44,234,823,1294))
}
function lanterns(r){
 const body=new Mesh(),halo=new Veil(),dots=new Veil(),stitch=new Veil();
 for(let i=0;i<6;i++){
  const b=r.m.Bones.find(b=>b.Name==='Wick'+i).ObjectId;
  for(let k of [-1,1]){
   const f=u=>polar(TAU*u,24.8,34*k);
   body.pipe(b,f,()=>3.84,C.onyx,16,6);
   body.pipe(b,u=>add(f(u),[0,0,2.8]),()=>1.29,C.gold,16,5);
   stitch.stroke(b,f,2,Z,24)
  }
  for(let j=0;j<6;j++){
   const a=TAU*j/6,handle=u=>polar(a,21+9*sin(PI*u),-33+66*u);
   body.pipe(b,handle,()=>1.64,C.red,9,5);
   if(j%2)stitch.stroke(b,handle,u=>1.5*sin(PI*u),polar(a,1,0),10)
  }
  const c=r.bone('Tassel'+i,b,[0,0,-31],{rot:t=>[22*cos(t*.012+i),18*sin(t*.009+i),18*sin(i)],step:49});
  body.tube(c,[[0,0,-32,1.3],[0,0,-52,2.6],[0,0,-60,.4]],C.gold,7,4);
  body.gem(c,[0,0,-67],[5,0,0],[0,5,0],[0,0,11],C.ruby);
  for(let s of [-1,1]){
   const line=u=>[s*11*u,4*s*sin(4*u),-71-26*u];
   body.pipe(c,line,u=>2.4*sin(2.78*u),C.red,9,4);
   halo.stroke(c,line,u=>4*sin(PI*u),Y,13)
  }
  const ring=u=>polar(TAU*u+.35,37+7*sin(4*u),-45+88*u);
  halo.stroke(b,ring,u=>4.5*sin(PI*u)**.58,Z,24);
  for(let k=0;k<5;k++)dots.glint(b,ring(k*.21),k%2?8:5);
  dots.glint(c,[0,0,-66],11)
 }
 const lit=t=>fade(t,12,112,489,636);
 temper(r,body,lit);halo.light(r,'Nib','ff8642',lit);stitch.light(r,'Nib','ffc53d',lit);
 dots.light(r,'Aster','fff3b4',lit)
}
function wisps(r,name){
 const dash=name.endsWith('Recall')||name.endsWith('Stride'),pull=name.endsWith('Converge');
 const m=new Mesh(),spark=new Veil(),stream=new Veil(),fil=new Veil(),blue=new Veil();
 for(const [key,ids]of chains(r)){
  const ctrl=ids.map(id=>Array.from(r.m.PivotPoints[id])),s=Number(key.at(-1));
  const t=u=>dash?.06+u*.79:.025+.944*u;
  const bind=u=>weight(ids,t(u)),f=u=>spline(ctrl,t(u));
  const thread=u=>add(f(u),[0,11*sin(8*u+s),9*cos(11*u-s)]);
  const form=Array.from({length:12},(_,k)=>[...thread(k/11),.03+7*sin(PI*k/11)**.49]);
  m.leaf(bind,form,Z,s%2?C.iris:C.flame,C.dawn,18);
  (s%2?blue:stream).stroke(bind,f,u=>13*sin(PI*u)**.51,Z,33);
  fil.stroke(bind,thread,u=>2.3*sin(PI*u)**.58,Z,29);
  for(let j=0;j<6;j++){
   const u=.14+j*.146;
   spark.glint(bind(u),thread(u),7+4*cos(j))
  }
 }
 const env=(t,u)=>fade(u,0,.1,pull?.42:.36,pull?.68:.85);
 temper(r,m,(t,u)=>env(t,u)*.84);stream.light(r,'Nib','ffc153',env);
 blue.light(r,'Nib','8eaaff',env);fil.light(r,'Nib','ffecb3',env);spark.light(r,'Aster','fff4d2',env)
}
module.exports={tails,lanterns,wisps};

function shrine(r,name){
 const little=name.endsWith('Familiar');
 const gold=new Mesh(),silk=new Veil(),stars=new Veil(),ink=new Mesh();
 const count=little?2:6,R=little?57:272;
 for(let i=0;i<count;i++){
  const a=TAU*i/count+.35;
  const b=r.bone('Offer'+i,little?0:r.root,O,{rot:(t,u)=>[0,0,little?24*sin(u*TAU*2+i):-36+69*ease(u/.83)],step:little?112:43});
  const f=u=>polar(a+.93*u,R*(.73+.23*sin(PI*u)),(little?-.32:.01)*R+R*(little?.87:.43)*sin(2.74*u));
  silk.stroke(b,f,u=>(little?4.3:7.3)*sin(PI*u),Z,19);
  const p=f(.73),side=polar(a+PI/2,1,.24);
  const k=r.bone('Paper'+i,b,p,{rot:(t,u)=>[20*sin(TAU*u*2+i),-21*sin(TAU*u*2+i),57*sin(u*TAU+i*.54)],step:little?125:45});
  const w=little?5:10,h=little?14:28;
  const loc=(s,t)=>add(add(p,mul(side,s*w)),[0,0,t*h]);
  ink.sheet(k,[loc(-1,-1),loc(1,-1),loc(1,1),loc(-1,1)],C.dawn,[.49,.67,.94,.89]);
  for(let j of [-1,0,1])gold.pipe(k,u=>loc(.0+(u*1.16-.58),j*.33+.11*cos(3*u+j)),()=>.11*w,C.ruby,5,4);
  stars.glint(k,loc(0,1),w*1.36)
 }
 const env=(t,u)=>fade(u,0,.12,little?.87:.43,little?.995:.85);
 temper(r,ink,env);temper(r,gold,env);silk.light(r,'Nib','ffae61',env);stars.light(r,'Aster','ffedab',env)
}
module.exports.shrine=shrine;
