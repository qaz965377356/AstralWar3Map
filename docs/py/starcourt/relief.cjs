/** Author extra moving sections directly on existing spell files.
 * These effects already have hit-accurate particle and colour timelines.
 * Preserve original node ids, emitters, tracks and material references. The
 * appended section replaces itself on rebuild and uses no new game handles.
 */
'use strict';
const kit=require('./mesh.cjs');
const {fs,path,source,war,bin,writeFile,atlas,assert,encode,PI,TAU,O,X,Y,Z,Mesh,Rig,mats:C,
 add,sub,mul,polar,abs,min,max,round,sin,cos,fade,bell,smooth,S,sat,weight,anim,samples,quat,spline}=kit;
const mark='SC+Volume ';
const lists=['Nodes','Bones','Geosets','GeosetAnims','Textures','Materials'];
function strip(m){
 const label=m.Bones.find(q=>q.Name.startsWith(mark));
 if(!label)return;
 const dims=label.Name.slice(mark.length).split(' |')[0].split(' ').map(Number);
 assert(dims[0]===label.ObjectId&&dims.length===lists.length);
 if(label.Name.endsWith(' |tint'))require('./phrases.cjs').restore(m,dims[3]);
 assert(m.Nodes.slice(dims[0]+1).every(b=>b.Name.startsWith('SC_')));
 for(let i=0;i<dims.length;i++){
  assert(dims[i]>=0&&dims[i]<=m[lists[i]].length);
  m[lists[i]].length=dims[i]
 }
 m.PivotPoints.length=m.Nodes.length
}
class Relief extends Rig{
 constructor(m){
  super(m);
  const dims=mark+lists.map(k=>m[k].length).join(' ');
  this.root=this.bone('Volume');m.Nodes[this.root].Name=dims;
  this.stand=m.Sequences.find(s=>/^stand/i.test(s.Name));
  this.clip=this.stand||m.Sequences[0];
  this.start=this.clip.Interval[0];this.duration=this.clip.Interval[1]-this.start;
  this.planes=new Mesh();this.sun=new Mesh();this.rim=new Mesh();
 }
 track(data,type,after,step=47,interp=1,extra=[]){
  const d=this.duration,start=this.start,pack=v=>type==='ang'?quat(...v):type==='s'&&typeof v==='number'?[v,v,v]:v;
  const values=typeof data==='function'?samples(0,d,data,step,extra):data;
  const out=values.map(([t,v])=>[start+round(min(d,max(0,t))),pack(v)]);
  if(out[0][0]>start)out.unshift([start,out[0][1]]);
  if(this.stand)out.push([start+d,out[0][1]]);
  else out.push([start+d,pack(type==='a'?0:values.at(-1)[1])]);
  for(const other of this.m.Sequences.filter(q=>q!==this.clip)){
   const [a,b]=other.Interval;
   // Sustained forms carry their profile into Death. Zeroing all added
   // geosets on the first key was cutting off spray before it could fall.
   if(this.stand&&!this.stand.NonLooping&&/^death/i.test(other.Name)&&interp===1){
    const phase=this.exitPhase||0;
    const value=typeof data==='function'?pack(data(phase,phase/d)):out[0][1];
    if(type==='a'){
     const x=typeof value==='number'?value:value[0],length=b-a;
     out.push([a,x],[a+length*.19,x*.91],[a+length*.51,x*.42],[a+length*.82,x*.055],[b,0])
    }else{
     out.push([a,value],[a+(b-a)*.37,value],[b,pack(after)])
    }
    continue
   }
   const first=other.Name.toLowerCase().startsWith('birth')?out[0][1]:pack(after);
   out.push([a,first],[b,first])
  }
  return anim(out,interp)
 }
 present(warm,cool,envelope,light=envelope){
  const body=this.planes;
  if(body.size){
   if(this.stand)this.solid(body,()=>1);
   else this.veil(body,envelope,{shade:49})
  }
  if(this.rim.size)this.glow(this.rim,cool,light);
  if(this.sun.size)this.glow(this.sun,warm,light)
 }
}
function shield(r,name){
 const em=r.planes,lit=r.rim,glints=r.sun;
 const edict=Number(name.slice(-1))||0;
 const rending=name==='AegisRend',bash=name==='BashAegisSeal';
 const slots=edict?3+edict:rending?6:bash?3:5;
 const height=edict?68+edict*15:rending?106:bash?74:122;
 const radius=edict?137:130;
 for(let i=0;i<slots;i++){
  const a=TAU*(i+.23*edict)/slots,p=polar(a,radius,11),delay=i*11;
  const axis=polar(a,1,0),side=polar(a+PI/2,1,0);
  const j=r.bone('Gate'+i,r.root,p,{
   move:(t,u)=>polar(a,rending?44*S(u,.07,.57):13*sin(u*PI),9+height*.18*S(t,51,274)),
   scale:(t,u)=>[.22+.78*S(t,delay,93+delay)-.95*S(u,.51,.94),.22+.78*S(t,delay,93+delay)-.95*S(u,.51,.94),
    .16+1.02*S(t,delay,135+delay)-.23*S(t,107+delay,211+delay)-.91*S(u,.52,.94)],
   rot:(t,u)=>[17*sin(a)*sin(u*PI),-17*cos(a)*sin(u*PI),
    (rending?-1:1)*(36*(1-S(t,0,158))+17*S(u,.44,.95))]});
  const q=(x,y,z)=>add(add(p,mul(axis,x)),add(mul(side,y),[0,0,z*height]));
  if(rending||bash){
   const spikes=[ [...q(0,0,0),4],[...q(-16,-4,.31),18],[...q(-11,5,.63),13],[...q(12,0,1.14),.05] ];
   em.leaf(j,spikes,axis,rending?C.sea:C.ink,C.gold,8);
   lit.band(j,u=>spline(spikes,u).slice(0,3),u=>9*sin(PI*u),axis,'blade',14);
   glints.star(j,q(7,0,.84),16)
  }else{
   // A hollow kite pavise. Fold opposing faces at the ridge, keeping a slot
   // between both lobes. Alternating ranks appear on each of the three beats.
   for(const s of [-1,1]){
    const out=q(0,33*s,.72),foot=q(8,7*s,.05),crest=q(-15,20*s,1),
     heart=q(12,7*s,.64),base=q(-4,24*s,.35),eye=q(13,5*s,.85);
    em.sheet(j,[foot,heart,out,base],C.ink,[.22,.87,.31,.16]);
    em.sheet(j,[heart,eye,crest,out],C.sea,[.84,.16,.86,.23]);
    em.sheet(j,[foot,base,out,q(0,34*s,.75),q(-3,29*s,.38)],C.gold,[.48,.87,.44,.93,.68]);
    em.sheet(j,[foot,q(-6,17*s,.54),crest,eye],C.steel,[.29,.5,.26,.64]);
    const stripe=u=>q(9,s*(7+17*u),.24+.48*u);
    lit.band(j,stripe,u=>7*sin(PI*u),axis,'line',10);
    em.gem(j,crest,mul(axis,4),mul(side,4),[0,0,12],C.dawn)
   }
   em.gem(j,q(11,0,.56),mul(axis,7),mul(side,11),[0,0,height*.39],C.gold);
   em.gem(j,q(16,0,.57),mul(axis,5),mul(side,6),[0,0,height*.24],edict===3?C.dawn:C.moon);
   glints.star(j,q(21,0,.64),18)
  }
 }
 r.present('ffdd87','73eaff',(t,u)=>.91*(1-S(u,.46,.9)),(t,u)=>.7*fade(u,0,.11,.41,.84))
}
function flood(r,name){
 const lash=name==='TidalWake'||name==='TidalCut',spray=name==='WhaleGeyserPlume',
  surge=name==='WhaleMaelstrom',eddy=name==='WhaleVortexRing',n=lash?4:spray?6:7;
 const em=r.planes,lit=r.rim,white=r.sun;
 for(let i=0;i<n;i++){
  const a=TAU*i/n,delay=i*24,s=i%2===0?1:-1;
  if(lash){
   const cut=name==='TidalCut',p=cut?[0,0,56]:[140*i+22,0,20];
   const j=r.bone('Foam'+i,r.root,p,{
    rot:(t,u)=>[s*(40*u-23),0,cut?-28+59*u:0],
    move:(t,u)=>[0,8*sin(u*PI+i),74*S(u,.08,.82)],scale:(t,u)=>[1,.36+.72*sin(PI*u),.21+.81*sin(PI*u)]});
   const ctrl=cut?[[-41,s*29,31,1],[17,64*s,55+i*10,14],[92,117*s,71+i*13,11],[151,74*s,100+i*7,.02]]:
    [[p[0],0,13,1],[p[0]+37,32*s,49,16],[p[0]+101,s*55,67,11],[p[0]+133,71*s,83,.1]];
   em.leaf(j,ctrl,Y,C.sea,C.moon,7);
   lit.band(j,u=>spline(ctrl,u).slice(0,3),u=>10*sin(PI*u),Y,'satin',13);
   white.star(j,spline(ctrl,.61).slice(0,3),14);continue
  }
  const p=polar(a,spray?41:125,9);
  const b=r.bone('Surf'+i,r.root,p,{
   move:(t,u)=>polar(a,eddy?15*sin(u*TAU+a):surge?48*S(t,478,876):12*sin(u*TAU+a),
    eddy?16+15*cos(u*TAU+a):spray?22+18*sin(u*TAU+a):54*S(t,424,829)),
   scale:(t,u)=>[1,1,eddy?.71+.26*sin(u*TAU+a):spray?.83+.16*cos(u*TAU+a):.04+1.13*S(t,377+delay,564+delay)-1.16*S(t,666+delay,1152+delay)],
   rot:(t,u)=>[8*cos(u*TAU+a),7*sin(u*TAU+a),eddy?-25*sin(u*TAU+a):spray?14*cos(u*TAU+a):-38+63*S(t,190,929)],step:65});
  const H=spray?152+s*28:surge?111+22*s:60+16*s;
  const line=u=>spray?
    polar(a+.74*u+.19*sin(PI*u),17+129*u**1.45,5+H*sin(PI*.87*u)):
    polar(a+1.35*u,171-41*u+21*sin(PI*u),6+H*(sin(PI*u)**.95));
  const tail=r.bone('Drift'+i,b,line(.59),{
   rot:(t,u)=>[s*8*cos(TAU*u+a),5*sin(TAU*u+a),12*sin(TAU*u-a)],
   move:(t,u)=>polar(a,11*sin(TAU*u-a),16*cos(TAU*u+a)),step:57});
  const react=u=>u<.33?b:u<.61?[b,tail]:tail;
  const width=u=>(spray?11:14)*sin(u*PI)**.57*(.95+.26*cos(12*u+a));
  em.pipe(react,line,width,C.sea,20,6);
  const axis=polar(a+1.35,1,.04);
  // A stream splits into bright foam; keep distinct sinuous side threads.
  const stream=u=>add(line(u),polar(a+u*4,10*sin(u*PI),4));
  lit.band(react,line,u=>width(u)*1.47,axis,'satin',24);
  white.band(react,stream,u=>width(u)*.56,axis,'line',24);
  for(let j=0;j<3;j++){
   const u=.55+j*.14,drop=add(line(u),polar(a+j,16,15-17*j));
   em.globe(react(u),drop,[4.6,4.6,8.6],C.moon,5,3);
   white.star(react(u),drop,10)
  }
 }
 const opacity=surge?(t,u)=>.84*fade(t,347,563,858,1268):(t,u)=>r.stand?.8:.8*fade(u,0,.1,.37,.87);
 if(lash)r.present('a2faff','319dff',opacity);
 else{
  r.veil(em,(t,u)=>opacity(t,u)*(spray?.57:.49));
  r.glow(white,'b0fffb',opacity);
  r.glow(lit,'32c9f7',(t,u)=>opacity(t,u)*.83)
 }
}

