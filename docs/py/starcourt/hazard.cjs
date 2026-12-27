/**
 * Encounters. A red disk ends at 200 and a reward belt ends at 290.
 * Both are fixed. Only the inner timer and the small arrowheads move.
 * Lua fits the mesh to the slope and sets speed=1/delay. Gameplay never reads
 * the progress of these visual timers, so a missing handle cannot change a hit.
 */
'use strict';
const {Mesh,effect,mats:C,PI,TAU,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,smooth,S,bell,fade,spline,weight}=require('./mesh.cjs');
const gold='ffd16c',red='ff4129',blue='56e1ff',ice='c9faff';
const stay=[[0,1],[999,1],[1000,0]];
function crescent(mesh,b,a,l,path,width,key,lit,n=16){
 mesh.band(b,u=>path(a+l*u,u),width,Z,key,n,lit)
}
function disk(mesh,b,inner,outer,h,c,n=56){
 let last;
 for(let i=0;i<=n;i++){
  const a=TAU*i/n,j=mesh.size;
  mesh.color(polar(a,inner,h),b,c,.31);
  mesh.color(polar(a,outer,h),b,c,.73);
  if(i)mesh.link(last,j);
  last=j
 }
}
function warning(kind){
 const edge=kind==='Edge',share=kind==='Share';
 const r=effect('SC_'+kind,1000,edge?310:236,153);
 const border=new Mesh(),ink=new Mesh(),shine=new Mesh(),veil=new Mesh();
 const teeth=new Mesh(),count=new Mesh(),heat=new Mesh(),arrows=new Mesh();
 const b=r.bone('Boundary');
 r.events=[39,411,721,891,956,997];
 disk(veil,b,1,199,6,share?C.moon:C.red);
 disk(ink,b,181,200,10,C.onyx,72);
 disk(border,b,187,198,11,share?C.mint:C.red,72);
 crescent(shine,b,0,TAU,a=>polar(a,194,13),8,share?'line':'plain',null,72);
 const timer=r.bone('Time',b,O,{scale:(t,u)=>[.27+.695*u,.27+.695*u,1],step:76});
 const charge=r.bone('Pulse',b,O,{rot:(t,u)=>[0,0,22*(1-u)],step:71});
 // Central negative space leaves units visible on both bright and dark tiles.
 for(let i=0;i<6;i++){
  const a=TAU*i/6,v=polar(a,1,0),p=polar(a,165,13);
  const rad=(w,z)=>polar(a,w,z),lat=polar(a+PI/2,1,0);
  const F=(w,j,z)=>add(rad(w,z),mul(lat,j));
  const tip=r.bone('Tell'+i,charge,p,{
   move:(t,u)=>mul(v,share?-63*u:-16-7*cos(u*TAU)),
   scale:t=>.87+.08*cos(t*.013+i*.31)+.105*bell(t,842,94),step:32});
  // Share points inward, damage points outward toward escape.
  const from=share?168:131,to=share?124:173;
  for(const s of [-1,1]){
   const t1=F(from,s*28,17),t2=F(to,0,18);
   teeth.sheet(tip,[t1,t2,F(to+(share?19:-19),0,20)],share?C.mint:C.ruby,[.51,.96,.13]);
   arrows.band(tip,u=>add(mul(t1,1-u),mul(t2,u)),5.1,Z,'blade',8);
   // Dark inner bevel under the marker, fully inside the fixed 200-unit border.
   const sign=share?-1:1;
   const tail=F(from-8*sign,s*20,12),nose=F(to-9*sign,0,15);
   teeth.sheet(tip,[tail,nose,F(to-25*sign,0,12)],C.onyx,[.63,.48,.27]);
   const ridge=F(to-11*sign,0,30);
   teeth.sheet(tip,[t1,ridge,t2],share?C.moon:C.flame,[.26,.83,.99]);
   arrows.band(tip,u=>add(mul(tail,1-u),mul(ridge,u)),u=>1.7*sin(PI*u),Z,'line',8);
  }
  crescent(count,timer,a-.44,.88,k=>polar(k,193,14),6.8,'line',null,11);
  crescent(heat,b,a-.40,.8,k=>polar(k,166,13),u=>12*sin(PI*u), 'blade',null,11);
  if(share){
   // Interleaved raised shields read as "join", not a circular attack.
   const gate=r.bone('Buckle'+i,b,rad(184,7),{
    move:t=>[0,0,8*sin(t*.009+i)],scale:t=>[1,1,.58+.35*S(t,0,419)],step:61});
   const r0=F(182,0,12),r1=F(190,29,50),r2=F(172,0,86),r3=F(190,-29,50);
   teeth.sheet(gate,[r0,r1,r2,r3],C.sea,[.23,.81,.32,.16]);
   teeth.gem(gate,F(186,0,49),mul(v,7),mul(lat,17),[0,0,29],C.mint);
   arrows.star(gate,F(181,0,48),18)
  }
 }
 if(share){
  // A pair of crossing latches at the centre, deliberately open at the ends.
  for(let s of [-1,1]){
   const clasp=r.bone('Link'+s,b,O,{move:t=>[s*17*(1-S(t,0,643)),0,0],step:79});
   const link=u=>[s*(19+31*cos(u*TAU)),22*sin(u*TAU),21+s*5*cos(u*TAU)];
   teeth.pipe(clasp,link,4.6,C.mint,18,4);
   arrows.band(clasp,link,6,Z,'line',20)
  }
 }
 r.veil(veil,t=>(share?.18:.21)+.10*S(t,648,982),{priority:-2});
 r.veil(ink,stay);r.veil(border,stay);
 r.veil(teeth,t=>.88*(1-.25*S(t,800,995)));
 r.glow(shine,share?'3af1d1':red,t=>.56+.31*S(t,290,867));
 r.glow(count,share?'93fff6':'ff8247',t=>.68+.24*S(t,20,654));
 r.glow(heat,share?'19b9fc':red,t=>.12+.49*S(t,660,931));
 r.glow(arrows,share?ice:'ffbb7e',stay);
 if(edge){
  const rim=new Mesh(),jewels=new Mesh(),dust=new Mesh(),tint=new Mesh();
  const outer=290;
  disk(tint,b,202,outer,6,C.gold,72);
  for(let i=0;i<8;i++){
   const a=i*TAU/8,d=TAU/8,p=polar(a,271,15),h=polar(a+PI/2,1,0);
   const band=(k,u)=>polar(k,285,14);
   crescent(rim,b,a+.077,d-.154,band,5,C.onyx,()=>.38,11);
   crescent(dust,b,a+.077,d-.154,k=>polar(k,285,15),6.2,'line',null,11);
   const rising=r.bone('Prize'+i,b,p,{move:(t,u)=>[0,0,6*sin(PI*3*u+i*.33)],step:84});
   jewels.gem(rising,p,mul(h,9),polar(a,16,0),[0,0,14],C.gold);
   jewels.gem(rising,add(p,[0,0,8]),mul(h,6),polar(a,9,0),[0,0,10],C.dawn);
   dust.star(rising,add(p,[0,0,9]),15)
  }
  r.veil(tint,[[0,.09],[625,.12],[889,.21],[999,.22],[1000,0]],{priority:-3});
  r.veil(rim,stay,{priority:-1});r.veil(jewels,stay);
  r.glow(dust,gold,t=>.73+.21*S(t,603,898))
 }
 return r
}
function held(){
 const r=effect('SC_HeldStar',2000,74,119,true);
 const core=new Mesh(),tip=new Mesh(),shard=new Mesh();
 const p=[0,0,54],b=r.bone('Watch',null,p,{move:(t,u)=>[0,0,6*sin(u*TAU*2)],
  rot:(t,u)=>[6*sin(TAU*u),9*cos(TAU*u),180*u*2],step:95});
 core.gem(b,p,[15,0,0],[0,15,0],[0,0,26],C.onyx);
 core.gem(b,p,[11,11,0],[11,-11,0],[0,0,24],C.gold);
 for(let i=0;i<4;i++){
  const a=PI*i/2;
  const leaf=polar(a,18,54);
  core.gem(b,leaf,polar(a+PI/2,5,0),polar(a,16,0),[0,0,7],C.dawn);
  tip.star(b,add(leaf,[0,0,5]),9)
 }
 tip.star(b,[0,0,64],27);
 for(let i=0;i<3;i++){
  const a=i*TAU/3;
  const f=u=>polar(a-1+u,32,33+u*18);
  shard.band(b,f,u=>3.7*sin(u*PI),Z,'blade',10)
 }
 r.solid(core,1);r.glow(tip,'ffda67',(t,u)=>.74+.21*sin(TAU*u*3));
 r.glow(shard,'6df4e7',.79);
 return r
}
function thread(web){
 const duration=web?491:465,r=effect(web?'SC_WebDash':'SC_Retort',duration,[[-35,-133,-40],[633,133,201]]);
 r.events=[17,69,142,225,286,369];
 const dark=new Mesh(),lit=new Mesh(),edge=new Mesh(),crown=new Mesh();
 const base=r.bone('Filament');
 const n=web?6:3;
 for(let i=0;i<n;i++){
  const a=i*TAU/n;
  const j=r.bone('Snap'+i,base,[300,0,45],{
   rot:t=>[12*sin(t*.015+a),0,0],scale:t=>[1,.37+.74*bell(t,114+i*13,84),.56+.53*bell(t,149+i*14,96)],step:29});
  const p=u=>[600*u,(web?72:30)*sin(PI*u)*cos(u*8+a),49+(web?41:21)*sin(PI*u)*sin(u*8+a)];
  dark.band(j,p,u=>(web?5:10)*sin(PI*u),Z,C.ink,20,(u,k)=>k===1?.15:.72);
  lit.band(j,p,u=>(web?6:12)*sin(PI*u),Z,'line',24);
  if(i%2===0)edge.band(j,p,u=>(web?8:11)*sin(PI*u),Y,'blade',22);
 }
 if(!web){
  const v=u=>[600*u,0,47];
  lit.band(base,v,7,Z,'blade',9);edge.band(base,v,7,Y,'line',9)
 }
 for(let i=0;i<5;i++){
  const x=80+104*i,j=r.bone('Hook'+i,base,[x,0,47],{
   move:t=>[33*S(t,i*15,147+i*17),0,34*S(t,68+i*14,331+i*18)],
   rot:t=>[155*S(t,23,314),0,0],step:48});
  crown.star(j,[x,0,47],i%2?23:13)
 }
 const env=web?[[0,.21],[51,.89],[254,.69],[468,0]]:[[0,1],[34,.92],[147,.55],[317,0]];
 r.veil(dark,env);r.glow(lit,web?'60cbfb':'ffc04b',env);
 r.glow(edge,web?'cbf8ff':'fff3be',env);r.glow(crown,web?blue:'7affeb',t=>fade(t,0,45,156,duration));
 return r
}
function starcut(){
 const r=effect('SC_Starcut',541,163,207);
 const needles=new Mesh(),halo=new Mesh(),glint=new Mesh();
 const b=r.bone('Spark',null,[0,0,61],{rot:t=>[12,-17,59*S(t,0,233)],
  scale:t=>.47+.59*bell(t,57,59)-.42*S(t,137,388),step:28});
 needles.gem(b,[0,0,65],[15,0,0],[0,15,0],[0,0,52],C.gold);
 for(let i=0;i<6;i++){
  const a=i*TAU/6,v=u=>polar(a,99*u,64+51*u*(i%2?1:-1));
  needles.band(b,v,u=>14*sin(PI*u),Z,C.dawn,6,(u,k)=>k>0?.93:.28);
  halo.band(b,v,u=>17*sin(PI*u),Z,'blade',7)
 }
 glint.star(b,[0,0,65],96);
 r.veil(needles,[[0,1],[72,1],[215,0]]);
 r.glow(halo,gold,[[0,.92],[131,.89],[287,0]]);
 r.glow(glint,'fff2aa',[[0,.85],[71,.86],[177,0]]);
 r.burst(41,12,416,[0,0,66],['fff7b9','44eec6','4499f9'],{tile:6,speed:232,sizes:[5,13,1],gravity:316});
 return r
}
module.exports={Edge:()=>warning('Edge'),Danger:()=>warning('Danger'),Share:()=>warning('Share'),
 HeldStar:held,WebDash:()=>thread(true),Retort:()=>thread(false),Starcut:starcut};

