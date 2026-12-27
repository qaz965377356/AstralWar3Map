'use strict';
const M=require('../starcourt/mesh.cjs');
const {Veil,sprites,wind}=require('../starcourt/vellum.cjs');
const {Mesh,mats:C,add,sub,mul,unit,cross,polar,sin,cos,PI,TAU,Z,Y,X,O,mix,max,min,sat,abs,fade,bell,S,spline,weight,round,smooth}=M;
const amber=['fffcee','f9cb66','e97729'], ice=['ffffff','9cf7ff','097cbe'];
function water(r){
  const sea=new Mesh(),height=new Mesh(),ink=new Mesh(),filament=new Veil(),tube=new Veil(),wires=new Veil(),stars=new Veil();
  const spindrift=new Veil(),wash=new Veil(),paper=new Veil(),fragments=new Mesh(),current=new Veil(),cloud=new Veil();
  const onset=t=>1-(1-sat(t/243))**2.9;
  const ebb=t=>S(t,2235,3030);
  const enter=t=>fade(t,16,204,2160,2920);
  const shape=t=>.07+.89*onset(t)+.04*S(t,305,541)-.094*ebb(t);
  const force=t=>bell(t,249,118)+.69*bell(t,885,203)+1.12*bell(t,2190,179);
  const pool=r.bone("Spring",null,O,{scale:t=>[shape(t),shape(t),1],rot:t=>[0,0,68+17*sin(t*.0014)]});
  const floor=r.bone('Grotto',pool,O,{rot:t=>[0,0,-17*t*.001]});
  // Brush the water into the trough between the crests. The centre is
  // unpainted so creature silhouettes and enemy warnings remain readable.
  const bands=8,N=84;
  for(let j=0;j<bands;j++){
    const v=j/(bands-1);
    for(let i=0;i<N;i++){
      const a=i/N*TAU-.84*v;
      const radius=63+v*337+12*sin(7*a+v)*sin(PI*v);
      sea.color(polar(a,radius,3+4*v),floor,C.ink,.21+v*.69+.1*sin(6*a+v*2.8));
      if(j){const k=N*j+i,k1=j*N+(i+1)%N;sea.quad(k-N,k1-N,k1,k)}
    }
  }
  // Separated, scalloped crests. A wave's advancing lip is a different edge
  // from its foam and its breaking water, so it also reads edge-on.
  for(let j=0;j<9;j++){
    const a=TAU*j/9,dir=j%2?-1:1;
    const phase=j*218;
    const b=r.bone('Wave'+j,pool,O,{
      rot:t=>[0,0,32+((t/1000)*41+9*sin(t*.006+j))],
      scale:t=>{let k=.97+.027*cos(t*.008+j);
        return [k,k,.12+(.57+.19*sin(.007*t+j))*onset(t)+.76*force(t-phase*.04)+.32*bell(t,1710-47*j,186)]},step:33});
    const f=(u,v)=>{
      // Narrow both ends. The old broad fan had a straight visible edge
      // where adjacent sectors slid apart on the rotating water.
      const p=sin(PI*u)**.76;
      const angle=a+(.66+.21*cos(3*j))*u+.068*sin(3*u+j)+.043*(v-.5)*p;
      const rad=236+94*u+30*cos(j*13)+18*sin(9*u+j)*p+
        (.12+p*(37+14*sin(j*2)))*(v-.5);
      const h=(18+11*sin(j*7+u*5)+10*sin(11*u+j)+6*cos(14*u+v*4))*v*v;
      return polar(angle,rad,6+p*(5+h))
    };
    // Curves turn back into themselves, with forked whitecaps and droplets.
    for(let k=0;k<3;k++){
      const tint=k===2?C.sea:k===1?C.celadon:C.ink;
      const off=height.size;
      for(let l=0;l<=16;l++)for(let v=0;v<3;v++){
        const u=l/16,idx=height.size;
        height.color(f(u,(k+v/2)/3),b,tint,.28+.27*(v/2)+.12*sin(PI*u)+.081*cos(u*18+j));
        if(l&&v)height.quad(idx-4,idx-1,idx,idx-3)
      }
    }
    spindrift.grid(b,(u,v)=>add(f(u,.43+.57*v),[0,0,2.5]),18,3);
    for(let z=0;z<3;z++){
      const p=u=>f(u,.37+.313*z+.023*sin(17*u+j));
      filament.stroke(b,p,u=>(z===2?3.54:2.14)*sin(PI*u)**.62,Z,19);
      if(z===2){
        for(let k=0;k<6;k++){
          const u=.09+.143*k,origin=p(u),normal=unit(sub(p(u+.012),p(u-.01)));
          const q=t=>add(origin,add(mul(normal,t*(23+13*sin(k*4+j))),polar(a+u,7*t,12*sin(PI*t)+3*t)));
          wires.stroke(b,q,t=>.31+2.1*sin(PI*t)**.84,Y,6);
          const drop=add(q(.92),polar(a+.7*k,6,16+11*cos(k+j)));
          fragments.gem(b,drop,[1.8,0,0],[0,1.93,0],[0,0,3.1],C.snow);
          if(k%2===0)stars.glint(b,drop,7.4+cos(j*2.2+k)*3)
        }
      }
    }
    const drift=r.bone("Stream"+j,pool,O,{rot:t=>[0,0,t*.036+11*cos(.004*t+phase)]});
    const flow=(u,v)=>polar(a+1.7*u+.038*cos(j+u*5)+.07*v,129+179*u+32*v+13*sin(j+7*u),4+6*u+6*sin(PI*v));
    wash.grid(drift,flow,20,3);
    for(let i=0;i<2;i++)current.stroke(drift,u=>flow(u,i*.8),u=>2.3*sin(PI*u)**.71,Z,18);
    for(let i=0;i<4;i++){
      const h=u=>polar(a+u*.527+.032*i,372+4.5*i+3*sin(6*u+i),7+2*sin(u*6));
      tube.stroke(drift,h,u=>sin(u*PI)**.5*(i?1.08:2.2),Z,14)
    }
  }
  const edge=r.bone('Bank',null,O,{scale:t=>[onset(t),onset(t),1]});
  // Radius 400 is the actual edge of the cast at every damage sample.
  for(let i=0;i<16;i++){
    const a=TAU*i/16;
    const path=u=>polar(a+u*.365,400,7);
    ink.pipe(edge,path,.81,i%4===0?C.gold:C.celadon,6,3);
    tube.stroke(edge,path,1.38,Z,12);
    if(i%2===0){
      const pos=polar(a,400,9);ink.gem(edge,pos,polar(a,9,0),polar(a+PI/2,3,0),[0,0,4.7],C.gold);
      stars.glint(edge,pos,13.3)
    }
  }
  // Drops converge on the aperture at the catch beat, from different heights.
  for(let k=0;k<16;k++){
    const a=k*TAU/16,at=1270+k*10;
    const b=r.bone("RisingRain"+k,null,O,{
      move:t=>{
        const q=S(t,at-740,at+228);
        return add([0,254*q,188*q],polar(a+.7*q,(1-q)*315,17+47*sin(q*PI)))
      },
      scale:t=>{const v=.015+fade(t,at-728,at-527,at+62,at+251);return [v,v,v]}
    });
    for(let i=0;i<3;i++){
      const p=polar(i+4*k,9+15*i,7+28*i);
      fragments.gem(b,p,mul(X,1.9),mul(Y,2.5),mul(Z,7),k%2?C.mint:C.gold);
      stars.glint(b,p,9.9)
    }
  }
  require('./pressure.cjs').gather(r);
  r.veil(sea,t=>.295*enter(t),{priority:-3});
  r.veil(height,t=>.60*enter(t),{priority:0,shade:17});
  r.veil(fragments,t=>.92*enter(t));
  r.veil(ink,t=>.85*fade(t,8,212,2265,2675));
  wash.light(r,'Foam','30b5c0',t=>.23*enter(t));
  current.light(r,'Nib','71dbf4',t=>.62*enter(t));
  filament.light(r,'Nib','aefafa',t=>.81*enter(t));
  spindrift.light(r,'Foam','b3f6ff',t=>.57*enter(t));
  stars.light(r,'Aster','b4ffff',t=>enter(t)*(.84+.148*sin(t*.017)));
  wires.light(r,'Nib','f1fffd',t=>enter(t)*.99);
  tube.light(r,'Nib','58dfe6',t=>fade(t,0,214,2220,2760)*.91);
  for(let i=0;i<11;i++){
    const p=polar(TAU*i/11,279,58),at=85+(i%3)*41;
    sprites(r,'Aster',at,694,7,p,ice,{speed:145,width:66,length:52,gravity:238,sizes:[4,9,2]});
    sprites(r,'Aster',776+(i%5)*45,893,6,p,amber,{speed:176,width:37,length:32,gravity:281,sizes:[3,7,1]});
  }
}
module.exports={water,amber,ice};
