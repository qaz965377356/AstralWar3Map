// Character equipment stays close to its socket. Relics use their actual
// rarity hue and rank; the silhouette and point count carry the distinction
// even when adjacent drops have nearly the same value on a bright floor.
'use strict';
const {X,Y,Z,O,Mesh,mats:C,TAU,PI,cos,sin,mul,add,sub,polar,abs,spline,anim,min,max,fade,weight,bell}=require('./mesh.cjs');
const {Veil}=require('./vellum.cjs');
function envelope(r,start){
 if(!r.stand)return;
 const a=r.m.Sequences.find(c=>/^birth/i.test(c.Name)),b=r.stand,c=r.m.Sequences.find(c=>/^death/i.test(c.Name));
 if(!a||!c)return;
 const alpha=anim([[a.Interval[0],0],[a.Interval[1],1],[b.Interval[0],1],[b.Interval[1],1],[c.Interval[0],1],[c.Interval[1],0]]);
 for(let i=start;i<r.m.Materials.length;i++)for(let l of r.m.Materials[i].Layers)l.Alpha=alpha
}
function tools(r,name){
 const s=r.m.Materials.length,metal=new Mesh(),gem=new Mesh(),edge=new Veil(),star=new Veil(),glow=new Veil();
 const blade=name.endsWith('Sword'),shield=name.endsWith('Shield'),staff=name.endsWith('Staff');
 const warm=blade||staff,stone=warm?C.red:C.sea;
 for(let sign of [-1,1]){
  let c,axis;
  if(blade){
   c=[[2*sign,0,12,.18],[2*sign,9*sign,18,2.2],[1.6*sign,16*sign,19,3.7],[1*sign,19*sign,29,.1]];
   axis=X;
   const f=u=>[3*sign,(1.6+sin(4*u))*sign*(1-u),18+112*u];
   edge.stroke(r.root,f,u=>.62*sin(PI*u),X,23);glow.stroke(r.root,f,u=>2.6*sin(PI*u),X,18)
  }else if(shield){
   c=[[9,0,-29,.12],[9,17*sign,-6,2.4],[7,22*sign,16,1.9],[6,12*sign,26,.1]];
   axis=X
  }else if(staff){
   c=[[0,0,79,.1],[sign*9,3,97,3.7],[sign*17,1,111,2.5],[sign*14,0,138,.08]];
   axis=Y
  }else{
   c=[[16*sign,-7,119,.02],[51*sign,-7,120,4.3],[62*sign,-7,99,3.5],[49*sign,-6,75,.1]];
   axis=Y
  }
  const b=staff?r.bone('Arc'+sign,r.root,[0,0,88],{rot:(t,u)=>[7*cos(TAU*u),7*sign*sin(TAU*u),0],step:84}):r.root;
  metal.leaf(b,c,axis,stone,C.gold,11);
  const f=u=>spline(c,u).slice(0,3);
  edge.stroke(b,f,u=>1.19*sin(PI*u)**.55,axis,21);
  glow.stroke(b,u=>add(f(u),mul(axis,-2.2)),u=>2.72*sin(PI*u)**.49,axis,18);
  const p=f(.62);star.glint(b,p,5.33)
 }
 const p=blade?[4,0,16]:shield?[10,0,2]:staff?[0,0,116]:[0,-9,104];
 const b=r.bone('Eye',r.root,p,{rot:(t,u)=>[16*cos(TAU*u),7*sin(TAU*u),360*u],step:77});
 gem.gem(b,p,[4,0,0],[0,4,0],[0,0,staff?11:7],staff?C.iris:shield?C.moon:C.gold);
 star.glint(b,p,staff?15:7);
 r.veil(metal,.91,{shade:49});r.veil(gem,.96,{shade:49});
 edge.light(r,'Nib',warm?'fff196':'b9f5ff',.87);
 glow.light(r,'Nib',warm?'ff922b':'407afb',.71);
 star.light(r,'Aster','fff3c1',(t,u)=>.51+.39*cos(u*TAU));envelope(r,s)
}
function loot(r,name){
 const s=r.m.Materials.length,rank=+name.at(-1)||5;
 const color=['','b2ccf0','1aeb5c','248fff','ad38ff','ffa81f','ff333d'][rank];
 const mat=[C.steel,C.steel,C.mint,C.sea,C.amethyst,C.gold,C.ruby][rank];
 const H=name.startsWith('Common')?273:[0,161,208,255,291,332,372][rank];
 const y=H*.69;
 const ring=new Mesh(),coin=new Mesh(),shine=new Veil(),sparks=new Veil(),helix=new Veil();
 const focus=r.bone('Jewel',r.root,[0,0,y],{rot:(t,u)=>[6*cos(TAU*u),7*sin(TAU*u),360*u],
  move:(t,u)=>[0,0,8*cos(TAU*u)],step:82});
 coin.gem(focus,[0,0,y],[7+rank,0,0],[0,7+rank,0],[0,0,19+rank],mat);
 sparks.glint(focus,[0,0,y],15+rank*2);
 for(let i=0;i<rank;i++){
  const a=i*TAU/rank,d=polar(a,1,0),h=polar(a+PI*.5,1,.24);
  const b=r.bone('Seal'+i,r.root,[0,0,y],{rot:(t,u)=>[4*cos(TAU*u+a),0,-360*u],move:(t,u)=>[0,0,6*sin(TAU*u+a)],step:79});
  const base=polar(a,14,y-21);
  const ctrl=[[...base,.1],[...polar(a+.15,22,y-6),5],[...polar(a+.33,25+1.4*rank,y+7),3],[...polar(a+.62,19+rank,y+14+3*rank),.08]];
  ring.leaf(b,ctrl,d,mat,C.gold,8);
  shine.stroke(b,u=>spline(ctrl,u).slice(0,3),u=>2.2*sin(PI*u),h,17);
  const p=polar(a+.5,24+rank,y+13+rank);sparks.glint(b,p,6+rank*.67);
  const t=polar(a,42+rank*6,13);
  coin.gem(r.root,t,mul(h,4),mul(d,8),[0,0,8],mat);
  if(rank>=4&&i%2===0){
   const f=u=>polar(a+.47+u*2.79,(.65+.35*sin(7*u))*(23+5*rank),11+u*(y-11));
   helix.stroke(b,f,u=>5.27*sin(PI*u)**.47,h,24)
  }
 }
 r.veil(ring,.93,{shade:49});r.veil(coin,.96,{shade:49});
 shine.light(r,'Nib','fff5d2',.93);sparks.light(r,'Aster','fff2c8',(t,u)=>.66+.24*sin(TAU*u));
 helix.light(r,'Nib',color,.75);envelope(r,s)
}
module.exports={tools,loot,envelope};

