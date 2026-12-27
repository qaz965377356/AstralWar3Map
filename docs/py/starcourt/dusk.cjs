// Long-lived objects breathe on whole cycle frequencies. A trail occupies
// only the portion between the real anchor and the next scheduled hit.
'use strict';
const {PI,TAU,X,Y,Z,O,Mesh,mats:C,polar,mix,add,sub,mul,sin,cos,abs,max,min,sat,spline,S,bell,fade}=require('./mesh.cjs');
const {Veil,sprites,ease,wind}=require('./vellum.cjs');
const shape=(p,t)=>spline(p,t).slice(0,3);
function plume(r,contacts){
 const white=new Veil(),mist=new Veil(),beads=new Veil();
 for(const [i,{bind,ctrl,axis,tip}]of contacts.entries()){
  const path=u=>add(shape(ctrl,u),mul(axis,4.3*sin(PI*u)));
  white.stroke(bind,path,u=>(i%2===0?1.1:1.7)*sin(u*PI)**.65,axis,22);
  for(let j=1;j<=5;j++){
   const k=j*.09+.24;
   white.stroke(bind(k),u=>add(path(k+u*.148),[0,-2-5*sin(u*PI),-u*(j+8)]),u=>.77*sin(PI*u),X,6)
  }
  if(i%2===1)continue;
  const end=path(.81);
  const b=r.bone('Wake'+i,tip,end,{rot:(t,u)=>[0,12*cos(u*TAU+i),9*sin(u*TAU-i)],step:68});
  const tuft=u=>add(end,[(49+6*i)*u,17*u+17*sin(u*PI),6*u+sin(4*u-1)*18]);
  mist.stroke(b,tuft,u=>12*sin(u*PI),axis,15);
  white.stroke(b,u=>add(tuft(u),[0,3*sin(5*u),6*sin(7*u)]),u=>1.21*sin(PI*u),axis,18);
  for(let j=0;j<3;j++)beads.glint(b,tuft(.27+.3*j),9-1.6*j)
 }
 const blink=(t,u)=>.63+.27*sin(u*TAU-.54);
 white.light(r,'Nib','fff3d4',blink);mist.light(r,'Nib','bf6aff',blink);beads.light(r,'Aster','ffc1ec',blink)
}
function draw(r,lock,lamp,back){
 const c=new Veil(),d=new Veil(),points=new Veil(),silk=new Veil(),ink=new Mesh();
 const env=lock?[[0,.4],[55,.79],[193,.98],[199,.84],[200,0]]:t=>fade(t,-33,49,152,lamp?465:501);
 const b=r.bone(lamp?'MothPath':'RavenPath',null,O,{scale:t=>[1,1,lock?.65+.34*S(t,7,200):.53+.71*bell(t,91,86)-.37*S(t,187,448)],step:27});
 for(const s of [-1,1]){
  const f=(u,j=0)=>[11+577*u,s*(lamp?71:84)*(1-.72*sin(PI*u)**1.68)+j*6*sin(13*u),16+(lamp?62:91)*sin(PI*u)**1.32+6*j*cos(9*u)];
  c.stroke(b,u=>f(u),u=>(lock?7:22)*sin(PI*u)**.49,Z,36);
  d.stroke(b,u=>f(u,1),u=>(lock?2.7:4.2)*sin(PI*u)**.48,Z,33);
  if(!lock){
   d.stroke(b,u=>f(u,-1),u=>2.8*sin(PI*u)**.58,Y,36);
   silk.grid(b,(u,v)=>add(f(u,v),[0,s*(v-.5)*48*sin(PI*u),(v-.5)*54*sin(PI*u)]),36,6)
  }
  const t0=lock?-.13:.029,det=lock?160:309;
  for(let i=0;i<(lock?3:5);i++){
   const x=lock?41+i*98:28+80*i,a=s*1.96+i*1.09;
   const p=[x,s*(47+23*sin(a)),30+17*cos(a)];
   const q=r.bone('Glider'+s+'_'+i,b,p,{move:t=>{
    const v=sat((t-i*(lock?6:13))/det-t0);
    return [(lock?226:158)*ease(v),-s*26*sin(PI*v),(lock?26:71)*sin(PI*v)+16*v]
   },rot:t=>[s*38*sin(a+t*.014),11*cos(t*.017+i),-s*24*cos(a+t*.01)],step:32});
   const vane=[[...sub(p,[29,0,2]),.01],[...p,lock?3.1:6.2],[...add(p,[14,3*s,6]),3.4],[...add(p,[25,7*s,12]),.1]];
   ink.leaf(q,vane,Z,lamp?C.mint:C.iris,C.gold,6);
   points.glint(q,p,lock?9:13);
   d.stroke(q,u=>shape(vane,u),u=>(lock?1.8:3.9)*sin(PI*u),Z,9)
  }
 }
 r.veil(ink,env,{shade:49});
 c.light(r,'Nib',lamp?'02deab':back?'d654f8':'775cfa',env);
 d.light(r,'Nib',lamp?'fffabe':'fae2ff',env);
 points.light(r,'Aster',lamp?'ffdd87':'ffa0e8',env);
 if(!lock){
  silk.light(r,'Foam',lamp?'5bffc7':'ac69ff',t=>.87*fade(t,-15,102,210,481));
  sprites(r,'Vapour',62,428,7,[325,0,49],lamp?['ffde8b','3bceaf','194254']:['ffe3fb','bb61ff','271568'],
   {speed:79,length:421,width:56,gravity:12,sizes:[17,53,27],alpha:[48,99,0]})
 }
}
function flock(r){
 const fan=new Mesh(),purple=new Veil(),white=new Veil(),tip=new Veil(),jet=new Veil();
 for(let i=0;i<3;i++){
  const a=i*TAU/3+.69;
  for(let j=0;j<3;j++){
   const t0=i*9+12*j;
   const b=r.bone('Ascend'+i+'_'+j,null,O,{rot:t=>[0,0,69*ease((t-t0)/629)+15*S(t,42,217)],
    scale:t=>{const x=.09+1.02*S(t,t0,114+t0)-.77*S(t,243+t0,659);return [x,x,.023+fade(t,0,141+t0,317,645)]},
    move:t=>[0,0,99*S(t,219,682)],step:36});
   const f=u=>polar(a-.21*j+.17*u+.93*u*u,17+(99-14*j)*u,(186-37*j)*u+26*sin(PI*u)+18);
   const h=polar(a+1.57,1,.09);
   const p=Array.from({length:7},(_,k)=>[...f(k/6),.03+12*sin(k*PI/6)**.71]);
   fan.leaf(b,p,h,j===1?C.iris:C.amethyst,j===0?C.gold:C.snow,11);
   purple.stroke(b,f,u=>21*sin(PI*u)**.84,h,21);white.stroke(b,u=>add(f(u),mul(h,4)),u=>2.8*sin(PI*u)**.51,h,20);
   tip.glint(b,f(.68),16);
   if(j===2)jet.grid(b,(u,v)=>polar(a+1.24*u-.74*v,18+76*u+27*v,16+153*u+22*v*v),23,6)
  }
 }
 const glow=t=>fade(t,0,85,227,622);
 r.veil(fan,glow,{shade:49});purple.light(r,'Nib','ba6fff',glow);white.light(r,'Nib','ffe4b4',glow);
 tip.light(r,'Aster','ffcbee',glow);jet.light(r,'Foam','a375f3',glow);
 sprites(r,'Vapour',45,634,21,[0,0,24],['191431','672974','c380ff'],{speed:105,gravity:31,width:96,length:86,alpha:[134,169,0],sizes:[53,96,14],blend:true});
 sprites(r,'Aster',94,603,22,[0,0,87],['fffde6','ffa0ef','6b32f4'],{speed:147,gravity:241,sizes:[15,9,2],width:124,length:97})
}
module.exports={plume,draw,flock};

