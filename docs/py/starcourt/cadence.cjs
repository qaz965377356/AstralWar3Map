'use strict';
// Time-domain editing of short, non-looping effects. Input and output in
// local milliseconds. Only the indicated part of every track is resampled.
const {assert,anim,sat}=require('./mesh.cjs');
function curve(points) {
 // Monotone cubic Hermite interpolation. Set slope to zero on sign changes.
 const x=points.map(p=>p[0]), y=points.map(p=>p[1]);
 const h=x.slice(1).map((v,i)=>v-x[i]),d=h.map((l,i)=>(y[i+1]-y[i])/l);
 const m=x.map((v,i)=>{
   if(i===0) return d[0]; if(i===x.length-1)return d[i-1];
   if(d[i-1]*d[i]<=0)return 0;
   let a=2*h[i]+h[i-1],b=h[i]+2*h[i-1];
   return (a+b)/(a/d[i-1]+b/d[i])
 });
 return t=>{
   if(t<=x[0])return y[0]; if(t>=x.at(-1))return y.at(-1);
   let i=x.findIndex(q=>q>t)-1,u=(t-x[i])/h[i];
   return y[i]*(1-u)*(1-u)*(1+2*u)+y[i+1]*u*u*(3-2*u)+h[i]*u*(1-u)*((1-u)*m[i]-u*m[i+1])
 }
}
function sample(cur,t,rot=false){
 const keys=cur.Keys;
 let index=keys.findIndex(k=>k.Frame>=t);
 if(index<=0)return Array.from(keys[index<0?keys.length-1:0].Vector);
 let a=keys[index-1], b=keys[index],u=(t-a.Frame)/(b.Frame-a.Frame),neg=rot&&a.Vector.reduce((v,f,i)=>v+f*b.Vector[i],0)<0;
 let v=Array.from(a.Vector,(v,i)=>v*(1-u)+(neg?-1:1)*b.Vector[i]*u);
 if(rot){let n=Math.hypot(...v);v=v.map(q=>q/n)}return v
}
function redo(c,pairs,step,fn){
 const a=pairs[0][0],b=pairs.at(-1)[0],ts=new Set(pairs.map(p=>p[0]));
 for(let k=a;k<b;k+=step)ts.add(k);
 const src=c.Keys.map(k=>k.Frame);for(let t of src)ts.add(t);
 return anim([...ts].map(t=>[t,t>=a&&t<=b?fn(t):sample(c,t)]),c.LineType)
}
function move(b,map,step=12){
 const f=curve(map);
 for(let k of ['Scaling','Translation','Rotation']){
   const c=b[k];if(!c?.Keys)continue;assert(c.LineType===1&&c.GlobalSeqId==null);
   b[k]=redo(c,map,step,t=>sample(c,Math.max(0,f(t)),k==='Rotation'))
 }
}
function scaleAlong(b,map){let c=b.Scaling, f=curve(map);b.Scaling=redo(c,map,11,t=>sample(c,t).map((v,i)=>v*(i<2?f(t):1)))}
function fade(m,ids,map,absolute=false){
 const f=curve(map);
 for(const id of ids){
   let g=m.GeosetAnims.find(z=>z.GeosetId===id),c=g.Alpha;assert(c.LineType===1&&c.GlobalSeqId==null);
   g.Alpha=redo(c,map,10,t=>sat((absolute?1:sample(c,t)[0])*f(t)))
 }
}

module.exports={curve,move,scaleAlong,fade,sample};
