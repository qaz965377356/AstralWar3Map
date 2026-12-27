/** Secondary shapes for named attacks. All compiled into the host MDX.
 * Hit frames, pivots, fast native emitter events and their lifetimes survive
 * re-export. Accents are tailored to the actual swing, range and attack type.
 */
'use strict';
const {Mesh,mats:C,PI,TAU,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,smooth,S,bell,fade,spline,weight,hypot}=require('./mesh.cjs');
const {Veil,wind,ease}=require('./vellum.cjs');
const coal='ff6221',ember='ffab35',ivory='fff7cb',gold='ffd774',sun='ffba69',blood='ee224b',
      azure='55beff',mint='89ffef',ice='cffdff',violet='957dff',pink='fc80d0',lilac='d7b1ff';
const point=(a,x,y,z)=>add(polar(a,x,z),polar(a+PI/2,y,0));
const shape=(ctrl,u)=>spline(ctrl,u).slice(0,3);
function temper(r,m,range,priority=0){
 if(!m.size)return;
 r.layer(m,{fm:2,alpha:range,shade:49,priority})
}
function crest(r,name,reach,h,at,span,tint,spin=.36,rough=.26){
 const b=r.bone(name,r.root,O,{
  scale:t=>{const k=fade(t,at-1,at+span*.31,at+span*.48,at+span*.9);
   const x=.065+.95*ease((t-at)/(.85*span));return [x,x,.08+k]},
  rot:t=>[0,0,-17+38*S(t,at,at+span*.93)],step:Math.max(23,span/14),times:[at,at+76]});
 const m=new Veil();
 wind(m,b,reach*.88,reach*rough,h,0,TAU,spin,.33,94);
 m.light(r,'Foam',tint,t=>.69*fade(t,at,at+span*.126,at+span*.41,at+span*.94))
}
function breaker(r,name){
 const large=name==='SkyRuin',slam=name==='Earthfall';
 const R=large?378:slam?300:325,T=r.duration;
 const flame=new Veil(),after=new Veil(),feather=new Mesh(),glint=new Veil(),flake=new Mesh();
 if(large){
  // SkyRuin's sword is oriented toward -Y at cast. The two strokes of
  // the phoenix start under its crossguard and unfurl toward local ±Y.
  for(const s of [-1,1]){
   const side=s<0?'Sun':'Moon';
   for(let j=0;j<8;j++){
    const lag=33+j*28+13*(s+1),k=j/7;
    const pin=[-37,s*(38+8*j),193-7*j];
    const b=r.bone('Flight'+side+j,r.root,pin,{
     scale:t=>.004+fade(t,lag,lag+232,604+j*34,1259+j*34),
     rot:t=>[s*(51-93*S(t,lag,lag+275)+41*S(t,lag+274,lag+592)-24*S(t,706,1450)),6*sin(t*.006+j*.4),
              s*(3-22*S(t,lag,lag+356)+14*S(t,lag+388,1113))],
     move:t=>[-53*S(t,438,1257),s*51*S(t,607,1398),102*S(t,473,1318)],
     step:64,times:[lag+84,lag+202]});
    const len=280+68*cos(k*2.23),p=(x,y,h,w)=>[x,s*y,h,w];
    const plume=[p(-35,27+5*j,219-7*j,.2),p(-64,134,212-16*j,13),p(-38+9*j,251,284-23*j,13),
     p(-48+16*j,len+32,375-32*j,7.3),p(-21+19*j,len+69,456-38*j,.08)];
    const axis=[1.,0,.53];
    feather.leaf(b,plume,axis,j%3===0?C.ink:C.ruby,j%3===0?C.flame:C.red,16);
    const stroke=(u,o)=>add(shape(plume,u),[9,0,o*sin(PI*u)]);
    flame.stroke(b,u=>stroke(u,3),u=>(4+30*u)*sin(u*PI)**.73,axis,25);
    after.stroke(b,u=>stroke(u,-9),u=>(16+31*u)*sin(u*PI)**.76,axis,21);
    glint.glint(b,stroke(.71,9),24+10*cos(j*6.2))
   }
  }
  temper(r,feather,t=>.96*fade(t,39,270,874,1548));
  crest(r,'Heat',R,101,8,870,coal,.53,.26);
 }else if(slam){
  // Basalt splits on the first hit. It goes out and up, never inward:
  // Grasp owns the pull and is not present on all casts.
  for(let j=0;j<15;j++){
   const a=j*2.39996,k=(.5+.5*sin(j*123.2)),h=64+115*k,lag=13*(j%5);
   const base=polar(a,113,15),b=r.bone('Basalt'+j,r.root,base,{
    scale:t=>.021+fade(t,lag,114+lag,344+lag,744+lag),
    rot:t=>[36*sin(a)*S(t,0,468),37*cos(a)*S(t,0,610),-42*S(t,0,557)],
    move:t=>polar(a,118*ease(t/571),h*sin(PI*sat((t-lag)/658))),step:52});
   const p=(x,y,z)=>add(base,point(a,x,y,z));
   const flex=[p(-24,-11,-3),p(36,-5,5),p(21,16,-4),p(-15,11,-8)];
   const top=p(4,-3,27);
   for(let k=0;k<4;k++)flake.sheet(b,[flex[k],flex[(k+1)%4],top],k===0?C.ash:C.onyx,[.17,.38,.27+.21*(k%2)]);
   glint.glint(b,p(-19,-6,4),23);
   flame.stroke(b,u=>p(34-139*u,3*sin(u*PI),4-69*u),u=>14*sin(PI*u),Z,15)
  }
  temper(r,flake,t=>fade(t,13,112,447,764));
  crest(r,'Skirt',R,58,25,652,'ed9569',-.42,.3);
 }else{
  // A wave of heat peels off the swung edge, with two projected tips.
  for(let i=0;i<5;i++){
   const a=i*.19,j=r.bone('Hone'+i,r.root,O,{
    rot:t=>[0,3*i,33-127*ease(t/399)-47*S(t,388,749)],
    scale:t=>.51+.53*S(t,0,160),step:36});
   const path=u=>polar(a-1.8+u*(2.83-.19*i), (221+14*i)*(.73+.35*u),47+73*sin(PI*u)+7*i);
   (i%2?after:flame).stroke(j,path,u=>(23+7*i)*sin(u*PI)**.71,[0,.18,1],32);
   glint.glint(j,path(.14+i*.03),62-5*i)
  }
 }
 const peak=t=>fade(t,1,large?163:75,.31*T,.81*T);
 flame.light(r,'Nib',large?'ffb051':ember,t=>(large?.48:1)*peak(t));
 after.light(r,'Nib',large?coal:'ff3727',t=>(large?.39:.84)*peak(t));
 glint.light(r,'Aster',gold,t=>peak(t)*(.67+.29*sin(t*.021)))
}

