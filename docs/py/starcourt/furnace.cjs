// The charge and the discharge use the same six shutters and local +X axis.
// The moving carrier can leave while the fixed emitter completes its cycle.
'use strict';
const {O,X,Y,Z,PI,TAU,Mesh,mats:C,add,sub,mul,polar,min,max,sin,cos,sat,mix,spline,fade,S,bell,abs,weight}=require('./mesh.cjs');
const {Veil,ease}=require('./vellum.cjs');
const {temper,crest}=require('./legends.cjs');
const T=(ctrl,u)=>spline(ctrl,u).slice(0,3);
function iris(r,charge){
 const origin=charge?[106,0,122]:O;
 const q=(a,h,x)=>add(origin,[x,h*cos(a),h*sin(a)]);
 const hot=new Veil(),frames=new Mesh(),onset=new Veil(),pin=new Veil(),flare=new Veil(),edge=new Veil();
 const spin=r.bone('Chamber',r.root,origin,{rot:t=>[
  charge?12+169*ease(t/1386)+124*S(t,935,2194):305+58*S(t,0,594),0,0],
  scale:t=>{
   const f=charge?.065+1.07*ease(t/835)+.23*S(t,987,1615)-.41*S(t,1721,2252):
    .955+.24*bell(t,99,79)-1.13*S(t,157,573);
   return [.58+f*.44,f,f]
  },step:43});
 const show=charge?t=>fade(t,0,207,2347,2350):t=>fade(t,-22,18,191,491);
 for(let i=0;i<6;i++){
  const a=i*TAU/6+.17,axis=[0,-sin(a),cos(a)],d=[0,cos(a),sin(a)];
  const pivot=q(a,63,-13);
  const b=r.bone('FiringPin'+i,spin,pivot,{move:t=>{
   const l=charge?21*sin(PI*sat((t-i*44)/1322))-21*S(t,1536,2283):-21+58*ease(t/413);
   return [charge?11*cos(.003*t+i*3.14)+36*S(t,1508,2259):35-95*ease(t/349),l*d[1],l*d[2]]
  },rot:t=>{
   const incline=charge?(-27+25*S(t,i*48,903)+14*S(t,1496,2053)):12-44*S(t,0,365);
   return [charge?16-26*S(t,1633,2298):-10+36*S(t,26,364),axis[1]*incline,axis[2]*incline]
  },step:46});
  const f=(u,v=0)=>q(a+.22*sin(PI*u)+v*.14,37+78*sin(u*2.63)+4*v,-89+157*u);
  const mid=Array.from({length:8},(_,j)=>[...f(j/7),.06+13.7*sin(PI*j/7)**.53]);
  frames.leaf(b,mid,d,C.onyx,C.gold,14);
  frames.pipe(b,u=>f(u,-.62),u=>2.1*sin(PI*u)**.54,C.flame,13,5);
  const latch=q(a+.21,119,7);
  frames.gem(b,latch,mul(axis,8),[17,0,0],mul(d,7),C.gold);
  pin.glint(b,latch,16);
  for(let sign of [-1,1])edge.stroke(b,u=>f(u,sign),u=>2.2*sin(PI*u),d,24);
  const c=u=>q(a+u*.82,69+2*sin(u*6),36);
  frames.pipe(b,c,u=>2.7*sin(PI*u),C.dawn,13,4);
  hot.stroke(b,c,u=>9*sin(PI*u),X,18);
  onset.stroke(b,u=>f(u),u=>16*sin(u*PI),d,25);
  const arc=u=>q(a+u*.99,143-54*u,-113+259*u);
  flare.stroke(b,arc,u=>4*sin(PI*u)**.6,X,21)
 }
 temper(r,frames,show);hot.light(r,'Nib','fff084',show);
 onset.light(r,'Nib','ff5929',t=>.75*show(t));edge.light(r,'Nib','fff4a9',show);
 pin.light(r,'Aster','ffd698',show);flare.light(r,'Nib','fb782a',show);
 if(!charge)return;
 // Layered inward streaks collapse in three unequal beats. Each spark
 // accelerates on a curve while the shutter locks into the firing angle.
 for(const [k,lo,hi] of [[0,74,971],[1,587,1766],[2,1398,2327]]){
  const rays=new Veil(),sparks=new Veil(),light=new Veil(),m=new Mesh();
  for(let i=0;i<12;i++){
   const a=i*TAU/12+1.49*k+.11*sin(i*33),dx=(i%2?-158:224)+71*sin(a*3);
   const time=t=>sat((t-lo-i*7)/(hi-lo-82));
   const b=r.bone('Intake'+k+'_'+i,r.root,origin,{
    scale:t=>.023+.97*(1-time(t)**2.63),rot:t=>[36*ease(time(t))+59*time(t)**2,0,0],step:78,times:[lo,hi]});
   const arc=u=>q(a+.65*u+.088*sin(6*u+i),29+(151+45*sin(a*5))*u,dx*u);
   const p=arc(.79);
   const side=[0,-sin(a),cos(a)];
   m.gem(b,p,[7,0,0],mul(side,4),[0,6*cos(a),6*sin(a)],i%3?C.flame:C.gold);
   rays.stroke(b,arc,u=>(k===2?4.4:2.5)*sin(PI*u)**.65,side,24);
   light.stroke(b,arc,u=>(k===2?16:8)*sin(PI*u)**.75,side,24);
   for(let j=0;j<3;j++)sparks.glint(b,add(arc(.38+.25*j),mul(side,9*sin(12*j+a))),j===2?17:8)
  }
  const env=t=>fade(t,lo,lo+279,hi-68,hi);
  rays.light(r,'Nib','ffe286',env);light.light(r,'Nib','fc4317',t=>.73*env(t));sparks.light(r,'Aster','fff9ac',env);temper(r,m,env)
 }
}
function rail(r,name){
 const heavy=name.endsWith('Sunfire'),d=heavy?1060:810,R=heavy?89:40;
 if(heavy)iris(r,false);
 const flame=new Veil(),edge=new Veil(),hot=new Veil(),embers=new Veil(),whorl=new Veil(),core=new Mesh();
 for(let i=0;i<(heavy?7:4);i++){
  const a=TAU*i/(heavy?7:4),side=[0,cos(a),sin(a)],W=heavy?1:.71;
  const root=r.bone('Filament'+i,r.root,O,{rot:(t,u)=>[8*sin(23*u+a)+74*ease(u*1.7),0,0],
   scale:(t,u)=>{const w=.07+fade(u,-.12,.12,.29,.72);return [1,w,w]},step:19});
  const parts=Array.from({length:6},(_,j)=>r.bone('Strand'+i+'_'+j,root,[j*d/5,0,0],{
   move:(t,u)=>[0,9*W*sin(34*u-1.41*j+i),10*W*cos(32*u-1.72*j+.7*i)],step:heavy?32:27}));
  const bind=u=>weight(parts,u),angle=u=>a+u*5.3+.12*sin(21*u+i);
  const p=(u,v=0)=>{
   const w=angle(u)+v*.48,rad=R*(.71+.19*cos(7*u+a)+.1*sin(31*u-a)+.28*v)*(.21+.79*sin(PI*u)**.51);
   return [19+(d-43)*u,rad*cos(w),rad*sin(w)]
  };
  const taper=u=>sin(PI*u)**.57;
  const n=u=>[0,cos(angle(u)),sin(angle(u))];
  edge.stroke(bind,u=>p(u,.07*sin(23*u)),u=>W*(2+1.62*cos(19*u+i))*taper(u),n,63);
  flame.stroke(bind,u=>p(u),u=>W*(14+7*sin(u*14+a))*taper(u),n,53);
  if(i%2===0)whorl.grid(bind,(u,v)=>p(u,v-.53),41,6);
  for(let j=1;j<16;j++){
   const u=(j+.4*cos(6*j+i))/17;
   const q=add(p(u,.71),mul(n(u),16*cos(i+j)));
   embers.glint(bind(u),q,j%6===0?14:4+2*sin(j*13));
   if(j%4===0)core.gem(bind(u),q,[9,0,0],mul(n(u),1.6),[0,1.4,2],C.flame)
  }
  if(i>2)continue;
  const f=u=>[9+(d-20)*u,9*W*cos(9*u+a),9*W*sin(11*u+a)];
  hot.stroke(root,f,u=>W*(7+5*sin(7*u))*taper(u),side,52);
  core.pipe(root,f,u=>W*3.34*taper(u),C.dawn,42,5)
 }
 const env=(t,u)=>fade(u,-.054,.054,.26,.74),rim=(t,u)=>fade(u,-.04,.082,.22,.57);
 temper(r,core,rim);flame.light(r,'Nib','fc5615',env);hot.light(r,'Nib','fff8ba',rim);
 edge.light(r,'Nib','ffd86c',env);embers.light(r,'Aster','ffd286',(t,u)=>fade(u,.025,.18,.48,.87));
 whorl.light(r,'Foam','ff8c39',(t,u)=>.84*env(t,u))
}
module.exports={rail,iris};

