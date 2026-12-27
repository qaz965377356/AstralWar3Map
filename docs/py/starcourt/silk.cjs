// Pearl light is carried by the actual animated joints. Long edges bend like
// cloth; only short gold segments flare, in sequence, on the way to the hit.
'use strict';
const {X,Y,Z,O,PI,TAU,Mesh,mats:C,polar,mix,add,sub,mul,unit,cross,dot,cos,sin,abs,min,max,spline,S,bell,fade,weight,sat,assert}=require('./mesh.cjs');
const {Veil,ease,wind}=require('./vellum.cjs');
const {crest,temper}=require('./legends.cjs');
const tip=(p,u)=>spline(p,u).slice(0,3);
function pearl(r,name){
 const dive=name==='Yearfall',coil=name==='JadeAscent';
 const joints=r.m.Bones.filter(b=>/Vertebra\d+$/.test(b.Name)).map(b=>b.ObjectId);
 const path=joints.map(i=>Array.from(r.m.PivotPoints[i]));
 assert(joints.length>=33);
 if(dive){
  // Keep the arched back in frame a little longer. Velocity goes through a
  // short hold at the crest and compresses into the untouched 650 ms contact.
  const plunge=r.m.Bones.find(b=>b.Name==='Plunge');
  plunge.Translation=r.track(t=>{
   const p=S(t,0,282),k=S(t,311,650);
   return [-265+63*p+202*k,32*sin(PI*S(t,0,650)),397+53*p+33*sin(PI*p)-442*k**1.48-6*bell(t,704,28)+11*bell(t,767,58)-2*S(t,830,1030)]
  },'p',O,23,1,[313,484,581,632,650,704]);
  plunge.Scaling=r.track(t=>.56+.82*S(t,0,258)+.21*S(t,292,635)-1.28*S(t,676,1121),'s',1,34,1,[258,635,676]);
 }
 const lit=t=>dive?fade(t,58,195,658,938):coil?fade(t,24,187,718,1138):fade(t,1,64,575,1010);
 const stroke=new Veil(),belly=new Veil(),leaf=new Mesh();
 const p=u=>tip(path,u),bind=u=>weight(joints,u);
 function normal(u){
  const tangent=unit(sub(p(min(1,u+.002)),p(max(0,u-.002))));
  return unit(cross(tangent,Z))
 }
 function crestPoint(u,s,dz=0){
  const k=.99-.71*u**1.4;
  return add(add(p(u),mul(normal(u),s*(28+5*cos(17*u))*k)),[0,0,(19+7*cos(15*u+.35)+dz)*k])
 }
 for(const s of [-1,1]){
  const line=u=>crestPoint(u,s*(1.31+.67*sin(u*14+.4)),7+18*cos(u*15+s));
  stroke.stroke(bind,line,u=>1.7*sin(PI*u)**.51,Z,85);
  belly.stroke(bind,line,u=>12*sin(PI*u)**.69,Z,85);
  for(let i=1;i<=22;i++){
   const a=i/24,b=a+.057,base=crestPoint(a,s),ridge=crestPoint((a+b)/2,s*1.28,10),end=crestPoint(b,s*1.45,3);
   const ids=[bind(a),bind((a+b)/2),bind(b),bind((a+b)/2)];
   leaf.sheet(j=>ids[j],[base,ridge,end,crestPoint((a+b)/2,s*1.04,-5)],i%3===0?C.gold:C.celadon,[.25,.96,.56,.38]);
   stroke.stroke(v=>bind(mix(a,b,v)),v=>tip([base,ridge,end],v),v=>.31+.72*sin(PI*v),Z,7)
  }
  const w=r.m.Bones.find(b=>b.Name.endsWith('Whisker'+Number(s>0))).ObjectId;
  const whisk=u=>[-19-147*u,s*(18+109*u+18*sin(5*u)),22+45*sin(5.8*u)*u+24*u];
  belly.stroke(w,whisk,u=>7*sin(PI*u)**.77,Z,33);
  stroke.stroke(w,whisk,u=>1.5*sin(PI*u)**.43,Z,33)
 }
 for(let k=0;k<5;k++){
  const stars=new Veil(),veins=new Veil();
  for(let i=0;i<4;i++)for(let s of [-1,1]){
   const f=.053+.18*k+.041*i;
   stars.glint(bind(f),crestPoint(f,s,6),i===0?11:5);
   veins.stroke(u=>bind(f+.068*u),u=>crestPoint(f+.068*u,s*(1.15+.16*sin(PI*u)),6+7*sin(PI*u)),u=>3.7*sin(PI*u)**.49,Z,10)
  }
  const at=(dive?140:5)+k*(dive?78:54);
  const flash=t=>lit(t)*(.29+.69*bell(t,at+41,101)+.48*bell(t,at+363,94));
  stars.light(r,'Aster','fffbd5',flash);
  veins.light(r,'Nib','fff19b',flash)
 }
 temper(r,leaf,t=>.89*lit(t));stroke.light(r,'Nib','fff4aa',lit);
 belly.light(r,'Nib','3df6cf',t=>.69*lit(t));
 if(!dive)return;
 // Slivers in the oncoming wind converge on the snout, without adding a
 // second ground dial. A few drift well behind as the body vanishes.
 for(let k=0;k<3;k++){
  const lashes=new Veil(),aura=new Veil(),at=208+k*76;
  const b=r.bone('PlungeWind'+k,r.root,O,{
   move:t=>[-93*(1-S(t,at,621)),0,247*(1-S(t,at,654))],
   rot:t=>[0,0,25*S(t,at,783)],scale:t=>1.38-.78*S(t,at,703),step:34});
  for(let i=0;i<4;i++){
   const a=TAU*(i*3+k)/12;
   const curve=u=>add(polar(a-1.02*u,47+125*u+17*sin(4*u+a),56+(511+131*cos(a*5))*u),[-179*u*u,0,0]);
   lashes.stroke(b,curve,u=>sin(u*PI)**.54*(1+2*abs(cos(a*3))),polar(a+PI,1,.28),32);
   if(i%2)aura.stroke(b,curve,u=>sin(u*PI)*22,polar(a+PI,1,.28),32)
  }
  lashes.light(r,'Nib','fff2cb',t=>.9*fade(t,at,at+189,671,825+k*33));
  aura.light(r,'Nib','57f2ee',t=>.39*fade(t,at,at+171,605,773+k*33))
 }
}
function bloom(r){
 const foil=new Mesh(),stream=new Veil(),gold=new Veil(),cloud=new Veil(),stars=new Veil();
 crest(r,'Tide',433,91,0,696,'66ddd7',-.68,.32);
 for(let i=0;i<9;i++){
  const a=i*TAU/9+.12*cos(i*13),o=17*(i%3);
  const k=r.bone('Rain'+i,r.root,O,{scale:t=>{
   const s=.08+.94*ease((t-o)/244)+.045*S(t,332,738);
   return [s,s,.03+1.07*fade(t,o,141+o,201+o,590+o)]
  },rot:t=>[0,0,19-45*S(t,0,642)],step:26,times:[o+84]});
  const curve=(u,v=0)=>polar(a-.32*u+.35*u*u+.2*v,17+(278+63*cos(7*i))*u,(332+131*sin(5*i))*sin(2.7*u)*(.55+.4*u)+17+v*32);
  for(let j=0;j<3;j++){
   const path=u=>curve(u,j*.29*sin(PI*u)+.15*sin(9*u+j*3));
   (j===0?gold:stream).stroke(k,path,u=>(j===1?14:3.2)*sin(u*PI)**.69,polar(a,-1,1),26);
   const p=add(path(.54+.11*j),polar(a+j,j*13,j*9));
   stars.glint(k,p,17-j*4)
  }
  const shard=r.bone('RainTip'+i,k,curve(.81),{rot:t=>[21*sin(t*.009+i),-31*cos(t*.013+i),39*S(t,67,526)]});
  const p=curve(.82);
  foil.leaf(shard,[[...sub(p,polar(a,48,52)),.3],[...p,11],[...add(p,polar(a,17,28)),6],[...add(p,polar(a,35,43)),.1]],
   polar(a+1.57,1,0),C.celadon,C.gold,9);
  cloud.grid(k,(u,v)=>curve(.13+.84*u,(v-.5)*1.78*sin(PI*u)),16,6)
 }
 const flow=t=>fade(t,0,69,228,674);
 temper(r,foil,flow);
 gold.light(r,'Nib','ffe38a',flow);stream.light(r,'Nib','60ffee',t=>.83*flow(t));
 cloud.light(r,'Foam','6bcac2',t=>.71*flow(t));stars.light(r,'Aster','ffffd8',t=>fade(t,43,143,225,536))
}
module.exports={pearl,bloom};

