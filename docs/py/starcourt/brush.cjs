/** Original mask library for MDX800, generated directly as paletted BLP1.
 * Use luminance and unassociated alpha as two independent channels. All animated
 * cells incl. cropped decay frames have a transparent gutter even at mip 2.
 */
'use strict';
const {writeFile,path,source,TAU,sin,cos,sqrt,floor,round,max,min,abs,exp,hypot,atan2,S,bell,mix,sat}=require('./mesh.cjs');
const clip=x=>max(0,min(1,x)), sq=x=>x*x;
const prefix='common\\textures\\Brush';
function rng(x,y,z){
 let n=(Math.imul(x,1597334677)^Math.imul(y,3812015801)^Math.imul(z,1013904223))>>>0;
 n=Math.imul(n^(n>>>16),0x7feb352d);n=Math.imul(n^(n>>>15),0x846ca68b);
 return ((n^(n>>>16))>>>0)/4294967295
}
function rand(seed){
 let v=0;
 return ()=>rng(++v,seed,8638)
}
function cloud(x,y,z=0){
 const i=floor(x),j=floor(y),d=x-i,e=y-j;
 const u=d*d*d*(d*(d*6-15)+10),v=e*e*e*(e*(e*6-15)+10);
 return mix(mix(rng(i,j,z),rng(i+1,j,z),u),mix(rng(i,j+1,z),rng(i+1,j+1,z),u),v)*2-1
}
function rough(x,y,seed=0,steps=5){
 let f=0,v=.55;
 for(let i=0;i<steps;i++){
  f+=v*cloud(x,y,seed+i);
  [x,y]=[1.616*x+1.221*y+17.18,-1.222*x+1.611*y-.631];
  v*=.52
 }
 return f
}
function make(w,h){
 const a=new Float32Array(w*h),l=new Float32Array(w*h);
 function sample(fn){
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
   const k=j*w+i,v=fn((i+.5)/w,(j+.5)/h,i,j);
   if(v){l[k]=sat(v[0]);a[k]=sat(v[1])}
  }
 }
 // Explicitly integrate the halo separately from the high-frequency veins.
 function stroke(x,y,u,v,r,intensity=1,light=1,halo=0){
  const dx=u-x,dy=v-y,L=dx*dx+dy*dy||.00001;
  const margin=max(1.5,(halo?4:1.45)*r+.5);
  const x0=max(0,floor(min(x,u)-margin)),x1=min(w-1,Math.ceil(max(x,u)+margin));
  const y0=max(0,floor(min(y,v)-margin)),y1=min(h-1,Math.ceil(max(y,v)+margin));
  for(let j=y0;j<=y1;j++)for(let i=x0;i<=x1;i++){
   const t=clip(((i-x)*dx+(j-y)*dy)/L),d=hypot(i-x-t*dx,j-y-t*dy),k=j*w+i;
   let p=intensity*clip(r+.52-d),m=halo*exp(-sq(d/(2.34*r+.13)));
   a[k]=max(a[k],max(m,p));
   l[k]=max(l[k],light*max(.13,1-d/(r*4+.024)))
  }
 }
 return {w,h,a,l,stroke,sample}
}
function palette(colors){
 const pixels=colors.map(s=>Array.from(Buffer.from(s,'hex')));
 return Array.from({length:256},(_,k)=>{
  const u=k*(pixels.length-1)/255,i=min(pixels.length-2,floor(u));
  return pixels[i].map((x,j)=>round(mix(x,pixels[i+1][j],u-i)))
 })
}
function bake(out,name,p,swatches){
 let {w,h,a,l}=p;
 const pal=palette(swatches||['080717','203f68','5792b7','bae7f7','ffffff']),hdr=Buffer.alloc(1180);
 hdr.write('BLP1');[1,8,w,h,5,1].forEach((v,j)=>hdr.writeUInt32LE(v,4+4*j));
 pal.forEach((p,i)=>{for(let j=0;j<3;j++)hdr[156+i*4+2-j]=p[j]});
 let offset=hdr.length,parts=[hdr];
 for(let level=0;level<16;level++){
  const wh=w*h,bytes=Buffer.alloc(2*wh);
  for(let k=0;k<wh;k++){
   bytes[k]=round(255*clip(l[k]));bytes[wh+k]=round(255*clip(a[k]))
  }
  hdr.writeUInt32LE(offset,28+4*level);hdr.writeUInt32LE(wh*2,92+4*level);
  parts.push(bytes);offset+=bytes.length;
  if(w===1&&h===1)break;
  const W=max(1,w>>1),H=max(1,h>>1),A=new Float32Array(W*H),L=new Float32Array(W*H);
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){
   let value=0,n=0,base=0;
   for(let v=0;v<2;v++)for(let u=0;u<2;u++){
    const k=min(w-1,x*2+u)+w*min(h-1,y*2+v);
    n+=a[k];value+=l[k]*a[k];base+=l[k]
   }
   A[y*W+x]=n*.25;L[y*W+x]=n>1e-6?value/n:base*.25
  }
  w=W;h=H;a=A;l=L
 }
 writeFile(path.join(out,name.endsWith('.blp')?name:'common/textures/Brush'+name+'.blp'),Buffer.concat(parts))
}
function cells(cols,rows,w,h,draw){
 const p=make(cols*w,rows*h);
 for(let i=0;i<cols*rows;i++){
  const dx=i%cols*w,dy=floor(i/cols)*h,brush=make(w,h);
  draw(brush,i,i/(cols*rows-1));
  for(let v=0;v<h;v++)for(let u=0;u<w;u++){
   const a=(v+dy)*p.w+u+dx,b=v*w+u;
   p.a[a]=brush.a[b]*S(min(u,v,w-u-1,h-v-1),2,min(w,h)*.085);
   p.l[a]=brush.l[b]
  }
 }
 return p
}
function smoke(out){
 const p=cells(4,4,128,128,({sample},index,t)=>{
  // Advect three curls outward; the small filaments follow the phase of
  // the larger billows. Alpha erosion opens negative space late in life.
  sample((u,v)=>{
   const x=(2*u-1)/(.66+.45*t),y=(2*v-1+.14*t)/(.82+.28*t),a=atan2(y,x);
   const r=hypot(x,y),ang=a+.68*t-.43*r+.35*sin(2.05*r);
   let q=2.73*r*cos(ang),h=2.73*r*sin(ang);
   const n=rough(q+.45,h+.94*t,4791,5),m=rough(q+34-1.13*t,h,2913,5);
   const f=rough(q*2.95+2.26*m,h*2.95+1.97*n+1.9*t,412,5);
   const d=r+.31*n+.12*f+.048*cos(9*a-r*7+t*4)-.68+.25*t*t;
   const curl=rough(q*4.76+m*2.84-t,h*4.67+n*2.42,702,4);
   const line=bell(d-.083*curl,0,.041);
   const band=.68+.21*S(f+.49*m,-.28,.1)+.08*S(curl,-.11,.22);
   const v0=(1-S(d,-.21,.14))*band+.31*bell(d,0,.21);
   const mask=v0*(1-S(t,.51,1)*S(-f-.26*n,-.26,.11))*(1-S(r,.64,1.03));
   const light=.42-.25*y+.31*f+.09*curl+.17*S(f,.03,.19)+.27*line-.25*r+.28*bell(d,-.05,.09);
   return [light,mask*(1-.36*t)]
  })
 });
 bake(out,'Vapour',p,['131325','33425b','788397','c4d2e1','fffef3'])
}

