/** Dragonknight. The flight stops without a flash. The Lua damage event
 * spawns the break, so an interrupted cast never produces a false hit. */
'use strict';
const {Mesh,effect,mats:C,PI,TAU,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,smooth,S,bell,fade,spline,weight}=require('./mesh.cjs');
const {Veil,wind,sprites,ease}=require('./vellum.cjs');
const fire='ff5621',sun='ffb33b',core='ffe993';
function shell(mesh,h,center,radius,a,c=C.ash,edge=C.flame){
 const p=(f,x,y,z)=>add(center,polar(a+f,radius*x,z*radius));
 const l=p(-.48,.54,0,.47),v=p(-.34,.99,0,.11),u=p(.31,1.02,0,.14),q=p(.38,.62,0,.55);
 const x=p(-.25,.77,0,-.54),y=p(.28,.81,0,-.52),z=p(.01,1.14,0,.36);
 const tip=p(.07,.50,0,-.84),top=p(.05,.55,0,.85);
 mesh.sheet(h,[l,v,z],c,[.71,.12,.28]);
 mesh.sheet(h,[z,v,x,y,u],c,[.35,.12,.26,.44,.18]);
 mesh.sheet(h,[z,u,q],c,[.44,.18,.68]);
 mesh.sheet(h,[z,q,top,l],c,[.46,.32,.24,.67]);
 mesh.sheet(h,[x,y,tip],c,[.23,.39,.15]);
 mesh.sheet(h,[tip,p(-.33,.61,0,-.61),v,l],edge,[.52,.91,.56,.33]);
 mesh.sheet(h,[q,u,p(.36,.90,0,-.31),tip],edge,[.09,.6,.88,.24]);
 mesh.sheet(h,[x,p(-.12,.93,0,-.31),p(.03,.92,0,-.27)],edge,[.82,.7,.49])
}
// Irregular shell plates expose slits of the incandescent core. Flame vanes
// lean along the trajectory and trail behind the socket in three groups.
function molten(){
 const r=effect('SC_Molten',500,[[-345,-210,-63],[161,211,768]]);
 const stone=new Mesh(),flame=new Mesh(),rim=new Mesh(),aurora=new Mesh(),sparks=new Mesh();
 r.events=[34,99,200,344,429,481,497];
 const base=[0,0,45];
 const h=r.bone('Freefall',null,base,{
  move:(t,u)=>[-117*(1-u*u),23*sin(u*PI),361*(1-.36*u-.64*u*u)],
  scale:(t,u)=>.55+.42*S(t,0,227)+.095*u,step:23});
 const rock=r.bone('Mantle',h,base,{
  rot:(t,u)=>[106*u-41,140*u,112*u+11*sin(u*PI)],step:28});
 stone.globe(rock,base,[47,48,45],C.flame,14,8);
 for(let i=0;i<8;i++){
  const a=i*TAU/8,p=add(base,polar(a,39,0)),s=i%2===0?1:-1;
  const j=r.bone('Plate'+i,rock,p,{
   move:(t,u)=>polar(a,3+4*sin(u*TAU*1.6+a)+7*S(t,396,498),4*s*sin(u*PI+i)),
   rot:(t,u)=>[s*6*sin(i+u*9),3*cos(u*8+i),s*9*S(t,336,493)],step:47});
  shell(stone,j,base,55+5*cos(3*a),a,i%3===0?C.onyx:C.ash);
  const chip=add(base,polar(a,51,17));
  stone.gem(j,chip,polar(a,11,0),polar(a+PI/2,7,0),[0,0,15],C.flame);
  rim.star(j,add(chip,polar(a,7,3)),15);
  const p0=add(base,polar(a,28,16));
  const leaf=r.bone('Tail'+i,h,p0,{
   rot:(t,u)=>[8*sin(13*u+i),-9*cos(i+u*13),8*sin(u*12-i)],
   scale:(t,u)=>[1,1,.74+.16*sin(u*11+i)+.36*u],step:37});
  const z=135+(i%3)*38;
  const path=[ [...p0,8], [...polar(a,53,96),21],
   [-35+48*cos(a+.36),44*sin(a+.36),z,16],
   [-61+39*cos(a-.14),34*sin(a-.14),z+42,6],
   [-92+26*cos(a),23*sin(a),z+73,.1] ];
  const axis=polar(a,1,.19);
  flame.leaf(leaf,path,axis,i%3===0?C.gold:C.red,C.flame,9);
  const f=u=>spline(path,u).slice(0,3);
  aurora.band(leaf,f,u=>20*(1-u)**.6,axis,'blade',16);
  if(i%2===0)sparks.band(leaf,u=>add(f(u),polar(a,17,0)),u=>5*sin(u*PI),axis,'line',16)
 }
 for(let i=0;i<3;i++){
  const a=TAU*i/3,axis=polar(a,1,0);
  aurora.disc(h,base,118,112,'dot',axis,Z)
 }
 aurora.disc(h,base,102,99,'dot');
 const show=[[0,.05],[49,.91],[100,1],[498,1],[500,0]];
 const contrail=new Veil();
 for(let k=0;k<5;k++){
  const a=k*TAU/5,axis=polar(a,1,.08);
  contrail.stroke(h,u=>add(base,add(polar(a+.75*u,48*(1-.87*u),194*u),[-51*u,21*u*u,0])),u=>32*sin(PI*u)**.74,axis,16)
 }
 sprites(r,'Vapour',81,376,7,[0,0,114],['ffad71','ab4031','442934'],
  {parent:h,blend:true,width:64,length:61,gravity:-210,speed:121,alpha:[93,151,0],sizes:[19,41,70]});
 r.solid(stone,show);r.veil(flame,show);
 r.glow(aurora,fire,t=>fade(t,0,63,431,500)*(.76+.15*sin(t*.034)));
 r.glow(rim,core,show);r.glow(sparks,sun,show);
 contrail.light(r,'Nib','ff8c28',show);
 r.burst(76,9,343,[0,0,96],['ffd84b','f64a12','5a101d'],{tile:6,width:81,length:83,parent:h,speed:187,gravity:-77,sizes:[8,14,1]});
 return r
}
function shatter(large){
 const d=large?812:592,r=effect(large?'SC_Caldera':'SC_Spall',d,large?411:276,large?383:242);
 const body=new Mesh(),jet=new Mesh(),land=new Mesh(),arc=new Mesh(),sunlight=new Mesh(),bits=new Mesh(),blast=new Mesh();
 const k=large?1:.73,n=large?10:7;
 r.events=[18,53,112,189,303,d-90];
 const root=r.bone('Rupture',null,O,{scale:()=>k,step:210});
 const eye=r.bone('Heart',root,[0,0,17],{
  scale:t=>.67+.46*bell(t,46,38)-.61*S(t,52,212),step:26});
 body.globe(eye,[0,0,26],[72,72,43],C.flame,12,5);
 for(let j=0;j<3;j++){
  blast.disc(eye,[0,0,37],186,143,'dot',j===0?X:j===1?Y:X,j<2?Z:Y);
  sunlight.star(eye,polar(TAU*j/3,43,40),42)
 }
 for(let i=0;i<n;i++){
  const a=TAU*i/n+.24*sin(i*4),p=polar(a,47,28),q=i%3,delay=(i%4)*11;
  const end=d-71-delay;
  const collapse=t=>S(t,delay,201+delay),step=t=>sat((t-delay)/end);
  const b=r.bone('Crust'+i,root,p,{
   move:t=>{
    const u=step(t),h=(70+q*37)*(large?1:.78);
    return polar(a,(95+q*38)*(1-(1-u)**2),4*h*u*(1-u)-39*u)
   },
   rot:t=>[(i%2?1:-1)*(15+135*step(t)),72*sin(i+step(t)*2),192*step(t)],
   scale:t=>.7+.27*bell(t,73+delay,48)-.67*S(t,end*.39+delay,end+delay),step:39});
  shell(body,b,p,30+q*8,a,C.onyx);
  const spike=add(p,polar(a,.6,20));
  body.gem(b,p,polar(a,24,0),polar(a+PI/2,16,0),[0,0,28],C.ash);
  body.gem(b,spike,polar(a,14,0),polar(a+PI/2,12,0),[0,0,18],C.flame);
  bits.star(b,spike,29);
  const t=r.bone('Tongue'+i,root,polar(a,46,3),{
   rot:t=>[8*cos(i+t*.021),7*sin(i*5+t*.018),24*collapse(t)-12],
   move:t=>polar(a,38*S(t,0,185),27*S(t,delay,271)),
   scale:t=>[.5+.49*S(t,0,99),.5+.49*S(t,0,99),.14+1.06*S(t,delay,125+delay)-1.17*S(t,97+delay,.64*d+delay)],step:35});
  const f=(u,l,z)=>polar(a+u,l,z);
  const peak=(large?147:109)+q*30;
  const tongue=[[...f(0,26,13),1],[...f(-.1,49,45),36],[...f(.13,76,peak*.5),25],[...f(.32,143,peak*.83),11],[...f(.29,171,peak),.1]];
  const e=polar(a,1,.24);
  jet.leaf(t,tongue,e,q===1?C.ash:C.red,C.flame,8);
  arc.band(t,u=>spline(tongue,u).slice(0,3),u=>32*sin(PI*u)**.42,e,'satin',12);
  sunlight.band(t,u=>add(spline(tongue,u).slice(0,3),mul(e,13)),u=>10*sin(PI*u),e,'blade',12);
  const p0=r.bone('Fault'+i,root,[0,0,6],{scale:t=>[.46+.54*S(t,5,127+delay),.46+.54*S(t,5,127+delay),1],step:58});
  const crack=u=>f(.09*sin(15*u+i),39+(177+q*25)*u,7+sin(PI*u)*9);
  land.band(p0,crack,u=>17*(1-u)**.65,Z,C.ash,9,(u,l)=>l===1?.93:.22);
  arc.band(p0,crack,u=>17*(1-u)**.62,Z,'blade',9);
  if(q>0)bits.star(p0,crack(.56),23)
 }
 if(large)for(let s of [-1,1]){
  const b=r.bone('Hook'+s,root,O,{rot:t=>[s*15,17,s*72*S(t,8,472)],scale:t=>.41+.77*S(t,1,254),step:37});
  const edge=u=>polar((s===1?0:PI)+u*2.3,136+93*u,44+83*u);
  arc.band(b,edge,u=>26*sin(PI*u),Z,'satin',24);
  sunlight.band(b,edge,u=>7*sin(PI*u),Z,'blade',24)
 }
 const ground=t=>(1-S(t,d*.33,d*.91))*.84;
 const mist=new Veil(),strike=new Veil();
 const roll=r.bone('Air',root,O,{
  scale:t=>{let u=.12+ease(t/(.74*d));return [u,u,.06+.89*fade(t,2,102,d*.32,d*.71)]},
  rot:t=>[0,0,-45+83*S(t,0,.81*d)],step:34});
 wind(mist,roll,large?232:186,77,large?91:68);
 for(let j=0;j<10;j++){
  const a=2.39996*j;
  strike.stroke(roll,u=>polar(a+.23*u,29+(149+41*sin(j*3.76))*u,8+(84+72*cos(j*7.33))*u*u),u=>27*sin(PI*u),Z,17)
 }
 sprites(r,'Vapour',36,d-104,large?22:11,[0,0,18],['ffe2bd','9d574b','3d2834'],
  {width:137,length:142,blend:true,alpha:[139,186,0],sizes:[15,54,91],speed:258,gravity:482});
 sprites(r,'Aster',91,d-161,large?17:8,[0,0,35],['fff9da','ffa936','e55119'],
  {speed:198,width:213,length:97,gravity:226,sizes:[4,10,1]});
 r.veil(land,ground);
 r.veil(jet,t=>(.66+.25*S(t,4,51))*(1-S(t,d*.22,d*.61)));
 r.veil(body,t=>.98*(1-S(t,d*.52,d*.95)),{shade:49});
 r.glow(blast,fire,[[0,.44],[42,.65],[159,.19],[265,0]]);
 r.glow(arc,'ff6115',t=>.87*(1-S(t,d*.19,d*.67)));
 r.glow(sunlight,core,t=>.91*(1-S(t,69,d*.45)));
 r.glow(bits,sun,ground);
 mist.light(r,'Foam',fire,t=>.7*fade(t,1,83,.34*d,.77*d));
 strike.light(r,'Nib',core,t=>.76*fade(t,1,27,116,.48*d));
 r.burst(27,large?21:11,d-116,[0,0,54],['fff0a4','ff741f','a22429'],{tile:6,sizes:[7,14,1],width:78,length:78,speed:large?371:282,latitude:76,gravity:692});
 return r
}

