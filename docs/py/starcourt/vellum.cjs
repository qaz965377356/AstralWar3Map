/** Meshes carry the gesture. These accessors supply local detail along the
 * authored path, using straight-alpha BLPs, real end fades and a narrow UV guard.
 */
'use strict';
const K=require('./mesh.cjs');
const {Mesh,PI,TAU,O,X,Y,Z,add,sub,mul,cross,dot,unit,polar,min,max,sin,cos,sat,mix,abs,fade,S,spline,U}=K;
const tex=name=>'common\\textures\\Brush'+name+'.blp';
const v=(f,...a)=>typeof f==='function'?f(...a):f;
class Veil extends Mesh{
 stroke(b,path,width,normal=Z,n=24,start=0,end=1){
  let last;
  for(let j=0;j<=n;j++){
   const t=j/n,a=mix(start,end,t),p=path(a),d=unit(sub(path(min(1,a+.001)),path(max(0,a-.001))));
   let w=cross(d,v(normal,a));
   if(dot(w,w)<.0001)w=cross(d,abs(d[2])<.96?Z:X);
   w=unit(w);
   if(last&&dot(last,w)<0)w=mul(w,-1);
   last=w;
   const index=this.size,id=v(b,a,p);
   for(let s of [-1,1])this.place(add(p,mul(w,s*max(.01,v(width,a)))),id,.5+.493*s,.004+.992*t);
   if(j)this.link(index-2,index)
  }
  return this
 }
 grid(b,F,N=56,H=6){
  const offset=this.size,row=N+1;
  for(let j=0;j<=H;j++)for(let i=0;i<=N;i++){
   const u=i/N,w=j/H,p=F(u,w),k=this.size;
   this.place(p,v(b,u,w,p),.003+.994*u,.003+.994*w);
   if(j&&i)this.quad(k-row-1,k-row,k,k-1)
  }
  return this
 }
 star(b,p,w,h=w,axis=X,up=Y){
  return this.grid(b,(u,q)=>add(add(p,mul(axis,(2*u-1)*w)),mul(up,(2*q-1)*h)),1,1)
 }
 glint(b,p,w){
  this.star(b,p,w,.79*w);
  this.star(b,p,.88*w,.92*w,X,[0,.35,.94]);return this
 }
 light(r,ink,color,alpha,options={}){
  if(this.size)r.layer(this,{tex:tex(ink),color,alpha,priority:3,...options})
 }
 stain(r,ink,color,alpha,options={}){this.light(r,ink,color,alpha,{fm:2,priority:-1,...options})}
}
function wind(mesh,b,radius,depth,height,a=0,sweep=TAU,turn=.29,phase=0,slices=72){
 return mesh.grid(b,(u,t)=>{
  const q=a+sweep*u+turn*t;
  const k=sin(PI*t)**1.45;
  const wave=1+.12*sin(4*q+4*t+phase)+.13*sin(7*q-1.6*t-phase)+.081*cos(11*q+2*t);
  return polar(q,(radius+depth*(2*t-1))*(1+.038*sin(4*q+phase+2*t)),7+height*k*wave)
 },slices,9)
}
function sprites(r,type,at,life,n,point,palette,args={}){
 const e=r.burst(at,n,life,point,palette,args);
 e.TextureID=r.modelTex(tex(type));
 e.FilterMode=args.blend?0:1;
 e.Time=args.mid??.42;
 if(type==='Aster'||type==='Nib'){
  e.Rows=e.Columns=1;e.LifeSpanUVAnim=e.DecayUVAnim=U([0,0,1])
 }else{
  e.Rows=e.Columns=4;e.LifeSpanUVAnim=U([0,6,1]);e.DecayUVAnim=U([7,15,1])
 }
 return e
}
function ease(t){return 1-(1-sat(t))**3}
const flare=(t,d)=>fade(t,0,Math.min(55,d*.2),d*.39,d);
module.exports={Veil,wind,sprites,tex,ease,flare};
