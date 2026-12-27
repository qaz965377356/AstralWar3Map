// Persistent hazards use one handle each. The physical link and the two
// endpoint clasps follow coordinates, with gameplay resolved by the boss AI.
'use strict';
const {O,X,Y,Z,PI,TAU,Mesh,mats:C,effect,polar,add,mul,sub,min,max,sin,cos,spline,S,fade,sat,abs,weight,bell}=require('./mesh.cjs');
const {Veil,ease,wind,sprites}=require('./vellum.cjs');
function manacle(){
 const r=effect('SC_Manacle',1200,94,152,true);
 const teeth=new Mesh(),fire=new Veil(),white=new Veil(),glow=new Veil(),pin=new Veil();
 const b=r.bone('Anchor');
 for(let i=0;i<4;i++){
  const a=i*PI/2+.25;
  const arc=u=>polar(a+1.419*u,61-6*sin(u*PI),7+7*sin(PI*u));
  teeth.pipe(b,arc,u=>1.41+sin(PI*u)*2.45,C.onyx,15,6);
  fire.stroke(b,arc,u=>12*sin(u*PI)**.55,Z,17);
  white.stroke(b,u=>add(arc(u),[0,0,3]),u=>1.91*sin(u*PI),Z,17);
  const p=arc(.51),j=r.bone('Friction'+i,b,p,{move:(t,u)=>polar(a+.66,4*sin(TAU*u+i),8+6*cos(TAU*u+i))});
  const hook=[[...p,.3],[...polar(a+.7,50,31),7],[...polar(a+1.04,53,67),6],[...polar(a+1.16,41,91),.12]];
  teeth.leaf(j,hook,polar(a+1.3,1,.5),C.ruby,C.gold,11);
  const f=u=>spline(hook,u).slice(0,3);
  glow.stroke(j,f,u=>7*sin(PI*u),polar(a,1,.16),19);pin.glint(j,f(.7),11)
 }
 r.solid(teeth,1);fire.light(r,'Nib','ff2610',.88);white.light(r,'Nib','ffe082',.94);
 glow.light(r,'Nib','ff5a17',(t,u)=>.69+.26*sin(2*TAU*u));pin.light(r,'Aster','ffdc83',.85);
 return r
}
function tether(){
 const r=effect('SC_Tether',1000,[[-2,-32,-52],[502,32,42]],0,true);
 const metal=new Mesh(),rim=new Veil(),red=new Veil(),glints=new Veil(),core=new Veil();
 const chain=Array.from({length:14},(_,i)=>[500*i/13,0,-14*sin(PI*i/13)]);
 const links=chain.map((p,i)=>r.bone('Shackle'+i,null,p,{
  rot:(t,u)=>[(12+9*sin(i*3))*cos(TAU*u-2.1*i),0,0],
  move:(t,u)=>[0,3*sin(PI*i/13)*sin(TAU*u-.5*i),6*sin(PI*i/13)*cos(2*TAU*u-.91*i)],step:58}));
 const bind=u=>weight(links,u);
 red.stroke(bind,u=>[500*u,0,-14*sin(PI*u)],u=>14*sin(PI*u)**.52,Z,42);
 core.stroke(bind,u=>[500*u,4*sin(PI*u*16),-14*sin(PI*u)],u=>2*sin(PI*u)**.46,Z,49);
 for(let i=0;i<13;i++){
  const p=[500*(i+.5)/13,0,-14*sin(PI*(i+.5)/13)],angle=i%2===1?.34:1.88;
  const h=[0,cos(angle),sin(angle)],n=[0,-sin(angle),cos(angle)];
  const b=links[i];
  const f=u=>add(p,add([20.8*cos(TAU*u),0,0],mul(h,10*sin(TAU*u))));
  metal.pipe(b,f,()=>3.23,C.onyx,20,6);
  metal.pipe(b,u=>add(f(u*.42),mul(n,1.8)),()=>1.8,C.gold,12,5);
  for(let k of [-1,1])rim.stroke(b,u=>add(f(u),mul(n,2.86*k)),u=>1.6+.62*sin(u*TAU),n,24);
  if(i%2===0)glints.glint(b,f(.39),9)
 }
 r.solid(metal,1);
 rim.light(r,'Nib','ffa13b',.94);red.light(r,'Nib','ff2709',.83);
 core.light(r,'Nib','fff4a9',(t,u)=>.67+.26*cos(2*TAU*u));
 glints.light(r,'Aster','ffdd9b',(t,u)=>.61+.33*sin(TAU*u));
 for(const s of [1,-1]){
  const b=r.bone('Firefly'+s,null,[250,0,0],{move:(t,u)=>[s*218*(u*2-1),0,-17*sin(PI*u)],step:38});
  const e=new Veil(),bright=new Veil();
  e.glint(b,[250,0,0],24);e.star(b,[250,0,0],38,10);
  const env=(t,u)=>sin(PI*u)**.6;
  bright.stroke(b,v=>[250+s*51*(v-1),6*sin(5*v),2+9*v],v=>5*sin(PI*v),Z,14);
  e.light(r,'Aster','ffe48f',env);bright.light(r,'Nib','ff3d08',env)
 }
 return r
}
function rupture(){
 const r=effect('SC_ChainBreak',825,248,259);
 const shrapnel=new Mesh(),fire=new Veil(),spall=new Veil(),spark=new Veil();
 for(let i=0;i<11;i++){
  const a=TAU*i/11+.29*sin(i*7),p=polar(a,23,45),h=polar(a+1.57,1,0),time=(i%4)*19;
  const b=r.bone('Ring'+i,null,p,{move:t=>{
   const u=sat((t-time)/(473+56*sin(i*53)));
   return polar(a,(105+57*sin(i*3))*ease(u),109*sin(PI*u)+26*u-58*u*u)
  },rot:(t,u)=>[247*u*cos(i),120*u*sin(i*7),49*i+179*u],step:23});
  const arc=u=>add(p,add(polar(TAU*u*.82,12,0),[0,0,7*cos(6*u)]));
  shrapnel.pipe(b,arc,()=>2.4,C.steel,15,6);
  fire.stroke(b,arc,u=>2.9*sin(PI*u),Z,16);spark.glint(b,arc(.7),13);
  const q=r.bone('Blast'+i,null,O,{scale:t=>.11+.88*ease((t-time)/219),step:29});
  spall.stroke(q,u=>polar(a+.14*sin(5*u),15+(121+58*cos(i))*u,27+97*sin(PI*u)),u=>5*sin(PI*u)**.51,h,22)
 }
 const t=t=>fade(t,-12,28,327,625);
 r.veil(shrapnel,t,{shade:49});fire.light(r,'Nib','ff9037',t);spark.light(r,'Aster','fff6dc',t);
 spall.light(r,'Nib','ffd66b',u=>fade(u,-11,12,104,368));
 sprites(r,'Arc',24,276,7,[0,0,65],['fffce8','ff813b','7d2551'],{speed:211,sizes:[63,94,34],width:44,length:70,gravity:174});
 sprites(r,'Vapour',35,572,14,[0,0,23],['ffa43f','7e272f','260e2a'],{speed:117,sizes:[41,81,35],width:102,length:82,gravity:14,alpha:[146,122,0],blend:true});
 return r
}
module.exports={Manacle:manacle,Tether:tether,ChainBreak:rupture};

