// Shared R impact. During the last 360 ms the highlights in the field
// collapse into the marked position. The only flash is local to that point.
'use strict';
const {Mesh,mats:C,add,sub,mul,unit,cross,polar,sin,cos,PI,TAU,Z,Y,X,O,mix,max,min,
  sat,abs,fade,bell,S}=require('../starcourt/mesh.cjs');
const {Veil,sprites,ease}=require('../starcourt/vellum.cjs');

function gather(r) {
  const pools=new Mesh(),seams=new Veil(),gather=new Veil(),light=new Veil(),knots=new Mesh(),spark=new Veil();
  const pull=t=>fade(t,1723,1966,2186,2250);
  const q=t=>S(t,1805,2242);
  const times=[1690,1800,1870,1940,1985,2030,2075,2110,2145,2171,2196,2213,2236,2250,2284,2356];
  const keys=fn=>[[0,fn(0)],...times.map(t=>[t,fn(t)]),[r.duration,fn(r.duration)]];
  for(let i=0;i<7;i++){
    const a=i*TAU/7+.061*cos(i*11), scale=.94+.11*sin(i*17);
    const b=r.bone('Ebb'+i,null,O,{
      rot:keys(t=>[0,0,-24-135*q(t)-i*1.9*(1-q(t))]),
      scale:keys(t=>{const p=.07+scale*(1-.96*q(t));return [p,p,.15+.91*pull(t)]})
    });
    const f=(u,v)=>polar(a-1.57*u+.12*v,34+268*u-v*29*sin(PI*u),
                   13+(9+v*18)*sin(u*PI)+15*(1-u)**2);
    const at=u=>f(u,0);
    pools.band(b,at,u=>.2+16*sin(u*PI)**.82,Z,C.ink,17,(u,v)=>.16+.12*v+.23*sin(PI*u));
    seams.stroke(b,at,u=>.08+2.81*sin(u*PI),Z,23);
    gather.grid(b,f,19,2);
    for(let k=0;k<4;k++){
      const pt=f(.17+.22*k,0);
      knots.gem(b,pt,mul(X,3.1),mul(Y,2.8),mul(Z,7+3*cos(14*i+k)),k%2?C.gold:C.mint);
      light.glint(b,pt,11-1.2*k)
    }
  }
  const b=r.bone("Still",null,[0,0,22],{scale:keys(t=>.036+fade(t,1956,2207,2220,2291))});
  const f=i=>[0,0,22+i*9];
  spark.star(b,f(1),157,15,X,Z);
  spark.star(b,f(1),77,78,X,Y);
  spark.glint(b,f(0),46);
  r.veil(pools,keys(t=>pull(t)*.81),{priority:0});
  r.veil(knots,keys(pull));
  light.light(r,"Aster","ffffce",keys(pull));
  seams.light(r,"Nib","a7faf8",keys(pull));
  gather.light(r,"Foam","22c7df",keys(t=>.67*pull(t)));
  spark.light(r,"Aster","fff1c6",keys(t=>fade(t,1986,2160,2235,2291)));
}

