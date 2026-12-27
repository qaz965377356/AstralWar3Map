// Arc-length follow rig. A change of speed at the crest should not stretch the
// caudal joint. Travel is authored in world units and sampled into MDX tracks.
'use strict';
const M=require('../starcourt/mesh.cjs');
const {Veil,sprites}=require('../starcourt/vellum.cjs');
const {path,root,add,sub,mul,cross,unit,dot,polar,mats:C,anim,Mesh,weight,mix,sat,PI,TAU,sin,cos,abs,sqrt,min,max,hypot,round,spline,S,fade,bell,assert,X,Y,Z,O}=M;
const {quat}=require(path.join(root,'tools/vfx_toolkit/node_modules/gl-matrix'));
const chart={Shu:[C.red,C.dawn,C.flame,'ffc483','ffd2aa'],
  Lan:[C.celadon,C.snow,C.mint,'7ae1fc','8ffbff'],Jin:[C.gold,C.dawn,C.red,'fff18a','ffd832']};
const curve=(v,u)=>spline(v,sat(u));
function pathAt(points,t) {
  // Piecewise Hermite with actual knot times and continuous tangent.
  const n=points.length;
  for(const [k,j] of [[0,1],[n-1,n-2]]){
    if(k===0?t<points[k][0]:t>points[k][0]){
      const p=points[k],q=points[j];
      return p.slice(1).map((x,i)=>x+(q[i+1]-x)*(t-p[0])/(q[0]-p[0]))
    }
  }
  let i=0;while(i<n-2&&points[i+1][0]<t)i++;
  const a=points[max(0,i-1)],b=points[i],c=points[i+1],d=points[min(n-1,i+2)];
  const dt=c[0]-b[0],u=(t-b[0])/dt;
  return b.slice(1).map((x,k)=>{
    const j=k+1,dy=c[j]-x,dp=(c[j]-a[j])*dt/(c[0]-a[0]),dr=(d[j]-b[j])*dt/(d[0]-b[0]);
    return x+u*dp+u*u*(3*dy-2*dp-dr)+u*u*u*(-2*dy+dp+dr)
  })
}
function follow(c,duration,step=5){
  let start=-2000,end=duration+100,loc=[],arcs=[],total=0;
  for(let t=start;t<=end;t+=step){
    const p=c(t);
    if(loc.length)total+=hypot(...sub(p,loc.at(-1)));
    loc.push(p);arcs.push(total)
  }
  return (t,delay)=>{
    const n=(t-start)/step,k=Math.floor(n),target=mix(arcs[k],arcs[k+1],n-k)-delay;
    let a=0,b=arcs.length-1;
    while(b-a>1){const j=(b+a)>>1;if(arcs[j]<target)a=j;else b=j}
    const u=sat((target-arcs[a])/max(.0001,arcs[b]-arcs[a]));
    return loc[a].map((v,j)=>mix(v,loc[b][j],u))
  }
}
function swimmer(r,name,len,route,visible,options={}){
  const large=name==='Jin', L=len, count=large?16:12,cam=[0,-.53,.848],
    line=follow(route,r.duration);
  const skeleton=Array.from({length:count},(_,j)=>{
    let u=j/(count-1),p=[-L*u,0,0];
    const id=r.bone(name+'Vertebra'+j,null,p);
    return {p,u,id,motion:[],rot:[]}
  });
  const beat=options.beat||(large?461:382);
  const frames=max(1,Math.ceil(r.duration/(large?23:28)));
  // Twist the fins over the current without billboard-facing the whole body.
  for(let f=0;f<=frames;f++){
    const t=round(r.duration*f/frames);
    const spine=(u)=>{
      const p=line(t,u*L),d=unit(sub(line(t,u*L-3),line(t,u*L+3)));
      const side=unit(cross(cam,d));
      return add(p,mul(side,L*(.0025+.069*u*u)*sin(TAU*(t/beat-u*.93))))
    };
    for(const joint of skeleton){
      const u=joint.u;
      const F=unit(sub(spine(u-.032),spine(u+.032)));
      let R=unit(cross([.06,-.32,.94],F));
      if(joint.prev&&dot(joint.prev,R)<-.4)R=mul(R,-1);
      joint.prev=R;
      const up=unit(cross(F,R));
      const a=(options.bank?.(t,u)??.38*sin(TAU*(t/775-u*.15)))+.15*sin(TAU*(t/beat-.81*u));
      R=add(mul(R,cos(a)),mul(up,sin(a)));
      const U=unit(cross(F,R));
      const q=Array.from(quat.normalize(quat.create(),quat.fromMat3(quat.create(),[...F,...R,...U])));
      if(joint.rot.length&&dot4(joint.rot.at(-1)[1],q)<0)for(let k=0;k<4;k++)q[k]*=-1;
      joint.motion.push([t,sub(spine(u),joint.p)]);joint.rot.push([t,q]);
    }
  }
  function dot4(a,b){return a.reduce((v,n,i)=>v+n*b[i],0)}
  for(const j of skeleton){
    const node=r.m.Nodes[j.id];node.Rotation=anim(j.rot);node.Translation=anim(j.motion);
  }
  const joints=skeleton.map(j=>j.id),w=u=>weight(joints,sat(u));
  const [main,light,accent,tint,shine]=chart[name];
  const body=new Mesh(),anatomy=new Mesh(),film=new Mesh(),gleam=new Veil(),bubbles=new Veil(),streak=new Veil();
  const bodyEnd=.72;
  const sections=large?38:27,radial=large?24:18;
  // x, half breadth and height in fractions of total length.
  const girth=[[.017,.023,0],[.071,.068,.004],[.093,.091,.016],[.096,.111,.017],
    [.088,.116,.022],[.079,.103,.021],[.064,.087,.015],[.045,.061,.007],[.026,.039,.003],[.014,.022,0]];
  function skin(u,a,k=1){
    const [width,height,z]=curve(girth,u/bodyEnd);
    return [-u*L,width*L*sin(a)*k,(z+height*cos(a)*k)*L]
  }
  const local=(u,y,z)=>[-u*L,y*L,z*L];
  for(let i=0;i<=sections;i++){
    for(let j=0;j<=radial;j++){
      const u=bodyEnd*i/sections,v=j/radial,a=(2*v-1)*PI;
      const k=body.place(skin(u,a),w(u),.002+.996*i/sections,.003+.994*v);
      if(i&&j)body.quad(k-radial-2,k-radial-1,k,k-1)
    }
  }
  for(const u of [0,bodyEnd]){
    for(let i=0;i<radial;i++){
      const mid=local(u,0,0),a=i*TAU/radial;
      anatomy.sheet(w(u),[mid,skin(u,a),skin(u,a+TAU/radial)],main,[.62,.97,.5])
    }
  }
  // Scalloped rays. Each fin is a ribbed, curved surface with distinct roots.
  function sail(fn,joint,cols,rows,mat=main,trim=light,edge=true){
    for(let j=0;j<=rows;j++)for(let i=0;i<=cols;i++){
      const u=i/cols,v=j/rows,id=joint(u,v),k=film.size;
      film.color(fn(u,v),id,j===0?mat:(j===rows?trim:j%5===0?light:mat),
        .33+.21*sin(v*PI)+.18*sin(u*PI)+.11*cos(u*28+v*5)+.13*(j%2));
      if(i&&j)film.quad(k-cols-2,k-1,k,k-cols-1)
    }
    for(let j=0;j<=(edge?3:1);j++){
      const a=j/(edge?3:1);
      gleam.stroke(u=>joint(u,a),u=>fn(u,a),u=>L*(j===0?.008:.004)*(.25+.75*sin(u*PI)**.65),cam,cols)
    }
  }
  for(const side of [-1,1]){
    const eye=skin(.082,side*1.02,.965);
    const base=add(eye,[.004*L,side*.004*L,.002*L]);
    anatomy.globe(w(.082),base,mul([.022,.019,.022],L),C.gold,9,5);
    const pupil=add(base,mul([.005,.009*side,.008],L));
    anatomy.globe(w(.082),pupil,mul([.014,.016,.014],L),C.onyx,8,4);
    const dot=add(pupil,[.004*L,.012*side*L,.0095*L]);
    anatomy.globe(w(.082),dot,mul([.0056,.0056,.0056],L),C.snow,6,3);
    bubbles.glint(w(.082),dot,L*.018);
    anatomy.pipe(w(.097),u=>skin(.063+.07*u,side*(1.47-.97*u),1.07),u=>L*.011*(1.11-u*.74),light,8,5);
    // Operculum, side-line and gill lights follow the vertebrae.
    for(let i=0;i<3;i++){
      const start=.181+i*.017;
      const g=u=>skin(start+.025*sin(u*PI),side*(.17+u*1.84),1.042);
      anatomy.pipe(u=>w(start+.025*sin(u*PI)),g,u=>L*(i===0?.0054:.0031)*(.085+sin(u*PI)),i?accent:light,9,4)
    }
    const line=u=>skin(.18+u*.49,side*(.75-.09*cos(9*u)),1.044);
    gleam.stroke(u=>w(.18+u*.49),line,u=>L*.012*sin(PI*u)**.62,cam,22);
    for(let i=0;i<8;i++){
      const u=.215+i*.046;
      const spot=skin(u,side*(.61+.14*sin(i*5)),1.064);
      anatomy.gem(w(u),spot,mul(X,L*.011),mul(Y,.004*L),mul(Z,.009*L),light,.9);
      if(i%3===1)bubbles.glint(w(u),spot,L*.023)
    }
    const beard=u=>local(.024+.37*u,side*(.03+.145*sin(u*PI*.94)+.059*u*u),.002+.038*sin(10*u)+u*.04);
    anatomy.pipe(u=>w(.025+u*.29),beard,u=>L*.0049*(1-.88*u),C.gold,16,4);
    gleam.stroke(u=>w(.025+u*.29),beard,u=>L*.008*(1-u),cam,17);
    // Paired pectoral fins fan out into long paper tips.
    for(let j=0;j<2;j++){
      const start=j?.408:.186,span=j?.175:.257;
      const flat=(u,v)=>{
        const q=sin(u*PI)**.76;
        return local(start+u*span+q*v*.061,side*((j?.041:.076)+(.019+.101*v+.012*cos(v*5+u))*q-u*(j?.026:.032)+.034*v*q),
          (j?-.028:.004)+.054*u*u+v*q*.073+.011*sin(5*u+v*16))
      };
      sail(flat,(u,v)=>w(start+u*span),12,6,j?accent:main,light,!j);
    }
    // Forked tail, two independent tips and long silk pennants.
    const caudal=(u,v)=>{
      const q=sin(u*PI)**.75,delta=.067*sin(u*PI*1.09)+.112*u;
      return local(.638+.356*u,side*(delta*(.09+.84*v)+q*.066*v+.075*u*u),
        .007+q*(v-.37)*.081+.051*sin(5*u+v)*u*(side===1?.72:-.66))
    };
    sail(caudal,u=>w(.638+.356*u),16,7,main,light);
    for(let j=0;j<3;j++){
      const f=u=>caudal(u,.14+.31*j);
      anatomy.pipe(u=>w(.638+.356*u),f,u=>L*.0032*(.05+sin(PI*u)),light,13,4);
    }
    for(let j=0;j<2;j++){
      const thread=u=>add(caudal(u,.75-.61*j),local(-.012,.027*side*sin(PI*u),.04*sin(3*u+j)));
      streak.stroke(u=>w(.635+.36*u),thread,u=>L*(.009+.015*sin(u*PI)),cam,21)
    }
  }
  const dorsal=(u,v)=>local(.208+u*.394+.063*sin(u*PI)*v,.008*sin(u*9)*v,
    skin(.208+.394*u,0,.96)[2]/L+(.068+.015*sin(u*PI*12))*sin(PI*u)**.73*v);
  sail(dorsal,u=>w(.208+u*.394),22,5,accent,light,false);
  if(large){
    for(const s of [-1,1]){
      for(const twig of [0,1,2]){
        const p=t=>local(.112+.138*t+.07*twig*.24,s*(.034+.066*t+.013*twig),.091+.119*t**.84-.049*twig*t);
        anatomy.pipe(t=>w(.127+.095*t),p,t=>L*(.012-.0105*t),C.gold,9,6);
        bubbles.glint(w(.222),p(1),L*.028)
      }
    }
  }
  r.layer(body,{tex:'rain\\textures\\'+name+'.blp',fm:2,shade:1,priority:0,alpha:visible});
  r.veil(film,t=>.926*visible(t),{shade:17,priority:1});
  r.veil(anatomy,visible,{shade:17,priority:2});
  gleam.light(r,'Nib',tint,t=>.57*visible(t));
  bubbles.light(r,'Aster','fffad6',t=>visible(t)*(.65+.34*sin(t*.032)));
  streak.light(r,'Nib',shine,t=>visible(t)*.46);
  // Narrow streams follow the tail by travelled distance rather than a
  // fixed-frame delay. They fan out through the bend and break into pearls.
  const spray=new Veil(),edge=new Veil(),sparks=new Veil(),wakeSize=large?16:12;
  const wake=Array.from({length:wakeSize},(_,j)=>{
    const p=[-L*(.41+j*.095),0,0],b=r.bone(name+'Wake'+j,null,p);
    const move=[],rot=[];
    for(let k=0;k<=frames;k++){
      const t=round(r.duration*k/frames),u=j/(wakeSize-1),s=-(p[0]);
      const pos=line(t,s),a=unit(sub(line(t,s-5),line(t,s+6)));
      const y=unit(cross(cam,a)),z=unit(cross(a,y));
      const q=quat.normalize(quat.create(),quat.fromMat3(quat.create(),[...a,...y,...z]));
      if(rot.length&&dot4(q,rot.at(-1)[1])<0)quat.scale(q,q,-1);
      rot.push([t,q]);
      move.push([t,sub(add(pos,mul(y,L*.027*sin(TAU*(t/beat-u*.6-.42)))),p)])
    }
    r.m.Nodes[b].Translation=anim(move);r.m.Nodes[b].Rotation=anim(rot);return b
  });
  const ws=u=>weight(wake,u);
  for(let j=0;j<6;j++){
    const side=j%2?-1:1;
    const track=(u,offset=0)=>[-L*(.41+u*.095*(wakeSize-1)),
      L*(side*(.050+.022*j+.064*sin(PI*u)+.06*cos(8*u+j*.65))+offset),
      L*(-.032+.042*cos(u*6+j)-.125*u*u)];
    spray.stroke(ws,track,u=>L*(j<2?.029:.012)*sin(PI*u)**.8,Z,26);
    edge.stroke(ws,u=>track(u,.011),u=>L*.0058*sin(PI*u)**.45,Z,24);
    for(let f=1;f<=7;f++){
      const x=.081*(f+1)+.042*sin(f*3+j*.71),sp=add(track(x,.045*cos(j+f)),[0,0,11*sin(f*2.7)]);
      sparks.glint(ws(x),sp,L*(.014+.012*sin(j+f)**2))
    }
  }
  spray.light(r,'Nib',large?'ffab42':'52d5ee',t=>visible(t)*.58);
  edge.light(r,'Arc',large?'ffe8a3':'affffd',t=>visible(t)*.62);
  sparks.light(r,'Aster',large?'ffcd73':'bafff2',t=>visible(t)*.84);
  return skeleton
}

