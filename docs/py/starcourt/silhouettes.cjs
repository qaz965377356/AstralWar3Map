'use strict';
const {Stroke,Mesh,PI,TAU,span,tip,add,sub,mul,polar,S,bell,fade,sat,min,max,sin,cos,
       mix,progress,out,round,abs,side,O,X,Y,Z,mats:C}=require('./cutwork.cjs');

// The three dashes end at 600, 600 and 440 local units. Preserve the endpoints
// and the centerline. The wider shape is only the wake left by the traveler.
function passage(r,p,style,len,width,height){
 const tail=new Stroke(r,p),lip=new Stroke(r,p),d=r.duration;
 const water=style==='water',rose=style==='rose',fox=style==='fox';
 const hi=fox?C.gold:rose?C.ruby:style==='quill'?C.iris:C.moon;
 for(const sign of [-1,1]){
   const delay=sign===1?0:29;
   const turn=t=>progress(t,delay,delay+d*.69);
   const id=tail.bone('Recurve'+sign,O,{
    move:t=>[len*.105*S(t,delay,delay+d*.61),0,3],
    scale:t=>{let u=turn(t);return [.57+.43*out(5*u),.087+.857*fade(u,0,.29,.5,1),.22+fade(u,0,.19,.48,1)]},
    rot:t=>[sign*(rose?-36:fox?43:11)*sin(PI*turn(t)),0,0],step:17});
   const main=u=>{
    const x=len*(.031+.806*u),w=span(u);
    if(style==='quill')return [x,sign*width*w*(1.37-.92*u),8+height*w*(.44+.38*cos(5*u))];
    if(rose)return [x,sign*width*w*(.21+.86*(1-u)+.23*sin(11*u)),9+height*w*(.91-.61*u)];
    if(fox)return [x,sign*width*w*cos(5.86*u+sign*.32),18+height*w*(.51+.41*sin(5.86*u+sign*.36))];
    return [x,sign*width*w*(.72+.25*sin(PI*2*u)),4+.27*height*w*(1-sign*sin(2*PI*u))];
   };
   tail.fold(id,main,u=>width*(rose?.226:.131)*tip(u),Z,
             {n:29,reverse:sign,glow:.21,bright:hi,lip:fox?C.dawn:p.edge,depth:water?.33:.72});
   for(let j=0;j<(rose?3:2);j++){
    const line=u=>add(main(.107*j+u*(.831-.124*j)),[0,sign*(9+8*j)*span(u),6+3*j]);
    tail.wire.band(id,line,u=>.2+1.88*span(u),Z,'line',16)
   }
   // A red notch actually folds shut, the fox tip burns up vertically,
   // and the spray breaks apart almost parallel to the ground.
   for(let j=0;j<3;j++){
    const pivot=main(.22+.234*j),time=delay+16+j*34;
    const v=t=>progress(t,time,time+.61*d);
    const b=lip.bone('Splinter'+sign+'_'+j,pivot,{
     scale:t=>.017+fade(v(t),0,.21,.35,1),
     move:t=>[len*.132*out(v(t)),sign*width*.57*v(t),height*(water?.29:rose?.43:.76)*span(v(t))],
     rot:t=>[sign*38*v(t),-(fox?76:23)*v(t),sign*(rose?74:27)*v(t)],step:21});
    const path=u=>add(pivot,[-len*.132*u,sign*width*(rose?.51*u:.17*sin(TAU*u)),height*(water?.22:.47)*tip(u)]);
    lip.fold(b,path,u=>width*(rose?.157:.095)*tip(u),Z,{n:10,bright:hi,reverse:sign,glow:.146});
    if(water)lip.color.gem(b,add(pivot,[16,0,13]),[6,0,2],[0,3,0],[2,0,8],C.moon)
   }
 }
 tail.submit(t=>fade(t,-18,53,d*.23,d*.66),t=>fade(t,-12,36,d*.16,d*.55),
             {under:.92,color:.93,step:17,tint:fox?'ffdb7a':rose?'ff426d':'b2fff8'});
 lip.submit(t=>fade(t,25,110,d*.46,d*.81),t=>fade(t,25,97,d*.38,d*.78),
             {under:.82,color:.81,glow:.77,step:19,tint:fox?'80eeff':p.light});
}

