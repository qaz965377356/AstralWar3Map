// Lacquer thorns and the red eclipse. The old pentagram is deliberately
// only a ground cue. Its counterweight is a pearl in a moving metal setting.
'use strict';
const {O,X,Y,Z,PI,TAU,Mesh,mats:C,add,sub,mul,polar,min,max,sin,cos,sat,mix,spline,fade,S,bell,abs,weight,unit,cross}=require('./mesh.cjs');
const {Veil,ease}=require('./vellum.cjs');
const {temper,crest}=require('./legends.cjs');
const T=(ctrl,u)=>spline(ctrl,u).slice(0,3);
function night(r,name){
 const rising=name.endsWith('Eclipse'),soul=new Mesh(),gold=new Mesh(),shadow=new Mesh();
 const red=new Veil(),wire=new Veil(),gem=new Veil(),light=new Veil(),blood=new Veil();
 const frame=rising?r.bone('MoonFollow',r.root,O):r.root;
 // Inherit only Rise's translation. Its spin belongs to the old sphere, not
 // the two long wings: a 90-degree rotation hid them in the game camera.
 if(rising){
  r.m.Nodes[frame].Translation=r.m.Nodes[0].Translation;
  r.m.Nodes[frame].Scaling=r.m.Nodes[0].Scaling
 }
 const env=rising?t=>fade(t,16,188,779,951):t=>fade(t,0,111,547,1186);
 const base=rising?O:[0,0,235];
 const crown=r.bone('Ruby',frame,base,{rot:(t,u)=>[11*sin(u*4),8*cos(PI*u),rising?(-17+33*S(u,0,.8)):-44*S(u,0,.47)],
  move:(t,u)=>rising?O:[0,0,-153+193*S(t,0,236)-73*S(t,444,1015)],step:46});
 if(rising){
  // Give the distant moon a dark hemisphere, a vermilion edge and a
  // travelling crescent. Glints are distributed along the metal, not a quad.
  soul.globe(crown,O,[88,88,88],C.ink,29,15);
  const eclipse=u=>[97*cos(TAU*u),81*sin(TAU*u),47*sin(TAU*u)];
  gold.pipe(crown,eclipse,()=>4.2,C.ruby,44,6);
  red.stroke(crown,eclipse,u=>12+5*cos(TAU*u),[0,-.51,.86],61);
  wire.stroke(crown,eclipse,u=>2.2+sin(6*PI*u),[0,-.51,.86],73);
  for(let k=0;k<2;k++){
   const b=r.bone('Nadir'+k,crown,O,{rot:(t,u)=>[17*sin(u*6),12*cos(u*5),174*ease(u)],step:41});
   const f=u=>{const a=PI*(u*1.3+k);return [85*cos(a),47*sin(a),72*sin(a)]};
   red.stroke(b,f,u=>18*sin(PI*u),[0,1,-.6],32);
   wire.stroke(b,f,u=>4.4*sin(PI*u)**.47,[0,1,-.6],32);
   gem.glint(b,f(.19),26);
   for(let i=1;i<=7;i++)gem.glint(b,f(i/8),8)
  }
 }
 for(let s of [-1,1]){
  const h=add(base,[s*67,0,14]);
  const p=r.bone('Mantle'+s,crown,h,{rot:(t,u)=>[14*sin(PI*u),s*(-39+59*S(t,14,254)-42*S(t,rising?606:316,rising?915:978)),s*(8+9*sin(u*7))],step:44});
  const spread=rising?1:1.27;
  const point=(u,v)=>add(base,[s*(37+(231+43*v)*spread*u),39*sin(PI*u)+19*v*u,18+108*sin(2.52*u)+91*u**3-113*v*(.17+.85*u)]);
  const joints=[p,...[.39,.61,.81].map((u,i)=>r.bone('Vault'+s+'_'+i,p,point(u,0),{rot:(t,k)=>[
   11*cos(7*k-i*.68),s*18*sin(8*k-i*.69),s*12*sin(9*k-i*.53)],step:53}))];
  const bind=u=>weight(joints,u);
  const spine=Array.from({length:9},(_,i)=>[...point(i/8,0),.06+12*sin(PI*i/8)**.65]);
  soul.leaf(bind,spine,Y,C.onyx,C.ruby,24);
  wire.stroke(bind,u=>point(u,.046),u=>2.6*sin(PI*u),Y,38);
  red.stroke(bind,u=>point(u,.16),u=>17*sin(PI*u),Y,29);
  for(let k=0;k<4;k++){
   const start=.11+.197*k,end=start+.178;
   const feather=(u,v)=>point(mix(start,end,u)-v*.1,v*(1.2-.66*sin(PI*u)));
   let prev;
   for(let i=0;i<=13;i++){
    const u=i/13,b=bind(mix(start,end,u)),o=shadow.size;
    for(let j=0;j<=4;j++){
     const v=j*.25,pos=add(feather(u,v),[0,v*8*sin(PI*u),0]);
     shadow.color(pos,b,j===4?C.red:j===3?C.ruby:C.onyx,.34+.36*u+.19*v);
     if(j>0&&i>0)shadow.quad(prev+j-1,prev+j,o+j,o+j-1)
    }
    prev=o
   }
   const arm=u=>feather(.984,u);
   gold.pipe(bind(end),arm,u=>2.8*(1-u)+.28,C.ruby,11,5);
   wire.stroke(bind(end),arm,u=>2.2*sin(PI*u),Y,12);
   gem.glint(bind(end),arm(.84),11);
   blood.grid(u=>bind(mix(start,end,u)),feather,18,6)
  }
 }
 if(!rising){
  for(let i=0;i<7;i++){
   const b=r.m.Bones.find(q=>q.Name.endsWith('Diadem'+i)).ObjectId;
   const a=TAU*i/7,root=Array.from(r.m.PivotPoints[b]),v=polar(a+PI/2,1,.14);
   const f=(u,k)=>add(root,polar(a+k*.27*sin(PI*u),67*u+19*sin(5*u),-43+(124+41*cos(5*a))*u));
   const ctrl=Array.from({length:8},(_,j)=>[...f(j/7,0),.05+15*sin(PI*j/7)**.72]);
   soul.leaf(b,ctrl,polar(a,1,.27),C.ruby,C.dawn,11);
   for(let k of [-1,1])wire.stroke(b,u=>f(u,k),u=>2.6*sin(PI*u),v,18);
   gold.gem(b,f(.74,0),mul(v,9),polar(a,5,0),[0,0,19],C.red);
   gem.glint(b,f(.88,0),14)
  }
  crest(r,'Nocturne',368,123,38,813,'c72153',-.51,.26)
 }
 temper(r,shadow,t=>.94*env(t));temper(r,soul,t=>.99*env(t));temper(r,gold,env);
 red.light(r,'Nib','ed0a45',env);wire.light(r,'Nib','ff9d85',env);
 gem.light(r,'Aster','ffc2ad',env);blood.light(r,'Foam','ee0a39',t=>.63*env(t))
}
function rose(r,name){
 const thorn=name.endsWith('Briar'),corridor=name.endsWith('Step'),short=name.endsWith('Vesper');
 const count=corridor?4:thorn?7:5;
 const m=new Mesh(),g=new Mesh(),wine=new Veil(),spec=new Veil(),dew=new Veil();
 const R=short?185:thorn?223:86;
 for(let i=0;i<count;i++){
  const a=TAU*i/count+.53,s=i%2?1:-1;
  const b=r.bone('Vine'+i,r.root,O,{
   rot:(t,u)=>corridor?[23*sin(9*u+i),0,0]:[0,0,35*ease(u/.57)],
   scale:(t,u)=>{const e=.1+.95*ease((u-.019*(i%3))/.26);return [corridor?1:e,corridor?1:e,.1+fade(u,0,.18,.31,.75)]},step:37});
  const f=u=>corridor?[31+539*u,s*(17+37*sin(PI*u+i)),34+27*sin(8*u+i)]:
   polar(a+(thorn?.76:1.62)*u,R*(.43+.63*u+.16*sin(5*u)),8+(thorn?247:113)*u+54*sin(PI*u));
  const v=corridor?Z:polar(a,1,.64);
  const ctrl=Array.from({length:10},(_,j)=>[...f(j/9),.14+(thorn?9:5)*sin(PI*j/9)**.68]);
  m.leaf(b,ctrl,v,C.onyx,C.ruby,21);
  wine.stroke(b,f,u=>12*sin(PI*u)**.54,v,23);
  spec.stroke(b,u=>add(f(u),mul(v,7*sin(u*PI))),u=>2.2*sin(PI*u),v,22);
  for(let k=1;k<6;k++){
   const u=k*.147,q=f(u),side=corridor?[0,26*cos(k),17]:polar(a+1.25*k,24,27);
   g.leaf(b,[[...q,5],[...add(q,mul(side,.59)),3],[...add(q,side),.1]],Z,C.ruby,C.red,6);
   dew.glint(b,add(q,side),9)
  }
 }
 const env=(t,u)=>fade(u,0,.127,.34,.79);
 temper(r,m,env);temper(r,g,env);
 wine.light(r,'Nib','e40a3b',env);spec.light(r,'Nib','ff76a6',env);dew.light(r,'Aster','ffbabb',env)
}
module.exports={night,rose};