function ash(r,name){
 const axe=name.endsWith('Axe'),mark=name.endsWith('Brand'),flare=name.endsWith('Rekindle');
 const ash=new Mesh(),light=new Veil(),ember=new Veil(),heat=new Veil(),fire=new Veil(),d=r.duration;
 const R=axe?284:flare?117:mark?254:239,N=axe?6:flare?4:8;
 for(let i=0;i<N;i++){
  const a=axe?-.95+i*.35:TAU*i/N,at=d*.061*(i%3),p=polar(a,R,19);
  const b=r.bone('Flint'+i,axe?1:r.root,p,{
   move:(t,u)=>polar(a,mark?-94*S(u,0,.96):flare?17*sin(u*PI):-46+73*ease(u/.46),mark?4+8*sin(u*PI):(axe?44:110)*sin(PI*sat(u*1.33))),
   rot:(t,u)=>[9*sin(u*9+a),18*cos(u*7+a),31*S(u,.22,.683)],step:41});
  const f=u=>polar(a+(axe?.46:mark?.71:.43)*u,R*(.65+.37*u),12+(mark?44:axe?112:145)*sin(PI*u)**.87);
  heat.stroke(b,f,u=>(mark?11:29)*sin(PI*u)**.76,polar(a,1,.65),22);
  light.stroke(b,u=>add(f(u),polar(a+.3,13*sin(7*u+i),2)),u=>3.61*sin(PI*u)**.75,polar(a,1,.41),22);
  if(!mark)fire.grid(b,(u,v)=>add(f(u),polar(a,(v-.5)*69*sin(PI*u),v*22)),18,6);
  for(let j=0;j<3;j++){
   const pt=f(.22+j*.23);
   const rot=r.bone('Cinder'+i+'_'+j,b,pt,{rot:(t,u)=>[92*u,-127*u+10*i,23*i+122*u],step:68});
   ash.gem(rot,pt,[6+j,0,0],[0,4+j,0],[0,0,(mark?4:10)+j*4],mark?C.gold:C.onyx);
   ash.gem(rot,add(pt,[2,0,4]),[4+j,0,0],[0,3+j,0],[0,0,(mark?2:8)+j*4],C.flame);
   ember.glint(rot,add(pt,[2,0,13]),10+j*2)
  }
 }
 const env=(t,u)=>mark?fade(u,0,.39,.91,1):fade(u,0,.109,.34,.82);
 temper(r,ash,env);heat.light(r,'Nib','ff6123',env);light.light(r,'Nib','ffc849',env);
 fire.light(r,'Foam','e85e25',env);ember.light(r,'Aster','ffea94',env);
 if(!axe&&!mark&&!flare)crest(r,'Coal',281,82,41,692,'ed7731',.56)
}
module.exports.ash=ash;
