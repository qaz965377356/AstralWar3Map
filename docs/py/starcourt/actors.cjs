/** Equip existing MDX800 units. Only additive nodes, material and geoset tails
 * belong to this pass. A record on the first added node makes it replaceable.
 * Build after the original unit toolchain and before regenerating the IMP. */
'use strict';
const {fs,path,war,assert,bin,source,writeFile,atlas,encode,Mesh,Rig,F,PI,TAU,abs,min,max,round,
  sin,cos,add,sub,mul,polar,weight,DEG,sat,S,bell,anim,quat,O,X,Y,Z,pen,palette,mats:C}=require('./mesh.cjs');
const tag='SCv1 ';
const lists=['Nodes','Bones','Materials','Textures','Geosets','GeosetAnims','CollisionShapes'];
function begin(m){
 const marks=m.Bones.filter(b=>b.Name.startsWith(tag));
 assert(marks.length<=1);
 if(marks.length){
  const n=marks[0].Name.substring(tag.length).split(' ').map(Number);
  assert(n.length===lists.length&&n[0]===marks[0].ObjectId);
  assert(m.Nodes.slice(n[0]).every(v=>v.Name.startsWith('SC')),'other tool added unrecognized nodes, rebuild from the clean unit');
  // Restore original single-bone groups before removing our digit joints.
  for(const g of m.Geosets.slice(0,n[4])){
   const seam=g.Groups.findIndex(gr=>gr.some(i=>i>=n[0]));
   if(seam<0)continue;
   const origin=g.Groups.slice(0,seam);
   const map=g.Groups.map((gr,i)=>{
    if(i<seam)return i;
    const child=gr.find(k=>k>=n[0]);
    assert(child!=null&&m.Nodes[child].Name.startsWith('SC_Bend'));
    const parent=m.Nodes[child].Parent,base=origin.findIndex(ids=>ids.length===1&&ids[0]===parent);
    assert(base>=0);return base
   });
   g.Groups=origin;
   g.VertexGroup=g.VertexGroup.map(i=>map[i]);
   g.TotalGroupsCount=origin.reduce((a,v)=>a+v.length,0)
  }
  for(let i=0;i<n.length;i++){
   assert(n[i]>=0&&n[i]<=m[lists[i]].length);
   m[lists[i]].length=n[i]
  }
  m.PivotPoints.length=n[0]
 }
 const record=tag+lists.map(k=>m[k].length).join(' ');
 const r=new Wardrobe(m);r.marker=r.bone('Start');
 m.Nodes[r.marker].Name=record;
 return r
}
class Wardrobe extends Rig {
 constructor(m){
  super(m,true);
  this.intervals=[];
  for(const s of m.Sequences.slice().sort((a,b)=>a.Interval[0]-b.Interval[0]||b.Interval[1]-a.Interval[1])){
   const [a,b]=s.Interval;
   if(b<=a||this.intervals.some(c=>a>=c.a&&b<=c.b))continue;
   const d=b-a,name=s.Name.toLowerCase(),walk=name.startsWith('walk'),atk=name.startsWith('attack'),
    spell=/spell|morph|channel/.test(name),death=/death|decay|dissipate/.test(name),hit=/stand hit/.test(name);
   this.intervals.push({a,b,d,name,walk,atk,spell,death,hit,loop:!s.NonLooping&&!atk&&!spell&&!death&&!hit})
  }
  this.body=new Mesh();this.hot=new Mesh();this.rim=new Mesh();this.trim=new Mesh()
 }
 // A delayed response for freely hanging elements. No change to the original
 // hand contact, body root or gait keys. Both ends of looping clips match.
 keys(fn,rotation=false,lag=0,coarse=false){
  const all=[];
  for(const c of this.intervals){
   const n=coarse?(c.death?4:2):c.death?5:c.spell||c.atk?14:c.walk?16:12;
   const times=new Set(Array.from({length:n+1},(_,j)=>round(j*c.d/n)));
   if(!coarse&&(c.spell||c.atk))for(const f of [117,156,222,285,345,419]){
    if(f<c.d)times.add(f)
   }
   for(const t of [...times].sort((a,b)=>a-b)){
    const u=t/c.d,q=u-lag/c.d,phase=TAU*q;
    const swing=c.walk?sin(phase*2):sin(phase);
    const wind=c.walk?1:0;
    const cast=c.atk||c.spell||c.hit;
    const peak=c.hit?.25:c.spell?.37:.285;
    const strike=cast?(bell(q,peak,.093)-.38*bell(q,peak-.14,.084)-.41*bell(q,peak+.20,.121)+.19*bell(q,peak+.41,.15))*S(u,0,.14)*(1-S(u,.81,1)):0;
    const v=fn({u,q,t,phase,swing,wind,strike,...c});
    all.push([c.a+t,rotation?quat(...v):v])
   }
  }
  const result=anim(all);
  if(rotation){
   const {thin}=require('./phrasing.cjs');
   const reduced=this.intervals.flatMap(c=>thin(result.Keys.filter(v=>v.Frame>=c.a&&v.Frame<=c.b),true,.0037));
   // Preserve every clip boundary, including aliases with a shared frame.
   result.Keys=[...new Map(reduced.map(q=>[q.Frame,q])).values()].sort((a,b)=>a.Frame-b.Frame)
  }
  return result
 }
 joint(name,parent,pivot,rot,lag=0,move=null){
  const b=this.bone(name,parent,pivot),n=this.m.Nodes[b];
  if(rot)n.Rotation=this.keys(rot,true,lag);
  if(move)n.Translation=this.keys(move,false,lag);
  return b
 }
 dim(level=1,shine=false){
  return this.keys(({death,u,atk,spell})=>death?level*(1-S(u,.07,.43)):
    level*(shine?.69+.12*cos(TAU*u)+(atk||spell?.29:0)*sin(PI*u):1),false,0,true)
 }
 finish(core,trim){
  if(this.body.size)this.solid(this.body,this.dim(),{select:false});
  if(this.trim.size)this.veil(this.trim,this.dim(.84));
  if(this.hot.size)this.glow(this.hot,core,this.dim(.86,true));
  if(this.rim.size)this.glow(this.rim,trim,this.dim(.84,true));
 }
 collision(z,radius){
  if(this.m.CollisionShapes.length)return;
  const b=this.node('SC_Selection',null,O,8192);
  b.Shape=2;b.Vertices=F([0,0,z]);b.BoundsRadius=radius;
  this.m.CollisionShapes.push(b)
 }
}
function milo(r){
 const {body:A,hot:L,rim:G}=r;
 // Hand-painted reliquary brush carried by the hand that casts the piece.
 const hand=41,p=[2,-16,48],shaft=r.joint('Calligraphy',hand,p,
   ({wind,swing,strike})=>[5+6*swing,-4+3*swing-wind*11+22*strike,5*strike],21);
 require('./phrasing.cjs').direction(r,shaft,(c,u,t)=>{
  const lift=sin(u*PI),cut=bell(t,226,90)*S(u,0,.17)*(1-S(u,.73,1)),wind=bell(t,109,61)*S(u,0,.10);
  return [5+11*lift-38*wind,-4+42*cut+13*lift-16*wind,16*cut-19*lift-14*wind]
 });
 const f=(t,x=0,y=0)=>[p[0]+.58*t+x,p[1]-.33*t+y,p[2]+.89*t];
 A.tube(shaft,[[...f(-22),.25],[...f(-13),1.03],[...f(7),.75],[...f(16),1.23]],C.ink,7,5);
 for(const t of [-14,9,15])A.pipe(shaft,u=>f(t+1.7*u),1.34,C.gold,2,6);
 A.leaf(shaft,[[...f(-15),1],[...f(-19),1.8],[...f(-26,1,1),.05]],Y,C.red,C.gold,4);
 const jewel=f(23);
 A.gem(shaft,jewel,[4,0,-1],[0,4,0],sub(f(30),jewel),C.mint);
 for(const s of [-1,1]){
  A.tube(shaft,[[...f(14),1.37],[...f(19,6*s),1.1],[...f(25,6*s),.83],[...f(30),.64]],C.gold,7,4);
  const a=f(24,s*6);
  A.gem(shaft,a,[1.32,0,0],[0,1.36,0],[0,0,3.1],C.celadon)
 }
 A.gem(shaft,f(30),[3,0,0],[0,3,0],[1,0,4],C.gold);
 L.star(shaft,jewel,10);G.star(shaft,f(31),5);
 // The crown follows the head. The back crest fans around the hat, keeping
 // the entire frontal portrait window clear.
 const head=24;
 for(const s of [-1,1]){
  const tab=[-5,7*s,84];
  A.leaf(head,[[...tab,1.8],[-8,12*s,87,4.7],[-12,16*s,97,.05]],X,C.celadon,C.gold,6);
  A.gem(head,[-4,10*s,85],[2.7,0,0],[0,2.8,0],[0,0,5.2],C.gold);
  A.gem(head,[-3,11*s,85],[2,0,0],[0,2.36,0],[0,0,3.8],C.red);
  const drop=r.joint('Hat'+s,head,tab,({swing,wind,strike})=>[s*(7*swing+12*strike),12*swing-26*wind-35*strike,8*swing],56);
  A.tube(drop,[[...tab,.7],[-8,14*s,80,.6],[-10,15*s,73,.36]],C.gold,4,3);
  A.gem(drop,[-10,15*s,72],[1.55,0,0],[0,1.58,0],[0,0,3.8],C.mint);
  G.star(drop,[-9,15*s,73],3.9);
  // A layered, split-silk train. Two moving joints per side, with blended
  // vertex groups halfway through each hinge and a delayed fan-out.
  const tail=[[-6,7*s,66,1.3],[-15,14*s,57,5.8],[-24,20*s,47,4.2],
   [-36,(25+3*s)*s,35,6.7],[-45,(22+6*s)*s,27,3.8],[-50,18*s,21,0]];
  const root=r.joint('Kite'+s,22,tail[0].slice(0,3),({phase,wind,swing,strike})=>
    [s*(5+6*swing+10*strike),5*cos(phase+s)-14*wind-11*strike,s*(4*swing-4*wind-7*strike)],68);
  const tip=r.joint('Train'+s,root,tail[2].slice(0,3),({phase,swing,wind,strike})=>
    [s*(12*swing+14*strike),10*cos(phase*2+s)-9*wind-14*strike,s*14*swing],138);
  const cloth=u=>u<.34?root:u<.54?[root,tip]:tip;
  A.leaf(cloth,tail,[-.83,s*.65,.86],C.ink,C.gold,9);
  const plume=u=>[-10-40*u, s*(11+15*sin(PI*u*.81)+8*u*s),62-32*u-5*sin(u*PI)];
  A.band(cloth,plume,u=>2.6*sin(PI*u),Z,C.celadon,13,(u,k)=>k>0?.91:.32);
  L.band(cloth,plume,u=>1.35*sin(PI*u),Z,'line',13);
  const pennant=u=>[-8-32*u,s*(11+22*u-4*sin(u*TAU)),62-26*u+3*sin(u*TAU)];
  A.band(cloth,pennant,u=>1.9*sin(PI*u),Y,C.red,12,(u,k)=>k===1?.56:.94);
  A.gem(tip,pennant(.97),[1.07,0,0],[0,1.35,0],[0,0,2.54],C.gold);
  A.leaf(22,[[2,4*s,68,1.4],[2,9*s,69,4.2],[-2,14*s,64,1]],Z,C.celadon,C.gold,5)
 }
 // Talisman on the braid, skinned to the existing hair bones.
 A.gem(26,[-16,-1,65],[2.74,0,0],[0,5,0],[-5,0,-7.6],C.gold);
 A.gem(26,[-18,-1,66],[2.3,0,0],[0,3.75,0],[-4,0,-5.44],C.ink);
 A.gem(26,[-20,-1,67],[1.8,0,0],[0,2.2,0],[-2.3,0,-3.3],C.mint);
 L.star(26,[-21,-1,67],5);
 r.finish('70ffcb','ffac47')
}

