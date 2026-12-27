/** One silhouette per status. Single-handle pair reactions use the same
 * palette, with a dark facet under the luminous edge on light terrain. */
'use strict';
const {Mesh,effect,mats:C,PI,TAU,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,smooth,S,bell,fade,spline,weight}=require('./mesh.cjs');
const inks={
 Fire:[C.flame,'ff6222','ffcf56'], Frost:[C.moon,'69ccff','e2ffff'],
 Thunder:[C.gold,'ffa428','fff86a'], Water:[C.sea,'497cff','7bfcff'],
 Light:[C.dawn,'ffd170','fff5d1']
};
function mark(name){
 const r=effect('SC_Mark'+name,1660,46,81,true,-12);
 const [c,color,crest]=inks[name],a=new Mesh(),spark=new Mesh(),glow=new Mesh();
 const p=[0,0,25],b=r.bone('Medallion',null,p,{
  move:(t,u)=>[0,0,3.5*sin(TAU*u)],rot:(t,u)=>[17+6*sin(TAU*u),5*cos(TAU*u),12*cos(TAU*u)],step:133});
 const plane=[0,-.71,.71],v=[0,.77,.68],local=(x,z,d=0)=>add(add(p,mul(X,x)),add(mul(v,z),mul(plane,d)));
 const blade=(x,z,u,w,h,mat=c)=>{
  const pt=local(x,z),tip=local(u,w);
  const ctrl=[[...pt,.13],[...local(x*.61+u*.39,z*.61+w*.39),h],[...tip,.06]];
  a.leaf(b,ctrl,plane,mat,C.onyx,4);
  spark.band(b,t=>add(add(mul(pt,1-t),mul(tip,t)),mul(plane,h*.38)),h*.52,plane,'blade',4)
 };
 if(name==='Fire'){
  for(const s of [-1,1])blade(0,-17,15*s,9+2*s,7);
  a.leaf(b,[[...local(1,-16),2],[...local(-4,-4),11],[...local(5,8),7],[...local(0,23),.1]],plane,C.red,C.gold,6);
  blade(1,-13,2,9,5,C.dawn)
 }else if(name==='Thunder'){
  const outline=[[-6,19],[15,19],[2,3],[12,3],[-13,-22],[-4,-3],[-15,-3]];
  for(const s of [1,.75]){
   const pts=outline.map(([x,z])=>local(s*x,s*z,s===1?0:3));
   for(const triangle of [[0,1,2],[0,2,6],[2,3,4],[2,4,5],[2,5,6]])
    a.sheet(b,triangle.map(i=>pts[i]),s===1?C.onyx:C.gold,s===1?[.15,.44,.72]:[.94,.65,.99])
  }
  spark.band(b,t=>local(9-16*t,14-27*t,4),3,plane,'blade',5)
 }else if(name==='Water'){
  a.globe(b,local(0,-4),[14,12,12],C.sea,8,5);
  a.leaf(b,[[...local(0,-12),3],[...local(-3,-2),13],[...local(4,20),.05]],plane,C.sea,C.moon,5);
  a.gem(b,local(-4,-4,11),[4,0,0],mul(plane,4),mul(v,8),C.mint);
  spark.star(b,local(-5,-5,13),9)
 }else{
  const ice=name==='Frost';
  for(let i=0;i<(ice?6:4);i++){
   const q=i*TAU/(ice?6:4)+PI/2;
   const u=[cos(q),sin(q)],tip=ice?21:i%2?19:24;
   blade(0,0,u[0]*tip,u[1]*tip,ice?5:7);
   if(ice)for(let s of [-1,1]){
    const j=local(u[0]*13+u[1]*4*s,u[1]*13-u[0]*4*s);
    a.sheet(b,[j,local(u[0]*7,u[1]*7),local(u[0]*11,u[1]*11)],C.moon,[.82,.28,.57]);
   }
  }
  a.gem(b,local(0,0,3),[6,0,0],mul(plane,4),mul(v,6),ice?C.snow:C.gold)
 }
 glow.disc(b,p,24,23,'dot',X,v);spark.star(b,local(0,-1,6),10);
 r.solid(a,1);r.glow(glow,color,(t,u)=>.29+.09*sin(TAU*u),{step:173});
 r.glow(spark,crest,(t,u)=>.84+.1*cos(TAU*2*u),{step:132});
 return r
}
function enchant(name){
 const r=effect('SC_Enchant'+name,1440,92,101,true,-64);
 const [c,color,crest]=inks[name],rim=new Mesh(),shards=new Mesh(),a=new Mesh();
 for(let i=0;i<3;i++){
  const q=i*TAU/3,b=r.bone('Slip'+i,null,O,{
   rot:(t,u)=>[8*sin(TAU*u+q),12*cos(TAU*u+q),360*u],
   move:(t,u)=>[0,0,9*sin(2*TAU*u+q)],step:107});
  const p=u=>polar(q+u*(name==='Thunder'?.91:1.27),34+8*sin(u*PI),
    37*u-13+(name==='Thunder'?7*sin(u*PI*4):0));
  const ep=p(.91);
  rim.band(b,p,u=>5.2*sin(PI*u),Z,'blade',11);
  shards.star(b,ep,10);
  a.gem(b,ep,[3.5,0,0],[0,3.5,0],[0,0,7.5],c)
 }
 r.glow(rim,color,.57);r.glow(shards,crest,.77);r.veil(a,.78);
 return r
}
const pairs={
 ElementReactBurst:['Light','Light','spark'],
 Melt:['Frost','Fire','shatter'], Vapor:['Water','Fire','steam'],
 Overload:['Fire','Thunder','surge'], Freeze:['Water','Frost','cage'],
 Conduct:['Frost','Thunder','surge'], Aurora:['Light','Frost','curtain'],
 Wildfire:['Light','Fire','fire'], Judgement:['Light','Thunder','lance'],
 Spring:['Light','Water','bloom'], Arcwater:['Thunder','Water','charge']
};
function reaction(name){
 const [one,two,kind]=pairs[name],long=kind==='cage';
 const len=long?786:kind==='spark'?486:632;
 const r=effect('SC_'+name,len,185,248);
 const debris=new Mesh(),lit=new Mesh(),under=new Mesh(),hot=new Mesh();
 const [,color]=inks[one],[c,shade,white]=inks[two];
 const bolt=['surge','lance','charge'].includes(kind);
 const num=kind==='spark'?4:kind==='steam'?3:kind==='curtain'?4:bolt?4:long?6:5;
 r.events=[31,73,141,256,len-70];
 for(let i=0;i<num;i++){
  const a=TAU*i/num,sg=i%2?-1:1;
  const v=polar(a,1,0),h=polar(a+PI/2,1,0),p=polar(a,23,24);
  const delay=i*12;
  const b=r.bone('Fray'+i,null,p,{
   rot:t=>[6*sin(.02*t+i),7*cos(.025*t+i),sg*(long?6:24)*S(t,delay,286)],
   scale:t=>.46+.64*S(t,delay,85+delay)-.16*S(t,85+delay,164+delay)-.88*S(t,len*(long?.85:.51),len-21),
   move:t=>long?[0,0,-34*(1-S(t,0,87))]:[0,0,(kind==='steam'?123:40)*S(t,90+delay,len-39)],
   step:59});
  const f=(q,u,z)=>polar(a+q,u,z);
  let ctrl,axis=v;
  switch(kind){
  case 'cage':
   ctrl=[[...f(0,30,6),6],[...f(0,61,34),20],[...f(.18,63,78),11],[...f(.22,43,126+i%2*24),.02]];
   break;
  case 'shatter':
   ctrl=[[...p,1],[...f(.11,46,53),17],[...f(.31,78,44+sg*14),10],[...f(.49,124,82+sg*31),.05]];
   axis=h;break;
  case 'steam':
   ctrl=[[...p,1],[...f(.62,57,64),23],[...f(2.1,52,111),17],[...f(3.2,18,162),.02]];
   break;
  case 'curtain':
   ctrl=[[...p,1],[...f(.74,61,52),21],[...f(1.41,86,118),29],[...f(2.5,99,157),.02]];
   break;
  case 'fire':
   ctrl=[[...p,.1],[...f(.26,45,68),21],[...f(.27,66,71),17],[...f(.18,97,149),.04]];
   break;
  case 'bloom':
   ctrl=[[...p,1],[...f(.12,41,85),16],[...f(.25,79,93),13],[...f(.52,113,54),.09]];
   axis=h;break;
  default:
   ctrl=[[...p,.01],[...f(.15,54,46),10],[...f(.21,80,39),.01]];axis=Z
  }
  const line=u=>spline(ctrl,u).slice(0,3);
  if(bolt){
   const y=kind==='lance'?195:kind==='charge'?74:127;
   const s=kind==='lance'?37:kind==='charge'?123:92;
   const points=[p,f(.17,s*.31,y*.29),f(-.16,s*.74,y*.46),f(.23,s*.68,y*.59),f(.04,1.14*s,y)];
   const zig=u=>spline(points,u).slice(0,3);
   under.band(b,zig,11,h,inks[one][0],12,(u,k)=>k>0?.68:.19);
   lit.band(b,zig,17,h,'satin',12);
   hot.band(b,zig,5,h,'line',12);
   debris.gem(b,points[2],mul(h,7),mul(v,8),[0,0,13],c)
  }else{
   debris.leaf(b,ctrl,axis,c,inks[one][0],6);
   lit.band(b,line,u=>16*sin(PI*u),axis,'satin',11);
   hot.band(b,line,u=>6*sin(PI*u),axis,'blade',11)
  }
  const spark=line(.78);
  hot.star(b,spark,18);
  const arc=u=>f(.17+.35*u,34+46*u,18+9*sin(PI*u));
  under.band(b,arc,u=>8*sin(PI*u),Z,C.onyx,7,(u,k)=>k>0?.64:.3);
  lit.band(b,arc,u=>12*sin(PI*u),Z,'blade',7)
 }
 const base=r.bone('Glint');
 hot.star(base,[0,0,64],71);
 const a=t=>.93*(1-S(t,len*(long?.83:.39),len-25));
 r.veil(debris,a);r.veil(under,a);r.glow(lit,color,a);
 r.glow(hot,kind==='spark'?white:shade,t=>.94*(1-S(t,62,len*.64)));
 if(!long)r.burst(32,6,len-115,[0,0,46],[white,color,shade],{tile:6,sizes:[4,10,1],speed:196,gravity:341});
 return r
}
for(const name of Object.keys(inks)){
 module.exports['ElementMark'+name]=()=>mark(name);
 module.exports['ElementEnchant'+name]=()=>enchant(name)
}
for(const n of Object.keys(pairs))module.exports[n]=()=>reaction(n);
