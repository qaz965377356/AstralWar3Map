'use strict';
const {Mesh,Stroke,PI,TAU,span,tip,add,mul,polar,S,bell,fade,sat,min,max,sin,cos,
       progress,out,round,side,O,X,Y,Z,mats:C}=require('./cutwork.cjs');

// A local light/dark/colored accent. It follows the actual strike rather
// than covering the screen. A fan of unequal ink wedges outlasts the narrow
// glint. The next contact starts on an entirely different axis.
function drawBreak(r,p,contacts,R,H,phase,N=6){
 const ink=new Mesh(),edge=new Mesh(),rim=new Mesh();
 const steps=[];
 for(let n=0;n<contacts.length;n++){
  const when=contacts[n],a0=phase+(n%2?1.6:0),dir=n%2?-1:1;
  steps.push(...[0,19,37,52,64,76,111,158,242,339].map(x=>x+when));
  for(let sideIndex=0;sideIndex<2;sideIndex++){
   const sign=sideIndex?1:-1,delay=when+sideIndex*11;
   const first=delay===0?0:delay-2;
   const bone=r.bone('Fracture'+n+'_'+sideIndex,null,O,{
    scale:t=>{
      const ms=t-delay;
      if(t<first||ms>350)return .002;
      const u=progress(ms,0,212);
      const k=(.46+.51*out(u*4)+.08*S(ms,120,300))*(1-.997*S(ms,205,349));
      return [k,k,.34+.69*bell(ms,103,83)]},
    rot:t=>[0,0,sign*(7-14*S(t,delay+24,delay+238))],
    step:45,times:[first,delay+19,delay+40,delay+82,delay+211,delay+350]});
   for(let j=0;j<N;j++){
    const a=a0+(sideIndex?PI:0)+dir*((j%2?-1:1)*j*.237+.07*sin(9.51*j));
    const L=R*(j===0?1:.37+.53*cos(2.07*j)**2),h=H*(j===0?.61:.24+.72*sin(j*1.34)**2);
    const wedge=(u,y,z=0)=>add(polar(a,L*u,6+h*u+z),polar(a+PI*.5,y,0));
    const mass=R*(.035+.017*cos(3.48*j));
    const line=u=>wedge(.04+.90*u,mass*.18*sin(PI*u),4);
    ink.sheet(bone,[wedge(.02,0),wedge(.32,-mass,.17*h),wedge(.99,0),wedge(.23,.34*mass)],p.dark,[.57,.31,.65,.14]);
    edge.band(bone,line,u=>mass*(j?.14:.48)*tip(u),Z,'line',9);
    rim.band(bone,u=>wedge(.16+.71*u,-.6*mass*span(u),2.4),u=>.26+mass*.080*span(u),Z,'line',8);
    if(!j)edge.band(bone,u=>wedge(.03+.95*u,-mass*.071,9),u=>mass*.44*span(u),Y,'line',12);
   }
  }
 }
 const env=(t,shape)=>max(...contacts.map(at=>t<at||t>=at+348?0:shape(t-at)));
 const opt={step:41,times:steps.filter(t=>t<=r.duration)};
 r.veil(ink,t=>env(t,q=>.39*bell(q,90,76)+.41*bell(q,55,20)+.18*bell(q,188,86)),{...opt,shade:145,priority:0});
 r.glow(edge,p.light,t=>env(t,q=>.92*(1-S(q,22,54))+.65*fade(q,57,106,134,292)),{...opt,priority:3});
 r.glow(rim,'ffefcf',t=>env(t,q=>.27+.7*bell(q,59,53))*(1-S(t,contacts.at(-1)+160,contacts.at(-1)+330)),opt);
}

// A descending sword pulls two narrow, offset blades of air in its wake.
// They end above the floor; the impact and the ring belong to Judgement.
function vanishing(r,p){
 const f=new Stroke(r,p),d=r.duration;
 for(let j=0;j<4;j++){
  const a=TAU*j/4+.46,start=162+19*j;
  const drop=t=>progress(t,start,d-24);
  const b=f.bone('DiveEdge'+j,O,{
   move:t=>[0,0,543*(1-drop(t)**2)],
   scale:t=>{const u=drop(t),w=.07+.97*fade(u,0,.34,.81,1);return [w,w,.09+w*.83]},
   rot:t=>[0,0,32*(1-drop(t))],step:17});
  const path=u=>polar(a+.17*u,21+128*u**1.48,42+415*u);
  f.fold(b,path,u=>14*tip(u),polar(a+1.9,1,.04),{n:18,glow:.17,bright:j%2?p.mid:C.moon});
  f.wire.band(b,u=>polar(a+.22*u,32+148*u**1.48,78+369*u),u=>2.7*span(u),Y,'line',13);
 }
 f.submit(t=>fade(t,148,334,545,693),t=>fade(t,212,465,585,687),{step:19})
}

function undertow(r,p){
 const S1=new Stroke(r,p),d=r.duration;
 for(let j=0;j<3;j++){
  const a=j*TAU/3,tick=t=>TAU*t/d;
  const bone=S1.bone('Wavetip'+j,O,{
    rot:t=>[0,0,360*t/d+7*sin(tick(t))],
    scale:t=>[1,1,.68+.31*sin(a+tick(t))],step:25});
  const path=u=>polar(a-1.79*u,131+75*u,8+16*sin(PI*u)+59*u*u);
  S1.fold(bone,path,u=>14.1*tip(u),polar(a-.4,.52,1),{n:25,bright:C.sea,depth:.54,glow:.094});
  S1.wire.band(bone,u=>polar(a-.83-.95*u,161+61*u,9+32*span(u)),u=>2.43*span(u),Z,'line',15)
 }
 S1.submit(t=>.67+.09*cos(t*TAU/d),t=>.39+.21*cos(t*TAU/d+.93),{under:1,color:.82})
}
module.exports={drawBreak,vanishing,undertow};