module.exports={begin,milo};

// Shoulder-to-tip bands share the original wing joints. Sweep in X as well
// as Z, so even a very steep camera sees the negative space between vanes.
function nocturne(r){
 weldUnlit(r.m);
 const {body:A,hot:L,rim:G}=r;
 // The inherited Spell Two projected a blue disk over the face. The matching
 // shield now belongs to the actual two-second buff, not the portrait actor.
 for(const geo of r.m.GeosetAnims.filter(g=>g.GeosetId===2||g.GeosetId===3)){
  geo.Alpha=anim(r.intervals.flatMap(c=>[[c.a,0],[c.b,0]]));
 }
 for(const s of [-1,1]){
  const base=s===1?44:47;
  const bind=u=>weight([base,base+1,base+2],min(1,u*1.45));
  const spar=[[-15,10*s,113,1.1],[-16,31*s,133,7.9],[-24,66*s,146,8],[-32,94*s,154,4.1],[-42,129*s,181,.05]];
  A.leaf(bind,spar,[-.5,0,.82],C.onyx,C.gold,8);
  A.gem(base,[-16,19*s,125],[6,0,0],[0,9,0],[0,0,12],C.gold);
  A.gem(base,[-16,19*s,127],[6.4,0,0],[0,7,0],[0,0,10.4],C.amethyst);
  A.gem(base,[-16,19*s,129],[6.7,0,0],[0,4,0],[0,0,7],C.iris);
  G.star(base,[-17,19*s,135],10);
  for(let k=0;k<4;k++){
   const p=[-21,(26+k*13)*s,123+k*6.5];
   const hinge=base+(k===0?0:k===1?1:2);
   const j=r.joint('Quill'+k+'_'+s,hinge,p,({phase,strike,wind,swing})=>[
    s*(8*sin(phase-k*.58)+16*strike-7*wind),6*swing-12*strike,s*(-5*cos(phase-k*.29)+16*strike+wind*7)],29+k*27);
   const q=[-50-k*5,(57+k*26)*s,92+21*k];
   const ctrl=[[...p,1],[p[0]-9,p[1]+13*s,p[2]-9,9],[q[0]+11,q[1]-10*s,q[2]+1,6.8],[...q,.05]];
   const joint=u=>u<.16?hinge:u<.31?[hinge,j]:j;
   A.leaf(joint,ctrl,[.37,-.16*s,.9],k%2===0?C.onyx:C.amethyst,k===1?C.gold:C.iris,k===3?6:5);
   const line=u=>add(mul(p,1-u),add(mul(q,u),[0,3*s*sin(PI*u),-4*sin(PI*u)]));
   L.band(joint,line,u=>4*sin(PI*u),Z,'blade',9)
  }
  // Ear ornament and short secondary feather at the jaw.
  const head=3;
  A.leaf(head,[[1,12*s,136,2],[-9,17*s,144,5.2],[-18,24*s,157,.07]],X,C.onyx,C.gold,4);
  A.gem(head,[-3,15*s,138],[4,0,0],[0,3,0],[0,0,6],C.iris);
  G.star(head,[-2,17*s,139],5);
  // The lower hem fans out under impulse, attached to the old waist.
  const p=[0,9*s,84],b=r.joint('Swallow'+s,0,p,
    ({swing,wind,strike})=>[s*(4*swing+18*strike),4*swing-15*wind-16*strike,s*9*swing],78);
  A.leaf(b,[[...p,3],[-11,18*s,71,10],[-18,20*s,54,11],[-32,22*s,39,.08]],[-.34,s*.9,.44],C.amethyst,C.gold,5);
  A.gem(b,[-26,23*s,49],[2,0,0],[0,2,0],[0,0,4.5],C.dawn);
 }
 const throat=[17,0,113];
 A.gem(2,throat,[3,0,0],[0,5,0],[0,0,8],C.gold);
 A.gem(2,[19,0,113],[3,0,0],[0,3.5,0],[0,0,5.2],C.amethyst);
 L.star(2,[21,0,114],6);
 r.finish('b068fa','ffbd61')
}
module.exports.nocturne=nocturne;