module.exports={breaker,crest,temper};

// Retain the recognizable kite shield on the entire starting kit.
function aegis(r,name){
 const {kit,plate,mount}=require('./wardens.cjs');
 const shield=kit(),light=new Veil(),debris=new Mesh();
 const bash=name==='SunCrash',shatter=name==='SunShatter',T=r.duration;
 const count=bash?1:shatter?6:3;
 for(let j=0;j<count;j++){
  const a=TAU*j/count+(bash?PI/2:shatter?.31:.07);
  const center=polar(a,bash?1:shatter?76:77,bash?6:13);
  const size=bash?.73:shatter?.33:.43;
  const local=(x,y,z)=>add(center,point(a,y*size+.26*z*size,-x*size,z*size));
  const delay=shatter?11*j:23*j;
  const b=r.bone('Crest'+j,r.root,center,{
   move:t=>polar(a,bash?-36*(1-S(t,0,106)):shatter?57*S(t,delay,274):13*S(t,0,116),
    bash?66*(1-S(t,0,97))+11*bell(t,173,26):shatter?64*sin(PI*sat((t-delay)/418)):9*sin(.012*t+j)),
   rot:t=>bash?[0,-16-27*S(t,18,172),-12*S(t,82,353)]:
    shatter?[cos(a)*47*S(t,34,389),sin(a)*56*S(t,0,458),-61*S(t,34,325)]:
    [-9*cos(a),17*sin(a),13*S(t,0,485)],
   scale:t=>.009+(.94+.13*bell(t,175+delay,45))*fade(t,delay,90+delay,shatter?151+delay:325+delay,shatter?395+delay:636+delay),
   step:36,times:[82+delay,115+delay,336+delay]});
  plate(shield,b,local,!shatter);
  if(!shatter)light.glint(b,local(0,-1,234),bash?51:29);
  if(shatter){
   const rip=u=>add(center,point(a,-61+144*u,11*sin(PI*u),87-73*u));
   light.stroke(b,rip,u=>13*sin(PI*u),[0,-1,.4],16);
   for(let i=0;i<2;i++){
    const k=point(a,23+23*i,9,17),p=add(center,k);
    debris.leaf(b,[[...p,.01],[...add(p,[-13,4,24]),6],[...add(p,[4,1,56]),.06]],X,C.amethyst,C.gold,7)
   }
  }
 }
 mount(r,shield,t=>fade(t,0,62,shatter?286:499,T-21),t=>.61*fade(t,35,101,218,T-83));
 if(shatter){
  temper(r,debris,t=>.88*fade(t,72,148,280,418));
  light.light(r,'Nib',violet,t=>.88*fade(t,51,91,174,339))
 }else light.light(r,'Aster',gold,t=>fade(t,62,112,175,T-102));
 if(bash)crest(r,'Rebound',154,47,18,521,ivory,.22,.25)
}
module.exports.aegis=aegis;

