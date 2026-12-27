/** Original optical masks for pre-existing Warcraft UV sets.
 * Dimensions and sheet cell order match the relevant meshes / emitter tracks.
 * No images are read back, filtered or compounded. See --out and --manifest.
 */
'use strict';
const {fs,path,source,assert,PI,TAU,min,max,sin,cos,hypot,sqrt,exp,abs,atan2,floor,round,
 S,sat,bell,mix,writeFile}=require('./mesh.cjs');
const {rough,make,bake,cells,rand,fork}=require('./brush.cjs');
const ramp={
 silver:['6873a3','8995b7','cedfee','eff8ff','ffffff'],
 snow:['0e2e89','195ab1','4eb8eb','b3f8ff','ffffff'],
 sun:['521527','dd5921','ffad47','ffe78e','fffdea'],
 ember:['250928','ae201c','f77418','ffd044','fff7de'],
 jade:['053e51','0d7779','55d8c2','c2fff8','ffffff'],
 ink:['040310','0f0d20','251c31','272945','565b86'],
 haze:['48455d','77778b','a9a5b4','ced3e4','fffef6'],
 iridescent:['1f1147','702fa5','aa6eef','dfcaff','fbffff'],
 red:['27051c','681026','b2133d','ff6458','ffeabc'],
 petal:['352064','df4776','ff697d','ffce98','fff7e9'],
 neutral:['a8b0ca','dedfe5','fbffff','ffffff','ffffff']
};
function seedOf(name){
 let a=78;for(let j=0;j<name.length;j++)a=(Math.imul(a,161521)+name.charCodeAt(j))>>>0;return a%60009
}
function map(w,h,fn){
 const p=make(w,h);p.sample(fn);return p
}
function radial(n,fn){
 return map(n,n,(u,v)=>{
  const x=u*2-1,y=v*2-1,r=hypot(x,y),a=atan2(y,x);
  if(r>=1)return [0,0];
  const [l,b]=fn(x,y,r,a);
  return [l,b*(1-S(r,.79,.998))]
 })
}
function prism(seed,style){
 const halo=style==='halo',n=halo?128:256,R=rand(seed);
 const angle=style==='star'?.16*R():style==='shard'?PI*.21:0;
 const k=cos(angle),m=sin(angle);
 const p=radial(n,(x,y,r,a)=>{
  const h=k*x+m*y,v=k*y-m*x;
  const mist=bell(r,0,halo?.36:.29)+.31*bell(r,0,.63);
  const facet=bell(h,0,.035)*bell(v,0,.5)+bell(v,0,.036)*bell(h,0,.61);
  const c=bell(r,0,.118),inner=max(0,.9-r*4.8);
  const rays=abs(sin(2*(a-angle)))**29*exp(-6.3*r);
  const cloud=rough(8*h+1.91*v,7*v,seed,3)*.07;
  const d=(.41+.36*c+.22*facet+.16*inner+.1*rays+cloud);
  if(halo)return [1-.42*r+cloud,.74*mist+.24*c+.22*rays];
  return [d,(.31+cloud)*mist+.79*facet+.8*c+.28*rays+.12*bell(r,.35,.018)*S(sin(a*5),-.15,.78)]
 });
 if(!halo)for(let j=0;j<22;j++){
  const a=R()*TAU,d=n*(.083+.23*R()),u=cos(a),v=sin(a);
  p.stroke(n*.5+u*n*.03,n*.5+v*n*.03,n*.5+u*d,n*.5+v*d,.19+.29*R(),R()*.58,.83,.02)
 }
 return p
}
function thread(seed,kind){
 // Seamless along U. Different silhouettes for a slash, a trail, a scrolling
 // beam and a soft cone. Critical center remains legible over dark flagstones.
 const R=rand(seed),phase=R()*TAU,blade=kind==='edge'||kind==='sheet',trailing=kind==='trail';
 const brush=kind==='wash',fleck=kind==='edge';
 const accents=Array.from({length:17},(_,i)=>{
  const side=i%2?-1:1;
  return {y:side*(.11+.48*R()),x:R(),w:.004+R()*.026,f:R()*.6+.37,
          len:.033+R()*.27,h:.03+.091*R(),a:R()*TAU}
 });
 return map(512,128,(u,v)=>{
  const y=v*2-1,t=TAU*u,p=cos(t),q=sin(t);
  const n=rough(2.16*p+.81*y,2.11*q+4*y,seed,4);
  const noise=rough(4.45*p+8.37*y+.91*n,5.2*q+13*y+.64*n,seed+13,4);
  const displacement=trailing?.018:brush?.226:blade?.089:.041;
  const bend=displacement*(n+sin(t*2+phase)+.42*cos(3*t-.25*phase)+.34*noise);
  const k=y-bend;
  const edge=1-S(abs(y),.75,.997);
  const width=brush?.27:trailing?.142:blade?.119:.156;
  const core=bell(k,0,width*(1+.16*n)+.007);
  const first=bell(k,0,.38),second=bell(k,.035,.72);
  const ridge=.68*bell(k,.13+.05*n,.022)+.44*bell(k,-.19-.08*n,.016);
  let l=0;
  for(const z of accents){
   const d=min(abs(z.x-u),1-abs(z.x-u))/z.len;
   if(d>1)continue;
   const h=z.y+z.h*sin(t+z.a)+.034*n;
   l=max(l,bell(k,h,z.w*(1-.84*d))*(1-d*d)*z.f)
  }
  const intensity=brush?.27+.73*sat(.39+noise+n*.77):1;
  const a=(core*(trailing?.93:.64)+.32*first+.079*second+.79*l+ridge*(fleck?.47:.22))*edge*intensity;
  return [.52+.29*core+.21*noise+.37*l+.12*n+ridge*.22,a]
 })
}
function foam(seed,soft){
 const p=radial(256,(x,y,r,a)=>{
  const n=rough(x*6.7,y*6.7,seed),k=rough(x*21+.97*n,y*21,seed+87);
  const d=r-.687+(soft?.035:.014)*n;
  const br=bell(d,0,.011+.003*n),inner=bell(d,-.048,.084);
  const edge=bell(d,.043+.012*k,.018);
  const flicker=.72+.16*sin(17*a+n*4.4)+.38*k;
  const lines=bell(r,.427+sin(7*a)*.031,.067)*max(0,n+.48*k);
  return [.68+br*.26+.19*k,.82*br+.47*inner*flicker+.49*edge*max(0,n+.49)+.26*lines]
 });
 return p
}

