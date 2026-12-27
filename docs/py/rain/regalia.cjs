// Small gold carp hairpin, inlaid cuffs and the silk fins of the sash.
'use strict';
const {mats:C,PI,TAU,cos,sin,abs,mul,add,sub,polar,spline,weight,X,Y,Z}=require('../starcourt/mesh.cjs');
module.exports=function dress({index,thread:t,bob,portrait}){
  const head=index(5),body=index(3),pin=[8.45,10.36,151.05];
  function fin(bone,curve,normal,mat,n=7){
    const o=t.size;
    for(let i=0;i<=n;i++){
      const u=i/n,[x,y,z,w]=spline(curve,u),v=[x,y,z];
      const id=typeof bone==='function'?bone(u):bone;
      t.color(sub(v,mul(normal,w)),id,mat,.39+.19*u);
      t.color(add(v,[.28,0,.27]),id,mat,1-.38*u);
      t.color(add(v,mul(normal,w)),id,mat,.21+.5*u);
      if(i){
        const k=o+3*(i-1);
        t.link(k,k+3);t.link(k+1,k+4)
      }
    }
  }
  // Kingfisher feathers inlaid into a lacquered double comb.
  for(let i=0;i<2;i++){
    t.pipe(head,u=>add(pin,[-6.3*u,(7+4*i)*u,(i?4:11.6)*u]),.245,C.gold,3,5);
    const e=add(pin,[-6.3,7+4*i,i?4:11.6]);
    t.gem(head,e,X,Y,mul(Z,1.85),C.mint)
  }
  for(let i=0;i<5;i++){
    const angle=.09+i*.46,ext=10.1-1.9*sin(i*.72);
    const path=[[-.12,.23,0,.08],[.22,4.5,1.19,1.53],[-.76,ext*.76,1.54,1.25],[-1.2,ext,1.06,.01]];
    fin(head,path.map(([x,y,z,w])=>[pin[0]+x,pin[1]+y*cos(angle)-z*sin(angle),pin[2]+y*sin(angle)+z*cos(angle),w]),
      [0,-sin(angle),cos(angle)],i%2?C.gold:C.red,6)
  }
  t.globe(head,add(pin,[1.2,-.1,.35]),[2.2,2.47,2.46],C.gold,8,4);
  t.gem(head,add(pin,[2.94,-.19,.42]),mul(Y,1.68),mul(Z,1.82),mul(X,1.65),C.celadon);
  const silk=add(pin,[-.27,4.33,1.2]);
  const thread=bob("Pearl",head,silk,(u,s)=>[2+8*sin(u*TAU),4+sin(u*2*TAU)*6,0]);
  for(let i=0;i<2;i++){
    const end=add(silk,[-1,2.3*i-1,-8-5*i]);
    t.pipe(thread,u=>add(silk,mul(sub(end,silk),u)),.19,C.gold,1,4);
    t.gem(thread,end,mul(X,.98),mul(Y,.99),mul(Z,1.41),C.snow);
    t.gem(thread,add(end,[0,0,-3.7]),mul(X,1.05),mul(Y,1.1),mul(Z,2.38),i?C.red:C.gold)
  }
  // Shoulder ornament and embroidered collar. A thin high-contrast line
  // stays legible below the portrait when the HUD downscales to 64 px.
  for(const s of [-1,1]){
    const arc=[[3.84,s*2.31,134.19],[6.37,s*5.22,132.36],[10.7,s*4.32,128.3],[13.34,s*2.11,125.3],[13.55,0,124.1]];
    t.pipe(body,u=>spline(arc,u),.23,C.gold,13,5);
    const k=s<0?index(84):index(121);
    const g=[5.2,s*13,130.9];
    fin(k,[[6.1,s*8.4,129.62,.3],[6.9,s*12,131.4,1.24],[4.4,s*17.28,132.5,1.01],[.77,s*22.6,135.47,.02]],[.5,0,1],C.gold,7);
    fin(k,[[5.3,s*8.5,128.9,.2],[5.92,s*15,130.7,2.1],[4.9,s*20.3,130.95,1.14],[3.5,s*24.5,131.8,.04]],[.56,0,.9],C.celadon,8);
    t.gem(k,g,[1.5,0,0],[0,2.05,0],[0,0,2.61],C.red)
  }
  const neck=index(4);
  t.pipe(neck,u=>[4.92*cos(TAU*u),5.32*sin(TAU*u),134.6],.235,C.gold,17,4);
  t.gem(neck,[5.22,0,134],Y,[0,0,1.81],X,C.red);
  t.gem(neck,[5.94,0,131.75],Y,[0,0,1.59],X,C.gold);
  if(portrait)return;
  // A pair of jointed swallow tails continues the turn after the feet stop.
  for(let s of [-1,1]){
    const suff=s<0?'R':'L';
    const start=[-5.2,s*6.2,108];
    const path=[start.concat(1.2),[-10,s*13.1,99.6,5.1],[-23,s*23,83,6.16],[-46,s*20.45,70,4.23],[-67,s*33.15,56,2.19],[-81,s*33.92,62,.13]];
    const chain=[];
    for(let j=0;j<3;j++){
      const p=spline(path,j*.29).slice(0,3);
      const motion=bob("Train"+suff+j,chain[j-1]??index(0),p,(u,act)=>{
        const move=act==='Walk',angle=TAU*u-.86*j+s*.64;
        const spin=act==='Spell Four'?sin(PI*u)**2:0;
        return [s*3.2*sin(angle), (move?12:1)+3.45*cos(angle)+spin*5,
                s*3.57*sin(angle+.28)+spin*(j===2?23:-26)]
      },16);
      chain.push(motion)
    }
    const w=u=>weight(chain,Math.min(1,1.36*u));
    fin(w,path,[.12,s*.81,-.82],C.red,17);
    fin(w,path.map(([x,y,z,g])=>[x+.21,y+.82*s*g,z-.80*g,.144*g]),[.13,s*.81,-.82],C.gold,17);
    fin(w,path.map(([x,y,z,g],j)=>[x*.89,y-.43*s*g,z-.75*j*j-.74*g,g*.62]),[.16,s*.84,-.8],C.dawn,13);
    t.gem(chain[2],[-80.48,s*33.93,61.7],X,[0,1.35,0],[0,0,2.7],C.mint);
    // At the knees and boots use the original calf joint, not a world offset.
    const shin=index(s<0?216:220);
    const n=12;
    for(let j=0;j<2;j++){
      const base=t.size;
      for(let h=0;h<=n;h++){
        const a=TAU*h/n;
        for(let k=0;k<2;k++){
          const z=38.7+j*1.71+k*.8+2.47*cos(a);
          t.color([-2.51+5.39*cos(a),7.5*s+4.87*sin(a),z],shin,j?C.gold:C.red,.51+.22*cos(a+.8)+.16*k)
        }
        if(h)t.link(base+2*h-2,base+2*h)
      }
    }
    t.gem(shin,[2.68,7*s,41.7],mul(X,1.84),mul(Y,1.79),mul(Z,2.88),C.red)
  }
  const waist=index(1);
  t.pipe(waist,u=>[3+9*cos(TAU*u),10.2*sin(TAU*u),108+sin(TAU*u)],1.48,C.red,18,5);
  t.gem(waist,[12.76,0,108],mul(X,1.3),mul(Y,3.2),mul(Z,3.45),C.gold);
  t.gem(waist,[13.86,0,108],mul(X,1.6),mul(Y,1.82),mul(Z,2.21),C.celadon)
};
