/**
 * Recompose gestures directly in the original bone space. Tracks outside the
 * target interval are untouched. Prefer whole pose samples to independent
 * axis curves (keeps fingers, held props, hair and the pet synchronized).
 */
'use strict';
const {assert,F,min,max,abs,hypot,round,PI,sin,cos,quat,DEG}=require('./mesh.cjs');
function tween(x,y,u,rot){
 let a=1-u,b=u;
 if(rot){
  const dot=x.reduce((s,v,k)=>s+v*y[k],0),theta=Math.acos(min(1,abs(dot)));
  if(theta>.001){a=sin(a*theta)/sin(theta);b=sin(b*theta)/sin(theta)}
  if(dot<0)b=-b
 }
 const v=Array.from(x,(z,k)=>a*z+b*y[k]);
 if(rot){
  const n=hypot(...v);return v.map(q=>q/n)
 }
 return v
}
function sample(entries,t,rot){
 if(t<=entries[0].Frame)return [...entries[0].Vector];
 const j=entries.findIndex(e=>e.Frame>=t);
 if(j<0)return [...entries.at(-1).Vector];
 const l=entries[j-1],r=entries[j];
 return tween([...l.Vector],[...r.Vector],(t-l.Frame)/(r.Frame-l.Frame),rot)
}
function inClip(t,s){return s.Interval[0]<=t&&t<=s.Interval[1]}
function thin(keys,rot,tol){
 // Douglas-Peucker on translations / spherical interpolation on rotations.
 // Fixed endpoints and bounded deviation at *every* original sample.
 if(keys.length<3)return keys;
 const retained=[keys[0]];
 function subdivide(a,b){
  if(b-a<2)return;
  let idx=-1,peak=tol;
  const l=keys[a],r=keys[b];
  for(let k=a+1;k<b;k++){
   const q=keys[k],v=tween([...l.Vector],[...r.Vector],(q.Frame-l.Frame)/(r.Frame-l.Frame),rot);
   const sign=rot&&v.reduce((s,x,j)=>s+x*q.Vector[j],0)<0?-1:1;
   const err=hypot(...v.map((x,j)=>x-sign*q.Vector[j]));
   if(err>peak){peak=err;idx=k}
  }
  if(idx>=0){subdivide(a,idx);retained.push(keys[idx]);subdivide(idx,b)}
 }
 subdivide(0,keys.length-1);retained.push(keys.at(-1));return retained
}
function poseTrack(m,target,plan,offset){
 const [a,b]=target.Interval;
 const clips=[...new Set(plan.map(v=>v[1]))].map(n=>[n,m.Sequences.find(s=>s.Name===n)]);
 const source=new Map(clips);
 for(const [,s]of clips){
  assert(s&&(s.Interval[0]>b||s.Interval[1]<a),'source clip aliases edited sequence')
 }
 for(const node of m.Nodes)for(const label of ['Translation','Rotation','Scaling']){
  const tr=node[label];
  if(!tr?.Keys?.length||tr.GlobalSeqId!=null)continue;
  assert(tr.LineType===1,'only linear / SLERP clips may be rephrased');
  const rot=label==='Rotation';
  const pools=new Map(clips.map(([n,s])=>[n,tr.Keys.filter(v=>inClip(v.Frame,s))]));
  const poses=plan.map(([t,n,u])=>{
   const seq=source.get(n),keys=pools.get(n);
   const p=keys.length?sample(keys,seq.Interval[0]+u*(seq.Interval[1]-seq.Interval[0]),rot):
     (rot?[0,0,0,1]:label==='Scaling'?[1,1,1]:[0,0,0]);
   return {Frame:a+round(t*(b-a)),Vector:F(offset(node,label,t,p))};
  });
  tr.Keys=[...tr.Keys.filter(k=>!inClip(k.Frame,target)),...thin(poses,rot,rot?.00032:.007)].sort((x,y)=>x.Frame-y.Frame);
 }
 target.NonLooping=true
}
function lamp(m){
 // The inherited Spell 1 begins 148 units *above* the stand pose. Replace its
 // jump-cut with a raised sleeve -> brush stroke -> follow through -> settle.
 // Q and R retain their own attack/slam. The opening flick now peaks at .22s.
 const a="Attack 1",b="Spell 3",s="Stand";
 const plan=[
  [0,s,0],[.023,b,.008],[.054,b,.021],[.086,b,.052],
  [.116,b,.104],[.144,b,.147],[.195,b,.222],[.25,b,.284],[.343,b,.417],
  [.42,b,.484],[.524,b,.632],[.61,b,.755],[.70,b,.844],[.79,b,.941],
  [.89,b,.994],[1,s,1]
 ];
 const sway=(n,label,t,q)=>{
  if(label==='Translation'&&(n.ObjectId===70||n.ObjectId===73)){
   const z=sin(t*PI)**2;
   q[2]+=z*(6+4*sin(2*PI*t-.64));q[0]-=z*3.8
  }
  return q
 };
 poseTrack(m,m.Sequences.find(v=>v.Name==='Spell 1'),plan,sway);
 poseTrack(m,m.Sequences.find(v=>v.Name==='Spell 2'),[
  [0,s,0],[.078,a,.061],[.18,a,.14],[.24,a,.168],[.33,a,.224],[.43,a,.298],
  [.495,a,.4],[.56,a,.53],[.68,a,.678],[.82,a,.812],[.95,a,.951],[1,s,1]
 ],sway)
}
module.exports={tween,sample,thin,poseTrack,lamp};

// Bake a limited world-oriented grip into local rotations. Spell and attack
// keep their authored fingertip path, while a newly added long prop cannot
// turn inward into the face when an old fist rotates by half a turn.
function product([x,y,z,w],[a,b,c,d]){
 return [w*a+x*d+y*c-z*b,w*b-x*c+y*d+z*a,w*c+x*b-y*a+z*d,w*d-x*a-y*b-z*c]
}
function direction(r,id,pose,accept=c=>c.spell||c.atk){
 const m=r.m,node=m.Nodes[id],track=node.Rotation;
 const parents=[];
 for(let i=node.Parent;i!=null;i=m.Nodes[i].Parent)parents.unshift(m.Nodes[i]);
 for(const c of r.intervals.filter(accept)){
  const rotations=parents.map(n=>n.Rotation?.Keys.filter(k=>k.Frame>=c.a&&k.Frame<=c.b)).filter(k=>k?.length);
  const all=new Set([c.a,c.b]);
  for(let t=c.a;t<c.b;t+=33)all.add(t);
  for(const ks of rotations)for(const key of ks)all.add(key.Frame);
  const keys=[...all].sort((a,b)=>a-b).map(t=>{
   const [x,y,z,w]=rotations.reduce((q,ks)=>product(q,sample(ks,t,true)),[0,0,0,1]);
   const q=quat(...pose(c,(t-c.a)/c.d,t-c.a));
   return {Frame:t,Vector:F(product([-x,-y,-z,w],q))}
  });
  track.Keys=[...track.Keys.filter(k=>k.Frame<c.a||k.Frame>c.b),...thin(keys,true,.003)].sort((x,y)=>x.Frame-y.Frame)
 }
}
module.exports.direction=direction;
