// Pressure marks for confirmed double hits. They remain on the floor
// after the moving edge has travelled on. Coarse ink, a translucent line
// of foam and a single sharp splitting bead leave at different times.
'use strict';
const {Mesh,mats:C,add,sub,mul,unit,cross,sin,cos,PI,TAU,X,Y,Z,O,mix,polar,
  min,max,abs,sat,bell,fade,S,weight}=require('../starcourt/mesh.cjs');
const {Veil,sprites,ease}=require('../starcourt/vellum.cjs');

function split(r) {
  const ink=new Mesh(), water=new Mesh(), pearl=new Mesh();
  const line=new Veil(),glare=new Veil(),mist=new Veil(),silver=new Veil(),stars=new Veil(),flash=new Veil();
  const life=t=>fade(t,0,34,167,483), remain=t=>fade(t,0,67,328,699);
  const breath=t=>fade(t,25,113,283,686);
  for(let j=0;j<2;j++){
    const s=j?1:-1, driver=r.bone("Wake"+j,null,O,{
      scale:t=>[.21+.85*ease((t-11*j)/168),.17+.79*ease((t-11*j)/133),.08+fade(t,0,83,229,490)],
      rot:t=>[0,0,s*(31+13*S(t,0,250))],step:18});
    const path=u=>[(2*u-1)*(j?121:127),6*sin(8*u+j*2),6];
    const span=u=>Math.max(.011,sin(PI*u)**.61);
    const fracture=u=>6+abs(7*sin(23*u+j))+3*sin(47*u);
    // The underlying edge is present first, long enough that the short
    // white slash does not have to explain the shape alone.
    ink.band(driver,path,u=>span(u)*fracture(u),Z,C.ink,30,(u,k)=>.13+.23*k+.25*u);
    const p=u=>add(path(u),[0,2*s+5*sin(u*19),6+9*span(u)]);
    silver.stroke(driver,p,u=>2.63*span(u),Z,26);
    (j?glare:line).stroke(driver,p,u=>(13-4*j)*span(u),Z,27);
    for(const side of [-1,1]){
      for(let k=0;k<7;k++){
        const h=.073+k*.138, height=14+29*abs(cos(k*24+side+j*8));
        const a=add(p(h),[0,0,0]),v=unit([.21*cos(15*h),.6*side,1]);
        const f=u=>add(a,add(mul(v,u*height),[-12*u*u,-2*side*u,3*sin(PI*u)]));
        const w=u=>.08+(2+2.7*sin(k+6*j)**2)*(1-u)**1.53;
        water.band(driver,f,w,Y,j?C.dawn:C.mint,6,(u,h)=>.31+.60*u+.17*h);
        silver.stroke(driver,f,u=>w(u)*.87,Y,6);
        if(k%2===0)stars.glint(driver,f(.87),7.3);
        const slip=u=>add(a,[u*(16+10*cos(h)),side*17*sin(PI*u*.75),5+2*sin(19*u)]);
        mist.stroke(driver,slip,u=>5.5*span(u),Z,7)
      }
    }
    const rebound=r.bone("SplitWave"+j,null,O,{
      scale:t=>{const u=.23+.82*ease((t-78)/380);return [u,u,.21+fade(t,31,99,226,516)]},
      rot:t=>[0,0,44+48*ease(t/469)]});
    const f=u=>polar(j*PI+u*1.78,81+u*50,9+31*sin(PI*u)*u);
    mist.stroke(rebound,f,u=>13*span(u),Z,19);
    silver.stroke(rebound,f,u=>2.1*span(u),Z,19)
  }
  const cut=r.bone("Edge",null,O,{scale:t=>.003+fade(t,0,36,87,203),step:13});
  for(const sign of [-1,1]){
    const path=u=>[(u-.5)*302,(u-.5)*sign*175,76+sign*(u-.5)*93];
    flash.stroke(cut,path,u=>3.87*sin(u*PI)**1.57,Z,16);
    flash.stroke(cut,path,u=>15.4*sin(u*PI)**4.2,Y,14)
  }
  flash.glint(cut,[0,0,66],60);
  for(let i=0;i<9;i++){
    const a=i*2.39,del=16+6*i;
    const b=r.bone("Teardrop"+i,null,O,{
      move:t=>{const k=sat((t-del)/484);return polar(a,17+k*115,52*(1-k)+4*k*(1-k)*(48+38*cos(i*4)))},
      scale:t=>.02+fade(t,del,del+45,296,481+del),
      rot:t=>[0,t*.51,71*i],step:28});
    pearl.gem(b,O,[2.1,0,0],[0,2.1,0],[0,0,6.3],i%3?C.mint:C.dawn);
    stars.glint(b,O,9)
  }
  r.veil(ink,t=>remain(t)*.84,{priority:-1});
  r.veil(water,life);r.veil(pearl,life);
  silver.light(r,'Nib','b5ffff',t=>remain(t)*.95);
  glare.light(r,'Nib','ffc44b',life);
  line.light(r,'Nib','41daff',life);
  mist.light(r,'Foam','6dccec',t=>breath(t)*.79);
  stars.light(r,'Aster','ffe29c',life);
  flash.light(r,'Nib','fff7c4',t=>fade(t,0,19,56,175),{step:15});
  sprites(r,'Aster',10,422,13,[0,0,72],['ffffe4','ffb863','16d1ff'],
    {speed:220,gravity:654,width:22,length:35,sizes:[3,9,0]});
}

module.exports={split};
