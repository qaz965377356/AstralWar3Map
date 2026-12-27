// Parasol counter. Hinges around the feet keep the upper silhouette free.
// W and its return share the number of gores with the physical parasol.
'use strict';
const {Mesh,mats:C,mix,fade,bell,sat,S,PI,TAU,cos,sin,abs,max,min,polar,O,X,Y,Z,add,sub,mul,unit,cross,weight}
  =require('../starcourt/mesh.cjs');
const {Veil,sprites,ease}=require('../starcourt/vellum.cjs');
const {amber,ice}=require('./flood.cjs');

function guard(r) {
  const canopy=new Mesh(), ribs=new Mesh(), silver=new Mesh();
  const gold=new Veil(), light=new Veil(), edge=new Veil(), beads=new Veil(), veil=new Veil();
  const alive=t=>fade(t,0,69,483,563);
  const yaw=t=>-31+41*ease(t/158)+.072*t+20*S(t,423,561);
  const spin=r.bone('Wind',null,O,{rot:t=>[0,0,yaw(t)],step:20});
  for(let i=0;i<16;i++){
    const a=i*PI/8,radial=polar(a,1,0),tangent=polar(a+PI/2,1,0);
    const seal=i%4===0;
    const late=i%4*6+(i%2)*7;
    const root=polar(a,130,4);
    // The raised rim turns in toward the player in the last 90 ms.
    const rise=t=>ease((t-late)/119)+.09*bell(t,145+late,34);
    const q=t=>.12+.88*rise(t)-.31*S(t,387,555);
    const pivot=r.bone("Hinge"+i,spin,root,{
      move:t=>polar(a,(q(t)-1)*94,6*sin(.026*t+a)+42*S(t,398,557)),
      scale:t=>[q(t),q(t),.12+.87*rise(t)-.51*S(t,424,553)],step:25});
    const surf=(u,v)=>{
      const ang=a+v*.186+.073*sin(PI*u);
      const reach=98+42*sin(u*2.22)-26*u**3;
      const height=(seal?128:i%2?67:91)*(.93-.31*abs(v));
      return polar(ang,reach-5*v*v,3+u*height);
    };
    const material=i%2?C.sea:C.celadon;
    for(let h=0;h<7;h++)for(let j=0;j<4;j++){
      const u=h/6, v=2*j/3-1, n=canopy.size;
      canopy.color(surf(u,v),pivot,material,.18+.42*u+.20*v*v+.12*cos(6*u));
      if(j&&h)canopy.quad(n-5,n-1,n,n-4)
    }
    const crest=u=>surf(1,2*u-1), spine=u=>surf(u,0);
    const taper=u=>.24+1.15*sin(PI*u)**.65;
    if(i%2===0){
      ribs.pipe(pivot,spine,taper,C.gold,8,4);
      gold.stroke(pivot,spine,taper,radial,12)
    }
    silver.pipe(pivot,crest,t=>.44+.77*sin(PI*t),C.mint,4,3);
    light.stroke(pivot,crest,t=>.8+4*sin(PI*t),radial,8);
    const p=spine(1),s=seal?1.56:1;
    ribs.gem(pivot,p,mul(radial,s*2.8),mul(tangent,s*3.9),[0,0,s*8.4],seal?C.dawn:C.mint);
    beads.glint(pivot,p,seal?22:10);
    if(!seal)veil.grid(pivot,(v,u)=>surf(u,v*2-1),5,5);
    if(seal) {
      for(const side of [-1,1]){
        const pt=u=>add(surf(.44+.52*u,side*.76*sin(PI*u)),mul(radial,3));
        gold.stroke(pivot,pt,u=>.1+2.24*sin(PI*u),radial,13)
      }
    }
  }
  // Paired descending clock arcs disappear toward the two remaining jewels.
  for(let i=0;i<2;i++){
    const joints=Array.from({length:13},(_,idx)=>{
      const u=idx/12;
      const scale=t=>.006+fade(t,0,73,39+u*441,128+u*435);
      const p=polar(i*PI+PI*u,158,8);
      return r.bone("Clock"+i+"_"+idx,spin,p,{scale,step:36})
    });
    const f=u=>polar(i*PI+u*PI*.965,158,9);
    const b=u=>weight(joints,u);
    // Use a single stroke per fragment so a collapsed arc has zero area.
    for(let k=0;k<12;k++){
      const part=u=>f((k+.92*u)/12);
      edge.stroke(joints[k],part,u=>.67+1.86*sin(PI*u),Z,5);
      gold.stroke(joints[k],part,u=>1.4+6*sin(PI*u),Z,5)
    }
    const p=f(.996);
    ribs.gem(b(1),p,[4,0,0],[0,9,0],[0,0,4],C.dawn);
    beads.glint(b(1),p,18)
  }
  r.veil(canopy,t=>.37*alive(t),{priority:0});
  r.veil(ribs,alive,{priority:1});
  r.veil(silver,alive,{priority:1});
  veil.light(r,"Foam","1badaa",t=>alive(t)*.65);
  edge.light(r,"Nib","ffffdd",alive);
  light.light(r,"Arc","60e5e0",alive);
  gold.light(r,"Nib","ffdc87",alive);
  beads.light(r,"Aster","fff8b0",alive);
  sprites(r,"Aster",53,455,17,[0,0,59],ice,{width:192,length:174,speed:132,sizes:[4,7,1]});
}

