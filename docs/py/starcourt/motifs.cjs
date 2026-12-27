'use strict';
const {Stroke,PI,TAU,span,tip,add,mul,sub,polar,side,S,bell,fade,sat,min,max,sin,cos,
       progress,out,round,Mesh,O,X,Y,Z,mats:C}=require('./cutwork.cjs');

// The far tip of a glowing thread passes over the inlaid line. A split pair
// curls back under the tip instead of widening the entire rectangular path.
function shuttle(r,p,len,width,at=0){
 const d=min(r.duration-at,610),h=new Stroke(r,p),lamp=p.family==='lamp';
 for(const s of [-1,1]){
  const wait=at+(s<0?0:d*.108),front=t=>progress(t,wait,wait+.663*d);
  const n=h.bone('Shuttle'+s,O,{
   move:t=>[len*.695*(.14*front(t)+.86*S(front(t),0,1)),s*width*.71*sin(PI*front(t)),5+29*span(front(t))],
   rot:t=>[s*25*sin(PI*front(t)),0,s*(15-28*front(t))],
   scale:t=>.008+.99*fade(front(t),0,.19,.68,1),step:16});
  const a=u=>[len*(.041+.244*u),s*width*(.18+.45*(1-u)**2),28+width*(.067+.26*span(u))];
  h.fold(n,a,u=>width*.125*tip(u),Z,{n:15,reverse:s,glow:.31});
  h.wire.band(n,u=>add(a(u),[0,s*width*.19,3]),u=>1.66*span(u),Z,'line',12);
  if(lamp){
   h.color.gem(n,a(.88),[17,0,0],[0,5,0],[0,0,13],C.gold);
   h.wire.band(n,u=>[124,0,6+79*u],u=>2.46*span(u),Y,'line',8)
  }
 }
 h.submit(t=>fade(t,at-3,at+.095*d,at+.51*d,at+.86*d),
   t=>fade(t,at-1,at+.073*d,at+.47*d,at+.77*d),{step:18,glow:1})
}

// Detached quills leave the arrowhead on a slant. The high blade bends away
// from the following one; each trailing filament enters on the next beat.
function plumes(r,p,R,height,n,at=0){
 const q=new Stroke(r,p),d=min(r.duration-at,1050);
 for(let i=0;i<n;i++){
  const s=i%2?1:-1,delay=at+16+round(i*min(31,d*.05));
  const u=t=>progress(t,delay,delay+d*.71);
  const a=TAU*(i+.096*cos(5*i))/n+.39;
  const b=q.bone('VaneReturn'+i,O,{move:t=>polar(a+.31*u(t),R*(.09+.65*out(u(t))),height*.36*span(u(t))),
   scale:t=>.005+fade(u(t),0,.22,.57,.98),rot:t=>[s*41*u(t),24*(1-u(t)),a*180/PI+s*(11-63*u(t))],step:22});
  const edge=u=>[R*.235*u,s*R*.079*sin(PI*u),height*(.32*u+.065*span(u))];
  q.fold(b,edge,u=>R*.037*tip(u),Y,{n:13,reverse:s,depth:.42,glow:.19});
  for(let j=0;j<3;j++){
   const ref=edge(.20+.18*j);
   q.color.sheet(b,[ref,add(ref,[-R*.053,s*R*.059,10]),edge(.32+.18*j)],j===1?p.edge:p.shade,[.49,.91,.74])
  }
 }
 q.submit(t=>fade(t,at+17,at+d*.17,at+d*.54,at+d*.965),
          t=>fade(t,at+16,at+d*.15,at+d*.34,at+d*.79),{glow:.73,color:.87})
}

// A line of light crosses the dial just before the descending dragon reaches
// its center. The center stays empty; the dragon itself occupies that space.
function dial(r,p){
 const glider=new Stroke(r,p);
 for(let j=0;j<4;j++){
  const a=j*PI*.5+.36,k=j*27;
  const b=glider.bone('Solstice'+j,O,{
   rot:t=>[0,0,52-73*S(t,190+k,647)+7*S(t,660,848)],
   scale:t=>{const v=.96-.61*S(t,257+k,642)+.16*S(t,642,781);return [v,v,.12+.67*S(t,293,710)]},step:23});
  const trace=u=>polar(a+.99*u,235+45*sin(PI*u),6+35*span(u));
  glider.fold(b,trace,u=>8.7*tip(u),Z,{depth:.28,n:21});
  for(let i=0;i<3;i++)glider.wire.band(b,u=>polar(a+u*.76+i*.11,247+27*i-22*u,12+i*9+111*u*u),u=>2.11*span(u),Z,'line',16)
 }
 glider.submit(t=>fade(t,82,254,502,781),t=>fade(t,106,309,578,731),{color:.88})
}