function fork(p,x,y,a,len,width,n,random,options={}){
 const {swerve=.29,twist=0,dye=.95,alpha=1,flare=.35,branch=0,base=0}=options;
 let dir=a;
 for(let j=0;j<n;j++){
  const t=(j+.5)/n;
  const angle=a+twist*(t-.5)+swerve*(2*random()-1)+.58*(dir-a);
  const d=len/n*(.36+random()*1.27),u=x+d*cos(angle),v=y+d*sin(angle);
  const w=width*(.14+(1-t)**.68)*(.65+.69*random())*min(1,.03+(1-t)*5);
  p.stroke(x,y,u,v,max(.11,w),alpha*min(1,6*(1-t)),dye,flare*min(1,(1-t)*4));
  if(branch && random()<.28 && j<n-3){
    fork(p,x,y,angle+(random()>.5?1:-1)*(.25+random()*.73),
       len*(.16+.25*random())*(1-.7*t),max(.18,w*.51),max(4,floor(.43*n)),random,
       {swerve:swerve*1.48,twist:-twist*.37,alpha:.76*alpha,dye,flare:.74*flare,branch:branch-1})
  }
  dir=a+(random()-.5)*swerve*.71;
  x=u;y=v
 }
}
function plasma(out){
 const p=cells(4,4,128,128,(cell,i,t)=>{
  const random=rand(901+i);
  // Each spark opens from a hot point; a second tip branches at a different rate.
  let hue=.41+t*.25;
  fork(cell,58,112,-1.52+.16*sin(7*t),107,2.4-1.38*t,17,random,
       {swerve:.71,alpha:1,flare:.51,twist:.75*cos(t*4),branch:1});
  fork(cell,62,107,-1.42+.26*sin(9*t),70,1.2,11,random,{swerve:.79,flare:.43,dye:.71});
  for(let k=0;k<13;k++){
   const x=64+78*(random()-.5),y=26+random()*79;
   cell.stroke(x,y,x+3*(random()-.5),y-random()*5,random()*.76+.14,.91,.96,.26)
  }
 });
 bake(out,'Arc',p,['04379b','166de2','75dfff','deffff','fffefa'])
}
function fracture(out){
 const p=make(512,512),randA=rand(61274);
 p.sample((x,y)=>{
  const u=x*2-1,v=y*2-1,r=hypot(u,v);
  const j=rough(u*5,v*5,4014,6)+.29*rough(38*u,38*v,42,3);
  const q=.41+.32*j;
  return [q,.8*sat((.78-r+.19*j)*1.94)*S(j,-.58,-.013)]
 });
 for(let i=0;i<27;i++){
  const a=(i+.48*randA())*TAU/27;
  fork(p,256+13*cos(a),256+13*sin(a),a,116+134*randA(),1.6+3.86*randA(),27,randA,
       {swerve:.79,dye:.05+randA()*.15,branch:2,flare:.24,twist:.26});
  if(i%3===0)fork(p,256,256,a,136+35*randA(),1+1.78*randA(),15,randA,
       {swerve:.44,dye:.86,branch:1,flare:.49,alpha:.93})
 }
 for(let k=0;k<512*512;k++){
  const r=hypot(k%512-255,floor(k/512)-255)/245;
  p.a[k]*=1-S(r,.61,.99)
 }
 bake(out,'Scorch',p,['050615','101333','172a46','4099e1','c8f3ff'])
}