function field(){
 const r=effect('SC_CinderField',1250,469,131,true);
 const floor=new Mesh(),lips=new Mesh(),hot=new Mesh(),chips=new Mesh();
 const b=r.bone('Faults');
 for(let i=0;i<6;i++){
  const a=i*PI/3;
  const f=(t,v,z)=>polar(a+t,v,z);
  // Each broken section marks one sixth. The outer rim stays at radius 440.
  const rim=u=>f((u-.5)*.95,431,11+4*sin(PI*u));
  floor.band(b,rim,8.1,Z,C.onyx,16,(u,k)=>k<0?.15:.69);
  lips.band(b,u=>add(rim(u),[0,0,2.9]),u=>9*sin(PI*u)**.32,Z,'line',16);
  hot.band(b,u=>f(-.24+.48*u,433,15+4*sin(PI*u)),u=>4*sin(PI*u),Z,'blade',10);
  const pivot=f(0,393,15);
  const h=r.bone('Rock'+i,b,pivot,{rot:(t,u)=>[7*cos(u*TAU+i),12*sin(u*TAU+i),3*sin(u*TAU+i)],
   move:(t,u)=>[0,0,12+11*sin(u*TAU*2-.94*i)],step:89});
  chips.gem(h,pivot,polar(a,39,0),polar(a+PI/2,17,0),[0,0,46],C.ash);
  const bead=add(pivot,[0,0,29]);
  chips.gem(h,bead,polar(a,19,0),polar(a+PI/2,11,0),[0,0,26],C.flame);
  hot.star(h,bead,25);
  // Branches taper away from six glowing seams. Keep the central third open.
  const phase=i*1.81,sg=i%2?1:-1;
  const p=(t,u)=>f(sg*t,u,11+3*sin(u*.048+phase));
  const split=(points,w,weight)=>{
   const d=points.length-1;
   const curve=u=>{
    const j=min(d-1,Math.floor(u*d)),t=u*d-j;
    return add(mul(points[j],1-t),mul(points[j+1],t))
   };
   const width=u=>w*(1-u)**.72*(.93+.31*cos(9*u+phase));
   floor.band(b,curve,width,Z,C.ash,d,(u,l)=>l>0?.48:.04);
   lips.band(b,u=>add(curve(u),[0,0,1.5]),u=>.68*width(u),Z,'line',d);
   if(weight)hot.band(b,u=>add(curve(u),[0,0,1.9]),u=>.4*width(u),Z,'line',d)
  };
  const bend=.071*cos(phase),tail=118+51*sin(phase*.79);
  const c=[p(0,392),p(-.043,352),p(-.011,331),p(bend+.07,309),p(.036,262),p(.13,241),
    p(.086,203),p(.12+bend,183),p(.031,tail)];
  split(c,14,true);
  split([c[2],p(-.09,308),p(-.14,275),p(-.22,267),p(-.32,218+23*cos(phase))],8,false);
  split([c[4],p(.17,278),p(.28,270),p(.38,240+40*cos(phase))],6,false);
  split([c[1],p(.08,374),p(.16,356),p(.235,376)],5,false);
  if(i%2)split([c[6],p(.18,168),p(.12,135),p(.29,93)],4.8,false);

 }
 const ash=new Veil();
 for(let j=0;j<6;j++)ash.star(b,polar(j*PI/3,240,9),152);
 ash.stain(r,'Scorch','f28454',[[0,.46],[460,.74],[1231,.48],[1250,.46]]);
 r.veil(floor,.82);r.veil(chips,.87);
 r.glow(lips,'ff8323',(t,u)=>.74+.17*cos(u*5*TAU));
 r.glow(hot,'ffd275',(t,u)=>.64+.25*sin(u*TAU*5));
 return r
}
module.exports={Molten:molten,Spall:()=>shatter(false),Caldera:()=>shatter(true),CinderField:field};