// Unlike the luminous spray these short dark silhouettes travel ABOVE
// the hot impact. Their tangential velocity is independent of the splash.
function breakWater(r,gold){
  const ink=new Mesh(), shell=new Mesh(), lash=new Veil(), rise=new Veil();
  const spray=new Veil(), light=new Veil(), bed=new Mesh(), remnants=new Veil();
  const flash=t=>(.67+.33*S(t,0,26))*(1-S(t,59,146));
  const bright=gold?'fff4bc':'d0ffff',rim=gold?C.dawn:C.mint;
  const f=t=>ease(t/109), scatter=t=>fade(t,22,79,414,777);
  const b=r.bone('Pressure',null,O,{
    move:t=>[0,0,41+53*bell(t,63,55)],
    scale:t=>{const v=.52+.68*f(t);return [v,v,.58+.55*ease(t/64)]},step:13});
  for(let i=0;i<17;i++){
    const a=TAU*i/17+.14*sin(8*i);
    const p=u=>polar(a+.16*u,29+(82+93*abs(cos(i*2.27)))*u,14*u+33*sin(i+5)*u);
    lash.stroke(b,p,u=>.12+(i%3?8:21)*sin(PI*u)**1.2,Z,7)
  }
  light.star(b,O,374,24,X,Z);
  light.star(b,O,143,144,X,[0,.71,.7]);
  light.star(b,O,211,51,X,Y);
  // A bending ring in relief, pale crest over an indigo trough. Different
  // arc lengths interrupt the contour long before the secondary jets fall.
  const collar=new Mesh(),prism=new Veil(),strand=new Veil();
  const head=t=>fade(t,0,52,161,538);
  const front=r.bone('Surf',null,O,{
    scale:t=>{const z=.28+.69*ease(t/289);return [z,z,.11+1.10*fade(t,0,84,167,416)]},
    rot:t=>[0,0,31*ease(t/355)],step:21});
  for(let i=0;i<9;i++){
    const a=TAU*i/9, gap=i%2?.88:.97;
    const crest=(u,v)=>{
      const w=sin(PI*u)**.54;
      const r=274+53*v+23*sin(13*u+i)*w;
      const z=(31+36*abs(cos(5*i)))*(w+.08)*v*(.64+.36*cos(14*u+8*i));
      return polar(a+(u*gap-.09*v*w)*TAU/9,r,7+z+5*sin(27*u+i)*v)
    };
    for(let u=0;u<=16;u++)for(let v=0;v<=2;v++){
      const n=collar.size;
      collar.color(crest(u/16,v*.5),front,i%2?C.celadon:C.sea,.08+v*.43+.1*sin(i*31+u));
      if(u&&v)collar.quad(n-4,n-1,n,n-3)
    }
    prism.grid(front,crest,18,3);
    const f=u=>crest(u,.98);
    strand.stroke(front,f,u=>.39+4.11*sin(PI*u)**.61,polar(a,1,.5),19);
    for(const start of [.18,.43,.65]){
      const v=crest(start,.93),d=27+16*sin(i+7*start);
      const curl=u=>add(v,polar(a+.14,46*u,4*d*u*(1-u)-u*10));
      strand.stroke(front,curl,u=>.11+1.93*sin(PI*u),polar(a+1.57,1,.3),9)
    }
  }
  r.veil(collar,t=>.54*head(t));
  prism.light(r,'Foam',gold?'7ac5bf':'4ab3fd',head);
  strand.light(r,'Nib',bright,head);
  for(let i=0;i<15;i++){
    const a=TAU*i/15+i*.017, delay=(i*29)%79;
    const t0=46+delay, dt=478+113*cos(19*i),dist=178+103*sin(17*i),h=88+77*cos(9*i);
    const drop=r.bone('Skimmer'+i,null,O,{
      move:t=>{
        const u=sat((t-t0)/dt);
        return polar(a+.36*u,58+u*dist,(1-u)*78+u*(1-u)*4*h+7)
      },
      rot:t=>[.31*t+i*52,.69*t,i*92+t*.47],
      scale:t=>.02+fade(t,delay+15,t0+35,t0+.72*dt,t0+dt),step:26});
    // A blue-black facet with a thin lit back, not another additive sprite.
    const n=5.3+4.7*abs(sin(i*4));
    const p=u=>[sin(PI*u)*4,2*u,n*2.4*(u-.5)];
    ink.pipe(drop,p,u=>.16+n*.61*sin(PI*u)**.73,C.ink,5,4);
    const shine=u=>add(p(u),[n*.57*sin(PI*u),.24,0]);
    shell.pipe(drop,shine,u=>.09+1.24*sin(PI*u),rim,4,3);
    const t=polar(a,33,17*sin(i*9));
    ink.gem(drop,t,[3.3,0,0],[0,2.1,0],[1.9,0,6.1],C.sea);
    spray.glint(drop,t,5.7);
    const split=r.bone('Undertow'+i,null,O,{
      scale:t=>{const k=.13+.89*ease((t-delay)/276);return [k,k,.62+.39*S(t,103,419)]},
      rot:t=>[0,0,10*ease(t/312)],step:36});
    const travel=166+161*abs(cos(3*i));
    const crack=u=>polar(a+.018*(sin(u*26+i)+sin(33*u+2*i))*sin(u*PI)+.13*u*sin(i*11),44+travel*u,8+4*sin(PI*u));
    bed.band(split,crack,u=>.04+5.51*sin(PI*u)**.62*(1+.61*cos(29*u+i)),Z,C.ink,24,(u,s)=>.18+.17*s);
    remnants.stroke(split,u=>add(crack(u),[0,0,2]),u=>5.91*sin(PI*u)**.59,Z,24);
    for(let j=0;j<2;j++){
      const c=crack(.26+j*.32);
      const sp=u=>add(c,polar(a+.39*(j?-1:1),u*70,6*sin(PI*u)));
      bed.band(split,sp,u=>3*(1-u)+.1,Z,C.ink,4,()=>.17);
      rise.stroke(split,sp,u=>1.61*sin(PI*u),Z,7)
    }
  }
  r.veil(bed,t=>.69*fade(t,26,103,504,924),{priority:-1});
  r.veil(ink,scatter,{priority:7});
  r.veil(shell,scatter,{priority:8});
  const pool=t=>fade(t,39,111,543,974);
  rise.light(r,"Nib",gold?'ebb858':'58eeff',pool);
  remnants.light(r,'Foam',gold?'f6b44d':'51b6ec',pool);
  spray.light(r,'Aster',bright,scatter);
  light.light(r,'Aster',bright,flash,{step:13});
  lash.light(r,'Nib',bright,flash,{step:13})
}
module.exports={gather,breakWater};
