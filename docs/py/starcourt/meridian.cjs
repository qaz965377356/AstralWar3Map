/** The moving constellation for H009. Local Z zero follows the airborne unit.
 * All lengths are Warcraft units. The timeline covers a complete channel.
 * At other ranks playback is scaled once, keeping the closing gesture in sync.
 */
'use strict';
const {Mesh,effect,mats:C,PI,TAU,O,X,Y,Z,add,sub,mul,polar,unit,cross,abs,min,max,sin,cos,
 sat,mix,smooth,S,bell,fade,spline,weight}=require('./mesh.cjs');
const gold='ffd27b',sun='fff3c5',blue='56cfff',cold='a9f6ff',iris='9570ff';
const shock=t=>bell(t,421,64)+.74*bell(t,1235,81)+.83*bell(t,2090,70)+.72*bell(t,2811,67)+bell(t,3624,95);
const breathe=t=>sin((t-490)*.00399);
function crystal(mesh,light,b,p,w,z,s,mat,edge,sheen=true){
 // Fluted spear, split edge and a dark concave jade return. Drawn as facets.
 const a=p(0,-w*.87,0),d=p(0,w,0),h=p(0,0,z),l=p(0,0,-z*.93);
 const mid=p(w*.8,-.17*w,0),back=p(-.67*w,.12*w,0);
 for(const [x,y,c] of [[a,h,mat],[h,d,edge],[d,l,mat],[l,a,edge]]){
  mesh.sheet(b,[x,y,mid],c,[.37,.98,.52]);mesh.sheet(b,[x,back,y],c,[.75,.25,.91])
 }
 if(sheen)light.star(b,p(0,0,z*.72),s)
}
function seraph(){
 const r=effect('SC_AstralSeraph',4500,674,714,false,-348);
 const metal=new Mesh(),lining=new Mesh(),quills=new Mesh(),inlay=new Mesh(),feathers=new Mesh(),
       foil=new Mesh(),blueFire=new Mesh(),pink=new Mesh(),rays=new Mesh(),bits=new Mesh(),stars=new Mesh(),motifs=new Mesh();
 const pivot=[0,29,86];
 const arc=r.bone('Nave',null,pivot,{
  rot:t=>[-13+6*cos(t*.0041),4*breathe(t),-13+11*sin(t*.0023)+13*S(t,3010,3970)],
  move:t=>[0,5+12*breathe(t),13*breathe(t)-9*shock(t)],step:105,times:[421,1235,2090,2811,3624,4269]});
 const angles=t=>fade(t,29,452,3938,4473);
 const nave=r.bone('Ciborium',arc,pivot,{
  scale:t=>.065+angles(t)*(.93+.12*shock(t)),step:76});
 for(const s of [-1,1]){
  const side=s<0?'W':'E',d=s===-1?0:39;
  const root=r.bone('Shoulder'+side,arc,[s*20,22,99],{
   rot:t=>[6+8*breathe(t),s*(58*(1-S(t,d+31,392+d))-7*breathe(t)-6*shock(t)-75*S(t,3986-d,4461)),s*(7+4*sin(t*.0042)+14*shock(t))],
   scale:t=>.067+(.915+.106*shock(t))*fade(t,d+10,382+d,4133-d,4474),step:96,times:[312,420,1235,2090,2811,3624,4160,4261]});
  // One rising primary and one countercurved lower wing. Joint axes are offset
  // in depth so that the enamel underside appears during the fold.
  const A=(x,y,z,w)=>[s*x,y,z,w];
  const rail=[A(12,23,92,1),A(53,42,132,12),A(94,46,179,16),A(163,46,204,7),A(212,41,239,.1)];
  metal.leaf(root,rail,[0,-1,.62],C.ink,C.gold,16);
  foil.band(root,u=>add(spline(rail,u).slice(0,3),[0,-8,2]),u=>6*sin(u*PI),[0,-1,.61],'line',18);
  for(let i=0;i<8;i++){
   const k=i/7,delay=i*22+d,v=107+i*11,base=[s*(51+i*13),35+12*i,144+9*i];
   const vane=r.bone('Vane'+side+i,root,base,{
    rot:t=>[2.8*sin(t*.0037-i*.49),s*(15*(1-S(t,141+delay,477+delay))+
     (3.9+2*k)*sin(t*.00393-i*.32)-5*shock(t-delay*.32)+18*S(t,3910+delay*.28,4350)),s*(3+k*2)*cos(t*.00311-.37*i)],
    scale:t=>.085+.915*fade(t,50+delay,435+delay,3980-13*i,4334-9*i),step:115,
    times:[440+delay,1230,2090,2807,3624,4040,4140]});
   const span=262+83*sin(PI*k)-45*k+23*cos(i*2.21);
   const z=232-442*k,depth=161-241*k+46*cos(6*k);
   const start=[abs(base[0]),base[1],base[2]];
   const Q=(u,side,thick)=>{
    const h=sin(PI*u),bend=76*h;
    return [s*(start[0]+span*(.78*u+.22*u*u)+5*h+side*10),
      start[1]+depth*u-51*h+u*side*26+thick,
      start[2]+z*u-bend*(.76-.22*k)+side*28+20*sin(2*PI*u)*u]
   };
   const ctrl=[0,.18,.34,.49,.71,.86,1].map((u,j)=>[...Q(u,0,0),[2,13,24,25,14,7,.12][j]*(i%3===0?1.08:.86)]);
   const face=unit([.17*s*(1-k),-.78+.12*k,.67]);
   const glass=i%3===0?C.moon:i<5?C.celadon:C.iris;
   feathers.leaf(vane,ctrl,face,glass,i%3?C.ink:C.gold,15);
   const path=(u,y,z)=>add(spline(ctrl,u).slice(0,3),[0,y,z]);
   const rib=[.02,.27,.56,.78,.99].map((u,j)=>[...path(u,-6,-4-14*sin(PI*u)),[1,6,11,5,.1][j]]);
   lining.leaf(vane,rib,face,C.ink,C.gold,9);
   (i>4?pink:blueFire).band(vane,u=>path(u,-9,3),u=>(i%2?9:14)*sin(u*PI)**.66,face,'blade',20);
   foil.band(vane,u=>path(u,-9,3-16*sin(PI*u)),u=>3.4*sin(PI*u),face,'line',21);
   const brooch=path(.27,-10,-3);
   inlay.gem(vane,brooch,[s*18,0,3],[0,4,0],[0,0,8],i%2?C.gold:C.snow);
   if(i%2===0){
    const spot=path(.857,-4,5);
    stars.star(vane,spot,16);
    const kx=path(.56,-4,3);
    motifs.gem(vane,kx,[s*8,0,0],[0,3,0],[0,0,5],C.snow)
   }
  }

// Split tails curl below the shorter coverts. Broad violet underside
  // against pale stone. Let the edge chase, pass and settle after a beat.
  for(let j=0;j<3;j++){
   const tail=r.bone('Train'+side+j,root,[s*37,19,115],{
    rot:t=>[14*sin(t*.003+j*.92),s*(13+7*sin(t*.0044-j*.72)),s*9*cos(t*.0042-j*.56)],
    scale:t=>.15+.87*fade(t,176+55*j,618+35*j,3760,4220),step:117});
   const tr=[A(16,26,115,1),A(41,11,94,10),A(86,-29,28-8*j,17),A(131+11*j,-43,-32-15*j,14),
    A(199+19*j,-62+12*j,-32-37*j,6),A(283+36*j,-83+22*j,-21-55*j,.1)];
   quills.leaf(tail,tr,[.16*s,-.69,.82],j===0?C.ink:C.amethyst,j===1?C.iris:C.gold,15);
   pink.band(tail,u=>add(spline(tr,u).slice(0,3),[0,-9,2]),u=>9*sin(u*PI),[0,-.8,.6],'blade',17);
   const eye=add(spline(tr,.73).slice(0,3),[0,-8,0]);
   inlay.gem(tail,eye,[15*s,0,0],[0,5,0],[0,0,8],C.dawn);
   stars.star(tail,eye,18)
  }
  // Crescent hammered round the negative space behind the head.
  const q=a=>[s*117*sin(a),68+36*cos(a),139+101*cos(a)];
  const arcPath=u=>q(.16+2.54*u);
  metal.pipe(nave,arcPath,u=>8.3*sin(PI*u)**.77,C.gold,19,5);
  inlay.pipe(nave,u=>add(q(.34+2.66*u),[s*8,6,11]),u=>4*sin(u*PI),C.iris,14,4);
  foil.band(nave,u=>add(arcPath(u),[0,-7,1]),7,[0,-1,.62],'blade',22);
  for(let j=0;j<3;j++){
   const P=arcPath(.19+.22*j);
   crystal(metal,stars,nave,(x,y,h)=>add(P,[y,x-9,h]),7,22,17,C.ink,C.gold)
  }
  for(let k=0;k<9;k++){
   const a=TAU*k/9,w=66+k*14;
   const b=r.bone('Flake'+side+k,arc,O,{
    move:(t,u)=>{
     const q=.5+.5*sin(a+u*TAU*2+.7*s);
     return [s*(143+224*q+17*k),44+117*cos(a+u*TAU),56+233*q-15*k]
    },
    scale:t=>.025+fade(t,270,720,3715,4410)*(.52+.46*sin(a+t*.009)),step:106});
   bits.gem(b,O,[13*s,0,3],[0,4,0],[0,0,9],k%3?C.moon:C.dawn);
   if(k%3===0)stars.star(b,O,28)
  }
 }
 crystal(metal,stars,nave,(x,y,z)=>[y,92+x,256+z],18,43,38,C.moon,C.gold);
 const apex=r.bone('Flame',nave,[0,92,280],{scale:t=>.77+.22*breathe(t)+.45*shock(t),step:95});
 rays.star(apex,[0,92,287],76);
 for(let k=0;k<4;k++){
  const a=k*PI/2;
  rays.band(apex,u=>[u*127*sin(a),92+56*u*cos(a),286+118*u*cos(a)],u=>8*(1-u)**1.5,[0,-1,.42],'line',9)
 }
 const visible=[[0,0],[42,1],[4327,1],[4472,0]];
 r.solid(metal,visible);r.solid(lining,visible);r.solid(feathers,visible);
 r.solid(quills,visible);r.solid(inlay,visible);r.solid(motifs,visible);r.solid(bits,visible);
 const light=t=>fade(t,8,123,4120,4476);
 r.glow(blueFire,blue,t=>light(t)*(.43+.34*shock(t)),{step:64});
 r.glow(pink,'ad7aff',t=>light(t)*(.59+.25*shock(t)),{step:64});
 r.glow(foil,gold,t=>light(t)*(.56+.32*shock(t)),{step:55});
 r.glow(stars,sun,t=>light(t)*(.52+.27*shock(t)+.13*cos(t*.012)),{step:57});
 r.glow(rays,cold,t=>light(t)*(.58+.4*shock(t)),{step:43});
 for(const [t,n] of [[238,17],[2050,12],[3782,19]])r.burst(t,n,647,[0,53,144],['ffffff','80e6ff','904fd6'],
  {speed:184,gravity:230,length:76,width:289,sizes:[8,13,2],tile:4});
 return r
}
module.exports={AstralSeraph:seraph};

