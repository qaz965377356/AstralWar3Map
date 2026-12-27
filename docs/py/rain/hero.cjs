// Runtime export for Tinglan. Keep the vault file immutable. Animated seams,
// ribs and the carp canopy share radial joints on the same palm-space pivot.
'use strict';
const {fs,path,assert,war,bin,writeFile,encode,Mesh,Rig,bounds,anim,quat,mats:C,
       palette,TAU,PI,cos,sin,add,sub,mul,polar,mix,spline,F,U,O,X,Y,Z,round,max,min,abs,geo} =
  require('../starcourt/mesh.cjs');
const [src,stream,dir]=process.argv.slice(2);
const m=war.parseMDX(bin(fs.readFileSync(src))),recipe=JSON.parse(fs.readFileSync(stream,'utf8'));
const portrait=recipe.portrait,clipList=recipe.seqs;
const name=portrait?'Tinglan_Portrait':'Tinglan';
const out=path.join(dir,'rain','models');
const grip=[.08,-43.41,92.28],tip=add(grip,[0,0,81]);
const ext=bounds([-147,-149,-21],[161,149,240]);
m.Sequences=clipList.map(s=>({
  Name:s.name,Interval:U([s.start,s.end]),MoveSpeed:s.name==='Walk'?278:0,NonLooping:!s.loop,Rarity:0,...ext
}));
Object.assign(m.Info,ext,{Name:name,BlendTime:52});
const oldNodes=m.Nodes;
const ids=new Map(),omitted=new Set([...recipe.remove,240,241,242,243,244]);
for(const n of oldNodes){
  if(omitted.has(n.ObjectId))continue;
  ids.set(n.ObjectId,ids.size);
}
const index=id=>{if(id==null)return null;assert(ids.has(id),'missing bone '+id);return ids.get(id)};
m.Nodes=[];m.PivotPoints=[];
for(const n of oldNodes) {
  const i=n.ObjectId;
  if(omitted.has(i))continue;
  n.Parent=index(i===224?99:n.Parent);
  n.ObjectId=index(i);
  if(i===224){n.Name='Tinglan_Grip';n.PivotPoint=F(grip)}
  if(i===225)n.Name='Tinglan_Master';
  if(i===251)n.PivotPoint=F(tip);
  if(i===252)n.PivotPoint=F([0,0,211]);
  if(i===254){n.Vertices=F([0,0,83]);n.BoundsRadius=76}
  for(const [field,key] of [['Scaling','scl'],['Translation','trn'],['Rotation','rot']]){
    delete n[field];
    const values=recipe.tracks[i]?.[key];if(values)n[field]=anim(values)
  }
  m.Nodes.push(n);m.PivotPoints.push(n.PivotPoint)
}
m.Bones=m.Nodes.slice(0,index(225));
m.Helpers=m.Nodes.slice(index(225),index(245));
for(const n of m.Helpers)n.Flags&=~256;
m.Attachments=m.Nodes.filter(n=>n.Flags&2048);
m.CollisionShapes=m.Nodes.filter(n=>n.Flags&8192);
assert(m.Bones.length===208&&m.Helpers.length===15&&m.Attachments.length===9&&m.CollisionShapes.length===1);
for(const b of m.Bones)b.GeosetId=b.GeosetAnimId=null;
m.Geosets=[];m.GeosetAnims=[];m.TextureAnims=[];m.Textures=[];m.Materials=[];
m.Cameras=portrait?[{Name:'Portrait',Position:F([74,-9,149]),TargetPosition:F([2,2.75,145.63]),FieldOfView:.53,NearClip:1.4,FarClip:990}]:[];
const rig=new Rig(m,true);
const ptex=s=>'rain\\textures\\'+s+'.blp';
function body(){
  for (let mat=0;mat<4;mat++){
    let piece=new Mesh(),groups=new Set();
    function emit(){
      if(!piece.size)return;
      const id=rig.layer(piece,{tex:ptex(['Indigo','Jade','Silk','Gaiter'][mat]),fm:0,shade:17,select:true});
      m.Geosets[id].Unselectable=false;
      piece=new Mesh();groups=new Set()
    }
    for(const g of recipe.meshes){
      if((g.source===27?3:g.mat)!==mat)continue;
      if(mat===3){
        for(let i=0;i<g.ids.length;i++){
          const x=g.v[i*3],z=g.v[i*3+2],axis=z<=52?mix(-3.45,.85,(z-11)/41):mix(.85,2.8,(z-52)/43);
          g.uv[2*i]=min(.968,max(.032,.5+(x-axis)/14));
          g.uv[2*i+1]=z/103
        }
      }
      const joints=g.ids.map(k=>k.map(index));
      const gs=new Set(joints.map(k=>k.join('/')));
      if(groups.size+gs.size>238)emit();
      for(const k of gs)groups.add(k);
      let base=piece.size;
      piece.v.push(...g.v);piece.uv.push(...g.uv);piece.ids.push(...joints);
      piece.faces.push(...g.faces.map(f=>base+f))
    }
    emit()
  }
}
const lacquer=new Mesh(),thread=new Mesh(),glow=new Mesh();
function bob(name,parent,pivot,fn,n=12){
  const i=rig.bone(name,parent,pivot),keys=[];
  for(const s of clipList){
    const duration=s.end-s.start;
    for(let j=0;j<=n;j++){
      const u=j/n;
      keys.push([s.start+Math.round(u*duration),quat(...fn(u,s.name))])
    }
  }
  m.Nodes[i].Rotation=anim(keys);
  return i
}
function fan(){
  const weapon=index(224);
  const rod=(h,x=0,y=0)=>add(grip,[x,y,h]);
  lacquer.pipe(weapon,u=>rod(mix(-10,87,u)),1.14,C.onyx,3,8);
  lacquer.pipe(weapon,u=>rod(mix(-8,5,u)),1.41,C.red,2,8);
  for(const z of [-10.4,6,19,79,82.8])
    lacquer.pipe(weapon,u=>rod(z+u*1.65),u=>1.89+.44*sin(u*PI),C.gold,2,7);
  lacquer.gem(weapon,rod(86),mul(X,2.25),mul(Y,2.25),mul(Z,6.59),C.gold);
  lacquer.gem(weapon,rod(-12.8),mul(X,2.16),mul(Y,2.16),mul(Z,3.25),C.mint);
  const tiers=[0,.17,.4,.62,.815,1],bones=[weapon];
  // On folding, each silk ring slides down the shaft by a different amount.
  // A uniform scale would leave a thumbnail-sized hat floating on the tip.
  for(let k=1;k<tiers.length;k++){
    let f=tiers[k],n=rig.bone('Rib'+k,weapon,tip),scale=[],move=[];
    for(const clip of clipList){
      for(const [t,[open]] of clip.parasol){
        const shrink=mix(.092+.045*(1-f),1,open);
        scale.push([t,[shrink,shrink,1]]);
        move.push([t,[0,0,(-59*f+21*f*f+3*f)*(1-open)]]);
      }
    }
    m.Nodes[n].Scaling=anim(scale);m.Nodes[n].Translation=anim(move);bones.push(n)
  }
  const wing=new Mesh(),N=48;
  const rim=(a,f)=>add(tip,polar(a,(58.5+1.88*cos(16*a))*f,-3*f-21*f*f+1.08*f*cos(16*a)));
  for(let k=0;k<tiers.length;k++){
    const f=tiers[k];
    for(let i=0;i<N;i++){
      const a=TAU*i/N;
      wing.place(rim(a,f),bones[k],.5+.489*f*cos(a),.5+.489*f*sin(a));
      if(k){
        let a0=(k-1)*N+i,b0=(k-1)*N+(i+1)%N;
        if(k===1)wing.faces.push(a0,a0+N,b0+N);
        else wing.quad(a0,a0+N,b0+N,b0)
      }
    }
  }
  rig.layer(wing,{fm:0,shade:17,tex:ptex('TwinCarp'),select:false});
  const metal=(p,id,c,l)=>lacquer.color(p,id,c,l);
  for(let j=0;j<16;j++){
    const a=j*TAU/16;
    // Gilded frame and dark bamboo undersides.
    for(let side of [-1,1]){
      const off=lacquer.size;
      tiers.forEach((u,k)=>{
        const r=add(rim(a,u),[0,0,side===1?.50:-.62]);
        const width=polar(a+PI/2,(side===1?.28:.64)*max(.14,u),0);
        metal(add(r,width),bones[k],side===1?C.gold:C.ink,.27);
        metal(sub(r,width),bones[k],side===1?C.gold:C.ink,.95);
        if(k)lacquer.link(off+(k-1)*2,off+k*2)
      })
    }
    const hinge=bones.at(-1);
    let p=rim(a,1);
    lacquer.gem(hinge,p,polar(a,3.4,-1.3),polar(a+PI/2,1.04,0),[0,0,.95],C.gold);
    if(j%4===1){
      const v=add(p,polar(a,2,-7)),u=add(v,polar(a,.73,-5));
      lacquer.sheet(hinge,[p,v,add(p,polar(a+PI/2,.87,0))],C.gold,.89);
      lacquer.gem(hinge,v,polar(a,1.27,0),polar(a+PI/2,1.7,0),[0,0,3.12],C.red);
      lacquer.gem(hinge,u,X,Y,[0,0,1.72],C.moon)
    }
  }
  const e=add(tip,[0,0,1.53]);
  lacquer.globe(weapon,e,[3.14,3.14,1.23],C.gold,9,3)
}

function finish(){
  if(lacquer.size)rig.layer(lacquer,{tex:palette,fm:0,shade:17});
  if(thread.size)rig.layer(thread,{tex:palette,fm:0,shade:17});
  if(glow.size)rig.glow(glow,'aaffee',.64);
  for(const g of m.Geosets){
    Object.assign(g,ext);
    g.Anims=m.Sequences.map(()=>({...ext}))
  }
  for(const n of m.Nodes)assert(n.ObjectId===m.Nodes.indexOf(n)&&n.Name.length<80);
  const tris=m.Geosets.reduce((s,g)=>s+g.Faces.length/3,0);
  if(!portrait)assert(tris<12000,'Unexpected hero triangle count '+tris);
  const data=encode(m);
  writeFile(path.join(out,name+'.mdx'),data);
  console.log(name,tris,'triangles',m.Nodes.length,'nodes',data.length,'bytes')
}
body();fan();
require('./regalia.cjs')({index,thread,bob,portrait});
finish();