function wyrm(r,name){
 const cast=name==='Breath',dive=name==='DragonTalon',shift=name==='Unfurl',T=r.duration;
 const plume=new Veil(),crossing=new Veil(),gloss=new Veil(),plate=new Mesh();
 if(cast){
  // Parallel channels leave the jaws, spread into a cone and rake forward.
  for(let j=0;j<17;j++){
   const v=(j-8)/8,lag=(j*79)%117;
   const q=r.bone('Jet'+j,r.root,[0,0,89],{
    scale:t=>{const x=.083+.91*ease((t-lag)/(216-lag*.4));return [x,x,.54+.42*fade(t,lag,141,402,584)]},
    rot:t=>[0,1.42*sin(.017*t+j),1.61*cos(t*.018+j*.33)],step:34});
   const path=u=>[12+714*u,305*v*u+8*sin(PI*4*u+j)*u,124-105*u+(57+32*sin(j*4.7))*sin(PI*u)**.74];
   // The streak is already transparent at the ends. Taper its mesh too:
   // the tips along X=750 and the fan's 335-unit half-width are gameplay space.
   const taper=u=>.08+.92*sin(PI*u)**.73;
   plume.stroke(q,path,u=>(17+56*u)*taper(u),Z,32);
   if(j%3===0){
    crossing.stroke(q,u=>add(path(u),[0,4*cos(6*u),13]),u=>(14+81*u)*taper(u),[0,1,.71],26);
    const p=path(.88);
    gloss.glint(q,p,56);
    const ctrl=Array.from({length:7},(_,k)=>[...path(k/6),.05+6.4*sin(PI*k/6)]);
    plate.leaf(q,ctrl,Z,C.red,C.flame,16)
   }
  }
 }else if(dive){
  for(let i=0;i<4;i++){
   const a=-.37+.19*i;
   const c=r.bone('Hook'+i,r.root,O,{move:t=>[-98*(1-S(t,9,178)),0,51*(1-S(t,0,188))],
    rot:t=>[0,22-26*S(t,0,147),28-36*ease(t/316)],scale:t=>.77+.24*fade(t,12,75,201,365),step:29});
   const path=u=>[-153+389*u,45*i-78+181*a*u-35*sin(PI*u),18+(74+21*i)*sin(u*PI)];
   const ctrl=Array.from({length:6},(_,k)=>[...path(k/5),.01+10*sin(k*PI/5)]);
   plate.leaf(c,ctrl,[0,.46,1],C.ash,C.flame,14);
   plume.stroke(c,u=>add(path(u),[0,0,6]),u=>48*sin(PI*u),Z,22);
   crossing.stroke(c,path,u=>41*sin(PI*u),Y,22);gloss.glint(c,path(.86),56)
  }
 }else{
  const count=shift?10:7,reach=shift?156:92;
  for(let i=0;i<count;i++){
   const a=i*TAU/count;
   const p=polar(a,reach*.53,16),lag=(i*117)%109;
   const b=r.bone('Pennon'+i,r.root,p,{
    scale:t=>.05+fade(t,lag,lag+189,T*.52,T*.94),
    rot:t=>[9*cos(a),9*sin(a),-25+73*ease(t/T)],move:t=>polar(a,21*ease(t/180),43*S(t,90,T*.78)),step:42});
   const arc=u=>polar(a+.84*u,reach*(.53+.51*sin(PI*u*.87)),9+(shift?176:95)*u);
   const ctrl=Array.from({length:7},(_,j)=>[...arc(j/6),.03+(shift?16:12)*sin(PI*j/6)**.67]);
   plate.leaf(b,ctrl,polar(a,1,.7),i%2?C.ruby:C.ink,C.flame,12);
   plume.stroke(b,arc,u=>29*sin(u*PI),polar(a,1,.7),20);
   crossing.stroke(b,u=>add(arc(u),[0,0,9]),u=>16*sin(u*PI),Z,17);
   gloss.glint(b,arc(.75),27)
  }
 }
 const env=t=>fade(t,4,64,T*.37,T*.91);
 temper(r,plate,t=>.83*env(t));
 plume.light(r,'Nib',coal,t=>.93*env(t));
 crossing.light(r,'Nib',gold,t=>.86*env(t));
 gloss.light(r,'Aster','ffcb78',t=>.76*fade(t,73,139,T*.51,T*.93));
}
function gust(r,name){
 const frost=name==='KestrelRime',T=r.duration;
 const mist=new Veil(),sprites=new Veil(),ink=new Mesh();
 const count=frost?6:5;
 for(let j=0;j<count;j++){
  const a=j*TAU/count;
  const b=r.bone('Pinion'+j,r.root,O,{
   scale:t=>.05+fade(t,2,62,T*.57,T*.93),move:t=>frost?polar(a,22*ease(t/T),18):[78*(ease(t/T)-.5),0,0],
   rot:t=>frost?[0,0,22-68*ease(t/T)]:[71*ease(t/T),0,0],step:28});
  const path=u=>frost?polar(a+.6*u,99+121*u,15+108*sin(PI*u)**.7):
    [63+459*u,sin(a)*(4+42*sin(PI*u)),32+cos(a)*(4+37*sin(PI*u))];
  const ctrl=Array.from({length:6},(_,j)=>[...path(j/5),.02+sin(PI*j/5)*(frost?6.6:3.2)]);
  const axis=frost?Z:[0,cos(a),-sin(a)];
  ink.leaf(b,ctrl,axis,frost?C.moon:C.celadon,frost?C.snow:C.gold,10);
  mist.stroke(b,path,u=>(frost?32:16)*sin(PI*u),axis,23);
  sprites.glint(b,path(.63),frost?36:21)
 }
 const v=t=>fade(t,1,43,.46*T,.94*T);
 temper(r,ink,t=>v(t)*.62);
 mist.light(r,'Nib',frost?azure:mint,t=>v(t)*.69);
 sprites.light(r,'Aster',frost?ice:ivory,t=>v(t)*.81)
}
Object.assign(module.exports,{wyrm,gust});

