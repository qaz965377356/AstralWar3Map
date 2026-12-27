/** 弥萝：漆框、青瓷、悬棋和红缨。图案由切面而非整套平面贴片构成。 */
'use strict';
const {PI,sin,cos,abs,min,max,TAU,O,X,Y,Z,add,sub,mul,polar,S,bell,fade,spline,weight,
 Mesh,effect,mats:C,palette,pen}=require('./mesh.cjs');

function palace(){
 const r=effect('SC_SoulLantern',6000,127,186,true);
 const body=new Mesh(),tiles=new Mesh(),jade=new Mesh(),gold=new Mesh(),silk=new Mesh();
 const drift=r.bone('Bail',null,[0,0,130],{
  move:(t,u)=>[3.8*sin(TAU*2*u),1.8*sin(TAU*3*u),6.2*sin(3*TAU*u)-3.7*cos(TAU*2*u)],
  rot:(t,u)=>[6*sin(3*TAU*u),9*cos(2*TAU*u),90*u*4],step:112});
 const flame=r.bone('Flame',drift,[0,0,72],{rot:(t,u)=>[0,0,-720*u],scale:(t,u)=>.91+.08*cos(TAU*7*u)+.036*sin(TAU*11*u),step:88});
 const parts=8;
 for(let i=0;i<parts;i++){
  const a=TAU*i/parts,d=TAU/parts;
  const p=(f,w,z)=>polar(a+f*d,w,z);
  const panel=(a,b,w1,h1,w2,h2,c,values)=>body.sheet(drift,
   [p(a,w1,h1),p(b,w1,h1),p(b,w2,h2),p(a,w2,h2)],c,values);
  panel(0,1,20,34,30,78,C.ink,[.12,.6,.7,.15]);
  panel(0,1,30,78,27,101,C.ink,[.18,.51,.9,.45]);
  panel(.086,.914,21.2,39,31.6,78,C.celadon,[.29,.7,.9,.44]);
  panel(.086,.914,31.6,78,28.3,96,C.celadon,[.44,.93,.51,.21]);
  body.sheet(drift,[p(.5,23.4,43),p(.78,32.8,73),p(.5,30.8,93),p(.21,32.8,73)],C.mint,[.92,.5,.99,.73]);
  const strut=[[20.2,35,1.6],[24,49,1.3],[31,78,1.8],[28.8,99,1.35]].map(([w,z,k])=>[...p(0,w,z),k]);
  body.tube(drift,strut,C.gold,7,5);
  // Scalloped eaves. Peaks are extended in every other direction.
  const ridge=i%2?109:118,second=i%2?118:109;
  const lip=[p(0,43,ridge),p(.5,40,103),p(1,43,second)];
  for(let k=0;k<2;k++){
   body.sheet(drift,[lip[k],lip[k+1],p((k+1)*.5,9,131),p(k*.5,9,131)],k?C.ink:C.celadon,k?[.37,.55,.18,.74]:[.27,.42,.61,.38]);
   body.sheet(drift,[lip[k],lip[k+1],p((k+1)*.5,32,98),p(k*.5,32,98)],C.ink,[.68,.24,.18,.34]);
   body.sheet(drift,[lip[k],lip[k+1],add(lip[k+1],[0,0,-2.6]),add(lip[k],[0,0,-2.6])],C.gold,[1,.76,.21,.61]);
  }
  body.tube(drift,[[...p(0,5,133),1.5],[...p(0,22,115),1.1],[...lip[0],.24]],C.gold,5,4);
  panel(0,1,10,21,25,35,C.ink,[.24,.74,.58,.81]);
  panel(0,1,25,35,23,39,C.gold,[.54,.18,.97,.85]);
  panel(0,1,32,97,33,102,C.gold,[.27,.59,1,.84]);
  if(i%2===0){
   const pivot=p(0,22,37);
   const b=r.bone('SilkCord'+i,drift,pivot,{rot:(t,u)=>[15*sin(4*TAU*u+a),21*cos(3*TAU*u+a),12*sin(TAU*u)],step:124});
   tiles.tube(b,[[...pivot,.83],[...p(0,24,24),.7],[...p(0,25,14),.71]],C.red,3,4);
   tiles.gem(b,p(0,25,15),[2.4,0,0],[0,2.4,0],[0,0,4],C.gold);
   tiles.gem(b,p(0,25,9),[2.4,0,0],[0,2.4,0],[0,0,6],C.red);
   gold.star(b,p(0,25,15),5)
  }
  jade.disc(drift,p(.5,30,72),12,33,'dot',polar(a+d/2+PI/2,1,0),Z)
 }
 body.gem(drift,[0,0,24],[13,0,0],[0,13,0],[0,0,17],C.gold);
 body.gem(drift,[0,0,137],[8,0,0],[0,8,0],[0,0,12],C.dawn);
 body.pipe(drift,u=>[10*cos(u*TAU),0,149+12*sin(u*TAU)],1.35,C.gold,16,5);
 gold.star(drift,[0,0,137],14);
 body.globe(drift,[0,0,96],[28,28,4],C.ink,8,3);
 for(const s of [-1,1]){
  jade.disc(flame,[0,0,72],64,63,'dot',s===1?X:Y,Z)
 }
 // Four board pieces beat independently but always point to the cardinal exits.
 for(let i=0;i<4;i++){
  const a=i*PI/2,g=polar(a,1,0),h=polar(a+PI/2,1,0),p=polar(a,70,75);
  const b=r.bone('Chess'+i,null,p,{
   rot:(t,u)=>[7*cos(i+TAU*2*u),8*sin(i+3*TAU*u),13*sin(2*TAU*u+a)],
   move:(t,u)=>add(mul(g,5*cos(2*TAU*u+a)),[0,0,10*sin(3*TAU*u+a)]),step:105});
  const rim=mul(h,12),depth=mul(g,6);
  tiles.gem(b,p,rim,[0,0,21],depth,C.gold);
  for(const s of [-1,1]){
   const face=add(p,mul(g,6.4*s));
   tiles.gem(b,face,mul(h,9),[0,0,17],mul(g,1.7),C.ink);
   tiles.gem(b,add(face,mul(g,1.8*s)),mul(h,5),[0,0,10],mul(g,1.1),C.mint);
   jade.star(b,add(face,mul(g,3*s)),10)
  }
  const trail=r.bone('Ribbon'+i,b,p,{rot:(t,u)=>[13*cos(4*TAU*u+i),10*sin(TAU*3*u+a),8*sin(3*TAU*u+a)],step:126});
  const m=u=>add(polar(a+u*.92,69-u*37,75-5*u+13*sin(u*PI)),mul(h,14*sin(PI*u)));
  const span=u=>u<.26?b:u>.6?trail:[b,trail];
   const facing=u=>add(g,[0,0,.28+.58*u]);
   tiles.band(span,m,u=>6.9*sin(PI*u)**.79,facing,C.celadon,16,(u,s)=>s>0?.92:.25);
   jade.band(span,m,u=>4*sin(PI*u),facing,'line',16);
   gold.band(span,u=>add(m(u),[0,0,6*sin(u*PI)]),1.4,facing,'line',16);
  const end=u=>add(polar(a-u*.34,70+21*u,70-36*u),mul(h,-8*sin(u*PI)));
  silk.band(trail,end,u=>3*sin(PI*u),h,C.red,11,(u,s)=>s>0?.59:.99);
  gold.star(trail,end(.9),6)
 }
 const pulse=(t,u)=>.74+.22*cos(TAU*5*u);
 r.solid(body,1);r.solid(tiles,1);r.solid(silk,1);
 require('./dusk.cjs').moths(r,drift);
 r.glow(jade,'47ffd2',pulse,{step:121});r.glow(gold,'ffc75e',pulse,{step:121});
 return r
}

