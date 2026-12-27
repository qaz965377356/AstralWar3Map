'use strict';
// Choreography runs on local clip time. Never shift the effect handle, a
// projectile's world transform, a warning contour or a damage transaction.
const {sin,cos,PI,TAU,min,max,abs,round,mix,sat,S,bell,anim,assert,rgb,F}=require('./mesh.cjs');
const {curve}=require('./cadence.cjs');
const {direction}=require('./directions.cjs');

const response={
 // input clip fraction → presentation time, with artistic apex and release
 impact:[[0,0],[.051,.032],[.106,.105],[.245,.25],[.54,.61],[.84,.867],[1,1]],
 cut:[[0,0],[.093,.058],[.218,.147],[.36,.35],[.68,.743],[1,1]],
 charge:[[0,0],[.22,.21],[.43,.51],[.65,.72],[.88,.92],[1,1]],
 salvo:[[0,0],[.10,.084],[.32,.36],[.64,.60],[.82,.84],[1,1]],
 guard:[[0,0],[.13,.095],[.29,.27],[.68,.72],[.85,.91],[1,1]],
 swirl:[[0,0],[.15,.11],[.47,.53],[.68,.725],[.87,.849],[1,1]],
 rail:[[0,0],[.083,.054],[.225,.155],[.43,.46],[.78,.86],[1,1]],
 track:[[0,0],[.17,.134],[.45,.48],[.74,.79],[1,1]],
 reaction:[[0,0],[.106,.059],[.235,.248],[.56,.624],[.89,.90],[1,1]]
};
const clocks=Object.fromEntries(Object.entries(response).map(([k,v])=>[k,curve(v)]));
// All these times are relative to spawning the asset, not to pressing R.
// At each listed contact, time is pinned and subsequent motion is free.
const pins={
 MirrorVerdict:[550,1150],SpiralRain:[450],Yearfall:[650],JadeDial:[650],
 H018_Briar:[450],H019_Omen:[400],H016_Brand:[850],H016_Salvo:[350,700],
 H017_Converge:[600],H017_Lanterns:[600],RainCourt:[250,900,1050,1600,2250],
 Pilgrims:[250,900,1600],MoonGate:[900,1600,2250],LotusCourt:[250,450],
 LotusDescent:[600],Cloudbreak:[70,120],H015_WindScar:[300],H015_FangPath:[400,800],
 AstralSeraph:[570,1120,3200,3760,4300],DawnBlade:[695],Shear:[300],Refraction:[300],
 H016_Crown:[1500,2070],Caldera:[250,500,750],LampPath:[200,400],
 H018_Eclipse:[905],H018_Vesper:[950],WingLock:[180],WingSeal:[180]
};
const protect=/^SC\+Volume|^(?:SC_)?(?:Root|Ground|Floor|Danger|Counter|Contour|Target|Travel|PathAnchor|HitBox|Ruler|Boundary|Cursor|Warning|BeamEnd|SwordTip|MarkBase)$/i;
const scatter=/ember|dust|flake|drop|spark|petal|fragment|chip|debris|grit|snow|spall|splinter|cinder|foam|mote|spray|veil|drip|glint|feather|plume|sprout|vane|fin\d|splash|spume|shard|fray|hail|fall|paper|flick|willow|ripple/i;
const carrier=/rail|blade|wing|sword|jaw|shaft|core|shaft|gun|lance|gate|plate|keep|hammer|firingpin|crest|sunarrow|fang|horn|neck|vertebra|talon|carp|dragon|descent|herald|flight|bloom|thud|axis/i;
function typeOf(name){
 if(scatter.test(name))return 'tail';
 if(carrier.test(name))return 'body';
 if(/rim|lip|shell|shock|wake|wave|ring|whorl|surf|brake|corona|vault|hymn|orbit|seal|sweep|thread|stream/i.test(name))return 'rim';
 return 'body'
}
function phrase(t,length,p){
 const fixed=pins[p.name]||[];
 let a=0,b=length;
 for(const x of fixed)if(x>0&&x<length){if(x<=t)a=x;else{b=x;break}}
 return [a,b,Math.max(0,Math.min(1,(t-a)/Math.max(1,b-a)))]
}
function phaseFor(name,part,p){
 const j=Number(name.match(/\d+/)?.[0]||0);
 if(part==='tail')return .78+.31*sin((1+j)*2.4);
 if(part==='rim')return .29+.12*cos(j*1.61);
 return p.kind==='charge'?-.16:-.1;
}
function warp(t,len,p,part,phase,loop){
 if(t===0||t===len||p.kind==='cue'||p.kind==='badge')return t;
 if(loop){
   // Same value and velocity at the seam, with no accumulating drift.
   const u=t/len;
   return t+len*(.021*sin(TAU*u)-.009*sin(2*TAU*u)+phase*.018*(1-cos(TAU*u)))
 }
 const [a,b,u]=phrase(t,len,p);
 if(u<=0||u>=1||b-a<95)return t;
 const c=clocks[p.kind]||clocks.track;
 let v=c(u);
 if(part==='tail')v=mix(v,u,.36);
 const impulse=phase*min((b-a)*.072,p.lag)*sin(PI*u)**.8;
 return mix(t,a+v*(b-a)+impulse,p.kind==='track'?.69:.93)
}
function offsetTrack(track,seq,p,part,phase){
 if(!track?.Keys||track.GlobalSeqId!=null)return;
 const [a,b]=seq.Interval;
 const list=track.Keys.filter(x=>x.Frame>=a&&x.Frame<=b);
 if(list.length<3)return;
 const fixed=[a,...(pins[p.name]||[]).map(x=>x+a).filter(x=>x<b),b];
 // Re-time existing authored poses; preserve order, keys at damage and
 // exact endpoints. No fresh interpolation of bone orientations.
 for(let j=1;j<fixed.length;j++){
  const l=fixed[j-1],r=fixed[j];
  const keys=list.filter(k=>k.Frame>l&&k.Frame<r);
  let prev=l;
  for(const [i,k] of keys.entries()){
   const q=round(a+warp(k.Frame-a,b-a,p,part,phase,!seq.NonLooping));
   k.Frame=min(r-keys.length+i,max(prev+1,q));prev=k.Frame
  }
 }
}
function retime(m,p,first,geoStart){
 const clips=m.Sequences.filter(x=>/^(Birth|Stand)/i.test(x.Name));
 const origin=m.Nodes[first];
 // A silhouette bound to an old joint must keep that joint's exact clock.
 // Silk and moon followers reuse the actual track object, not a deep copy.
 const inherited=new Set();
 for(const b of m.Bones)if(b.ObjectId<first)
  for(const track of [b.Scaling,b.Translation,b.Rotation])if(track)inherited.add(track);
 const seen=new Set();
 for(const node of m.Bones){
  if(node.ObjectId<first||protect.test(node.Name))continue;
  const tag=typeOf(node.Name),phase=phaseFor(node.Name,tag,p);
  for(const track of [node.Scaling,node.Translation,node.Rotation]){
   if(!track||inherited.has(track)||seen.has(track))continue;
   seen.add(track);
   for(const seq of clips)offsetTrack(track,seq,p,tag,phase)
  }
 }
 for(const g of m.GeosetAnims){
  if(g.GeosetId<geoStart)continue;
  const geoset=m.Geosets[g.GeosetId],firstId=geoset.Groups[0]?.[0];
  const name=m.Nodes[firstId]?.Name||origin?.Name||'root';
  const kind=typeOf(name);
  for(const seq of clips)offsetTrack(g.Alpha,seq,p,kind,phaseFor(name,kind,p)*.58)
 }
}