function skinBend(r,geo,parent,child,w){
 const g=r.m.Geosets[geo],origin=g.Groups.findIndex(gs=>gs.length===1&&gs[0]===parent);
 assert(origin>=0&&g.Groups.length<253);
 const one=g.Groups.push([parent,parent,child])-1;
 const two=g.Groups.push([parent,child,child])-1;
 const end=g.Groups.push([child])-1;
 g.TotalGroupsCount+=7;
 let count=0;
 for(let i=0;i<g.VertexGroup.length;i++){
  if(g.VertexGroup[i]!==origin)continue;
  const v=w(...g.Vertices.subarray(i*3,i*3+3));
  if(v<.16)continue;
  g.VertexGroup[i]=v<.50?one:v<.835?two:end;
  count++
 }
 assert(count>8,'insufficient skinned vertices')
}
// Dynamic response to the original 222 ms spell point and 285 ms attack point.
function accent(c,lag=0){
 if(!(c.atk||c.spell))return 0;
 const d=c.t-lag-(c.atk?285:222);
 return (bell(d,0,72)-.53*bell(d,-105,65)-.37*bell(d,152,92)+.11*bell(d,297,107))*
   S(c.u,0,.12)*(1-S(c.u,.73,1))
}
function dragon(r,beast){
 const {body:A,hot:L,rim:G}=r;
 for(const s of [-1,1]){
  const wing=s===1?14:24,p=beast?[-8,43*s,119]:[-19,16*s,85];
  const finger=r.joint('BendFinger'+s,wing,p,c=>{
   const f=accent(c,63),v=c.phase+s*.09;
   return [s*((beast?11:7)*sin(v-.46)-18*f),6*cos(v)+13*f,s*(5*sin(v+.25)+16*f-c.wind*6)]
  },76);
  const flex=beast?
   (x,y,z)=>S(Math.hypot(x+8,abs(y)-43,(z-119)*.64),12,64)*S(-x+abs(y)/3,13,48):
   (x,y,z)=>S(-x,16,43);
  skinBend(r,3,wing,finger,flex);
  const vane=p=>{
   const v=flex(...p);
   return v<.16?wing:v<.50?[wing,wing,finger]:v<.835?[wing,finger,finger]:finger
  };
  if(beast){
   // Broken leading-edge scales leave a dark silhouette between the membranes.
   const at=[-9,44*s,121];
   A.gem(wing,at,[6,0,0],[0,6,0],[0,0,8.4],C.ash);
   A.gem(wing,[-10,45*s,124],[5,0,0],[0,5,0],[0,0,7],C.flame);
   L.star(wing,[-9,45*s,127],10);
   const hinge=u=>u<.25?wing:u<.58?[wing,finger]:finger;
   A.leaf(hinge,[[...p,4],[-17,56*s,132,7],[-25,69*s,136,4.5],[-42,81*s,148,.08]],Z,C.ash,C.gold,6);
   const tips=[[-21.74,86*s,116],[-45.92,84*s,89],[-65.76,70*s,63],[-74.2,49*s,47]];
   for(let j=0;j<4;j++){
    const q=tips[j],f=u=>add(add(mul(p,1-u),mul(q,u)),[-2,4*s*sin(PI*u),5*sin(PI*u)]);
    const linked=u=>vane(f(u));
    const highlight=u=>add(f(u),[-2.8,0,2.8]);
    A.band(linked,highlight,u=>1.88*sin(PI*u),[.68,0,.75],C.gold,7,(u,k)=>k===1?.79:.24);
    L.band(linked,highlight,u=>3.95*sin(PI*u),[.68,0,.75],'line',9);
    const base=f(.66),edge=add(q,[-12-j*1.55,(9-j)*s,5-j*4]);
    const points=[[...base,2.45],[...q,4.52],[...edge,.05]];
    A.leaf(u=>vane(f(.66+.34*min(1,2*u))),points,X,C.onyx,C.gold,3);
    G.star(vane(q),q,7.2)
   }
   // Spectral fins extend the cheek tufts and taper into fine sparks.
   const base=[17,14*s,86];
   const whisk=r.joint('Cheek'+s,4,base,c=>[s*(6*c.swing+10*accent(c,31)),8*sin(c.phase)-13*accent(c,41),s*7*c.swing],66);
   A.leaf(whisk,[[...base,3],[5,20*s,84,5],[-11,25*s,94,.02]],Y,C.onyx,C.gold,5);
   const flare=u=>[34-47*u,(9+23*u)*s,82+5*sin(u*PI*2.1)+1.1*u];
   A.band(whisk,flare,u=>2.7*sin(u*PI),Y,C.flame,10,(u,v)=>v===1?.93:.25);
   L.band(whisk,flare,u=>5.3*sin(u*PI),Y,'blade',12);
   const tooth=[40,6*s,73];
   A.gem(27,tooth,[2.5,0,0],[0,2.4,0],[3,0,7],C.dawn)
  }else{
   // Twin black-lacquer plumes break the block of red behind the helmet.
   const bind=u=>u<.24?wing:u<.55?[wing,finger]:finger;
   const knots=[[-8,s*12,92,4],[-22,s*24,105,7],[-42,s*29,101,5],[-60,s*42,106,.02]];
   A.leaf(bind,knots,[-.25,.4*s,.84],C.onyx,C.gold,7);
   const desc=[[-6,s*14,83,3],[-27,s*19,78,6.7],[-39,s*30,73,5],[-56,s*34,59,.06]];
   A.leaf(bind,desc,[-.31,.64*s,.61],C.ash,C.flame,6);
   const fire=u=>[-16-48*u,(19+13*u)*s,87+6*sin(PI*u*1.7)+6*u];
   A.band(bind,fire,u=>4.8*sin(u*PI),Y,C.flame,11,(u,v)=>v===1?.98:.27);
   L.band(bind,fire,u=>9*sin(u*PI),Y,'satin',12);
   // Shoulder guard slopes clear of the arm's pivot.
   const pad=s===1?7:17;
   A.leaf(pad,[[1,19*s,92,2],[2,28*s,94,7],[-8,34*s,101,.09]],Z,C.onyx,C.gold,5);
   G.star(pad,[6,27*s,95],6);
   const tail=r.joint('Pennon'+s,s===1?13:23,[-4,13*s,60],c=>[s*(9*c.swing+17*accent(c,110)),-15*c.wind-24*accent(c,70),s*7*sin(c.phase)],89);
   A.leaf(tail,[[-5,14*s,61,2],[-19,23*s,48,6],[-42,23*s,33,7],[-58,19*s,26,.01]],[-.5,.54*s,.72],C.onyx,C.gold,6);
   A.gem(tail,[-49,21*s,30],[2.5,0,0],[0,3,0],[0,0,4],C.flame)
  }
 }
 if(beast){
  const tip=r.joint('BendTail',26,[-78,11,26],c=>[16*cos(c.phase),12*sin(c.phase)-24*accent(c,144),16*sin(c.phase+.4)-22*accent(c,138)],121);
  skinBend(r,3,26,tip,x=>S(-x,78,101));
  const lash=u=>[-90-51*u,15+15*u+4*sin(TAU*u),31+19*u+6*sin(PI*u)];
  A.leaf(tip,[[-87,12,27,3],[-100,19,34,8.9],[-114,23,36,5],[-133,27,49,.06]],Z,C.onyx,C.flame,6);
  L.band(tip,lash,u=>6*sin(PI*u),Z,'satin',12);
  G.star(tip,[-114,24,38],8);
  const j=r.joint('Chin',27,[36,0,71],c=>[0,8*c.swing-22*accent(c,52),7*accent(c,67)],45);
  A.leaf(j,[[36,0,73,2.1],[34,0,65,5.1],[23,0,55,.02]],Y,C.ash,C.flame,5);
  L.star(j,[35,0,67],6)
 }else{
  // Keep the native contact point and the original grip. Shattered obsidian
  // bevels echo the meteor shell. The inner edge is the hottest point.
  const sword=25;
  A.leaf(sword,[[10,-18,54,4],[25,-18,62,7.2],[40,-18,56,5.8],[61,-18,57,3.8],[81,-18,68,.01]],Y,C.onyx,C.dawn,7);
  A.leaf(sword,[[7,-18,51,2],[20,-18,46,5],[38,-18,50,2.8],[55,-18,55,.01]],Y,C.ash,C.gold,5);
  const edge=u=>[14+64*u,-21,51+13*u-4*sin(PI*u)];
  for(const s of [-1,1]){
   const seam=u=>[16+58*u,-18+s*4.25,59+5.5*u-7.5*u*u+3.2*cos(5.87*u-.3)];
   A.band(sword,seam,u=>1.63*sin(PI*u)**.48,Y,C.flame,13,(u,k)=>k===1?.95:.37);
   L.band(sword,seam,u=>3.6*sin(PI*u),Y,'line',13)
  }
  L.band(sword,edge,u=>4.5*sin(PI*u),Y,'line',13);
  G.star(sword,[21,-20,56],9);
  A.gem(4,[3,0,115],[4.8,0,0],[0,4.5,0],[0,0,9],C.onyx);
  A.gem(4,[6,0,117],[3.4,0,0],[0,3,0],[0,0,6],C.dawn)
 }
 r.finish('ff6223','ffd66e')
}
module.exports.heir=r=>dragon(r,false);
module.exports.wyrm=r=>dragon(r,true);

