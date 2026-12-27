/** A lit beam can have a non-planar support. A tapering 6-facet keel,
 * two raised ceramic blades and the offset sections each retain their own
 * silhouette in side view. All longitudinal geometry fits 0..600. */
'use strict';
const {Mesh,PI,TAU,Z,Y,X,add,sub,polar,mul,sin,cos,min,max,bell,mix,S,spline,weight,mats:C}=require('./mesh.cjs');
function prism(mesh,bind,points,mats,n=26){
 const shape=[[0,1],[-.84,.52],[-1,-.32],[-.31,-.92],[.53,-.8],[1,-.18],[.81,.66]];
 for(let k=0;k<shape.length;k++){
  const next=(k+1)%shape.length;
  const color=mats[k],bright=[.97,.36,.57,.49,.31,.83,.97][k];
  for(let i=0;i<=n;i++){
   const u=i/n,[x,y,z,w,h,turn]=points(u),j=mesh.size,c=cos(turn),s=sin(turn);
   for(const p of [k,next]){
    const [a,b]=shape[p],v=y+w*(a*c-b*s),l=z+h*(a*s+b*c);
    mesh.color([x,v,l],bind(u),color,(p===k?1:.59)*bright+.08*sin(14*u))
   }
   if(i)mesh.link(j-2,j)
  }
 }
}
function brightSpine(r,parent,back,light,gold,white,theme='lantern'){
 const plume=theme!=='lantern';
 const ink=plume?C.onyx:C.ink;
 const glaze=plume?C.amethyst:C.celadon,lit=plume?C.iris:C.mint;
 const enamel=plume?C.snow:C.gold;
 const N=9,knots=[];
 for(let i=0;i<N;i++){
  const u=i/(N-1),d=(plume?1-u:u)*83;
  knots.push(r.bone('Reed'+i,parent,[u*600,0,36],{
   rot:t=>[(plume?-1:1)*(14*sin(u*8.9+t*.023)+32*bell(t,87+d,51)),0,0],
   move:t=>[0,0,prop(u)*(19*bell(t,d+31,46)+24*S(t,108+d,303+d))],
   scale:t=>[1,.43+.60*bell(t,37+d,76)-.41*S(t,d+116,d+236),
     .48+.63*bell(t,51+d,61)-.43*S(t,d+97,d+231)],step:35}))
 }
 function prop(u){return sin(PI*u)**.64}
 const bind=u=>weight(knots,u);
 const core=u=>[600*u,0,24+31*prop(u),.03+29*prop(u),.03+23*prop(u),.19*sin(PI*u*2)];
 prism(back,bind,core,[glaze,ink,lit,ink,ink,glaze,enamel],24);
 for(const side of [-1,1]){
  const keel=u=>[600*u,side*(7+47*prop(u)),19+prop(u)*(31+17*sin(u*PI*2+side)),.09+19*prop(u),.1+29*prop(u),
    side*(.12+.63*cos(PI*u))];
  prism(back,bind,keel,[enamel,ink,glaze,ink,lit,glaze,glaze],23);
  const crest=u=>{
   const [x,y,z,w,h,a]=keel(u);
   return [x,y-w*sin(a),z+h*cos(a)+1.5]
  };
  gold.band(bind,crest,u=>5.7*prop(u),Y,'line',23);
  light.band(bind,crest,u=>11*prop(u),Z,'satin',23);
  for(let i=0;i<3;i++){
   const x=126+i*142,d=plume?66-22*i:20*i;
   const j=r.bone('Fin'+side+'_'+i,parent,[x,side*44,22],{
    rot:t=>[side*(-37+59*S(t,d,134+d)-16*S(t,168+d,366+d)),0,0],
    move:t=>[0,0,24*S(t,d,144+d)],
    scale:t=>.49+.51*bell(t,85+d,52)-.46*S(t,139+d,266+d),step:33});
   const ctrl=[[x-66,side*36,25,.05],[x,side*49,41,14],[x+49,side*62,77,10],[x+101,side*62,118,.09]];
   back.leaf(j,ctrl,Y,ink,i===1?enamel:lit,6);
   light.band(j,u=>spline(ctrl,u).slice(0,3),u=>7.5*prop(u),Y,'slash',12)
  }
 }
 const axial=u=>[600*u,0,27+54*prop(u)];
 white.band(bind,axial,u=>16*prop(u),Y,'line',24);
 white.band(bind,axial,u=>13*prop(u),Z,'blade',24)
}
module.exports={prism,brightSpine};