function twin(r,name){
 const light=new Veil(),rays=new Veil(),silk=new Mesh(),pin=new Veil();
 for(const s of [-1,1]){
  const p=1;
  const at=[-13,s*9,88];
  const f=u=>add(at,[-126*u,s*(17*sin(u*4.51)+14*u),27*sin(PI*u-.22)*u-31*u]);
  const joints=Array.from({length:5},(_,i)=>r.bone('Tassel'+s+'_'+i,p,f(i/4),{
   move:(t,u)=>[0,s*i*4*sin(u*6.2-i*1.1),i*5*cos(u*5.2-i)],step:27}));
  const bind=u=>weight(joints,u);
  const ctrl=Array.from({length:7},(_,i)=>[...f(i/6),.1+3.9*sin(i/6*PI)**.7]);
  silk.leaf(bind,ctrl,Z,C.mint,C.gold,15);
  rays.stroke(bind,f,u=>12*sin(u*PI),Z,23);
  for(let j=0;j<2;j++)light.stroke(bind,u=>add(f(u),[0,j*9*sin(6*u+s),s*7*sin(5*u+j)]),u=>1.1*sin(PI*u)**.4,Z,23);
  for(let j=0;j<4;j++)pin.glint(bind(.43+j*.15),f(.43+j*.15),6-j)
 }
 const lit=(t,u)=>fade(u,0,.09,.47,.91);
 temper(r,silk,t=>.68*lit(t,t/r.duration));
 light.light(r,'Nib','fff799',lit);rays.light(r,'Nib','56dcc8',lit);
 pin.light(r,'Aster','fffdf5',lit)
}
function cut(r,name){
 const crossCut=name==='CrossingEchoes',fine=new Veil(),scraps=new Veil(),leaves=new Mesh();
 const bones=r.m.Bones.filter(b=>/^(Draw|Return|WingLeft|WingRight)$/.test(b.Name)).map(q=>q.ObjectId);
 assert(bones.length===2);
 for(let i=0;i<2;i++){
  const b=bones[i],s=i===0?-1:1,a=i*PI+.24;
  for(let k=0;k<3;k++){
   const f=u=>polar(a+s*(u*2.5-.6),149+24*k+39*sin(PI*u),17+25*k+(87-22*k)*sin(2.78*u+.1));
   fine.stroke(b,f,u=>(k===1?4.2:1.7)*sin(PI*u)**.56,polar(a,1,.88),32);
   for(let j=0;j<3;j++){
    const u=.25+j*.21+.048*k,p=f(u),o=a+s*u*2.5,g=polar(o,17,6);
    leaves.leaf(b,[[...sub(p,g),0],[...p,3.7],[...add(p,g),.1]],Z,k?C.dawn:C.ruby,C.gold,5);
    scraps.glint(b,add(p,g),10-k*2.1)
   }
  }
 }
 const glow=t=>fade(t,0,crossCut?97:62,crossCut?255:145,crossCut?605:473);
 temper(r,leaves,t=>.79*glow(t));fine.light(r,'Nib','ffe7ac',glow);scraps.light(r,'Aster','ffcbd8',glow)
}
function verdict(r,name){
 const big=name==='MirrorVerdict',at=big?550:450,R=big?465:330;
 const blades=r.m.Bones.filter(b=>/^Spiral\d+$/.test(b.Name));
 assert(blades.length===(big?16:12));
 const blue=new Veil(),pink=new Veil(),cyan=new Veil(),pins=new Veil();
 for(let i=0;i<blades.length;i++){
  const b=blades[i].ObjectId,side=i%2?1:-1;
  const g=r.m.Geosets.find(g=>g.Groups?.length===1&&g.Groups[0][0]===b);
  const h=g?.Vertices?.length?Math.max(...Array.from(g.Vertices).filter((_,j)=>j%3===2)):288;
  for(const sign of [-1,1]){
   const f=u=>[sign*(6+7*sin(u*9+side)),sign*(9+8*sin(u*6+side*.6))*sin(3*u),u*h*.85+4];
   (i%3?cyan:pink).stroke(b,f,u=>1.4+4.8*sin(PI*u),X,18);
   if(sign===1)blue.stroke(b,u=>[0,0,(h+55)*u+4],u=>18*sin(PI*u),Y,18)
  }
  pins.glint(b,[0,0,8],21)
 }
 const fall=t=>fade(t,56,at-147,at+36,at+215);
 blue.light(r,'Nib','697cf9',t=>.61*fall(t));cyan.light(r,'Nib','76e9ff',fall);pink.light(r,'Nib','febff7',fall);pins.light(r,'Aster','fff3de',t=>fade(t,at-107,at+8,at+64,at+163));
 const splints=new Veil(),trail=new Veil(),leaves=new Mesh();
 const blow=big?1150:at;
 for(let i=0;i<8;i++){
  const a=TAU*i/8+.079*sin(i*5);
  const b=r.bone('Shards'+i,r.root,O,{rot:t=>[0,0,-24+56*ease((t-blow)/617)],scale:t=>{
   const f=.08+ease((t-blow)/405);return [f,f,.09+fade(t,blow,blow+97,blow+235,blow+563)]
  },step:29,times:[blow,blow+62]});
  const T=u=>polar(a+.37*u,33+.89*R*u,(R*.66+91*sin(11*i))*sin(PI*u*.91)+3);
  for(let j=0;j<3;j++){
   const f=u=>add(T(u),polar(a+1.51,19*sin(9*u+j*2),j*8));
   trail.stroke(b,f,u=>(j===0?8:2.5)*sin(PI*u)**.65,polar(a+3,1,.55),24);
   const p=f(.51+j*.12),s=polar(a+j*.48,24,37-19*j);
   leaves.leaf(b,[[...sub(p,s),.1],[...p,7-j],[...add(p,s),.2]],polar(a,1,-1),j===0?C.amethyst:C.iris,C.moon,6);
   splints.glint(b,p,14-j)
  }
 }
 const shed=t=>fade(t,blow,blow+73,blow+217,blow+594);
 temper(r,leaves,t=>.73*shed(t));trail.light(r,'Nib','adabff',shed);splints.light(r,'Aster','e8fbff',shed);
 if(!big)return;
 const guard=new Mesh(),light=new Veil(),warps=new Veil(),jewels=new Veil();
 const hilt=r.m.Bones.find(b=>b.Name==='Qingming').ObjectId;
 const unfold=t=>fade(t,578,828,1287,1548),atGuard=[0,0,368];
 for(let s of [-1,1]){
  for(let j=0;j<4;j++){
   const b=r.bone('GlassFan'+s+'_'+j,hilt,atGuard,{rot:t=>[
    s*((-41+8*j)*(1-S(t,612+j*37,967))+29*bell(t,1134,48)-13*bell(t,1251+j*22,78)+61*S(t,1335,1560)),
    s*11*sin(t*.009+j),s*(28+j*11)*cos(j+t*.006)],step:34,times:[1113,1150,1261]});
   const k=1-.132*j;
   const ctrl=[[0,9*s,357,3],[13*k,68*s*k,364-j*3,11-1.4*j],[22*k,126*s*k,408-29*j,8],[0,201*s*k,451-j*61,.1]];
   guard.leaf(b,ctrl,X,j%2?C.iris:C.amethyst,C.gold,14);
   const line=u=>tip(ctrl,u);
   light.stroke(b,u=>add(line(u),[4,0,5]),u=>2.8*sin(PI*u)**.47,X,24);
   warps.stroke(b,line,u=>19*sin(u*PI)**.64,X,24);jewels.glint(b,line(.82),15-j)
  }
  const blade=u=>[s*14*sin(PI*u*.94),s*16*sin(PI*u*.87),u*348+2];
  warps.stroke(hilt,blade,u=>21*sin(PI*u)**.67,X,26);light.stroke(hilt,blade,u=>3.2*sin(PI*u)**.65,X,30)
 }
 temper(r,guard,t=>.96*unfold(t));light.light(r,'Nib','fff2cb',unfold);warps.light(r,'Nib','8bb8ff',unfold);jewels.light(r,'Aster','ffcfed',unfold);
 // Four independent sheets shear under the sword. Keep the blade itself still
 // through the contact hold, so the white cutting edge is never doubled.
 for(let i=0;i<4;i++){
  const m=new Veil(),edges=new Veil(),a=PI*.5*i+.3;
  const b=r.bone('Squall'+i,r.root,O,{rot:t=>[0,0,35+94*ease((t-90)/1120)],scale:t=>1-.81*S(t,929,1173),step:43});
  const p=(u,v)=>polar(a+2.5*u+.28*v,R*(.93-.67*u+.24*(v-.5)),11+(115+38*cos(a))*sin(u*PI)*sin(v*PI*.84));
  m.grid(b,p,34,8);edges.stroke(b,u=>p(u,.64),u=>5*sin(PI*u),Z,32);
  const wind=t=>fade(t,176+i*72,559+i*34,909,1189);
  m.light(r,'Foam',i%2?'838bfa':'51b6ec',wind);edges.light(r,'Nib','f4cfff',wind)
 }
}
Object.assign(module.exports,{twin,cut,verdict});

// W retains all nine UV islands shared with the playable form. Add movement
// to the authored ribbon rig instead of attaching another image to the clone.
module.exports.drift=function(r){
 for(const [i,name] of ['RibbonL','RibbonR','PlumeTip','Hem'].entries()){
  const b=r.m.Bones.find(q=>q.Name===name),s=i===1?-1:1;
  const amp=[13,13,7,3][i],v=t=>fade(t,0,105+i*27,205+i*23,498);
  b.Translation=r.track(t=>[-amp*.32*v(t),s*amp*.45*sin(t*.018-.43*i)*v(t),amp*.61*cos(t*.02-.69*i)*v(t)],'p',O,23);
 }
};