// The inherited Nocturne material is unlit (bit 0). Merge only bit-identical
// positions, UVs and skin groups, with the same material, within one geoset.
// Discarding a duplicate's normal is safe only for an unlit layer.
function weldUnlit(m){
 for(const g of m.Geosets){
  if(!m.Materials[g.MaterialID].Layers.every(q=>(q.Shading&1)&&!(q.Shading&2)))continue;
  const remap=[],unique=new Map(),indices=[];
  for(let i=0;i<g.VertexGroup.length;i++){
   const key=[g.VertexGroup[i],...g.Vertices.subarray(3*i,3*i+3),
     ...g.TVertices.flatMap(q=>[q[2*i],q[2*i+1]])].join('|');
   if(!unique.has(key)){unique.set(key,indices.length);indices.push(i)}
   remap[i]=unique.get(key)
  }
  if(remap.length===indices.length)continue;
  const subset=(v,n)=>new v.constructor(indices.flatMap(i=>Array.from(v.subarray(n*i,n*i+n))));
  g.Vertices=subset(g.Vertices,3);g.Normals=subset(g.Normals,3);
  g.TVertices=g.TVertices.map(v=>subset(v,2));
  g.VertexGroup=subset(g.VertexGroup,1);g.Faces=g.Faces.map(i=>remap[i])
 }
}

