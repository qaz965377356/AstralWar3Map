// Rain cut: five swept intervals between 0.10 and 0.35. The thin edge is
// anchored to the moving damage front; its wake deliberately trails behind.
'use strict';
const K=require('../starcourt/mesh.cjs'),{Veil,sprites}=require('../starcourt/vellum.cjs');
const {Mesh,mats:C,add,sub,mul,unit,cross,polar,sin,cos,PI,TAU,Z,Y,X,O,mix,max,min,sat,abs,fade,bell,S,spline,weight,round,smooth,anim}=K;
const {amber,ice}=require('./flood.cjs');
function blade(r,name){
  const mirror=name==='Refraction',dir=mirror?-1:1;
  const edge=new Mesh(),gold=new Mesh(),dark=new Mesh();
  const lines=new Veil(),paint=new Veil(),nibs=new Veil(),stars=new Veil(),glint=new Veil();
  const f=t=>640*sat((t-100)/250);
  const pulse=t=>fade(t,82,124,346,487);
  const wave=t=>fade(t,95,235,330,721);
  const b=r.bone('Razor',null,O,{
    move:t=>[f(t),0,41+7*sin(.019*t)],
    rot:t=>[dir*(14-29*S(t,128,359)),0,0],
    scale:t=>[.07+.93*S(t,52,118),.21+.79*S(t,34,125),.33+.67*S(t,54,131)],step:17,times:[100,150,200,250,300,350]
  });
  const arc=(u,d=0,off=0)=>{
    const z=18*sin(u*PI*1.4)+5*cos(u*10);
    return [-87*(2*u-1)**2+d,dir*(u-.5)*268,dir*z+off]
  };
  for(let j=0;j<2;j++){
    for(let i=0;i<9;i++){
      let a=i/9;
      const path=(u,v)=>{
        const w=a+u/9,ag=sin(u*PI)**.71,l=(j===0?61:37)*(.16+.84*sin(w*PI)**.76)*(.88+.31*sin(17*w+2.08*j));
        return arc(w,-v*l*(.44+.44*ag+.13*sin(7*u))-j*6,-j*11+v*(8+13*ag))
      };
      for(let h=0;h<=4;h++)for(let k=0;k<6;k++){
        const u=k/5,v=h/4,index=dark.size;
        dark.color(path(u,v),b,mirror?(j?C.sea:C.celadon):(j?C.red:C.flame),.19+.62*(1-v)+.15*cos(PI*u));
        if(h&&k)dark.quad(index-7,index-1,index,index-6)
      }
      if(!j){
        const ray=v=>path(0,v);
        gold.pipe(b,ray,u=>.99-.66*u,C.gold,3,4);
        nibs.stroke(b,ray,1.75,Z,6)
      }
    }
  }
  const bow=(u)=>arc(u,0,1);
  edge.pipe(b,bow,u=>.45+4.6*sin(PI*u)**.54,C.moon,33,5);
  nibs.stroke(b,bow,u=>.57+3.2*sin(PI*u),Z,28);
  glint.stroke(b,bow,u=>1.8+12*sin(PI*u)**.51,Z,32);
  for(const a of [0,.17,.504,.814,1]){
    const p=bow(a);
    gold.gem(b,p,[8,0,0],[0,5.8,0],[0,0,7.76],C.dawn);
    stars.glint(b,p,a===.504?46:20)
  }
  // The two long wakes taper outward like split tail fins, so the wave has
  // direction even at battle distance and the two blades read separately.
  for(const side of [-1,1]){
    const p=arc(side>0?.92:.08);
    for(let k=0;k<3;k++){
      const stroke=u=>add(p,[-(108+49*k)*u,
        side*(-33+18*k)*sin(PI*u)-28*side*u,11+14*sin(u*7+k)+u*19]);
      paint.stroke(b,stroke,u=>14*sin(PI*u)**.63,Z,19);
      lines.stroke(b,stroke,u=>(k?2.91:4.52)*sin(PI*u)**.48,Z,19);
      nibs.stroke(b,u=>add(stroke(u),[4,-3,3]),1.43,Z,18)
    }
  }
  // Short coloured splinters are born on the cleaving edge.
  for(let i=0;i<18;i++){
    const u=(i+.5)/18,p=arc(u,-9,4);
    const q=t=>add(p,[-(50+37*cos(i*12))*t,12*sin(u*19)*t,26*sin(i*17)*t+15*sin(PI*t)]);
    lines.stroke(b,q,t=>.17+sin(t*PI)**.67*2.25,i%3?Z:Y,9)
  }
  // Each wake sample unfurls only as the edge passes its own X position.
  const bones=Array.from({length:17},(_,j)=>{
    const x=j*40,t0=103+j*250/16;
    return r.bone("Stream"+j,null,[x,0,0],{
      move:t=>[0,dir*(7*sin(t*.013+j*.7)),33+19*sin(j*.46-t*.014)+12*S(t,t0,t0+166)],
      scale:t=>{const p=.012+fade(t,t0-18,t0+13,t0+116,t0+347);return [1,p,p]},step:23,times:[t0-15,t0+20]
    })
  });
  for(let i=0;i<7;i++){
    const lateral=(i-3)*34;
    const at=u=>[640*u,dir*(lateral*(.72+.27*sin(u*PI))+9*sin(11*u+i)+17*cos(4*u+i*.71)),14*sin(9*u+i*2)+14];
    const joint=u=>weight(bones,u);
    paint.stroke(joint,at,u=>(i%2?12:19)*sin(PI*u)**.75,Z,36);
    lines.stroke(joint,u=>add(at(u),[0,-4,0]),u=>(i%2?3.5:5.3)*sin(PI*u)**.42,Z,32);
    nibs.stroke(joint,u=>add(at(u),[0,1,5]),u=>1.37*sin(PI*u)**.42,Y,19);
    for(let j=0;j<5;j++){
      const u=.18+j*.152+.076*sin(71*i+j);
      stars.glint(joint(u),add(at(u),[0,4*cos(j),13+14*cos(i*4-j)]),5.3+3.3*sin(j*3.51+i))
    }
  }
  r.veil(dark,t=>pulse(t)*.87,{shade:17});
  r.veil(edge,pulse);r.veil(gold,pulse);
  paint.light(r,'Foam',mirror?'078bc6':'e44411',t=>wave(t)*.51);
  lines.light(r,'Nib',mirror?'69e7f6':'ffaf57',t=>wave(t)*.86);
  nibs.light(r,'Nib',mirror?'6ee9ff':'fff5bd',wave);
  glint.light(r,'Nib',mirror?'57fafa':'ff8835',pulse);
  stars.light(r,'Aster',mirror?'96faff':'ffe8af',t=>fade(t,95,140,380,645));
  for(let i=0;i<5;i++){
    sprites(r,'Aster',123+i*50,315,6,[i*128+68,0,48],mirror?ice:amber,{speed:156,width:208,length:28,gravity:270,sizes:[3,8,0]})
  }
}