function glassRoad(r,name){
 const blink=name==='AstralPrismLance',primary=name==='LuminaPrism';
 const length=blink?555:primary?640:400,width=blink?46:primary?38:17,d=r.duration;
 const glass=new Mesh(),flares=new Veil(),blue=new Veil(),reflect=new Veil(),line=new Mesh();
 const span=t=>blink?1:fade(t,-76,43,.35*d,.91*d);
 // The cross section contracts at both endpoints, so the visual tip
 // remains locked to the world-space link even at extreme foreshortening.
 const b=r.bone('Axial',r.root,O,{
  rot:(t,u)=>[blink?360*u:87*ease(u),0,0],step:36});
 const n=blink?7:primary?5:3;
 for(let i=0;i<n;i++){
  const a=TAU*i/n;
  const trajectory=u=>{
   const q=a+(blink?1.67:.31)*u;
   const r=width*(.7+.23*cos(8*u+i))*sin(PI*u)**1.14;
   return [.066*length+.866*u*length,r*cos(q),r*sin(q)]
  };
  const axis=[0,cos(a),sin(a)];
  const points=Array.from({length:7},(_,j)=>[...trajectory(j/6),.03+(blink?8:primary?5:3)*sin(j*PI/6)**.76]);
  glass.leaf(b,points,axis,i%2?C.moon:C.ink,i%3===1?C.gold:C.iris,16);
  blue.stroke(b,trajectory,u=>width*.45*sin(PI*u),axis,27);
  if(i%2)reflect.stroke(b,u=>add(trajectory(u),mul(axis,6)),u=>11*sin(PI*u),axis,18);
  const x=(.18+.61*(i+.5)/n)*length;
  flares.glint(b,[x,width*.71*cos(a),width*.71*sin(a)],primary?19:12)
 }
 if(!blink){
  const hop=r.bone('SunGlint',r.root,O,{move:t=>[ease(t/(d*.76))*(length-114),0,0],
    rot:t=>[83*S(t,0,d*.78),0,0],step:26});
  for(let i=0;i<5;i++){
   const q=i*TAU/5;
   const arc=u=>[37+15*sin(u*PI),width*1.12*cos(q+.91*u),width*1.12*sin(q+.91*u)];
   line.band(hop,arc,u=>4.1*sin(u*PI),X,'line',10)
  }
  r.glow(line,gold,t=>fade(t,2,23,d*.39,d*.7))
 }
 temper(r,glass,t=>.63*span(t));
 blue.light(r,'Nib',primary?ice:azure,t=>.86*span(t));
 reflect.light(r,'Nib',gold,t=>.86*span(t));
 flares.light(r,'Aster',ivory,t=>.71*span(t))
}
function infall(r){
 const iris=new Mesh(),dark=new Mesh(),spark=new Veil(),plumes=new Veil(),dial=new Mesh(),outer=new Veil();
 const well=r.bone('Well',r.root,[0,0,48],{
  scale:t=>.04+fade(t,0,122,327,476)+.09*bell(t,343,43),move:t=>[0,0,31*bell(t,190,172)],
  step:31,times:[204,397,423,450]});
 dark.globe(well,[0,0,47],[62,61,63],C.onyx,24,14);
 for(let i=0;i<3;i++){
  const n=r.bone('Transit'+i,well,[0,0,47],{
   rot:t=>[37+31*i,72*i,55+144*ease(t/438)],step:39});
  const pin=u=>polar(TAU*u+.51*i,72+6*i,47);
  dial.pipe(n,pin,2.35,C.gold,48,4);
  spark.glint(n,pin(.28),36)
 }
 for(let i=0;i<12;i++){
  const a=2.39996*i,p=polar(a,147,29);
  const b=r.bone('Atlas'+i,r.root,p,{
   move:t=>{const q=S(t,7+i*11,406+i*4);return add(polar(a,-144*q,121*q*(1-q)+31*q),
          polar(a+1.57,62*sin(PI*q),0))},
   scale:t=>.03+fade(t,0,73,274,432),rot:t=>[45*sin(a),55*cos(a),129*S(t,37,440)],step:33});
  iris.leaf(b,[[...add(p,[2,0,-22]),.1],[...p,7.1],[...add(p,[8,-1,33]),.01]],Y,i%2?C.gold:C.iris,C.moon,8);
  spark.glint(b,p,23);
  const t=r.bone('Horizon'+i,r.root,O,{
   scale:t=>.086+.95*fade(t,-43,97,201+i*7,463),rot:t=>[0,0,-146*ease(t/463)],step:41});
  const flow=u=>polar(a+1.75*u,185-143*u,8+74*u+23*sin(u*PI));
  plumes.stroke(t,flow,u=>23*sin(PI*u),Z,20)
 }
 const depart=r.bone('Shine',r.root,O,{scale:t=>.09+fade(t,404,479,542,742),step:29});
 outer.glint(depart,[0,0,61],216);
 temper(r,dark,t=>.94*fade(t,11,57,388,479));
 temper(r,iris,t=>.96*fade(t,13,104,324,452));
 temper(r,dial,t=>.92*fade(t,34,112,277,465));
 spark.light(r,'Aster',ivory,t=>fade(t,22,85,344,481));
 plumes.light(r,'Nib',violet,t=>.81*fade(t,5,68,267,458));
 outer.light(r,'Aster',ice,t=>fade(t,416,457,521,708));
 crest(r,'Repulsion',197,43,435,462,azure,-.27,.23)
}
Object.assign(module.exports,{glassRoad,infall});