function haven(){
 const r=effect('SC_Haven',2890,293,577);
 const ring=new Mesh(),lock=new Mesh(),glow=new Veil(),edge=new Veil(),star=new Veil(),shell=new Veil(),light=new Veil(),sky=new Veil();
 const bed=r.bone('SafeArea');
 // The exact 240-unit edge does not contract. Only the upper ribs close.
 for(let k=0;k<8;k++){
  const a=TAU*k/8;
  const f=u=>polar(a+.77*u,238,9+3*sin(PI*u));
  ring.pipe(bed,f,()=>3.6,C.gold,18,6);glow.stroke(bed,f,17,Z,20);
  edge.stroke(bed,u=>add(f(u),[0,0,4]),4,Z,18);
  const p=polar(a,220,12),h=polar(a+PI/2,1,0),axis=polar(a,1,.14);
  const b=r.bone('Arch'+k,bed,p,{rot:t=>{
   const w=22*(1-S(t,43,448))-26*S(t,1871+k*13,2701);
   return [h[0]*w,h[1]*w,4*sin(t*.005+k)]
  },scale:t=>[1,1,.11+.91*ease(t/483)+.04*sin(t*.005+k)],step:67});
  const g=u=>polar(a+.29*sin(3*u),222-116*u**2+18*sin(PI*u),14+286*u);
  const ctrl=Array.from({length:9},(_,i)=>[...g(i/8),.1+(k%2?9:17)*sin(PI*i/8)**.7]);
  lock.leaf(b,ctrl,axis,C.mint,C.gold,14);
  for(let j of [-1,1]){
   const line=u=>add(g(u),mul(h,j*(k%2?18:32)*sin(PI*u)));
   edge.stroke(b,line,u=>1.99*sin(PI*u)**.53,axis,23);
   if(k%2===0)sky.stroke(b,line,u=>11*sin(PI*u),axis,23)
  }
  light.stroke(b,g,u=>16*sin(PI*u)**.69,axis,24);
  star.glint(b,g(.79),22);
  for(let i=0;i<3;i++){
   const q=polar(a+.36+(i-1)*.07,202-10*i,17);
   ring.gem(bed,q,mul(axis,8),mul(h,5),[0,0,6],C.dawn)
  }
 }
 const roof=r.bone('Zenith',bed,[0,0,261],{rot:t=>[0,0,37*ease(t/1582)+49*S(t,1788,2680)],move:t=>[0,0,13*cos(.006*t)-33*S(t,1895,2698)]});
 for(let i=0;i<6;i++){
  const a=i*PI/3,h=polar(a+PI*.5,1,0),v=polar(a,1,0);
  const f=u=>polar(a+.6*u,27+69*sin(PI*u),279+175*u);
  lock.leaf(roof,Array.from({length:7},(_,j)=>[...f(j/6),.05+14*sin(j*PI/6)]),v,C.gold,C.moon,13);
  light.stroke(roof,f,u=>17*sin(PI*u),h,23);
  edge.stroke(roof,u=>add(f(u),mul(h,11)),u=>2.15*sin(PI*u),h,19);
  star.glint(roof,f(.6),14)
 }
 const p=[0,0,356];ring.gem(roof,p,[25,0,0],[0,25,0],[0,0,61],C.mint);
 star.glint(roof,p,67);
 for(let i=0;i<4;i++){
  const a=TAU*i/4;
  sky.stroke(bed,u=>polar(a+.75*u,87-74*u,14+518*u),u=>34*sin(PI*u)**.57,polar(a,1,.1),29)
 }
 shell.grid(bed,(u,v)=>polar(TAU*u+.54*v,236*cos(1.46*v),16+331*sin(1.46*v)),83,13);
 const show=t=>fade(t,-136,49,2790,2880),rise=t=>fade(t,0,343,2790,2882);
 r.veil(ring,show,{shade:49});r.veil(lock,rise,{shade:49});
 glow.light(r,'Nib','ffa535',show);edge.light(r,'Nib','fff4a1',show);
 light.light(r,'Nib','ffca60',rise);star.light(r,'Aster','ffffde',rise);
 sky.light(r,'Nib','56fff0',t=>rise(t)*(.36+.39*S(t,1541,2674)));
 shell.light(r,'Foam','ffdc82',t=>rise(t)*(.17+.45*S(t,1751,2741)));
 for(let i=0;i<4;i++)sprites(r,'Aster',91+i*561,19*48,26,[0,0,56],['fffce4','ffd448','27dd92'],{speed:202,gravity:-142,width:193,length:196,latitude:28,sizes:[6,15,1]});
 return r
}
function calamity(){
 const r=effect('SC_Calamity',2821,898,1207);
 const bodies=new Mesh(),cracks=new Veil(),tail=new Veil(),flame=new Veil(),spark=new Veil();
 for(let i=0;i<5;i++){
  const a=i*TAU/5+.47,R=i===0?27:354+94*cos(i*8),p=polar(a,R,91);
  const b=r.bone('Star'+i,null,p,{move:t=>{
    const u=1-sat((t-(1775+i*63))/(2800-(1775+i*63)))**2;
    return [382*u,147*u,u*(826+61*cos(5*i))]
   },scale:t=>(i?.57:1.04)*(.38+.69*ease((t-1749)/857)),step:43,times:[2700,2780,2800]});
  const k=r.bone('Core'+i,b,p,{rot:t=>[t*.069,-t*.079,t*.13],step:67});
  bodies.globe(k,p,[65,61,68],C.onyx,14,9);
  for(let j=0;j<6;j++){
   const angle=TAU*j/6,axis=polar(angle,1,.2);
   const line=u=>add(p,polar(angle+.37*sin(u*6.3+j)+.1*sin(u*21),64*sin(PI*u),65*cos(PI*u)));
   cracks.stroke(k,line,u=>5.2*sin(PI*u)**.49,axis,22);
   const f=u=>add(add(p,polar(angle+u*1.12,(53+11*cos(16*u))*sin(2.94*u+.38),0)),[162*u,63*u,324*u]);
   tail.stroke(b,f,u=>23*sin(PI*u)**.59,axis,28);
   flame.stroke(b,u=>add(f(u),mul(axis,11*sin(6*u+j))),u=>4.2*sin(PI*u)**.73,axis,25);
   spark.glint(b,f(.09),18)
  }
 }
 const show=t=>fade(t,1665,2072,2799,2820);
 r.veil(bodies,show,{shade:49});cracks.light(r,'Nib','ff772e',show);
 tail.light(r,'Nib','ff300e',show);flame.light(r,'Nib','ffce52',show);spark.light(r,'Aster','ffe05c',show);
 return r
}
function blast(final,night=false){
 const r=effect(final?'SC_Cataclysm':night?'SC_VoidTear':'SC_Fissure',final?1220:941,final?1051:282,final?788:427),R=final?788:178;
 const slag=new Mesh(),stream=new Veil(),gold=new Veil(),steam=new Veil(),star=new Veil(),scorch=new Veil();
 scorch.star(r.bone('Bed'),[0,0,6],R*1.06);
 scorch.stain(r,'Scorch',night?'33104d':'833434',t=>fade(t,0,61,272,r.duration-33));
 const rim=r.bone('Pyroclast',null,O,{scale:t=>{
  const u=.09+.91*ease(t/(final?651:420));return [u,u,.05+.91*fade(t,2,122,209,624)]
 }});
 wind(steam,rim,R*.84,R*.23,final?232:104,0,TAU,.58,.71,69);
 r.cinders={skin:new Mesh(),coat:new Veil(),snow:new Veil(),crack:new Veil(),hotJet:new Veil()};
 const n=final?14:7;
 for(let i=0;i<n;i++){
  const a=TAU*i/n+.09*sin(i*5.19),p=polar(a,R*(.19+.101*sin(i*6.76)),24),h=polar(a+1.57,1,0);
  const b=r.bone('Spall'+i,null,p,{move:t=>{
   const u=sat(t/(583+152*cos(4*i)));
   return polar(a,(.43+.2*cos(5*i))*R*ease(u),(.71+.33*sin(i*7))*(final?382:145)*sin(PI*u)-48*u*u)
  },rot:t=>[149*S(t,46,526),26*cos(t*.008+i),t*.38],step:43});
  const f=u=>polar(a+.28*sin(6*u),R*(.05+u*.88),16+(final?251:107)*sin(u*PI));
  stream.stroke(rim,f,u=>(final?31:18)*sin(PI*u)**.71,h,19);
  gold.stroke(rim,u=>add(f(u),mul(h,12*sin(i+9*u))),u=>4.4*sin(PI*u)**.47,Z,18);
  cinder(r,slag,star,final,night,R,i,b,p,h,a)
 }
 const hot=t=>fade(t,-31,32,228,719);
 const {skin,coat,snow,crack,hotJet}=r.cinders,short=t=>fade(t,0,51,182,514);
 r.veil(skin,short,{shade:49});coat.light(r,'Foam',night?'578dff':'ff9928',short);
 hotJet.light(r,'Nib',night?'6a4bf5':'ff5c19',short);
 crack.light(r,'Nib',night?'a1f8ff':'ffde87',short);
 snow.light(r,'Aster',night?'f7ebff':'ffedbb',hot);
 const shine=new Veil(),axis=r.bone('Eruption',null,O,{scale:t=>.08+1.12*fade(t,-17,87,161,436),step:29});
 shine.glint(axis,[0,0,43],final?321:101);
 shine.star(axis,[0,0,82],final?126:54,final?428:235,X,Z);
 shine.light(r,'Aster',night?'c8d6ff':'ffdf85',t=>fade(t,-15,26,105,307));
 r.veil(slag,t=>fade(t,7,87,348,623),{shade:49});stream.light(r,'Nib',night?'8f58ff':'ff4210',hot);
 gold.light(r,'Nib',night?'81daff':'ffe067',hot);star.light(r,'Aster',night?'abbbff':'ffa323',hot);steam.light(r,'Foam',night?'8e67ed':'fa5a22',t=>hot(t)*.74);
 sprites(r,'Vapour',29,final?935:684,final?47:17,[0,0,57],night?['6e4194','3a2a75','19182c']:['ac6329','472a37','261229'],{speed:final?417:163,width:R,length:R,gravity:97,blend:true,alpha:[122,134,0],sizes:final?[57,214,132]:[22,111,43]});
 sprites(r,'Aster',73,741,final?59:19,[0,0,41],night?['ffffff','829cff','6521c3']:['fff9c5','fa842d','9a2233'],{speed:final?626:224,width:R,length:R,gravity:401,sizes:[12,19,2]});
 return r
}
Object.assign(module.exports,{Haven:haven,Calamity:calamity,Cataclysm:()=>blast(true),Fissure:()=>blast(false),VoidTear:()=>blast(false,true)});

