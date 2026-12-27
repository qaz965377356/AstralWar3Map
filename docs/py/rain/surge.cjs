'use strict';
const K=require('../starcourt/mesh.cjs'),{Veil,sprites}=require('../starcourt/vellum.cjs');
const {Mesh,mats:C,add,sub,mul,unit,cross,polar,sin,cos,PI,TAU,Z,Y,X,O,mix,max,min,sat,abs,fade,bell,S,spline,weight,round,smooth,anim}=K;
const {ice,amber}=require('./flood.cjs');
const out=t=>1-(1-sat(t))**3;

function pearl(r){
  const jewelry=new Mesh(),a=new Veil(),thin=new Veil(),winds=new Veil(),focus=new Veil();
  const pulse=t=>fade(t,0,54,515,609);
  const drop=r.bone('RainPearl',null,O,{
    move:t=>[0,-16,283-159*(t/550)**1.53],
    scale:t=>{let s=.81+.23*bell(t,109,85)+.18*bell(t,420,86);return[s,s,s]},
    rot:t=>[0,0,t*.37],step:19});
  jewelry.globe(drop,O,[14,14,17],C.gold,14,9);
  jewelry.gem(drop,[0,0,20],[8,0,0],[0,8,0],[0,0,23],C.moon);
  a.glint(drop,O,49);a.glint(drop,[0,0,23],24);
  for(let i=0;i<5;i++){
    const start=i*TAU/5;
    const p=u=>polar(start+u*.88,15+12*u,u*61);
    thin.stroke(drop,p,u=>.23+2.7*sin(u*PI),Z,13)
  }
  for(let s of [-1,1]){
    const b=r.bone('Catch'+s,null,O,{
      move:t=>[s*(105-69*smooth(t/546)),0,192+42*sin(PI*t/550)-78*smooth(t/550)],
      rot:t=>[0,s*(26-52*t/550),0]});
    for(let j=0;j<3;j++){
      const f=u=>[s*(44+14*j)*sin(PI*u*.73),7*j,65*(u-.51)-j*13];
      jewelry.pipe(b,f,u=>.31+sin(u*PI)**.63*(4.16-j),j?C.gold:C.dawn,11,4);
      thin.stroke(b,f,u=>9*sin(PI*u)**.67,Y,14);
      focus.glint(b,f(.61),12)
    }
  }
  const halo=r.bone('Beat',null,[0,0,8],{
    scale:t=>{const k=1-.87*smooth((t-50)/498);return [k,k,1]},rot:t=>[0,0,t*.22]});
  for(let i=0;i<6;i++){
    const arc=u=>polar((i+.87*u)*TAU/6,174,9);
    jewelry.pipe(halo,arc,1.94,C.gold,9,5);winds.stroke(halo,arc,6.7,Z,12);
    focus.glint(halo,arc(.834),18)
  }
  r.veil(jewelry,pulse);thin.light(r,'Nib','ffb834',pulse);
  a.light(r,'Aster','fff4aa',pulse);winds.light(r,'Nib','ffd847',pulse);
  focus.light(r,'Aster','fff9af',pulse)
}