// The portrait is a separate model. Reuse only the accessory triangles attached
// to the same head hierarchy, keeping its hand-authored CAMS, face and blink pose.
function portrait(r,body,root){
 const cut=body.marker,from=body.m,m=r.m;
 const map=new Map();
 function bone(id){
  if(map.has(id))return map.get(id);
  const n=from.Nodes[id];
  if(id<cut){
   assert(m.Nodes[id]?.Name===n.Name&&m.Nodes[id].PivotPoint.join()===n.PivotPoint.join());
   return id
  }
  const j=r.joint(n.Name.substring(3),bone(n.Parent),Array.from(n.PivotPoint),
    c=>[4*sin(c.phase),4*cos(c.phase),3*sin(c.phase*2)],36);
  map.set(id,j);return j
 }
 const linked=id=>{
  for(let i=id;i!=null;i=from.Nodes[i].Parent)if(i===root)return true;
  return false
 };
 if(root===3)weldUnlit(m);
 const counts=from.Nodes[cut].Name.substring(tag.length).split(' ').map(Number);
 for(let j=counts[4];j<from.Geosets.length;j++){
  const g=from.Geosets[j],geo=new Mesh(),used=new Map(),group=id=>g.Groups[g.VertexGroup[id]];
  for(let i=0;i<g.Faces.length;i+=3){
   const face=Array.from(g.Faces.subarray(i,i+3));
   if(!face.every(f=>group(f).every(linked)))continue;
   for(const v of face){
    if(!used.has(v)){
     const pos=Array.from(g.Vertices.subarray(3*v,3*v+3)),uv=g.TVertices[0].subarray(2*v,2*v+2);
     used.set(v,geo.place(pos,group(v).map(bone),...uv))
    }
    geo.faces.push(used.get(v))
   }
  }
  if(!geo.size)continue;
  const layer=from.Materials[g.MaterialID].Layers[0],anim=from.GeosetAnims.find(q=>q.GeosetId===j);
  const fm=layer.FilterMode;
  r.layer(geo,{fm,tex:from.Textures[layer.TextureID].Image,color:Array.from(anim.Color),alpha:r.dim(fm===4?.68:1,fm===4)})
 }
 assert(m.Geosets.length>countsOf(r)[4],'no head attachment')
}
function countsOf(r){return r.m.Nodes[r.marker].Name.substring(tag.length).split(' ').map(Number)}
module.exports.portrait=portrait;