function turn(r,name) {
  const parry=name==='Reversal',duration=r.duration;
  const body=new Mesh(), wire=new Mesh(), lacquer=new Mesh(), pearls=new Mesh();
  const flume=new Veil(), arc=new Veil(), line=new Veil(), amberline=new Veil();
  const halo=new Veil(), fleck=new Veil(), rush=new Veil(), bloom=new Veil();
  const life=t=>fade(t,0,47,279,644), front=t=>fade(t,0,48,154,436);
  const after=t=>fade(t,19,117,338,duration-18);
  const open=t=>ease(t/(parry?205:246));
  const glow=t=>fade(t,0,30,82,249);
  const rimColor=parry?C.dawn:C.moon;
  // The force opens at waist height, inverting the guard into a splayed fan.
  const base=r.bone('Wheel',null,O,{
    rot:t=>[0,0,-24+48*open(t)+68*S(t,142,711)],
    scale:t=>[.24+.76*open(t),.24+.76*open(t),.31+.71*open(t)],
    move:t=>[0,0,72*(1-open(t))],step:19});
  for(let i=0;i<16;i++){
    const a=i*TAU/16,p=polar(a,127,50),drift=19*i%52, long=i%2===0;
    const b=r.bone('Unfold'+i,base,p,{
      move:t=>polar(a,(long?36:68)*S(t,106+drift,372+drift),-22*S(t,95,319)+(long?26:14)*bell(t,131+drift,65)),
      scale:t=>{const x=.006+fade(t,drift,39+drift,122+drift,long?406:267);return [x,x,.93*x]},step:22});
    const leaf=(u,v)=>{
      const amp=(long?1:.41)*(.80+.20*sin(i*16));
      const bow=sin(PI*u)**.78;
      const z=56-47*u+71*amp*bow*(.63-.46*abs(v))+18*sin(PI*u*1.7+i*.74)*bow;
      const angle=a+.159*v*(.05+.95*bow)*amp+(long?.28:.14)*u**1.28;
      return polar(angle,83+(long?171:125)*u-v*v*bow*17,z);
    };
    const color=parry?(i%2?C.red:C.gold):(i%2?C.sea:C.celadon);
    for(let k=0;k<=8;k++){
      for(let j=0;j<=4;j++){
        const n=lacquer.size,u=k/8,v=(j-2)/2;
        lacquer.color(leaf(u,v),b,color,.15+.33*u+.25*abs(v)+.15*sin(PI*u));
        if(k&&j)lacquer.quad(n-6,n-1,n,n-5)
      }
    }
    const mid=u=>leaf(u,0);
    const taper=u=>.19+(long?2.16:1.12)*sin(PI*u)**.57;
    wire.pipe(b,mid,taper,rimColor,10,3);
    line.stroke(b,mid,taper,Z,16);
    if(long){
      for(const side of [-1,1]) {
        const fin=u=>add(leaf(u,.85*side),[0,0,2]);
        amberline.stroke(b,fin,u=>1.73*sin(PI*u)**.69,Z,15);
        for(let k=0;k<2;k++){
          const start=.38+.15*k;
          const hook=u=>add(leaf(start+.23*u,.86*side*(1-u**1.46)),[0,0,2]);
          line.stroke(b,hook,u=>1.46*sin(u*PI),Z,5)
        }
        const spray=u=>add(fin(.59+.31*u),polar(a+side*.48,19*u,26*u+8*sin(PI*u)));
        line.stroke(b,spray,u=>.08+1.41*sin(PI*u),Z,7);
        fleck.glint(b,spray(.82),6)
      }
    }
    flume.grid(b,(u,v)=>leaf(u,2*v-1),10,2);
    const point=mid(.98);
    fleck.glint(b,point,i%4?9:21);
    wire.gem(b,point,[4,0,0],[0,5,0],[0,0,9],rimColor)
  }
  // Two long lifted cutting waves. The trailing end escapes in smaller
  // tufts above the sheets. The front skims the actual 294-unit rim.
  for(let j=0;j<2;j++){
    const origin=j*PI-.73;
    const coil=r.bone("Sail"+j,null,O,{
      rot:t=>[0,0,16+185*ease(t/546)+24*t/735],
      scale:t=>{const s=.34+.66*open(t)-.04*S(t,290,602);return [s,s,.25+.87*open(t)-.98*S(t,300,656)]},
      move:t=>[0,0,12+57*(1-open(t))],step:18});
    const surf=(u,v)=>{
      const a=origin+u*3.23-.48*(1-u)*v;
      const f=sin(PI*u)**.84;
      const reach=116+169*ease(u)-v*f*(29+14*cos(u*11));
      const lift=(parry?112:95)*f*(.62+.38*sin(5*u+.4));
      return polar(a,reach,6+lift*(.21+.86*v)+8*v*sin(9*PI*u+.41))
    };
    const lip=u=>surf(u,.88),low=u=>surf(u,.16);
    for(let k=0;k<4;k++){
      const f=u=>add(surf(u,.27+k*.23),polar(origin+3.23*u,(k+1)*8*cos(PI*u),18*sin(7*u+4*k)+24*u));
      line.stroke(coil,f,u=>.16+2*sin(PI*u)**.51,Z,35);
      if(k===3)arc.stroke(coil,f,u=>12*sin(PI*u)**.4,[0,1,.63],42)
    }
    const shade=parry&&j===0?C.gold:C.celadon;
    for(let i=0;i<=39;i++)for(let k=0;k<=3;k++){
      const n=body.size,u=i/39,v=k/3;
      body.color(surf(u,v),coil,shade,.19+.56*v+.12*cos(19*u+v));
      if(i&&k)body.quad(n-5,n-1,n,n-4)
    }
    wire.pipe(coil,lip,u=>.24+(parry?3.11:2.36)*sin(PI*u)**.44,rimColor,33,4);
    flume.grid(coil,surf,39,4);
    line.stroke(coil,lip,u=>.56+5.2*sin(PI*u)**.54,Z,44);
    arc.stroke(coil,low,u=>3.12*sin(PI*u)**.44,Z,43);
    arc.stroke(coil,lip,u=>18*sin(PI*u),Z,43);
    for(let k=0;k<9;k++){
      const start=.08+k*.088;
      const crest=u=>add(lip(start+u*.119),
        polar(origin+2.93*start,15*u+12*sin(u*PI),31*u+26*sin(u*PI)-28*u*u));
      line.stroke(coil,crest,u=>.11+1.55*sin(u*PI),Z,11);
      const end=crest(.62);
      pearls.gem(coil,end,[2,0,0],[0,2,0],[0,0,4],k%3?C.snow:C.mint);
      fleck.glint(coil,end,k%4?7:15)
    }
  }

  // Ground contact and short elastic rebound. No standing column on W.
  const pulse=r.bone("Parry",null,O,{
    scale:t=>{const f=.13+.87*ease(t/(parry?166:219));return [f,f,f]},step:18});
  for(let i=0;i<16;i++){
    const a=TAU*i/16;
    const rail=u=>polar(a+u*(PI/8-.012),292,11+sin(u*PI)*3);
    amberline.stroke(pulse,rail,u=>.78+3.11*sin(PI*u)**.59,Z,11);
    if(parry){
      const p=polar(a,290,11);
      pearls.gem(pulse,p,polar(a,6,0),polar(a+PI/2,2,0),[0,0,3],C.dawn);
      fleck.glint(pulse,p,i%4?9:17)
    }
  }
  const flash=r.bone("Flash",null,O,{move:t=>[0,0,83-46*open(t)],
    scale:t=>.24+.78*ease(t/97)+.13*S(t,105,202),step:19});
  if(parry) {
    for(let i=0;i<23;i++){
      const a=TAU*i/23-.09*cos(7*i);
      const len=114+116*(.5+.5*sin(i*43));
      const ray=u=>polar(a+.09*u,32+u*len,u*u*(14+61*cos(i*19)));
      rush.stroke(flash,ray,u=>.23+4.3*(1-u)**1.06,polar(a+1.57,.71,.71),6);
      if(!(i%4))halo.glint(flash,ray(.94),12)
    }
    bloom.glint(flash,O,111)
  }
  // The tips flick loose and fall independently of the disc.
  for(let i=0;i<12;i++) {
    const a=TAU*i/12+sin(i*31)*.13;
    const dt=(i*13)%103, travel=182+81*sin(i*5.63), h=76+43*cos(8*i);
    const spark=r.bone("Pearl"+i,null,O,{
      move:t=>{const u=sat((t-dt)/(546+dt));return polar(a+.74*u,57+u*travel,5+u*(1-u)*4*h+56*(1-u))},
      rot:t=>[0,-20+t*.49,t*.1],scale:t=>.01+fade(t,dt,71+dt,437+dt,613+dt),step:33});
    for(let k=0;k<3;k++){
      const p=polar(k*2.34,10*k,17*k*cos(i+k));
      pearls.gem(spark,p,[3.2-.5*k,0,0],[0,2.4,0],[0,0,6.36],k%2?C.moon:rimColor);
      fleck.glint(spark,p,11-k*2)
    }
    if(parry)sprites(r,'Aster',76+dt,421,3,polar(a,132,83),amber,
      {width:28,length:37,speed:142,variation:.48,gravity:584,sizes:[5,8,1]})
  }
  r.veil(lacquer,t=>front(t)*(parry?.42:.32),{priority:0});
  r.veil(body,t=>life(t)*.69,{priority:0});
  r.veil(wire,life,{priority:1});
  r.veil(pearls,after,{priority:2});
  flume.light(r,'Foam',parry?'ffad45':'43e6eb',t=>life(t)*.57);
  arc.light(r,'Arc',parry?'ffa549':'31c9dd',life);
  line.light(r,'Nib',parry?'ffedaa':'8cffff',life);
  amberline.light(r,'Nib',parry?'ffe282':'82f0fe',t=>fade(t,0,54,265,558));
  halo.light(r,'Aster','fff0bb',glow);
  fleck.light(r,'Aster',parry?'ffe7a2':'adffff',after);
  rush.light(r,'Nib','fffbb8',glow);
  bloom.light(r,'Aster','ffe484',glow);
  sprites(r,'Aster',56,567,19,[0,0,94],parry?amber:ice,{speed:195,width:133,length:120,gravity:642,sizes:[3,12,1]})
}
module.exports={guard,turn};
