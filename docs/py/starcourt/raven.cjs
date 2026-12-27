/** 暮翼三处留翎、归羽与合翼。单位为魔兽世界坐标，时间为 ms。 */
'use strict';
const {Mesh,effect,mats:C,PI,TAU,DEG,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,smooth,S,bell,fade,spline,weight}=require('./mesh.cjs');
const violet='a66eff',warm='ffac50',sky='edd4ff';
function feather(mesh,b,ctrl,axis,m=C.amethyst,e=C.iris,n=8){
 // Cutaway barbs break up the smooth closed edges. The crest is slightly
 // offset to leave a wide, dark plane right next to the sharp blade.
 mesh.leaf(b,ctrl,axis,m,e,n);
 const path=u=>spline(ctrl,u).slice(0,3);
 for(const side of [-1,1]){
  const u=side===1?.48:.67,pt=path(u),end=path(.999);
  const W=spline(ctrl,u)[3],normal=unit(cross(sub(end,pt),axis));
  const spur=add(add(pt,mul(normal,side*W*1.43)),mul(sub(end,pt),.44));
  const item=[add(path(u-.13),mul(normal,side*W*.66)),add(pt,mul(axis,W*.34)),spur];
  mesh.sheet(typeof b==='function'?b(u):b,item,e,[.26,.63,.93])
 }
}
function echo(){
 const r=effect('SC_WingEcho',1200,224,261,true,-68);
 // Keep the original 0..1200 window: the anchored W repeats across its seam.
 r.start=0;r.m.Sequences[0].Interval[0]=0;r.m.Sequences[0].Interval[1]=1200;
 const a=new Mesh(),pin=new Mesh(),gold=new Mesh(),pale=new Mesh(),tail=new Mesh();
 const anchor=[-62,-6,69],axis=[0,-.83,.75];
 const base=r.bone('Falcon',null,anchor,{
  rot:(t,u)=>[-30+9*cos(TAU*u),6*sin(TAU*u)-7,10*sin(TAU*u-.5)],
  move:(t,u)=>[5*sin(TAU*u),4*cos(TAU*u),10*sin(TAU*u-1.07)],step:52});
 const root=r.bone('Mantle',base,anchor,{rot:(t,u)=>[3*sin(TAU*u),-13*sin(TAU*u-.64),4*cos(TAU*u-.8)]});

 // Arched upper spar and the short, hooked beak.
 const arc=[[-98,-28,35,.06],[-64,-2,68,21],[-28,23,107,20],[20,51,131,12],[99,73,163,.05]];
 a.leaf(root,arc,axis,C.onyx,C.gold,14);
 const rail=[[-71,-10,73,3.2],[-40,14,110,2.4],[4,44,133,1.62],[40,59,144,.21]];
 a.tube(root,rail,C.iris,9,4);
 gold.band(root,u=>spline(rail,u).slice(0,3),4,axis,'line',16);
 const point=add(anchor,[2,-14,14]);
 pin.gem(root,point,[5,0,21],[15,0,-4],[0,7,0],C.gold);
 pin.gem(root,add(point,[0,-3,3]),[5,0,17],[11,0,-4],[0,7,0],C.onyx);
 pin.gem(root,add(point,[0,-7,5]),[4,0,11],[6,0,-3],[0,4,0],C.iris);
 pale.star(root,add(point,[0,-10,5]),18);
 // Each fan has its own two-stage hinge, plus mixed groups along the quill.
 const contacts=[];
 const ends=[[158,77,165],[148,62,139],[131,42,115],[115,22,87],[99,1,62],[75,-18,41],[49,-35,19],[20,-49,3]];
 for(let i=0;i<ends.length;i++){
  const u=i/7,pt=[-19-43*u,26-35*u,109-50*u],q=ends[i];
  const k=[pt[0]+(q[0]-pt[0])*.47,pt[1]+(q[1]-pt[1])*.42-12,pt[2]+(q[2]-pt[2])*.5-7];
  const joint=r.bone('Quill'+i,root,pt,{
   rot:(t,v)=>[6*cos(TAU*v-i*.23),(4+u*12)*cos(TAU*v-.93-i*.117),(-5-9*u)*sin(TAU*v-i*.24)],step:57});
  const tip=r.bone('Bend'+i,joint,k,{rot:(t,v)=>[-12*cos(TAU*v-i*.19),10*cos(TAU*v-1.61-i*.13),6*sin(TAU*v-i*.25-1)],step:64});
  const bind=t=>t<.36?joint:t<.63?[joint,tip]:tip;
  const w=13-u*3.1;
  const ctrl=[[...pt,2.8],[mix(pt[0],k[0],.5),pt[1]-5,pt[2]-6,w*.91],[...k,w],
    [mix(k[0],q[0],.51),mix(k[1],q[1],.44),mix(k[2],q[2],.49)+3,w*.66],[...q,.05]];
  feather(a,bind,ctrl,axis,i%3===1?C.onyx:C.amethyst,i%3===1?C.snow:C.iris,10);
  contacts.push({bind,ctrl,axis,tip});
  const stroke=v=>add(spline(ctrl,v).slice(0,3),mul(axis,w*.47*sin(PI*v)));
  tail.band(bind,stroke,v=>5.6*sin(PI*v),axis,'blade',16);
  if(i%2===1){
   const here=stroke(.68);
   pin.gem(tip,here,[7,0,0],[0,3,0],[0,0,3],C.dawn);
   gold.star(tip,here,11)
  }
 }
 const pulse=(t,u)=>.58+.22*sin(TAU*u-1.1);
 r.solid(a,1);r.solid(pin,1);
 require('./dusk.cjs').plume(r,contacts);
 r.glow(pale,sky,pulse);r.glow(gold,warm,pulse);r.glow(tail,'994dff',pulse);
 return r
}
// Paths are authored +X from 0 to 600. Feather tips follow after the cut;
// neither offsets the hit nor extends the actual danger lane.
function path(mode){
 const lock=mode==='WingLock',back=mode==='WingReturn',duration=lock?200:back?678:616;
 const r=effect('SC_'+mode,duration,[[-80,-154,-59],[680,154,228]]);
 r.events=lock?[36,73,129,181,199]:[21,54,113,216,411,509];
 const ink=new Mesh(),sun=new Mesh(),haze=new Mesh(),lilac=new Mesh(),hot=new Mesh(),shards=new Mesh();
 const b=r.bone('Thread');
 require('./dusk.cjs').draw(r,lock,false,back);
 const trace=(u,s,z=13)=>[600*u,s*(95-4*sin(PI*u)),z];
 for(const s of [-1,1]){
  const edge=u=>trace(u,s);
  ink.band(b,edge,lock?7:5.7,Z,C.onyx,8,()=>.28);
  lilac.band(b,edge,lock?6.4:9,Z,'line',8);
  const j=r.bone('Needle'+s,b,[1,0,13],{
   rot:t=>[s*(lock?24*(1-S(t,0,193)):19*S(t,48,274)),0,0],
   move:t=>[0,s*(lock?25*(1-S(t,0,169)):6*S(t,7,157)),0],step:41});
  for(let i=0;i<5;i++){
   const x=i*111+14,def=u=>[x+88*u,s*(80-29*u),15+27*u];
   ink.sheet(j,[[x,80*s,15],[x+33,68*s,16],[x+82,50*s,42],[x+25,79*s,20]],C.amethyst,[.11,.54,.99,.34]);
   sun.band(j,def,u=>(lock?7:10)*sin(PI*u),Y,'blade',5)
  }
 }
 if(lock){
  const v=r.bone('Lead',b,[300,0,0],{move:t=>[S(t,0,160)*103,0,0],step:26});
  for(let j=0;j<4;j++){
   const x=34+j*121;
   for(let s of [-1,1])hot.band(v,t=>[x+t*38,(1-t)*29*s,20],6,Z,'blade',5)
  }
  const show=[[0,.62],[55,1],[199,1],[200,0]];
  r.veil(ink,show);r.glow(lilac,violet,show);r.glow(hot,sky,show);r.glow(sun,warm,show);return r
 }
 const sign=back?-1:1;
 const impact=r.bone('Knife',b,[300,0,15],{
  rot:t=>[sign*(S(t,2,101)*32-S(t,111,405)*70),0,0],
  scale:t=>[1,.71+.44*bell(t,53,46)-.63*S(t,64,263),1],step:27});
 for(const s of [-1,1]){
  const path=u=>[600*u,s*35*sin(PI*u),18+8*sin(PI*u*2)];
  ink.band(impact,path,u=>45*sin(PI*u),Z,C.onyx,18,(t,v)=>v*s===1?.55:.98);
  haze.band(impact,path,u=>65*sin(PI*u),Z,'satin',21);
  lilac.band(impact,path,u=>24*sin(PI*u),Z,'line',21);
  sun.band(impact,u=>add(path(u),[0,21*s*sin(PI*u),4]),u=>9*sin(PI*u),Z,'blade',24);
 }
 hot.band(impact,u=>[600*u,15*sign*sin(2*PI*u),25],u=>23*sin(PI*u),Z,'slash',27);
 hot.band(impact,u=>[600*u,0,24],u=>14*sin(PI*u)**.42,Z,'line',20);
 // A string of pieces lifts out of the line in a travelling wave.
 for(let i=0;i<8;i++){
  const s=i%2?1:-1,x=47+i*68,d=i*19;
  const base=[x,34*s,23];
  const leaf=r.bone('Fleck'+i,b,base,{
   move:t=>[75*S(t,d,372+d),s*53*S(t,d,336+d),90*bell(t,186+d,114)-27*S(t,d+274,d+471)],
   scale:t=>.05+.95*S(t,d,79+d)-.94*S(t,d+251,d+416),
   rot:t=>[s*(-10+126*S(t,d,d+286)),29-65*S(t,d,d+268),s*36*sin(t*.008)],step:44});
  shards.leaf(leaf,[[...base,.28],[x-17,42*s,32,8],[x-52,32*s,38,0]],Z,C.amethyst,i%3===0?C.gold:C.iris,5);
  sun.star(leaf,base,9)
 }
 r.veil(ink,[[0,.88],[94,.91],[146,.66],[273,0]]);
 r.veil(shards,[[0,0],[55,.29],[125,.98],[359,.71],[553,0]]);
 r.glow(haze,violet,[[0,.65],[54,.83],[169,.51],[276,0]]);
 r.glow(lilac,back?'ff87dc':'b580ff',[[0,.91],[36,1],[151,.51],[359,0]]);
 r.glow(hot,sky,[[0,.72],[27,.99],[146,0]]);
 r.glow(sun,warm,[[0,.95],[103,.88],[320,.66],[557,0]]);
 r.burst(45,10,451,[292,0,20],['ffedce','d895ff','543f9c'],{width:75,length:393,tile:7,sizes:[4,11,1],speed:214,gravity:368});
 return r
}