function queen(r){
 const {body:A,hot:L,rim:G}=r;
 // Head and mandibles use the skin's actual deform joints (the first head
 // attachment in the donor is a static helper high above the actor).
 const head=34,back=28;
 const cam=r.m.Cameras[0];
 cam.Position=F([248,-99,200]);cam.TargetPosition=F([48,-4,147]);cam.FieldOfView=.824;
 for(const s of [-1,1]){
  const crown=r.joint('Crystal'+s,head,[88,15*s,145],c=>
    [s*(4*sin(c.phase)+12*c.strike),6*c.strike,s*5*cos(c.phase)],63);
  const shape=[[102,7*s,130,3],[98,17*s,152,12],[90,24*s,172,9.8],[70,42*s,211,.04]];
  A.leaf(crown,shape,[.88,.42*s,.6],C.sea,C.moon,8);
  const fil=u=>[101-29*u,(12+32*u)*s,138+66*u];
  L.band(crown,fil,u=>4.2*sin(PI*u),X,'line',10);
  // The split outer scythes reappear in the web attack and the warning badge.
  A.leaf(crown,[[94,19*s,137,5],[82,48*s,153,15],[77,74*s,168,12],[66,103*s,161,.05]],
    [1,0,.69],C.ink,C.moon,7);
  A.leaf(crown,[[81,62*s,160,3],[74,87*s,155,7],[84,109*s,123,.07]],X,C.ink,C.mint,6);
  A.gem(head,[105,15*s,129],[5,0,0],[0,8,0],[-5,0,11],C.ink);
  A.gem(head,[109,16*s,131],[4,0,0],[0,6,0],[-4,0,7],C.mint);
  G.star(head,[112,15*s,135],9);
  const claw=s===1?42:43;
  const point=[74,76*s,55];
  const hook=r.joint('Tarsus'+s,claw,point,c=>[s*8*c.strike,17*c.strike,4*c.swing],71);
  const tip=[[...point,1.4],[88,96*s,55,13],[106,107*s,43,10],[132,103*s,14,.01]];
  A.leaf(hook,tip,[.5,.5*s,1],C.ink,C.moon,7);
  A.gem(claw,[89,90*s,59],[7,0,0],[0,5,0],[0,0,8],C.mint);
  L.star(hook,[90,97*s,64],13);
  const scapula=[[3,31*s,66,5],[-21,51*s,89,15],[-41,60*s,102,9],[-67,78*s,124,.05]];
  A.leaf(8,scapula,Z,C.ink,C.moon,6);
  A.leaf(14,[[-34,39*s,76,2],[-54,59*s,94,14],[-86,76*s,115,.01]],Z,C.sea,C.mint,6)
 }
 const p=[113,0,146];
 A.gem(head,p,[7,0,0],[0,17,0],[-11,0,32],C.ink);
 A.gem(head,[118,0,148],[6,0,0],[0,13,0],[-10,0,27],C.moon);
 A.gem(head,[122,0,149],[4,0,0],[0,8,0],[-6,0,19],C.onyx);
 A.gem(head,[126,0,151],[2,0,0],[0,3,0],[-4,0,13],C.dawn);
 G.star(head,[129,0,151],12);
 // Segmented dorsal fan uses the abdomen as its pivot, not the ground.
 const sockets=[];
 for(let i=0;i<7;i++){
  const a=PI+(i-3)*.49,dir=polar(a,1,0);
  const pt=add([-80,0,108],mul(dir,26)),tip=add([-79,0,164+13*cos(i-3)],mul(dir,102));
  const b=r.joint('Loom'+i,back,pt,c=>[4*cos(c.phase+i)+13*c.strike,5*sin(c.phase+i)+10*c.strike,9*c.strike*sin(a)],41+i*23);
  sockets.push({b,p:pt,q:tip});
  const ctrl=[[...pt,4],[...add(mul(pt,.49),mul(tip,.51)),8.1],[...tip,.05]];
  A.leaf(b,ctrl,Z,C.ink,C.moon,5);
  G.star(b,tip,11)
 }
 for(let i=0;i<sockets.length-1;i++){
  const l=sockets[i],f=sockets[i+1];
  for(const z of [.63,.92]){
   const a=add(mul(l.p,1-z),mul(l.q,z)),b=add(mul(f.p,1-z),mul(f.q,z));
   const strand=u=>add(add(mul(a,1-u),mul(b,u)),[6*sin(PI*u),0,-11*sin(PI*u)]);
   const bind=u=>weight([l.b,f.b],u);
   A.band(bind,strand,1.18,Z,C.moon,7,(t,q)=>q===1?.99:.37);
   L.band(bind,strand,3,Z,'line',7)
  }
 }
 A.gem(back,[-88,0,146],[39,0,5],[0,25,0],[0,0,12],C.ink);
 A.gem(back,[-90,0,154],[27,0,5],[0,18,0],[0,0,10],C.moon);
 A.gem(back,[-90,0,161],[19,0,3],[0,6,0],[0,0,8],C.onyx);
 L.star(back,[-91,0,165],17);
 r.finish('65e9ff','fff1a7')
}
function web(r){
 // This unit is numerous. No emitters, no alpha cloud, no new active hinge.
 const {body:A,hot:L}=r;
 A.gem(0,[-45,0,94],[34,0,6],[0,23,0],[0,0,12],C.ink);
 A.gem(0,[-43,0,101],[22,0,5],[0,14,0],[0,0,8],C.sea);
 A.gem(0,[-41,0,106],[16,0,4],[0,7,0],[0,0,8],C.ruby);
 for(const s of [-1,1]){
  A.leaf(0,[[-26,s*8,94,3],[-43,26*s,91,7],[-78,21*s,90,0]],Z,C.sea,C.moon,3);
  A.gem(1,[33,10*s,42],[8,0,0],[0,7,0],[0,0,9],C.red);
  L.star(1,[36,10*s,46],11);
  for(const b of (s===1?[7,11,15,19]:[27,31,35,23])){
   const p=Array.from(r.m.PivotPoints[b]);
   A.gem(b,add(p,[0,0,4]),[8,0,0],[0,9,0],[0,0,11],C.moon);
   A.gem(b,add(p,[0,0,8]),[5,0,0],[0,5,0],[0,0,10],C.sea);
  }
 }
 L.star(0,[-39,0,109],17);
 r.finish('ff6044','ffc99c')
}
module.exports.queen=queen;
module.exports.web=web;