// Flames curve back on themselves. Hot needles finish first; the dark side
// of each returning plume is visible through the gap between the flames.
function flames(r,p,radius,height,number,at=0){
 const h=new Stroke(r,p),d=min(r.duration-at,895);
 for(let j=0;j<number;j++){
  const a=TAU*j/number+.17,s=j%2?-1:1,del=18+(j*5%number)*17;
  const f=t=>progress(t,at+del,at+del+d*.7);
  const id=h.bone('FoxWick'+j,O,{rot:t=>[0,0,s*(10+39*S(f(t),.06,.81))],
   scale:t=>{const u=f(t),b=.25+.82*out(1.54*u);return [b,b,.04+.94*fade(u,0,.42,.52,1)]},step:23});
  function torch(u){
   const v=sin(PI*u),k=.67+.29*cos(3.88*j);
   const rise=(.85*u+.18*v)*height*k;
   return polar(a+s*(.6*u+.19*sin(TAU*u)),radius*(.42+.34*v+.34*u),8+rise)
  }
  h.fold(id,torch,u=>radius*.064*span(u)*(.54+.73*(1-u)),polar(a,1,.46),{n:23,reverse:s,glow:.19});
  h.wire.band(id,u=>add(torch(.43+.56*u),polar(a+.93*s,radius*.079,2.5)),
              u=>radius*.009*span(u),polar(a,1,.5),'line',15)
 }
 h.submit(t=>fade(t,at+16,at+.19*d,at+.48*d,at+.907*d),
          t=>fade(t,at+21,at+.18*d,at+.27*d,at+.705*d),{under:.87,color:.88})
}

// The red countercurves follow a torn eclipse. Only two rose-colored
// needles cross the shadow, so the point of contact stays readable.
function eclipse(r,p,R,d){
 const h=new Stroke(r,p);
 for(const s of [-1,1]){
   const a=s*PI/2+.26,del=s===1?27:88;
   const b=h.bone('Occultation'+s,O,{
    rot:t=>[0,0,14+68*S(t,del,del+.46*d)+18*S(t,.41*d,.87*d)],
    scale:t=>{const u=.15+.86*out(progress(t,del,del+d*.42));return [u,u,.08+fade(t,del,del+.18*d,.45*d,.75*d)]},step:26});
   const cusp=u=>polar(a+1.87*u,R*(.83+.046*cos(2.7*PI*u)),9+R*.39*span(u));
   h.fold(b,cusp,u=>R*.052*span(u)*(.59+.83*u),polar(a+.94,.7,.86),
      {n:29,bright:C.ruby,lip:C.red,glow:.13,depth:.7});
   for(let i=1;i<=3;i++){
    const t=.12+.194*i,k=cusp(t),ang=a+1.87*t;
    const x=polar(ang,.19*R,.13*R),y=polar(ang+PI/2,R*.039,2);
    h.dark.sheet(b,[sub(k,x),add(k,y),add(k,x),sub(k,y)],C.onyx,[.62,.38,.84,.43]);
    h.color.sheet(b,[sub(k,x),add(k,y),add(k,x)],C.ruby,[.26,.92,.75])
   }
 }
 h.submit(t=>fade(t,38,158,.39*d,.86*d),t=>fade(t,45,148,.26*d,.59*d),
          {under:.97,color:.94,glow:.72,tint:'ff406e'})
}

// The judgment blade opens a fan in the plane perpendicular to the ground.
// Leave a deep central notch for the actual vertical sword.
function quillons(r,p,R,H,d){
 const s=new Stroke(r,p);
 for(let i=0;i<6;i++){
   const a=i%2?1:-1,j=i>>1,wait=j*53+23;
   const v=t=>progress(t,wait,d*.67+wait);
   const b=s.bone('Quillon'+i,O,{
    rot:t=>[0,a*(23-28*S(v(t),0,.32)+29*S(v(t),.54,.93)),0],
    scale:t=>{const k=v(t);return [.025+out(k*3.3),1,.02+fade(k,0,.24,.48,1)]},step:28});
   const spine=u=>[a*R*(.079+(.76-.09*j)*u),R*(.17*j-.068+.12*sin(PI*u)),7+H*(.37+.24*j)*(.32*u+.68*u*u)];
   s.fold(b,spine,u=>R*.039*tip(u),Y,{n:15,depth:.6,reverse:a,glow:.12});
   s.wire.band(b,u=>add(spine(.17+.79*u),[a*11,2,19]),u=>R*.0046*span(u),Y,'line',16)
 }
 s.submit(t=>fade(t,21,133,.32*d,.74*d),t=>fade(t,26,144,.24*d,.49*d),{under:.79,color:.86})
}
module.exports={shuttle,plumes,dial,flames,eclipse,quillons};
