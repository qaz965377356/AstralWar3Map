/** H007 · a single damaging detonation with a five-flight spectral afterimage.
 * All trajectories share a world bearing, with staggered scrapes in wind. */
'use strict';
const {Mesh,effect,mats:C,PI,TAU,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,sqrt,smooth,S,bell,fade,spline,weight}=require('./mesh.cjs');
const {Veil,wind,sprites,ease}=require('./vellum.cjs');
const {rand}=require('./brush.cjs');
function dart(stem,quill,nib,stars,id,tip,direction,w,full){
 const d=unit(direction),side=unit(cross(d,Y)),up=unit(cross(side,d));
 const Q=(p,u=0,h=0)=>add(tip,mul(add(mul(d,p),add(mul(side,u),mul(up,h))),w));
 const P=(p,u,h,t)=>[...Q(p,u,h),t*w];
 for(const s of [-1,1]){
  const mid=Q(31,0,6*s),edge=Q(49,s*14,0);
  stem.sheet(id,[tip,mid,edge],s===1?C.mint:C.gold,[1,.36,.89]);
  stem.sheet(id,[tip,Q(29,0,-5*s),edge],C.ink,[.73,.24,.89]);
  stem.sheet(id,[mid,Q(39,0),edge],C.gold,[.69,.31,.91]);
 }
 stem.pipe(id,u=>Q(25+148*u),u=>w*(2.75-1.11*u),full?C.ink:C.steel,4,4);
 for(const s of [-1,1]){
  const b=[P(109,0,0,.3),P(148,s*9,0,5.6),P(171,s*6,0,3.4),P(194,s*13,0,.07)];
  quill.leaf(id,b,up,full?C.mint:C.gold,full?C.dawn:C.ink,full?11:5);
  if(full){
   const g=[P(99,0,0,.1),P(161,0,12*s,5),P(177,0,15*s,3),P(199,0,19*s,.01)];
   quill.leaf(id,g,side,C.ink,C.dawn,8);
   stem.leaf(id,[P(29,0,0,.1),P(48,17*s,0,4),P(64,23*s,0,3),P(89,19*s,0,.01)],up,C.gold,C.ink,7)
  }
 }
 nib.stroke(id,u=>Q(12+269*u),u=>w*(3+19*sin(PI*u)),up,14);
 nib.stroke(id,u=>Q(22+278*u),u=>w*(4+9*sin(PI*u)),side,14);
 stars.glint(id,Q(32),18*w)
}