function webImpact(){
 const r=effect('SC_WebStrike',842,266,315);
 r.events=[19,52,86,119,151,201,381,613];
 const fangs=new Mesh(),wire=new Mesh(),glint=new Mesh(),splits=new Mesh(),ice=new Mesh();
 const eye=r.bone('Eye',null,[0,0,61],{
  move:t=>[0,0,65*S(t,0,111)-27*S(t,168,383)+47*S(t,445,762)],
  rot:t=>[11*sin(t*.011),16*cos(t*.014),88*S(t,19,446)],
  scale:t=>.61+.53*bell(t,68,44)-.53*S(t,279,654),step:35});
 fangs.gem(eye,[0,0,59],[35,0,0],[0,35,0],[0,0,81],C.ink);
 fangs.gem(eye,[0,0,64],[24,21,0],[24,-21,0],[0,0,72],C.moon);
 glint.star(eye,[0,0,96],56);
 const root=r.bone('Root'),rig=[];
 for(let i=0;i<8;i++){
  const a=TAU*i/8,p=polar(a,134,15),s=i%2?1:-1,d=11*(i%4);
  const v=polar(a,1,.28),h=polar(a+PI/2,1,0);
  const b=r.bone('Limb'+i,root,p,{
   scale:t=>[.64+.42*S(t,d,d+168),.64+.42*S(t,d,d+168),
     .037+1.12*S(t,d,123+d)-.22*S(t,d+129,218+d)-.91*S(t,339+d,668+d)],
   move:t=>polar(a,23*S(t,0,127+d)-67*S(t,172+d,412+d),19*S(t,237+d,578+d)),
   rot:t=>[s*11*sin(t*.014+i),8*sin(t*.018+i),s*(17*S(t,d,232+d)-21*S(t,d+275,528+d))],step:37});
  rig.push(b);
  const f=(q,w,z)=>polar(a+q,w,z);
  const curve=[[...f(0,81,6),1],[...f(-s*.103,147,34),25],[...f(.09*s,156,94),19],
    [...f(.18*s,143,153+24*s),10],[...f(.09*s,101,205+29*s),.02]];
  fangs.leaf(b,curve,h,C.ink,C.moon,7);
  const side=u=>add(spline(curve,u).slice(0,3),mul(h,10*s*sin(PI*u)));
  wire.band(b,side,u=>15*sin(PI*u),h,'blade',14);
  glint.star(b,side(.78),26);
  ice.gem(b,side(.58),mul(h,6),mul(v,9),[0,0,21],C.mint);
  const stitch=u=>f(sin(PI*u)*.11,16+181*u,14+sin(u*PI)*12);
  splits.band(root,stitch,u=>9*sin(u*PI),Z,C.ink,9,(u,j)=>j===1?.85:.12);
  wire.band(root,stitch,u=>4*sin(u*PI),Z,'line',9)
 }
 for(let i=0;i<8;i++){
  const a=TAU*i/8,d=TAU/8;
  for(const j of [0,1]){
   const silk=u=>polar(a+u*d,144+j*7-37*sin(u*PI),57+j*59-23*sin(u*PI));
   const b=u=>weight([rig[i],rig[(i+1)%8]],u);
   wire.band(b,silk,3.4,Z,'line',8);
   splits.band(b,silk,2.42,Y,C.moon,8,(t,q)=>q===1?.9:.42)
  }
 }
 r.veil(splits,[[0,.74],[66,.83],[243,.93],[436,.41],[632,0]]);
 r.veil(fangs,[[0,.91],[121,.96],[286,.84],[613,0]],{shade:49});
 r.veil(ice,[[0,.85],[112,.96],[386,.66],[549,0]]);
 r.glow(wire,'4ccdea',[[0,.92],[89,1],[251,.8],[563,.57],[727,0]]);
 r.glow(glint,'cbffff',[[0,.94],[69,.98],[190,.46],[375,0]]);
 r.burst(84,13,654,[0,0,69],['c5fdff','5ee9fe','1d8fca'],
  {tile:6,width:179,length:178,sizes:[5,14,1],speed:232,latitude:49,gravity:409});
 return r
}
function frost(){
 const r=effect('SC_FrostCage',914,277,336);
 r.events=[18,45,103,184,275,443,632,751];
 const shards=new Mesh(),core=new Mesh(),spark=new Mesh(),halo=new Mesh();
 for(let i=0;i<6;i++){
  const a=TAU*i/6,d=(i%3)*18,p=polar(a,143,11),v=polar(a,1,.12),h=polar(a+PI/2,1,.14);
  const j=r.bone('Pillar'+i,null,p,{
   scale:t=>[.67+.39*S(t,d,d+106),.67+.39*S(t,d,d+106),.11+.94*S(t,d,116+d)-.26*S(t,126+d,253+d)-.76*S(t,393+d,788+d)],
   rot:t=>[8*cos(a)*S(t,0,165),-11*sin(a)*S(t,0,155),12*S(t,3,334)],
   move:t=>polar(a,22*S(t,135,346),34*S(t,346,684)),step:42});
  for(let k=0;k<2;k++){
   const q=a+k*.34,f=(w,z)=>polar(q,w,z),H=(i%2?222:178)-73*k;
   const b=[[...f(106,0),10],[...f(132,46),22-7*k],[...f(141,H*.8),15-4*k],[...f(125,H),.02]];
   shards.leaf(j,b,v,k?C.sea:C.amethyst,k?C.iris:C.snow,6);
   core.band(j,u=>spline(b,u).slice(0,3),u=>11*sin(PI*u),v,'blade',14);
   if(!k)spark.star(j,f(134,H*.89),27)
  }
  const c=r.bone('Brace'+i,j,polar(a,147,94),{rot:t=>[1,9*cos(t*.016+i),51*S(t,d,248+d)],step:47});
  const main=u=>polar(a+(u-.5)*.87,152-24*sin(u*PI),79+37*sin(u*PI));
  shards.pipe(c,main,u=>6*sin(PI*u)+.3,C.iris,9,4);
  halo.band(c,main,8,Z,'line',11);
  for(let k=0;k<2;k++){
   const vp=main(.3+.4*k);
   shards.gem(c,vp,mul(v,8),mul(h,11),[0,0,13],C.snow);
   spark.star(c,vp,24)
  }
 }
 const b=r.bone('Bloom',null,[0,0,44],{scale:t=>.35+.76*S(t,0,151),rot:t=>[5,0,66*S(t,46,396)]});
 for(let i=0;i<6;i++){
  const a=TAU*i/6;
  halo.band(b,u=>polar(a-.13+u*.26,48+133*u,23),u=>16*sin(PI*u),Z,'blade',10)
 }
 spark.star(b,[0,0,67],164);
 r.veil(shards,[[0,.78],[79,.91],[426,.74],[780,0]]);
 r.glow(core,'9d66ff',[[0,.81],[98,.97],[364,.58],[791,0]]);
 r.glow(halo,'91ccff',[[0,.88],[158,.81],[475,0]]);
 r.glow(spark,'dadaff',[[0,.82],[95,.83],[326,0]]);
 r.burst(95,19,675,[0,0,119],['f2f6ff','b881f2','446dce'],{tile:7,speed:181,gravity:380,sizes:[6,15,1],width:159,length:155});
 return r
}
Object.assign(module.exports,{WebStrike:webImpact,FrostCage:frost});
