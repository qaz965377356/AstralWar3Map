'use strict';
// Each palette refers to a painted row of CourtSilk. The last two numbers
// are the hand-off to the afterstroke, in ms, and the width of its bend.
const {mats:C,path,assert}=require('./mesh.cjs');
const families={
 marshal: [C.onyx,C.red,C.flame,C.dawn,'ffb64e',39,.18],
 bastion: [C.ink,C.steel,C.gold,C.snow,'ffdf91',65,.24],
 drake:   [C.onyx,C.red,C.flame,C.gold,'ff9132',76,.56],
 wind:    [C.ink,C.sea,C.mint,C.snow,'a9fff1',34,.42],
 lotus:   [C.ink,C.celadon,C.mint,C.snow,'79ffdd',83,1.47],
 prism:   [C.ink,C.iris,C.moon,C.gold,'fff1ae',60,.62],
 tide:    [C.ink,C.sea,C.moon,C.snow,'71e7ff',113,1.26],
 jade:    [C.ink,C.celadon,C.gold,C.dawn,'ffedaf',78,.82],
 mirror:  [C.ink,C.iris,C.moon,C.dawn,'daefff',52,1.13],
 raven:   [C.onyx,C.amethyst,C.iris,C.moon,'bdadff',64,.86],
 lamp:    [C.ink,C.celadon,C.gold,C.dawn,'ffe0a1',104,1.04],
 fang:    [C.ink,C.celadon,C.mint,C.snow,'ccff95',40,.27],
 forge:   [C.onyx,C.red,C.flame,C.dawn,'ffb742',72,.29],
 fox:     [C.onyx,C.ruby,C.flame,C.gold,'ffb277',77,1.65],
 rose:    [C.onyx,C.amethyst,C.ruby,C.dawn,'ff6696',96,1.48],
 oath:    [C.ink,C.sea,C.gold,C.snow,'fff1bf',50,.38],
 rain:    [C.ink,C.sea,C.mint,C.gold,'a6efff',82,1.29],
 danger:  [C.onyx,C.red,C.ruby,C.flame,'ff4836',55,.39],
 ether:   [C.ink,C.iris,C.moon,C.snow,'adccff',70,.69]
};
const cast=new Map();
function bind(family,kind,names){
 for(const name of names.split(/\s+/).filter(Boolean)){
   assert(!cast.has(name),'Duplicate choreography for '+name);
   cast.set(name,[family,kind]);
 }
}
// Impact is already running when the object spawns. Cuts retain a narrow
// leading edge. Tracks and cues stay anchored to their owner's coordinates.
bind('marshal','cut','SunRend WarlordCleaveArc');
bind('marshal','track','LeapTrace');
bind('marshal','impact','Earthfall SkyRuin Grasp Rupture BloodNova BloodReturn WarlordCataclysm WarlordQuakeRing');
bind('marshal','guard','BloodAegis WarlordBloodAura');
bind('bastion','guard','Bulwark AegisSeal SunMantle Rampart');
bind('bastion','impact','BashAegisSeal AegisRend SunCrash SunShatter Edict1 Edict2 Edict3 Fracture Glint');
bind('drake','rail','Breath DragonBreathCone DragonLanceThrust');
bind('drake','cut','DragonTalon Spines');
bind('drake','guard','EmberSeal Scales Unfurl CinderField DragonTransformBurst DragonDomainAura');
bind('drake','impact','Molten Caldera Spall Kindle Fault DragonMeteorStrike DragonCataclysm');
bind('wind','rail','RangerWindLance KestrelPierce RangerPierceBeam');
bind('wind','track','WindCrease KestrelFlight KestrelDraw RangerSplitArrow GaleSeal RangerGaleTrap');
bind('wind','salvo','Rime KestrelRime Highwind KestrelSunfall Sunfall RangerStarfallRain RangerFrostVolley');
bind('wind','impact','KestrelHit');
bind('lotus','guard','AzureJian DawnJian QingLotusSeal LotusGuard');
bind('lotus','cut','LotusTwin LotusBreaker');
bind('lotus','salvo','LotusStorm LotusCourt LotusDescent SwordImmortalRain');
bind('lotus','impact','LotusEmber LotusContact LotusVerdict');
bind('prism','track','LuminaLink AstralBolt');
bind('prism','guard','LuminaPrism AstralGravityRing AstralSeraph');
bind('prism','rail','LuminaLane AstralPrismLance');
bind('prism','charge','AstralEve');
bind('prism','impact','LuminaSpark AstralFront AstralInfall AstralBeamImpact AstralSupernova');
bind('prism','rail','AstralBeamRay');
bind('prism','guard','AstralCrownHalo');
bind('prism','track','AstralBeamWake');
bind('tide','rail','WhaleHydroJet');
bind('tide','track','WhaleBubbleBolt WhaleSpiritUlt');
bind('tide','swirl','WhaleMaelstrom WhaleVortexRing');
bind('tide','impact','WhaleTideSplash WhaleGeyserPlume');
bind('jade','cut','TidalWake TidalCut TidalEcho');
bind('jade','rail','SunThread');
bind('jade','track','JinhsiSwordBolt');
bind('jade','charge','JadeHerald Yearfall JadeDial');
bind('jade','impact','SunBloom Yearburst');
bind('jade','guard','JadeAscent');
bind('mirror','cut','PetalCut SwordEcho CrossingEchoes');
bind('mirror','salvo','SpiralRain MirrorVerdict SixfoldSeal');
bind('mirror','track','SilkStep');
bind('mirror','impact','EchoFlash');
bind('raven','cut','WingArc WingReturn');
bind('raven','track','WingPath WingEcho');
bind('raven','guard','SoulWard WingSeal WingLock');
bind('raven','impact','WingHeart');
bind('lamp','guard','SoulLantern LampMark LampLock');
bind('lamp','track','LampPath LampTransfer');
bind('lamp','impact','LampBloom');
bind('fang','cut','H015_VenomClaw H015_VenomFan H015_LightWhip H015_WindWing H015_WindScar H015_FangCut');
bind('fang','track','H015_FangPath');
bind('fang','impact','H015_WindHit H015_VenomBite H015_FangCrack H015_FangBreak');
bind('forge','cut','H016_Axe');
bind('forge','charge','H016_Brand H016_Crown');
bind('forge','rail','H016_Sunfire H016_Salvo');
bind('forge','impact','H016_Crater H016_Rekindle H016_Fault');
bind('fox','track','H017_Stride H017_Familiar H017_Foxfire H017_Recall H017_Lanterns');
bind('fox','swirl','H017_Knot H017_Festival H017_Converge');
bind('fox','impact','H017_NineTails');
bind('rose','cut','H018_Vesper Crescent RemiCleave');
bind('rose','track','H018_CrimsonStep Comet Shift RemiWake');
bind('rose','charge','H018_Omen H018_Eclipse NightfallCharge Eclipse RemiUndertow');
bind('rose','impact','H018_Briar H018_Coronation Thorns Vortex Nightfall NightfallImpact Judgment Crater RemiTribunal RemiFallout RemiFault RemiShatter');
bind('oath','cut','H019_Lance H019_Return H019_WingCut');
bind('oath','charge','H019_Omen DawnBlade');
bind('oath','impact','H019_Nova H019_Judgement');
bind('rain','cut','Shear Refraction');
bind('rain','track','Slip Mirror Pilgrims Rainfall Aureate');
bind('rain','guard','MoonGate RainCourt Mantle OpenFan Reversal');
bind('rain','impact','Cloudbreak Cascade Brocade Pearl Nick Dew Shatter Ripple');
bind('danger','cue','Danger Edge Share H018_Warning');
bind('danger','impact','Calamity Cataclysm Fissure WebStrike Starcut WebDash Retort');
bind('ether','charge','Offering Unseal Threshold');
bind('ether','swirl','VoidTear FrostCage WardOrbit');
bind('ether','track','HeldStar Tether Wisp WaySpark');
bind('ether','guard','Haven Manacle SoulRest VotiveCup');
bind('ether','impact','ChainBreak SpringArrival SpringTide');
bind('jade','guard','GuidingStar ScaleWard');
bind('jade','impact','Invocation StarDew Starfall');
bind('prism','impact','Daze Recharge Mend VfxSpellHolyAura');
bind('ether','cut','VfxSlashCross VfxSlashHorizontal VfxSlashHeavyCleave');
bind('ether','track','VfxSpellArcaneOrb');
bind('ether','impact','VfxShockwaveCone VfxShockwaveRing VfxSpellFrostNova VfxSpellFireBurst');
const marks={Rift:'marshal',Aegis:'bastion',Ember:'drake',Gale:'wind',Lotus:'lotus',Prism:'prism',Tide:'tide',Lunar:'rose'};
const elements={Fire:'drake',Light:'prism',Thunder:'mirror',Water:'tide',Frost:'wind',Vapor:'tide',Conduct:'wind',Melt:'forge',Freeze:'prism',Overload:'forge',Wildfire:'drake',Aurora:'lotus',Arcwater:'mirror',Judgement:'oath',Spring:'jade',ElementReactBurst:'ether'};
const exclude=/^(?:wave\/units|loot\/models|common\/models\/Common)\//;
function direction(rel){
 const name=path.basename(rel,'.mdx');
 if(exclude.test(rel)||name.startsWith('Common'))return;
 let spec=cast.get(name);
 if(rel.startsWith('common/models/')){
   const v=name.match(/^(Rift|Aegis|Ember|Gale|Lotus|Prism|Tide|Lunar)(Seal|Path|Coda|Spark|Mantle)$/);
   if(v)spec=[marks[v[1]],v[2]==='Path'?'track':['Coda','Spark'].includes(v[2])?'impact':'guard'];
 }
 if(rel.startsWith('elements/models/'))spec=[elements[name.replace(/^Element(Mark|Enchant)/,'')],/^Element(Mark|Enchant)/.test(name)?'badge':'reaction'];
 if(/^Rift\d+$/.test(name))spec=['ether','swirl'];
 if(rel.startsWith('Crimson/'))spec=['rose',spec?.[1]||'impact'];
 assert(spec&&families[spec[0]],'Assign a combat direction for '+rel);
 const [family,kind]=spec;
 const [dark,shade,mid,edge,light,lag,bend]=families[family];
 return {name,rel,family,kind,dark,shade,mid,edge,light,lag,bend};
}
module.exports={direction,families};
