/**
 * ASTRAL • 星尘 / Battle effects, SD 800.
 * Run after the original art generators. Geometry, emitters and textures are
 * appended, never injected into an existing rig. Rebuilding strips our suffix.
 * node docs/py/nebula.cjs [--only Name] [--out <resource-root>]
 */
'use strict';
const path = require('path'), fs = require('fs'), assert = require('node:assert/strict');
const war = require(require.resolve('war3-model', {paths:[path.resolve(__dirname,'../../tools/vfx_toolkit'), __dirname]}));
const source = path.resolve(__dirname, '../../map/resource');
const option = (key,d=null) => process.argv.includes(key) ? process.argv[process.argv.indexOf(key)+1] : d;
const output = path.resolve(option('--out', source)), only=option('--only');
const prefix='common\\textures\\nebula\\', tag='Nebula_';
const pilot='astral/models/AstralInfall.mdx';
const dust=require('./stardust.cjs');
dust.atlas(output);
const f=Float32Array.from.bind(Float32Array), u=xs=>new Uint32Array(xs);
const {sin,cos,PI,round,abs,min,max}=Math, circle=2*PI;
const color=hex=>f(hex.match(/../g).map(x=>parseInt(x,16)/255));
const rect={rune:[0,0,2],glow:[2,0],black:[3,0],ring:[2,1],crest:[3,1],fog:[0,2],rays:[1,2],jet:[2,2],stripe:[3,2],spark:[0,3],spiral:[1,3],mist:[3,3]};
const bin=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);
const results=[];
// war3-model serializes an animated PRE2 emission rate with a static fallback
// of zero. Preserve the original records, including nonzero fallback rates.
// A pass appends emitters and never renumbers the original nodes or textures.
function keepEmitters(input,output,count){
 if(!count)return;
 function records(buf){
  for(let i=4;i+8<=buf.length;){
   const end=i+8+buf.readUInt32LE(i+4);
   if(buf.toString('ascii',i,i+4)==='PRE2')return buf.subarray(i+8,end);
   i=end;
  }
  throw Error('PRE2 chunk missing');
 }
 const a=records(input),b=records(output);
 let pos=0;
 for(let i=0;i<count;i++){
  const size=a.readUInt32LE(pos);
  assert(size>4&&pos+size<=a.length&&pos+size<=b.length&&b.readUInt32LE(pos)===size);
  pos+=size;
 }
 a.copy(b,0,0,pos);
}
function blank(name,r,h,t){
 const bounds={MinimumExtent:f([-r,-r,-36]),MaximumExtent:f([r,r,h]),BoundsRadius:Math.ceil(Math.hypot(r,r,h))};
 const m=war.parseMDL('Version { FormatVersion 800, } Model "'+name+'" { BlendTime 0, }');
 Object.assign(m.Info,bounds);
 for(const [a,b,n] of [[0,t,'Birth'],[t+20,t+120,'Death']])
  m.Sequences.push({Name:n,Interval:u([a,b]),MoveSpeed:0,NonLooping:true,Rarity:0,...bounds});
 return m;
}
const motion=require('./astral_motion.cjs');
const forms=require('./relic_forms.cjs');
const court=require('./starcourt/build.cjs');
const relief=require('./starcourt/relief.cjs');
let wroteCourtAtlas=false;
forms.atlas(output);
function strip(m){
 const k=m.Bones.findIndex(b=>b.Name.startsWith(tag));
 if(k<0)return;
 const base=m.Bones[k].ObjectId,gs=m.Bones[k].GeosetId;
 const mat=m.Geosets[gs].MaterialID,tex=m.Textures.findIndex(t=>t.Image.startsWith(prefix));
 assert(tex>=0 && m.Textures.slice(tex).every(t=>t.Image.startsWith(prefix)));
 assert(m.Nodes.slice(base).every(n=>n.Name.startsWith(tag)));
 assert(m.GeosetAnims.slice(-(m.Geosets.length-gs)).every(a=>a.GeosetId>=gs));
 m.GeosetAnims.length-=m.Geosets.length-gs;
 m.Geosets.length=gs;m.Bones.length=k;m.Materials.length=mat;
 m.ParticleEmitters2=m.ParticleEmitters2.filter(p=>p.ObjectId<base);
 m.Nodes.length=m.PivotPoints.length=base;m.Textures.length=tex;
}
function effect(rel,design){
 const name=path.basename(rel,'.mdx');
 if(only&&name!==only)return;
 if(court.available(rel)){
  if(!wroteCourtAtlas){court.atlas(output);wroteCourtAtlas=true}
  results.push(court.make(rel,output));return
 }
 const fresh=rel===pilot;
 const input=fresh?null:fs.readFileSync(path.join(option('--base',source),rel));
 const m=fresh?blank(name,228,158,920):war.parseMDX(bin(input));
 assert.equal(m.Version,800);
 if(!fresh){relief.strip(m);motion.strip(m);strip(m);forms.retime(m,name,true);forms.refine(m,name)}
 const base=m.PivotPoints.length,geo0=m.Geosets.length,part0=m.ParticleEmitters2.length;
 assert.equal(base,m.Nodes.length,name);
 const [start,finish]=m.Sequences[0].Interval,duration=finish-start;
 assert(/^Birth|^Stand/.test(m.Sequences[0].Name));
 const keyTime=x=>start+Math.min(duration,Math.max(0,round(x)));
 function track(pairs,kind='alpha',interp=1){
  const neutral={alpha:[0],rot:[0,0,0,1],scale:[1,1,1],move:[0,0,0]}[kind];
  const cv=x=>kind==='move'?x:kind==='scale'?Array.isArray(x)?x:[x,x,1]:
   kind==='rot'?[0,0,sin(x*PI/360),cos(x*PI/360)]:[x];
  let data=new Map();
  for(const [a,b] of pairs)data.set(keyTime(a),cv(b));
  if(!data.has(start))data.set(start,kind==='alpha'?[0]:cv(pairs[0][1]));
  if(!data.has(finish))data.set(finish,kind==='alpha'?[0]:cv(pairs.at(-1)[1]));
  for(let i=1;i<m.Sequences.length;i++)for(const t of m.Sequences[i].Interval)data.set(t,neutral);
  return {LineType:interp,GlobalSeqId:null,Keys:[...data.entries()].sort((a,b)=>a[0]-b[0]).map(([Frame,v])=>({Frame,Vector:f(v)}))};
 }
 function texture(n){
  const Image=prefix+n+'.blp';let idx=m.Textures.findIndex(t=>t.Image===Image);
  if(idx<0){
   assert(fs.existsSync(path.join(n==='Filigree'?output:source,Image.replaceAll('\\','/'))),'missing '+Image);
   idx=m.Textures.length;
   m.Textures.push({Image,ReplaceableId:0,Flags:0});
  }return idx
 }
 function node(n,flags,p=[0,0,0]){
  let b={Name:tag+n,ObjectId:m.PivotPoints.length,Parent:null,Flags:flags,PivotPoint:f(p)};
  m.Nodes.push(b);m.PivotPoints.push(b.PivotPoint);return b;
 }
 function layer(g,tex,col,a,opt={}){
  const id=m.Geosets.length,parts=g.parts||[g],groups=[],vg=[];
  let pos=[],faces=[],uv=[];
  assert(parts.length>0&&parts.length<=64,'invalid section count');
  for(const [index,p] of parts.entries()){
   const {rot,s,move,axis}={...opt,...p.motion};
   const name=(opt.name||tex+id)+(index?'_'+index:'');
   const b=node(name,256);
   if(rot){
    const [degrees,initial=0,from=0,to=duration]=rot;
    const steps=max(1,Math.ceil(abs(degrees)/72));
    b.Rotation=track(Array.from({length:steps+1},(_,j)=>[from+(to-from)*j/steps,initial+j*degrees/steps]),'rot');
    if(axis)for(const {Vector:q} of b.Rotation.Keys){
     const scale=q[2]/Math.hypot(...axis);
     for(let i=0;i<3;i++)q[i]=axis[i]*scale;
    }
   }
   if(s)b.Scaling=track(s,'scale');
   if(move)b.Translation=track(move,'move');
   b.GeosetId=id;b.GeosetAnimId=m.GeosetAnims.length;
   m.Bones.push(b);
   const base=pos.length/3;
   groups.push([b.ObjectId]);vg.push(...Array(p.pos.length/3).fill(index));
   pos.push(...p.pos);uv.push(...p.uv);faces.push(...p.faces.map(t=>base+t));
  }
  const n=pos.length/3,mat=m.Materials.length;
  assert(n===uv.length/2&&n<65536&&pos.every(Number.isFinite)&&uv.every(Number.isFinite));
  const {MinimumExtent,MaximumExtent,BoundsRadius}=m.Info,ext={MinimumExtent,MaximumExtent,BoundsRadius};
  m.Geosets.push({Vertices:f(pos),Normals:f(Array.from({length:n},()=>[0,0,1]).flat()),TVertices:[f(uv)],
   VertexGroup:Uint8Array.from(vg),Faces:new Uint16Array(faces),Groups:groups,TotalGroupsCount:groups.length,
   ...ext,Anims:m.Sequences.map(seq=>({MinimumExtent:seq.MinimumExtent,MaximumExtent:seq.MaximumExtent,BoundsRadius:seq.BoundsRadius})),
   MaterialID:mat,SelectionGroup:0,Unselectable:true});
  m.Materials.push({PriorityPlane:opt.priority??(opt.shade?-2:1),RenderMode:1,Layers:[{Shading:177,FilterMode:opt.shade?2:4,TextureID:texture(tex),TVertexAnimId:null,CoordId:0,Alpha:1}]});
  m.GeosetAnims.push({GeosetId:id,Alpha:track(a),Flags:2,Color:color(col)});
 }
 function plane(tex,r,z,col,a,opt={}){
  const [x,y,w=1]=rect[tex]||[0,0,4],pad=w===4?.5:2.5;
  let l=(128*x+pad)/512,h=(128*(x+w)-pad)/512,t=(128*y+pad)/512,b=(128*(y+w)-pad)/512;
  let d=r*(opt.aspect??1),p=opt.tilt||0,c=cos(p)*d,k=sin(p)*d;
  const g={pos:[],uv:[],faces:[]};
  // A shallow curved surface keeps smoke and flares visible in oblique views.
  const n=opt.rise?6:1;
  for(let row=0;row<=n;row++)for(let col=0;col<=n;col++){
   const u=col/n,v=row/n,dx=2*u-1,dy=2*v-1,dist=Math.hypot(dx,dy);
   const delta=(opt.rise||0)*Math.max(0,1-dist*dist)*(.8+.2*cos(5*dx+3*dy));
   g.pos.push(r*dx,c*dy,z+k*dy+delta);
   g.uv.push(l+(h-l)*u,b+(t-b)*v);
   if(col&&row){const m=row*(n+1)+col;g.faces.push(m-n-2,m-n-1,m,m-n-2,m,m-1)}
  }
  layer(g,rect[tex]?'Field':tex,col,a,{...opt,name:tex+m.Geosets.length});
 }
 function dots(n,r,z,col,a,s,rot,shard=false,size=3){
  const g={pos:[],uv:[],faces:[]};
  for(let i=0;i<n;i++){
   const angle=i*2.39996,d=r*(.46+.48*((i*41%97)/97)),alt=z*(.42+.9*((i*27%61)/61)),w=size*(.6+.55*sin(i*1.8)**2);
   const p=(x,y)=>g.pos.push(d*cos(angle)+x*w,d*sin(angle)+y*w,alt);
   p(-1,0);p(.05,-.59);p(1,0);p(.37,.58);
   if(shard)g.uv.push(...Array(4).fill([.875,.125]).flat());
   else g.uv.push(.005,.872,.124,.994,.246,.873,.125,.755);
   const k=4*i;g.faces.push(k,k+1,k+2,k,k+2,k+3)
  }
  layer(g,'Field',col,a,{s,rot,shade:shard,priority:2,name:'Spiral'+m.Geosets.length});
 }
 function pulse(tile,at,count,life,v,width,h,size,cols,alpha,grav=0,spread=115,x=0){
  assert(at>0&&at+life<duration,name+' particle outside clip');
  const b=node('P'+m.ParticleEmitters2.length,4096|32768|262144|(tile===3?1048576:0),[x,0,h]);
  const uv=u([tile,tile+1,1]);
  Object.assign(b,{Speed:v,Variation:.44,Latitude:spread,Gravity:grav,
   Visibility:track([[0,1],[at+life,1],[at+life+1,0]],'alpha',0),Squirt:true,LifeSpan:life/1000,
   EmissionRate:track([[0,0],[at,count],[at+8,0]],'alpha',0),
   Width:width,Length:width,FilterMode:tile===1||tile===2?0:1,Rows:2,Columns:2,
   FrameFlags:1,TailLength:0,Time:.29,SegmentColor:cols.map(color),Alpha:new Uint8Array(alpha),ParticleScaling:f(size),
   LifeSpanUVAnim:uv,DecayUVAnim:uv,TailUVAnim:u([0,1,1]),TailDecayUVAnim:u([0,1,1]),TextureID:texture('Grains'),ReplaceableId:0,PriorityPlane:3});
  m.ParticleEmitters2.push(b);
 }
 dust.balance(name,m);
 design({m,duration,plane,dots,pulse,layer});
 forms.retime(m,name);
 motion.apply(m,name);
 if(relief.tasks.has(rel)){
  if(!wroteCourtAtlas){court.atlas(output);wroteCourtAtlas=true}
  relief.extend(m,rel)
 }
 Object.assign(m.Info,{NumGeosets:m.Geosets.length,NumGeosetAnims:m.GeosetAnims.length,NumBones:m.Bones.length,NumParticleEmitters2:m.ParticleEmitters2.length});
 const buf=Buffer.from(war.generateMDX(m)),dest=path.join(output,rel);
 keepEmitters(input,buf,part0);
 fs.mkdirSync(path.dirname(dest),{recursive:true});
 const roundtrip=war.parseMDX(bin(buf));assert.equal(roundtrip.Geosets.length,m.Geosets.length);
 assert.equal(roundtrip.ParticleEmitters2.length,m.ParticleEmitters2.length);
 if(!fs.existsSync(dest)||!fs.readFileSync(dest).equals(buf))fs.writeFileSync(dest,buf);
 results.push({rel,geo:m.Geosets.length-geo0,emit:m.ParticleEmitters2.length-part0,bytes:buf.length});
}
// H009 W: the pull is instantaneous. The rim encloses the actual 196-unit
// radius on contact, then sheds light inwards before PrismSeal at 420 ms.
effect(pilot,dust.gravity);

