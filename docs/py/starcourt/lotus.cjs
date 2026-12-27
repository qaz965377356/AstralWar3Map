/** H008: paired steel, a levitating court, a cross-dive and a lotus
 * with independently opening ranks. The sword silhouettes are 3D at every
 * angle and deliberately smaller than the final gameplay blade.
 */
'use strict';
const {Mesh,mats:C,PI,TAU,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,smooth,S,bell,fade,spline,weight,hypot}=require('./mesh.cjs');
const {Veil,wind,ease}=require('./vellum.cjs');
const {temper,crest}=require('./legends.cjs');
const PEARL='ffdda0',JADE='59ffe2',CYAN='67ceff',EMBER='ff7d39',YELLOW='ffd362';
function blade(mesh,silk,sheen,light,b,p,axis,roll,size,sun){
 const d=unit(axis),x=unit(cross(d,roll)),y=cross(d,x);
 const at=(q,i=0,j=0)=>add(p,mul(add(add(mul(d,q),mul(x,i)),mul(y,j)),size));
 // A real spine and two different bevels make the flat side and the
 // cutting edge read separately on the slide past the camera.
 for(const k of [-1,1]){
  const a=at(0),v=at(29,9*k),h=at(136,6*k),c=at(139),cap=at(125,10*k);
  for(const s of [-1,1]){
   mesh.sheet(b,[a,v,at(29,0,4*s)],sun?C.gold:C.mint,[1,.63,.92]);
   mesh.sheet(b,[v,h,at(136,0,4*s),at(29,0,4*s)],k*s>0?(sun?C.dawn:C.moon):C.steel,[.94,.38,.16,.57]);
   mesh.sheet(b,[v,h,at(135,k*8,1*s),at(29,k*10,1*s)],C.snow,[.93,.85,.99,.87])
  }
  const edge=[[...c,1],[...at(141,15*k,0),4.5],[...at(137,25*k,0),3],[...at(124,32*k,0),.02]];
  mesh.leaf(b,edge,y,sun?C.ruby:C.ink,C.gold,6);
  if(!sun)silk.stroke(b,u=>at(4+128*u,7*k,3),u=>5*sin(PI*u),y,9);
  sheen.stroke(b,u=>at(34+92*u,4*k,5),u=>8*sin(PI*u),y,9)
 }
 mesh.pipe(b,u=>at(135+44*u),3.7*size,C.ink,3,5);
 mesh.gem(b,at(144),mul(x,6*size),mul(y,8*size),mul(d,8*size),C.gold);
 mesh.gem(b,at(178),mul(x,5.3*size),mul(y,5.3*size),mul(d,10*size),sun?C.gold:C.mint);
 silk.stroke(b,u=>at(160+92*u,17*sin(PI*u),14*u),u=>5*sin(PI*u),y,12);
 light.glint(b,at(146),size*28)
}
function array(r,name){
 const dive=name==='LotusDescent',court=name==='LotusCourt',T=r.duration;
 const swords=new Mesh(),light=new Veil(),silk=new Veil(),sheen=new Veil(),wind=new Veil();
 const count=dive?15:9;
 for(let i=0;i<count;i++){
  const a=(i+.15)*TAU/count,u=i/count,q=sin(5*a);
  const foot=polar(a,(dive?83:253)+(dive?41:19)*q,dive?14:27+15*sin(3*a));
  const d=polar(a,dive?.69:.36,1),rot=polar(a+PI/2,1,0);
  const lag=17*(i%6),land=46+(i*191)%427;
  const pose=dive?{
   move:t=>mul(unit(d),398*(1-S(t,land-196,land))-7*bell(t,land+23,21)),
   scale:t=>.008+(1+.2*q)*fade(t,land-235,land-126,land+16,land+138),
   rot:t=>[5*sin(a)*sin(t*.013),0,10*(1-ease(t/T))],step:42,times:[land-112,land,land+28,land+106]
  }:{
   move:t=>polar(a,-71*(1-ease(t/244))+64*S(t,310,525),
       -43*(1-ease((t-lag)/156))+89*bell(t,217+lag,85)+336*S(t,323+lag,548+lag*.5)),
   scale:t=>.016+1.03*fade(t,lag,124+lag,348+lag,565+lag*.24),
   rot:t=>[9*sin(a),-14*cos(a),-22*(1-ease(t/285))+21*S(t,326,553)],step:37
  };
  const b=r.bone('Script'+i,r.root,foot,pose);
  blade(swords,silk,sheen,light,b,foot,d,rot,dive?.81:.93,(i%3===0||dive&&i%2));
  if(dive){
   const cut=u=>add(foot,mul(d,18+323*u));
   wind.stroke(b,cut,u=>(27+9*q)*sin(PI*u),rot,22)
  }else{
   const path=u=>polar(a-1.07*(1-u),62+179*u,11+96*u*u);
   wind.stroke(b,path,u=>24*sin(u*PI),Z,25)
  }
 }
 const glow=t=>fade(t,-27,34,.72*T,T-7);
 temper(r,swords,t=>.94*glow(t));
 light.light(r,'Aster',PEARL,t=>glow(t)*.94);
 silk.light(r,'Nib',PEARL,t=>.72*glow(t));
 sheen.light(r,'Nib',JADE,t=>.96*glow(t));
 wind.light(r,'Nib',dive?YELLOW:JADE,t=>glow(t)*(dive?.86:.52));
 if(dive)crest(r,'Whorl',375,82,2,588,'56c9cf',-.46,.21)
}

