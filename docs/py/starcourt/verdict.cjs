// Share the playable map's existing, engraved blade between the cancellable
// 700 ms anticipation and the impact. Only the latter produces debris.
'use strict';
const {fs,path,source,war,bin,effect,assert,O,X,Y,Z,PI,TAU,Mesh,mats:C,add,sub,mul,polar,min,max,sin,cos,sat,mix,spline,fade,S,bell,abs,weight}=require('./mesh.cjs');
const {Veil,ease,sprites}=require('./vellum.cjs');
const {temper,crest}=require('./legends.cjs');
function descent(){
 const r=effect('SC_DawnBlade',714,424,1101);
 const old=war.parseMDX(bin(fs.readFileSync(path.join(source,'wave/vfx/H019_Judgement.mdx'))));
 const tilt=t=>1-S(t,303,669);
 const b=r.bone('Sword',null,O,{
  move:t=>[0,0,4+415*(1-sat((t-381)/319)**2.73)+58*sin(PI*S(t,0,448))],
  rot:t=>[0,-7*tilt(t),73*tilt(t)],scale:t=>[.34+.66*S(t,67,357),.34+.66*S(t,67,357),1],
  step:22,times:[381,550,622,663,685,700,713]});
 // Use the exact base geometry and UV coordinates. No additional model
 // file dependencies at run time, and no separate retopology of the blade.
 for(let i of [5,6]){
  const g=old.Geosets[i],m=new Mesh();
  assert(g.Groups.length===1&&old.Nodes[g.Groups[0][0]].Name==='Sword');
  const layer=old.Materials[g.MaterialID].Layers[0],tex=old.Textures[layer.TextureID].Image;
  m.v=Array.from(g.Vertices);m.ids=Array(m.v.length/3).fill(b);
  m.faces=Array.from(g.Faces);m.uv=Array.from(g.TVertices[0]);
  const alpha=[[0,0],[111,.31],[248,1],[509,1],[699,1],[711,1],[714,0]];
  if(i===5)r.solid(m,alpha,{tex});
  else r.layer(m,{tex,alpha,color:'4a4a4a'})
 }
 const glow=new Veil(),edge=new Veil(),stars=new Veil(),sigils=new Mesh();
 // A single handle owns the warning and blade together. The outer edge
 // never moves. A second set of hands converges at 700 ms.
 const rim=new Mesh(),orbit=new Veil(),ridge=new Veil(),starsOfLight=new Veil();
 const floor=r.bone('Reach'),closing=r.bone('Hours',null,O,{
  rot:t=>[0,0,33*S(t,0,525)],scale:t=>{const w=1-.85*S(t,61,695);return [w,w,1]},step:29});
 for(let i=0;i<12;i++){
  const a=i*TAU/12,axis=polar(a+1.57,1,0),d=polar(a,1,0);
  const f=u=>polar(a+.47*u,417,16);
  rim.pipe(floor,f,()=>3.7,C.steel,17,5);
  orbit.stroke(floor,f,u=>13*sin(PI*u)**.41,Z,24);
  ridge.stroke(floor,u=>polar(a+.47*u,418,19),3.3,Z,19);
  const p=polar(a,403,18);
  rim.gem(floor,p,mul(axis,8),mul(d,16),[0,0,14],C.gold);
  starsOfLight.glint(floor,p,i%3?17:29);
  for(let s of [-1,1]){
   const f=u=>polar(a+.131*u*s,314+69*u,14+21*sin(u*PI));
   ridge.stroke(closing,f,u=>6*sin(PI*u)**.71,Z,11);
   orbit.stroke(closing,f,u=>13*sin(PI*u)**.71,Z,11)
  }
  if(i%3===0){
   const c=[[...p,1],[...polar(a+.14,365,81),18],[...polar(a+.31,311,122),.06]];
   rim.leaf(floor,c,axis,C.moon,C.gold,11)
  }
 }
 const telegraph=[[0,.61],[83,.92],[555,.96],[698,1],[713,0]];
 temper(r,rim,telegraph);orbit.light(r,'Nib','388cff',telegraph);ridge.light(r,'Nib','a6eeff',telegraph);
 starsOfLight.light(r,'Aster','ffea91',telegraph);
 for(let i=0;i<6;i++){
  const a=i*TAU/6;
  const j=r.bone('Hymn'+i,b,O,{rot:t=>[0,0,37*ease(t/637)],scale:t=>{
   const f=1.33-.94*S(t,329,691);return [f,f,1]
  },step:35});
  const f=u=>polar(a+1.33*u,39+57*sin(PI*u),17+u*349);
  glow.stroke(j,f,u=>13*sin(PI*u),polar(a,1,.23),24);
  edge.stroke(j,u=>add(f(u),polar(a+1.7,7*sin(7*u+i),0)),u=>1.5*sin(u*PI)**.47,polar(a,1,.32),24);
  for(let k=0;k<4;k++){
   const p=f(.18+k*.196);
   if(k===1)sigils.gem(j,p,[4,0,0],[0,4,0],[0,0,13],C.gold);
   stars.glint(j,p,k===1?19:8)
  }
 }
 const fall=t=>fade(t,61,309,592,712);
 glow.light(r,'Nib','60baff',fall);edge.light(r,'Nib','ffecbb',fall);stars.light(r,'Aster','fffae7',fall);
 temper(r,sigils,fall);
 // A narrowing cone ahead of the point is readable at low and high angles.
 const wind=new Veil(),rays=new Veil();
 const root=r.bone('VanishingPoint',null,O,{scale:t=>[1,1,.17+.86*fade(t,91,314,584,706)]});
 for(let k=0;k<10;k++){
  const a=TAU*k/10,f=u=>polar(a+.23*u,21+u*u*146,7+412*u);
  wind.stroke(root,f,u=>11*sin(PI*u)**.73,polar(a,1,.3),26);
  rays.stroke(root,f,u=>2.32*sin(PI*u)**.46,polar(a,1,.3),25)
 }
 wind.light(r,'Nib','84d7ff',t=>.69*fall(t));rays.light(r,'Nib','fff3cc',fall);
 sprites(r,'Aster',128,518,23,[0,0,39],['ffeca4','74bfff','365aaf'],{speed:216,gravity:-52,width:233,length:208,latitude:53,sizes:[6,14,2]});
 return r
}
function impact(r){
 const steel=r.m.Bones.find(b=>b.Name==='Sword'),b=steel.ObjectId;
 // At zero the visual and gameplay impacts coincide. A small damped tilt
 // follows contact, then the sword evaporates from the hilt down.
 steel.Translation=r.track(t=>[0,0,4+6*bell(t,163,51)+57*S(t,836,1170)],'p',O,23);
 steel.Rotation=r.track(t=>[2.24*sin(.037*t)*Math.exp(-t/152),.94*sin(.035*t)*Math.exp(-t/124),7*S(t,146,584)-11*S(t,701,1098)],'ang',O,21);
 steel.Scaling=r.track(t=>{
  const s=(1+.08*bell(t,92,46))*(1-.974*S(t,861,1127));
  return [s,s,1-.21*S(t,912,1151)]
 },'s',1,33);
 r.m.GeosetAnims.find(g=>g.GeosetId===5).Alpha.Keys[0].Vector[0]=1;
 const gold=new Mesh(),halo=new Veil(),trim=new Veil(),shards=new Mesh(),stars=new Veil(),wing=new Veil();
 const tipFlash=new Veil();
 tipFlash.glint(r.root,[0,0,11],109);
 tipFlash.light(r,'Aster','fff4d3',[[0,1],[25,.91],[61,.61],[117,0]]);
 const step=312;
 for(let side of [-1,1]){
  for(let i=0;i<6;i++){
   const k=1-.086*i,at=15*i,root=[25*side,0,step];
   const j=r.bone('Vow'+side+'_'+i,b,root,{
    rot:t=>[9*sin(t*.012+i),side*(47*(1-S(t,at,178+at))-10*bell(t,289+at,125)+59*S(t,717,1028)),
     side*(9+10*cos(.0051*t+i))],scale:t=>.07+1.01*S(t,at,157+at)-.94*S(t,656+at,1089+at),step:37});
   const f=(u,v=0)=>[side*(26+(263*k)*u),16+12*sin(u*4.4+i)+v,step+37*sin(PI*u)+u*(153-44*i)+47*u**3];
   const ctrl=Array.from({length:8},(_,q)=>[...f(q/7),.16+(13+2*k)*sin(q*PI/7)**.74]);
   gold.leaf(j,ctrl,Y,i%2?C.moon:C.snow,C.gold,18);
   const line=u=>add(f(u,-4),[0,0,4*sin(PI*u)]);
   halo.stroke(j,line,u=>17*sin(PI*u)**.63,Y,28);
   trim.stroke(j,line,u=>2.91*sin(PI*u)**.63,Y,28);
   for(let k=0;k<8;k++){
    const a=.26+.08*k;
    trim.stroke(j,u=>add(line(a+.15*u),[0,0,-u*18]),u=>1.13*sin(u*PI),Y,7)
   }
   stars.glint(j,line(.83),14);
   if(i%2)wing.grid(j,(u,v)=>add(f(u,v*16),[0,0,-79*v*sin(PI*u)]),20,6)
  }
 }
 const burn=t=>fade(t,0,107,597,987);
 temper(r,gold,burn);halo.light(r,'Nib','73ceff',burn);trim.light(r,'Nib','fff4b2',burn);
 stars.light(r,'Aster','fff2a6',burn);wing.light(r,'Foam','8bc4ff',burn);
 const shaft=new Veil();
 for(let i=0;i<13;i++){
  const a=TAU*i/13+.083*sin(13*i),p=polar(a,237,40);
  const b=r.bone('Cornice'+i,r.root,p,{rot:t=>[41*sin(t*.011+i),22*cos(t*.013+i),12*cos(t*.006+i)],move:t=>polar(a,81*ease(t/513),117*bell(t,169+i*13,155)-34*S(t,205,637)),step:36});
  const w=polar(a+1.57,1,.07);
  shards.leaf(b,[[...sub(p,polar(a,34,48)),.04],[...p,8],[...add(p,polar(a,57,57)),.1]],w,C.steel,C.gold,8);
  shaft.stroke(b,u=>add(p,polar(a,79*(u-.43),91*(u-.53))),u=>3*sin(PI*u),w,14)
 }
 temper(r,shards,t=>fade(t,43,122,299,735));shaft.light(r,'Nib','ffefb5',t=>fade(t,32,144,368,744));
 crest(r,'Thunder',411,104,7,581,'6abbff',.45,.23)
}
module.exports={descent,impact};

