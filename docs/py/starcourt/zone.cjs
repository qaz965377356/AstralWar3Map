/** Timed objectives. Local perimeter = gameplay radius; vertical furniture stays inside it. */
'use strict';
const {Mesh,effect,mats:C,TAU,O,X,Y,Z,add,mul,polar,sin,cos,PI,max,S,sat,fade}=require('./mesh.cjs');

function axis(a){
 const x=polar(a,1,0),y=polar(a+PI/2,1,0);
 return (r,d,h)=>add(add(mul(x,r),mul(y,d)),[0,0,h])
}
function setup(name,R,h,c){
 const r=effect('SC_'+name,2600,R+58,h,true);
 const rim=r.bone('Sill'),base=new Mesh(),line=new Mesh(),haze=new Mesh(),pieces=new Mesh(),light=new Mesh(),flecks=new Mesh();
 const edge=(mesh,b,a,l,radius,z,w,key,lit,n=12)=>mesh.band(b,u=>polar(a+l*u,radius,z),w,Z,key,n,lit);
 edge(base,rim,0,TAU,R-8,7,8,C.ink,.33,96);
 edge(base,rim,0,TAU,R-6,9,4,c,(u,s)=>s>0?.48:.92,96);
 edge(haze,rim,0,TAU,R*.91,6,R*.072,c,(u,s)=>s>0?.15:.71,72);
 edge(line,rim,0,TAU,R-7,11,7,'line',null,96);
 const fin=(glow,fill=1)=>{
  r.solid(base);r.solid(pieces,fill);
  r.veil(haze,[[0,.105],[1280,.18],[2600,.105]],{priority:-2});
  r.glow(line,glow,(t,u)=>.71+.12*sin(TAU*u));
  r.glow(light,glow,(t,u)=>.68+.23*cos(TAU*u));
  if(flecks.size)r.glow(flecks,'ffe6a7',(t,u)=>.79+.21*sin(TAU*u*2));
  return r
 };
 return {r,rim,base,line,haze,pieces,light,flecks,edge,fin}
}
// Hinged porcelain sextants and a brass inner channel. Leave the center open for players.
function ward(){
 const R=600,{r,rim,pieces,light,flecks,edge,fin}=setup('WardOrbit',R,220,C.mint);
 for(let j=0;j<6;j++){
  const a=TAU*j/6,p=axis(a);
  const b=r.bone('Turret'+j,rim,p(R-41,0,20),{
   move:(t,u)=>[0,0,7*sin(u*TAU+a*2)],
   rot:(t,u)=>[5.2*cos(TAU*u+a)*-sin(a),5.2*cos(TAU*u+a)*cos(a),0],step:150});
  pieces.gem(b,p(R-35,0,71),p(20,0,0),p(0,24,0),Z.map(v=>v*65),C.ink);
  pieces.gem(b,p(R-28,0,81),p(17,0,0),p(0,21,0),[0,0,49],C.mint);
  for(let s of [-1,1]){
   pieces.leaf(b,[[...p(R-40,s*7,20),5],[...p(R-28,s*49,41),13],
    [...p(R-25,s*82,78),9],[...p(R-68,s*130,97),.5]],p(1,0,0),C.celadon,C.gold,8);
   light.band(b,u=>p(R-29-28*u*u,s*(16+104*u),36+61*u),u=>5*sin(u*PI),p(1,0,0),'blade',10)
  }
  flecks.star(b,p(R-18,0,86),31);
  edge(pieces,rim,a+.16,.73,R-39,10,u=>5+4*sin(u*PI*2)**2,C.gold,.65,18);
  edge(flecks,rim,a+.23,.58,R-38,12,u=>10*sin(u*PI),'blade',null,17)
 }
 return fin('52f6d8')
}
// Gold seals march clockwise in exact kill order. A single handle represents the full state.
// Eight small bakes avoid per-sector timers and extension-only animation seeking in Warcraft.
function rift(n){
 const R=760,{r,rim,pieces,light,flecks,edge,fin}=setup('Rift'+n,R,321,C.iris);
 const socket=r.bone('Iris',rim,[0,0,91],{
  rot:(t,u)=>[0,0,360*u],move:(t,u)=>[0,0,14*sin(u*TAU)],step:154});
 const d=1-.061*n;
 for(let i=0;i<8;i++){
  const a=PI/2-TAU*i/8,p=axis(a),sealed=i<n;
  const c=sealed?C.gold:C.iris;
  edge(pieces,rim,a-.296,.592,R-33,13,9,sealed?C.gold:C.ink,.69,15);
  if(sealed)edge(flecks,rim,a-.31,.62,R-33,15,12,'blade',null,15);
  pieces.gem(rim,p(R-56,0,46),p(29,0,0),p(0,37,0),[0,0,42],C.onyx);
  pieces.gem(rim,p(R-56,0,57),p(26,0,0),p(0,31,0),[0,0,sealed?74:40],c);
  (sealed?flecks:light).star(rim,p(R-51,0,sealed?115:89),sealed?56:28);
  if(sealed){
   for(const s of [-1,1]){
    pieces.gem(rim,p(R-56,s*48,34),p(17,0,0),p(0,22,0),[0,0,33],C.gold)
   }
  }
  const k=i%2?1:.73;
  pieces.leaf(socket,[[...p(94*d,-4,28),5],[...p(82*d,29,82),22*d],
   [...p(71*d,47,141*k),14*d],[...p(24*d,30,203*k),.5]],p(1,0,0),C.onyx,C.amethyst,7);
  light.band(socket,u=>p((27+61*u)*d,23*max(0,sin(u*PI)),(189-143*u)*k),
   u=>11*d*sin(u*PI),p(1,0,0),'blade',9);
 }
 pieces.gem(socket,[0,0,115],[42*d,0,0],[0,42*d,0],[0,0,100*d],C.amethyst);
 light.star(socket,[0,0,133],81*d);
 return fin('b299ff')
}