function cinder(r,slag,star,final,night,R,i,b,p,h,a){
 const {skin,coat,snow,crack,hotJet}=r.cinders;
 const q=(final?26:11)*(1+.36*cos(i*7.71));
 const rock=[[...add(p,mul(h,-q)),1.2],[...add(p,[-q*.36,0,-q*.47]),q*.61],
  [...add(p,[q*.21,0,.39*q]),q*.82],[...add(p,[q*.63,q*.28,q*1.7]),.11]];
 slag.leaf(b,rock,polar(a,1,.09),night?C.amethyst:C.ash,night?C.iris:C.ruby,6);
 const edge=u=>add(spline(rock,u).slice(0,3),mul(h,.41*q*sin(PI*u)));
 crack.stroke(b,edge,u=>.15*q*sin(PI*u)**.47,polar(a,1,.21),12);
 for(let k=0;k<3;k++){
  const g=add(p,polar(a+k*2.4,q*(1.5+k*.66),q*sin(i+k)*1.84));
  slag.gem(b,g,mul(h,q*.4),polar(a,.3*q,0),[0,0,.63*q],k?C.onyx:night?C.iris:C.flame);
  snow.glint(b,g,q*.66)
 }
 const axis=polar(a,1,.08);
 const lc=r.bone('Crack'+i,null,O,{scale:t=>{
  const w=.05+1.04*ease((t-i*2)/(326+91*sin(6.9*i)));
  return [w,w,.16+.84*fade(t,3+i*2,115,185,516)]
 },rot:t=>[3*cos(.008*t+i),0,22*S(t,105,436)],step:27});
 const col=(u,v=0)=>polar(a+.21*u+.19*v+.067*sin(11*u+i),(21+R*u*(.47+.25*cos(i*4.13)))*(1+v*.1),
  13+(final?376:174)*sin(PI*u*.72)*(.82+.48*sin(i*2.1))*(1+.27*v));
 hotJet.stroke(lc,u=>col(u),u=>(final?41:17)*sin(PI*u)**.67,polar(a,1,.48),23);
 for(let j of [-1,1]){
  crack.stroke(lc,u=>col(u,j*.47),u=>(final?7.3:3.2)*sin(PI*u)**.68,polar(a,1,.33),24);
  snow.glint(lc,col(.71,j*.49),final?23:11)
 }
 if(i%2===0){
  coat.grid(lc,(u,v)=>col(u,(v-.5)*1.46),18,6);
  skin.leaf(lc,Array.from({length:7},(_,k)=>[...col(k/6),.07+q*.83*sin(PI*k/6)]),axis,night?C.iris:C.red,night?C.moon:C.flame,10)
 }
 star.glint(b,edge(.78),final?29:15)
}
