// Absolute combat keys in bind space. Local +X faces the target, +Z is up.
// Use a common contact time with different gestures, weight and follow-through.
function quat(x,y,z) {
    const [a,b,c]=[x,y,z].map(v=>v*Math.PI/360);
    const [s,t,u]=[a,b,c].map(Math.sin), [l,m,n]=[a,b,c].map(Math.cos);
    return [s*m*n-l*t*u, l*t*n+s*m*u, l*m*u-s*t*n, l*m*n+s*t*u];
}
// A brief native attack accent, bound to Root. No timers or per-swing Lua effects.
function trail(m,id,color) {
    const vs=[],uv=[],faces=[];
    function strip(curve) {
        const steps=18;
        for(let i=0;i<=steps;i++){
            const t=i/steps, n=vs.length/3;
            for(const s of [-1,1]){
                vs.push(...curve(t,s*Math.sin(Math.PI*t)**.68));
                uv.push(t,(s+1)/2);
            }
            if(i)faces.push(n-2,n-1,n,n,n-1,n+1);
        }
    }
    if(['H007','H009','H010'].includes(id)) {
        const z=id==='H010'?50:87;
        const n=id==='H007'?2:id==='H009'?4:3;
        for(let i=0;i<n;i++)strip((t,w)=>{
            const a=i*2*Math.PI/n+t*(id==='H007'?.65:3.6);
            const r=(1-t)*(id==='H010'?42:31)+6*w;
            return [15+75*t,Math.cos(a)*r,z+Math.sin(a)*r];
        });
        strip((t,w)=>[25+69*t,4*w,z+w*2]);
    } else {
        for(let k=0;k<2;k++)strip((t,w)=>{
            const a=-1.53+2.66*t+.19*k, r=78-14*k+(k?3:10)*w;
            return [r*Math.cos(a),r*Math.sin(a),43+42*t+4*w+8*k];
        });
    }
    const tex=m.Textures.push({Image:'common\\textures\\LightFoil.blp',ReplaceableId:0,Flags:0})-1;
    const mat=m.Materials.push({PriorityPlane:3,RenderMode:1,Layers:[
        {FilterMode:4,Shading:145,TextureID:tex,TVertexAnimId:null,CoordId:0,Alpha:1}
    ]})-1;
    const i=m.Geosets.push({...m.Geosets.at(-1),Vertices:new Float32Array(vs),
        Normals:new Float32Array(vs.map((_,k)=>k%3===2?1:0)),TVertices:[new Float32Array(uv)],
        Faces:new Uint16Array(faces),VertexGroup:new Uint8Array(vs.length/3),
        Groups:[[0]],TotalGroupsCount:1,MaterialID:mat})-1;
    const alpha=new Map();
    for(const {Name,Interval:[lo,hi]} of m.Sequences){
        alpha.set(lo,0);alpha.set(hi,0);
        if(!Name.startsWith('Attack'))continue;
        for(const [t,v] of [[170,0],[227,.48],[285,1],[348,.81],[505,0]])alpha.set(lo+t,v);
    }
    m.GeosetAnims.push({GeosetId:i,Flags:2,Color:new Float32Array(color),
        Alpha:{LineType:1,GlobalSeqId:null,Keys:[...alpha].sort((a,b)=>a[0]-b[0]).map(
            ([Frame,v])=>({Frame,Vector:new Float32Array([v])}))}});
}
function animate(m,id,color) {
    if(id!=='H008')trail(m,id,color);
    const bones=Object.fromEntries(m.Bones.map(b=>[b.Name.replace(/^Bone_/,''),b]));
    const armored=!!bones.MainSword, guard=id==='H004', bow=id==='H007', whale=id==='H010';
    const weight={H001:1.23,H004:.80,H005:1,H006:1.14,H007:.87,H008:1.06,H009:.80,H010:1.12,H011:1.02}[id];
    m.Info.BlendTime=65;
    for(const {Name,Interval:[lo,hi]} of m.Sequences) {
        if(!/^(Attack|Spell)/.test(Name)) continue;
        const hit=Name.startsWith('Attack'), back=Name.endsWith('2');
        const channel=Name==='Spell Channel', slam=Name==='Spell Slam';
        const loop=channel && !armored && !bow;
        // milliseconds, anticipation, extension, delayed recoil, vertical lift
        const keys=loop?[
            [0,.18,.6,.14,8],[130,.55,.42,.2,6],[280,0,1,0,14],[470,0,.9,1,17],
            [730,.12,.65,.45,10],[930,.3,.58,0,7],[1230,0,.94,.25,14],
            [1480,0,.88,.75,15],[1760,.12,.72,.35,11],[hi-lo,.18,.6,.14,8]
        ]:[
            [0,0,0,0,0],[68,.53,0,0,-1],[hit?156:117,1,0,0,-3],
            [hit?214:164,.68,.16,0,-2],[hit?285:222,0,1,.12,channel?10:slam?-3:1],
            [hit?357:304,0,.94,.82,channel?14:slam?-4:2],
            [455,0,.56,1,channel?9:0],[612,.12,.21,.4,-1],[795,0,.04,.05,0],[hi-lo,0,0,0,0]
        ];
        const tracks=new Map();
        for(const [ms,a,p,r,h] of keys) {
            const pose=(name,v,k='Rotation')=>{
                const b=bones[name];
                if(!b) return;
                let track=b[k]??={LineType:1,GlobalSeqId:null,Keys:[]};
                if(!tracks.has(track)){
                    if(track.LineType!==1 || track.GlobalSeqId!=null)throw Error(name);
                    track.Keys=track.Keys.filter(t=>t.Frame<lo||t.Frame>hi);
                    tracks.set(track,true);
                }
                track.Keys.push({Frame:lo+ms,Vector:new Float32Array(k==='Rotation'?quat(...v):v)});
            };
            const move=(name,x,y,z)=>pose(name,[x,y,z],'Translation');
            const dir=back?-1:1, power=channel?1.12:1;
            const swing=(hit?dir:slam?-.58:.52)*(p*33-a*39+r*11)*weight;
            const lean=weight*((slam?26:channel?-9:14)*p-14*a+5*r);
            const stride=weight*(p*(channel?3:10)-6*a+2*r);
            move('Root',stride,dir*(a*2-r*2),h*(whale?2:1));
            pose(armored?'Pelvis':'Hips',[dir*(a*4-p*5),lean*.25,swing*.32]);
            pose('Spine',[0,lean*.2,0]);
            pose('Chest',[dir*(6*p-7*a),lean*(armored?.75:.55),swing*.68]);
            pose('Head',[0,-lean*.72,-swing*.74]);
            for(const [side,s] of [['L',1],['R',-1]]) {
                // Counter-rotate support leg and flex the other knee through the stride.
                pose('Leg'+side,[s*(p*6+a*3),stride*(whale?1.9:1.2)-lean*.25+s*dir*(9*p+5*a),-swing*.24]);
                pose('UpperLeg'+side,[s*(a*4+p*5),stride*.92-lean*.25-8*a+s*dir*(7*p-4*a),-swing*.27]);
                pose('LowerLeg'+side,[0,15*a+8*p-s*dir*8*p,0]);
                pose('Ribbon'+side,[s*(18*a-19*p+13*r),r*18-13*a,-swing*.54+s*14*r]);
                pose('Wing'+side,[s*(24*p-19*a-13*r),-12*r,s*(18*a-28*p+19*r)]);
                pose('FinEar'+side,[s*(24*p-22*a-25*r),0,-swing*.7]);
                pose('HairBack'+side,[0,18*r-12*a,-swing*.62]);
            }
            if(armored) {
                // Sweep from the shoulder. Counter-pitch the grip so the tip clears the floor.
                const raise=channel?103:slam?36:hit?49:78;
                const lift=-(slam?102:hit?45:72)*a-raise*p-23*r;
                pose('ArmR',[-22*a-14*p,lift,dir*(13*p-24*a+10*r)]);
                pose('ForearmR',[0,-26*a-12*p,10*p]);
                pose('MainSword',[15*dir*(p-a),-lift*.8+(slam?20:6)*p+6*a,dir*(17*r-11*a)]);
                pose('ArmL',[25*a+(guard?6:33)*p,guard?18*a-42*p:hit?-(30*a)+23*p:-68*p,14*a-17*p]);
                pose('ForearmL',[0,guard?40*p:-26*a-17*p,-16*p]);
                for(let i=1;i<=5;i++) {
                    const side=i===1?0:i%2===0?1:-1;
                    move('FlySword'+i,32*p-12*a+7*r,side*(18*a+12*r),14*a+(i%2?13:3)*p);
                    pose('FlySword'+i,[side*15*a,35*p-22*a,-swing+side*22*r]);
                }
            } else {
                // Kestrel keeps the bow upright while the string hand draws back.
                const draw=bow&&hit;
                pose('UpperArmR',[-27*a-16*p,draw?-53*(a+p):-16*a-(channel?99:76)*p,draw?34*a+23*p:24*p-31*a]);
                pose('LowerArmR',[0,draw?51*(a+p):-42*a-20*p,draw?-18*p:15*p]);
                pose('UpperArmL',[28*a+21*p,draw?-55*a+24*p:hit?(-42*a+29*p):(-38*a-90*power*p),draw?-31*a+26*p:28*a-26*p]);
                pose('LowerArmL',[0,draw?-40*a:-27*a-14*p,-19*a]);
                pose('HairFlow',[0,-11*a+26*r-6*p,-swing*.42]);
                pose('HairBackC',[0,-18*a+24*r,-swing*.65]);
                // Counter-pitch the fluke as the hips twist through the attack.
                pose('TailBase',[-5*a,14*a+6*p+5*r,19*a-26*p]);
                pose('TailMid',[0,6*a-5*r,18*a+28*p-25*r]);
                pose('TailTip',[0,-4*p,34*r-16*a]);
                move('Broadblade',17*a+56*p+19*r,dir*(-32*a+24*p+33*r),19*a+9*p-14*r);
                pose('Broadblade',[0,35*a+78*p+28*r,dir*(-69*a+18*p+55*r)]);
            }
        }
        for(const t of tracks.keys())t.Keys.sort((a,b)=>a.Frame-b.Frame);
    }
}
module.exports=animate;