function crash(r,name){
  const gold=name==='Cloudbreak',grand=name!=='Ripple',short=!grand;
  const R=400, duration=r.duration;
  const palette=gold?amber:ice;
  const body=new Mesh(),peaks=new Mesh(),scales=new Mesh(),rays=new Veil(),core=new Veil(),
    foam=new Veil(),lines=new Veil(),motes=new Veil(),spray=new Veil(),tips=new Veil(),halo=new Veil(),flare=new Veil();
  const life=t=>fade(t,0,42,duration*.225,duration*.91);
  const wave=t=>fade(t,0,47,duration*.18,duration*.64);
  const crest=t=>fade(t,4,58,duration*.35,duration*.91);
  // Four phases: cut at contact, fast flat front, curling splash and
  // individual pearl droplets travelling ballistically on the way down.
  const shock=r.bone('Brake',null,O,{
    scale:t=>{const v=.23+.77*out(t/(short?201:320));return [v,v,1]},
    rot:t=>[0,0,18*S(t,0,duration*.8)],step:27
  });
  const shards=short?6:12;
  for(let i=0;i<shards;i++){
    const a=TAU*i/shards,delta=(TAU/shards)*.95;
    const arc=(u,v)=>polar(a+u*delta+.16*v,R-9-35*(1-v)*sin(PI*u),7+12*sin(u*PI)*v);
    const band=u=>arc(u,.93);
    body.pipe(shock,band,u=>.36+(short?1.08:2.71)*sin(PI*u)**.5,gold?C.gold:C.mint,8,3);
    lines.stroke(shock,band,u=>(short?4:10)*sin(PI*u)**.63,Z,16);
    if(!short)foam.grid(shock,arc,10,2);
    const inner=u=>polar(a+.49*u+u*.11,R*(.42+.56*u),8+.7*sin(u*21));
    lines.stroke(shock,inner,u=>sin(PI*u)**.85*2.81,Z,15);
    const p=polar(a,R*.91,12+8*cos(a));
    tips.glint(shock,p,short?9:17);
  }
  const petalCount=short?0:11;
  for(let j=0;j<petalCount;j++){
    const a=TAU*(j+.13*cos(7*j))/petalCount;
    const f=.72+.14*sin(j*11)+.13*cos(j*4);
    const h=332*f,dist=R*(.62+.20*cos(j*5+.1)),delay=j*7;
    const b=r.bone("Petal"+j,null,O,{
      scale:t=>{
        const w=t-delay,x=.03+.88*out(w/248)+.31*S(w,202,duration*.79);
        return [x,x,.015+out(w/198)*(1-.999*S(w,155,duration*.704))]
      },
      rot:t=>[0,0,-21+31*S(t,0,338)+21*S(t,339,duration)],step:25});
    const vein=(u,v=0)=>{
      const w=sin(PI*u)**.64, bend=j%2?.32:.13;
      const a1=a+bend*u+.131*v*w+.052*sin(j+u*4.1);
      const x=dist*(.041+.863*u+.096*sin(u*PI)+v*.096*w);
      const rise=(.67+.19*sin(j*6.53)-.19*v)*sin(u*(2.49+.29*cos(j*3.05)))+.063*sin(5*u);
      return polar(a1,x,4+h*u**.31*rise+19*w*sin(3*u+3.6*v))
    };
    const cols=17;
    for(let row=0;row<=4;row++)for(let i=0;i<=cols;i++){
      const u=i/cols,v=row*.5-1,n=peaks.size;
      peaks.color(vein(u,v),b, j%2?(gold?C.dawn:C.celadon):(gold?C.flame:C.sea),.18+.16*row+.1*sin(21*u+j));
      if(row&&i)peaks.quad(n-cols-2,n-cols-1,n,n-1)
    }
    spray.grid(b,(u,v)=>vein(u,v*2-1),17,4);
    for(let strand=0;strand<5;strand++){
      const fil=u=>{
        const p=vein(u,-1+strand*.45);
        return add(p,polar(a+1.56,(8+9*cos(strand*12+j))*sin(6*u+j),16*sin(8*u+strand)+6*strand))
      };
      const n=polar(a+1.57,1,.32);
      const width=1.9+2.2*(strand%3);
      core.stroke(b,fil,u=>width*sin(PI*u)**.54,n,15);
      lines.stroke(b,u=>add(fil(u),[0,0,1.9]),u=>sin(PI*u)**.74*width*1.48,n,17);
      const q=fil(.44+.083*strand);
      motes.glint(b,q,6+3*sin(strand*j))
    }
    for(const s of [-1,1]){
      const edge=u=>vein(u,s);
      lines.stroke(b,edge,u=>1.8+3.1*sin(PI*u)**.61,polar(a,1,.06),16);
      for(let k=0;k<4;k++){
        const p=edge(.44+.137*k),u0=.14+k*.055;
        const sp=u=>add(p,polar(a+.42+s*.27,44*u,(14+4*k)*sin(PI*u)-21*u*u));
        core.stroke(b,sp,u=>.25+2.24*sin(PI*u),polar(a+1.58,1,0),6);
        const q=add(sp(.91),[s*4,0,11+6*cos(k+j)]);
        scales.gem(b,q,[1.49,0,0],[0,2,0],[0,0,3.88],C.moon);
        motes.glint(b,q,5.4+2*sin(15*k+j))
      }
    }
    const hail=r.bone('Hail'+j,null,O,{
      move:t=>{const x=sat((t-delay)/(duration*.92));return polar(a+.26,x*dist,4+4*x*(1-x)*h)},
      rot:t=>[0,239*t/duration,47*t/duration],step:24});
    for(let l=0;l<6;l++){
      const v=polar(l*5+j,l*8,16*cos(j*11+l*3));
      scales.gem(hail,v,[2.4,0,0],[0,3.5,0],[0,0,4+3*sin(l+j)],l%2?C.snow:gold?C.gold:C.mint);
      motes.glint(hail,add(v,[2,0,3]),6+3*cos(l*4))
    }
  }
  if(!short){
    const flood=r.bone('Core',null,O,{
      move:t=>[0,0,5+56*bell(t,141,94)],scale:t=>{const v=.04+fade(t,0,61,121,327);return [v,v,v]},step:18});
    const size=1;
    for(let i=0;i<33;i++){
      const a=i*TAU/23+sin(i*47)*.23;
      const p=polar(a,size*(101+87*cos(3*a+i)+55*(i%3)),size*(147+128*sin(7*a)+25));
      const f=u=>add(mul(p,u),[8*sin(PI*u+a),4*cos(9*u+a),u*12]);
      rays.stroke(flood,f,u=>(i%3===0?10.2:4.1)*sin(PI*u)**.72,polar(a+.6,.94,.44),5);
      core.stroke(flood,f,u=>.22+1.73*sin(PI*u),polar(a+.8,.9,.48),5);
      if(i%4===0)tips.glint(flood,p,13+5*sin(a))
    }
    flare.glint(flood,[0,0,61],135*size);
    for(const u of [0,.5,1]){
      const f=t=>polar(TAU*t,113+95*u,43+76*(1-u)+28*sin(8*t+u*4));
      lines.stroke(flood,f,t=>sin(t*PI)**.59*3.6,Z,42)
    }
    for(let i=0;i<4;i++){
      sprites(r,'Aster',29+i*19,621,9,polar(i*PI*.5,53,48),palette,
        {speed:414,variation:.58,gravity:692,width:42,length:51,sizes:[4,11,1]})
    }
  }
  if(grand){
    // A second crest splits slightly later than the outward pressure front.
    // Each fork falls at its own speed instead of shrinking a flat rosette.
    for(let j=0;j<9;j++){
      const a=j*TAU/9+.35,n=polar(a+1.57,1,.45),t0=38+(j%4)*19;
      const h=(gold?346:276)*(1.05+.26*sin(7*j));
      const jet=r.bone('Leap'+j,null,O,{
        scale:t=>{const q=out((t-t0)/368),v=out((t-t0)/184)*(1-S(t,t0+172,691+j*18));return [.01+q,.01+q,.012+v]},
        move:t=>polar(a,42*S(t,t0,359),16*S(t,t0,t0+120)),step:29});
      for(let k=0;k<3;k++){
        const f=u=>polar(a+.15*sin(6*u+k),u**1.48*(86+45*cos(j)+16*k),h*(1-.14*k)*sin(u*2.34));
        lines.stroke(jet,f,u=>.08+(5+k*2.6)*sin(u*PI)**1.14,n,15);
        core.stroke(jet,f,u=>2.28*sin(u*PI)**.65,n,15);
        const split=t=>add(f(.62),polar(a+.67*cos(k*24),53*t,t*(33+11*k)-81*t*t));
        rays.stroke(jet,split,u=>sin(PI*u)**.57*3.35,n,7);
        for(let p=0;p<4;p++){
          const v=add(split(.47+.16*p),polar(a+2*k,6*p,16+9*sin(3*j+p)));
          scales.gem(jet,v,[1.8,0,0],[0,1.6,0],[0,0,3+k*1.4],k%2?C.moon:C.gold);
          if(p%2===0)motes.glint(jet,v,7.1)
        }
      }
    }
  }
  if(grand)require('./pressure.cjs').breakWater(r,gold);
  const edgeColor=gold?'ffdf8f':'73effa',flash=gold?'fff5b2':'deffff';
  r.veil(body,wave);
  if(peaks.size){
    r.veil(peaks,t=>fade(t,0,54,175,425)*(gold?.41:.46),{shade:17});
    r.veil(scales,t=>life(t)*.96);
    spray.light(r,'Foam',gold?'ff8b23':'189ec8',t=>crest(t)*.61);
    motes.light(r,'Aster',flash,life);
    rays.light(r,'Nib',edgeColor,wave);
    core.light(r,'Nib',flash,life);
    flare.light(r,'Aster',flash,wave)
  }
  foam.light(r,'Foam',edgeColor,t=>wave(t)*.58);
  lines.light(r,'Nib',edgeColor,wave);
  tips.light(r,'Aster',flash,wave)
}

module.exports={pearl,crash};