function film(seed,style){
 const smoke=style==='cloud'||style==='mist',burn=style==='burn';
 return cells(4,4,128,128,(cell,index,t)=>{
  cell.sample((u,v)=>{
   const x=(2*u-1)/(.57+.51*t),y=(2*v-1+.081*t)/(.72+.34*t);
   const r=hypot(x,y),a=atan2(y,x)+.72*t-.28*r+.18*sin(.2*seed);
   if(r>1.4)return [0,0];
   const nx=2.3*r*cos(a),ny=2.3*r*sin(a);
   const n=rough(nx+.46*t,ny+.22*t,seed,5),m=rough(nx-3.14+.23*n,ny+.76*t,seed+23,4);
   const k=rough(nx*2.74+1.74*m+.42*t,ny*2.74+n*1.76,seed+41,4);
   const f=rough(nx*7.14+1.6*k,ny*7.38-1.54*n,seed+3,3);
   const d=r-.659+.27*n+.18*m+.116*k+.032*f+.36*t**2;
   const rim=bell(d-.08*f,-.068,.034+.017*t);
   const alpha=(1-S(d,-.24,.13))*(1-S(r,.72,1.084))*(1-S(t,.52,.99)*S(-k-m*.61,-.36,.19));
   if(smoke){
    const light=.46-.21*y+.29*k-.21*m+.18*f+.17*S(f,-.22,.09)+.29*rim-.19*r;
    const edge=style==='mist'?.84+.16*k:.59+.41*sat(.6+k+f*.19);
    return [light,alpha*(.96-.37*t)*edge]
   }
   const intensity=.43+.38*S(n+k,-.2,.5)+.24*f+.36*rim;
   const fire=.76+.29*sat(.8+f+k*.77);
   return [sat(intensity-.31*t),alpha*fire*(1-.29*t)+.18*max(0,k)*bell(d,0,.21)]
  })
 })
}
function fracture(seed,hot){
 const R=rand(seed),n=256;
 const p=radial(n,(x,y,r,a)=>{
  const g=rough(5*x,5*y,seed),q=rough(18*x+n*0.04,18*y+g,seed+7);
  return [.18+.32*q+.24*g,S(g+.53*q,-.62,.36)*(1-S(r+.18*g,.35,.92))*.74]
 });
 for(let i=0;i<21;i++){
  const a=TAU*(i+.41*R())/21;
  fork(p,128,128,a,41+86*R(),.71+1.34*R(),21,R,
       {swerve:.72,branch:2,twist:(R()-.5)*1.2,dye:hot?.81:.08,alpha:.7+.23*R(),flare:.17})
 }
 for(let j=0;j<n*n;j++)p.a[j]*=1-S(hypot(j%n-128,floor(j/n)-128),87,124);
 return p
}
function scythe(seed){
 const R=rand(seed),o=R();
 return radial(256,(x,y,r,a)=>{
  const s=cos(a+.21),w=.024+.048*sat(.5-.41*s),v=r-.601+.18*s;
  const drift=rough(3*x,3*y,seed,3)*.031;
  const gap=S(.79-s,.0,.45),edge=bell(v,drift,w);
  const trailing=bell(v,.12+.04*sin(3*a+o),.012)+bell(v,-.07+drift,.009);
  const cut=bell(v,.03,.126)*(1+.52*rough(x*21,y*21,seed,3));
  return [.72+.23*edge+.12*cut,(.91*edge+.36*trailing+.28*cut)*gap]
 })
}
function orbit(seed){
 const bands=(a,f,w)=>S(cos(a*f),-w,.03);
 return radial(256,(x,y,r,a)=>{
  const t=abs((a/TAU*6+9.5)%1-.5)*TAU/6;
  const rail=bell(r,.741,.012)+bell(r,.708,.006)*bands(a,12,.21);
  const needles=bell(r,.632,.045)*S(cos(a*72),.85,1)*bands(a,6,.21);
  const medallion=bell(abs(.66-r)+.68*t,.077,.011)*S(r,.44,.57);
  const petal=bell(r*cos(t),.546,.009)+bell(r,.427+.13*cos(6*a),.012);
  return [.81+.17*rail,.8*rail+.78*medallion+.57*needles+.58*petal+.24*bell(r,.47,.128)]
 })
}