function lich(r){
 const {body:A,hot:L,rim:G}=r;
 const face=180,chest=190,waist=192;
 const cam=r.m.Cameras[0];
 cam.Position=F([125,-48,168]);cam.TargetPosition=F([4,0,148]);cam.FieldOfView=.74;
 // Long graphite visor with two cyan eye cuts. Open under the jaw so the
 // throat and the existing floating motion remain visible.
 A.gem(face,[14,0,143],[6,0,0],[0,16,0],[2,0,24],C.onyx);
 A.gem(face,[18,0,151],[5,0,0],[0,6,0],[0,0,23],C.ink);
 A.gem(face,[21,0,157],[4,0,0],[0,4,0],[0,0,10],C.iris);
 G.star(face,[26,0,158],7);
 const split=[[-17,0,149,1],[-20,0,168,12],[-14,0,191,9],[-3,0,222,.1]];
 A.leaf(face,split,X,C.ink,C.iris,8);
 for(const s of [-1,1]){
  const eye=u=>[22-4*u,s*(1+12*u),141+4*u];
  A.band(face,eye,u=>2.14*sin(PI*u)**.51,X,C.mint,9,(u,k)=>k===1?.98:.72);
  L.band(face,eye,u=>4.1*sin(PI*u),X,'blade',11);
  A.leaf(face,[[16,4*s,149,1],[14,13*s,150,6.1],[8,21*s,156,.05]],X,C.sea,C.snow,5);
  A.leaf(face,[[17,4*s,135,2],[11,10*s,137,4.2],[4,17*s,149,.05]],X,C.onyx,C.iris,5);
  const crown=r.joint('Shard'+s,face,[1,13*s,163],c=>
   [s*(6*sin(c.phase)+8*c.strike),-12*c.strike,s*5*c.swing],56);
  const hook=[[6,11*s,151,2],[-2,22*s,171,9.6],[-4,30*s,186,7.6],[8,33*s,216,.07]];
  A.leaf(crown,hook,[.97,.22*s,.3],C.amethyst,C.snow,8);
  const channel=u=>[5-6*sin(PI*u),s*(17+16*u),159+47*u];
  L.band(crown,channel,u=>4*sin(PI*u),X,'blade',12);
  A.gem(crown,[4,29*s,202],[4,0,0],[0,4.6,0],[1,0,10],C.mint);
  G.star(crown,[6,29*s,201],9);
  const mantle=r.joint('Cope'+s,chest,[-8,26*s,136],c=>
   [s*(4*c.swing-8*c.strike),7*cos(c.phase),s*(14*c.strike+3*sin(c.phase))],83);
  // A broken arc at shoulder height takes the place of a horizontal halo.
  const plate=[[-3,11*s,129,3],[-3,31*s,137,11],[-11,53*s,149,13],[-22,75*s,164,.06]];
  A.leaf(mantle,plate,[1,.2*s,.82],C.ink,C.snow,8);
  A.leaf(mantle,[[-19,33*s,134,2],[-15,57*s,144,11],[-33,84*s,140,.05]],Z,C.amethyst,C.iris,7);
  A.gem(mantle,[2,40*s,140],[8,0,0],[0,6,0],[0,0,11],C.sea);
  A.gem(mantle,[9,40*s,141],[4,0,0],[0,4,0],[0,0,8],C.moon);
  L.star(mantle,[11,41*s,144],12);
  const fold=r.joint('Tatter'+s,mantle,[-25,36*s,117],c=>
   [s*(8*c.swing-16*c.strike),11*cos(c.phase)+14*c.wind,s*8*c.swing],139);
  const joint=u=>u<.26?mantle:u<.59?[mantle,fold]:fold;
  const t=[[-10,39*s,130,2],[-21,50*s,109,16],[-34,52*s,87,13],[-57,64*s,65,9],[-74,72*s,44,.03]];
  A.leaf(joint,t,[.5,s*.76,.24],C.ink,C.iris,9);
  const strip=u=>[-11-57*u,(41+35*u+4*sin(PI*u))*s,123-74*u];
  L.band(joint,strip,u=>6.3*sin(PI*u),[.5,.8*s,.27],'blade',15);
  // Individual hanging diamond links. Their pivots continue to move after a cast.
  const shackle=r.joint('Bind'+s,mantle,[-2,61*s,139],c=>
   [s*(9*sin(c.phase)+5*c.strike),16*sin(c.phase+.42)+21*c.strike,s*12*sin(c.phase*2)],167);
  for(let i=0;i<4;i++){
   const u=i%2,origin=[-3-i*3,s*(59+4*i),134-i*14];
   const a=t=>add(origin,[u*5*sin(t*TAU),s*(1-u)*6*sin(t*TAU),9*cos(t*TAU)]);
   A.pipe(shackle,a,1.42,i===3?C.moon:C.steel,8,4)
  }
  A.gem(shackle,[-14,75*s,79],[5,0,0],[0,5,0],[0,0,18],C.iris);
  G.star(shackle,[-14,75*s,92],9);
  // The cold source follows the existing casting hand instead of hovering
  // at an absolute model-space height.
  const hand=s===1?138:136;
  const p=Array.from(r.m.PivotPoints[hand]);
  A.gem(hand,p,[9,0,0],[0,9,0],[0,0,11],C.ink);
  A.gem(hand,add(p,[1,0,0]),[7,0,0],[0,7,0],[0,0,12],C.moon);
  L.star(hand,p,23);
  for(let i=0;i<3;i++){
   const hem=r.joint('Glacier'+s+'_'+i,waist,[-16+i*12,14*s,86],c=>
     [s*(4*sin(c.phase+i)+5*c.strike),5*cos(c.phase+i)+11*c.wind,5*c.swing],55+i*49);
   const ctrl=[[-13+i*15,13*s,91,3],[-22+i*22,(19+i)*s,61,12],
    [-46+i*36,(34+i*4)*s,32,14],[-76+i*57,(58+i*7)*s,10,.04]];
   A.leaf(hem,ctrl,[.47,s*.84,.79],i===1?C.ink:C.amethyst,i===1?C.moon:C.iris,7)
  }
 }
 A.gem(chest,[18,0,117],[10,0,0],[0,16,0],[0,0,19],C.ink);
 A.gem(chest,[26,0,117],[6,0,0],[0,11,0],[0,0,16],C.iris);
 A.gem(chest,[31,0,117],[3,0,0],[0,4,0],[0,0,11],C.mint);
 G.star(chest,[33,0,118],16);
 r.finish('56edff','cc9bff')
}
module.exports.lich=lich;