function school(r){
  for(let i=0;i<2;i++){
    const phase=PI*(i?0:1);
    const p=t=>{
      const u=S(t,1050,1690),a=phase-.79+t*.00452;
      const rad=299+13*sin(3*a+.707)+20*sin(.007*t);
      return [rad*cos(a)*(1-.77*u),
        (.72*rad*sin(a)-37)*(1-u)+264*u,
        11+S(t,0,260)*38+92*sin(t*.00562+.2+i*.7)**2+111*bell(t,i?245:1021,146)+154*u+59*S(t,880,1375)-165*S(t,1430,1820)]
    };
    const visible=t=>fade(t,47+i*65,295+i*52,1385+i*35,1703+i*24);
    swimmer(r,i?'Lan':'Shu',i?279:303,p,visible,{beat:381+i*39,bank:(t,u)=>.26*sin(t*.010-u*.86)+.21*cos(t*.0042)})
  }
}
function sovereign(r){
  const path=[[-580,-528,110,2],[-220,-366,321,20],[-40,-209,368,103],
    [96,-62,290,244],[235,85,163,368],[344,169,24,346],
    [458,174,-96,213],[567,83,-92,113],[650,0,0,5],[802,-95,5,-231],[1130,-166,26,-542]];
  const v=t=>fade(t,5,133,625,887);
  swimmer(r,'Jin',429,t=>pathAt(path,t),v,{bank:(t,u)=>.47*sin(.012*t+u)-.07,beat:465})
}
module.exports={swimmer,school,sovereign,pathAt,follow};
