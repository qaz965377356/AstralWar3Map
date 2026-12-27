// A moon window in three planes. The eaves, bracket sets and hanging lamps
// rise behind the play area. Leave the bottom of the circle open to targets.
'use strict';
const M=require('../starcourt/mesh.cjs'),{Veil,sprites}=require('../starcourt/vellum.cjs');
const {Mesh,mats:C,add,sub,mul,unit,cross,polar,sin,cos,PI,TAU,Z,Y,X,O,mix,max,min,sat,abs,round,fade,bell,S,spline,weight}=M;

function rail(mesh,b,f,n,w,h,base,trim){
  // A triangle must never interpolate between two rows of the colour atlas.
  const box=(u,k)=>{
    const mid=f(u),right=unit(cross(sub(f(min(u+.002,1)),f(max(0,u-.002))),Z));
    return add(mid,add(mul(right,w*[1,-1,-1,1][k]),[0,0,h*[1,1,-1,-1][k]]))
  };
  for(let k=0;k<4;k++)for(let j=0;j<=n;j++){
    const i=mesh.size,u=j/n,row=k===1?trim:base;
    mesh.color(box(u,k),b,row,[.44,.92,.71,.18][k]);
    mesh.color(box(u,(k+1)%4),b,row,[.92,.71,.18,.44][k]);
    if(j)mesh.link(i-2,i)
  }
}
function drum(mesh,id,p,profile,mat,n=8){
  const o=mesh.size;
  profile.forEach(([z,rad],j)=>{
    for(let i=0;i<n;i++){
      const a=TAU*(i+.5)/n;
      mesh.color(add(p,polar(a,rad,z)),id,mat,.45+.20*cos(a+1.35)+.27*(j%2));
      if(j){const k=o+j*n+i,l=o+j*n+(i+1)%n;mesh.quad(k-n,l-n,l,k)}
    }
  });
}
function portico(r){
  const main=new Mesh(),brass=new Mesh(),light=new Mesh(),jet=new Veil(),specks=new Veil();
  const inlay=new Veil(),ripples=new Veil(),fire=new Veil();
  const crest=new Mesh(),chain=new Mesh(),glass=new Mesh(),paper=new Mesh();
  const up=[0,.562,.8272],normal=[0,-.8272,.562],center=[0,142,163];
  const ring=(a,rad,lift=0)=>add(center,add([cos(a)*rad,0,0],add(mul(up,rad*sin(a)),mul(normal,lift))));
  const enter=t=>S(t,55,634),leave=t=>S(t,1930,2602);
  const luminous=t=>fade(t,168,560,1740,2205)*(.78+.22*bell(t,1460,207));
  // Alpha-tested masonry must pass the depth test until it has sunk below
  // the ground. Only the inlays and reflected light fade independently.
  const xray=t=>fade(t,0,60,2935,3000);
  // Eight curved bronze sectors lift out of the pool. The aperture itself
  // remains clear when the two fish cross and on the last impact.
  for(let j=0;j<8;j++){
    const mid=(j+.5)*TAU/8,delay=42*abs(3.5-j),rot=(j%2?1:-1);
    const part=(t)=>S(t,104+delay,612+delay);
    const local=r.bone('Arch'+j,null,ring(mid,192),{
      move:t=>{
        const q=part(t),out=leave(t);
        const spread=47*(1-q)+3*bell(t,1487,151)+62*out;
        return [spread*cos(mid),spread*sin(mid)*.42,-440*(1-q)+11*bell(t,635+delay,120)+sin(mid)*48*out-502*out**1.5]
      },
      rot:t=>[rot*(1-part(t))*27+rot*35*leave(t),0,rot*(1-part(t))*11-rot*32*leave(t)],step:45
    });
    const a=u=>mid+(u-.5)*(TAU/8-.014);
    const p=(u,d=188,h=0)=>ring(a(u),d,h);
    const sections=[[167,-4,C.ink,.64],[170,4,C.gold,.84],[173,7,C.dawn,.87],
      [178,9,C.ink,.94],[185,11,C.celadon,.72],[194,7,C.celadon,.41],
      [201,9,C.gold,.84],[205,6,C.gold,.33],[209,-5,C.ink,.59],[200,-13,C.ink,.4],[172,-9,C.ink,.58]];
    const slices=8;
    for(let k=1;k<sections.length;k++)for(let i=0;i<=slices;i++){
      const row=sections[k][2],q=main.size;
      for(const j2 of [k-1,k]){
        const [rad,depth,,value]=sections[j2];
        main.color(p(i/slices,rad,depth),local,row,value+.08*sin(i*.74+j))
      }
      if(i)main.link(q-2,q);
    }
    for(const u of [0,1]){
      const first=main.size;
      for(const [rad,depth] of sections)main.color(p(u,rad,depth),local,C.ink,.53);
      for(let k=2;k<sections.length;k++)main.faces.push(first,first+k-1,first+k)
    }
    for(const width of [172,198]){
      const f=u=>p(u,width,11);
      jet.stroke(local,f,u=>1.44+.52*sin(u*PI),normal,12)
    }
    for(let k=0;k<5;k++){
      const at=(k+.5)/5,v=2.7*(k===2?2:1);
      const pos=p(at,186,12),tangent=unit(sub(p(at+.024),p(at-.024))),
        axis=unit(sub(p(at,187),p(at,186)));
      brass.gem(local,pos,mul(tangent,k===2?9:5),mul(axis,v),mul(normal,2.5),k===2?C.gold:C.mint);
      if(k===2)specks.glint(local,add(pos,mul(normal,3)),14)
    }
    const marks=u=>p(u,214+9*sin(u*PI)**2,6);
    brass.pipe(local,marks,u=>.15+1.79*sin(u*PI)**.53,C.gold,10,3);
    inlay.stroke(local,u=>p(u,164+3*sin(u*PI),8),u=>2+6*sin(u*PI)**.6,normal,15)
  }
  for(const sign of [-1,1]){
    const base=[sign*208,128,0],pad=t=>S(t,32,381),rise=t=>S(t,100,523);
    const pillar=r.bone('Pillar'+sign,null,base,{
      move:t=>[sign*(51*(1-pad(t))+44*leave(t)),0,-409*(1-rise(t))+12*bell(t,543,89)-443*leave(t)],
      rot:t=>[0,sign*(8*(1-rise(t))+13*leave(t)),0],step:36
    });
    drum(main,pillar,base,[[-4,36],[7,47],[17,46],[25,34],[33,28],[35,18],[58,18],[61,13],[235,13],[239,19],[246,19],[250,31],[259,32]],C.ink,8);
    drum(main,pillar,base,[[55,12],[70,15.5],[201,13],[237,16]],C.red,8);
    for(const [h,w]of [[16,48],[33,28],[59,20],[78,15.5],[199,16.5],[220,17.5],[239,22],[251,31]]){
      drum(brass,pillar,base,[[h-3,w],[h+.5,w+1.55],[h+3,w]],C.gold,8)
    }
    // Curved roof profile: the ridge and all 17 shingle lines are real
    // geometry. The underside reads from a low camera.
    const roof=r.bone('Eave'+sign,pillar,add(base,[0,0,252]),{
      rot:t=>[0,sign*(-24*(1-S(t,384,651))+5.3*bell(t,684,90)),0],
      scale:t=>[.28+.72*S(t,247,537),.55+.45*S(t,227,605),1],
      move:t=>[0,0,-13*(1-S(t,244,574))+3.5*sin(t*.006)*rise(t)]
    });
    for(const back of [-1,1]){
      const tile=(u,v)=>add(base,[mix(-96,96,u)*(1-.16*v),back*(1-v)*43,259+41*v**1.47+abs(2*u-1)**2.64*28]);
      const offset=main.size;
      for(let i=0;i<=16;i++)for(let k=0;k<=4;k++){
        const q=main.size;main.color(tile(i/16,k/4),roof,C.celadon,.30+.106*k+.04*(i%3));
        if(i&&k)main.quad(q-6,q-1,q,q-5)
      }
      for(let i=1;i<16;i++){
        const u=i/16;
        main.pipe(roof,t=>add(tile(u,t),[0,0,1.5]),1.73,i%4?C.ink:C.gold,3,3)
      }
      const edge=u=>tile(u,0);
      rail(main,roof,u=>add(edge(u),[0,0,-4.8]),14,4.65,4.1,C.ink,C.celadon);
      brass.pipe(roof,edge,u=>1.66+.5*abs(2*u-1),C.gold,16,4);
      if(back<0)jet.stroke(roof,u=>add(edge(u),[0,-2.2,.7]),1.75,Y,24);
      for(const side of [0,1])brass.pipe(roof,u=>tile(side,u),2.55,C.gold,5,4);
    }
    const peak=u=>add(base,[mix(-89,89,u),0,302+35*abs(2*u-1)**2.1]);
    main.pipe(roof,peak,u=>5+2*abs(2*u-1),C.ink,14,5);
    brass.pipe(roof,u=>add(peak(u),[0,-2,4]),1.9,C.gold,16,4);
    for(const i of [0,1]){
      const p=peak(i);
      brass.leaf(roof,[p.concat(4),add(p,[i?9:-9,0,3]).concat(8),add(p,[i?11:-11,0,19]).concat(3.1),add(p,[i?7:-7,0,27]).concat(.22)],X,C.gold,C.dawn,5);
      specks.glint(roof,add(p,[i?10:-10,0,20]),13)
    }
    const crestPos=add(base,[0,0,306]);
    brass.gem(roof,crestPos,mul(X,8),mul(Y,7),mul(Z,16),C.gold);
    for(let j=0;j<3;j++){
      const hook=add(base,[sign*(38+j*22),-41,256+7*j]);
      const lamp=r.bone('Lantern'+sign+'_'+j,roof,hook,{
        rot:t=>[8*cos(t*.0054+.64*j),sign*(13*sin(.0081*t+j)+25*bell(t,545,123)),0],step:42});
      const dist=47+17*(j%2)+4*j,p=add(hook,[0,0,-dist]);
      chain.pipe(lamp,u=>add(hook,[0,0,-u*(dist+42)]),.87,C.gold,1,4);
      drum(paper,lamp,p,[[-13,4],[-9,8.3],[0,10],[9,8],[13,4]],C.red,8);
      drum(crest,lamp,p,[[-12,4],[-8,6.8],[0,9.38],[8,6.8],[12,4]],C.dawn,7);
      for(const h of [-12,12])drum(brass,lamp,p,[[h-1.5,5],[h+1.5,6]],C.gold,7);
      brass.gem(lamp,add(p,[0,0,-32]),[2.9,0,0],[0,2.9,0],[0,0,10],C.red);
      specks.glint(lamp,add(p,[0,-9,0]),19);
      fire.star(lamp,add(p,[0,-11,1]),23,22,X,up)
    }
    for(let j=0;j<3;j++){
      const angle=.48+j*.29;
      const f=u=>add(base,[sign*(28+135*u),-33*u*u,33+100*u*angle+27*sin(PI*u)]);
      brass.pipe(pillar,f,u=>.36+3.65*(1-u)**.76,j===1?C.gold:C.celadon,14,4);
      jet.stroke(pillar,f,u=>4.7*sin(PI*u)**.66,[0,-1,.32],18);
      for(let i=0;i<5;i++){
        const t=.41+.11*i,p=f(t);
        brass.leaf(pillar,[p.concat(.1),add(p,[6*sign,-3,10]).concat(3.75),add(p,[sign*(7+i),-4,21]).concat(.11)],X,C.celadon,C.mint,4)
      }
    }
  }
  // A crown and red silk knots break the symmetry of a plain geometric ring.
  const mount=ring(PI/2,206);
  const crestId=r.bone('Lotus',null,mount,{
    move:t=>[0,0,-478*(1-S(t,255,782))+8*bell(t,798,101)-500*leave(t)**1.5],
    rot:t=>[0,12*(1-S(t,43,842)),0],step:37
  });
  const pp=(x,y,z=0)=>add(add(mount,mul(X,x)),add(mul(up,y),mul(normal,z)));
  for(let i=-3;i<=3;i++){
    const dir=i/3,q=abs(dir);
    const axis=unit(add(mul(X,cos(dir*1.42)),mul(up,-sin(dir*1.42))));
    const f=(x,y,z,w)=>pp(x,y,z).concat(w);
    brass.leaf(crestId,[f(11*dir,-12,13,.12),f(29*dir,9,18,8+4*(1-q)),f(55*dir,35-22*q,15,6),f(71*dir,64-53*q,12,.07)],axis,i%2?C.gold:C.celadon,i%2?C.dawn:C.mint,7)
  }
  brass.gem(crestId,pp(0,3,27),mul(X,18),mul(up,28),mul(normal,10),C.gold);
  brass.gem(crestId,pp(0,3,36),mul(X,10),mul(up,20),mul(normal,6),C.red);
  specks.glint(crestId,pp(0,6,43),24);
  for(let side of [-1,1]){
    for(let i=0;i<2;i++){
      const f=u=>pp(side*(12+u*(110+14*i)),-1-(48+12*i)*sin(u*PI*.79)-42*u,17+i*3);
      brass.pipe(crestId,f,i?1.14:2.37,i?C.gold:C.red,14,4);
      if(!i)for(let k=0;k<7;k++){
        const pos=f(.12+k*.11);
        brass.gem(crestId,pos,mul(X,3.7),mul(normal,2.9),mul(up,k%2?8:4.3),C.gold)
      }
    }
  }
  // Light only the very edge of the aperture. No picture plane through the middle.
  const halo=r.bone('Waterline',null,center,{
    scale:t=>{const a=.72+.28*S(t,233,540)+.081*bell(t,1550,106)+.27*S(t,2194,2590);return [a,a,a]}});
  for(let j=0;j<4;j++){
    const phase=PI*j/2;
    ripples.grid(halo,(u,v)=>ring(phase+.08+(PI/2-.21)*u+.36*v,160-v*(21+24*sin(PI*u)**2)+3*sin(u*14),-8),24,3)
  }
  for(const part of [main,brass]) {
    r.solid(part,xray,{shade:17});
    // The doorway yields the spotlight to the impact without fading an
    // alpha-tested mesh through its cutoff. Desaturate into blue shadow.
    r.m.GeosetAnims.at(-1).Color=r.track([[0,[1,1,1]],[1750,[1,1,1]],
      [1940,[.82,.88,.92]],[2110,[.41,.57,.69]],[2230,[.16,.32,.39]],
      [2300,[.42,.54,.63]],[2450,[.19,.3,.42]]],'p',[1,1,1])
  }
  r.veil(chain,luminous);r.veil(paper,luminous);
  r.veil(crest,t=>.65*luminous(t));
  ripples.light(r,'Foam','92fff4',t=>fade(t,299,665,1700,2125)*.64);
  inlay.light(r,'Nib','ffcf6b',t=>luminous(t)*(.76+.23*sin(.012*t)));
  jet.light(r,'Nib','ffefaa',t=>luminous(t)*.83);
  fire.light(r,'Aster','ff8534',t=>.85*luminous(t));
  specks.light(r,'Aster','fff7aa',t=>luminous(t)*(.74+.25*sin(t*.021)));
  for(let i=0;i<8;i++){
    const point=ring((.5+i)*TAU/8,186,8);
    sprites(r,'Aster',round(475+abs(3.5-i)*38),627,7,point,['ffffce','f3c87e','ed6f45'],{speed:102,width:18,length:28,gravity:82,sizes:[3.6,9.6,1]})
  }
}
module.exports={portico,drum,rail};