// Last 0.76 seconds of a rank-three sweep. Light travels from the
// three-dimensional range boundary to a single hanging prism before release.
function eve(){
 const r=effect('SC_AstralEve',760,579,610);
 const folds=new Mesh(),veins=new Mesh(),flame=new Mesh(),
       vapor=new Mesh(),stars=new Mesh(),spear=new Mesh();
 const up=r.bone('Eclipse',null,O,{
  move:t=>[0,0,23*S(t,0,217)+51*S(t,227,541)-84*S(t,598,762)],
  rot:t=>[0,0,127*S(t,28,598)+74*S(t,526,762)],step:58});
 for(let i=0;i<8;i++){
  const a=i*TAU/8,l=i*9;
  const p=(dist,h)=>polar(a,dist,h),d=b=>polar(b,1,0);
  const k=r.bone('Draw'+i,up,O,{
   scale:t=>{const s=.05+.96*(1-S(t,73+l,664+l));return [s,s,.92+.12*sin(t*.013+i)]},
   move:t=>[0,0,74*S(t,31+l,521+l)-171*S(t,536+l,725+l)],step:34});
  const path=u=>polar(a-.95*u,446-151*u,24+180*u*u+64*sin(u*PI));
  const ctrl=[0,.18,.42,.71,1].map((u,j)=>[...path(u),[1,12,9,4,.1][j]]);
  folds.leaf(k,ctrl,[0,-.32,1],i%3===0?C.moon:C.ink,C.gold,9);
  (i%2?vapor:flame).band(k,path,u=>17*sin(PI*u),Z,'blade',15);
  veins.band(k,u=>polar(a-1.18*u,432-137*u,11+106*u*u+43*sin(u*PI)),u=>6*sin(u*PI),Z,'line',15);
  const v=path(.27);
  folds.gem(k,v,mul(d(a),19),mul(d(a+PI/2),8),[0,0,32],C.gold);
  stars.star(k,v,29);
 }
 const core=r.bone('Core',null,[0,0,215],{
   rot:t=>[0,0,-103*S(t,52,562)],
   scale:t=>{const w=.028+1.085*S(t,209,544)-.81*S(t,540,762);return [w,w,.21+1.05*S(t,182,620)]},
   move:t=>[0,0,97-157*S(t,589,763)],step:28});
 for(let j=0;j<4;j++){
  const p=polar(j*PI/2,1,0);
  spear.gem(core,add([0,0,216],mul(p,29)),mul(p,14),polar(j*PI/2+PI/2,17,0),[0,0,118],j%2?C.moon:C.iris)
 }
 stars.star(core,[0,0,213],106);
 const whole=[[0,0],[114,.99],[505,1],[702,0]];
 r.solid(folds,whole);r.solid(spear,[[0,0],[224,0],[318,1],[713,1],[760,0]]);
 r.glow(veins,gold,whole);r.glow(flame,cold,whole);r.glow(vapor,'bc90ff',whole);
 r.glow(stars,sun,[[0,0],[178,.73],[502,.91],[610,.36],[717,1],[760,0]]);
 return r
}
module.exports.AstralEve=eve;