// Palettes: cool / shade, body, hot edge. The source textures carry coverage,
// not a fixed hue. These intentionally avoid the hard red warning circle.
const ember=['31122a','ff5a18','ffdc76'],sun=['392335','ffad49','fff5bb'],
 jade=['0e3241','49d9b4','e7ffd1'],lotus=['172449','54affc','c0fbff'],
 pearl=['212149','8279ec','ffebff'],moon=['290e2a','eb2467','ffb69e'],
 dusk=['1e1237','844efb','e2adff'],spring=['063650','13a4e2','bdfcff'],
 frost=['152956','62c2ff','f2fdff'],spirit=['2d1343','fe7655','fff192'],
 poison=['12283a','2bdd8f','caff90'],astral=['17294f','65cafe','ffeeb2'];
const V=(h,a,b)=>[[a,[0,0,0]],[b,[0,0,h]]];
const W=(a,g)=>a.map(([x,y])=>[x,y*g]);
const bank={marshal:'warlord/forge',founders:'founders/vfx',ranger:'ranger/models',
 sword:'swordimmortal/models',light:'astral/models',water:'dafeiyu/models',
 jade:'jinhsi/models',mirror:'shunguang/models',wave:'wave/vfx',common:'common/models'};
function art(group,name,fn){effect(bank[group]+'/'+name+'.mdx',fn)}
// Local times are offsets into Birth in milliseconds. Some short casts are
// released before the authored clip ends. Never emit beyond the shortest use.
const {burst,arcSheet,ward,stream,column}=dust;
// A persistent water layer must breathe through Stand. Matching first and
// last keys avoids a pop at each loop; Death keeps the original clear track.
const current=dust.current;
// H001 has authored dust sheets and hot debris. Keep all of its particle
// emitters; additional ground fractures must not double their peak rate.
art('marshal','SunRend',a=>arcSheet(a,ember,293,0,68,149,0,432,.85));
art('marshal','Earthfall',a=>burst(a,ember,280,0,678,'impact',.63,0));
art('marshal','BloodNova',a=>burst(a,moon,291,0,448,'eclipse',.47,0));
art('marshal','SkyRuin',a=>{
 burst(a,ember,365,0,1110,'lava',.74,0);
 a.plane('Rift',372,24,'260e15',[[0,.22],[159,.74],[910,.83],[1270,0]],{rise:8,shade:true,rot:[0,41]});
});
// H004. Keep the shield face legible. The three successive Edicts have
// increasingly wide glints, with no extra event or red enemy-style indicator.
art('founders','SunCrash',a=>burst(a,sun,123,0,597,'impact',.73,13));
art('founders','AegisSeal',a=>ward(a,sun,175,539,'seal',.59));
art('founders','SunShatter',a=>burst(a,sun,136,0,631,'rend',.79,19));
for(let k=1;k<=3;k++)art('founders','Edict'+k,a=>{
 const r=126+k*18;
 dust.parapet(a,sun,r,k);
 a.plane('Lens',r,15,sun[1],[[0,.19],[83,.33],[289,.16],[525,0]],{rise:12,rot:[18,k*85]});
 a.plane('Billow',r,21,sun[2],[[38,0],[170,.4],[481,.12],[590,0]],{rise:21,s:[[30,.13],[270,.91],[558,1.05]],rot:[21,k*34]});
 a.pulse(0,57,9+k*4,443,126,69,36,[1,3,.1],[sun[2],sun[1],ember[1]],[102,230,0],209);
});
// H005. Volumetric haze over the authored magma crests. No new full-area
// detonation on each of the six satellite hits.
art('founders','DragonTalon',a=>burst(a,ember,189,0,483,'rend',.63,12));
art('founders','Spines',a=>burst(a,ember,230,0,482,'lava',.67,17));
art('founders','EmberSeal',a=>{
 dust.parapet(a,ember,172,0);
 a.plane('Billow',175,16,ember[1],[[0,.12],[132,.34],[275,.26],[518,0]],{s:[[0,.5],[260,.94],[495,1.04]],rise:28,rot:[42,-29]});
 a.pulse(0,69,13,407,145,180,13,[.5,3,.1],[sun[2],ember[1],moon[1]],[75,220,0],82,31);
});
art('founders','Caldera',a=>{
 burst(a,ember,281,0,486,'lava',.96,29);
 column(a,ember,64,304,0,448,.82);
});
art('founders','Unfurl',a=>burst(a,ember,210,0,715,'flower',.56,17));
// H007. Feather gust, frost wash, slipstream and meteor shower.
art('ranger','KestrelPierce',a=>stream(a,jade,600,49,16,370,.71));
art('ranger','KestrelRime',a=>burst(a,frost,238,0,542,'frost',.38,6));
art('ranger','KestrelDraw',a=>ward(a,jade,117,466,'draw',.52,6));
art('founders','Sunfall',a=>{
 burst(a,sun,166,0,530,'star',.73,16);
 column(a,sun,21,135,0,319,.62);
});
// H008. The visible blades, their timing and the unique lotus silhouette remain.
art('sword','QingLotusSeal',a=>burst(a,jade,302,0,600,'flower',.59,12));
art('sword','LotusStorm',a=>{
 arcSheet(a,lotus,197,19,47,140,12,519,.83,2);
 a.plane('Arc',222,28,'76b8ff',[[0,.06],[120,.74],[257,.31],[311,.73],[596,0]],{rise:14,rot:[23,109]});
 a.pulse(0,242,12,322,204,101,26,[1,3.4,.3],[lotus[2],jade[1],lotus[1]],[110,238,0],290);
});
art('sword','LotusGuard',a=>ward(a,jade,103,994,'flow',.59,9));
art('sword','LotusVerdict',a=>burst(a,lotus,405,0,796,'star',.75,25));
// H009. Refraction is cheap at each local contact. No particles on the
// continuously sampled beam trail, only on the final, single supernova.
art('light','LuminaSpark',a=>burst(a,astral,89,0,361,'star',.55,6));
art('light','AstralPrismLance',a=>stream(a,astral,551,39,7,116,.55));
// Keep the crown's source of truth in astral_crown.py, including its timing
// and slope compensation. Do not regenerate unrelated beam and portrait files.
if(!only||only==='AstralSupernova'){
 const rel='astral/models/AstralSupernova.mdx',dest=path.join(output,rel);
 fs.mkdirSync(path.dirname(dest),{recursive:true});
 const script='import astral_crown as c,sys; sys.stdout.buffer.write(c.codec.compile_model(c.nova()[1])[1])';
 const buf=require('child_process').execFileSync(process.env.PYTHON||'python',['-c',script],{cwd:__dirname});
 if(!fs.existsSync(dest)||!fs.readFileSync(dest).equals(buf))fs.writeFileSync(dest,buf);
 results.push({rel,geo:10,emit:1,bytes:buf.length});
}
// H010. A sub-420 ms undertow, then spray, matching the authored break.
art('water','WhaleTideSplash',a=>{
 current(a,147,.42,.08);
 a.plane('Billow',163,19,spring[2],[[0,.13],[45,.58],[115,0]],{s:[[0,.31],[92,1.12]],rise:29});
});
art('water','WhaleMaelstrom',a=>{
 const drain=[[0,1],[225,.7],[395,.17],[420,.02]];
 a.plane('Lens',187,18,spring[1],[[0,.17],[142,.56],[319,.46],[410,0]],{s:drain,rot:[-119,14,0,418],rise:13});
 a.dots(31,179,25,spring[2],[[0,.41],[97,.89],[305,.97],[407,0]],drain,[-96,5,0,414],false,6.5);
 burst(a,spring,181,420,842,'foam',.86,23);
 a.pulse(2,559,11,569,117,159,27,[4,28,41],['2583b4','b7e7ff','d3f8ff'],[13,116,0],160,111);
});
art('water','WhaleGeyserPlume',a=>{
 current(a,176,.67,.18);
 column(a,spring,41,242,0,117,.79);
 a.plane('crest',188,28,spring[2],[[0,.28],[45,.72],[120,0]],{rise:21,s:[[0,.23],[120,1.03]]});
});
art('water','WhaleVortexRing',a=>{
 current(a,207,.31,.14);
 a.plane('Lens',207,17,spring[1],[[0,.12],[72,.49],[174,0]],{s:[[0,.96],[174,.47]],rot:[-40,15],rise:21});
});
// H011. Jade and gold. Yearburst is already dispatched on the dragon's
// real 650 ms contact, so timing below is relative to that contact.
art('jade','TidalCut',a=>{
 arcSheet(a,jade,143,0,44,144,0,426,.93);
 a.pulse(3,46,14,346,315,56,26,[2,7,.2],[sun[2],jade[2],jade[1]],[107,238,0],290,99,31);
});
art('jade','JadeAscent',a=>ward(a,jade,233,767,'flow',.64,17));
art('jade','SunBloom',a=>burst(a,sun,211,0,571,'star',.77,19));
art('jade','Yearburst',a=>{
 burst(a,sun,439,0,636,'impact',.97,30);
 column(a,astral,63,363,0,377,.77);
 a.plane('Arc',392,37,jade[1],[[0,.37],[57,.96],[195,.41],[291,.71],[521,0]],{rise:20,rot:[-17,145]});
});
// H012. Short, offset trails accent the trajectory; keep the original echo
// mesh and the three separate contacts of MirrorVerdict.
art('mirror','PetalCut',a=>arcSheet(a,pearl,209,7,56,157,0,560,.88));
art('mirror','CrossingEchoes',a=>arcSheet(a,pearl,228,65,53,162,0,523,.77,2));
art('mirror','SpiralRain',a=>burst(a,lotus,291,450,615,'frost',.57,14));
art('mirror','MirrorVerdict',a=>{
 arcSheet(a,pearl,379,35,76,117,0,404,.83,2);
 arcSheet(a,lotus,402,-43,76,152,550,469,.88,2);
 burst(a,pearl,421,1150,714,'star',.69,23);
});
// H013. A folded shadow on the return arc and a thin feather trail.
// Keep the six simultaneous R connectors light and free of extra emitters.
art('wave','WingArc',a=>{
 dust.pinions(a);
 arcSheet(a,dusk,227,4,67,107,0,371,.94);
 a.plane('Lens',178,16,dusk[1],[[0,.25],[86,.65],[254,.26],[384,0]],{aspect:.61,rise:25,rot:[-35,18]});
 a.plane('Bloom',145,36,dusk[2],[[0,.15],[50,.83],[211,0]],{aspect:.48,rise:14,s:[[0,.21],[146,1]]});
 a.pulse(1,51,10,301,252,44,34,[1,5,.2],['120f2e','270e48',dusk[1]],[119,234,0],85,133,122);
});
art('wave','WingPath',a=>stream(a,dusk,599,48,14,375,.69));
art('wave','WingEcho',a=>ward(a,dusk,93,474,'draw',.64,4));
art('wave','SoulWard',a=>ward(a,dusk,97,981,'flow',.72,12));
// H014. Marks are quiet. No emitter on the repeated lanes of the board.
// The finisher has a local 100ms sequence origin, accounted for by track().
art('wave','LampMark',a=>ward(a,sun,90,471,'seal',.69,5));
art('wave','LampPath',a=>stream(a,sun,600,38,12,374,.47));
art('wave','LampBloom',a=>{
 dust.lantern(a,412,712,false);
 column(a,sun,81,572,0,543,.51);
 burst(a,sun,541,0,683,'star',.68,27);
 a.plane('rune',476,48,sun[1],[[0,.07],[95,.32],[309,.26],[629,0]],{rise:18,s:[[0,.31],[144,.94],[560,1.03]],rot:[34,17]});
});
// H015. E spawns the contact model only for a real hit. Do not change the
// travelling wave or multiply dust by the simultaneous fan count.
art('wave','H015_VenomClaw',a=>arcSheet(a,poison,229,-5,55,138,0,524,.75));
art('wave','H015_LightWhip',a=>stream(a,sun,677,28,19,487,.52));
art('wave','H015_WindHit',a=>burst(a,frost,135,0,481,'foam',.55,9));
art('wave','H015_FangBreak',a=>{
 const fang=['220c30','d750f2','ffd3f3'];
 burst(a,fang,286,0,1063,'rend',.64,17);
 column(a,fang,35,340,0,621,.39);
});
// H016. Nothing on Crown or Brand. The game's cancellation gate is still
// solely responsible for dispatching these effects at their actual hit.
art('wave','H016_Axe',a=>arcSheet(a,ember,268,0,59,115,0,514,.84));
art('wave','H016_Crater',a=>burst(a,ember,271,0,819,'impact',.56,0));
art('wave','H016_Salvo',a=>stream(a,ember,808,48,0,353,.57));
art('wave','H016_Sunfire',a=>stream(a,ember,1058,95,0,684,.76));
// H017. The return line follows its own +X and does not double the pulses.
art('wave','H017_Foxfire',a=>burst(a,spirit,194,0,682,'flower',.73,12));
for(const name of ['Stride','Recall'])art('wave','H017_'+name,a=>stream(a,spirit,598,55,16,478,.67,name==='Recall'));
art('wave','H017_Knot',a=>ward(a,spirit,192,698,'draw',.61,13));
art('wave','H017_NineTails',a=>{
 burst(a,spirit,335,0,851,'flower',.71,22);
 a.plane('Bloom',298,37,'ffc997',[[0,.1],[114,.57],[459,0]],{rise:81,s:[[0,.13],[221,.92],[449,1.13]],rot:[13,70]});
});
// H018. Preserve black silhouettes, keep the existing pre-cast Omen untouched.
art('wave','H018_Vesper',a=>arcSheet(a,moon,289,0,61,118,0,485,.72));
art('wave','H018_CrimsonStep',a=>stream(a,moon,598,62,18,548,.73));
art('wave','H018_Briar',a=>burst(a,moon,245,0,735,'rend',.58,13));
art('wave','H018_Coronation',a=>{
 dust.lantern(a,307,1130,true);
 burst(a,moon,367,0,1119,'eclipse',.79,24);
 a.plane('Lens',319,35,'4e082e',[[0,.19],[164,.8],[429,.64],[911,0]],{shade:true,rise:14,rot:[-45,73]});
});
// H019. Grounding smoke and branching residual electricity start only once
// the game has dispatched its 700 ms judgement, never during the omen.
for(const name of ['Lance','Return','WingCut'])art('wave','H019_'+name,a=>
 stream(a,astral,name==='WingCut'?478:678,name==='WingCut'?49:37,20,448,.68,name==='Return'));
art('wave','H019_Nova',a=>burst(a,astral,246,0,718,'frost',.73,16));
art('wave','H019_Judgement',a=>{
 dust.storm(a,19,565,375);
 column(a,lotus,75,545,0,736,.19);
 burst(a,astral,402,0,1240,'impact',.58,26);
 a.plane('Arc',276,39,lotus[2],[[0,0],[378,.12],[585,.83],[713,.37],[824,.97],[981,.47],[1172,.56],[1367,0]],
  {s:[[358,.87],[729,1.1],[1340,.69]],rise:17,rot:[-11,53]});
 a.pulse(2,205,14,708,221,252,58,[13,54,75],['546079','acbfd9','e7f6ff'],[43,99,0],157,101);
});
for(const rel of forms.extras)effect(rel,()=>{});
if(!results.length)throw Error('No matching model: '+only);
if(option('--manifest'))fs.writeFileSync(option('--manifest'),JSON.stringify(results,null,2)+'\n');
console.log('Nebula:',results.length,'models,',results.reduce((s,r)=>s+r.geo,0),'layers,',results.reduce((s,r)=>s+r.emit,0),'particle emitters');