function crown(out){
 const p=make(512,256);
 p.sample((u,v)=>{
  const a=TAU*u,s=sin(a),c=cos(a);
  const n=rough(3*c+.54*v,3*s-1.64*v,39,6);
  const q=rough(c*16+n*.77,s*16+n*1.18-2.13*v,7381,5);
  const f=rough(c*38+n*2.07+q*.61,s*38+n*1.1-5.1*v,901,4);
  const position=v-.59+.13*n+.08*q;
  const top=bell(position+.029*f,0,.028+.023*abs(q));
  const wind=bell(position+.137*n,0,.16)*(1-S(v,.70,.89));
  const spark=(.22+.82*max(0,q+.31*f))*S(v,.08,.26)*(1-S(v,.49+.16*n,.8+.18*q));
  return [sat(.54+.38*top+.23*q+.12*f-.11*n),(.73*top+.53*wind+.59*spark)*S(v,.015,.14)*(1-S(v,.73,.963))]
 });
 bake(out,'Foam',p,['1e3763','5b89b7','90cdee','e2faff','ffffff'])
}
// A true penumbra. Radial filaments, a short vertical ghost and a narrow
// overexposed heart live on one texture; all four edges stay completely dark.
function flare(out){
 const p=make(512,512),random=rand(77294);
 p.sample((u,v)=>{
  const x=2*u-1,y=2*v-1,a=atan2(y,x),r=hypot(x,y);
  const n=rough(4*x,4*y,92,5),s=rough(11*x,11*y,32,5);
  const roll=1-S(r,.58,.96);
  const haze=(.25*exp(-sq(r/.51))+.73*exp(-sq(r/.183)))*(1+.22*n+.31*s);
  const ghost=bell(y,0,.008)*bell(x,0,.52)+.23*bell(x,0,.026)*bell(y,0,.59);
  const ray=(max(0,sin(29*a+1.7*n))**10 + .63*max(0,sin(88*a+r*2))**19)*exp(-3.7*r);
  return [1-.78*sat(r*2.8)+.14*s+.27*ghost,(haze+ghost+ray)*roll]
 });
 for(let j=0;j<82;j++){
  const a=random()*TAU,r=3+random()*25,h=43+147*random()**2;
  p.stroke(256+(r+1)*cos(a),256+r*sin(a),256+h*cos(a),256+h*sin(a),.27+random()*.48,.71*random(),.86)
 }
 bake(out,'Aster',p,['054893','248fd4','66e5ff','e2f9ff','fffbec'])
}
// Fine downward brush. The split leading edge tapers individually and the
// return edge breaks into threads; the last percentile has no alpha at all.
function blade(out){
 const p=make(256,512);
 const t=rand(2187),nibs=Array.from({length:32},(_,k)=>({
  x:(t()-.5)*1.26,y:.12+.59*t(),hw:.003+t()*.019,hh:.048+.276*t(),c:t()*.16-1.2,light:t()*.35+.65
 }));
 p.sample((u,v)=>{
  const y=v,x=u*2-1;
  const n=rough(x*3.9,y*1.7,91,4),m=rough(x*15.61,y*4.31,320,3);
  const a=x+.055*n+.017*m+.061*sin(y*5+.79);
  const w=sin(y*Math.PI)**.67;
  const core=bell(a,0,.017+.086*w);
  let c=.91*core+.26*bell(a,0,.24*w+.01)+.11*bell(x,0,.54);
  let hi=0;
  for(const b of nibs){
   const d=(v-b.y)/b.hh;
   if(abs(d)>=1)continue;
   const h=b.x*(1+b.c*y*.65);
   const s=bell(a,h,b.hw*sqrt(1.001-d*d));
   c+=s*(1-d*d)**.6*.76;hi=max(hi,s*b.light)
  }
  const details=bell(a,.27+.028*sin(11*y),.007)+.83*bell(a,-.29+.035*sin(8*y),.012);
  const fade=S(v,.008,.131)*(1-S(v,.73,.992))*(1-S(abs(x),.72,.95));
  return [.24+.64*core+.11*n+.15*m+hi*.55+details*.47,(c+.59*details)*fade*(.91+.21*n+.31*m)]
 });
 bake(out,'Nib',p,['2771ac','4eb8ed','96dfff','e3faff','ffffff'])
}
function draw(out=source){
 smoke(out);plasma(out);fracture(out);crown(out);flare(out);blade(out)
}
module.exports={make,bake,rough,rand,fork,cells,draw};
if(require.main===module)draw(process.argv[2]||source);
