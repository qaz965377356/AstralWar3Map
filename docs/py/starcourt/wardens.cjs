/** Cast-time silhouettes for the first three adventurers. Coordinates refer
 * to the gameplay plane. Short streaks are separate from the opaque plates. */
'use strict';
const {Mesh,effect,mats:C,PI,TAU,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,smooth,S,bell,fade,spline,weight,hypot}=require('./mesh.cjs');
const GOLD='ffd67c',ICE='8cecff',PEARL='fff5cd',AZURE='40c5ff';
function local(a,o=O,s=1,lean=0) {
 const x=polar(a,s,0),y=polar(a+PI/2,s,0);
 return (u,v,z)=>add(o,add(mul(x,u),add(mul(y,v+z*lean),[0,0,z*s])))
}
function starMesh(m,b,p,x,h,d,c,phase=0) {
 const a=p(0,-d,0),q=p(0,.58*d,0);
 for(let j=0;j<8;j++){
  const v=k=>{
   const t=phase+PI*k/4,i=k%2?.32:1;
   return p(x*sin(t)*i,0,h*cos(t)*i)
  };
  m.sheet(b,[a,v(j),v(j+1)],c,[.93,j%2?.55:1,j%2?.87:.24]);
  m.sheet(b,[q,v(j+1),v(j)],c,[.18,.56,.45])
 }
}
function plate(stack,b,make,highlight){
 const {frame,metal,pane,crest,strike,pearl}=stack;
 const point=(x,y,z)=>make(x,y,z+121);
 const shell=[[0,-117],[48,-56],[81,23],[89,99],[45,84],[0,122],[-45,84],[-89,99],[-81,23],[-48,-56]];
 const P=(i,k,d)=>point(shell[i][0]*k,d,shell[i][1]*k);
 const sets=[[1,6],[1,-7],[.91,-14],[.875,-11],[.807,-14],[.79,-10],[.44,-22],[.002,-33]];
 const c=[C.ink,C.gold,C.ink,C.dawn,C.onyx,C.sea,C.ink];
 for(let i=0;i<shell.length;i++){
  const j=(i+1)%shell.length;
  frame.sheet(b,[P(i,1,6),P(j,1,6),point(0,23,0)],C.ink,[.45,.61,.23]);
  for(let s=0;s<sets.length-1;s++){
   const R=(i,a)=>P(i,...sets[a]);
   const M=s<5?frame:pane;
   const mat=highlight&&s===6?C.sea:c[s];
   const t=.72+.19*cos(1.87*i+2.51*s);
   M.sheet(b,[R(i,s),R(j,s),R(j,s+1),R(i,s+1)],mat,[t,t*.75,t*.51,s===6?.15:.92])
  }
  if(i%3){
   const p0=P(i,.935,-15),p1=P(j,.935,-15);
   strike.band(b,u=>add(mul(p0,1-u),mul(p1,u)),3.4,[0,-1,.47],'line',6)
  }
 }
 for(const sign of [-1,1]){
  const p=(x,y,z,w)=>[...point(sign*x,y,z),w];
  metal.leaf(b,[p(1,-25,-98,.15),p(17,-28,-51,6),p(36,-31,-21,9),
   p(39,-29,9,5),p(72,-19,47,.1)],[0,-1,.45],C.ink,C.gold,9);
  for(let j=0;j<3;j++){
   const ctrl=[p(8+j*4,-39,-4-13*j,1),p(29+j*5,-35,21-17*j,8),p(55,-26,37-18*j,6),
     p(84-j*4,-18,71-23*j,.14)];
   crest.leaf(b,ctrl,[0,-1,.31],highlight?C.dawn:C.steel,C.gold,6)
  }
  const boss=point(67*sign,-18,67);
  crest.gem(b,boss,[7,0,0],[0,6,0],[0,0,14],C.dawn);
 }
 starMesh(crest,b,(x,y,z)=>point(x,y-46,z+14),42,84,14,C.gold);
 starMesh(crest,b,(x,y,z)=>point(x,y-62,z+17),23,54,9,highlight?C.mint:C.moon);
 pearl.star(b,point(0,-71,21),34);
 strike.band(b,u=>point(0,-69,79-151*u),u=>7*sin(PI*u),[0,-1,.41],'blade',14)
}
function kit(){
 return Object.fromEntries('metal frame pane crest strike pearl'.split(' ').map(tag=>[tag,new Mesh()]))
}
function mount(r,s,A,L){
 r.solid(s.frame,A);r.solid(s.pane,A);r.solid(s.metal,A);r.solid(s.crest,A);
 r.glow(s.strike,GOLD,L);r.glow(s.pearl,ICE,L)
}
function rampart(){
 const r=effect('SC_Rampart',2250,735,632,false,-219);
 const armor=kit(),dust=new Mesh(),banner=new Mesh(),strings=new Mesh(),
       rays=new Mesh(),flash=new Mesh(),shards=new Mesh();
 const base=r.bone('Keep');
 const opening=t=>fade(t,0,153,1475,2181);
 for(let j=-3;j<=3;j++){
  const k=abs(j),s=j<0?-1:1,a=j*.398;
  const center=[509*sin(a),441*cos(a)-111,16];
  const scale=[1.34,1.09,.94,.83][k],delay=k*121;
  const p=local(-a,center,scale,.24);
  const gate=r.bone('Gate'+(j+3),base,center,{
   move:t=>[s*31*(1-S(t,delay,delay+250)),47*(1-S(t,delay,194+delay)),
    -189*(1-S(t,delay,delay+144))+24*bell(t,delay+154,34)-8*bell(t,delay+218,42)
     +5*cos(t*.011+j)-109*S(t,1654+k*61,2080+k*26)],
   rot:t=>[-48*(1-S(t,delay,delay+157))+3*cos(t*.009+j),
    s*13*(1-S(t,delay,259+delay)),s*67*(1-S(t,delay,delay+226))-s*27*S(t,1613,2084)],
   scale:t=>.01+1.01*fade(t,delay,delay+102,1551+k*85,1975+k*62)+.041*bell(t,722,39),step:68,
   times:[delay,delay+69,delay+167,delay+213,721,1551+k*85,1975+k*62]});
  plate(armor,gate,p,!k);
  for(let i=0;i<3;i++){
   const o=p(54*(i-1),7,47);
   const pin=r.bone('Stake'+(3+j)+'_'+i,gate,o,{
    scale:t=>[1,1,.021+fade(t,437+delay,779+delay,1459,1814)],step:92});
   const wp=(x,y,z)=>p(53*(i-1)+x,y,z);
   const H=i===1?342:277;
   armor.metal.pipe(pin,u=>wp(0,13,26+(H-66)*u),4,C.gold,5,5);
   armor.metal.gem(pin,wp(0,13,H-48),[13,0,0],[0,12,0],[0,0,61],C.dawn);
   strings.band(pin,u=>wp(0,13,H-133+u*176),u=>9*sin(PI*u),[0,-1,.38],'blade',9)
  }
  const hit=r.bone('Clap'+(j+3),base,center,{
   scale:t=>.01+fade(t,delay+73,delay+163,delay+232,delay+371),step:45});
  flash.star(hit,p(0,-34,38),99);
  for(let i=0;i<6;i++){
   const t=i*TAU/6;
   dust.band(hit,u=>add(center,polar(t,17+144*u,12+46*sin(u*PI))),u=>14*sin(PI*u),Z,'blade',8);
   shards.gem(hit,add(center,polar(t,94,36+16*(i%2))),polar(t,19,7),polar(t+PI/2,6,0),[0,0,9],i%3?C.steel:C.gold)
  }
 }

// Pair of cloth streamers. Successive joints lag half a billow behind the clasp.
 for(const s of [-1,1]){
  const side=s<0?'L':'R',bones=[];
  const path=u=>[s*(109+497*u),461-337*u*u+53*sin(8*u),326-148*u+44*sin(9*u)];
  for(let j=0;j<7;j++){
   const home=path(j/6);
   bones.push(r.bone('Cloth'+side+j,base,home,{
    move:t=>[0,34*sin(t*.008-j*.53),-18*cos(t*.013-j*.77)],
    scale:t=>.015+fade(t,255+46*j,572+41*j,1543,2014),
    rot:t=>[29*sin(t*.0064-j*.61),0,0],step:81}))
  }
  for(let k=0;k<2;k++){
   const id=u=>weight(bones,u);
   const arc=u=>add(path(u),[0,0,-k*(21+34*u)]);
   const twist=u=>[0,-.7-.21*sin(u*9),.75];
   const w=u=>(k===0?17:7)*(.16+sin(u*PI)**.61);
   banner.band(id,arc,w,twist,k?C.gold:C.sea,37,(u,j)=>.42+.38*sin(24*u+1.4*j)+.14*j);
   strings.band(id,arc,u=>6*sin(u*PI),twist,'line',35)
  }
  const raise=r.bone('Herald'+side,base,[0,111,99],{
   scale:t=>.04+fade(t,478,912,1298,1901),rot:t=>[2,0,s*(27-49*S(t,464,1610))],step:51});
  for(let i=0;i<6;i++){
   let a=(s<0?PI:0)+s*TAU*(.127-i*.039);
   const blade=u=>polar(a+s*(.18+.04*i)*u,47+(303+17*i)*u,29+(197+41*i)*u*u);
   rays.band(raise,blade,u=>(9+4*(i%3))*sin(PI*u)**.82,Z,'blade',14);
   if(i%2===0)strings.band(raise,blade,u=>4*sin(PI*u),Z,'line',12)
  }
 }
 const on=[[0,.01],[45,1],[2123,1],[2203,0]];
 mount(r,armor,on,t=>opening(t)*(.41+.44*bell(t,721,119)+.28*bell(t,1509,134)));
 r.solid(banner,[[0,0],[277,0],[450,1],[1774,1],[2025,0]]);
 r.solid(shards,[[0,.06],[87,1],[701,1],[810,0]]);
 r.glow(dust,ICE,[[0,0],[113,1],[721,.71],[818,0]]);
 r.glow(rays,AZURE,[[0,0],[424,0],[890,.67],[1379,.26],[1781,0]]);
 r.glow(strings,GOLD,[[0,0],[376,0],[801,.71],[1704,.49],[2008,0]]);
 r.glow(flash,PEARL,[[0,0],[87,.97],[533,1],[711,0]]);
 for(const s of [-1,1])r.burst(773,15,1021,[s*246,192,177],['ffffff','d0f7ff','ecad51'],{speed:146,width:319,length:87,gravity:126,sizes:[6,12,1],tile:4});
 r.burst(570,24,954,[0,231,195],['fffad7','ffc276','fd9726'],{speed:168,width:710,length:156,gravity:151,sizes:[4,11,1]});
 return r
}
module.exports={Rampart:rampart};

Object.defineProperties(module.exports,{kit:{value:kit},plate:{value:plate},mount:{value:mount}});