module.exports={WingEcho:echo,WingPath:()=>path('WingPath'),WingLock:()=>path('WingLock'),WingReturn:()=>path('WingReturn')};

// Q: a broad front edge, never a full circle. The maximum sweep is ±55°.
function arc(){
 const r=effect('SC_WingArc',690,[[-51,-302,-36],[365,302,167]]);
 const ink=new Mesh(),scar=new Mesh(),wake=new Mesh(),gold=new Mesh(),white=new Mesh(),flecks=new Mesh();
 r.events=[23,70,140,276,444];
 const b=r.bone('Talon',null,[7,0,34],{
  rot:t=>[14*S(t,16,165)-10,-6*sin(t*.012),(-3+8*S(t,2,141)-4*S(t,119,301))],
  scale:t=>[.99+.024*bell(t,58,36)-.35*S(t,114,486),1,1],step:32});
 const tip=(u,w=0,z=0)=>polar((2*u-1)*DEG*55,285+w-38*Math.pow(abs(2*u-1),3),62-32*u+z);
 ink.band(b,u=>tip(u),u=>38*sin(PI*u)**.58,Z,C.onyx,32,(u,k)=>k===1?.77:.23);
 ink.band(b,u=>tip(u,4,5),u=>17*sin(PI*u)**.43,Z,C.amethyst,32,(u,k)=>k===1?.7:.2);
 wake.band(b,u=>tip(u,-11,7),u=>57*sin(PI*u),Z,'satin',32);
 scar.band(b,u=>tip(u,14,10),u=>15*sin(PI*u)**.45,Z,'line',32);
 white.band(b,u=>tip(u,8,11),u=>16*sin(PI*u)**.6,Z,'blade',36);
 gold.band(b,u=>tip(u,-27,14),u=>4*sin(PI*u),Z,'line',27);
 // Off-centred accelerating second cut, travelling along the edge and fading.
 const follow=r.bone('Hollow',b,[0,0,31],{rot:t=>[0,0,-68+126*S(t,0,247)],step:23});
 const edge=u=>polar((2*u-1)*.62,184+43*u,62+19*sin(PI*u));
 scar.band(follow,edge,u=>19*sin(PI*u),Z,'blade',22);
 white.star(follow,edge(.72),32);
 gold.band(follow,u=>add(edge(u),[13,3,7]),u=>4*sin(PI*u),Z,'line',23);
 for(let i=0;i<7;i++){
  const a=(i/6-.5)*1.65,d=16*i,p=polar(a,198,31);
  const j=r.bone('Fang'+i,b,p,{
   rot:t=>[13+30*sin(t*.014+i),14*cos(t*.013+i),30*S(t,d,d+245)],step:42,
   move:t=>polar(a,66*S(t,23+d,290+d),61*bell(t,152+d,114)-17),
   scale:t=>.3+.8*S(t,d,d+69)-1.09*S(t,176+d,453+d)});
  const f=(g,v,h)=>polar(a+g,v,h);
  feather(flecks,j,[[...f(-.04,115,14),.11],[...f(-.17,174,27),13],[...f(-.14,206,40),9],[...f(.025,238,52),.06]],Z,C.onyx,i%2?C.iris:C.gold,6);
  gold.star(j,p,7+i%3*5);
  scar.band(j,t=>f(.02-.14*t,205+24*t,40),8,Z,'slash',7)
 }
 r.veil(ink,[[0,.88],[74,.97],[182,.61],[323,0]]);
 r.veil(flecks,[[0,.56],[85,.92],[271,.82],[477,0]]);
 r.glow(wake,'963bfa',[[0,.58],[71,.94],[249,.42],[421,0]]);
 r.glow(scar,'c882ff',[[0,.91],[73,1],[238,.74],[422,0]]);
 r.glow(gold,warm,[[0,.8],[86,.98],[293,.49],[515,0]]);
 r.glow(white,sky,[[0,.94],[85,.95],[201,0]]);
 r.burst(51,14,506,[213,0,62],['fff1d0','d4b3ff','732ccc'],{tile:6,width:344,length:51,gravity:397,speed:244,sizes:[3,15,1]});
 return r
}
function heart(lock){
 const duration=lock?200:764,r=effect(lock?'SC_WingSeal':'SC_WingHeart',duration,169,237);
 r.events=lock?[45,92,152,198]:[52,93,128,227,436,620];
 const field=new Mesh(),body=new Mesh(),gold=new Mesh(),crown=new Mesh(),frost=new Mesh();
 const b=r.bone('Nest');
 for(let k=0;k<3;k++){
  const a=TAU*(k+.5)/3;
  const l=r.bone('Gather'+k,b,O,{
   rot:t=>[0,0,lock?25*(1-S(t,2,167)):26*S(t,10,317)+12*S(t,177,531)],step:25});
  const f=(u,dz=0)=>polar(a+(u-.5)*1.93,95.3,13+dz);
  field.band(l,u=>f(u),u=>5*sin(u*PI)**.41,Z,C.onyx,12,(u,k)=>k===1?.24:.79);
  gold.band(l,u=>f(u,3),u=>5.8*sin(u*PI)**.25,Z,'line',12);
  const p=polar(a,94,18),h=polar(a+PI/2,7,0);
  field.gem(l,p,h,polar(a,10,0),[0,0,9],C.gold);frost.star(l,p,14);
  if(lock){
   const arrow=r.bone('Spur'+k,l,[0,0,10],{move:t=>polar(a,-13*S(t,0,198),0),step:24});
   for(const s of [-1,1])crown.band(arrow,u=>polar(a+.38*(1-u)*s,47+33*(1-u),18),6,Z,'line',6)
  }else{
   // A half-open three-pointed crown. Leave sight-lines through the caster.
   const p=polar(a,62,18),j=r.bone('Diadem'+k,l,p,{
    rot:t=>[0,0,27*S(t,28,216)],move:t=>polar(a,-33*S(t,26,285),31*S(t,0,141)+72*S(t,228,532)),
    scale:t=>.58+.46*S(t,0,91)-1.01*S(t,225,579),step:41});
   for(let i=0;i<3;i++){
    const y=(i-1)*.37,z=i===1?149:94;
    const ctrl=[[...p,1],[...polar(a+.11+y*.35,65,48),10],[...polar(a+.36+y*.74,76,z*.68),14],[...polar(a+.39+y,80,z),.05]];
    feather(body,j,ctrl,polar(a,1,.49),C.amethyst,i===1?C.gold:C.iris,6);
    const edge=u=>spline(ctrl,u).slice(0,3);
    crown.band(j,edge,u=>10*sin(u*PI),polar(a,1,.44),'blade',14);
    frost.star(j,edge(.85),12)
   }
  }
 }
 const env=lock?[[0,.73],[66,1],[198,1],[200,0]]:[[0,.9],[72,.96],[212,.76],[406,0]];
 r.veil(field,env);r.glow(gold,warm,env);
 if(!lock)r.veil(body,[[0,.78],[83,.92],[253,.78],[537,0]]);
 r.glow(crown,'c084ff',lock?env:[[0,.69],[131,.95],[299,.75],[568,0]]);
 r.glow(frost,sky,lock?env:[[0,.91],[66,1],[297,.61],[551,0]]);
 if(!lock)require('./dusk.cjs').flock(r);
 if(!lock)r.burst(64,12,567,[0,0,82],['ffb948','dc86ff','2b1656'],{tile:6,sizes:[5,12,1],width:103,length:103,speed:185,gravity:312});
 return r
}
// E: articulated vanes pivot round the shoulders and hold for the buff window.
function ward(){
 const r=effect('SC_SoulWard',2000,163,247);
 const feathers=new Mesh(),lace=new Mesh(),gold=new Mesh(),plate=new Mesh();
 r.events=[51,112,217,311,489,821,1563,1793,1972];
 for(const s of [-1,1]){
  const side=r.bone('Cowl'+s,null,[-42,0,61],{rot:t=>[
    s*(-13+10*S(t,43,299)+7*cos(t*.009)),
    -19+21*S(t,51,306)+6*sin(t*.006),s*(48*(1-S(t,14,260))-11*bell(t,299,89)+24*S(t,1511,1902))],
    move:t=>[0,0,9*sin(t*.008)+23*S(t,1428,1945)],step:54});
  for(let i=0;i<7;i++){
   const angle=s*(PI-.39-i*.356),d=i*18;
   const p=polar(angle,73,36+i*6),q=polar(angle-.63*s,81,118+9*i);
   const b=r.bone('Petal'+(s+2)+i,side,p,{rot:t=>[9*sin(t*.009+i),4*cos(t*.011+i),
    s*(-30+41*S(t,d,d+220)-9*S(t,217+d,377+d)-15*S(t,1502+d,1810+d))],
    scale:t=>.17+.83*S(t,d,d+214)-.92*S(t,1592+d,1865+d),step:72});
   const ctrl=[[...p,1],[...polar(angle-.10*s,98,61+i*5),15],[...polar(angle-.31*s,97,94+i*6),17],[...q,.08]];
   const ax=polar(angle,1,.69);
   feather(feathers,b,ctrl,ax,i%2?C.onyx:C.amethyst,i===3?C.gold:C.iris,8);
   const path=u=>spline(ctrl,u).slice(0,3);
   lace.band(b,path,u=>12*sin(u*PI),ax,'blade',14);
   if(i%2===1){
    const v=path(.7);
    plate.gem(b,v,[4,0,0],[0,4,0],[0,0,9],C.dawn);
    gold.star(b,v,14)
   }
  }
 }
 const env=t=>S(t,0,84)*(1-S(t,1730,1986));
 r.veil(feathers,t=>env(t)*(.68+.16*bell(t,217,129)+.08*sin(.012*t)),{step:47});
 r.veil(plate,env);r.glow(lace,'a461fb',t=>env(t)*(.58+.17*cos(t*.009)));
 r.glow(gold,warm,t=>env(t)*(.71+.18*cos(t*.014)));
 return r
}
Object.assign(module.exports,{WingArc:arc,WingHeart:()=>heart(false),WingSeal:()=>heart(true),SoulWard:ward});