// The red drop and the first quarter of the brass ring show the altar price before entry.
function shrine(altar){
 const R=260,{r,rim,pieces,light,flecks,edge,fin}=setup(altar?'VotiveCup':'WaySpark',R,386,altar?C.ruby:C.gold);
 const crown=r.bone('Coffer',rim,[0,0,124],{rot:(t,u)=>[0,0,24*sin(u*TAU)],step:165});
 for(let i=0;i<4;i++){
  const a=TAU*i/4+PI/4,p=axis(a);
  const coin=altar&&i===0?C.red:C.gold;
  edge(pieces,rim,a-.66,1.32,231,14,7,coin,.77,17);
  if(altar&&i===0)edge(light,rim,a-.63,1.26,230,16,9,'blade',null,15);
  for(const s of [-1,1]){
   pieces.leaf(crown,[[...p(29,0,12),2],[...p(48,s*23,46),12],[...p(61,s*33,84),14],
    [...p(75,s*27,138),4],[...p(85,s*17,154),.4]],p(1,0,0),altar?C.ruby:C.celadon,C.gold,8);
   light.band(crown,u=>p(33+52*u,s*29*sin(u*2.49),25+131*u),
    u=>5*sin(u*PI),p(1,0,0),'blade',10);
  }
  pieces.gem(rim,p(R-30,0,28),p(18,0,0),p(0,21,0),[0,0,23],coin);
  flecks.star(rim,p(R-32,0,48),18);
  const dust=r.bone('Orbit'+i,crown,O,{
   rot:(t,u)=>[0,0,360*u],move:(t,u)=>[0,0,36*sin(TAU*u+a)],step:148
  });
  pieces.gem(dust,p(101,0,151),p(6,0,0),p(0,6,0),[0,0,17],coin);
  flecks.star(dust,p(101,0,154),14)
 }
 const h=[0,0,190];
 const heart=r.bone('Heart',rim,h,{
  rot:(t,u)=>[6*sin(TAU*u),0,-360*u],move:(t,u)=>[0,0,15*cos(TAU*u)],step:130});
 if(altar){
  for(let i=0;i<9;i++){
   const a=TAU*i/9,b=TAU*(i+1)/9;
   const q=(t,k,z)=>polar(t,k,z);
   pieces.sheet(heart,[q(a,34,183),q(b,34,183),[0,0,270]],C.ruby,[.71,.28,.98]);
   pieces.sheet(heart,[q(b,34,183),q(a,34,183),q(a,23,154),q(b,23,154)],C.red,[.62,.39,.13,.4]);
   pieces.sheet(heart,[q(a,23,154),q(b,23,154),[0,0,145]],C.ruby,[.36,.18,.51]);
  }
  light.star(heart,[0,0,177],88);
  flecks.star(heart,[20,-26,195],21)
 }else{
  for(let i=0;i<4;i++){
   const p=axis(TAU*i/4);
   pieces.gem(heart,p(29,0,212),p(17,0,0),p(0,24,0),[0,0,68],C.gold);
   light.band(heart,u=>p(34*sin(u*PI),0,148+121*u),6,p(0,1,0),'blade',9)
  }
  pieces.gem(heart,h,[25,0,0],[0,25,0],[0,0,88],C.dawn);
  light.star(heart,[0,0,219],81)
 }
 return fin(altar?'ff6257':'ffce70')
}
function release(){
 const r=effect('SC_Unseal',820,286,334);
 const metal=new Mesh(),flare=new Mesh(),spots=new Mesh();
 for(let i=0;i<8;i++){
  const a=TAU*i/8,p=axis(a);
  const b=r.bone('Joy'+i,null,O,{
   rot:(t,u)=>[0,0,54*(2*u-u*u)],step:45,
   scale:(t,u)=>.12+S(t,0,139)*(1-.61*S(t,300,768)),
   move:(t,u)=>p(129*(2*u-u*u),0,(174+29*cos(a*2))*(2*u-u*u)+14)
  });
  metal.gem(b,O,[9,0,0],[0,9,0],[0,0,28],C.gold);
  spots.star(b,O,38);
  const stream=r.bone('Ray'+i,null,O,{scale:(t,u)=>[.19+u,.19+u,.25+u],step:62});
  flare.band(stream,u=>p(33+158*u,45*sin(u*PI),14+146*u*u),u=>10*sin(u*PI),Z,'blade',11)
 }
 r.solid(metal,[[0,1],[323,1],[610,0]]);
 r.glow(flare,'ffca72',[[0,0],[87,1],[424,.51],[634,0]]);
 r.glow(spots,'ffebba',[[0,0],[74,.99],[334,.93],[762,0]]);
 r.burst(80,19,575,[0,0,94],['ffffff','ffcc6b','ff8842'],{width:130,length:130,speed:219});
 return r
}
module.exports={WardOrbit:ward,VotiveCup:()=>shrine(true),WaySpark:()=>shrine(false),Unseal:release};
for(let n=0;n<8;n++)module.exports['Rift'+n]=()=>rift(n);

