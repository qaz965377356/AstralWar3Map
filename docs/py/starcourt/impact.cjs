'use strict';
const {Stroke,PI,TAU,span,tip,add,sub,mul,side,polar,S,bell,fade,sat,min,max,
       sin,cos,mix,smooth,progress,out,round,Mesh,O,X,Y,Z,mats:C}=require('./cutwork.cjs');
// Shortened cracks propagate from a strike. The front outruns the
// dark incision underneath it. Both remain inside the attack footprint.
function shear(r,p,size,angle,n,at=0){
 const d=r.duration,fire=p.family==='drake'||p.family==='forge',steel=p.family==='bastion';
 const carve=new Stroke(r,p),after=new Stroke(r,p);
 const duration=min(d-at,steel?534:fire?716:806);
 for(let i=0;i<n;i++){
  const hand=i%2?1:-1;
  const a=angle+hand*(.28+.89*i/n)+.13*cos(i*1.9),L=size*(.72+.24*cos(i*4.26));
  const start=at+(i%3)*12;
  const travel=t=>out(progress(t,start,start+90+i*13));
  const id=carve.bone('Furrow'+i,O,{
   scale:t=>{const f=travel(t);return [.035+.965*f,.035+.965*f,.23+.81*f]},
   rot:t=>[0,0,hand*7*(1-travel(t))],step:18,times:[start,start+41,start+106]});
  const crack=u=>polar(a+.045*sin(15*u+i)+.021*cos(29*u),L*(.073+.9*u),6+3*sin(pi2(u)));
  const w=u=>(.31+.069*sin(13*u)-.19*u)*span(u)*size*.153;
  carve.fold(id,crack,w,Z,{n:21,reverse:hand,glow:.21});
  for(let j=0;j<2;j++){
    const from=crack(.22+.29*j),dir=a+hand*(.32+.42*j);
    carve.dark.band(id,u=>add(from,polar(dir+.08*sin(6*u),size*.22*u,.56+u)),
      u=>size*.017*(1-u)*span(u),Z,p.dark,9,.47);
    carve.wire.band(id,u=>add(from,polar(dir+.08*sin(6*u),size*.22*u,1+u)),
      u=>size*.0064*(1-u),Z,'line',9);
  }
  // The lifted lip folds back down. The shorter return stroke remains
  // visible over the ground when the high facet has already collapsed.
  const lift=after.bone('Rake'+i,O,{scale:t=>{
    const q=progress(t,start+36,start+duration*.72);
    const a=.02+.98*out(1.88*q),b=.02+sin(q*PI)**1.16;
    return [a,a,b]},rot:t=>[0,0,hand*(14-23*S(t,start,start+duration*.75))],step:25});
  after.slash(lift,a,L*.49,(steel?.20:.42)*size,size*(.045+.013*sin(7*i)),
              {reach:size*.22,z:7,reverse:hand,bend:hand*.084,n:12,glow:.07});
 }
 carve.submit(pulse=>fade(pulse,at-9,at+27,at+.34*duration,at+duration),
  t=>fade(t,at-4,at+22,at+48,at+.41*duration),{keys:[at,at+16,at+36,at+79],under:.93,color:.81});
 after.submit(t=>fade(t,at+27,at+85,at+.22*duration,at+.81*duration),
  t=>fade(t,at+35,at+89,at+.25*duration,at+.56*duration),{color:.83,under:.78});
}
function pi2(x){return x*TAU}
// An angled tower of overlapping shield leaves. On impact they compress
// towards the grip, then the upper edges catch up from left to right.
function guard(r,p,size,n){
 const d=r.duration,h=new Stroke(r,p);
 for(let i=0;i<n;i++){
  const phi=(i-(n-1)/2)*.49,wait=i*25,off=polar(phi,.61*size,6);
  const hinge=h.bone('Sallet'+i,off,{
   scale:t=>[1,1,.05+.95*fade(t,wait+20,wait+130,.38*d,.81*d)+.11*bell(t,wait+139,44)],
   move:t=>polar(phi,-size*.11*bell(t,wait+64,43),3),
   rot:t=>[0,0,-22+23*out(progress(t,wait,wait+199))],step:25
  });
  const a=polar(phi,1,0),across=polar(phi+PI/2,1,0);
  const q=(u,v,z)=>add(off,add(mul(across,u*size),add(mul(a,v*size),[0,0,z*size])));
  const height=.285+.26*cos(phi),l=q(-.143,0,.19),t=q(0,.04,height),b=q(0,.05,0),rt=q(.143,0,.19);
  h.dark.sheet(hinge,[l,t,rt,b],p.dark,[.43,.83,.74,.23]);
  const center=q(0,.078,height*.60);
  h.color.sheet(hinge,[l,t,center,b],p.shade,[.55,.88,.34,.17]);
  h.color.sheet(hinge,[center,t,rt,b],p.mid,[.34,.94,.73,.46]);
  for(const s of [-1,1]){
   const path=u=>q(.14*u*s,.045-.033*u,mix(height,.189,u));
   h.wire.band(hinge,path,u=>.21+size*.008*span(u),a,'line',8);
   h.color.band(hinge,path,u=>.085+size*.017*span(u),a,p.edge,8,u=>.89-.41*u);
  }
 }
 h.submit(t=>fade(t,16,94,d*.39,d*.79),t=>fade(t,36,129,d*.27,d*.56),{under:.83,color:.74})
}
// Moving spear or gun bore. Paired fins have different starts and stay on
// the local +X axis even when Lua applies a nonuniform scale and yaw.
function lance(r,p,length,radius,at=0){
 const d=min(r.duration-at,670),f=new Stroke(r,p),s=new Stroke(r,p);
 const gun=p.family==='forge'||p.family==='drake',n=gun?5:3;
 for(let i=0;i<n;i++){
  const j=i*1.0,a=(j+.14)*TAU/n,delay=at+12*(i%3);
  const from=.056+.085*(i%3),L=.49+.16*cos(i*4.1);
  const ridge=f.bone('NibBack'+i,O,{
   scale:t=>{const q=progress(t,delay,delay+d*.80),w=.18+.83*sin(q*PI)**.77;
     return [.16+.84*out(q*2.83),w,w]},
   move:t=>[length*.105*S(t,delay+d*.13,delay+d*.74),0,0],
   rot:t=>[-20+39*S(t,delay,delay+d*.83),0,0],step:20});
  const path=u=>side(a+.12*u+.11*sin(pi(u)),radius*(.48+.57*sin(pi(u))-.29*u),length*(from+L*u));
  f.fold(ridge,path,u=>radius*.179*tip(u),side(a+.18,1),{n:16,glow:.103,reverse:i%2?-1:1});
  const lance=s.bone('Barb'+i,O,{
   move:t=>[length*.627*out(progress(t,delay+16,delay+d*(.51+.043*i))),0,0],
   scale:t=>{const q=.017+fade(t,delay,delay+55,delay+d*.32,delay+d*.63);return [1,q,q]},step:19});
  s.wire.band(lance,u=>side(a+u*.72,radius*(1.18-u*.91),length*(.036+.278*u)),u=>radius*.061*tip(u),side(a+.17,1),'line',14);
  s.color.band(lance,u=>side(a+.036+u*.72,radius*(1.18-u*.92),length*(.028+.302*u)),u=>radius*.042*tip(u),side(a+.36,1),p.edge,15,u=>.61+.37*u);
 }
 f.submit(t=>fade(t,at+4,at+58,at+d*.34,at+d*.76),t=>fade(t,at,at+43,at+d*.25,at+d*.68),{step:16,color:.85});
 s.submit(t=>fade(t,at+7,at+61,at+d*.39,at+d*.73),t=>fade(t,at+8,at+48,at+d*.36,at+d*.74),{step:16})
}
function pi(t){return PI*t}
module.exports={shear,guard,lance};
