// Short cues at the scale of held weapons, ordinary attacks and status hits.
// The centre and tip of a lane are left untouched for the replay projection.
'use strict';
const {X,Y,Z,O,PI,TAU,Mesh,mats:C,polar,add,sub,mul,max,min,cos,sin,spline,fade,S,abs}=require('./mesh.cjs');
const {Veil,ease}=require('./vellum.cjs');
const {envelope}=require('./treasury.cjs');
const {temper}=require('./legends.cjs');
function fleck(r,name){
 const first=r.m.Materials.length;
 const small=['Glint','Rime','Daze','Fracture','Kindle','Mend'].includes(name);
 const warm=/Sun|Daze|Glint|Dawn|Fracture/.test(name);
 const flame=/Spines|Kindle|Rupture|Fault|Blood|Grasp|Warlord|Recharge/.test(name);
 const frost=/Frost|Rime|Wind|Gale/.test(name);
 const s=warm?'fff08c':flame?'ff7840':frost?'43e6fc':name==='Mend'?'65feb4':'72adff';
 const mat=warm?C.gold:flame?C.red:frost?C.moon:C.iris;
 const R=({LuminaSpark:84,Recharge:108,H015_WindHit:142,Spines:219,GaleSeal:152,Fault:119,Grasp:278,Rupture:253,BloodNova:273,
  WarlordBloodAura:119,WarlordCataclysm:252,RangerGaleTrap:143,RangerFrostVolley:142,RangerStarfallRain:178,KestrelSunfall:227})[name]||(small?39:131);
 const pull=name==='Grasp'||name==='Recharge',barrier=name==='BloodAegis'||name==='WarlordBloodAura',daze=name==='Daze';
 const n=small?3:barrier?7:pull?5:6,H=small?38:barrier?144:pull?54:name==='Spines'?159:76;
 const fil=new Veil(),glint=new Veil(),glow=new Veil(),chip=new Mesh();
 for(let i=0;i<n;i++){
  const a=TAU*i/n+.18*cos(7*i),axis=polar(a,1,.51),w=(small?3:6)*(barrier?1.61:1);
  const b=r.bone('Silhouette'+i,r.root,O,{rot:(t,u)=>[0,0,(r.stand?sin(TAU*u)*12:(daze?139:45)*ease(u))],
   scale:(t,u)=>{
    const rad=r.stand?.95+.05*cos(TAU*u+i):pull?1-.81*S(u,.02,.62):barrier?1-.19*S(u,.52,.97):.18+.87*ease(u/.32);
    return [rad,rad,r.stand?.88+.11*cos(TAU*u+i):.13+.96*fade(u,0,.19,.32,.83)]
   },step:small?43:52});
  const path=u=>daze?polar(a+1.48*u,R,7+11*sin(PI*u)):
    polar(a+(pull?1.46:barrier?.47:.61)*u,R*(barrier?.82+.16*sin(PI*u):.34+.58*u+.05*sin(i+9*u)),
     5+H*(barrier?u:sin(PI*u*.74))*(.71+.26*cos(i*7.11)));
  const ctrl=Array.from({length:6},(_,k)=>[...path(k/5),.03+w*sin(k*PI/5)**.57]);
  chip.leaf(b,ctrl,axis,mat,flame?C.gold:C.snow,small?6:9);
  const p=path(.78);
  fil.stroke(b,u=>add(path(u),mul(axis,w*sin(PI*u))),u=>(small?1.4:2.79)*sin(u*PI)**.41,axis,16);
  glow.stroke(b,path,u=>w*2.1*sin(u*PI),axis,19);
  glint.glint(b,p,small?6.3:13);
  if(name==='Kindle')glint.glint(b,add(path(.42),polar(a+1.1,9,8+i*3)),4.2);
  if(daze||name==='LuminaSpark'||name==='Fracture'||name==='Mend')chip.gem(b,p,[2,0,0],[0,3,0],[0,0,6],C.gold)
 }
 const env=(t,u)=>r.stand?.67+.16*cos(TAU*u):fade(u,0,.13,.36,.83);
 temper(r,chip,(t,u)=>.78*env(t,u));
 fil.light(r,'Nib','fff1d5',env);glow.light(r,'Nib',s,env);glint.light(r,'Aster',s,env);
 envelope(r,first)
}
function dash(r,name){
 const first=r.m.Materials.length;
 const ranger=/Ranger/.test(name),step=name==='SilkStep',mote=name.endsWith('Bolt'),blade=name.endsWith('Jian');
 const start=ranger?14:step?18:mote?-88:-39,end=ranger?257:step?584:mote?11:38;
 const cold=ranger||name==='AzureJian'||name.includes('Whale'),aura=step?'ff939c':cold?'48e8ff':name.includes('Astral')?'9578ff':'ffbf64';
 const p=new Mesh(),stream=new Veil(),pin=new Veil(),sheen=new Veil();
 for(let i=0;i<(mote?3:2);i++){
  const a=PI*i,s=i%2?-1:1;
  const b=r.bone('Nib'+i,r.root,[(start+end)/2,0,0],{rot:(t,u)=>[r.stand?14*sin(TAU*u+a):s*22*cos(u*5),0,0],step:44});
  const f=u=>{
   const x=start+(end-start)*u;
   if(step||ranger)return [x,s*(step?54:35)*sin(PI*u)+12*cos(7*u+i),19+(ranger?46:55)*sin(PI*u*.91)];
   const q=TAU*i/3+3.7*u,w=(blade?6:14)*sin(PI*u);
   return [x,w*cos(q),w*sin(q)]
  };
  const w=blade?1.11:mote?1.32:3.12;
  const k=Array.from({length:7},(_,j)=>[...f(j/6),.07+1.41*w*sin(j*PI/6)**.62]);
  p.leaf(b,k,Y,cold?C.sea:C.iris,C.gold,13);
  stream.stroke(b,f,u=>w*3*sin(u*PI)**.66,Z,26);
  sheen.stroke(b,u=>add(f(u),[0,1,w*2*sin(12*u+i)]),u=>w*sin(PI*u)**.41,Y,26);
  for(let j=0;j<6;j++)pin.glint(b,f(.19+.13*j),2.67*w)
 }
 const lit=(t,u)=>r.stand?.71+.17*cos(TAU*u):fade(u,0,.12,.31,.81);
 temper(r,p,(t,u)=>.82*lit(t,u));stream.light(r,'Nib',aura,lit);
 sheen.light(r,'Nib','fff8d9',lit);pin.light(r,'Aster',aura,lit);envelope(r,first)
}
function mantle(r){
 const gold=new Veil(),star=new Veil(),fog=new Veil(),feather=new Mesh();
 for(const s of [-1,1]){
  const b=r.bone('Pennon'+s,r.root,[s*48,31,62],{rot:t=>[8*sin(t*.009),s*(17*cos(.007*t)-6),s*16*sin(t*.004)],step:58});
  for(let i=0;i<4;i++){
   const f=u=>[s*(37+(231-31*i)*u),25+(83+20*i)*u,53+46*sin(4*u)+(224-i*47)*u];
   const ctrl=Array.from({length:8},(_,k)=>[...f(k/7),.05+7*sin(PI*k/7)**.56]);
   feather.leaf(b,ctrl,Y,i%2?C.moon:C.steel,C.gold,12);
   gold.stroke(b,f,u=>3*sin(PI*u)**.57,Y,23);
   fog.stroke(b,u=>add(f(u),[0,12*sin(6*u),11]),u=>17*sin(PI*u)**.71,Z,27);
   for(let k=0;k<3;k++)star.glint(b,f(.58+k*.17),12-k*2)
  }
 }
 const lit=t=>fade(t,0,193,1164,1984);
 temper(r,feather,lit);gold.light(r,'Nib','fff4a3',lit);fog.light(r,'Nib','64baff',lit);star.light(r,'Aster','ffe993',lit)
}
module.exports={fleck,dash,mantle};