function step(r){
  const cloth=new Veil(),nib=new Veil(),droplets=new Veil(),foil=new Mesh(),edge=new Veil(),shine=new Veil();
  const pigment=new Veil(),lead=t=>fade(t,0,69,177,569);
  const bones=Array.from({length:12},(_,i)=>{
    const x=440*i/11;
    return r.bone("Fold"+i,null,[x,0,0],{
      move:t=>[0,9*sin(.019*t+.68*i),3+7*sin(t*.012+i*.76)],
      scale:t=>{const s=.02+fade(t,0,38+2*i,114+12*i,356+i*22);return [1,s,.2+s]},
      rot:t=>[16*sin(t*.014+i*.4),0,0],step:22
    })
  });
  const b=u=>weight(bones,u);
  for(const side of [-1,1]){
    const arc=(u,v)=>[440*u,side*(87-45*v+11*cos(u*8+v))*sin(u*PI)**.46,8+(31+13*v)*sin(PI*u)**1.44+v*20];
    pigment.grid(b,arc,26,6);
    for(let i=0;i<4;i++){
      const path=u=>add(arc(u,i*.31),[0,9*sin(i+u*10),8*sin(u*17+2*i)]);
      nib.stroke(b,path,u=>(2.1+i*.57)*sin(PI*u)**.47,Z,28);
      if(!i)edge.stroke(b,u=>[440*u,88*side,11],u=>sin(PI*u)**.51*1.54,Z,21);
    }
    const splash=u=>[440*u,side*42*cos(u*PI),8+sin(PI*u)**.73*(side>0?96:67)];
    cloth.stroke(b,splash,u=>15*sin(PI*u)**.65,Y,28);
    edge.stroke(b,splash,u=>2.4*sin(PI*u)**.43,Y,28);
    for(let k=0;k<8;k++){
      const u=(k+.46)/8,p=splash(u);
      foil.gem(b(u),p,[9,0,0],[0,1.5,1.9],[0,0,5],k%3?C.celadon:C.gold);
      droplets.glint(b(u),add(p,[4,13*sin(k*13),32*cos(k*5)]),6+3*cos(k*7))
    }
  }
  for(let i=0;i<8;i++){
    const a=i*PI/4;
    const root=[416,0,0];
    const fx=r.bone("Land"+i,null,root,{
      move:t=>add([24,0,0],polar(a,72*S(t,16,323),78*bell(t,116+i*8,94))),
      scale:t=>{let s=fade(t,1,74,175,386)+.02;return [s,s,s]}
    });
    const stream=u=>add(root,polar(a+.48*u,12*u,37*u));
    foil.pipe(fx,stream,u=>.12+2.7*sin(u*PI)**.58,i%2?C.gold:C.moon,6,4);
    shine.glint(fx,stream(.83),12)
  }
  r.veil(foil,lead);
  shine.light(r,'Aster','fffacd',lead);pigment.light(r,'Foam','39e6df',t=>lead(t)*.52);
  cloth.light(r,'Arc','47bff1',lead);nib.light(r,'Nib','5beed2',lead);
  edge.light(r,'Nib','fff3ba',lead);droplets.light(r,'Aster','9bfffc',lead);
  sprites(r,'Aster',25,474,19,[440,0,19],ice,{speed:230,width:53,length:26,gravity:438,sizes:[5,12,1]})
}

