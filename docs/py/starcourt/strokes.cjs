'use strict';
const {Rig,Stroke,PI,TAU,Mesh,O,X,Y,Z,span,tip,polar,add,F,fade,S,cos,sin,min,max,sat,bell,mats:C}=require('./cutwork.cjs');
const {drawBreak,vanishing,undertow}=require('./accents.cjs');
const {passage,spread,clasp,flights}=require('./silhouettes.cjs');
const {shear,guard,lance}=require('./impact.cjs');
const {crosscut,returnFlight,foambreak}=require('./current.cjs');
const {shuttle,plumes,dial,flames,eclipse,quillons}=require('./motifs.cjs');

// All positional values are local Warcraft units. Keep the interiors of
// hostile telegraphs open. The mesh at radius 300 in H018_Warning still
// owns its own timer, which the AI scales to the actual cast duration.
function warning(r,p){
 const m=new Mesh(),rim=new Mesh();
 for(let j=0;j<6;j++){
   const a=j*TAU/6+PI/6;
   const b=r.bone('Escape'+j,null,O,{
    scale:t=>{const s=.69+.17*S(t,128,1195)+.13*S(t,1200,1794);return [s,s,1]},step:48});
   const v=(u,d)=>polar(a+u,d,7);
   for(const s of [-1,1]){
     m.sheet(b,[v(.069*s,230),v(.052*s,230),v(0,265),v(0,280)],C.red,[.86,.91,.52,.39]);
     rim.band(b,u=>v(.063*s*(1-u),231+41*u),u=>.39+1.66*span(u),Z,'line',8)
   }
 }
 r.veil(m,t=>fade(t,12,180,1440,1790)*.77,{shade:145});
 r.glow(rim,'ff6031',t=>fade(t,8,174,1514,1780)*.71);
}
function compose(m,p,rig){
 const r=rig||new Rig(m);
 // Cue windows below correspond to individual damage pulses, in model ms.
 switch(p.name){
 case 'MirrorVerdict':drawBreak(r,p,[0,550,1150],437,159,.16,6);break;
 case 'LotusVerdict':drawBreak(r,p,[0],354,134,1.23,4);break;
 case 'Highwind':drawBreak(r,p,[0],304,111,2.32,4);break;
 case 'Yearburst':drawBreak(r,p,[0],303,152,1.32,5);break;
 case 'AstralInfall':drawBreak(r,p,[0],165,92,.61,4);break;
 case 'SunBloom':return drawBreak(r,p,[0],188,114,1.71,5);
 case 'H018_Briar':drawBreak(r,p,[0],231,127,.35,4);break;
 case 'H018_Coronation':drawBreak(r,p,[0],375,163,1.34,5);break;
 case 'H019_Judgement':drawBreak(r,p,[0],392,216,.08,5);break;
 case 'H015_FangBreak':drawBreak(r,{...p,light:'d09eff'},[0],258,216,1.14,5);break;
 case 'H017_Foxfire':return flames(r,p,93,91,3,14);
 case 'DawnBlade':return vanishing(r,p);
 case 'WhaleVortexRing':return undertow(r,p);
 }

 switch(p.name){
 case 'BloodAegis':return clasp(r,p,149,4);
 case 'Bulwark':return clasp(r,p,113,3);
 case 'KestrelDraw':return spread(r,p,124,108,3,false);
 case 'LuminaPrism':return shuttle(r,p,604,83);
 case 'AstralPrismLance':return shuttle(r,p,532,68);
 case 'H017_Stride':return passage(r,p,'fox',600,76,84);
 case 'H018_CrimsonStep':return passage(r,p,'rose',600,86,92);
 case 'Slip':return passage(r,p,'water',435,94,57);
 case 'H015_LightWhip':return shuttle(r,{...p,mid:C.gold,edge:C.dawn,light:'fffaaa'},621,66);
 case 'H019_Return':return flights(r,p,true);
 case 'H018_Briar':return eclipse(r,p,260,980);
 case 'H015_WindHit':return shear(r,p,123,.064,3);
 case 'TidalWake':return shuttle(r,p,578,44);
 case 'H016_Rekindle':return spread(r,p,139,137,3);
 case 'SunRend':return shear(r,p,262,.15,3);
 case 'Earthfall':return shear(r,p,249,-.32,5);
 case 'SkyRuin':return shear(r,p,354,1.56,7);
 case 'SunCrash':return guard(r,p,109,3);
 case 'SunShatter':return shear(r,p,131,.13,3);
 case 'BashAegisSeal':return guard(r,p,147,3);
 case 'Rampart':return guard(r,p,408,5);
 case 'Unfurl':return spread(r,p,216,224,4);
 case 'DragonTalon':return crosscut(r,p,174,8,441,.05);
 case 'Breath':return lance(r,p,598,86);
 case 'Caldera':return flames(r,p,189,198,5,27);
 case 'Molten':return shear(r,p,108,.86,3);
 case 'KestrelPierce':return shuttle(r,p,566,51);
 case 'KestrelRime':return plumes(r,p,102,109,3);
 case 'Highwind':return plumes(r,p,379,402,7,13);
 case 'LotusCourt':return returnFlight(r,p,272,0,570,4,.21);
 case 'LotusDescent':return plumes(r,p,191,284,4,48);
 case 'LotusStorm':return returnFlight(r,p,192,0,634,3,.56);
 case 'LotusVerdict':return returnFlight(r,p,377,64,1047,5,1.37);
 case 'AstralInfall':return crosscut(r,p,165,82,713,.53);
 case 'AstralFront':return quillons(r,p,286,158,927);
 case 'LuminaLane':return shuttle(r,p,447,21);
 case 'WhaleTideSplash':return foambreak(r,p,164,103,2,-.56);
 case 'WhaleMaelstrom':return foambreak(r,p,183,129,3);
 case 'WhaleGeyserPlume':return foambreak(r,p,218,195,3,-1.16);
 case 'TidalCut':return crosscut(r,p,146,2,648,.05);
 case 'SunThread':return shuttle(r,p,579,19);
 case 'JadeDial':return dial(r,p);
 case 'Yearburst':return returnFlight(r,p,328,41,844,4,.48);
 case 'CrossingEchoes':return crosscut(r,p,229,31,618,.48);
 case 'PetalCut':return crosscut(r,p,233,0,657,.41);
 case 'SpiralRain':return returnFlight(r,p,244,87,576,4,-.18);
 case 'MirrorVerdict':
  crosscut(r,p,306,0,483,-.14);
  returnFlight(r,p,385,510,598,5,.52);
  return crosscut(r,p,421,1145,701,1.12);
 case 'WingArc':return crosscut(r,p,159,7,522,-.04);
 case 'WingPath':return passage(r,p,'quill',600,63,68);
 case 'WingReturn':return shuttle(r,p,584,53);
 case 'WingHeart':return plumes(r,p,142,212,5,18);
 case 'LampPath':return shuttle(r,p,592,89);
 case 'LampTransfer':return shuttle(r,p,573,47);
 case 'LampBloom':return returnFlight(r,p,214,28,790,4,PI/4);
 case 'H015_VenomClaw':return crosscut(r,p,196,0,530,.37);
 case 'H015_FangCut':return crosscut(r,p,271,5,644,-.42);
 case 'H015_FangPath':return shuttle(r,p,571,67);
 case 'H015_FangBreak':return shear(r,{...p,mid:C.amethyst,edge:C.moon,light:'ebb4ff'},289,.08,5);
 case 'H016_Axe':return shear(r,p,185,-.41,3);
 case 'H016_Crater':return flames(r,p,193,188,5);
 case 'H016_Salvo':return lance(r,p,766,39);
 case 'H016_Sunfire':return lance(r,p,1003,114);
 case 'H016_Fault':return shear(r,p,254,0,4,47);
 case 'H017_Knot':return crosscut(r,p,241,21,834,.15);
 case 'H017_Converge':return returnFlight(r,p,236,34,744,4,.71);
 case 'H017_NineTails':return flames(r,p,295,249,6,99);
 case 'H018_Vesper':return eclipse(r,p,249,904);
 case 'H018_Coronation':return eclipse(r,p,443,1475);
 case 'H018_Warning':return warning(r,p);
 case 'H019_Lance':return flights(r,p,false);
 case 'H019_WingCut':return crosscut(r,p,329,6,582,-.14);
 case 'H019_Nova':return quillons(r,p,242,217,970);
 case 'H019_Judgement':return quillons(r,p,404,508,1528);
 case 'Shear':case 'Refraction':return shuttle(r,p,573,79);
 case 'Shatter':return crosscut(r,p,149,25,511,.66);
 case 'Rainfall':return foambreak(r,p,287,170,3,.6);
 case 'Fissure':return shear(r,p,143,.09,3);
 case 'Retort':return shear(r,p,126,PI-.32,3);
 case 'SwordImmortalRain':return returnFlight(r,p,170,0,534,3,-.08);
 }
}
module.exports={compose};