function front(){
 const r=effect('SC_AstralFront',1450,601,203);
 const shade=new Mesh(),lace=new Mesh(),wind=new Mesh(),tears=new Mesh(),gilt=new Mesh(),jag=new Mesh(),rain=new Mesh();
 const s=r.bone('Umbra',null,O,{
  scale:t=>{const x=.27+.74*S(t,0,229)-.63*S(t,417,1094);return [x,x,1]},step:54});
 const p=r.bone('Valence',null,O,{
  scale:t=>{const x=.056+.96*(1-(1-sat(t/421))**2.6);return [x,x,.13+1.07*fade(t,0,141,293,813)]},
  rot:t=>[0,0,-28+53*S(t,0,590)],step:39});
 // One soft, opaque-centered crimp, torn off along interleaved sections.
 shade.band(s,u=>polar(TAU*u,206,11),u=>165+22*sin(9*TAU*u)+9*sin(37*TAU*u),Z,'line',131);
 for(let i=0;i<11;i++){
  const a=i*TAU/11,L=.29+.16*(.5+.5*cos(2.35*i)),jitter=sin(98*i)*12;
  const P=(u,w=0,h=0)=>polar(a+u*L,436+14*cos(5*u+.56*i)+w+jitter,14+46*sin(u*PI)**2+h);
  const ctrl=Array.from({length:7},(_,j)=>[...P(j/6,0,0),[.1,17,29,27,18,6,.1][j]]);
  jag.leaf(p,ctrl,[.21,.07,1],i%3?C.amethyst:C.sea,C.ink,13);
  wind.band(p,u=>P(u,-7,9),u=>21*sin(PI*u),Z,'blade',16);
  lace.band(p,u=>P(u,5,9),u=>13*sin(PI*u),Z,'line',15);
  gilt.band(p,u=>polar(a+u*.508,453+6*sin(5*u),18),u=>5*sin(PI*u)**.4,Z,'line',15);
  const dir=a+.24;
  for(let k=0;k<4;k++){
   const b=dir-.15+.094*k;
   const length=121+42*cos(4.31*i+5.4*k);
   tears.band(s,u=>polar(b+.31*u,240+length*u,12+10*u),u=>(8+9*sin(5*i)**2)*sin(u*PI),Z,'slash',13)
  }
  const breaks=r.bone('Free'+i,null,O,{
   scale:t=>{const x=.12+.86*S(t,55,287)+.19*S(t,241,867);return [x,x,.07+.99*fade(t,61,222,318,637)]},
   rot:t=>[0,0,-14+16*S(t,0,348)+7*S(t,283,781)],step:58});
  for(let j=0;j<3;j++){
   const h=17+54*(.5+.5*sin(i*6.154+1.3*j)),phase=a+j*.146;
   const hit=polar(phase,353+55*sin(4.2*i+j*2.6),h);
   rain.gem(breaks,hit,polar(phase,19+13*j,11),polar(phase+PI*.5,12,7),[0,0,14+4*j],j%2?C.moon:C.gold);
   lace.star(breaks,hit,j===0?36:18)
  }
 }
 const front=[[0,0],[74,.94],[195,1],[312,.96],[561,.46],[895,0]];
 r.layer(shade,{fm:2,tex:require('./mesh.cjs').pen,color:'0b0334',alpha:[[0,.63],[212,.74],[524,.47],[914,.18],[1146,0]],priority:-3});
 r.veil(jag,front,{priority:-1});r.solid(rain,[[0,0],[92,1],[387,.97],[734,0]]);
 r.glow(tears,'a181ff',[[0,0],[76,.65],[179,1],[375,.47],[581,0]]);
 r.glow(lace,cold,front);r.glow(wind,'9559ff',[[0,0],[119,.94],[422,.71],[890,0]]);
 r.glow(gilt,gold,[[0,0],[193,.93],[342,.91],[643,.38],[917,0]]);
 return r
}
module.exports.AstralFront=front;