function moths(r,drift){
 const gold=new Veil(),veil=new Veil(),wing=new Mesh(),gleam=new Veil();
 for(let i=0;i<3;i++){
  const a=TAU*i/3,base=[0,0,92];
  const b=r.bone('Wick'+i,drift,base,{rot:(t,u)=>[12*sin(u*TAU+a),14*sin(2*u*TAU-a),-720*u],step:109});
  const f=u=>polar(a+2.76*u,47+23*sin(PI*u),39+69*u+13*sin(6*u+i));
  gold.stroke(b,f,u=>1.9*sin(u*PI)**.7,Z,21);veil.stroke(b,f,u=>9.2*sin(u*PI)**.54,Z,24);
  const end=f(.83);
  const d=r.bone('Insect'+i,b,end,{move:(t,u)=>polar(a+2,5*cos(u*TAU*4+i),9*sin(u*TAU*7-a)),step:89});
  gleam.glint(d,end,10);
  for(const s of [-1,1]){
   const k=r.bone('Silk'+s+'_'+i,d,end,{rot:(t,u)=>[s*(26+37*sin(u*TAU*17+i)),0,0],step:52});
   const edge=add(end,[7,s*10,4]);
   wing.leaf(k,[[...end,.1],[...add(end,[4,s*5,3]),3.5],[...edge,.1]],Z,C.gold,C.mint,5);
   veil.glint(k,edge,5)
  }
 }
 r.veil(wing,.94);gold.light(r,'Nib','fff2a1',(t,u)=>.66+.25*sin(u*TAU*3),{step:81});
 veil.light(r,'Nib','45eece',(t,u)=>.69+.14*sin(u*TAU*4),{step:84});gleam.light(r,'Aster','fff89a',.94)
}
function festival(r){
 const pins=new Veil(),line=new Veil(),m=new Mesh(),trails=new Veil(),silk=new Veil();
 for(let j=0;j<4;j++){
  const a=TAU*j/4+.52,p=polar(a,191,164);
  const orbit=r.bone('Rise'+j,null,O,{rot:t=>[0,0,57*ease((t-57)/723)],move:t=>[0,0,65*S(t,175,642)-29*S(t,637,852)],
   scale:t=>{const k=.09+.91*ease((t-j*19)/357);return [k,k,.05+1.01*ease((t-j*13)/315)]},step:38});
  const b=r.bone('Egret'+j,orbit,p,{rot:t=>[9*sin(.014*t+j),11*sin(.017*t),7*cos(.02*t+j)],step:52});
  const h=polar(a+PI/2,1,0);
  const local=(x,y,z)=>add(add(p,polar(a,x,z)),mul(h,y));
  const head=[[...local(-54,0,-12),.2],[...p,9],[...local(15,0,7),5],[...local(29,0,25),4],[...local(56,0,34),.09]];
  m.leaf(b,head,h,C.moon,C.gold,9);
  pins.glint(b,local(21,0,14),14);
  for(const s of [-1,1]){
   const vane=r.bone('Fly'+j+'_'+s,b,p,{rot:t=>[s*cos(a)*41*sin(.017*t+j*.41),s*sin(a)*41*sin(.017*t+j*.41),0],step:36});
   for(let k=0;k<3;k++){
    const l=57-7*k;
    const path=u=>local(7-7*k-(19+13*k)*u*u,s*l*u,11*sin(PI*u)+(42-14*k)*u);
    const ctrl=Array.from({length:5},(_,i)=>[...path(i/4),.02+9*sin(PI*i/4)**.66]);
    m.leaf(vane,ctrl,Z,k?C.mint:C.moon,C.gold,7);
    line.stroke(vane,path,u=>2.3*sin(PI*u)**.73,Z,13)
   }
   const f=u=>local(-13-99*u,-13*u*s+18*sin(PI*u),-8-131*u+26*sin(5*u));
   trails.stroke(b,f,u=>16*sin(PI*u)**.49,h,21);line.stroke(b,f,u=>2.4*sin(PI*u)**.5,h,21)
  }
  silk.grid(orbit,(u,v)=>polar(a+(u-.5)*1.87+v*.75,67+131*u+45*v,8+105*sin(PI*u)+96*v*v),22,7)
 }
 const show=t=>fade(t,49,178,494,871);
 r.veil(m,show,{shade:49});pins.light(r,'Aster','fff7a3',show);line.light(r,'Nib','fff5ae',show);
 trails.light(r,'Nib','6affa9',show);silk.light(r,'Foam','4fffd6',show);
 sprites(r,'Vapour',65,711,23,[0,0,59],['ffd978','4dbe8e','06345f'],{speed:160,gravity:76,width:175,length:143,sizes:[19,119,39],alpha:[38,85,0]})
}
Object.assign(module.exports,{moths,festival});