function stars(){
 const r=effect('SC_Highwind',2020,[[-911,-702,-114],[566,693,1338]]);
 const stem=new Mesh(),quill=new Mesh(),main=new Mesh(),jewels=new Mesh(),
       nib=new Veil(),tail=new Veil(),flash=new Veil(),hits=new Veil(),updraft=new Veil(),windline=new Veil(),
       windlash=new Mesh(),pin=new Veil(),string=new Mesh(),slip=new Veil();
 const R=rand(93195);
 // An enormous sun-arrow remains embedded. Its hit, the fletching opening
 // and the string slipping back have different time scales.
 const origin=[-8,0,18],dir=unit([-.57,-.09,1]);
 const axis=r.bone('SunArrow',null,origin,{
  move:t=>mul(dir,168*(1-ease(t/69))-14*bell(t,92,21)+7*bell(t,166,34)-101*S(t,1190,1804)),
  rot:t=>[3*sin(t*.043)*Math.exp(-t*.005),8*(1-S(t,5,249)),11-21*S(t,118,1186)],
  scale:t=>.01+fade(t,-80,44,1038,1749),step:45,times:[44,69,90,135,245]});
 dart(main,jewels,nib,flash,axis,origin,dir,2.72,true);
 const o=add(origin,mul(dir,213));
 for(let s of [-1,1]){
  const b=r.bone('Recurve'+s,axis,o,{
   rot:t=>[s*(39-53*ease(t/419)+14*S(t,389,700)),s*13,s*(19-28*S(t,53,614))],
   move:t=>[7,0,27*bell(t,417,131)],scale:t=>.021+fade(t,35,312,934,1269),step:54});
  const p=(x,y,h,w)=>[o[0]+x,o[1]+s*y,o[2]+h,w];
  const rail=[p(0,0,0,7),p(-24,69,56,17),p(-56,112,75,11),p(-29,184,69,14),
              p(19,231,97,7),p(-41,306,163,.08)];
  main.leaf(b,rail,[-1,0,.72],C.ink,C.gold,23);
  updraft.stroke(b,u=>add(spline(rail,u).slice(0,3),[0,0,9]),u=>21*sin(PI*u),[-1,0,.72],28);
  for(let j=0;j<4;j++){
   const pos=spline(rail,.31+.128*j).slice(0,3);
   const Q=(x,y,z,w)=>[pos[0]+x,pos[1]+s*y,pos[2]+z,w];
   jewels.leaf(b,[Q(0,0,0,.8),Q(-21,38,56,13),Q(-38,53,68,7),Q(-60,99,107,.08)],
      [-1,0,.72],j%2?C.celadon:C.moon,C.gold,11);
   pin.glint(b,pos,33)
  }
  const tip=rail.at(-1).slice(0,3);
  const start=add(o,[-79,0,134]);
  string.pipe(b,u=>add(add(mul(start,1-u),mul(tip,u)),[0,0,-23*sin(PI*u)]),1.35,C.gold,12,3)
 }
 for(let i=0;i<5;i++){
  const t0=i*204+107,amount=7+2*(i%2);
  for(let n=0;n<amount;n++){
   const a=n*TAU/amount+i*.72+.15*(R()-.5),rd=(127+242*sqrt(R()))*(i===0?.81:1.);
   const impact=polar(a,rd,13+12*R());
   const align=unit([-.49-.15*R(),-.11+.22*R(),1]);
   const height=524+186*R(),land=t0+98*R(),flight=165+54*R(),size=.66+.55*R();
   const start=land-flight;
   const L=max(0,start);
   const v=r.bone('Star'+i+'_'+n,null,impact,{
    scale:t=>.004+fade(t,start-8,start+46,land+171+49*(i%2),land+491+74*i),
    move:t=>mul(align,height*(1-sat((t-start)/flight)**1.48)-9*bell(t,land+17,27)),
    rot:t=>[2*cos(a)*bell(t,land+33,37),6*sin(a)*bell(t,land+23,27),0],
    step:103,times:[L,L+27,land-49,land,land+21,land+67,land+167,land+416]});
   dart(stem,quill,tail,flash,v,impact,align,size,false);
   const tap=r.bone('Thud'+i+'_'+n,null,impact,{
    scale:t=>.006+.93*fade(t,land-9,land+47,land+71,land+171),
    step:146,times:[land-11,land+34,land+75,land+171]});
   hits.star(tap,impact,86,64);
   slip.stroke(tap,u=>add(impact,[-21+109*u,8*sin(PI*u),9+14*sin(u*PI)]),u=>24*sin(PI*u),Z,13);
   if(n%2){
    slip.stroke(tap,u=>add(impact,polar(a-1.1+.74*u,11+94*u,57*sin(PI*u))),u=>19*sin(PI*u),Z,12)
   }
  }
  sprites(r,'Aster',t0+61,558,11,O,['fffffc','a0e6ff','df9836'],{width:517,length:407,speed:201,gravity:307,sizes:[11,14,2]});
 }
 for(let i=0;i<7;i++){
  const a=TAU*i/7;
  const b=r.bone('High'+i,null,O,{
   rot:t=>[0,0,14+111*ease(t/1246)],scale:t=>.054+.94*fade(t,3,348,849,1636),step:71});
  const arc=u=>polar(a+1.05*u,150+211*u,9+172*u*u+39*sin(PI*u));
  windline.stroke(b,arc,u=>33*sin(PI*u),Z,21);
  windlash.leaf(b,Array.from({length:6},(_,j)=>[...arc(j/5),4.6*sin(j*PI/5)+.01]),Z,C.gold,C.ink,12)
 }
 const light=[[0,1],[919,1],[1208,.73],[1753,0]],A=[[0,1],[1486,1],[1774,0]];
 r.solid(stem,A);r.solid(quill,A);r.solid(main,A);r.solid(jewels,A);r.solid(string,[[0,0],[242,1],[925,1],[1177,0]]);
 r.veil(windlash,[[0,.1],[326,.92],[847,.71],[1246,0]]);
 nib.light(r,'Nib','63ffdc',light);
 tail.light(r,'Nib','ffe5a7',[[0,.86],[1031,.74],[1593,0]]);
 flash.light(r,'Aster','ffefba',light);
 hits.light(r,'Aster','ffca68',[[0,0],[87,1],[1223,1],[1360,0]]);
 updraft.light(r,'Nib','90ffe6',light);
 pin.light(r,'Aster','90e9ff',light);
 windline.light(r,'Nib','66f6de',[[0,.01],[215,.84],[787,.76],[1176,0]]);
 slip.light(r,'Nib','ffd178',light);
 sprites(r,'Vapour',49,681,16,[0,0,12],['ffffff','afe5d6','293754'],
     {blend:true,width:183,length:208,alpha:[71,131,0],gravity:220,speed:143,sizes:[12,69,94]});
 return r
}
module.exports={Highwind:stars};