// Three rising petals at the hero, one per half second of the offering.
// The countdown is attached to the same transaction that deducts HP.
function vow(){
 const {Veil,ease}=require('./vellum.cjs');
 const r=effect('SC_Offering',1580,106,221),m=new Mesh(),stitch=new Veil(),silk=new Veil();
 for(let i=0;i<3;i++){
  const a=i*TAU/3+.5;
  const p=polar(a,61,21);
  const b=r.bone('Petal'+i,null,p,{rot:t=>[0,0,48*S(t,0,1492)],move:t=>[0,0,72*S(t,820,1520)],
   scale:t=>{const s=.02+.99*ease((t-i*450)/395);return [s,s,s]},step:56});
  const curve=u=>polar(a+.73*u,55+16*sin(PI*u)-16*u,11+101*u);
  const v=polar(a,1,.27),gold=new Veil();
  m.leaf(b,Array.from({length:7},(_,k)=>[...curve(k/6),.08+9*sin(PI*k/6)]),v,C.ruby,C.gold,10);
  silk.stroke(b,curve,u=>11*sin(PI*u),v,17);
  stitch.stroke(b,u=>add(curve(u),[0,0,5]),u=>1.72*sin(PI*u),v,17);
  const d=curve(.81);
  gold.glint(b,d,17);gold.light(r,'Aster','ffdc87',t=>S(t,285+483*i,498+483*i)*(1-S(t,1502,1575)));
 }
 const env=t=>fade(t,1,81,1501,1575);
 r.veil(m,env,{shade:49});stitch.light(r,'Nib','fff4c2',env);silk.light(r,'Nib','ec3252',env);
 return r
}
module.exports.Offering=vow;