const types={
 Rift:[C.red,'ff6237','ffaa55',3],Ember:[C.flame,'ff5a0f','ffe45c',5],
 Aegis:[C.gold,'e3a14a','fff6b7',4],Gale:[C.mint,'2bd3af','a3f6ff',3],
 Lotus:[C.celadon,'6be6d4','edffca',6],Prism:[C.iris,'788cff','f5e8ff',4],
 Tide:[C.sea,'39a5fc','bbfff2',4],Lunar:[C.amethyst,'ae69ed','fff0bb',5],
 Spring:[C.mint,'30c9c3','ffdb70',5],Fire:[C.ruby,'ff4f1b','ffcf4e',5],
 Frost:[C.moon,'6284ff','bcffff',6],Holy:[C.dawn,'ffd55e','ebffbd',6],
 Star:[C.iris,'4fa3ff','ffe493',4],Shadow:[C.ruby,'b92754','ff8782',4]
};
function accent(r,name){
 const first=r.m.Materials.length,series=Object.keys(types).find(k=>name.startsWith(k))||(/Dragon|Fire/.test(name)?'Fire':/Frost/.test(name)?'Frost':/Holy/.test(name)?'Holy':/Remi/.test(name)?'Shadow':'Star');
 const [mat,color,pale,count]=types[series];
 const spark=name.endsWith('Spark')||name==='GuidingStar',path=name.endsWith('Path'),mantle=name.endsWith('Mantle');
 const spring=name.startsWith('Spring'),orb=name.endsWith('ArcaneOrb'),nova=name.endsWith('Coda');
 const line=name.includes('Slash')||name.endsWith('Cleave');
 const cone=name.endsWith('Cone')||name.endsWith('Thrust');
 const mini=spark||mantle;
 const R=spark?42:orb?69:spring?226:line?140:174,H=spark?39:orb?51:spring?88:nova?144:84;
 const m=new Mesh(),seam=new Veil(),glint=new Veil(),bloom=new Veil(),dye=new Veil();
 const n=line?(name.includes('Cross')?2:1):path||mantle?2:spark?3:count;
 for(let i=0;i<n;i++){
  const a=TAU*i/n+.19,sign=i%2?-1:1;
  const pivot=path?[300,0,17]:mantle?[-17,24*sign,67]:line?[65,0,72]:orb?[0,0,93]:O;
  const b=r.bone('Fleck'+i,r.root,pivot,{
   rot:(t,u)=>path?[6*sign*cos(TAU*u),0,0]:mantle?[8*sign*sin(TAU*u),9*cos(TAU*u),0]:
    cone?[0,4*cos(TAU*u),0]:[0,0,(nova?24:9)*sin(TAU*u+a)],
   move:(t,u)=>[0,0,(mini?4:9)*sin(TAU*u+a)],step:Math.min(88,r.duration*.12)});
  const f=u=>{
   if(path)return [17+567*u,sign*(79-28*sin(PI*u)),11+37*sin(PI*u)];
   if(mantle)return [-16-32*u,sign*(15+34*u+7*sin(PI*u)),76-38*u+17*sin(PI*u)];
   if(line)return add(pivot,polar(-1.45+u*2.8,91,sign*(u-.5)*107+11*sin(PI*u)));
   if(orb)return add(pivot,polar(a+2.1*u,66*sin(PI*u),53*cos(PI*u)));
   if(cone){
    const q=(i/(count-1)-.5)*2;return [24+(name.includes('Breath')?356:name.includes('Lance')?238:201)*u,q*126*u,19+(53+13*cos(5*i))*sin(u*PI)]
   }
   const angle=a+u*(series==='Gale'?1.72:series==='Lotus'?.41:.88)+.15*sin(4*u+i);
   if(series==='Spring')return polar(angle,R-41+16*sin(PI*u),12+H*sin(PI*u));
   if(series==='Aegis')return polar(a+.42*u,R*(.81+.14*u),11+H*u);
   if(series==='Fire'||series==='Frost')return polar(angle,R*(.26+.53*u),4+H*u*1.33);
   return polar(angle,R*(.49+.36*u+.16*sin(PI*u)),9+H*sin(PI*u*.78)*(.94+.23*cos(i*7.1)))
  };
  const norm=orb?polar(a,1,.26):line||path||cone?Z:polar(a,1,.19);
  const width=mini?3.6:spring?6:nova?9:5;
  const ctrl=Array.from({length:7},(_,k)=>[...f(k/6),.08+width*sin(PI*k/6)**.56]);
  if(!path&&!line)m.leaf(b,ctrl,norm,mat,series==='Frost'?C.snow:C.gold,mini?6:9);
  seam.stroke(b,f,u=>(mini?1.1:2.35)*sin(PI*u)**.61,norm,path?28:17);
  bloom.stroke(b,u=>add(f(u),mul(norm,(mini?2:6)*sin(PI*u*3))),u=>width*1.91*sin(PI*u)**.64,line?Y:norm,19);
  for(let j=0;j<(mini?1:3);j++){
   const p=add(f(.43+j*.19),mul(norm,sin(i+5*j)*width*1.8));
   glint.glint(b,p,(mini?5:10)+2*sin(5*i+j));
   if(series==='Spring'||nova)m.globe(b,p,[2,2,4.6],C.moon,5,3)
  }
  if(spring||series==='Fire'||line)dye.grid(b,(u,v)=>add(f(u),mul(norm,(v-.5)*46*sin(PI*u))),16,5)
 }
 const lit=(t,u)=>r.stand?.68+.19*sin(TAU*u):fade(u,0,.15,.46,.86);
 if(m.size)r.veil(m,(t,u)=>lit(t,u)*(spark?.49:.89),{shade:49});
 seam.light(r,'Nib',pale,lit);bloom.light(r,'Nib',color,(t,u)=>.71*lit(t,u));glint.light(r,'Aster',pale,lit);
 dye.light(r,'Foam',color,(t,u)=>lit(t,u)*.57);envelope(r,first)
}
module.exports.accent=accent;