function lineShape(r,dim=false){
 const frame=new Mesh(),teal=new Mesh(),gold=new Mesh(),ivory=new Mesh();
 const duration=r.duration;
 const s=r.bone('Span');
 // Absolute x=600 is part of pathFx's aim contract, including its pitched terrain fit.
 for(const side of [-1,1]){
  const seam=u=>[600*u,side*(dim?92:96),13];
  frame.band(s,seam,dim?8.2:5,Z,C.ink,3,(t,i)=>i<0?.04:.28);
  teal.band(s,seam,dim?7.6:6.7,Z,'line',4);
  for(let i=0;i<7;i++){
   const f=(i+.13)/7,v=(i+.63)/7;
   const p=u=>[600*(f+u*(v-f)),side*(87-2*sin(PI*u)),16];
   gold.band(s,p,u=>(dim?4.2:5)*sin(PI*u),Z,'blade',5);
  }
 }
 for(const x of [56,268,481,567]){
  const i=x%3;
  const act=r.bone('Tab'+x,s,[x,0,14],{
   scale:t=>[1,dim?.3+.7*S(t,0,143):.68+.32*S(t,0,48)-.59*S(t,119+i*8,348),1],
   move:t=>[dim?7*(1-S(t,0,135)):0,0,dim?13*(1-S(t,5,158)):38*S(t,46,315)],
   step:30});
  for(const sign of [-1,1]){
   const p=[x,sign*82,17];
   frame.gem(act,p,[11,0,0],[0,10,0],[0,0,6],C.gold);
   ivory.star(act,add(p,[0,0,4]),dim?9:20);
  }
 }
 const p=new Mesh(),jasper=new Mesh();
 for(let i=0;i<2;i++){
  const side=2*i-1,v=[548,side*79,15];
  const joint=r.bone('Latch'+i,s,v,{
   rot:t=>[side*(dim?56-19*S(t,4,175):35+41*S(t,16,174)),0,0],
   move:t=>[dim?-34*(1-S(t,5,142)):18*S(t,0,200),side*(dim?14*(1-S(t,0,148)):0),0],
   scale:t=>dim?(.39+.61*S(t,0,97)):1-.87*S(t,121,368),
   step:27
  });
  const rel=(a,b,c)=>add(v,[a,side*b,c]);
  frame.sheet(joint,[rel(-17,0,0),rel(7,0,67),rel(25,0,99),rel(11,0,31),rel(14,0,6)],C.ink,[.22,.42,.7,.37,.21]);
  frame.gem(joint,rel(0,0,33),[11,0,0],[0,5,0],[0,0,32],C.gold);
  p.band(joint,u=>rel(2+29*u,0,3+97*u),6,Y,'blade',5);
  gold.star(joint,rel(22,0,94),dim?17:25);
  // Two strokes near the end form a closing chess gate.
  jasper.band(joint,u=>[515+52*u,side*(61-52*u),20+15*u],dim?6:11,Z,'blade',5)
 }
 const close=t=>dim?(.42+.58*S(t,0,66))*(1-S(t,194,duration)):
   (1-S(t,20,324))*.81;
 r.veil(frame,close,{shade:49,priority:0});
 r.glow(teal,'3ddec3',close);r.glow(gold,'ffa731',close);
 r.glow(ivory,'fff3b6',close);r.glow(p,'72e7f2',close);r.glow(jasper,'ffe393',close);
 return s
}
function lock(){
 const r=effect('SC_LampLock',200,[[-30,-135,-30],[633,135,142]]);
 r.events=[36,72,106,144,181,198];
 const b=lineShape(r,true);
 require('./dusk.cjs').draw(r,true,true);
 const axial=new Mesh(),pearl=new Mesh();
 axial.band(b,u=>[600*u,0,14],7,Z,'line',4);
 for(let i=0;i<4;i++){
  const t=r.bone('Slide'+i,b,O,{move:u=>[84*S(u,0,166),0,0],step:25});
  const x=59+113*i;
  for(const sign of [-1,1])pearl.band(t,u=>[x+21*u,sign*21*(1-u),19],4.1,Z,'blade',3)
 }
 r.glow(axial,'77ebdb',[[0,.79],[89,.76],[169,1],[198,1],[200,0]]);
 r.glow(pearl,'fde199',[[0,.38],[106,.8],[178,.97],[198,.97],[200,0]]);
 return r
}
function ray(){
 const r=effect('SC_LampPath',620,[[-50,-119,-30],[647,119,212]]);
 r.events=[12,37,64,95,146,199,297,518];
 const s=lineShape(r),edge=new Mesh(),back=new Mesh(),gold=new Mesh(),white=new Mesh(),grain=new Mesh();
 const h=r.bone('Blade',s,O,{scale:t=>[1,.24+.59*S(t,0,39)-.58*S(t,52,186)+.21*bell(t,209,46)-.23*S(t,220,341),1],step:31});
 require('./dusk.cjs').draw(r,false,true);
 require('./lance.cjs').brightSpine(r,h,back,edge,gold,white);
 // The soft spread occupies the space outside the keel. Its peak recedes
 // before the ceramic fins, leaving a short, colored afterimage.
 for(const side of [-1,1]){
  const lane=u=>[600*u,side*54*sin(PI*u),20+8*sin(PI*u)];
  edge.band(h,lane,u=>21*sin(PI*u),Z,'satin',24);
  gold.band(h,u=>[600*u,side*67*sin(PI*u),18],u=>6*sin(PI*u),Z,'blade',26)
 }
 white.band(h,u=>[600*u,0,32],u=>2+11*sin(PI*u),Z,'line',18);
 const rise=new Mesh();
 for(let j=0;j<6;j++){
  const x=51+j*96,side=j%2?-1:1;
  const b=r.bone('Turn'+j,s,[x,side*55,21],{rot:t=>[0,147*S(t,43+13*j,440+j*20),side*47*S(t,0,445)],
   move:t=>[23*S(t,0,360),0,72*S(t,23+j*17,414+j*16)],scale:t=>.09+.98*bell(t,158+20*j,104),step:52});
  rise.gem(b,[x,side*55,21],[13,0,0],[0,8,0],[0,0,23],j%2?C.dawn:C.celadon);
  grain.star(b,[x,side*55,39],14)
 }
 r.veil(back,[[0,.86],[39,.96],[119,.88],[206,.52],[304,0]],{shade:49});
 r.glow(edge,'15f0bc',[[0,.69],[28,.9],[68,.17],[119,.34],[269,0]]);
 r.glow(gold,'ffb337',[[0,.92],[36,.99],[84,.34],[160,.75],[315,.27],[414,0]]);
 r.glow(white,'fff6bb',[[0,1],[28,.97],[67,.14],[146,.35],[222,0]]);
 r.veil(rise,[[0,0],[93,.85],[261,1],[534,0]]);
 r.glow(grain,'a8ffdb',[[0,0],[108,.9],[331,.83],[558,0]]);
 r.burst(54,7,410,[341,0,29],['ccffe5','60eac7','6287c8'],{tile:6,sizes:[6,13,1],speed:146,latitude:50,width:60,length:402});
 return r
}

