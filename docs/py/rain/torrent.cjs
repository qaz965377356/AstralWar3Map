// Silk waterfall. A moving spout, separate curved sheets and beads travel
// from the mouth of the moon gate to the centre. No camera-facing plane.
'use strict';
const {Mesh, mats:C, add, sub, mul, unit, cross, sin, cos, PI, TAU, X, Y, Z, O,
  mix, min, max, sat, fade, S, bell, weight}=require('../starcourt/mesh.cjs');
const {Veil,sprites}=require('../starcourt/vellum.cjs');
const {ice}=require('./flood.cjs');

function pour(r) {
  const water=new Mesh(), folds=new Mesh(), foam=new Veil(), fibres=new Veil();
  const beads=new Mesh(), air=new Veil(), streak=new Veil(), star=new Veil();
  const active=t=>fade(t,0,102,642,884);
  const spout=t=>fade(t,0,85,399,680);
  const arc=u=>[
    -44*sin(2*PI*u)*sin(u*PI)**.55,
    256*(1-u)-31*sin(PI*u),
    11+171*(1-u)+966*u*(1-u)
  ];
  const edge=u=>[
    .94*cos(1.77*u-1.13),
    -.43*sin(3*PI*u),
    .51*sin(6.8*u-.56)
  ];
  const width=u=>88+26*sin(PI*u)+12*cos(2*PI*u)-16*bell(u,.03,.13);
  const frame=(u,lateral,lift)=>add(arc(u),add(mul(edge(u),lateral),[0,-.81*lift,.64*lift]));
  // Retract the tail through the same arc that the lip has just crossed.
  // At impact the liquid front reaches [0,0,11], 650 ms after the cue.
  const steps=19;
  const joints=Array.from({length:steps+1},(_,i)=>{
    const u=i/steps, p=arc(u);
    const lead=t=>sat(t/650), tail=t=>S(t,541,856);
    const offset=t=>Math.max(tail(t),Math.min(lead(t),u));
    const move=t=>add(sub(arc(offset(t)),p),
      mul(edge(u),9*sin(u*13.1-t*.022)*fade(t,8,115,617,842)*sin(PI*u)));
    return r.bone("Sluice"+i,null,p,{move,
      scale:t=>{
        const advance=1-S(u,lead(t)-.02,lead(t)+.067);
        const recede=S(u,tail(t)-.05,tail(t)+.058);
        const k=.006+advance*recede*(.91+.107*sin(u*17.5-t*.031));
        return [k,k,k]
      },step:24,times:[650*u,650*u+26,649]});
  });
  const bone=u=>weight(joints,u);
  for(let i=0;i<8;i++){
    const a=(i-3.5)*.233+.057*cos(8*i);
    const path=(u,v)=>{
      const q=a+(.292+.121*sin(4*i+1.4))*(v-.5)+.076*sin(17*u+i*13);
      const scallop=9*sin(u*(12+i*.8)+i)+6*cos(22*u+5*i);
      const lift=-23*q*q+scallop+(i%2?-7:3)+10*sin(v*PI)+16*cos(i*6.77+u*11);
      return frame(u,(q+.038*sin(14*u+i))*width(u),lift)
    };
    const shade=[C.sea,C.mint,C.celadon,C.sea,C.celadon,C.sea,C.sea,C.mint][i];
    for(let j=0;j<=steps*2;j++)for(let k=0;k<=3;k++){
      const u=j/(steps*2),v=k/3,index=water.size;
      water.color(path(u,v),bone(u),shade,.24+.33*v+.31*sin(PI*v)+.14*cos(17*u+i));
      if(j&&k)water.quad(index-5,index-1,index,index-4);
    }
    const crest=u=>add(path(u,.68),[0,-5,6]);
    const taper=u=>sin(PI*u)**.56;
    if(i===1||i===7||i===4){
      folds.pipe(bone,crest,u=>.19+1.64*taper(u),C.moon,38,4);
      air.stroke(bone,crest,u=>.13+7*taper(u),[0,-1,.44],38);
    }
    fibres.stroke(bone,crest,u=>.23+2.16*taper(u),[0,-1,.44],38);
    // Very fine dry marks interrupted along the falling edge.
    for(let j=0;j<4;j++){
      const start=j*.234+.058*(1+cos(i*17+j*.87))*.5;
      const len=.088+.071*(1+sin(i*7+j*44))*.5;
      const line=u=>add(path(u,.21),[0,-4,5]);
      fibres.stroke(bone,line,u=>.94+.38*sin(PI*u),[0,-1,.63],7,start,start+len)
    }
    if(i%3!==2)foam.grid(bone,(u,v)=>add(path(u,v),[0,-2,3]),38,2)
  }
  // Deeper layer of indigo under the pale crests. The irregular desaturated
  // underpaint keeps fast highlights readable over both sand and ice terrain.
  const middle=new Mesh();
  for(let j=0;j<=38;j++)for(let i=0;i<=14;i++){
    const u=j/38,v=(i-7)/7, a=middle.size;
    const p=frame(u,(v+.074*sin(16*u+i*.41))*width(u),-17-21*v*v+8*cos(i*19+u*31));
    middle.color(p,bone(u),C.sea,.15+.29*(1-v*v)+.12*cos(34*v+u*17)+.22*sin(9*v-u*11));
    if(i&&j)middle.quad(a-16,a-1,a,a-15)
  }
  r.veil(middle,t=>active(t)*.65,{priority:-1});
  // The spray separating off the edges forms a loose braid.
  for(let i=0;i<7;i++){
    const angle=i*TAU/7;
    const p=u=>frame(u,cos(angle+u*4.6)*(width(u)+46),
      (45-22*cos(u*16+i))*sin(angle+u*4.6)+7);
    fibres.stroke(bone,p,u=>.28+2.04*sin(PI*u),Y,38);
    air.stroke(bone,p,u=>1.6+7*sin(u*PI),Y,38);
    for(let j=0;j<6;j++){
      const u=(1+j+.56*sin(i*33+j))/7;
      const pt=p(u);
      beads.gem(bone(u),pt,[2,0,0],[0,2.6,0],[0,0,4],C.mint);
      star.glint(bone(u),pt,5+3*cos(i*14.8+j))
    }
  }
  // Foam follows the lead instead of sliding over the whole surface.
  for(let i=0;i<15;i++){
    const start=9+i*18;
    const side=sin(i*12.67+.49);
    const flight=t=>sat((t-start)/(646-5*i));
    const move=t=>{
      const q=flight(t);
      return frame(q,side*width(q)+13*sin(8*q+i),16+14*sin(2*PI*q+i));
    };
    const b=r.bone("Runner"+i,null,O,{
      move,rot:t=>[106-79*flight(t),8*sin(flight(t)*8+i),29*sin(7*flight(t)+i)],
      scale:t=>.014+fade(t,start,start+59,start+409,start+551),step:28});
    const p=u=>[6*sin(u*PI),4*u*sin(i),u*(28+33*side*side)];
    beads.gem(b,O,[2.5,0,0],[0,3,0],[0,0,6],i%3?C.snow:C.gold);
    star.glint(b,O,i%3?8:14);
    streak.stroke(b,p,u=>3.6*(1-u)**.66,Y,7)
  }
  const fan=r.bone("Mouth",null,arc(0),{
    scale:t=>.09+.86*spout(t)+.13*bell(t,123,53),
    rot:t=>[0,t*.23,0],step:27});
  for(let i=0;i<9;i++){
    const curl=u=>{
      const angle=(i+.83*u)*TAU/9+.54*u;
      return add(arc(0),[(47+59*u)*cos(angle),24*sin(angle),(.62+.14*sin(i))*(56+53*u)*sin(angle)])
    };
    fibres.stroke(fan,curl,u=>2.85*sin(u*PI)**.63,Y,17);
    air.stroke(fan,curl,u=>13*sin(u*PI),Y,17);
    star.glint(fan,curl(.78),11)
  }
  // The lip rolls like surf. Each crescent has its own parabolic track and
  // feathers around the trailing edge. Only the centre lands on the cue.
  const lip=new Mesh(),froth=new Veil(),thread=new Veil(),splashes=new Veil();
  const breaker=t=>fade(t,46,160,622,761);
  for(let i=0;i<11;i++){
    const side=(i-5)/5, lead=27*sin(i*93)+side*side*32;
    const q=t=>sat((t-35-lead)/(615+lead*.24));
    const pos=t=>{
      const u=q(t);
      return frame(u,side*width(u)*(.78+.32*u)+11*sin(9*u+i*25),
        22+13*cos(33*i+7*u)+14*sin(PI*u));
    };
    const knot=r.bone("Curler"+i,null,O,{
      move:pos,
      rot:t=>[-36+94*q(t)+21*sin(15*q(t)+i),-26*side,side*46+13*cos(i*7)],
      scale:t=>.01+(.81+.27*cos(i*33))*fade(t,47+lead,139+lead,622+lead,727+lead),
      step:21,times:[600,647,668]});
    for(let j=0;j<2;j++){
      const flip=j%2?1:-1;
      const f=u=>{
        const a=(3.22+.67*cos(i*9)+.68*(1-j))*u+.24*j+.15*i;
        const w=(.48+.62*sin(u*PI))*(33-6*j);
        return [flip*(w*cos(a)-10)+side*u*16,-(37+j*11)*u+11*cos(u*7+j),w*sin(a)-22*u*u]
      };
      if(!j)lip.pipe(knot,f,u=>.11+5.2*sin(u*PI)**.64,i%3?C.moon:C.mint,13,4);
      froth.stroke(knot,f,u=>.27+10*sin(u*PI)**.7,Y,14);
      thread.stroke(knot,f,u=>2.57*sin(u*PI)**.55,[0,-1,.23],14);
      if(i%2)star.glint(knot,add(f(.21),[22*flip,-29,-13]),9);
      const at=add(f(.43),[9*flip,2,7+7*j]);
      beads.gem(knot,at,[2.2,0,0],[0,2,0],[0,0,3.4],j===1?C.snow:C.mint);
      splashes.glint(knot,at,8-j);
      const whip=u=>add(at,[flip*13*u,u*u*36,24*u+17*sin(PI*u)]);
      thread.stroke(knot,whip,u=>1.91*sin(PI*u),X,9)
    }
  }
  // Small rider streams fill the gaps at different speeds.
  for(let i=0;i<4;i++){
    const n=i%2?1:-1, side=i<2?1.15:.55;
    const p=u=>frame(u,n*(width(u)*side+22*sin(17*u+i*11)),34*sin(9*u+i*33)-7);
    water.band(bone,p,u=>3+9*sin(PI*u)**.7,[0,-1,.14],C.sea,38,(u,v)=>.25+.17*v+.26*sin(19*u));
    fibres.stroke(bone,p,u=>.2+(2.7+1.97*cos(29*u+i))*sin(PI*u),[0,-1,.27],38)
  }
  r.veil(lip,breaker,{priority:2});
  froth.light(r,'Foam','86dae0',t=>.52*breaker(t));
  thread.light(r,'Nib','e7fffa',breaker);
  splashes.light(r,'Aster','d5ffff',breaker);
  r.veil(water,t=>active(t)*.84,{priority:0});
  r.veil(folds,t=>active(t)*.88,{priority:1});
  r.veil(beads,active,{priority:2});
  foam.light(r,'Foam','23bfc7',t=>active(t)*.42);
  air.light(r,'Arc','3fd5ff',t=>active(t)*.53);
  fibres.light(r,'Nib','a0fff5',active);
  streak.light(r,'Nib','fffcef',active);
  star.light(r,'Aster','d5fcff',active);
  sprites(r,'Aster',54,490,27,[0,231,192],ice,{speed:210,width:137,length:40,gravity:721,sizes:[3,12,1]});
  sprites(r,'Aster',383,475,17,[8,136,225],ice,{speed:150,width:122,length:69,gravity:938,sizes:[4,8,1]});
}
module.exports={pour};
