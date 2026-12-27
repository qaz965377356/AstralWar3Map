'use strict';
const {Stroke,PI,TAU,span,tip,add,mul,polar,S,bell,fade,sat,min,max,sin,cos,mix,
       progress,out,round,Mesh,O,X,Y,Z,mats:C}=require('./cutwork.cjs');

// Two brush tips cross, hang together and open again. A delayed inner
// stroke is anchored at the crease, so the eye can follow the turn.
function crosscut(r,p,size,at=0,length=530,phase=0){
 const duration=min(r.duration-at,length),b=new Stroke(r,p),c=new Stroke(r,p);
 if(duration<155)return;
 const water=p.family==='rain'||p.family==='tide',knife=p.family==='fang'||p.family==='wind';
 const wait=duration*(water?.31:.205);
 for(const sign of [-1,1]){
  const a=phase+sign*(knife?.48:.74),pin=at+duration*(sign>0?.035:0);
  const k=b.bone('LeadingCut'+sign,O,{
   rot:t=>[0,0,sign*(32-38*out(progress(t,pin,pin+wait)) -17*S(t,pin+wait,pin+.71*duration))],
   scale:t=>{const f=progress(t,pin,pin+duration),q=.17+.83*out(f*6.7);
     return [q,q,.15+.88*fade(f,0,.165,.245,.65)]},step:17});
  function path(u){
   const x=size*(-.32+.99*u),y=sign*size*(.095*(1-u)+.37*sin(PI*u));
   return [x*cos(a)-y*sin(a),y*cos(a)+x*sin(a),7+size*(.34*sin(PI*u)+.12*u)]
  }
  b.fold(k,path,u=>size*.038*tip(u),Z,{n:19,reverse:sign,depth:.48,glow:.23});
  b.wire.band(k,u=>add(path(.16+.74*u),polar(a+sign*PI/2,size*.049,3)),u=>.43+size*.006*span(u),Z,'line',17);
  const start=pin+wait+(sign===1?duration*.085:0);
  const n=c.bone('Backwash'+sign,O,{
   rot:t=>[0,0,sign*(6+43*S(t,start,pin+.78*duration))],
   scale:t=>{const q=.01+out(progress(t,start,start+.41*duration));return [q,q,.17+.82*q]},
   move:t=>polar(a,.127*size*S(t,start,pin+.82*duration),0),step:19});
  const flick=u=>polar(a+sign*(.27+.97*u),size*(.18+.46*u),6+size*(.025+.15*span(u)));
  c.fold(n,flick,u=>size*.033*tip(u),Z,{n:15,reverse:sign,depth:.2,glow:.16})
 }
 b.submit(t=>fade(t,at-13,at+duration*.09,at+wait,at+.62*duration),
  t=>fade(t,at-14,at+.08*duration,at+.15*duration,at+.48*duration),{color:.86,step:18,keys:[at]});
 c.submit(t=>fade(t,at+wait,at+duration*.48,at+.63*duration,at+.984*duration),
  t=>fade(t,at+wait,at+.52*duration,at+.60*duration,at+.937*duration),{under:.74,color:.8,glow:.74,step:20})
}