function stream(seed,style){
 const R=rand(seed);
 // CrownAurora travels by one full revolution. Its central V-coordinate
 // is sampled by area lighting on secondary skills too.
 const pulse=style==='plasma';
 return map(256,256,(u,v)=>{
  const y=2*v-1,a=TAU*u;
  const p=cos(a),q=sin(a);
  const n=rough(2*p+y*.82,2*q+y*.24,seed,4),f=rough(p*6.5+y*11,q*6+y*9+n*.54,seed,4);
  const channel=y+.027*n;
  if(style==='tube')return [.47+.37*n+.23*f+.28*bell(y,.4*n,.11),.51+.44*f+.27*n];
  const ridge=bell(channel,.176+.017*n,.009)+.58*bell(channel,-.21-.06*n,.018);
  if(pulse)return [.91+.12*n+.13*f,
   (.63+.29*n+.16*f+.12*cos(3*a+sin(a)*7-8*y))*exp(-6*channel**2)+.13*ridge];
  const seam=.93*bell(y,0,.156)+.24*bell(y,0,.324);
  return [sat(.71+.39*seam+.16*f),(.97*seam+.036*ridge+.03*n*bell(y,0,.37))*S(u,.008,.135)*(1-S(u,.865,.992))]
 })
}
function wheel(seed,style){
 const randA=rand(seed),hot=style==='fire';
 const p=radial(256,(x,y,r,a)=>{
  const n=rough(x*5,y*5,seed,4),f=rough(x*19+n*.52,y*18+.39*n,seed+7,4);
  const arc=.63+(.021+.12*n)*cos(5*a+2.2*r);
  const wave=a+1.61*r+.03*f;
  const thrust=max(0,cos(wave*45+3.14*n))**6;
  const rim=bell(r,arc,.09+.028*n);
  const fringe=bell(r,arc-.13,.19)*(.27+.72*thrust+.47*f);
  if(hot){
   const spiral=cos(5*a+6*r+.46*n+.37*f);
   const t=S(spiral+.66*f,.3,1.2)+bell(r,0,.29);
   return [sat(.87-.83*r+.18*f),t*(1-S(r,.18,.94))+.47*rim*max(.05,n+f)]
  }
  return [.64+.27*fringe+.09*n,.32*rim+fringe+.2*thrust*bell(r,.51,.25)]
 });
 if(hot)return p;
 for(let j=0;j<51;j++){
  const a=randA()*TAU,h=79+37*randA(),r=46+17*randA();
  p.stroke(128+r*cos(a),128+r*sin(a),128+h*cos(a+.04),128+h*sin(a+.04),.31+randA()*.55,.84,.95,.19)
 }
 return p
}
function cinder(seed){
 return map(512,256,(u,v)=>{
  const a=TAU*u,b=TAU*v,x=cos(a),y=sin(a),s=sin(b),c=cos(b);
  const n=rough(1.94*x+1.22*c,1.99*y+1.34*s,seed,6);
  const k=rough(4.2*x+4*c+1.21*n,4*y+6.66*s+1.36*n,seed+31,5);
  const grain=rough(10*x+18*s+k,11*y+20*c+n,seed+17,4);
  const edge=sin(2*a+5*b+1.54*n+.81*k);
  const roll=bell(edge+.34*k,0,.22);
  return [.53+.26*n+.16*k+.2*grain+.29*roll,
         sat(.28+.28*k+.21*n+.14*grain+.39*roll+.23*S(k+.68*grain,.31,.68))]
 })
}
const paint={
 cinder,
 star:prism, halo:prism, edge:thread, wash:thread, trail:thread, sheet:thread,
 foam:s=>foam(s,true), burn:film, mist:film, cloud:film, fire:wheel, burst:wheel,
 crack:s=>fracture(s,false), split:s=>fracture(s,true), sigil:orbit,
 cut:scythe, tube:stream, plasma:stream, guide:stream
};
function draw(out=source,subset=''){
 const table=require('./surfaces.json'),changed=[];
 for(const [rel,style,ink]of table){
  if(subset&&!rel.includes(subset))continue;
  assert(fs.existsSync(path.join(source,rel)),rel);
  assert(paint[style]&&ramp[ink],style+ink);
  const p=paint[style](seedOf(rel),style);
  bake(out,rel,p,ramp[ink]);
  changed.push(rel)
 }
 return changed
}
module.exports={draw};
if(require.main===module){
 const arg=(key,d=null)=>process.argv.includes(key)?process.argv[process.argv.indexOf(key)+1]:d;
 const out=path.resolve(arg('--out',source)),names=draw(out,arg('--only',''));
 if(arg('--manifest'))writeFile(arg('--manifest'),Buffer.from(JSON.stringify(names,null,2)+'\n'));
 console.log('Finishes:',names.length);
}