module.exports={array,blade};

function flower(r){
 const petals=new Mesh(),blade=new Mesh(),flow=new Veil(),flecks=new Veil(),
       veins=new Veil(),amber=new Veil(),sparks=new Veil();
 // Curved petal sections meet along a raised rib. Facing surfaces take
 // celadon, undersides take ink. Outer petals open before the heart does.
 for(let ring=0;ring<2;ring++){
  const N=ring?6:9;
  const base=r.bone('Calyx'+ring,r.root,O,{
   rot:t=>[0,0,(ring?-1:1)*(37*S(t,0,490)-8+13*S(t,650,1190))],
   scale:t=>.02+fade(t,23+ring*63,181+ring*69,532+113*ring,1050+88*ring),step:57});
  for(let j=0;j<N;j++){
   const a=TAU*(j+.27*ring)/N,phi=j*67%107+ring*63;
   const b=r.bone('Petal'+ring+'_'+j,base,[0,0,23],{
    rot:t=>{const f=(ring?37:54)*(1-S(t,phi+38,phi+274))-8*bell(t,phi+287,73)+11*S(t,547,928);
      return [f*sin(a),-f*cos(a),3*sin(t*.008+j)]},
    move:t=>[0,0,11*sin(2*a+t*.007)+69*S(t,531+phi,1090+phi)],step:58,times:[phi+199,phi+282]});
   const h=ring?266:131,reach=(ring?205:331)+19*sin(a*2.38);
   const point=(u,v,lift=0)=>{
    const k=sin(PI*u)**.77,d=polar(a,33+reach*u,12+h*u-39*k+15*sin(u*TAU)+8*v*v*k+lift);
    return add(d,polar(a+PI/2,(v*(ring?56:73)+24*cos(u*PI))*k,28*(1-abs(v))*k))
   };
   const bands=[-1,-.91,-.52,-.05,.045,.56,.9,1];
   const colours=ring?[C.gold,C.celadon,C.mint,C.snow,C.moon,C.ink,C.gold]:
                        [C.mint,C.celadon,C.ink,C.gold,C.sea,C.celadon,C.gold];
   for(let k=0;k<7;k++){
    let last;
    for(let j=0;j<=16;j++){
     const u=j/16,id=petals.size,br=.36+.53*u+.13*sin(u*6.5+k*.61);
     petals.color(point(u,bands[k]),b,colours[k],br*(k%2?.67:.97));
     petals.color(point(u,bands[k+1]),b,colours[k],br*(k%2?1:.59));
     if(j)petals.link(last,id);
     last=id
    }
   }
   for(const s of [-1,1]){
    veins.stroke(b,u=>point(u,s*.94,4),u=>16*sin(PI*u),Z,21);
    const line=u=>point(u,s*(.27+.15*sin(PI*u)),4);
    (j%2===0?amber:flow).stroke(b,line,u=>12*sin(PI*u),Z,21)
   }
   sparks.glint(b,point(.914,.02,9),26+6*sin(a))
  }
 }
 for(let j=0;j<19;j++){
  const a=2.399*j,d=271+j%5*43,h=104+58*sin(j*4.28),delay=j*85%220;
  const b=r.bone('Fall'+j,r.root,O,{
   move:t=>polar(a+.64*S(t,delay,1194),d*ease((t-delay)/890),42+(h+74)*sin(PI*sat((t-delay)/947))),
   rot:t=>[94*ease(t/838),117*S(t,0,1112),153*S(t,189,966)],
   scale:t=>.04+fade(t,delay,delay+257,564+delay,1003+delay),step:72});
  blade.leaf(b,[[-20,0,0,.1],[-3,2,3,8],[13,5,8,6],[21,12,9,.1]],Z,j%2?C.mint:C.gold,C.dawn,8);
  flecks.star(b,O,19)
 }
 const show=t=>fade(t,46,175,587,1146);
 temper(r,petals,t=>.70*show(t),-1);
 temper(r,blade,t=>fade(t,144,339,917,1190));
 veins.light(r,'Nib',JADE,t=>.67*show(t));
 flow.light(r,'Nib',JADE,t=>.74*show(t));
 amber.light(r,'Nib',PEARL,t=>.78*show(t));
 sparks.light(r,'Aster',JADE,t=>show(t)*(.64+.26*sin(.013*t)));
 flecks.light(r,'Aster',YELLOW,t=>.82*fade(t,138,379,789,1175));
 crest(r,'Dew',427,52,22,937,'4adbc6',-.51,.19)
}
function escort(r,name){
 const idle=name==='LotusGuard',touch=name==='LotusContact';
 const T=r.duration,radius=touch?89:idle?117:302;
 const light=new Veil(),brush=new Veil(),body=new Mesh();
 for(let j=0;j<(idle?4:touch?3:5);j++){
  const a=idle?j*PI/2:(j-2)*.21-.54;
  const b=r.bone('Loft'+j,r.root,O,idle?
   {rot:(t,u)=>[0,0,360*u],move:(t,u)=>[0,0,11*sin(TAU*u+a)],step:67}:
   {rot:t=>[0,0,(touch?-71:173)*(ease(t/(.77*T))-.5)],scale:t=>.14+.94*fade(t,-34,128,T*.52,T*.92),step:38});
  const path=u=>polar(a+u*(touch?.74:idle?.98:2.15),radius*(.29+.45*sin(u*PI)+.16*u-.025*j),
            (touch?11:31)+(touch?56:idle?86:103)*u+23*sin(u*PI*2+j));
  const ctrl=Array.from({length:6},(_,i)=>[...path(i/5),.03+(idle||touch?5:8)*sin(i*PI/5)]);
  body.leaf(b,ctrl,[0,-.26,1],j%2?C.celadon:C.ink,C.gold,10);
  brush.stroke(b,path,u=>(idle?15:23)*sin(PI*u),[0,-.28,1],16);
  light.glint(b,path(.83),touch?19:26)
 }
 const glow=idle?()=>.68:t=>fade(t,3,min(76,.22*T),.34*T,.92*T);
 temper(r,body,glow);
 const hue=name==='LotusEmber'?EMBER:name==='LotusStorm'?CYAN:JADE;
 brush.light(r,'Nib',hue,glow);light.light(r,'Aster',PEARL,glow)
}
Object.assign(module.exports,{flower,escort});
