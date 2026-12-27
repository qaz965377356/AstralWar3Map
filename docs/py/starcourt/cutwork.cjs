'use strict';
// A folded brush stroke in model space, with an opaque-looking spine, an
// interrupted light-catching bevel and a hairline separated from the edge.
// Nothing here is camera-facing. No particle emitters or new texture files.
const K=require('./mesh.cjs');
const {Mesh,PI,TAU,add,sub,mul,cross,unit,dot,hypot,sat,mix,cos,sin,smooth,fade,bell,S,
       polar,max,min,round,abs,assert,mats:C,X,Y,Z,O}=K;
const span=u=>Math.pow(max(.00005,sin(PI*sat(u))),.72);
const out=t=>1-(1-sat(t))**3;
const progress=(t,a,b)=>sat((t-a)/max(.001,b-a));
const tip=u=>span(u)*(.8+.63*u);
function side(a,r,x=0){return [x,r*cos(a),r*sin(a)]}
class Stroke {
 constructor(r,p){
  this.r=r;this.p=p;this.d=r.duration;
  this.dark=new Mesh();this.color=new Mesh();this.wire=new Mesh();
 }
 bone(label,pivot,action,parent=null){return this.r.bone(label,parent,pivot,action)}
 fold(id,path,width,axis=Z,opts={}){
  const {p,dark,color,wire}=this;
  const {shade=p.shade,bright=p.mid,lip=p.edge,reverse=1,n=20,depth=.49,glow=.13}=opts;
  const ink=opts.ink??p.dark;
  let previous=null;
  for(let k=0;k<=n;k++){
   const u=k/n,w=max(.045,width(u)),point=path(u);
   const v=unit(sub(path(sat(u+.001)),path(sat(u-.001))));
   let side=cross(v,typeof axis==='function'?axis(u):axis);
   if(hypot(...side)<.001)side=cross(v,abs(v[2])<.85?Z:Y);
   if(previous&&dot(previous,side)<0)side=mul(side,-1);
   previous=side;
   const a=mul(unit(side),w*reverse),b=mul(unit(cross(side,v)),w*depth);
   const pos=(x,h)=>add(point,add(mul(a,x),mul(b,h)));
   const gleam=.76+.21*sin(PI*u),jitter=.13*sin(17*u+.9)+.055*sin(38*u);
   const joint=typeof id==='function'?id(u):id;
   let i=dark.size;
   // Do not close the outline on the thinnest edge. Let the base show there.
   dark.color(pos(-1.05-jitter,-.29),joint,ink,.22);
   dark.color(pos(.73,-.24),joint,ink,.77);
   if(k)dark.link(i-2,i);
   i=color.size;
   color.color(pos(-.77,-.11),joint,shade,.29);
   color.color(pos(-.05+jitter,.66),joint,shade,.76);
   color.color(pos(-.05+jitter,.66),joint,bright,.57);
   color.color(pos(.58+jitter*.45,.43),joint,bright,gleam);
   color.color(pos(.58+jitter*.45,.43),joint,lip,.56);
   color.color(pos(.85,.16),joint,lip,.97);
   if(k)for(let j=0;j<3;j++)color.link(i-6+2*j,i+2*j);
  }
  if(glow>0)wire.band(id,path,u=>width(u)*glow+.26,axis,'line',n);
 }
 slash(id,a,len,height,half,options={}){
  const twist=options.bend??.22,reach=options.reach??0,z=options.z??3,hook=options.hook??0;
  const path=u=>polar(a+twist*(1-u)**1.6+hook*sin(PI*u),
       reach+len*(.05+.95*u),z+height*(.72*u+.28*sin(PI*u*.9)));
  this.fold(id,path,u=>half*tip(u),polar(a+PI*.5,.44,1),options);
  this.wire.band(id,u=>add(path(.13+.83*u),polar(a-PI*.5,half*(.74+.26*u),2)),
                  u=>.15+half*.081*span(u),Z,'line',14)
 }
 submit(tone,edge=tone,opts={}){
  const {r,p,dark,color,wire}=this;
  const step=opts.step||24,occ=opts.under??.9,fill=opts.color??.94,glow=opts.glow??.9;
  const options={step,times:opts.keys||[],shade:145};
  if(dark.size)r.veil(dark,t=>sat(tone(t)*occ),{...options,priority:-1});
  if(color.size)r.veil(color,t=>sat(tone(t)*fill),{...options,priority:0});
  if(wire.size)r.glow(wire,opts.tint||p.light,t=>sat(edge(t)*glow),{...options,priority:3});
 }
}
function pulse(d,wait,attack,rest,release){
 return t=>fade(t,wait,wait+attack,min(d-4,rest),min(d-1,release))
}
module.exports={...K,Stroke,progress,tip,span,out,side,pulse};