const tasks=new Map();
function group(dir,names,make){
 for(const name of names.split(' '))tasks.set(dir+'/'+name+'.mdx',make)
}
group('founders/vfx','BashAegisSeal AegisSeal AegisRend Edict1 Edict2 Edict3',shield);
const swell=require('./swell.cjs');
group('dafeiyu/models','WhaleGeyserPlume WhaleVortexRing WhaleMaelstrom',(r,name)=>{flood(r,name);swell.tide(r,name)});
group('dafeiyu/models','WhaleTideSplash',swell.tide);
group('dafeiyu/models','WhaleSpiritUlt',swell.breaching);
group('dafeiyu/models','WhaleHydroJet',swell.surge);
group('jinhsi/models','TidalWake TidalCut',flood);

// Only cap repeated ground highlights whose maxima compete with the
// guard, arrow or dragon. Preserve the authored timing, shape and distance.
const caps={
 ...Object.fromEntries('RemiCleave RemiFallout RemiFault RemiShatter RemiTribunal RemiUndertow RemiWake'.split(' ').map(n=>[n,
   {SessSoft:.24,RemiSurge:.38,RemiVeil:.41,RemiGouge:.56,RemiFlare:.45}])),
 H019_Judgement:{LumenSky:.44,LumenShock:.36,LumenRune:.44,LumenRibbon:.43,LumenGlow:.38,Filigree:.54,Field:.48,Torrent:.56,Bloom:.4},
 H019_Lance:{LumenShock:.57,LumenRibbon:.59,LumenGlow:.48},
 H019_Return:{LumenShock:.54,LumenRibbon:.53,LumenGlow:.43},
 H018_Omen:{RemiDial:.28,RemiShock:.23,RemiAsh:.34},
 H018_Eclipse:{RemiMoon:.24,RemiShock:.26,SessSoft:.29,RemiVeil:.43},
 H018_Coronation:{RemiAsh:.43,RemiShock:.4,RemiGleam:.53,RemiVeil:.51,Field:.58,Filigree:.55,Bloom:.48,Lens:.39},
 H018_Briar:{RemiShock:.45,RemiAsh:.28,SessSoft:.38,Filigree:.51},
 H018_Vesper:{RemiAsh:.32,RemiShock:.41,RemiGleam:.43,RemiVeil:.33,RemiBat:.63},
 H018_CrimsonStep:{RemiVeil:.51,RemiGleam:.46},
 H017_NineTails:{TenkoPlume:.14,TenkoMist:.32,TenkoWake:.26,SessSoft:.33,TenkoHalo:.34,Field:.59,Filigree:.48,Bloom:.46},
 H017_Festival:{TenkoSeal:.43,TenkoHalo:.27,TenkoMist:.32,TenkoWake:.44,TenkoSoot:.4,TenkoRift:.37,SessSoft:.32},
 H017_Lanterns:{SessSoft:.38,TenkoMist:.39,TenkoWake:.63,TenkoSeal:.51,TenkoRift:.37,TenkoHalo:.56},
 H017_Foxfire:{TenkoSoot:.44,TenkoHalo:.48,TenkoRift:.44,TenkoWake:.59,TenkoMist:.51},
 H017_Knot:{TenkoSoot:.37,TenkoHalo:.52,TenkoRift:.45,TenkoWake:.55,TenkoMist:.54},
 H017_Converge:{TenkoSeal:.41,TenkoMist:.49,TenkoWake:.49},
 H016_Crown:{KotoriGlow:.46,KotoriScorch:.42,KotoriHeat:.57},
 H016_Sunfire:{KotoriGlow:.48,KotoriCoal:.65,KotoriPenumbra:.64,KotoriHeat:.48,KotoriFlare:.6,Filigree:.51},
 H016_Salvo:{KotoriGlow:.59,KotoriHeat:.61,KotoriFlare:.57},
 H016_Brand:{KotoriHeat:.56,KotoriScorch:.51},
 H016_Crater:{KotoriGlow:.61,KotoriSurge:.51,KotoriScorch:.51,Billow:.41,Filigree:.58},
 H015_FangBreak:{'#21':.11,'#20':.17,SessPool:.37,SessRing:.16,SessBrush:.29,SessSoft:.22,SessEdge:.29,SessSurface:.28,SessSpark:.49,FangCorona:.17,FangSilk:.21,Filigree:.33,Bloom:.32,Billow:.24},
 H015_VenomBite:{SessPool:.35,SessRing:.28,SessBrush:.47,SessSoft:.39,SessEdge:.49,SessSurface:.55,FangCorona:.24},
 H015_VenomFan:{SessFan:.31,SessBrush:.48,SessSoft:.46,SessEdge:.61,FangSilk:.53},
 H015_VenomClaw:{SessFan:.31,SessBrush:.51,SessSoft:.41,SessEdge:.64,FangSilk:.56},
 H015_LightWhip:{SessBrush:.53,SessEdge:.57,SessSoft:.38,FangSilk:.44},
 H015_FangCut:{SessBrush:.61,SessEdge:.64,FangSilk:.49,SessRing:.29},
 H015_WindWing:{SessBrush:.45,SessEdge:.54,SessSoft:.46,FangSilk:.51},
 H015_WindScar:{SessBrush:.56,SessEdge:.67,SessSoft:.47,FangSilk:.59},
 MirrorVerdict:{'#15':.038,'#16':.27,'#1':.19,Cut:.41,Ripple:.38,Void:.28,Filigree:.55},
 SpiralRain:{'#1':.21,Ripple:.55,Filigree:.51},
 PetalCut:{Vortex:.49,Cut:.61,Prism:.7,Ripple:.49},
 CrossingEchoes:{Vortex:.47,Cut:.52,Prism:.61,Ripple:.44},
 Yearburst:{JinhsiCrater:.61,JinhsiShockRipple:.46,JinhsiBeamTex:.67,Filigree:.46,Bloom:.45,Billow:.51,Grains:.61},
 WhaleTideSplash:{WhaleSpiritTex:0,WhaleVortexPit:.27,WhaleTideRipple:.32,WhalePlumeTex:.25,DafeiyuBubble:.48,WhaleStreamTex:.42,Billow:.39,Filigree:.39},
 WhaleVortexRing:{WhaleVortexPit:.52,WhaleTideRipple:.34,DafeiyuSpellFx:.25,Filigree:.31,Lens:.23},
 WhaleSpiritUlt:{WhaleVortexPit:.43,WhaleTideRipple:.23,DafeiyuSpellFx:.26},
 WhaleGeyserPlume:{WhaleVortexPit:.41,WhaleTideRipple:.31,WhalePlumeTex:.36,WhaleStreamTex:.46,Filigree:.54,Field:.37},
 WhaleHydroJet:{WhaleFlowTube:.66,DafeiyuBubble:.59},
 WhaleMaelstrom:{WhaleFoam:.89,WhaleUndercurrent:.62},
 Breath:{Magma:.52},Spines:{Magma:.67},
 LotusVerdict:{Feather:.48,Filigree:.42,Bloom:.39},LotusCourt:{Feather:.67},
 QingLotusSeal:{Feather:.68},
 Edict1:{SunInlay:.57,SunCompass:.31,SunStone:.22,SunGrain:.54,Filigree:.22,Lens:.19,Billow:.21},
 AegisSeal:{SunInlay:.63,SunScript:.56,SunStone:.49,SunGrain:.56,Filigree:.34},
 Sunfall:{Feather:.48,Filigree:.37,Bloom:.45},
 JadeDial:{JinhsiTemporalHalo:.49,JinhsiBeamTex:.47},
 EmberSeal:{Filigree:.41,Magma:.47},
 H019_Omen:{LumenRune:.59,LumenSky:.47}
};
function balance(m,rel){
 const cfg=caps[path.basename(rel,'.mdx')];
 if(!cfg)return;
 for(const a of m.GeosetAnims){
  const g=m.Geosets[a.GeosetId],mat=m.Materials[g.MaterialID],i=mat.Layers[0].TextureID;
  const p=m.Textures[i]?.Image?.split(/[\\/]/).at(-1)?.replace(/\.blp$/i,'');
  const key=Object.hasOwn(cfg,'#'+a.GeosetId)?'#'+a.GeosetId:p;
  if(!key||!Object.hasOwn(cfg,key))continue;
  const cap=Math.fround(cfg[key]);
  if(typeof a.Alpha==='number'){a.Alpha=min(cap,a.Alpha);continue}
  if(!a.Alpha?.Keys)continue;
  const peak=max(...a.Alpha.Keys.map(k=>k.Vector[0]));
  if(peak>cap+1e-6)for(const k of a.Alpha.Keys)k.Vector[0]*=cap/peak
 }
}
function extend(m,rel){
 const fn=tasks.get(rel);
 if(!fn)return;
 strip(m);
 balance(m,rel);
 const rig=new Relief(m);
 if(rel.endsWith('/WhaleGeyserPlume.mdx')){
  // The plume is released after 900 ms. Birth is followed by a single
  // 750 ms revolution and a small remaining turn into the falling spray.
  const birth=m.Sequences.find(s=>/^birth/i.test(s.Name)),death=m.Sequences.find(s=>/^death/i.test(s.Name));
  rig.exitPhase=(900-(birth.Interval[1]-birth.Interval[0]))%rig.duration;
  const [a,b]=death.Interval;
  const scale=m.Sequences.filter(s=>s!==death).flatMap(s=>Array.from(s.Interval,t=>[t,[1,1,1]]));
  for(const u of [0,.18,.4,.64,.82,1])scale.push([a+(b-a)*u,[1+.19*u,1+.19*u,1-.93*u*u]]);
  m.Nodes[rig.root].Scaling=anim(scale)
 }
 fn(rig,path.basename(rel,'.mdx'));
 require('./phrases.cjs').orchestrate(m,rel,rig);
}
function chunk(buf,key){
 for(let off=4;off+8<=buf.length;){
  let end=off+8+buf.readUInt32LE(off+4);
  if(buf.toString('ascii',off,off+4)===key)return buf.subarray(off+8,end);
  off=end
 }
}
function rebuild(base,out,filter=''){
 const items=[];
 atlas(out);
 for(const rel of tasks.keys()){
  if(filter&&path.basename(rel,'.mdx')!==filter)continue;
  const input=fs.readFileSync(path.join(base,rel)),m=war.parseMDX(bin(input));
  strip(m);
  const start=m.Geosets.length;
  extend(m,rel);
  const buf=encode(m);
  // Preserve byte-for-byte fallbacks of old animated emitters.
  for(const tag of ['PRE2','RIBB']){
   const src=chunk(input,tag);
   if(!src)continue;
   const target=chunk(buf,tag);
   assert(src.length===target.length,rel+'/'+tag);
   src.copy(target)
  }
  writeFile(path.join(out,rel),buf);
  items.push({rel,added:m.Geosets.length-start,addedTris:m.Geosets.slice(start).reduce((v,g)=>v+g.Faces.length/3,0),bytes:buf.length})
 }
 return items
}
module.exports={strip,extend,rebuild,tasks};
function main(){
 const arg=(key,d=null)=>process.argv.includes(key)?process.argv[process.argv.indexOf(key)+1]:d;
 const items=rebuild(path.resolve(arg('--base',source)),path.resolve(arg('--out',source)),arg('--only',''));
 assert(items.length>0);
 if(arg('--manifest'))writeFile(arg('--manifest'),Buffer.from(JSON.stringify(items,null,2)+'\n'));
 console.log('Relief',items.length,'models,',items.reduce((a,v)=>a+v.addedTris,0),'extra triangles')
}
// A winged marker is a compact 3D object. The chalk line behind it is left
// intentionally light, especially for a lane that is not itself damaging yet.
function flight(r,name){
 const A=r.planes,L=r.rim,G=r.sun;
 const split=name==='RangerSplitArrow',dart=name==='KestrelFlight',sting=name==='KestrelHit',
   draw=name==='KestrelDraw',air=name==='WindCrease',blood=name==='BloodReturn';
 const hue=blood?C.red:air?C.sea:C.celadon;
 if(split||dart){
  const x=dart?-110:-47,z=dart?0:56,length=dart?110:95;
  const b=r.bone('Shaft',r.root,[x,0,z],{rot:(t,u)=>[360*u,0,0],step:104});
  const f=u=>[x+length*u,0,z];
  A.pipe(b,f,u=>1.45+1.16*sin(u*PI),C.ink,8,5);
  for(let j=0;j<3;j++){
   const a=TAU*j/3;
   const p=(u,v)=>add(f(u),[0,cos(a)*v,sin(a)*v]);
   A.leaf(b,[[...p(.70,12),.01],[...p(.84,4),6],[...p(.9997,.01),.01]],
    [0,-sin(a),cos(a)],hue,C.gold,4);
   A.sheet(b,[p(.09,0),p(0,10),p(.18,7),p(.30,0)],C.mint,[.46,.87,.11,.88])
  }
  G.star(b,f(.83),13)
 }else{
  const n=draw?5:sting?4:blood?6:4;
  for(let k=0;k<n;k++){
   const a=TAU*k/n,h=polar(a+PI/2,1,0);
   const b=r.bone('Feather'+k,r.root,O,{rot:(t,u)=>[sin(a)*13*u,cos(a)*16*u,(air?167:blood?-114:38)*u],
    scale:(t,u)=>.36+.76*bell(u,.28+.032*k,.27)-.34*S(u,.44,.94),
    move:(t,u)=>polar(a,(sting?72:11)*S(u,0,.7),(blood?99:34)*S(u,.05,.7)),step:43});
   const p=(w,x,z)=>polar(a+w,x,z);
   const ctrl=draw?[[...p(0,57,8),1],[...p(.37,79,57),14],[...p(.43,77,117),13],[...p(.13,121,165),.05]]:
    sting?[[...p(0,7,37),1],[...p(.18,36,59),11],[...p(.21,74,66),.08]]:
    [[...p(0,119,17),1],[...p(.42,77,61),16],[...p(.89,49,98),9],[...p(1.31,28,143),.05]];
   A.leaf(b,ctrl,h,hue,k%2===0?C.gold:blood?C.flame:C.mint,7);
   const f=u=>spline(ctrl,u).slice(0,3);
   L.band(b,f,u=>9*sin(PI*u),h,'line',12);G.star(b,f(.7),14)
  }
 }
 r.present('ffe497',blood?'ff562a':'80fdec',(t,u)=>.85*fade(u,0,.08,.38,.87))
}
group('ranger/models','RangerSplitArrow KestrelDraw KestrelFlight KestrelHit',flight);
group('wave/vfx','WindCrease',flight);
group('warlord/forge','BloodReturn',flight);
function pathRelief(r,name){
 const {prism}=require('./lance.cjs');
 const A=r.planes,L=r.rim,G=r.sun;
 const leap=name==='LeapTrace',solar=name==='SunThread',ember=name==='H016_Fault',
  blue=name==="LuminaLane",returnCut=name==='H019_WingCut';
 const range=ember?1060:returnCut?480:600,spread=ember?79:solar?18:leap?37:blue?71:85;
 const dark=ember?C.ash:leap?C.onyx:blue?C.sea:C.ink;
 const pale=ember?C.flame:leap?C.ruby:blue?C.iris:C.moon;
 const n=ember?6:solar?1:3;
 for(let i=0;i<n;i++){
  const a=TAU*i/n;
  const kn=[];
  for(let j=0;j<4;j++){
   const x=range*j/3,p=[x,0,35];
   kn.push(r.bone('Wave'+i+'_'+j,r.root,p,{
    rot:(t,u)=>[13*sin(6*u+a+j),0,0],
    move:(t,u)=>[0,0,(ember?54:solar?8:24)*sin(PI*j/3)*bell(u,.23+.12*j,.21)],
    scale:(t,u)=>[1,.44+.61*sin(u*PI),.37+.69*sin(u*PI)],step:63}))
  }
  const bind=u=>weight(kn,u);
  const basic=u=>sin(u*PI)**.76;
  if(ember){
   const x=(i+.39)*range/n;
   const b=r.bone('Fracture'+i,r.root,[x,0,24],{
    scale:(t,u)=>[1,1,.05+.88*bell(u,.165+i*.105,.11)],step:56});
   for(const s of [-1,1]){
    const shard=[[x-44,s*7,18,.1],[x,s*34,79,18],[x+33,s*62,118,11],[x+83,s*89,157,.05]];
    A.leaf(b,shard,Y,C.ash,C.flame,7);
    L.band(b,u=>spline(shard,u).slice(0,3),u=>16*basic(u),Y,'satin',11);
    G.star(b,[x+49,s*59,125],23)
   }
   continue
  }
  const stroke=u=>{
   const v=basic(u),phase=a+u*(solar?PI*3:PI*1.5);
   const z=solar?0:leap?20+99*v:34+24*v;
   return [range*u,spread*cos(phase)*v,z+v*(solar?16:28)*sin(phase),
    (solar?6:9)*v+.06,(blue?17:10)*v+.06,u*4+a]
  };
  prism(A,bind,stroke,[dark,pale,C.gold,dark,dark,pale,C.snow],18);
  const curve=u=>stroke(u).slice(0,3);
  L.band(bind,curve,u=>basic(u)*(solar?5:11),Z,'blade',22);
  G.star(kn[1],curve(.32),solar?8:13)
 }
 r.present('ffdb78',ember?'ff7b2e':leap?'ff5778':blue?'90baff':'9df6fe',
  (t,u)=>.9*fade(u,0,.07,ember?.68:.36,ember?.98:.84))
}
group('jinhsi/models','SunThread',pathRelief);
group('astral/models','LuminaLane',pathRelief);
group('wave/vfx','H016_Fault H019_WingCut',pathRelief);
group('warlord/forge','LeapTrace',pathRelief);
function omen(r,name){
 const A=r.planes,L=r.rim,G=r.sun;
 const moon=name==='H018_Omen',wing=name==='H019_Omen',flaw=name==='H015_FangCrack',
  blaze=name==='EmberSeal',gravity=name==='AstralGravityRing',dawn=name==='Sunfall',
  solar=name==='SunBloom',flash=name==='EchoFlash',dial=name==='JadeDial',six=name==='SixfoldSeal';
 const sky=moon||wing,dark=moon?C.ash:blaze?C.onyx:gravity?C.amethyst:C.ink;
 const lum=moon?C.ruby:flaw?C.celadon:blaze?C.flame:gravity?C.iris:dawn?C.gold:solar||dial?C.dawn:C.moon;
 const radius=moon?286:wing?245:gravity?171:flaw?118:blaze?167:flash?72:six?303:dial?391:solar?186:dawn?147:216;
 const n=flaw||flash?4:dial?8:moon?7:dawn?5:6;
 for(let i=0;i<n;i++){
  const a=TAU*i/n+.17,s=i%2?1:-1,lag=i*12;
  const p=polar(a,radius,flash?102:11),v=polar(a,1,.17),h=polar(a+PI/2,1,.17);
  const H=gravity?76:sky?111+24*s:flaw?84:dial?84:dawn?94:flash?77:solar?114:95;
  const b=r.bone('Crest'+i,r.root,p,{
   move:(t,u)=>polar(a,gravity?-33*sin(TAU*u+a):sky?-68*S(u,.04,.54):flaw?33*S(u,.01,.42):
     -49*bell(u,.19+i*.019,.25),gravity?14+13*sin(TAU*u+a):sky?26*S(t,67,477):21*S(u,0,.59)),
   rot:(t,u)=>gravity?[5*sin(TAU*u),0,28*cos(TAU*u+a)]:
    [13*cos(a)*sin(PI*u),7*sin(a+PI*u),s*(sky?35*cos(2*u):41*sin(u*PI))],
   scale:(t,u)=>{
    const k=gravity?.93+.1*cos(TAU*u+i):sky?.21+.79*S(t,lag,207+lag):.18+.94*S(u,0,.19+i*.014)-1.1*S(u,.38,.9);
    return [k,k,k]
   },step:55});
  const f=(q,d,z)=>polar(a+q,d,z+(flash?102:0));
  if(dial){
   // A clock escapement: hinged sun shovel, counterweight, outer tooth.
   const radial=polar(a,1,0);
   A.gem(b,p,mul(radial,44),mul(h,17),[0,0,29],C.ink);
   A.gem(b,f(0,radius,31),mul(radial,28),mul(h,11),[0,0,19],C.gold);
   A.gem(b,f(0,radius,44),mul(radial,11),mul(h,6),[0,0,11],C.mint);
   A.pipe(b,u=>f(.12*(1-u),radius-38*u,74-51*u),4,C.gold,4,4);
   G.star(b,f(.12,radius,73),26);
   if(i%2===0)A.leaf(b,[[...f(0,radius-5,19),3],[...f(.106,radius-68,53),16],[...f(.05,radius-151,17),.06]],Z,C.ink,C.gold,6)
  }else if(moon){
   // Crimson buds appear before the spreading thorns. Gaps between them
   // leave the enemy and the eventual impact point unobstructed.
   for(let k=0;k<3;k++){
    const q=k-1;
    const shoot=[[...p,1],[...f(.06+.08*q,radius-32,41),18],
      [...f(.19*q,radius-33+q*17,H*.8),14],[...f(q*.25,radius-46,H+13*q),.03]];
    A.leaf(b,shoot,v,dark,k===1?C.gold:C.ruby,6);
    L.band(b,u=>spline(shoot,u).slice(0,3),u=>8*sin(PI*u),v,'blade',11)
   }
   G.star(b,f(0,radius-33,74),19)
  }else if(gravity){
   const frame=u=>f(.69*u,147+23*cos(PI*u),24+51*sin(PI*u));
   A.pipe(b,frame,u=>10*sin(PI*u)+.3,C.amethyst,11,5);
   A.gem(b,frame(.5),mul(h,16),mul(v,10),[0,0,26],C.ink);
   A.gem(b,add(frame(.5),[0,0,9]),mul(h,11),mul(v,13),[0,0,18],C.iris);
   L.band(b,frame,u=>8*sin(PI*u),v,'line',14);
   G.star(b,add(frame(.5),[0,0,21]),13)
  }else if(wing||six||flash){
   // Silver double-edged blades and a cut-out crossguard.
   const point=f(.07,radius-9,H*.46);
   A.leaf(b,[[...p,.1],[...point,18],[...f(-.04,radius-31,H*.76),12],[...f(-.11,radius-40,H*1.28),.04]],v,C.sea,wing?C.snow:C.mint,7);
   A.gem(b,point,mul(v,8),mul(h,27),[0,0,7],C.gold);
   G.star(b,point,19);
   L.band(b,u=>f(.07-.16*u,radius-11-28*u,H*(.55+.63*u)),u=>9*sin(PI*u),v,'line',11)
  }else{
   const dir=blaze||flaw?1:-1;
   const strand=[[...f(dir*-.05,radius-29,11),1],
    [...f(dir*.08,radius-15,H*.32),19],[...f(dir*.27,radius-31,H*.57),17],
    [...f(dir*.41,radius-43,H*.84),7],[...f(dir*.43,radius-69,H),.06]];
   A.leaf(b,strand,v,flaw?C.onyx:solar?C.celadon:dark,lum,7);
   const crest=u=>spline(strand,u).slice(0,3);
   L.band(b,crest,u=>11*sin(PI*u),v,'satin',11);
   if(blaze||dawn){
    const tip=crest(.53);
    A.gem(b,tip,mul(v,8),mul(h,9),[0,0,24],lum)
   }
   G.star(b,crest(.79),13+s*4)
  }
 }
 const pulse=(t,u)=>sky?.84*S(t,0,87):gravity?.79+.12*cos(2*TAU*u):.89*fade(u,0,.125,.44,.89);
 r.present(moon?'ffbb91':blaze||dial||dawn?'ffc033':'c1f6ff',moon?'f7407d':blaze?'fd5222':gravity?'9267fa':solar||dawn?'ffd491':'5fdffa',pulse,(t,u)=>pulse(t,u)*.86)
}
group('wave/vfx','H015_FangCrack H018_Omen H019_Omen H019_Nova',omen);
group('jinhsi/models','JadeDial SunBloom',omen);
group('founders/vfx','EmberSeal Sunfall',omen);
group('astral/models','AstralGravityRing',omen);
group('shunguang/models','SixfoldSeal EchoFlash',omen);
const legends=require('./legends.cjs');
group('warlord/forge','SunRend Earthfall SkyRuin',legends.breaker);
group('founders/vfx','SunCrash SunShatter Bulwark',legends.aegis);
group('founders/vfx','Breath Scales DragonTalon Unfurl',legends.wyrm);
group('ranger/models','KestrelRime KestrelPierce',legends.gust);
const lotus=require('./lotus.cjs');
group('swordimmortal/models','LotusCourt LotusDescent',lotus.array);
group('swordimmortal/models','LotusVerdict',lotus.flower);
group('swordimmortal/models','LotusGuard QingLotusSeal LotusBreaker LotusEmber LotusStorm LotusTwin LotusContact',lotus.escort);
group('astral/models','AstralInfall',legends.infall);
group('astral/models','LuminaPrism LuminaLink AstralPrismLance',legends.glassRoad);
const silk=require('./silk.cjs');
group('jinhsi/models','JadeAscent JadeHerald Yearfall',silk.pearl);
group('jinhsi/models','Yearburst',silk.bloom);
group('jinhsi/models','TidalEcho',silk.twin);
group('shunguang/models','SwordEcho',silk.drift);
group('shunguang/models','PetalCut CrossingEchoes',silk.cut);
group('shunguang/models','MirrorVerdict SpiralRain',silk.verdict);
const fang=require('./fang.cjs');
group('wave/vfx','H015_FangBreak H015_VenomBite',fang.bite);
group('wave/vfx','H015_VenomFan H015_VenomClaw H015_FangCut H015_FangPath H015_WindScar H015_WindWing H015_LightWhip',fang.claws);
const furnace=require('./furnace.cjs');
group('wave/vfx','H016_Crown',r=>furnace.iris(r,true));
group('wave/vfx','H016_Sunfire H016_Salvo',furnace.rail);
group('wave/vfx','H016_Axe H016_Crater H016_Brand H016_Rekindle',furnace.ash);
const kitsune=require('./kitsune.cjs');
group('wave/vfx','H017_NineTails',kitsune.tails);
group('wave/vfx','H017_Lanterns',kitsune.lanterns);
group('wave/vfx','H017_Recall H017_Stride H017_Foxfire H017_Knot H017_Converge',kitsune.wisps);
group('wave/vfx','H017_Familiar H017_Festival',kitsune.shrine);
const vesper=require('./vesper.cjs');
group('wave/vfx','H018_Eclipse H018_Coronation',vesper.night);
group('wave/vfx','H018_Vesper H018_Briar H018_CrimsonStep',vesper.rose);
const verdict=require('./verdict.cjs');
group('wave/vfx','H019_Judgement',verdict.impact);
group('wave/vfx','H019_Lance H019_Return',verdict.lance);
const treasury=require('./treasury.cjs');
group('common/models','CommonRuneSword CommonArcaneStaff CommonKiteShield CommonWarAxe',treasury.tools);
group('loot/models','LootBeamR1 LootBeamR2 LootBeamR3 LootBeamR4 LootBeamR5 LootBeamR6',treasury.loot);
group('common/models','CommonLootBeam',treasury.loot);
group('common/models','SpringArrival SpringTide VfxSlashCross VfxSlashHorizontal VfxSlashHeavyCleave VfxShockwaveCone VfxShockwaveRing VfxSpellArcaneOrb VfxSpellFireBurst VfxSpellFrostNova VfxSpellHolyAura',treasury.accent);
for(const family of ['Rift','Aegis','Ember','Gale','Lotus','Prism','Tide','Lunar']){
 group('common/models',family+'Spark '+family+'Seal '+family+'Coda',treasury.accent)
}
group('common/models','RiftMantle AegisMantle EmberMantle GaleMantle EmberPath GalePath PrismPath TidePath',treasury.accent);
group('dragonknight/models','DragonBreathCone DragonCataclysm DragonDomainAura DragonLanceThrust DragonMeteorStrike DragonTransformBurst',treasury.accent);
group('astra/models','GuidingStar Invocation ScaleWard StarDew Starfall',treasury.accent);
const crimson=require('./crimson.cjs');
group('Crimson/FX','Comet Crater Crescent Eclipse Judgment Nightfall NightfallCharge NightfallImpact Rupture Shift Thorns Vortex',crimson.ceremony);
group('wave/vfx','RemiCleave RemiFallout RemiFault RemiShatter RemiTribunal RemiUndertow RemiWake',crimson.splinter);
const finish=require('./finishing.cjs');
group('wave/vfx','H015_WindHit',finish.fleck);
group('warlord/forge','BloodAegis BloodNova Grasp Rupture',finish.fleck);
group('warlord/models','WarlordBloodAura WarlordCataclysm WarlordQuakeRing',finish.fleck);
group('warlord/models','WarlordCleaveArc',treasury.accent);
group('swordimmortal/models','AzureJian DawnJian',finish.dash);
group('shunguang/models','SilkStep',finish.dash);
group('ranger/models','RangerWindLance RangerPierceBeam',finish.dash);
group('ranger/models','KestrelSunfall RangerGaleTrap RangerStarfallRain RangerFrostVolley',finish.fleck);
group('founders/vfx','Daze Fracture GaleSeal Glint Kindle Rime Spines Fault Mend Recharge',finish.fleck);
group('founders/vfx','SunMantle',finish.mantle);
group('astral/models','LuminaSpark',finish.fleck);
group('astral/models','AstralBolt',finish.dash);
group('dafeiyu/models','WhaleBubbleBolt',finish.dash);
group('jinhsi/models','JinhsiSwordBolt',finish.dash);
// Native contours have their own timing; the composition pass decorates the inside only.
group('wave/vfx','H018_Warning',()=>{});
group('swordimmortal/models','SwordImmortalRain',()=>{});
if(require.main===module)main();
