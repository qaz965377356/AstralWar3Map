// Two original sentinels for the existing encounter slots. Model orientation
// is local +X. Each faction's telegraph uses its weapon's material palette.
'use strict';
const {O,X,Y,Z,PI,TAU,Mesh,mats:C,effect,polar,add,sub,mul,unit,cross,min,max,sin,cos,spline,S,fade,sat,abs,weight,bell,quat,F,U,samples,anim,bounds,mix}=require('./mesh.cjs');
const {Veil,ease}=require('./vellum.cjs');
function sovereign(final){
 const name=final?'MeridianRegent':'CinderMarshal';
 const r=effect('SC_'+name,2200,335,340,true,-61),m=r.m;
 const shell=new Mesh(),mail=new Mesh(),gem=new Mesh(),cloth=new Mesh(),veins=new Veil(),fire=new Veil(),stars=new Veil(),light=new Veil();
 const hit=final?550:800;
 const intervals=[['Stand',0,2200],['Walk',2300,3100],['Attack',3200,3200+hit+540],
  ['Spell',4700,5920],['Spell Slam',6000,7700],['Death',7800,9480],['Portrait',9600,11800]];
 const ext=bounds([-312,-282,-51],[329,282,349]);
 m.Sequences=intervals.map(([Name,a,b])=>({Name,Interval:U([a,b]),MoveSpeed:Name==='Walk'?205:0,NonLooping:/^(Attack|Death|Spell)/.test(Name),Rarity:0,...ext}));
 const test=(clip,t,u)=>{
  const walking=clip==='Walk',casting=clip.startsWith('Spell'),smash=clip==='Spell Slam',attack=clip==='Attack',death=clip==='Death';
  const at=attack?hit:smash?1134:793;
  const lift=(attack||casting)?fade(t,0,at-297,at-221,at-1):0;
  const strike=attack||casting?fade(t,at-195,at,at+61,at+513):0;
  const fall=death?S(u,.009,.61):0;
  return {u,t,w:walking?sin(TAU*u):0,g:walking?cos(TAU*u):0,walk:walking,
   idle:cos(TAU*u),cast:casting?1:0,smash:smash?1:0,a:attack?1:0,
   ready:lift,hit:strike,power:casting?fade(t,0,at*.56,at+42,at+404):0,
   fall,death:death?S(u,.31,.92):0,at}
 };
 const frames=(fn,kind='',step=101)=>{
  const keys=[];
  for(let [clip,a,b]of intervals){
   const strike=clip==='Attack'?hit:clip==='Spell Slam'?1134:clip==='Spell'?793:0;
   const points=samples(a,b,(t,u)=>fn(test(clip,t-a,u)),strike?min(step,72):clip==='Walk'?min(step,67):step,
    strike?[-217,-123,-59,-24,0,28,79,173,309].map(t=>a+strike+t):[]);
   for(let [t,v]of points)keys.push([t,kind==='r'?quat(...v):v])
  }
  return anim(keys)
 };
 const bone=(id,parent,p,rot,move,scale)=>{
  const b=r.bone(id,parent,p),q=m.Nodes[b];
  if(rot)q.Rotation=frames(rot,'r');
  if(move)q.Translation=frames(move);
  if(scale)q.Scaling=frames(scale);
  return b
 };
 const root=bone('Anchor',null,O,null,null,q=>{const v=1-.99*S(q.death,.36,.96);return [v,v,v]});
 const waist=bone('Hips',root,[0,0,84],q=>[3*q.w,-6*q.ready+5*q.hit-61*q.fall,6*q.w+13*q.ready-9*q.hit],
  q=>[-19*q.fall,3*q.g,(final?11+5*q.idle:3.7*q.idle)+(q.walk?2.2*(1-q.g*q.g):0)+7*q.ready-8*q.hit-52*q.fall]);
 const chest=bone('Thorax',waist,[0,0,105],q=>[4*q.w+7*q.ready-8*q.hit,2*q.idle-12*q.ready+17*q.hit-12*q.power,-12*q.w+21*q.ready-23*q.hit]);
 const head=bone('Crown',chest,[7,0,153],q=>[-3*q.w,4*sin(TAU*q.u+.53)+6*q.ready+11*q.hit-11*q.power,4*q.w-17*q.ready+17*q.hit+4*sin(TAU*q.u)]);
 const trim=C.gold,deep=final?C.ink:C.onyx,cold=final?C.iris:C.ruby,hot=final?C.moon:C.flame,pale=final?C.amethyst:C.red;
 // Continuous curved profiles. A half-phase offset on alternate folds catches
 // highlights on the turned cheek, folded cloth and bevels of the greaves.
 function form(mesh,b,rings,color,n=12,fold=.07,phase=0){
  const start=mesh.size;
  for(let j=0;j<rings.length;j++){
   const [x,y,z,a,w,l=.71,cv=0]=rings[j];
   for(let i=0;i<n;i++){
    const v=TAU*(i+.5)/n+phase,rr=1+fold*cos(v*3);
    const pos=[x+a*rr*cos(v),y+w*rr*sin(v),z+cv*cos(v)];
    mesh.color(pos,b,Array.isArray(color)?color[j]:color,sat(l+.16*cos(v+.78)+.045*sin(5*v+phase)))
   }
   if(j)for(let i=0;i<n;i++){
    const k=start+n*j+i,v=start+n*j+(i+1)%n;
    mesh.quad(k-n,v-n,v,k)
   }
  }
 }
 const leaf=(mesh,b,points,axis,c,edge,n=6)=>mesh.leaf(b,points,axis,c,edge,n);
 const line=(b,pts,w,axis=Y,h=veins,N=13)=>h.stroke(b,u=>spline(pts,u).slice(0,3),u=>w*sin(PI*u)**.68,axis,N);
 const inlay=(b,pts,w=.86,col=trim,n=9)=>mail.pipe(b,u=>spline(pts,u).slice(0,3),u=>w*sin(PI*u)**.38,col,n,5);
 // A high-waisted torso with a layered breastplate and a sternum jewel.
 form(shell,chest,[[0,0,85,3,6],[0,0,93,16,21,.29],[0,0,113,18,25,.66],[1,0,128,24,39,.34],
  [0,0,142,24,42,.88],[0,0,151,15,26,.42],[3,0,158,9,11,.37],[4,0,161,3,3]],deep,14);
 form(mail,waist,[[0,0,85,18,25,.22],[0,0,90,22,29,.75],[0,0,99,21,26,.39],[0,0,101,20,25,.94]],trim,12);
 form(shell,waist,[[0,0,90,22,30,.19],[0,0,93,22,30,.44],[0,0,98,22,27,.72]],cold,12);
 gem.gem(waist,[23,0,94],[4,0,0],[0,9,0],[0,0,9],trim);
 gem.gem(waist,[26,0,94],[3,0,0],[0,6,0],[0,0,6],hot);
 for(let j=0;j<2;j++){
  const z=108+j*13;
  for(let s of [-1,1]){
   const c=[[19,0,z-4,1],[23,s*10,z,5],[16,s*19,z+4,8],[6,s*29,z+13,.1]];
   leaf(shell,chest,c,X,deep,trim);inlay(chest,c,1.1,trim,7)
  }
 }
 const eye=[29,0,132];
 gem.gem(chest,eye,[6,0,0],[0,15,0],[0,0,23],trim);
 gem.gem(chest,[33,0,132],[5,0,0],[0,12,0],[0,0,19],cold);
 gem.gem(chest,[36,0,132],[3,0,0],[0,6,0],[0,0,13],hot);
 stars.glint(chest,[39,0,135],13);
 for(const s of [-1,1]){
  const p=[[24,s*3,123,1],[26,s*16,136,7],[13,s*28,145,11],[-3,s*45,163,.1]];
  leaf(shell,chest,p,X,cold,trim,9);line(chest,p,2.4,Z);
  // Shoulder and arm transforms are about the real articulations, leaving
  // the weapon visible even during the overhead wind-up.
  const arm=bone('Arm'+s,chest,[2,s*39,143],q=>{
   const main=s<0,wind=main?(final?-104:-121):-35;
   return [s*(14+4*q.idle+31*q.power+11*q.ready),-11+13*s*q.w+wind*q.ready+(main?-42:-21)*q.hit-44*q.power-14*q.fall,
    s*(8-4*q.w)+s*(main?39:-22)*q.ready+s*(main?-34:-16)*q.hit]
  });
  const elbow=bone('Elbow'+s,arm,[9,s*49,111],q=>[0,-22+6*q.idle-26*q.ready+14*q.hit-7*q.power,9*s*q.w]);
  const palm=bone('Wrist'+s,elbow,[41,s*54,92],q=>[
   -12*s*q.power-5*q.idle+(s===-1&&!final?-18:0),
   (s===-1&&!final?25:0)-16*q.ready+(s===-1&&!final?57:27)*q.hit,
   19*s*q.ready-s*(s===-1&&!final?50:29)*q.hit]);
  shell.tube(arm,[[2,s*39,142,12],[4,s*45,132,14],[8,s*49,110,10]],deep,7,8);
  const plate=bone('Pauldron'+s,chest,[0,s*38,146],q=>[s*(4*cos(TAU*q.u)-7*q.w+19*q.power+9*q.ready),-9*q.ready,3*q.idle]);
  for(let k=0;k<2;k++){
   const y=s*(44+k*11),z=142-9*k;
   form(shell,plate,[[1,y,z-14,19,13,.36],[0,y,z-10,23,18,.65],[-2,y,z+5,20,16,.83],[-6,y,z+14,13,12,.51],[-11,y,z+21,1,1,.85]],k?deep:cold,10,.11);
   form(mail,plate,[[0,y,z-14,20,14,.54],[0,y,z-11,24,18,.96],[0,y,z-9,24,18,.34]],trim,10)
  }
  const tip=[-34,s*(final?85:79),final?197:181];
  const crest=[[10,s*33,143,2],[17,s*48,149,10],[6,s*62,159,10],[...tip,.1]];
  leaf(shell,plate,crest,[1,.18*s,0],deep,trim,9);line(plate,crest,2.6,Z);
  gem.gem(plate,[19,s*49,141],[6,0,0],[0,7,0],[0,0,12],hot);
  shell.tube(elbow,[[7,s*49,112,10],[16,s*51,104,14],[26,s*55,99,12],[42,s*54,91,8]],deep,8,8);
  for(let i=0;i<2;i++){
   const c=[[20,s*(62-i*17),101,1],[30,s*(62-i*17),105,6],[47,s*(59-i*13),93,.1]];
   leaf(mail,elbow,c,Y,i?cold:trim,trim,5)
  }
  const pauldron=[[8,s*35,148],[18,s*45,146],[21,s*48,139],[18,s*54,135],[12,s*62,133]];
  inlay(plate,pauldron,.88,trim,9);line(plate,pauldron,1.7,X,light,11);
  shell.globe(palm,[43,s*54,91],[11,9,10],deep,7,4);
  for(let i=0;i<3;i++)shell.globe(palm,[50,s*52,86+5*i],[5,4,3],i===2?trim:deep,5,3);
  if(s===-1&&!final)axe(palm);
  else if(s===-1||final)focus(palm,s);
  // A separate boot rig keeps the planted foot out of the torso's sway.
  const leg=bone('Leg'+s,root,[0,s*15,83],q=>[s*5,final?14*s*q.w+8*q.idle:0,6*s],
   q=>[9*s*q.w,-s*2*q.g,(final?14+4*q.idle:0)+7*max(0,s*q.g)-31*q.fall]);
  const foot=bone('Boot'+s,leg,[7,s*21,49],q=>[0,4*s*q.w+s*7*q.fall,0],
   q=>[17*s*q.w,0,(final?2:10)*max(0,s*q.g)+29*q.fall]);
  form(shell,leg,[[8,s*21,43,8,9,.5],[6,s*19,59,13,12,.73],[-1,s*15,85,14,14,.46],[1,s*15,95,9,8,.68]],deep,9);
  form(shell,foot,[[5,s*23,9,11,10,.36],[-2,s*22,32,11,14,.69],[3,s*21,47,14,14,.54],[7,s*19,53,9,10,.91]],deep,9);
  const shin=[[19,s*21,12,.05],[12,s*21,31,8],[19,s*21,47,12],[24,s*20,63,.1]];
  leaf(mail,foot,shin,X,cold,trim);
  form(shell,foot,[[11,s*23,1,21,11,.39],[10,s*23,5,23,12,.84],[7,s*23,11,20,10,.47],[2,s*23,18,11,10,.35],[1,s*22,22,8,8,.64]],deep,10);
  mail.gem(foot,[26,s*23,9],[11,0,1],[0,10,0],[0,0,5],trim);
  veil(s);helmet(s)
 }

// Faceted visor with cheek guards, luminous tapered eye slits and crown.
 form(shell,head,[[17,0,151,3,5,.23],[12,0,159,13,12,.59],[9,0,171,17,16,.23],
  [7,0,181,18,17,.54],[5,0,189,14,13,.78],[2,0,194,2,3,.37]],deep,14);
 const crestline=[[27,0,158,.1],[27,0,172,3],[24,0,189,6],[9,0,final?222:202,.01]];
 leaf(mail,head,crestline,X,trim,cold,10);
 gem.gem(head,[25,0,186],[4,0,0],[0,6,0],[0,0,10],hot);
 stars.glint(head,[29,0,186],6);
 function helmet(s){
  const horn=final?[[2,s*13,177,7],[-1,s*23,186,9],[-12,s*31,210,5],[-9,s*41,229,.02]]:
   [[4,s*15,175,7],[6,s*29,176,9],[19,s*42,188,6],[33,s*43,210,.1]];
  shell.tube(head,horn,cold,13,7);
  const hornRail=u=>add(spline(horn,u).slice(0,3),[5.6*sin(PI*u),0,1.5]);
  light.stroke(head,hornRail,u=>1.39*sin(PI*u)**.81,X,19);
  mail.pipe(head,hornRail,u=>1.03*sin(PI*u),trim,10,4);
  const seam=[[23,3*s,170],[24,7*s,166],[18,3*s,158]];
  line(head,seam,1.06,X,light,8);inlay(head,horn,2.6,trim,11);
  const blade=[[28,s,176,1],[26,s*9,179,5],[17,s*18,181,5],[-1,s*34,194,.1]];
  leaf(mail,head,blade,X,trim,deep,9);
  const eye=[[28,s*2,171,.05],[26,s*8,172,2],[20,s*16,176,.01]];
  leaf(gem,head,eye,X,hot,hot,6);line(head,eye,2.5,X,light,15);
  const jaw=[[20,s*6,153,.1],[22,s*12,163,5],[18,s*17,172,4],[7,s*19,182,.1]];
  leaf(mail,head,jaw,X,final?C.steel:C.ruby,trim);
  inlay(head,[[16,s*8,159],[11,s*14,163],[3,s*18,177]],1.4);
  if(final){
   const blade=[[-5,s*10,171,1],[-11,s*19,180,6],[-16,s*22,202,4],[-13,s*20,231,.1]];
   leaf(mail,head,blade,X,C.moon,trim,9)
  }
 }
 function axe(b){
  const v=(x,y,z)=>[46+x,-54+y,89+z];
  // Heavy split crescent, an open slot and a hooked counterweight.
  mail.tube(b,[[...v(-28,0,-63),4],[...v(0,0,0),4],[...v(30,0,67),5],[...v(38,0,86),2]],C.steel,11,7);
  for(let k=0;k<5;k++){
   const y=9*k-54;
   const helix=u=>add(v((y+5*u)*.45,0,y+5*u),[4.8*sin(TAU*u),4.8*cos(TAU*u),0]);
   mail.pipe(b,helix,()=>1.28,k%2?C.flame:C.gold,9,4)
  }
  mail.tube(b,[[...v(10,0,23),6],[...v(15,0,32),7],[...v(22,0,47),6]],C.gold,5,7);
  const shape=[[...v(23,0,34),3],[...v(46,-3,36),16],[...v(65,-4,55),24],
   [...v(54,-3,91),21],[...v(11,0,121),.1]];
  leaf(shell,b,shape,Y,deep,trim,14);
  const blade=[[...v(41,0,4),.04],[...v(71,0,38),9],[...v(78,0,71),16],
   [...v(51,0,103),12],[...v(5,0,132),.04]];
  leaf(mail,b,blade,Y,C.red,C.flame,16);
  const inner=blade.map(p=>[p[0]+5,p[1]-2,p[2],p[3]]);
  line(b,inner,5.4,Y,light,22);line(b,blade,14,Y,fire,25);
  leaf(mail,b,[[...v(-16,0,43),0],[...v(11,0,75),18],[...v(30,0,65),12],[...v(2,0,107),.09]],Y,C.onyx,C.gold,10);
  gem.gem(b,v(41,-7,62),[16,0,0],[0,6,0],[0,0,18],trim);
  gem.gem(b,v(41,-11,62),[9,0,0],[0,4,0],[0,0,12],hot);
  stars.glint(b,v(41,-16,62),14);
  for(let i=0;i<5;i++){
   const pt=v(-27-i*3,0,-61-i*6);
   mail.pipe(b,u=>add(pt,[4*cos(TAU*u),i%2?3*sin(TAU*u):0,6*sin(TAU*u)]),()=>1.4,trim,9,4)
  }
  gem.gem(b,v(-42,0,-99),[6,0,0],[0,5,0],[0,0,13],cold)
 }
 function focus(parent,s){
  const p=[56,s*57,99];
  const b=bone('Focus'+s,parent,p,q=>[48*q.power,13*q.idle,360*q.u],
   q=>[13+3*q.idle,0,14+4*q.idle],q=>{const v=.67+.12*q.idle+.31*q.power;return [v,v,v]});
  gem.gem(b,p,[9,0,0],[0,9,0],[0,0,21],hot);stars.glint(b,p,18);
  for(let j=0;j<3;j++){
   const a=j*TAU/3;
   const f=u=>add(p,polar(a+1.8*u,15+6*sin(PI*u),-9+17*u));
   mail.pipe(b,f,u=>2*sin(PI*u)**.65,trim,8,4);
   veins.stroke(b,f,u=>3*sin(PI*u),Z,13)
  }
 }
 function veil(s){
  // Overlapping lamellar panels and separate cloth ends. Half weights near
  // each hinge let a gust arrive later at the hem than at the waist.
  const n=final?3:2;
  for(let k=0;k<n;k++){
   const a=s*((final?.57:.84)+k*.97),w=final?15:18;
   const path=u=>polar(a+s*.17*u,24+(17+7*k)*u,98-u*((final?75:57)+6*cos(k*4)));
   const mid=bone('Panel'+k+'_'+s,waist,path(0),q=>[
    4*s*q.w+s*4*sin(TAU*q.u+k),6*q.idle+7*q.ready,5*s*q.hit]);
   const end=bone('Fringe'+k+'_'+s,mid,path(.5),q=>[7*s*sin(TAU*q.u-1+k),9*q.w,11*q.ready]);
   const bind=u=>u<.36?mid:u<.67?[mid,end]:end;
   const ctrl=Array.from({length:6},(_,i)=>[...path(i/5),.1+w*(1-.93*(i/5)**5)]);
   leaf(cloth,bind,ctrl,polar(a,1,0),k%2===0?(final?cold:C.onyx):deep,trim,9);
   for(const dir of [-1,1]){
    const f=u=>add(path(.08+.71*u),polar(a,6.3,0));
    const q=u=>add(f(u),polar(a+PI/2,dir*w*(.14+.45*sin(3.71*u+.091)),0));
    veins.stroke(u=>bind(.08+.71*u),q,u=>1.25*sin(PI*u)**.51,polar(a,1,.12),19);
    if(!final)mail.pipe(u=>bind(.08+.71*u),q,u=>1.18*sin(PI*u)**.61,trim,9,4)
   }
   line(bind,ctrl,1.38,polar(a,1,.1))
  }
  for(let k=0;k<2;k++){
   const edge=final?[-122,s*(78+k*48),28+31*k]:[-85,s*(39+39*k),31+18*k];
   const ctrl=[[-18,15*s,144,6],[-41,33*s,118,18],[-62,s*(39+k*17),88,17],[...edge,1]];
   const b=bone('Pennant'+k+'_'+s,chest,ctrl[0].slice(0,3),q=>[s*7*sin(TAU*q.u),7*q.w+11*q.ready-8*q.hit,s*6*q.idle]);
   const j=bone('Tail'+k+'_'+s,b,ctrl[2].slice(0,3),q=>[s*9*sin(TAU*q.u+k-1),15*cos(TAU*q.u-1.7)+12*q.hit,17*sin(q.u*TAU+k)]);
   const bind=u=>u<.47?b:u<.72?[b,j]:j;
   leaf(cloth,bind,ctrl,X,k===0?deep:cold,trim,10);
   line(bind,ctrl,2,X,fire,19)
  }
  if(!final){
   // A short chain identifies the warden of the shackles before he attacks.
   const chain=bone('Clasp'+s,chest,[-7,s*58,133],q=>[18*s*q.idle,24*q.w,28*q.ready]);
   for(let j=0;j<7;j++){
    const p=[-7-j*1.8,s*(65+2*sin(j)),132-8.8*j];
    const f=u=>add(p,[5*cos(TAU*u)*(j%2?.43:1),s*(j%2?4:1)*cos(TAU*u),6*sin(TAU*u)]);
    mail.pipe(chain,f,()=>1.28,j%2?C.steel:C.gold,10,4)
   }
   gem.gem(chain,[-19,s*65,61],[5,0,0],[0,5,0],[0,0,14],C.flame);
   stars.glint(chain,[-17,s*65,62],11);
   const g=bone('Scoria'+s,chest,[-6,s*39,153],q=>[7*q.idle*s,16*q.power,9*q.w]);
   const p=[[-11,s*33,152,3],[-42,s*51,165,14],[-51,s*68,201,9],[-42,s*82,236,.1]];
   leaf(shell,g,p,Y,C.ruby,C.gold,9);line(g,p,4,X,fire);
   return
  }
  for(let i=0;i<4;i++){
   const p=[-25,s*16,138],k=1-i*.089;
   const axis=unit([1,-s*.19,.28]);
   const b=bone('Aile'+s+'_'+i,chest,p,q=>[s*(5*cos(q.u*TAU-i*.43)+q.power*19-9*q.hit),8*q.w,s*(5*q.idle-13*q.ready+10*q.hit)]);
   const f=u=>[-26-67*u+19*sin(PI*u),s*(18+k*117*u),140+(114-43*i)*u+24*sin(2.46*u)];
   const ctrl=Array.from({length:7},(_,j)=>[...f(j/6),.1+13*sin(PI*j/6)**.66]);
   leaf(shell,b,ctrl,axis,i%2?C.iris:C.ink,trim,11);
   veins.stroke(b,u=>add(f(u),[4,0,-4]),u=>2.01*sin(PI*u),axis,19);
   fire.stroke(b,f,u=>10*sin(PI*u),axis,21);
   gem.gem(b,f(.73),[5,0,0],[0,6,0],[0,0,13],hot);stars.glint(b,f(.74),9)
  }
 }
 if(final){
  const axis=[-49,0,170],h=bone('Zenith',chest,axis,q=>[360*q.u,5*q.idle,5*q.w]);
  for(let i=0;i<8;i++){
   const f=u=>add(axis,[0,78*sin((i+.87*u)*PI/4),78*cos((i+.87*u)*PI/4)]);
   mail.pipe(h,f,u=>1.9*sin(PI*u)**.43,trim,10,4);veins.stroke(h,f,u=>3.2*sin(PI*u),X,16);
   gem.gem(h,f(.5),[3,0,0],[0,4,0],[0,0,6],hot)
  }
 }
 const vis=frames(q=>1-S(q.death,.31,.87),'',131),glow=frames(q=>(.64+.16*q.idle+.26*q.power)*(1-S(q.fall,.44,.94)),'',117);
 r.solid(shell,vis,{select:true});r.solid(mail,vis,{select:true});r.solid(gem,vis,{select:true});
 r.solid(cloth,vis,{select:true});
 stars.light(r,'Aster',final?'fff4be':'ffb331',glow);veins.light(r,'Nib',final?'67daff':'ff5131',glow);
 fire.light(r,'Nib',final?'8d66ff':'ff3710',glow);light.light(r,'Nib',final?'ffd981':'fffaa5',glow);
 for(let [id,[name,pos,parent]]of [['Origin',O,root],['Head',[6,0,178],head],['Chest',[0,0,131],chest],['Overhead',[0,0,263],waist],['Weapon',[44,-54,91],m.Bones.find(b=>b.Name==='SC_Wrist-1').ObjectId]].entries()){
  const sock=r.node(name+' Ref',parent,pos,2048);
  Object.assign(sock,{Path:'',AttachmentID:id});m.Attachments.push(sock)
 }
 const q=r.node('Selection',null,O,8192);
 Object.assign(q,{Shape:2,Vertices:F([0,0,97]),BoundsRadius:98});m.CollisionShapes.push(q);
 Object.assign(m.Info,{NumAttachments:5,BlendTime:94});
 m.Cameras.push({Name:'Portrait',Position:F([151,-52,189]),TargetPosition:F([8,0,final?174:162]),FieldOfView:.793,FarClip:1000,NearClip:1});
 return r
}
module.exports={CinderMarshal:()=>sovereign(false),MeridianRegent:()=>sovereign(true)};