function contact(r,name){
  const scatter=name==='Shatter',dew=name==='Dew';
  const bright=new Veil(),star=new Veil(),ink=new Mesh(),cut=new Veil();
  const life=t=>fade(t,0,30,92,dew?552:391);
  const point=[0,0,dew?110:60];
  for(let j=0;j<9;j++){
    const a=j*TAU/9+.17*cos(j*17);
    const b=r.bone('Split'+j,null,point,{
      move:t=>polar(a,(24+42*abs(sin(a*4)))*S(t,0,290),dew?68*S(t,0,446):46*bell(t,145+4*j,115)),
      rot:t=>[0,0,32*S(t,7,477)*(j%2?1:-1)],
      scale:t=>{const s=.02+fade(t,0,40,104,296+j*8);return [s,s,s]},step:24});
    const v=u=>add(point,polar(a+.34*u,u*(38+23*cos(j*13)),17*u+28*sin(PI*u)));
    ink.pipe(b,v,u=>.04+1.65*sin(PI*u),dew?C.gold:C.mint,5,4);
    bright.stroke(b,v,u=>.16+3.54*sin(PI*u)**.4,Z,8);
    star.glint(b,v(.58),9+7*sin(j))
  }
  const h=r.bone('Strike',null,point,{rot:t=>[0,0,10+35*S(t,0,400)],scale:t=>{const q=.02+fade(t,0,24,48,263);return [q,q,q]}});
  if(!dew&&!scatter){
    {
      const f=u=>add(point,[(u-.5)*183,11*cos(u*7),146*(u-.5)]);
      cut.stroke(h,f,u=>1.21+5.7*sin(u*PI)**1.34,Y,13);
      cut.stroke(h,f,u=>1.21+14.7*sin(u*PI)**2.4,Y,15)
    }
  }
  star.glint(h,point,34);
  r.veil(ink,t=>life(t)*.87);cut.light(r,'Nib','a9fff8',life);
  bright.light(r,'Nib',dew?'ffad3e':'47e8f2',life);
  star.light(r,'Aster',dew?'ffeb9b':'b4fffb',life);
  sprites(r,'Aster',14,317,11,point,ice,{speed:201,width:24,length:22,gravity:241,sizes:[8,5,.1]})
}
module.exports={blade,step,contact};