// The blade's point arrives first. Each length of the wake curls past the
// previous one, with its own axial tilt, turn radius and follow time.
function returnFlight(r,p,size,at,spanMs,count,phase=0){
 const d=min(spanMs,r.duration-at-1),pen=new Stroke(r,p);
 const feathers=p.family==='raven',lotus=p.family==='lotus',lift=p.family==='mirror';
 const height=(feathers?.55:lotus?.67:lift?.79:.57)*size;
 for(let j=0;j<count;j++){
   const angle=phase+TAU*(j+.09*sin(11*j))/count;
   const delay=at+round(d*.23*((j*3)%7)/7),reach=size*(.67+.193*sin(4.8*j+.8));
   const direction=lift&&j%2?-1:1;
   const f=t=>progress(t,delay,delay+d*.73);
   const id=pen.bone('ArcPoint'+j,O,{
     rot:t=>[0,0,direction*(37-51*out(f(t)*1.53)+4*sin(PI*f(t)))],
     scale:t=>{const q=f(t),w=.04+.94*fade(q,0,.28,.58,1);
      return [w,w,.085+.81*fade(q,.027,.253,.58,.94)]},
     move:t=>polar(angle,size*.07*S(f(t),.1,.58),2+size*.046*sin(PI*f(t))),step:22});
   const point=u=>polar(angle+direction*(.22+.91*p.bend)*(1-u)**1.3,reach*(.17+.78*u),
                   11+height*(.11+.12*u+.58*sin(PI*u))*(.89+.11*sin(3.8*j)));
   pen.fold(id,point,u=>size*(feathers?.044:.021)*tip(u),polar(angle,.38,1),{
     n:21,reverse:direction,depth:.59,glow:.07});
   const center=point(1);
   const x=polar(angle+.22,size*.131,-.078*size);
   const y=polar(angle+1.79,size*.029,0);
   pen.color.sheet(id,[add(center,x),add(center,y),add(center,mul(x,-.64))],
                   p.edge,[1,.85,.49]);
   pen.dark.sheet(id,[add(center,x),add(center,mul(y,-1.4)),add(center,mul(x,-.78))],p.shade,[.57,.18,.87]);
   pen.wire.band(id,u=>add(point(.38+.57*u),polar(angle+PI/2,.035*size,1)),
                 u=>.17+size*.004*span(u),Z,'line',18)
 }
 pen.submit(t=>fade(t,at+7,at+d*.21,at+d*.61,at+d*.987),
             t=>fade(t,at+18,at+d*.19,at+d*.36,at+d*.82),{color:.84,under:.73,step:21});
}

// A breaking wave has a vertical lip, a dark underside, a forked tip and
// a trail upstream. The lip falls while the surface keeps its momentum.
function foambreak(r,p,size,height,n,phase=0){
 const d=r.duration,loop=!!r.stand&& !r.stand.NonLooping;
 const tide=new Stroke(r,p),foam=new Stroke(r,p);
 for(let j=0;j<n;j++){
  const a=phase+j*TAU/n+.15*sin(6*j);
  const q=t=>loop?.5-.5*cos(TAU*t/d+a):progress(t,18+j*23,d*.89);
  const x=t=>loop?.84+.09*q(t):.075+.94*out(q(t)*1.12);
  const z=t=>loop?.67+.31*q(t):.05+1.14*fade(q(t),.011,.27,.38,1);
  const body=tide.bone('Roll'+j,O,{scale:t=>[x(t),x(t),z(t)],
    rot:t=>[0,0,loop?360*t/d+9*sin(TAU*t/d+a):-16+39*q(t)],step:28});
  const lift=height*(.87+.12*sin(j*3.4+1));
  const lip=u=>polar(a+1.74*u+.11*sin(PI*2*u),size*(.71+.114*u+.067*sin(PI*u)),8+lift*(.055+.74*sin(PI*u)**1.25));
  tide.fold(body,lip,u=>size*.061*span(u),polar(a+.56,1,.41),{n:27,depth:.63,glow:.097});
  const slip=foam.bone('Spindrift'+j,O,{scale:t=>{
    const s=x(t);return [s,s,loop?z(t):.06+.97*fade(q(t),.13,.36,.5,.84)]},
    rot:t=>[0,0,loop?360*t/d+14+11*sin(TAU*t/d+a):6+57*q(t)],step:27});
  for(let k=0;k<3;k++){
   const f=u=>polar(a+.35*k+.9*u,size*(.63+.08*k+.13*u),
                    13+lift*(.08+.84*span(u))*(1-.208*k));
   foam.color.band(slip,f,u=>size*(.018-.004*k)*tip(u),polar(a+.33*k,1,.51),
                   k===1?p.edge:p.mid,16,u=>.71+.28*u);
   foam.wire.band(slip,u=>add(f(u),[0,0,2]),u=>size*.0056*span(u),Z,'line',18)
  }
 }
 tide.submit(t=>loop?.85:fade(t,12,d*.14,d*.41,d*.78),
  t=>loop?.51+.20*cos(TAU*t/d):fade(t,d*.08,d*.2,d*.42,d*.78),{under:.81,color:.86});
 foam.submit(t=>loop?.8:fade(t,d*.105,d*.27,d*.54,d*.93),
  t=>loop?.68:fade(t,d*.107,d*.26,d*.37,d*.84),{color:.81,glow:.79})
}
module.exports={crosscut,returnFlight,foambreak};