// Notched lift beneath the wing. The inner fingers unfold first, the
// outside fingers overtake them and the finer tip lines stay in motion.
function spread(r,p,R,H,count,hot=true){
 const member=new Stroke(r,p),glow=new Stroke(r,p);
 const d=r.duration;
 for(const side of [-1,1])for(let j=0;j<count;j++){
  const t0=15+j*24,spanMs=min(d*.72,545),height=H*(1-.52*j/count);
  const f=t=>progress(t,t0,t0+spanMs);
  const id=member.bone('Pinion'+side+'_'+j,[0,0,36],{
   rot:t=>[side*(32-42*out(f(t)*2.53)+24*S(f(t),.44,.92)),0,side*(12-23*S(f(t),.07,.57))],
   scale:t=>{let v=f(t);return [.06+.94*out(v*3.2),.045+.97*out(v*2.95),.055+fade(v,0,.217,.56,1)]},step:21});
  const edge=u=>[R*(-.17*u-.23*j/count-.088*span(u)),
    side*R*(.088+(.62+.34*j/count)*u),10+height*(.24+.42*u+.26*span(u))];
  member.fold(id,edge,u=>R*(.084-.021*j/count)*tip(u),X,{n:16,reverse:side,depth:.53,
    shade:hot?C.red:p.shade,bright:hot?C.flame:p.mid,glow:.15});
  glow.wire.band(id,u=>add(edge(u),[6,0,6+R*.048*span(u)]),u=>R*.008*tip(u),X,'line',17);
  const heel=edge(.48),tipAt=edge(.92),hook=add(edge(.73),[-3,side*R*.06,-R*.084]);
  const knuckle=add(edge(.72),[.045*R,side*.034*R,-.024*R]);
  glow.color.sheet(id,[heel,hook,knuckle],p.mid,[.29,.68,.93]);
  glow.color.sheet(id,[hook,tipAt,knuckle],p.edge,[.42,.98,.82]);
  glow.color.sheet(id,[heel,knuckle,tipAt],p.shade,[.25,.79,.45])
 }
 member.submit(t=>fade(t,-9,78,d*.29,d*.69),t=>fade(t,17,75,d*.24,d*.48),{step:19});
 glow.submit(t=>fade(t,31,116,d*.29,d*.79),t=>fade(t,23,103,d*.32,d*.77),{step:18,tint:hot?'ffd185':p.light})
}
function clasp(r,p,R,count){
 const h=new Stroke(r,p),d=r.duration;
 for(let j=0;j<count;j++){
  const a=TAU*j/count,s=j%2?1:-1,wait=(j%3)*29;
  const b=h.bone('Clasp'+j,O,{
   scale:t=>{const z=1.11-.49*S(t,wait,wait+196)+.124*bell(t,wait+261,55)+.21*S(t,310,d*.86);
     return [z,z,.075+fade(t,wait,wait+121,d*.4,d*.81)]},
   rot:t=>[0,0,-17+37*S(t,0,227)+12*S(t,236,d*.84)],step:24});
  const jaw=u=>polar(a+.62*u,R*(.71+.078*span(u)),14+R*(.15+.71*u+.16*span(u)));
  h.fold(b,jaw,u=>R*.116*span(u),polar(a+.24,1,.42),{n:17,reverse:s,glow:.084});
  h.wire.band(b,u=>polar(a+.64*u+.17,R*(.69+.051*span(u)),21+R*.77*u),u=>.21+R*.014*span(u),polar(a,1,0),'line',19);
 }
 h.submit(t=>fade(t,0,72,d*.29,d*.73),t=>fade(t,0,112,d*.28,d*.49),{color:.79,under:.8,glow:.97})
}
// Traveling streaks hug the spear's actual head rather than a second inferred
// flight curve. Their gradient reverses between release and recall.
function flights(r,p,returning){
 const head=r.m.Bones.find(x=>x.Name==='Arrow');
 if(!head)throw Error('Missing spear joint');
 const d=r.duration,h=new Stroke(r,p);
 for(let i=0;i<3;i++){
  const a=TAU*i/3+.3,mirror=returning?-1:1;
  const b=h.bone('BarbTail'+i,[638,0,36],{
   rot:t=>[mirror*(18+73*S(t,0,d*.78)),0,0],
   scale:t=>{const w=.17+.89*fade(t,0,d*.16,d*.47,d*.92);return [1,w,w]},step:20
  },head.ObjectId);
  function path(u){const q=side(a+.37*u,13+41*u-4*sin(PI*u),652-212*u);return add(q,[0,0,50])}
  h.fold(b,path,u=>9.8*tip(u),side(a,1),{n:16,glow:.29,reverse:mirror,bright:returning?C.moon:C.gold});
 }
 h.submit(t=>fade(t,-11,35,d*.41,d*.84),t=>fade(t,0,36,d*.42,d*.77),{color:.93})
}
module.exports={passage,spread,clasp,flights};
