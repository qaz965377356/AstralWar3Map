// World-space relief for the optional encounter. Preserve the user's imported
// bones, coordinate systems, authored start times and impact schedule.
'use strict';
const {X,Y,Z,O,TAU,PI,Mesh,mats:C,polar,add,mul,abs,max,min,cos,sin,fade,S,bell,sat,weight}=require('./mesh.cjs');
const {Veil,ease,wind}=require('./vellum.cjs');
const {temper}=require('./legends.cjs');
const maxima={Flash:.37,Aura:.19,Rays:.39,Beam:.64,Corona:.4,GoldRim:.59,
 Pearl:.56,Snow:.58,Irid:.55,Streak:.63,Shade:.56,Blade:.72,Spark:.72,Sigil:.49,Dial:.43,Blast:.38,Shatter:.52};
function chroma(m){
 for(const mat of m.Materials)for(const l of mat.Layers){
  if(l.FilterMode!==4||!l.Alpha?.Keys)continue;
  const tex=m.Textures[l.TextureID]?.Image?.split(/[\\/]/).at(-1).replace(/\.blp$/i,'');
  const top=maxima[tex];
  if(!top)continue;
  const old=max(...l.Alpha.Keys.map(q=>q.Vector[0]));
  if(old<top+1e-5)continue;
  for(const k of l.Alpha.Keys)k.Vector[0]*=top/old
 }
}
function ceremony(r,name){
 chroma(r.m);
 const long=name==='Judgment',night=name==='Nightfall'||name==='NightfallCharge';
 const at={Judgment:1950,Nightfall:1950,NightfallCharge:1950,NightfallImpact:1950,
  Eclipse:1400,Crescent:550,Vortex:1320,Shift:310,Comet:1400,Thorns:740,Rupture:190,Crater:1220}[name];
 const f=t=>fade(t,max(0,at-811),at-32,at+107,at+661);
 const javelin=new Veil(),veins=new Veil(),dust=new Veil(),lacquer=new Mesh();
 const big=night||long||name==='NightfallImpact';
 const R=big?273:name==='Thorns'?258:name==='Comet'?77:179;
 if(night&&name==='Nightfall'){
  // The scarlet lance travels on the negative X extension of the hit.
  for(let i=0;i<6;i++){
   const a=i*TAU/6;
   const b=r.bone('Tip'+i,r.root,O,{rot:t=>[129*S(t,992,2065),0,0],step:65});
   const T=u=>[-1100+1085*u,69*sin(PI*u)*cos(a+u*4),38+114*(1-u)+55*sin(PI*u)*sin(a+u*4)];
   veins.stroke(b,T,u=>3.2*sin(PI*u)**.64,Z,43);
   javelin.stroke(b,T,u=>13*sin(PI*u)**.7,Y,39);
   dust.glint(b,T(.68),17)
  }
 }else{
  const n=big?9:5;
  for(let i=0;i<n;i++){
   const a=i*TAU/n+.11*sin(i*7.1),h=polar(a+PI/2,1,.27),d=polar(a,1,.28);
   const b=r.bone('Bramble'+i,r.root,O,{rot:t=>[0,0,27*ease((t-at+616)/683)-37*S(t,at+60,at+744)],
    scale:t=>{const k=1-.72*S(t,at-230,at+64)+.89*S(t,at+80,at+522);return [k,k,.09+.91*fade(t,at-633,at-133,at+130,at+743)]},step:57});
   const curve=u=>polar(a+.66*u+.11*sin(8*u),R*(.69+.21*sin(5*u)+.03*sin(13*u)),8+R*u*(.73+.31*cos(i*5)));
   const ctrl=Array.from({length:7},(_,j)=>[...curve(j/6),.06+(long?13:8)*sin(PI*j/6)**.58]);
   lacquer.leaf(b,ctrl,d,i%2?C.onyx:C.ruby,C.gold,9);
   veins.stroke(b,curve,u=>2.84*sin(PI*u)**.58,d,19);
   for(let j=0;j<3;j++){
    const p=add(curve(.39+j*.26),mul(h,7*cos(j*7+i)));
    dust.glint(b,p,j===1?14:7);
    lacquer.gem(b,p,mul(h,4),mul(d,3.9),[0,0,9],C.dawn)
   }
   javelin.stroke(b,u=>add(curve(u),mul(h,11*cos(u*12+i))),u=>12*sin(PI*u)**.55,d,21)
  }
 }
 if(lacquer.size)temper(r,lacquer,t=>.84*f(t));
 veins.light(r,'Nib','ffc399',f);dust.light(r,'Aster','ffeeb5',f);javelin.light(r,'Nib','f62965',f);
 if(!long)return;
 // The long beam holds for several pulses. Leave asymmetrical crimson striae
 // on the outside of the shaft instead of filling the circle below it.
 const white=new Veil(),flow=new Veil(),m=new Mesh(),wake=new Veil();
 for(let i=0;i<7;i++){
  const a=i*TAU/7,d=polar(a,1,.27);
  const b=r.bone('Pinion'+i,r.root,O,{rot:t=>[0,0,111*S(t,at-24,at+2723)],scale:t=>{
   const v=.68+.22*cos((t-at)*.011+i)+.18*bell(t,at+136,112);return [v,v,1]
  },step:68});
  const path=u=>polar(a+1.72*u+.124*sin(12*u+i),71+36*sin(13*u+i)+64*u,9+712*u);
  white.stroke(b,path,u=>4*sin(PI*u)**.53,d,47);
  flow.stroke(b,u=>add(path(u),mul(d,9*sin(u*21+i))),u=>18*sin(u*PI),d,43);
  const c=u=>polar(a-1.1*u,61+251*u,12+302*sin(PI*u));
  m.leaf(b,Array.from({length:7},(_,k)=>[...c(k/6),.08+11*sin(PI*k/6)]),d,C.ruby,C.dawn,14);
  wake.stroke(b,c,u=>6*sin(u*PI),d,26)
 }
 const rage=t=>fade(t,at-29,at+96,4291,5035);
 temper(r,m,t=>.91*rage(t));white.light(r,'Nib','ffdac9',rage);flow.light(r,'Nib','df2a52',rage);
 wake.light(r,'Nib','ffba8d',rage)
}
function splinter(r,name){
 const tall=name.endsWith('Tribunal'),fall=name.endsWith('Fallout'),long=tall||fall||name.endsWith('Undertow');
 const R=long?385:name.endsWith('Shatter')?211:246;
 const n=long?11:7;
 const m=new Mesh(),edges=new Veil(),shine=new Veil(),burst=new Veil(),motes=new Veil();
 for(let i=0;i<n;i++){
  const a=i*TAU/n+sin(11*i)*.16,d=polar(a,1,.16),h=polar(a+1.57,1,.19);
  const at=long?(i%3)*.074:0;
  const b=r.bone('Rise'+i,r.root,O,{rot:(t,u)=>[0,0,51*ease(u/.77)],
   scale:(t,u)=>{const s=.08+.96*ease((u-at)/(long?.31:.38));return [s,s,.11+fade(u,at,at+.11,.36,.701)]},step:51});
  const f=(u,w=0)=>polar(a+.55*u+.16*w,R*(.23+.73*u+.14*sin(5*u+i)),11+R*.68*sin(2.51*u)+29*w*u);
  const points=Array.from({length:7},(_,k)=>[...f(k/6),.08+(long?12:7)*sin(PI*k/6)**.69]);
  m.leaf(b,points,d,C.ruby,i%3?C.red:C.dawn,12);
  for(let j of [-1,1]){
   edges.stroke(b,u=>f(u,j*.38),u=>2.6*sin(PI*u)**.45,h,24);
   shine.stroke(b,u=>f(u,j*.71),u=>14*sin(PI*u)**.67,d,24);
   const p=f(.63,j);
   motes.glint(b,p,21);m.gem(b,p,mul(h,6),mul(d,5),[0,0,11],C.dawn)
  }
  if(i%2===0)burst.grid(b,(u,v)=>f(u,2*v-1),19,6)
 }
 const env=(t,u)=>fade(u,0,.097,.37,.767);
 temper(r,m,env);edges.light(r,'Nib','ffe9bd',env);shine.light(r,'Nib','ff2474',env);
 motes.light(r,'Aster','ffe5cb',env);burst.light(r,'Foam','d13565',env)
}
module.exports={ceremony,splinter};
