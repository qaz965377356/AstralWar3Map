/**
 * Astral Spire / curved paths and faceted particles for SD 800.
 * Each mesh can have several independently animated rigid sections. All
 * vertices have a single weight. No CPU simulation or extra Lua handles.
 */
'use strict';
const fs=require('fs'),path=require('path');
const {min,max,sin,cos,abs,round,hypot,PI,pow,exp}=Math,TAU=2*PI;
const sat=x=>max(0,min(x,1));
const vadd=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const mul=(a,x)=>[a[0]*x,a[1]*x,a[2]*x];
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const unit=a=>mul(a,1/(hypot(...a)||1));
const polar=(a,r,z)=>[cos(a)*r,sin(a)*r,z];
function rng(seed){return ()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296)}
const keys=(pairs,peak=1)=>pairs.map(([t,a])=>[round(t),a*peak]);
const section=(motion={})=>({pos:[],uv:[],faces:[],motion});
const group=parts=>({parts:parts.filter(p=>p.faces.length)});
const tint='Filigree',snow='fff7e5';
// Four small cross-section profiles, not a picture of the entire effect.
// Their ends and long edges fade to transparent before each atlas gutter.
function atlas(folder){
 const g=(x,w)=>exp(-((x/w)**2)),W=256;
 const data=Buffer.alloc(1180);data.write('BLP1');
 [1,8,W,W,5,1].forEach((v,j)=>data.writeUInt32LE(v,4+j*4));
 for(let i=0;i<256;i++)data.fill(i,156+i*4,159+i*4);
 let levels=[data],at=data.length,pixels=Buffer.alloc(W*W);
 for(let y=0;y<W;y++)for(let x=0;x<W;x++){
  const u=(x%128+.5)/128,v=(y%128+.5)/64-1,s=u*2-1,
   fade=sat((1-abs(s))*9)*sat((1-abs(v))*10),i=(x>>7)+2*(y>>7);
  let d=0;
  if(i===0){
   // luminous filament and a fainter hairline weaving along one side
   d=.85*g(v,.065)+.34*g(v,.235)+.11*g(v,.57)+.34*g(v-.34*sin(u*9+.7),.038);
  }else if(i===1){
   const q=v-.16*sin(u*3+1);
   d=(.64*g(q,.18)+.36*g(q,.55)+.46*g(q+.34,.05)+.25*g(q-.41,.09))*(.82+.15*sin(u*19+v*3));
  }else if(i===2){
   d=.12+.83*sat(u)**1.4+.08*g(v,.32);
  }else{
   const radius=hypot(s,v);
   d=g(radius,.17)+.48*g(radius,.40)+.87*g(v,.022)*g(s,.65)+.85*g(s,.025)*g(v,.52);
  }
  pixels[y*W+x]=round(255*sat(d*fade));
 }
 for(let n=W,k=0;n>=1;n>>=1,k++){
  data.writeUInt32LE(at,28+4*k);data.writeUInt32LE(2*n*n,92+4*k);
  levels.push(Buffer.alloc(n*n,255),pixels);at+=2*n*n;
  if(n===1)break;
  const next=Buffer.alloc(n*n/4);
  for(let y=0;y<n;y+=2)for(let x=0;x<n;x+=2){
   const o=y*n+x;next[(y*n/4)+(x/2)]=round((pixels[o]+pixels[o+1]+pixels[o+n]+pixels[o+n+1])/4);
  }
  pixels=next;
 }
 const filename=path.join(folder,'common/textures/nebula/'+tint+'.blp'),buf=Buffer.concat(levels);
 fs.mkdirSync(path.dirname(filename),{recursive:true});
 if(!fs.existsSync(filename)||!buf.equals(fs.readFileSync(filename)))fs.writeFileSync(filename,buf);
}
function vertex(mesh,p,id,u,v){
 mesh.pos.push(...p);
 mesh.uv.push(((id%2)*128+4+120*u)/256,((id>>1)*128+4+120*v)/256);
 return mesh.pos.length/3-1;
}
function strip(g,curve,width,id=0,n=14,bank=0){
 const sample=p=>curve(sat(p));
 let prev;
 for(let j=0;j<=n;j++){
  const t=j/n,p=sample(t),v=unit(sub(sample(t+.009),sample(t-.009)));
  let normal=unit(cross(v,abs(v[2])>.97?[1,0,0]:[0,0,1]));
  if(prev&&prev[0]*normal[0]+prev[1]*normal[1]+prev[2]*normal[2]<0)normal=mul(normal,-1);
  prev=normal;
  const angle=typeof bank==='function'?bank(t):bank;
  const side=vadd(mul(normal,cos(angle)),mul(cross(v,normal),sin(angle)));
  const size=(typeof width==='function'?width(t):width)*(.022+.978*pow(max(0,sin(PI*t)),.57));
  const a=vertex(g,vadd(p,mul(side,-size)),id,t,0);
  vertex(g,vadd(p,mul(side,size)),id,t,1);
  if(j)g.faces.push(a-2,a-1,a,a-1,a+1,a);
 }
}
function glint(g,p,r,angle=0){
 const u=polar(angle,r,0),v=polar(angle+PI/2,r*.83,.38*r);
 let k=vertex(g,sub(sub(p,u),v),3,0,0);
 vertex(g,sub(vadd(p,u),v),3,1,0);vertex(g,vadd(vadd(p,u),v),3,1,1);vertex(g,vadd(sub(p,u),v),3,0,1);
 g.faces.push(k,k+1,k+2,k,k+2,k+3);
}
function crystal(g,p,dir,length,r,roll){
 // Double-ended quartz shard, optically distinct facets without a normal map.
 const a=unit(dir),b=unit(cross(a,abs(a[2])<.95?[0,0,1]:[1,0,0])),c=cross(a,b);
 const rim=i=>vadd(p,vadd(mul(b,r*cos(roll+i*PI/2)),mul(c,r*sin(roll+i*PI/2))));
 for(let i=0;i<4;i++){
  const u=[.2,.7,.92,.44][i];
  let k=vertex(g,vadd(p,mul(a,length*.76)),2,u,.69);
  vertex(g,rim(i),2,u*.43,.42);vertex(g,rim(i+1),2,u,.47);
  vertex(g,sub(p,mul(a,length*.24)),2,.12,.3);
  g.faces.push(k,k+1,k+2,k+3,k+2,k+1);
 }
}
function sphere(g,r){
 const count=20;
 for(let j=0;j<=10;j++){
  const v=PI*(j/10-.5);
  for(let i=0;i<count;i++){
   const a=i*TAU/count;
   let k=vertex(g,polar(a,r*cos(v),r*sin(v)),2,.78+.06*cos(a),.48);
   if(j){let l=i===count-1?k-count+1:k+1;if(j!==1)g.faces.push(k-count,l-count,k);if(j!==10)g.faces.push(l-count,l,k)}
  }
 }
}
function paths(api,g,col,a,name,opt={}){
 api.layer(g,tint,col,a,{name,priority:2,...opt});
}
// Eight vanishing points of a collapsing stellar lens. Its outer radius
// already describes the hit on frame zero; the collapse is a response.
function gravity(api){
 const {plane,pulse}=api,rand=rng(9181);
 const rim=section(),ornament=section(),spiral=[],fine=[],darts=[],diamonds=[];
 const at=[[0,.68],[46,1],[229,.92],[353,.76],[493,0]];
 plane('glow',224,13,'0a103a',[[0,.35],[103,.93],[260,.92],[483,.27],[655,0]],{shade:true,rise:13});
 plane('Rift',157,14,'151732',[[0,.39],[66,.81],[243,.72],[440,0]],{s:[[0,1],[166,.91],[412,.26]],shade:true,rise:9});
 for(let j=0;j<8;j++){
  const a=j*PI/4;
  strip(rim,t=>polar(a+(.025+.95*t)*PI/4,195,22),4.4,0,13,.15);
  strip(ornament,t=>polar(a+.045+t*.45,184-6*sin(t*PI),23+6*sin(t*PI)),2.7,0,11);
  for(let i=0;i<2;i++){
   const p=polar(a,192,24+i*2);
   crystal(ornament,p,polar(a,1,.3),i?14:23,3,1.3);
   if(i)glint(ornament,p,13.5,a);
  }
 }
 paths(api,rim,'659cfe',at,'Perimeter');
 paths(api,ornament,'ffe7b3',keys(at,.81),'Compass',{rot:[21,0,0,408]});
 // Two banks, opposite tilt. The crests go over and behind the event horizon.
 const vapor=[],dust=[];
 for(let k=0;k<3;k++){
  const arc=section(),edge=section(),fog=section(),dusty=section(),initial=k*22+11;
  const motion={rot:[-134-k*27,initial,0,457],s:[[0,[1,1,.5]],[137+k*14,[.98,.98,1]],[304+k*19,[.71,.71,.94]],[451+k*21,[.074,.074,.14]]],move:[[0,[0,0,6]],[211,[0,0,14]],[487,[0,0,2]]]};
  arc.motion=edge.motion=fog.motion=motion;
  dusty.motion={...motion,rot:[-161-k*19,initial+5,0,469]};
  for(let j=0;j<3;j++){
   const a=TAU*j/3+k*.47,r0=163+28*rand(),bend=1.96+1.96*rand(),lift=37+39*rand();
   const line=(t,d)=>polar(a-bend*t+.04*sin(t*8+k),r0*(1-t)**1.34+16+d*(1-t)*sin(4*t+1),19+lift*sin(t*2.69)+13*cos(a+4*t)+d*.28);
   strip(arc,t=>line(t,0),t=>(25-9*t)*(1-.21*k),1,23,t=>-.5+1.51*t);
   strip(fog,t=>line(t,-8),t=>(39-9*t)*(1-.11*k),1,21,t=>.4-t*.9);
   strip(edge,t=>line(t,7),t=>4.51-2.1*t,0,23,t=>.8*sin(PI*t));
   if(k===0)strip(edge,t=>line(t,-14),2.4,0,19,t=>t*.74);
   for(let q=0;q<8;q++)glint(edge,line(rand()*.78+.01,rand()*21-9),rand()*8+3.7,rand()*PI);
   for(let q=0;q<26;q++)glint(dusty,line(rand()*.86+.01,rand()*70-35),rand()*4+2.2,rand()*PI);
  }
  spiral.push(arc);fine.push(edge);vapor.push(fog);dust.push(dusty);
 }
 plane('Lens',154,22,'599ddd',[[0,.13],[93,.34],[251,.23],[413,.36],[523,0]],{rise:32,rot:[-69,8,0,522]});
 paths(api,group(vapor),'5844cb',keys(at,.59),'Veil');
 paths(api,group(dust),'a8e9ff',keys(at,.91),'Stardust');
 paths(api,group(spiral),'4d9eff',at,'BentLight');
 paths(api,group(fine),'92edff',keys(at,.93),'Caustics');
 for(let k=0;k<6;k++){
  const a=TAU*k/6+.16*rand(),g=section(),p=section();
  const time=270+25*k;
  g.motion=p.motion={rot:[-60-k*14,0,0,time],s:[[0,[.96,.96,.48]],[time*.44,[.77,.77,.94]],[time*.76,[.41,.41,.76]],[time,[.02,.02,.04]]]};
  for(let j=0;j<9;j++){
   const phi=a+.24*rand(),r=99+91*rand(),v=polar(phi,r,18+64*rand());
   crystal(g,v,polar(phi+.41,1,rand()-.4),4+13*rand(),.75+1.38*rand(),phi);
   glint(p,v,rand()*6+3.2,phi);
  }
  darts.push(g);diamonds.push(p);
 }
 paths(api,group(darts),'acbafa',at,'Sundust');paths(api,group(diamonds),'ffe2a8',at,'Reflections');
 const orb=section();sphere(orb,22);
 const rise={move:[[0,[0,0,22]],[172,[0,0,56]],[316,[0,0,61]],[426,[0,0,43]]],
  s:[[0,[.53,.53,.53]],[147,[1.11,1.11,1.11]],[327,[1.28,1.28,1.28]],[422,[.025,.025,.025]]]};
 paths(api,orb,'030413',[[0,.88],[35,1],[376,1],[428,0]],'Singularity',{...rise,shade:true,priority:5});
 const corona=section(),ref=section();
 for(let j=0;j<3;j++){
  const tilt=j===0?.39:j===1?-.83:.95;
  const orbit=t=>{
   const a=t*5.88+j*2,r=26+j*7+1.9*cos(a*3);
   return [cos(a)*r,sin(a)*r*cos(tilt),sin(a)*r*sin(tilt)];
  };
  strip(corona,orbit,j===0?7:3.2,0,41,t=>.48*sin(5*t));
  glint(ref,orbit(.52),j===0?23:14,j);
 }
 const orbit={...rise,rot:[-269,22,0,413]};
 paths(api,corona,'8ae3ff',at,'PhotonRings',orbit);
 paths(api,ref,'fff0db',at,'SolarPins',orbit);
 const release=section();
 plane('Bloom',169,35,'88bcff',[[305,0],[420,.45],[541,.29],[640,0]],{s:[[305,.02],[425,.55],[587,1.16]],rise:52});
 for(let i=0;i<8;i++){
  const a=TAU*i/8;
  strip(release,t=>polar(a,4+t*(i%2?62:102),38+t*t*31),t=>8*(1-t*.87),0,8);
 }
 glint(release,[0,0,47],64,.21);
 paths(api,release,'fff5d4',[[314,0],[415,1],[503,.52],[639,0]],'Octave',{rot:[24,22,315,614],s:[[314,.03],[447,1],[632,1.28]]});
 pulse(0,389,31,366,242,12,43,[.91,4.8,.28],['ffffff','b4eaff','8977eb'],[174,252,0],247,108);
}
module.exports={atlas,gravity};
// Rising ribbons, star-shards and licks of fire. Motion is authored in
// three stages: radial impulse, lift and split, then a gravity-driven fall.
// The fall uses a short sampled parabola so different strata do not land
// together. The widest reach is bounded by the original contact radius.
const seedOf=api=>Array.from(api.m.Info.Name).reduce((n,c)=>(31*n+c.charCodeAt(0))>>>0,3);
const program=(t,d)=>p=>round(t+d*p);
function burst(api,pal,r,t,span,style,gain=1,bits=15){
 const {duration,plane,pulse}=api, [shade,body,hot]=pal;
 const d=min(span,duration-t-5),T=program(t,d),rand=rng(seedOf(api)+t);
 const foam=style==='foam',petal=style==='flower',freeze=style==='frost',
 fire=style==='lava',star=style==='star',veil=style==='eclipse',
 smash=style==='impact'||style==='rend',big=r>=241&&gain>.6;
 const count=bits>0&&bits<=9?2:big?5:3;
 const reach=.96*r,z0=max(8,r*.083),smoky=smash||fire||veil;
 const flash=[[t,.43],[T(.122),.98],[T(.245),.73],[T(.41),.34],[T(.57),0]];
 const light=[[t,.09],[T(.11),.68],[T(.28),1],[T(.44),.8],[T(.67),.31],[T(.91),0]];
 const embers=[[t,.07],[T(.14),.67],[T(.37),1],[T(.61),.83],[T(.89),.28],[T(1),0]];
 // Low contact layers are intentionally quiet. No spinning full-size stamp.
 plane(smoky&&!veil?'Rift':'glow',r*(smoky?.86:1.04),z0,shade,
  keys([[t,.39],[T(.13),1],[T(.47),.77],[T(.88),0]],min(1,gain+.14)),
  {shade:true,rise:9,s:[[t,.66],[T(.16),1]]});
 if(smoky||star)plane('Bloom',r*.82,z0+7,body,keys(flash,.45*gain),
  {rise:r*.18,s:[[t,.24],[T(.15),.88],[T(.36),1.12]]});
 if(foam||smoky)plane('Billow',r*.94,z0+3,foam?hot:body,
  keys([[t,0],[T(.26),.41],[T(.52),.33],[T(.89),0]],gain),
  {rise:r*.195,s:[[t,.28],[T(.26),.8],[T(.66),1.14]],rot:[15,93,t,T(.83)]});
 const plume=[],vein=[],fly=[],flick=[],jet=[],frag=[];
 for(let i=0;i<count;i++){
  const bias=rand(),dir=i%2?-1:1,turn=dir*(fire?38:veil?83:petal?39:foam?35:smash?13:18);
  const lift=foam?.44:veil?.57:fire?.69:smash?.36:petal?.47:.53;
  const delay=(i/count)*.16,high=lift*(1.02-.37*bias),phase=rand()*TAU;
  const pop={s:[[t,[.07,.07,.1]],[T(delay),[.13,.13,.12]],[T(.16+delay),[.66,.66,.75]],
    [T(.31+delay),[.88,.88,1.12]],[T(.53+delay),[.99,.99,fire?1.19:.81]],[T(.87+delay*.7),[1.04,1.04,fire?1.46:.11]]],
    rot:[turn,i*29,t,T(.93)],move:[[t,[0,0,0]],[T(.29),[0,0,z0*.25]],[T(.82),[0,0,fire?z0*2.25:0]]]};
  const g=section(pop),v=section(pop),edge=section({...pop,rot:[turn*1.64,29*i+7,t,T(.82)]});
  const total=big?4:3;
  for(let j=0;j<total;j++){
   let a=TAU*(j+(i+.21*rand())/count)/total-.53*i, height=high*(.47+.7*rand())*reach;
   const l=reach*(.56+.41*rand()),bend=dir*(.18+rand()*.44),drift=rand()*TAU;
   const curve=(q,s)=>{
    let radius=l*(.15+q*.81),phi=a+bend*q,h=z0+height*q;
    if(fire){
     radius=l*(.19+.47*sin(1.93*q)+.08*sin(q*7.2+drift));
     phi=a+bend*(q+.18*sin(q*6+phase));h=z0+height*(q+.055*sin(7*q));
    }else if(foam){
     radius=l*(.22+.79*sin(q*1.82));phi=a+q*.87*dir;
     h=z0+height*(sin(q*PI*.93)+.18*q);
    }else if(petal){
     radius=l*(.14+.81*q);phi=a+bend*1.4*q;
     h=z0+height*(.6*sin(PI*q)+.44*q);
    }else if(veil){
     phi=a+dir*(q*1.68+.17*sin(q*PI));
     h=z0+height*(.76*sin(PI*q)+.29*q);
    }else if(smash){
     h=z0+height*sin(PI*q*.94);
     radius=l*(.16+.84*q**.72);
    }else{
     h=z0+height*(q-.31*q*q);
     radius=l*(.07+.93*q);
    }
    return polar(phi+.105*s*sin(q*PI)+.024*sin(q*7+drift),radius+s*l*.044*sin(PI*q),h+s*height*.074*q);
   };
   const width=reach*(foam?.091:petal?.11:fire?.104:smash?.064:veil?.081:.047)*(.57+rand()*.54);
   const side=q=>.56*cos(q*PI+drift)+(.29-q)*1.7;
   strip(g,q=>curve(q,0),q=>width*(1.37-.81*q),1,fire?15:12,side);
   strip(v,q=>curve(q,1),q=>(width*.18+1.7)*(1.33-.97*q),0,13,side);
   if(petal||foam||veil||fire)strip(v,q=>curve(q,-1),q=>width*.09+1,0,12,q=>-side(q));
   if(star||freeze||smash){
    const a1=curve(.63,0),b1=curve(1,0);
    crystal(edge,a1,sub(b1,a1),.34*l,1+width*(freeze?.34:.19),a);
   }
   if(foam||fire||star||freeze||petal){
    for(let k=0;k<(big?7:4);k++){
     const u=.34+.65*rand();
     glint(edge,curve(u,rand()*3-1.5),max(4,r*(.012+.043*rand())),rand()*PI);
    }
   }
  }
  plume.push(g);vein.push(v);jet.push(edge);
  const apex=.24+.21*bias,loft=reach*(.09+rand()*.24),end=.78+.21*rand();
  const flight={s:[[t,[.06,.06,.1]],[T(.15+delay),[.45,.45,.87]],[T(.38+delay),[.79,.79,1]],
    [T(end),[1.018,1.018,.23]]],rot:[dir*(8+rand()*27),17*i,t,T(1)],
    move:[0,.16,.32,.49,.66,.83,1].map(q=>[T(q),[0,0,round(loft*(1-((q-apex)/(.94-apex))**2))]])};
  const gems=section(flight),p=section(flight),m=section({...flight,rot:[-24*dir,26*i+8,t,T(1)]});
  for(let j=0;j<(big?23:12);j++){
   const a=rand()*TAU,len=.24+.72*rand(),q=polar(a,reach*len,r*(.016+.219*rand()));
   const scale=max(.58,r/340)*(.49+.81*rand());
   if(j%3===0){
    const axis=polar(a+.8*dir,1,.19+rand());
    crystal(gems,q,axis,scale*(freeze?28:17),scale*(foam?1.6:2.85),rand()*PI);
    if(smoky)crystal(m,vadd(q,polar(a+.5,13,4)),axis,scale*13,scale*3.3,a);
   }
   glint(p,q,scale*(j%9===1?14:7),a);
   if(j%5===0)glint(p,vadd(q,polar(a+1,.032*r,5)),scale*3.6,a);
  }
  fly.push(gems);flick.push(p);frag.push(m);
 }
 paths(api,group(plume),body,keys(light,gain*.92),'Plume'+t);
 paths(api,group(vein),hot,keys(light,gain*.85),'RimLight'+t);
 if(jet.some(s=>s.faces.length))paths(api,group(jet),hot,keys(embers,gain*.88),'Jets'+t);
 if(smoky)paths(api,group(frag),shade,keys(embers,gain*.91),'Chips'+t,{shade:true,priority:3});
 paths(api,group(fly),foam?hot:body,keys(embers,min(1,gain+.17)),'Shards'+t);
 paths(api,group(flick),hot,keys(embers,min(1,gain+.24)),'Glints'+t);
 if(big||foam||smash){
  const surf=[],hotspot=section();
  for(let i=0;i<2;i++){
   const g=section({rot:[i?39:-22,61*i,t,T(.86)],
    s:[[t,[.18,.18,.15]],[T(.19+i*.066),[.71,.71,1.1]],[T(.46+i*.12),[.98,.98,.86]],[T(.93),[1.06,1.06,.26]]]});
   for(let j=0;j<7;j++){
    const a=TAU*(j+rand()*.25)/7,H=reach*(.043+.078*rand());
    strip(g,q=>polar(a+q*.92,reach*(.72+i*.115+.062*sin(q*3.78)),
     z0+H*(.3+sin(q*PI))),q=>reach*(.015+.024*sin(q*PI)),i?0:1,11,q=>.25+.71*sin(q*PI));
   }
   surf.push(g);
  }
  paths(api,group(surf),foam?hot:body,keys([[t,.06],[T(.21),.73],[T(.53),.58],[T(.89),0]],gain),'RollingEdge'+t);
  glint(hotspot,[0,0,z0+6],reach*.27,.22);
  for(let j=0;j<5;j++){
   const a=TAU*j/5;
   strip(hotspot,q=>polar(a,reach*(.016+.179*q),z0+reach*(.046+.119*sin(PI*q))),
    reach*.022,0,6,q=>q-.48);
  }
  paths(api,hotspot,hot,keys(flash,gain),'Contact'+t);
 }
 if(bits>0){
  const life=round(d*.69),speed=r*679/life;
  pulse(foam||star||freeze||petal?0:3,T(.053),bits,life,speed,r*.15,z0+4,[1,min(11,2+r*.021),.21],[hot,hot,body],[158,249,0],speed*1.72,117);
  if(bits>=18)pulse(smoky?1:2,T(.182),round(bits*.56),round(d*.71),speed*.55,r*.31,z0+4,
   smoky?[1,4.4,.21]:[3,r*.087,r*.14],[shade,smoky?shade:body,body],[32,smoky?216:92,0],speed*.89,106);
 }
}
module.exports.burst=burst;
// Vertical discharge. Split helixes cross the descending central column.
// Staggered updrafts use three independent axial scales and elevations.
function column(api,pal,r,h,t,span,gain){
 const d=min(span,api.duration-t-4),T=program(t,d),rand=rng(seedOf(api));
 const rays=[],strand=[],runes=[],big=h>=410;
 const peak=[[t,.34],[T(.104),1],[T(.34),.74],[T(.45),.96],[T(.68),.69],[T(.96),0]];
 for(let j=0;j<3;j++){
  const spin=(j===1?-1:1),start=j*.084;
  const motion={rot:[spin*(69+51*j),j*73,t,T(1)],
   s:[[t,[.19,.19,.56]],[T(.164+start),[.94,.94,.94]],[T(.51+start),[1.08,1.08,1]],[T(.84+start*.75),[.53,.53,.58]]]};
  const o=section(motion),s=section(motion),u=section({rot:[-147*spin,31*j,t,T(.92)],
   s:[[t,[.32,.32,.06]],[T(.24),[1,1,.68]],[T(.84),[1,1,1]]],move:[[t,[0,0,9]],[T(.9),[0,0,h*.16]]]});
  for(let i=0;i<(big?4:3);i++){
   const angle=i*TAU/(big?4:3)+j*.17,ph=TAU*rand(),q=.66+.33*rand();
   const curve=(v,bias)=>{
    const root=.41+.25*j+.26*sin(v*4.88+ph)+.25*sin(PI*v)+.16*bias;
    return polar(angle+spin*(v*(1.47+j*1.94)+.12*sin(6*v+ph)),r*root*(1-.55*v),8+h*q*v);
   };
   strip(o,v=>curve(v,0),v=>r*(.15+.24*j)*(1.28-v*.69),1,18,v=>v*1.5-.53);
   strip(s,v=>curve(v,-.85),v=>max(4,r*.124)*(1.13-.72*v),0,19,v=>-.93+v*2.12);
   for(let k=0;k<6;k++){
    const b=rand(),point=polar(angle+rand()*.34,r*(.59+rand()*.92),h*(.11+.64*b));
    if(k%3===0)crystal(u,point,polar(angle,.25,1),h*(.043+.106*rand()),max(1.3,r*.046),ph);
    glint(u,point,3+r*(.06+.139*rand()),rand()*PI);
   }
  }
  rays.push(o);strand.push(s);runes.push(u);
 }
 paths(api,group(rays),pal[1],keys(peak,gain*.88),'ArcFlame');
 paths(api,group(strand),pal[2],keys(peak,min(.98,gain+.09)),'SpinThread');
 paths(api,group(runes),pal[2],keys(peak,min(.95,gain+.1)),'AirLights');
 if(big){
  const g=section();
  for(let j=0;j<3;j++){
   const a=j*TAU/3;
   for(let i=0;i<=10;i++){
    const v=i/10,w=r*(.17+.66*sin(PI*v)**.79);
    for(const side of [-1,1]){
     g.pos.push(...polar(a+v*1.87,side*w,h*v+6));
     g.uv.push(side<0?.008:.992,1-v);
    }
    const p=g.pos.length/3-2;
    if(i)g.faces.push(p-2,p-1,p,p-1,p+1,p);
   }
  }
  api.layer(g,'Torrent',pal[1],keys(peak,gain*.29),{name:'BeamSpine',rot:[-92,10,t,T(1)]});
 }
}
// Blade ridge, wake and detached splinters follow different phases. All
// angular motion is centred on the same local axis as the original cut.
function arcSheet(api,pal,r,angle,width,sweep,t,span,gain,loops=1){
 const d=min(span,api.duration-t-4),T=program(t,d),rand=rng(seedOf(api)+t);
 const arcs=[],veils=[],sparks=[],fall=[],chips=[];
 for(let k=0;k<loops;k++){
  const side=k%2?-1:1,angle0=(angle-sweep*.5)*PI/180+TAU*k/loops;
  for(let j=0;j<2;j++){
   const a=section(),b=section(),p=section(),e=section(),h=section();
   const delay=j*.132,mid=T(.28+delay);
   a.motion=b.motion={rot:[sweep*(.77-.15*j),-sweep*(.38+.11*j),t,T(.89)],s:[
    [t,[.42,.42,.24]],[T(.16+delay),[.82,.82,.88]],[mid,[.97,.97,1.11]],[T(.75+delay),[1.02,1.02,.83]]],
    move:[[t,[0,0,4]],[mid,[0,0,21]],[T(.91),[0,0,3]]]};
   p.motion={...a.motion,rot:[sweep*(.63-.07*j),-sweep*.34,t,T(.8)]};
   e.motion=h.motion={rot:[sweep*.48,-sweep*.19,t,T(.83)],
    s:[[t,[.39,.39,.28]],[mid,[.82,.82,.86]],[T(.86),[1.05,1.05,1.03]]],
    move:[[t,[0,0,0]],[mid,[0,0,r*.19]],[T(.52),[0,0,r*.13]],[T(.94),[0,0,-r*.12]]]};
   const arc=(u,v)=>polar(angle0+(u-.093*j)*sweep*PI/180,
    r*(.58+.28*u+.065*sin(u*PI)-.12*j)+width*.13*v,
    max(r*.085,12)+width*(.61+.51*sin(u*PI)+.42*v+(u-.5)*side*(j?-1:1)));
   strip(a,u=>arc(u,0),u=>width*(j?.32:.55)*(.24+u),1,24,u=>side*(u*1.9-.99));
   for(const y of [1,-.8])strip(b,u=>arc(u,y),u=>width*(.08+.12*u),0,24,u=>side*(u*2-.73));
   for(let k=0;k<13;k++){
    const pos=arc(.22+rand()*.75,rand()*2-1);
    glint(p,pos,3+rand()*9,rand()*PI);
   }
   for(let k=0;k<9;k++){
    const f=rand()*.76+.12,pt=arc(f,rand()*2-.5),dir=unit(sub(arc(f+.01,.1),arc(f,.1)));
    crystal(e,pt,dir,width*(.18+.52*rand()),1.2+rand()*2,rand()*PI);
    glint(h,pt,3.4+rand()*7,rand()*PI);
   }
   arcs.push(a);veils.push(b);sparks.push(p);chips.push(e);fall.push(h);
  }
 }
 const light=[[t,.33],[T(.17),.96],[T(.41),.86],[T(.67),.21],[T(.8),0]];
 const trail=[[t,0],[T(.22),.92],[T(.49),.86],[T(.8),.27],[T(.96),0]];
 paths(api,group(arcs),pal[1],keys(light,min(1,gain+.1)),'Sweep'+t);
 paths(api,group(veils),pal[2],keys(light,gain),'FineEdge'+t);
 paths(api,group(sparks),pal[2],keys(light,.83),'Shed'+t);
 paths(api,group(chips),pal[1],keys(trail,.85),'Splinters'+t);
 paths(api,group(fall),pal[2],keys(trail,.91),'Flecks'+t);
}
function ward(api,pal,r,d,kind='flow',gain=.62,bits=10){
 const {plane,duration,pulse}=api,stop=min(d,duration-6),T=program(0,stop),rand=rng(seedOf(api));
 const compact=r<107,draw=kind==='draw';
 const a=[[0,.18],[T(.21),.92],[T(.54),.81],[T(.78),.57],[stop,0]];
 plane('glow',r,max(8,r*.076),pal[0],keys(a,gain*.83),{shade:true,rise:12});
 const g=[],v=[],k=[],star=[];
 for(let i=0;i<3;i++){
  const spin=i===2?-1:1;
  const motion={rot:[spin*(96+42*i),i*120,0,stop],s:draw?
   [[0,[1,1,.73]],[T(.54),[.73,.73,1]],[T(.99),[.09,.09,.46]]]:
   [[0,[.26,.26,.14]],[T(.23+.063*i),[.91,.91,.79]],[T(.57),[1,1,1]],[stop,[.88,.88,.68]]]};
  const m=section(motion),n=section(motion),cr=section(motion),j=section({...motion,rot:[spin*(132+43*i),i*93,0,stop]});
  for(let b=0;b<2;b++){
   const phi=PI*b+i*.23;
   const point=(q,z)=>polar(phi+q*(compact?2.5:2.99),r*(.83-.059*i+.068*sin(q*5.1)+z*.03),
    r*(.14+.27*i/3+.25*(1+sin(phi+5*q+.3*i))+.09*z));
   strip(m,q=>point(q,0),q=>r*(.072+.015*i),1,15,q=>q*2-1);
   strip(n,q=>point(q,.44),q=>max(3,r*.043),0,15,q=>q*1.4);
   const pt=point(.87,.52);
   crystal(cr,pt,[.04,0,1],r*.22,r*.043,phi);
   glint(cr,pt,r*.19,phi);
   for(let f=0;f<7;f++)glint(j,point(rand(),rand()*3-1),2+rand()*r*.066,rand()*PI);
  }
  g.push(m);v.push(n);k.push(cr);star.push(j);
 }
 paths(api,group(g),pal[1],keys(a,gain*.88),'WardBraid');
 paths(api,group(v),pal[2],keys(a,gain),'WardLace');
 paths(api,group(k),pal[2],keys(a,min(1,gain+.19)),'WardPins');
 paths(api,group(star),pal[2],keys(a,min(1,gain+.24)),'WardDust');
 if(bits)pulse(0,T(.096),bits,T(.69),r*400/stop,r*1.06,13,[.24,3.2,.1],[pal[1],pal[2],pal[1]],[15,204,0],0,43);
}
// +X flight remains collinear with the director's original end point. The
// braided filaments tumble about +X. Marks that are spammed get two draws.
function stream(api,pal,len,w,z,span,gain=.6,reverse=false){
 const d=min(span,api.duration-5),T=program(0,d),rand=rng(seedOf(api)),many=api.m.Info.Name.includes('LampPath');
 const ribbons=[],threads=[],streaks=[];
 const count=many?2:3;
 for(let j=0;j<count;j++){
  const phase=TAU*j/count,hand=j===1?-1:1;
   const motion={rot:[(reverse?-1:1)*hand*(123+32*j),0,0,d],axis:[1,0,0],
   s:[[0,[1,.18,.18]],[T(.22),[1,.83,.82]],[T(.63),[1,.99,1]],[d,[1,.39,.31]]]};
  const g=section(motion),l=section(motion),p=section();
  function lane(t,off){
   const phi=t*6.89*hand+phase+off,gate=.02+.98*sin(PI*t);
   return [t*len,w*gate*.49*cos(phi),w*gate*.57*sin(phi)+z*.77];
  }
  strip(g,t=>lane(t,0),w*.29,1,14,t=>t*2.55+phase);
  strip(l,t=>lane(t,.28),max(3.5,w*.13),0,14,t=>-t*1.36+phase);
  for(let i=0;i<3;i++)glint(l,lane(rand()*.79+.12,0),rand()*6+4,phase);
  if(!many){
   const speed=[T(.04+j*.077),T(.69+j*.11)];
   p.motion={axis:[1,0,0],rot:[-hand*81,phase*57,0,d],
    move:[[speed[0],[0,0,0]],[speed[1],[len*.71,0,0]]]};
   for(let i=0;i<10;i++){
    const at=.036+rand()*.196,x=at*len,y=.56*w*(rand()*2-1),h=w*(rand()*.72-.32);
    strip(p,t=>[x+t*len*.052,y,h],2.2+rand()*3,0,3,rand());
    glint(p,[x+len*.052,y,h],3.5+rand()*7,rand()*PI);
   }
   streaks.push(p);
  }
  ribbons.push(g);threads.push(l);
 }
 const alpha=[[0,.41],[T(.105),.99],[T(.43),.8],[T(.77),.41],[d,0]];
 paths(api,group(ribbons),pal[1],keys(alpha,gain),'Helix');
 paths(api,group(threads),pal[2],keys(alpha,gain*.93),'Guide');
 if(!many)paths(api,group(streaks),pal[2],keys(alpha,min(.98,gain+.29)),'Comets');
}
Object.assign(module.exports,{ward,arcSheet,stream,column});
// Static, absolute caps on selected legacy luminous layers. This frees room
// for highlights without changing keyframes, warning shapes or silhouettes.
// Only touch additive SD materials in the original, never animated layers.
function balance(name,m){
 if(name==='H019_Judgement'){
  // Replace the abrupt upper cut on four crossed shaft pairs. Compute the
  // taper from the authored height, not the last export's tapered result.
  const sheets=m.Geosets.filter(g=>m.Nodes[g.Groups[0][0]].Name==='Pillar');
  if(sheets.length!==8)throw Error('Review new Judgement pillar geometry');
  for(let i=0;i<sheets.length;i++){
   const v=sheets[i].Vertices,angle=PI/4*Math.floor(i/2);
   for(let j=0;j<v.length;j+=3){
    const q=sat(v[j+2]/690),a=angle+q*q*.15;
    if(q<.55)continue;
    const dir=Math.sign(v[j]*cos(a)+v[j+1]*sin(a))||1;
    const k=sat((q-.55)/.45);
    const w=(88+78*(1-q)**3)*(i%2?.38:1)*(.018+.982*(1-k*k*(3-2*k)));
    v[j]=dir*w*cos(a);v[j+1]=dir*w*sin(a);
   }
  }
 }
 const gains={
  H019_Judgement:{0:.59,1:.49,2:.38,3:.36,9:.43,10:.57,11:.31,12:.64},
  H019_Nova:{0:.72,1:.68,2:.76},
  H018_Coronation:{1:.81,2:.74,3:.63},
  Yearburst:{3:.79,5:.82,6:.84,8:.77},
  LampBloom:{0:.68,1:.74,2:.82},
  Caldera:{1:.87},LotusVerdict:{1:.85}
 }[name];
 for(const [id,alpha] of Object.entries(gains||{})){
  const layer=m.Materials[id]?.Layers[0];
  if(layer?.FilterMode===4&&typeof layer.Alpha==='number')layer.Alpha=alpha;
 }
}
module.exports.balance=balance;
// Curled foam looping at different angular speeds. Use periodic interpolation
// for Stand; the two poses at the seam are equivalent, including elevation.
function current(api,r,peak,last){
 const {m,duration}=api,[a,b]=m.Sequences[1].Interval;
 if(m.Sequences[1].Name!=='Stand')throw Error('Missing water loop');
 const rand=rng(seedOf(api)),plume=section(),spray=section(),lace=section();
 for(let j=0;j<8;j++){
  const a=TAU*j/8,span=.78+.36*rand(),h=r*(.19+.25*rand());
  const crest=(t,k)=>polar(a+span*t,r*(.61+.22*t+.043*sin(t*PI*1.8)+.035*k),14+h*(.94*sin(t*PI)+.11*k+.16));
  strip(plume,t=>crest(t,0),t=>r*(.16-.088*t),1,12,t=>.92-2.43*t);
  strip(lace,t=>crest(t,1),r*.044,0,15,t=>.44-t*1.4);
  for(let i=0;i<8;i++){
   const p=crest(.04+rand()*.91,rand()*3-1);
   glint(lace,p,3+rand()*5,a);
   glint(spray,vadd(p,polar(a,rand()*r*.165,rand()*h*.86)),3+rand()*5,a);
  }
 }
 const layers=[[plume,'Foam',1,'29aaff',1],[lace,'Whitecaps',1,'d3ffff',1.1],[spray,'Droplets',-1,'85fbff',1.1]];
 if(r===176){
  const falls=section(),beads=section();
  for(let j=0;j<13;j++){
   const a=j*TAU/13,h=74+rand()*118,d=67+rand()*70;
   const f=t=>polar(a+.78*t,d*t**.81,15+4*h*t*(1-t));
   strip(falls,f,t=>6+t*3,1,18,t=>.21+1.8*t);
   strip(beads,t=>vadd(f(t),polar(a+.96,5,1)),2.9,0,18);
   for(let k=0;k<9;k++){
    const p=vadd(f(.25+.75*rand()),polar(a+rand(),rand()*14,rand()*19));
    glint(beads,p,3.3+rand()*6.8,a);
   }
  }
  layers.push([falls,'Cascade',1,'2998fa',.84],[beads,'Dew',1,'91f5ff',.98]);
 }
 for(const [mesh,name,speed,col,weight] of layers){
  paths(api,mesh,col,[[0,.08],[duration,peak*weight]],name);
  const geo=m.GeosetAnims.at(-1),bone=m.Bones.at(-1);
  geo.Alpha.Keys=geo.Alpha.Keys.filter(k=>k.Frame<a||k.Frame>b);
  const frame=(Frame,Vector)=>({Frame,Vector:new Float32Array(Vector)});
  const turns=[[0,-22],[duration,0]],scl=[frame(0,[.61,.61,.43]),frame(duration,[1,1,1])];
  for(let k=0;k<=8;k++){
   const q=k/8,time=round(a+(b-a)*q),p=sin(PI*q)**2;
   geo.Alpha.Keys.push(frame(time,[weight*(peak+(last-peak)*p)]));
   turns.push([time,360*q*speed]);
   scl.push(frame(time,[1-.08*p,1-.08*p,1+.41*sin(q*TAU)]));
  }
  for(const frameTime of m.Sequences[2].Interval){
   turns.push([frameTime,360*speed]);scl.push(frame(frameTime,[1,1,1]));
  }
  geo.Alpha.Keys.sort((x,y)=>x.Frame-y.Frame);
  bone.Rotation={LineType:1,GlobalSeqId:null,Keys:turns.map(([time,deg])=>frame(time,[0,0,sin(deg*PI/360),cos(deg*PI/360)]))};
  bone.Scaling={LineType:1,GlobalSeqId:null,Keys:scl};
 }
}
// H004 R and H005 shared signet. Small paired arches rise off the surface
// in waves. Each Edict grows taller; a flame seal bends towards the centre.
function parapet(api,pal,r,rank){
 const fire=rank===0,n=fire?7:6+rank*2,d=fire?517:594;
 const main=[],edge=[],stars=[];
 for(let k=0;k<2;k++){
  const u=section(),v=section(),g=section();
  u.motion=v.motion=g.motion={s:[[0,[.84,.84,.03]],[97+k*23,[.94,.94,.63]],[201+k*52,[.96,.96,1]],[d,[fire?.63:1,fire?.63:1,fire?1.26:.37]]],
   rot:[fire?52:12,k*180/n,0,d]};
  for(let i=0;i<n;i++){
   const a=TAU*i/n,H=fire?56+21*sin(5*a):32+rank*16;
   const shape=t=>polar(a+(fire?.36:TAU*.86/n)*t,r*(.87+(fire?-.14*t:.074*sin(PI*t))),14+H*(fire?t:sin(t*PI)*(.94+.06*cos(a))));
   strip(u,shape,fire?16:9,1,10,q=>q*PI-.76);
   strip(v,t=>vadd(shape(t),[0,0,3]),3.7,0,11);
   const point=shape(fire?.86:.5);
   crystal(g,point,polar(a,.14,1),fire?10:17,2.2,a);
   glint(g,point,fire?8.8:10,a);
  }
  main.push(u);edge.push(v);stars.push(g);
 }
 const alpha=[[0,.19],[81,.69],[264,.56],[d,0]];
 paths(api,group(main),pal[1],alpha,'Vault');
 paths(api,group(edge),pal[2],keys(alpha,.86),'VaultLip');
 paths(api,group(stars),pal[2],[[0,.08],[121,.87],[291,.93],[d,0]],'Keystones');
}
function pinions(api){
 const wing=[],spark=[],rand=rng(90);
 for(let k=0;k<3;k++){
  const turn=(k-1)*37;
  const m={s:[[0,[.35,.35,.24]],[106,[.85,.92,.94]],[290,[1,1,1]],[399,[1.01,1.01,.58]]],
   rot:[47,-22+turn,0,392],move:[[0,[0,0,5]],[134,[0,0,40]],[390,[0,0,8]]]};
  const a=section(m),b=section(m);
  for(let i=0;i<4;i++){
   const phi=i*.15-.21,t0=66+rand()*93;
   const point=t=>polar(phi+.56*t,t0+t*82,21+21*sin(t*PI));
   const p1=point(1),axis=unit(sub(p1,point(0)));
   crystal(a,point(.46),axis,68,5.7,phi);
   for(let j=0;j<5;j++){
    const base=point(.15+.14*j);
    for(let side of [-1,1]){
     const dir=polar(.51+side*.52,28-j*2,2+rand()*5);
     strip(b,u=>vadd(base,mul(dir,u)),1.94,0,3);
    }
   }
   glint(b,p1,8.5,phi);
  }
  wing.push(a);spark.push(b);
 }
 paths(api,group(wing),'8758ef',[[0,.15],[74,.73],[186,.62],[381,0]],'Feathers');
 paths(api,group(spark),'ddbcff',[[0,.07],[103,.97],[264,.68],[392,0]],'Barbs');
}
// Rays peel away from a vertical beam and branch in space. Each of the
// three crowns has its own spin, growth and extinction curve.
function storm(api,t,h,r){
 const random=rng(472);
 for(let k=0;k<3;k++){
  const g=section(),a=t+83*k;
  for(let j=0;j<4;j++){
   const phi=j*PI/2+k*2.31;
   const p=Array.from({length:12},(_,i)=>{
    const q=i/11;return polar(phi+.21*random(),r*(.17+q*.59+(.24*random()-.11)*sin(q*PI)),h*(1-q)**1.59+12);
   });
   function path(t){
    const q=t*11,j=min(10,Math.floor(q));return vadd(p[j],mul(sub(p[j+1],p[j]),q-j));
   }
   strip(g,path,t=>9.7-4*t,0,22,phi*.23);
   const start=p[6];
   strip(g,q=>vadd(start,polar(phi+q*.79,r*.36*q,12-75*q+13*sin(q*14))),4,0,10,.49);
   glint(g,p[9],18,phi);
  }
  paths(api,g,k===1?'ffdf9e':'93eaff',[[a,0],[a+41,.96],[a+119,.23],[a+161,.89],[a+240,0],
    [a+402,0],[a+464,.75],[a+552,.1],[a+613,.53],[a+754,0]],'Thunder'+k,{rot:[21,46*k,a,a+743]});
 }
}
Object.assign(module.exports,{current,parapet,pinions,storm});
// A lifted pavilion on the final lamp, an asymmetric chain of garnets for
// the blood moon. Nothing is emitted on the corresponding warning models.
module.exports.lantern=function lantern(api,r,d,red){
 const T=program(0,d),rand=rng(9967),arc=[],gems=[],dust=[];
 for(let k=0;k<3;k++){
  const g=section(),p=section(),c=section();
  const start=.05*k;
  g.motion=p.motion={rot:[(red?-155:80)*(k===1?-.74:1),47*k,0,d],
   s:[[0,[.15,.15,.01]],[T(.19+start),[.82,.82,.79]],[T(.46+start),[.96,.96,1.07]],[T(.98),[.66,.66,.29]]]};
  c.motion={...p.motion,rot:[red?-145:112,30*k,0,d],move:[[0,[0,0,0]],[T(.42),[0,0,25]],[d,[0,0,125]]]};
  for(let i=0;i<(red?1:2);i++){
   const a=i*PI+k*.85,theta=red?3.9:2.67;
   const line=t=>polar(a+theta*t,r*(.85-.14*k+.047*cos(t*9)),26+r*(.15+.55*sin(PI*t)+.08*k));
   strip(g,line,red?9:13,0,30,t=>t*.9+.3);
   strip(g,t=>vadd(line(t),polar(a+t*theta,r*.048,6)),red?5:7,0,26,t=>t*.9+.15);
   for(let j=0;j<11;j++){
    const pt=line(.092+j*.083);
    if(j%3===0)crystal(p,pt,polar(a+theta*j/11,.49,1),red?42:54,8.6,a);
    glint(p,pt,j%3?9.2:26,.6*a);
    for(let n=0;n<3;n++)glint(c,vadd(pt,polar(a+rand()*4,rand()*41,rand()*65)),4+rand()*8,a);
   }
  }
  arc.push(g);gems.push(p);dust.push(c);
 }
 const a=[[0,0],[T(.22),.91],[T(.57),.73],[T(.89),.24],[d,0]];
 paths(api,group(arc),red?'fe487a':'ffc45e',a,'Circlet');
 paths(api,group(gems),red?'ffab8a':'fff5ba',a,'Pendant');
 paths(api,group(dust),red?'ff8c9d':'fff3ce',a,'Motes');
};