// Material classes separate the hot spark, the moving front, a colored
// underside and airborne matter. Keep silhouette, range and travel intact.
function layerOf(m,g){
 const geo=m.Geosets[g.GeosetId],l=m.Materials[geo.MaterialID].Layers[0];
 const image=m.Textures[l.TextureID]?.Image||'';
 const names=geo.Groups.slice(0,8).map(o=>m.Nodes[o[0]]?.Name||'').join(' ');
 if(l.FilterMode!==4)return 'face';
 if(/Aster|Flare|Glow|glimmer|Flash|Halo|bloom|mist|cloud|aura|soft|pulse|corona|lens|wash|fog/i.test(image))return 'spill';
 if(/particle|droplet|dust|ember|mote|shard|leaf|feather|filament|debris|spall|spark|ejecta/i.test(names))return 'tail';
 if(/contact|lash|hit|flash|needle|flint|flare|glint|claw|blade|star|nib|strike|bolt/i.test(names))return 'key';
 return 'line'
}
function shadeAt(p,layer,ms,d,loop){
 const u=ms/d,hot=layer==='key',aura=layer==='spill',surface=layer==='face',tail=layer==='tail';
 if(p.kind==='cue')return 1;
 if(p.kind==='badge')return surface?.98:.91+.075*cos(TAU*u);
 if(loop){
  const v=TAU*u;
  const swell=.5-.5*cos(v+.36*sin(v));
  if(aura)return .56+.18*swell;
  if(surface)return .958+.042*cos(2*v);
  if(tail)return .63+.33*(.5-.5*cos(v-.87));
  return .74+.23*(.5+.5*cos(2*v+.7*sin(v)))
 }
 const t=ms;
 const onset=max(.53,min(1.18,d/640));
 const split=p.lag*onset,attack=(t<split*.42?1:1-S(t,.42*split,split*1.05));
 const press=bell(t,split*1.13,split*.37);
 const back=S(t,split*.82,split*2.37);
 if(p.kind==='charge'){
   if(surface)return .83+.17*S(u,.12,.78);
   return (.5+.47*S(u,.14,.86)-.22*bell(u,.92,.053))*(aura?.69:1)
 }
 if(p.kind==='guard')return (surface?.95:.72+.26*bell(u,.18,.14)+.16*bell(u,.67,.23))*(aura?.72:1);
 if(p.kind==='swirl'){
  if(surface)return .91+.09*bell(u,.38,.29);
  return (.73+.23*bell(u,.14,.088)+.22*bell(u,.68,.18))*(aura?.71:1);
 }
 if(p.kind==='track'){
   if(surface)return .96+.04*cos(PI*u);
   return (hot?.98:.78+.17*cos(PI*(u-.21)))*(aura?.64:1)
 }
 if(surface)return .97-.115*press+.03*back;
 if(aura)return .44+.47*attack-.217*press+.18*back;
 if(tail)return .46+.52*S(t,.37*split,split*2.25);
 if(p.kind==='salvo'){
   const pulses=[0,...(pins[p.name]||[])].filter(x=>x<d);
   const edge=Math.max(...pulses.map(x=>bell(t,x+24,53)));
   return .7+.28*edge+.11*bell(u,.62,.22)
 }
 if(hot)return .79+.21*attack-.21*press+.16*back;
 return .64+.32*attack-.18*press+.26*back
}
function paint(m,p,from){
 for(const g of m.GeosetAnims){
  if(g.GeosetId<from||!g.Color||g.Color.Keys||!(g.Flags&2)||p.kind==='cue')continue;
  const v=Array.from(g.Color),type=layerOf(m,g),entries=[];
  if(type==='face'&&p.kind==='badge')continue;
  // Tint is multiplicative in MDX800. Never desaturate the baked color
  // texture or add a second copy of the same silhouette.
  const hue=rgb(p.light);
  for(const seq of m.Sequences){
   const [a,b]=seq.Interval,d=b-a;
   if(!/^(stand|birth)/i.test(seq.Name)||d<95){
    entries.push([a,v],[b,v]);continue
   }
   const loop=!seq.NonLooping;
   let times=loop?[0,.125,.25,.375,.50,.625,.75,.875,1].map(u=>round(u*d)):
             [0,20,round(p.lag*.42),round(p.lag*1.11),round(p.lag*1.64),round(p.lag*2.26),
               ...[.16,.26,.44,.66,.84,.94,1].map(k=>round(d*k)),...(pins[p.name]||[]).flatMap(x=>[x-40,x+20,x+77])];
   for(let t of times){
    if(t<0||t>d)continue;
    let value=shadeAt(p,type,t,d,loop);
    const edge=type==='face'?.048:type==='tail'?.157:type==='key'?.064:.112;
    const gain=edge*(loop?.5-.5*cos(TAU*t/d):S(t,19,max(70,d*.64)));
    entries.push([a+t,v.map((x,i)=>sat(x*value*mix(1,hue[i],gain)))])
   }
  }
  // The last (invisible) Death key is the pristine base tint for strip().
  if(!m.Sequences.some(s=>/^death/i.test(s.Name)))continue;
  // Static GEOA is RGB, keyed KGAC is stored BGR in an MDX800 stream.
  // war3-model serializes raw key vectors without converting the channels.
  g.staticRGB=F(v);
  g.Color=anim(entries.map(([t,c])=>[t,[c[2],c[1],c[0]]]));
  // WebGL accepts GEOA colors directly. Classic Warcraft also needs
  // ConstantColor on the associated material, including legacy MTLS.
  m.Materials[m.Geosets[g.GeosetId].MaterialID].RenderMode|=1;
 }
}
function restore(m,n){
 for(const g of m.GeosetAnims.slice(0,n))if(g.Color?.Keys)g.Color=F(Array.from(g.Color.Keys.at(-1).Vector).reverse())
}
function orchestrate(m,rel,rig=null){
 const p=direction(rel);if(!p)return;
 if(['Aureate','Cloudbreak','Brocade'].includes(p.name))return;
 let root=null,start=0,geo=0,colorFrom=0;
 if(rig){
   root=m.Nodes[rig.root];start=rig.root;
   const raw=root.Name.split(' ').slice(1).map(Number);geo=raw[2];
   // A model with existing artwork-driven KGAC is left intact on disk.
   if(m.GeosetAnims.slice(0,raw[3]).some(g=>g.Color?.Keys))colorFrom=geo;
   else if(p.kind!=='cue'&&m.Sequences.some(s=>/^death/i.test(s.Name)))root.Name+=' |tint';
 }
 retime(m,p,start,geo);
 paint(m,p,colorFrom);
 require('./strokes.cjs').compose(m,p,rig);
}
module.exports={orchestrate,restore,retime,paint,layerOf};