function gate(rescue){
 const {Veil}=require('./vellum.cjs');
 const r=effect(rescue?'SC_SoulRest':'SC_Threshold',2400,269,384,true);
 const ground=new Mesh(),arches=new Mesh(),borders=new Veil(),stars=new Veil(),rays=new Veil(),lights=new Veil();
 const b=r.bone('Plinth');
 const R=rescue?200:120;
 const n=rescue?6:4;
 for(let i=0;i<n;i++){
  const a=TAU*i/n;
  const arc=u=>polar(a+.956*u*TAU/n,R-2,6+2*sin(PI*u));
  ground.pipe(b,arc,u=>3.76*sin(PI*u)**.61,rescue?C.mint:C.gold,15,6);
  borders.stroke(b,arc,u=>6*sin(PI*u)**.68,Z,19);
  const p=arc(.47);stars.glint(b,p,9);
  for(let j of [-1,1])ground.leaf(b,[[...arc(.41+j*.17),.05],[...add(p,polar(a+.48,-8,9)),6.3],[...add(p,polar(a+.48,-23,3)),.05]],Z,C.gold,C.mint,6)
 }
 for(let s of [-1,1]){
  const hinge=r.bone('Crest'+s,b,[0,0,19],{rot:(t,u)=>[0,2.2*s*cos(TAU*u),1.91*s*sin(TAU*u)],step:88});
  const P=(u,v=0)=>rescue?[s*(35+21*sin(PI*u)+v),6*sin(4*u),13+189*u]:
    [s*(88+19*sin(PI*u)-79*u**5+v),11*sin(PI*u),9+255*u];
  const ctrl=Array.from({length:9},(_,k)=>[...P(k/8),.08+(rescue?8:13)*sin(k*PI/8)**.71]);
  arches.leaf(hinge,ctrl,Y,rescue?C.celadon:C.onyx,C.gold,21);
  for(let j of [1,-1])borders.stroke(hinge,u=>P(u,7*j),u=>2.54*sin(PI*u)**.56,Y,24);
  lights.stroke(hinge,u=>P(u),u=>21*sin(PI*u)**.61,Y,27);
  for(let i=0;i<5;i++){
   const v=.17+i*.141,p=P(v);
   const k=r.bone('Vane'+s+'_'+i,hinge,p,{rot:(t,u)=>[7*sin(TAU*u+i),s*11*cos(TAU*u-i*.58),0],step:96});
   const end=add(p,[s*((rescue?52:38)+i*6),0,31+11*i]);
   const mid=add(p,[s*41,3,12+i*4]);
   arches.leaf(k,[[...p,2.8],[...mid,7+i],[...end,.1]],Y,rescue?C.moon:C.steel,C.gold,10);
   const f=u=>add(add(p,mul([end[0]-p[0],0,end[2]-p[2]],u)),[s*11*sin(PI*u),0,-7*sin(PI*u)]);
   rays.stroke(k,f,u=>5*sin(PI*u),Y,16);stars.glint(k,f(.81),10);
   if(!rescue)arches.gem(k,p,[8,0,0],[0,8,0],[0,0,14],C.mint)
  }
 }
 if(!rescue){
  const pend=r.bone('GateStar',null,[0,0,206],{rot:(t,u)=>[4*sin(TAU*u),7*cos(TAU*u),u*360],move:(t,u)=>[0,0,12*sin(u*TAU)],step:77});
  ground.gem(pend,[0,0,211],[12,0,0],[0,12,0],[0,0,39],C.mint);
  stars.glint(pend,[0,0,211],25);
  for(let j=0;j<4;j++){
   const a=j*TAU/4;
   const f=u=>polar(a+2.3*u,68*(1-u*u),17+u*181);
   lights.stroke(pend,f,u=>14*sin(PI*u),polar(a,1,.21),23)
  }
 }
 const blink=(t,u)=>.7+.19*cos(TAU*u*2);
 r.solid(ground,1);r.solid(arches,1);
 borders.light(r,'Nib',rescue?'8fffe5':'ffda72',blink);lights.light(r,'Nib',rescue?'30d6df':'ffe560',blink);
 rays.light(r,'Nib','fff2b9',blink);stars.light(r,'Aster','fffbbb',blink);
 return r
}
function soul(){
 const {Veil}=require('./vellum.cjs');
 const r=effect('SC_Wisp',1310,66,73,true,-59),cut=new Mesh(),gold=new Veil(),light=new Veil();
 const b=r.bone('Soul',null,O,{rot:(t,u)=>[11*sin(TAU*u),11*cos(TAU*u),360*u],step:47});
 cut.globe(b,O,[14,14,17],C.mint,10,6);
 for(let j=0;j<3;j++){
  const a=TAU*j/3,f=u=>polar(a+1.62*u,31*sin(2.76*u+.13),-35+75*u);
  cut.pipe(b,f,u=>3*sin(PI*u),C.gold,15,6);
  gold.stroke(b,f,u=>5*sin(PI*u),polar(a,1,.1),17);
  light.glint(b,f(.71),9)
 }
 light.glint(b,O,56);
 r.solid(cut,1);gold.light(r,'Nib','ffe88c',.91);light.light(r,'Aster','a8fff0',(t,u)=>.69+.29*cos(TAU*u));
 return r
}
Object.assign(module.exports,{Threshold:()=>gate(false),SoulRest:()=>gate(true),Wisp:soul});