function lance(r,name){
 const b=0,returning=name.endsWith('Return');
 const body=new Mesh(),flare=new Veil(),border=new Veil(),dust=new Veil();
 for(let i=0;i<4;i++){
  const a=TAU*i/4,normal=[0,cos(a),sin(a)];
  const j=r.bone('Gild'+i,b,[610,0,46],{rot:t=>[(returning?-1:1)*124*ease(t/367),0,0],step:28});
  const curve=u=>[249+401*u,(13+32*sin(PI*u))*cos(a+u*2.1),47+(9+15*sin(PI*u))*sin(a+u*2.1)];
  const ctrl=Array.from({length:6},(_,k)=>[...curve(.54+.086*k),.1+5.7*sin(k*PI/5)]);
  body.leaf(j,ctrl,normal,i%2?C.snow:C.moon,C.gold,10);
  flare.stroke(j,curve,u=>9*sin(PI*u)**.61,normal,27);border.stroke(j,u=>add(curve(u),mul(normal,4*sin(u*8))),u=>2.1*sin(PI*u)**.67,Z,31);
  for(let k=0;k<7;k++)dust.glint(j,curve(.23+.12*k),8-.47*k)
 }
 const show=(t,u)=>fade(u,0,.107,.43,.82);
 temper(r,body,show);flare.light(r,'Nib',returning?'ebb24c':'59acff',show);
 border.light(r,'Nib','fff2b3',show);dust.light(r,'Aster','fff3c3',show)
}
module.exports.lance=lance;
