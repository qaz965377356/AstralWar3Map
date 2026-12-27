// A stationary, targetable enemy. Open ice lancets leave the captive visible.
// Uses the classic MDX 800 socket names, selection sphere and unit clips.
'use strict';
const {effect,bounds,Mesh,PI,TAU,X,Y,Z,O,mats:C,cos,sin,add,sub,polar,mul,anim,samples,F,U,quat,fade,S,bell,sat,weight,spline}=require('./mesh.cjs');
const {Veil,ease}=require('./vellum.cjs');
function reliquary(core=false){
 const r=effect(core?'SC_Dissonance':'SC_RimePrison',2000,189,305,true,-58);
 const body=new Mesh(),cap=new Mesh(),ribs=new Mesh(),trim=new Veil(),flake=new Veil(),halo=new Veil(),facet=new Veil();
 const ext=bounds([-189,-189,-58],[189,189,305]);
 const clips=[['Stand',1,2001,false],['Death',2020,2780,true],['Walk',2800,3800,false],
  ['Attack',3820,4580,true],['Birth',4610,5210,true]];
 r.m.Sequences=clips.map(([Name,a,b,NonLooping])=>({Name,Interval:U([a,b]),MoveSpeed:Name==='Walk'?120:0,NonLooping,Rarity:0,...ext}));
 const track=(key,fn)=>{
  const keys=[];
  for(const [name,lo,hi] of clips)for(const [frame,v] of samples(lo,hi,(t,u)=>fn(name,u),name==='Stand'?89:43)){
   keys.push([frame,key==='r'?quat(...v):v])
  }
  return anim(keys)
 };
 const root=r.bone('Crystal');
 const opacity=g=>track('a',(n,u)=>{
  const f=n==='Birth'?S(u,0,.28):n==='Death'?1-S(u,.22,.8):1;
  return f*(g?(.75+.15*cos(2*TAU*u)+.07*sin(TAU*u)):1)
 });
 // Staggered crescents lift together in Stand; on Death each has its own
 // angular impulse and falls away from the captive rather than through it.
 if(core){
  const p=[0,0,104];
  const sphere=r.bone('DarkHeart',root,p),stone=r.m.Nodes[sphere];
  stone.Translation=track('t',(n,u)=>[0,0,8*sin(TAU*u)+(n==='Death'?78*sin(PI*u):0)]);
  stone.Rotation=track('r',(n,u)=>[12*sin(TAU*u),9*cos(TAU*u),-360*u]);
  stone.Scaling=track('s',(n,u)=>{
   const k=n==='Death'?1.13-1.11*S(u,.12,.44):.94+.068*cos(TAU*u*2);return [k,k,k]
  });
  body.globe(sphere,p,[40,40,41],C.ink,16,10);
  for(let i=0;i<6;i++){
   const a=TAU*i/6,h=polar(a+PI/2,1,.27),d=polar(a,1,0);
   const b=r.bone('Reliquary'+i,root,p),q=r.m.Nodes[b];
   q.Rotation=track('r',(n,u)=>[n==='Death'?166*u*cos(a):7*cos(TAU*u+i),n==='Death'?143*u*sin(a):8*sin(TAU*u+i),-360*u]);
   q.Translation=track('t',(n,u)=>n==='Death'?polar(a,115*ease(u/.78),89*sin(PI*u)-84*u):[0,0,13*sin(TAU*u+i)]);
   const curve=u=>polar(a+.53*sin(PI*u),23+48*sin(PI*u),14+u*(191+21*cos(i*3.14)));
   const ctrl=Array.from({length:9},(_,j)=>[...curve(j/8),.12+13*sin(PI*j/8)**.65]);
   body.leaf(b,ctrl,d,i%2?C.ink:C.amethyst,C.gold,13);
   cap.gem(b,curve(.56),mul(h,12),mul(d,15),[0,0,28],C.iris);
   cap.gem(b,add(curve(.56),mul(d,9)),mul(h,7),mul(d,11),[0,0,15],C.moon);
   trim.stroke(b,u=>add(curve(u),mul(h,11*sin(u*PI))),u=>2.9*sin(u*PI),d,21);
   halo.stroke(b,curve,u=>11*sin(PI*u)**.63,h,22);
   flake.glint(b,add(curve(.55),mul(d,14)),19);
   const orbit=u=>polar(a+u*.96,53,104+33*sin(a+u*.96));
   ribs.pipe(sphere,orbit,()=>2.2,C.gold,14,5);
   trim.stroke(sphere,orbit,4,Z,17);
   const lead=u=>polar(a+.61*u,83+13*sin(PI*u),9+5*u);
   ribs.pipe(b,lead,u=>3.5*sin(PI*u)**.63,C.iris,12,5);
   facet.grid(b,(u,v)=>polar(a+.36*v+.41*u,71+21*v,18+131*u),18,5)
  }
 }else{
 for(let i=0;i<8;i++){
  const a=i*TAU/8+.19,tall=i%2===0,R=87+7*sin(i*2),H=(tall?184:133)+15*cos(i*4.9);
  const p=polar(a,R,3),side=polar(a+PI/2,1,0),axis=polar(a,1,.04);
  const b=r.bone('Bar'+i,root,p),node=r.m.Nodes[b];
  node.Translation=track('t',(n,u)=>{
   if(n==='Death')return polar(a,78*ease(u/.89),82*sin(PI*u)-69*u*u);
   return polar(a,4*sin(TAU*u+a),4+4*cos(TAU*u+a))
  });
  node.Rotation=track('r',(n,u)=>{
   const inc=n==='Death'?-103*ease(u/.87):n==='Attack'?22*bell(u,.46,.18):4*cos(TAU*u+a);
   return [side[0]*inc,side[1]*inc,3*sin(TAU*u+a)]
  });
  node.Scaling=track('s',(n,u)=>{
   const k=n==='Birth'?.03+.97*ease((u-i*.019)/.73):n==='Death'?1-.98*S(u,.31,.81):1;return [k,k,k]
  });
  const f=u=>polar(a+.26*u+.16*sin(u*3.4),R+13*sin(u*4.5)-26*u*u,7+H*u);
  const ctrl=Array.from({length:9},(_,j)=>[...f(j/8),.09+(tall?14:11)*(.21+.81*sin(PI*j/8))*(1-(j/8)**5)]);
  body.leaf(b,ctrl,axis,tall?C.sea:C.iris,C.moon,15);
  for(const s of [-1,1]){
   const edge=u=>add(f(u),mul(side,s*10*sin(PI*u)**.57));
   trim.stroke(b,edge,u=>1.9*sin(PI*u)**.46,axis,19);
   if(s===1)halo.stroke(b,edge,u=>8.3*sin(PI*u)**.6,axis,19)
  }
  for(const [j,k]of [.21,.57,.79].entries()){
   const q=f(k),d=polar(a,13+j*7,28+5*j);
   const sprout=[[...q,2],[...add(q,mul(d,.42)),6],[...add(q,d),.03]];
   body.leaf(b,sprout,axis,C.moon,C.snow,6);
   if(j===1)flake.glint(b,add(q,d),14)
  }
  const ring=u=>polar(a-.37+.75*u,R-1,13+8*sin(PI*u));
  ribs.pipe(b,ring,u=>4*sin(PI*u)**.42,C.steel,13,6);
  trim.stroke(b,ring,u=>4.11*sin(PI*u),Z,13);
  const h=r.bone('Shiver'+i,b,f(.62));
  r.m.Nodes[h].Rotation=track('r',(n,u)=>[26*sin(TAU*u+i),22*cos(TAU*u+i),360*u]);
  const c=f(.67);
  cap.gem(h,add(c,mul(axis,11)),mul(side,7),mul(axis,8),[0,0,14],C.gold);
  facet.grid(b,(u,v)=>polar(a+u*.58+.27*v,R-3,11+v*H*(.77-.32*sin(PI*u))),13,6)
 }
 const lock=r.bone('Lock',root,[0,0,182]),j=r.m.Nodes[lock];
 j.Translation=track('t',(n,u)=>[0,0,n==='Death'?92*sin(PI*u):10*sin(TAU*u)]);
 j.Rotation=track('r',(n,u)=>[6*cos(TAU*u),7*sin(TAU*u),360*u]);
 j.Scaling=track('s',(n,u)=>{
  const k=n==='Death'?1.04-.99*S(u,.059,.43):n==='Birth'?.03+.97*S(u,.24,.87):1;return [k,k,k]
 });
 cap.gem(lock,[0,0,182],[18,0,0],[0,18,0],[0,0,37],C.moon);
 for(let i=0;i<6;i++){
  const a=i*PI/3,p=polar(a,29,177),d=polar(a+PI/2,1,0);
  ribs.leaf(lock,[[...p,.1],[...polar(a+.28,38,191),5],[...polar(a+.42,39,214),.1]],d,C.steel,C.gold,7);
  flake.glint(lock,polar(a+.41,39,207),9)
 }
 }
 r.veil(body,opacity(false),{shade:49,select:true});
 r.veil(ribs,opacity(false),{shade:49,select:true});r.solid(cap,opacity(false),{select:true});
 trim.light(r,'Nib',core?'ffd590':'bcffff',opacity(true));halo.light(r,'Nib',core?'b96bff':'5dc7ff',opacity(true));
 flake.light(r,'Aster','eaffff',opacity(true));facet.light(r,'Foam','387cef',opacity(true));
 for(const [i,[name,z]]of [['Origin',0],['Head',167],['Overhead',225],['Chest',92]].entries()){
  const sock=r.node(name+' Ref',root,[0,0,z],2048);
  Object.assign(sock,{Path:'',AttachmentID:i});r.m.Attachments.push(sock)
 }
 const cl=r.node('Selection',null,O,8192);
 Object.assign(cl,{Shape:2,Vertices:F([0,0,82]),BoundsRadius:84});r.m.CollisionShapes.push(cl);
 Object.assign(r.m.Info,{NumAttachments:4,BlendTime:65});
 return r
}
module.exports={RimePrison:()=>reliquary(false),Dissonance:()=>reliquary(true)};