function mark(){
 const r=effect('SC_LampMark',806,158,173);
 const root=r.bone('Token',null,O,{rot:t=>[0,0,-45+47*S(t,0,486)]});
 const arc=new Mesh(),foil=new Mesh(),caps=new Mesh(),tints=new Mesh(),under=new Mesh();
 for(let i=0;i<4;i++){
  const a=i*PI/2;
  const path=u=>polar(a+u*1.25,98,7);
  const body=r.bone('Corner'+i,root,O,{scale:t=>.966+.034*S(t,0,71)-.27*S(t,321,661)});
  under.band(body,path,u=>4+3.7*sin(PI*u),Z,C.ink,14,(u,k)=>k===1?.14:.53);
  arc.band(body,path,5.8,Z,'line',15);
  foil.band(body,u=>polar(a+1.19*u+.05,90-13*sin(PI*u),10),u=>3.4*sin(PI*u),Z,'blade',17);
  const lock=r.bone('Flip'+i,root,polar(a,84,9),{
   move:t=>[0,0,27*bell(t,139+i*15,106)+6],rot:t=>[90*S(t,0,264),0,a*180/PI+35*S(t,175,581)],step:43});
  caps.gem(lock,polar(a,84,9),[9,0,0],[0,6,0],[0,0,12],C.gold);
  tints.star(lock,polar(a,84,14),15);
  for(let k=0;k<3;k++){
   const v=i*PI/2+k*.16,layer=r.bone('Twist'+i+k,root,O,{rot:t=>[0,0,44*S(t,0,356+58*k)],scale:t=>.44+.65*S(t,0,175+k*48)-.27*S(t,226,588),step:64});
   const f=u=>polar(v+u*1.4,16+u*(47+8*k),21+47*u-26*u*u+7*sin(5*u));
   arc.band(layer,f,u=>(6+2*k)*sin(PI*u),Z,'satin',15);
   if(!k)foil.band(layer,f,1.45,Y,'line',16)
  }
 }
 const env=t=>(.84+.15*bell(t,66,57))*(1-S(t,262,679));
 r.veil(under,env);r.glow(arc,'30ebd6',env);r.glow(foil,'ffbd51',env);
 r.veil(caps,env);r.glow(tints,'fff1a2',env);
 r.burst(29,14,491,[0,0,16],['fff0b3','5cfdcb','0d657b'],{speed:192,tile:6,width:42,length:42,gravity:311,sizes:[4,9,1]});
 return r
}
function bridge(){
 const r=effect('SC_LampTransfer',525,[[-24,-94,-22],[620,94,198]]);
 const light=new Mesh(),sun=new Mesh(),pearl=new Mesh();
 const chain=Array.from({length:11},(_,j)=>r.bone('Loom'+j,null,[j*60,0,5],{
  move:t=>[0,16*sin(t*.014-j*.48)*sin(j*PI/10),sin(j*PI/10)*88*bell(t,j*17+78,142)],step:34
 }));
 for(const s of [-1,1]){
  const f=u=>[600*u,27*s*sin(PI*u),24+39*sin(u*PI)];
  light.band(u=>weight(chain,u),f,u=>12*sin(PI*u),Z,'satin',42);
  sun.band(u=>weight(chain,u),f,u=>3.4*sin(PI*u),Y,'line',30);
  for(let j=1;j<10;j+=2)pearl.star(chain[j],f(j/10),11)
 }
  const link=new Mesh();
 for(const s of [-1,1]){
  const shape=u=>[600*u,s*21*sin(PI*u),24+39*sin(u*PI),.05+6*sin(PI*u),.04+9*sin(PI*u),u*6*s];
  require('./lance.cjs').prism(link,u=>weight(chain,u),shape,[C.gold,C.ink,C.mint,C.ink,C.ink,C.celadon,C.mint],21)
 }
 const env=t=>S(t,0,62)*(1-S(t,146,463));
 r.veil(link,t=>env(t)*.81);
 r.glow(light,'30d0b2',env);r.glow(sun,'ffc346',env);r.glow(pearl,'ffd390',env);
 return r
}
function bloom(){
 const r=effect('SC_LampBloom',924,337,315);
 const fan=new Mesh(),top=new Mesh(),shine=new Mesh(),mist=new Mesh(),stars=new Mesh();
 for(let i=0;i<8;i++){
  const a=i*TAU/8,d=polar(a,1,0),h=polar(a+PI/2,1,0);
  const arm=r.bone('Blossom'+i,null,O,{rot:t=>[0,0,-24+73*S(t,0,841)],
   move:t=>[0,0,47*S(t,0,306)+61*S(t,265,845)],
   scale:t=>.22+.93*S(t,0,173)-.14*S(t,251,499)-.75*S(t,466,919),step:44});
  const path=u=>polar(a+.47*u,35+192*u,86+99*sin(PI*u)-58*u);
  const ctrl=Array.from({length:7},(_,j)=>[...path(j/6),37*sin(j*PI/6)]);
  fan.leaf(arm,ctrl,h,i%2?C.celadon:C.ink,C.gold,10);
  shine.band(arm,u=>add(path(u),mul(h,5)),u=>12*sin(PI*u),h,'blade',19);
  const p=polar(a+.28,138,108);
  const b=r.bone('Drop'+i,null,p,{
   rot:t=>[37*sin(t*.008+i),0,240*S(t,15,720)],
   move:t=>[0,0,117*bell(t,300+12*i,202)-83],scale:t=>.09+.92*bell(t,323+15*i,164),step:51
  });
  top.gem(b,p,mul(h,19),mul(d,9),[0,0,44],C.gold);
  stars.star(b,add(p,[0,0,33]),34)
 }
 const heart=r.bone('Axis',null,O,{scale:t=>[1,1,.07+.99*S(t,0,127)-1.05*S(t,260,709)]});
 for(let i=0;i<4;i++)mist.band(heart,u=>polar(i*PI/2+4*u,35+22*sin(PI*u),12+233*u),u=>34*sin(u*PI),polar(i*PI/2+.66,1,0),'satin',25);
 const env=t=>S(t,0,74)*(1-S(t,311,802));
 r.veil(fan,env,{shade:49});r.veil(top,env,{shade:49});r.glow(shine,'5afec9',env);r.glow(mist,'f8b646',env);r.glow(stars,'fffdaa',env);
 require('./dusk.cjs').festival(r);
 r.burst(139,27,627,[0,0,133],['ffedb3','6bf8cb','10728c'],{tile:7,speed:268,width:108,length:108,gravity:492,sizes:[9,18,3]});
 return r
}
module.exports={SoulLantern:palace,LampLock:lock,LampPath:ray,LampMark:mark,LampBloom:bloom,LampTransfer:bridge};
