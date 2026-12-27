'use strict';
const {fs,path,source,Mesh,mats:C,cos,sin,PI,TAU,Z,Y,X,polar,add,mul,anim,quat,encode,writeFile,effect}=require('../starcourt/mesh.cjs');
const {Veil}=require('../starcourt/vellum.cjs');
const groups=JSON.parse(fs.readFileSync(0,'utf8'));
const r=effect('TinglanReflection',1580,187,231,true),m=r.m;
const death=m.Sequences[1],last=death.Interval[0],end=last+242;
death.Interval[1]=end;
const b=r.bone('RainImage',null,[0,0,90],{
  move:(t,u)=>[0,0,6+2.88*sin(u*TAU)],rot:(t,u)=>[0,0,4*cos(u*TAU)],step:90});
const body=new Mesh(),ring=new Mesh(),light=new Veil(),gleam=new Veil(),arc=new Veil();
for(const group of groups){
  const n=body.size,cap=group.name==='TwinCarp';
  for(let i=0;i<group.xyz.length;i+=3){
    const [x,y,z]=group.xyz.slice(i,i+3);
    const hue=group.name==='Indigo'?C.sea:cap?C.celadon:C.mint;
    body.color([x,y,z],b,hue,.15+z*.002+.28*cos(z*.172+.68)+.22*sin((x+y)*.085))
  }
  body.faces.push(...group.idx.map(k=>n+k));
  if(cap){
    for(let j=0;j<48;j++){
      const p=group.xyz.slice((group.xyz.length/3-48+j)*3,(group.xyz.length/3-47+j)*3);
      const k=group.xyz.length/3-48+(j+1)%48;
      const q=group.xyz.slice(k*3,k*3+3);
      if(p.length===3&&q.length===3&&Math.hypot(...q.map((v,n)=>v-p[n]))<18){
        ring.pipe(b,u=>p.map((v,i)=>v+(q[i]-v)*u),.682,C.mint,1,4);
        if(j%6===0)gleam.glint(b,p,7)
      }
    }
    ring.pipe(b,u=>[6-41*u,-15-27*u,106+66*u],.95,C.mint,1,5)
  }
}
const halo=r.bone('ReflectionRipples',null,[0,0,0],{rot:(t,u)=>[0,0,360*u],step:79});
for(let i=0;i<4;i++){
  const p=u=>polar(PI*.5*i+1.35*u,82+16*sin(PI*u),7.5+u*6);
  arc.stroke(halo,p,u=>1.42+3.7*sin(PI*u),Z,21);
  gleam.glint(halo,p(.71),8.7);
  for(let j=0;j<3;j++){
    const point=polar(i*1.571+.41*j,47+6*j,34+26*j+i*9);
    light.glint(halo,point,5+j)
  }
}
r.veil(body,(t,u)=>.46+.056*sin(2*TAU*u),{shade:17});
r.veil(ring,.84);gleam.light(r,'Aster','c2fffb',.81);arc.light(r,'Nib','42ffd6',.97);
light.light(r,'Aster','77f9ff',(t,u)=>.6+.32*cos(TAU*u));
for(const row of m.GeosetAnims){
  const start=row.Alpha.Keys[0].Vector[0];
  row.Alpha=anim([...row.Alpha.Keys.filter(k=>k.Frame<last).map(k=>[k.Frame,k.Vector]),
    [last,start],[last+97,start*.52],[end,0]])
}
m.Nodes[b].Translation=anim([...m.Nodes[b].Translation.Keys.filter(k=>k.Frame<last).map(k=>[k.Frame,k.Vector]),
  [last,[0,0,6]],[last+100,[0,0,18]],[end,[0,0,55]]]);
require('../starcourt/phrases.cjs').orchestrate(m,'rain/vfx/Mirror.mdx');
const raw=encode(m);
writeFile(path.join(process.argv[2],'rain/vfx/Mirror.mdx'),raw);
console.log('Mirror',body.faces.length/3,'tris',raw.length,'bytes')
