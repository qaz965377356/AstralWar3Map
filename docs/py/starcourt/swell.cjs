// Scaled to the diameter of the actual water hit. The high detail rides the
// animal skeleton or a breaker's lip; the centre stays open for pulled units.
'use strict';
const {O,X,Y,Z,PI,TAU,Mesh,mats:C,polar,add,mul,cos,sin,abs,min,max,spline,S,bell,fade,weight,assert}=require('./mesh.cjs');
const {Veil}=require('./vellum.cjs');
function tide(r,name){
 const spray=name==='WhaleGeyserPlume',burst=name==='WhaleMaelstrom',eddy=name==='WhaleVortexRing';
 const jets=spray?6:burst?5:eddy?4:3;
 const h=spray?203:burst?126:eddy?74:83,rad=spray?116:eddy?160:burst?156:106;
 const froth=new Veil(),foam=new Veil(),wisp=new Veil(),glints=new Veil(),surface=new Mesh();
 for(let i=0;i<jets;i++){
  const a=i*TAU/jets+.088*cos(8*i),shift=i*34,peak=h*(.83+.21*cos(5*i+.7));
  const at=burst?395+shift:0;
  const alpha=(t,u)=>burst?fade(t,at-125,at+43,at+163,at+559):.78+.21*sin(TAU*u+i*3.7);
  const b=r.bone('Lip'+i,r.root,O,{
   move:(t,u)=>polar(a,burst?11+31*S(t,at,at+610):12*sin(TAU*u+i),burst?8:6+5*cos(u*TAU-i)),
   rot:(t,u)=>[0,0,burst?32*S(t,at,at+610):eddy?32*sin(TAU*u+i)/3:9*sin(TAU*u-i)],
   scale:(t,u)=>[1,1,.01+alpha(t,u)],step:44});
  const path=(u,v)=>{const depth=sin(u*PI)**.72,q=a+(eddy?1.91:1.43)*u+.72*v+.17*sin(4*v+2*u+i),
   R=(rad-24+15*sin(7*u+3*v+i))*(spray?.17+.88*v:1-.28*v+.25*v*v)+23*depth*v*v;
   return polar(q,R,6+peak*(.23+.77*depth)*sin(v*PI*.74)*(1+.12*sin(13*u+v+i)))};
  froth.grid(b,path,32,10);
  for(let j=0;j<3;j++){
   const line=u=>path(.04+.92*u,.55+.13*j+.081*sin(5*u+.56*j+i));
   (j?foam:wisp).stroke(b,line,u=>(j===1?6.3:2.7)*sin(PI*u)**.53,polar(a,1,.4),24);
   for(let k=0;k<5;k++){
    const p=add(line(.23+k*.128+.028*sin(i*5+k)),polar(a+1.2,k*1.8,j*7+cos(7*k+i)*7));
    if((k+j)%4===0)glints.glint(b,p,5.7+sin(13*i+k)*2.5);
    else surface.globe(b,p,[1.28,1.28,2.58+1.2*sin(k+i)],C.moon,5,3)
   }
  }
  const d=r.bone('Spume'+i,b,path(.47,.65),{rot:(t,u)=>[4*sin(TAU*u+a),9*cos(TAU*u+a),13*cos(TAU*u-a)],
   move:(t,u)=>polar(a+.3,4+12*cos(TAU*u+a),9*sin(TAU*u+a))});
  if(burst||spray||!eddy){
   for(let j=0;j<2;j++){
    const edge=path(.32+.26*j,.67);
    const line=u=>add(edge,polar(a+j+.71*u,48*u,(23+j*12)*sin(PI*u)-u*u*31));
    foam.stroke(d,line,u=>.15+(4.1-j)*sin(PI*u)**.68,Y,16);
    for(let k=0;k<4;k++)glints.glint(d,add(line(.65+.11*k),polar(a,k*4,3*sin(i+k))),6.5-.82*k)
   }
  }
 }
 const shape=(t,u)=>burst?fade(t,335,464,735,1170):.91+.08*sin(TAU*u);
 froth.light(r,'Foam',spray?'62caff':'3995c6',(t,u)=>shape(t,u)*(eddy?.49:.71));
 foam.light(r,'Nib','63cdff',(t,u)=>shape(t,u)*.86);
 wisp.light(r,'Nib','ecfffc',shape);
 glints.light(r,'Aster','bfffff',shape);
 r.veil(surface,(t,u)=>shape(t,u)*.67)
}
function breaching(r){
 const ink=new Veil(),fil=new Veil(),spark=new Veil();
 const bones=Array.from({length:11},(_,i)=>r.m.Bones.find(b=>b.Name.endsWith('Sounding'+(i+1))).ObjectId);
 const pivot=bones.map(i=>Array.from(r.m.PivotPoints[i]));
 for(const s of [-1,1]){
  const w=u=>weight(bones,u);
  const thread=(u,v=0)=>add(spline(pivot,u),[0,s*(42+24*sin(PI*u)**.71-21*u+v),25+25*sin(PI*u)-16*u+8*sin(18*u+s)]);
  ink.stroke(w,u=>thread(u),u=>1.1+13*sin(PI*u)**.45,Z,44);
  for(let k=0;k<3;k++)fil.stroke(w,u=>thread(u,9*sin(9*u+k*1.63)+k*4),u=>(1.9-.4*k)*sin(PI*u)**.58,Z,46);
  for(let i=1;i<18;i++){
   const u=i/18,p=thread(u,10*sin(23*u+s)+4*i%7);
   spark.glint(w(u),p,i%4===0?11:3.5+sin(i*3.7))
  }
 }
 const blue=(t,u)=>fade(u,.04,.21,.63,.875);
 ink.light(r,'Nib','2297fc',blue);fil.light(r,'Nib','82ebff',blue);spark.light(r,'Aster','fff9c9',blue)
}
function surge(r){
 const foil=new Veil(),bubbles=new Veil(),rim=new Veil(),fins=new Mesh();
 for(let i=0;i<5;i++){
  const a=TAU*i/5,angle=u=>a+u*5.8+.16*sin(13*u+a);
  const b=r.bone('Bore'+i,r.root,[310,0,0],{rot:(t,u)=>[21*sin(TAU*u+a*.8),0,0],step:34});
  const stream=u=>[12+596*u,...polar(angle(u),14+21*u+5*sin(PI*u*3+a),0).slice(0,2)];
  const normal=u=>[0,cos(angle(u)),sin(angle(u))];
  foil.stroke(b,stream,u=>(i%2?6:11)*sin(PI*u)**.54,normal,40);
  rim.stroke(b,u=>add(stream(u),mul(normal(u),5*sin(19*u+i))),u=>1.9*sin(PI*u)**.48,normal,44);
  for(let j=1;j<11;j++){
   const u=(j+.3*sin(i*3+j))/12,p=add(stream(u),mul(normal(u),4+8*cos(17*u-i)));
   bubbles.glint(b,p,j%4===0?8:4);
   if(j%3===2)fins.globe(b,p,[6,1.3,1.4],C.moon,5,3)
  }
 }
 r.veil(fins,.7);foil.light(r,'Nib','268dff',.75);rim.light(r,'Nib','cdfff8',.98);bubbles.light(r,'Aster','edfffa',.91)
}
module.exports={tide,breaching,surge};
