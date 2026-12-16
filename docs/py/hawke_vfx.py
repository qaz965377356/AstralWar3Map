"""H004. Rings use the director's 185-unit reference radius. Time is in ms."""
import argparse
from math import sin, cos, pi, tau
from pathlib import Path

from random import Random

from dragon_vfx import Effect, scale, polar, taper
from build_pojun_vfx import bands
from hawke_brushes import brushes, NAMES as BRUSHES

DEST = Path(__file__).resolve().parents[2]/"map/resource/founders/vfx"
INK, AZURE, ICE = (.016,.042,.14),(.04,.42,1),(.49,.96,1)
GOLD, IVORY, VIOLET = (1,.52,.074),(1,.92,.56),(.45,.16,1)


class Sun(Effect):
    def __init__(self,name,end,bound=216):
        super().__init__(name,end,bound)
        self.data.update(textures=["founders\\vfx\\"+n+".blp" for n in BRUSHES],
            tex_anims=[[(0,0,0,0),(end,-end/490,0,0)],[(0,0,0,0),(end,end/710,0,0)]],
            materials=[dict(tex_id=tex,filter_mode=mode,two_sided=True,unshaded=True,
                            no_depth_set=True,tex_anim_id=anim)
                       for tex,mode,anim in [(0,"Blend",None),(0,"AddAlpha",None),
                                             (1,"AddAlpha",0),(1,"AddAlpha",1),
                                             (4,"AddAlpha",None),(5,"Blend",None),
                                             (7,"AddAlpha",None),(8,"AddAlpha",None),
                                             (9,"AddAlpha",None),(2,"AddAlpha",None),
                                             (8,"Blend",None),(7,"Blend",None),(10,"AddAlpha",None)]])

    def save(self,folder):
        # Keep only materials and textures actually consumed by this MDX.
        data=self.data
        mids=sorted({g["material_id"] for g in data["geosets"]})
        data["materials"]=[data["materials"][i] for i in mids]
        for geo in data["geosets"]:
            geo["material_id"]=mids.index(geo["material_id"])
        users=data["materials"]+data["emitters"]
        tids=sorted({entry["tex_id"] for entry in users})
        data["textures"]=[data["textures"][i] for i in tids]
        for entry in users:
            entry["tex_id"]=tids.index(entry["tex_id"])
        super().save(folder)

    def stroke(self,bone,paths,color,gain,start=0,stop=None,material=1,width=1):
        self.layer(bone,bands(paths,width),color,gain,start,stop)
        self.data["geosets"][-1]["material_id"]=material

    def motes(self,at,count,z,area,speed,palette,*,heavy=False,power=1):
        life=min(.47 if heavy else .31,(self.end-at-18)/1000)
        self.data["emitters"].append(dict(name="Gilt"+str(at),parent=0,pivot=(0,0,z),
            tex_id=3 if heavy else 2,filter_mode="Additive",w=area,l=area,
            head_or_tail="Head" if heavy else "Tail",tail_length=.225,
            speed=speed,variation=.42,grav=930 if heavy else 235,lat=73,
            squirt=True,life=life,rate=[(0,0),(at-1,0),(at,count),(at+1,0),(self.end,0)],
            scale=(20,10,1) if heavy else (10,6,1),c1=IVORY,c2=palette,c3=AZURE,
            alpha=(int(254*power),int(210*power),0)))

    def panel(self,bone,fn,material,color,keys,steps=6,across=4):
        """UV grid on an arched shield, floor, feather or halo."""
        verts,faces,uv=[],[],[]
        for j in range(steps+1):
            for i in range(across+1):
                u,v=j/steps,i/across
                n=len(verts)
                verts.append(fn(u,2*v-1))
                if i and j:
                    faces.append((n-across-2,n-across-1,n,n-1))
                    uv.append([(u-1/steps,v-1/across),(u-1/steps,v),(u,v),(u,v-1/across)])
        assert keys[-1][0]<=self.end and keys[-1][1]==0
        geos=self.data["geosets"]
        self.data["geoset_anims"].append(dict(geoset_id=len(geos),color=color,
            alpha=keys+[(self.end+10,0),(self.end+110,0)]))
        geos.append(dict(geo=(verts,faces,uv),material_id=material,bone_id=bone))

    def floor(self,bone,size,z,mat,tint,keys):
        self.panel(bone,lambda u,k: ((2*u-1)*size,k*size,z),mat,tint,keys,2,2)

    def spray(self,at,tex,count,h,area,speed,gravity,life,sizes,colors,alpha,
              *,origin=(0,0),blend=False,flat=False):
        assert at+life*1000<self.end
        cells=4 if tex==6 else 1
        self.data["emitters"].append(dict(name=f"Spray{at}_{tex}",parent=0,
            pivot=(*origin,h),tex_id=tex,rows=cells,cols=cells,
            filter_mode="Blend" if blend else "Additive",w=area,l=area,xy_quad=flat,
            speed=speed,variation=.49,grav=gravity,lat=78,life=life,
            squirt=True,rate=[(0,0),(at-1,0),(at,count),(at+1,0),(self.end,0)],
            scale=sizes,c1=colors[0],c2=colors[1],c3=colors[2],alpha=alpha))

    def border(self,hue,turn=0,gain=1,n=8):
        # Keep one fixed range cue. The uneven interior wash and accents have independent timing.
        def edge(t,k,i):
            a=tau*i/n+turn+(t-.5)*5.72/n
            return polar(a,177+7*k*taper(t),0,11+1.8*sin(pi*t))
        ring=[(28,lambda t,k,i=i:edge(t,k,i)) for i in range(n)]
        self.stroke(0,ring,INK,.75*gain,material=0)
        self.stroke(0,ring,hue,.92*gain,width=.78)
        wash=self.joint("Penumbra",scl=scale((0,.58,1),(126,1,1),(self.end,1.13,1)))
        self.floor(wash,181,8,5,INK,[(0,.22*gain),(74,.81*gain),(self.end,0)])

    def plume(self,bone,paths,hue,at,stop,gain=1):
        self.stroke(bone,paths,INK,.87*gain,at,stop,0,1.16)
        self.stroke(bone,paths,hue,.92*gain,at,stop,2)
        self.stroke(bone,paths,IVORY,.94*gain,at+19,stop-46,1,.39)


def bash(folder):
    e=Sun("BashAegisSeal",570)
    e.border(AZURE,n=5)
    shock=e.joint("Break",scl=scale((0,.16,.3),(119,.75,1),(412,1,.27)))
    for i in range(6):
        def curl(t,k):
            b=taper(t)
            return polar(i*tau/6+t*(.85+.12*sin(i)),130+t*28+k*21*b,0,15+9*b*(k+1))
        e.stroke(shock,[(28,curl)],ICE,.91,12+i*7,411,2)
    e.floor(0,123,22,8,IVORY,[(0,.9),(73,1),(157,0)])
    e.motes(13,24,19,123,455,ICE)
    e.spray(73,6,16,17,145,177,417,.43,(39,113,140),(INK,(.21,.23,.31),INK),(72,188,0),blend=True)
    e.save(folder)

    # A separate airborne crest pitches into the point of contact. Its tail outlives the flash.
    e=Sun("SunCrash",660)
    # Front-loaded contact. A weighted shoulder of light travels across a moving low wave.
    for j in range(2):
        bone=e.joint("Bow"+str(j),trn=[(0,-69,0,0),(89,-15,0,0),(375,35,0,0)],
                     scl=scale((0,.55,.45),(94,1,1),(412,1.22,.12)))
        def lip(t,k):
            w=taper(t)
            return polar((t-.5)*(3.37+j*.46),91-32*j+23*k*w,0,12+(52-28*j+18*k)*w)
        e.plume(bone,[(38,lip)],GOLD if not j else AZURE,26*j,355+41*j)
    pivot=e.joint("Recoil",trn=[(0,-48,0,40),(74,0,0,0),(182,7,0,12),(415,15,0,-3)],
                  rot=[(0,0,-26,0),(74,0,16,0),(185,0,1,0),(401,0,38,0)])
    for j in range(2):
        def cover(t,k):
            return (43*(2*t-1)+15*k, -78*(2*t-1)+8*(k*k)+j*3, 87-k*89)
        e.panel(pivot,cover,10 if not j else 7,INK if not j else IVORY,
                [(0,.45),(56,1),(143,.97),(329,0)],10,8)
    e.spray(8,9,2,27,99,88,70,.15,(90,60,28),(IVORY,GOLD,AZURE),(236,158,0))
    e.spray(35,3,26,24,118,408,1420,.54,(21,13,1),(IVORY,GOLD,AZURE),(255,231,0))
    e.spray(115,9,21,40,147,156,540,.45,(34,25,6),(ICE,IVORY,GOLD),(243,208,0))
    e.save(folder)


def fortress(folder):
    e=Sun("AegisSeal",565)
    e.border(ICE,n=6)
    prayer=e.joint("Prayer",rot=[(0,0,0,-28),(535,0,0,12)],scl=scale((0,.75,1),(143,1,1),(540,1.04,1)))
    e.floor(prayer,176,12,4,ICE,[(0,0),(62,.9),(340,.73),(551,0)])
    # Irregular curtains of light behind the ascending insignia.
    for i in range(6):
        def curtain(t,k):
            a=(i+t*.85)*tau/6
            return polar(a,141-18*(k+1),0,9+(k+1)*(48+18*cos(i))*taper(t))
        e.panel(prayer,curtain,2,AZURE,[(0,0),(90+i*13,.72),(471,0)],16)
    e.motes(26,27,12,181,239,ICE)
    e.spray(92,9,24,37,192,134,60,.44,(35,28,9),(IVORY,ICE,AZURE),(219,234,0))
    e.save(folder)

    e=Sun("Bulwark",740)
    pivot=e.joint("Sanctuary",rot=[(0,0,0,-20),(350,0,0,8),(740,0,0,14)])
    for j in range(2):
        bone=e.joint("Rise"+str(j),scl=scale((0,.75,.05),(135+j*75,1,1),(500,.94,1),(740,.87,.4)))
        e.data["bones"][bone]["parent"]=pivot
        for i in range(3):
            a=(i*2+j)*tau/6
            def panel(t,k):
                return polar(a,84+9*sin(t*pi)-13*k*k,95*(t-.5),76-67*k)
            e.panel(bone,panel,10,INK,[(0,0),(84,.9),(594,.8),(720,0)],8,6)
            e.panel(bone,panel,7,IVORY,[(0,0),(88+52*j,.98),(480,.96),(703,0)],8,6)
            def glass(t,k):
                w=taper(t)
                return polar(a,83-7*k*k,38*w*k,9+124*t)
            e.panel(bone,glass,3,AZURE,[(0,0),(138,.9),(440,.72),(670,0)],10,6)
    e.motes(48,25,14,126,255,ICE)
    e.spray(146,3,22,90,173,68,181,.54,(12,8,2),(IVORY,GOLD,ICE),(255,212,0))
    e.save(folder)


def fracture(folder):
    e=Sun("AegisRend",560)
    e.border(VIOLET,n=7)
    rng=Random(4)
    # Lightning forks share a vertex with a primary fissure. Unequal reach and jagged edges.
    splits=[]
    for i in range(9):
        a=tau*i/9+rng.uniform(-.15,.15)
        length=rng.uniform(112,165)
        points=[(9+length*j/9,rng.uniform(-13,13)) for j in range(10)]
        for origin,side,steps in [(0,0,9),(3,-1,4),(5,1,3)]:
            knots=[points[origin]]
            for j in range(1,steps+1):
                x,y=points[origin+j]
                knots.append((x,y+side*j*11))
            def crack(t,k,knots=knots,n=steps,side=side,a=a):
                q=min(n-1,int(t*n))
                u=t*n-q
                x,y=[b+(c-b)*u for b,c in zip(knots[q],knots[q+1])]
                return polar(a,x,y+k*(4 if side else 9)*(1-t*.92),14+2*sin(t*pi))
            splits.append((steps,crack))
    node=e.joint("Rend",scl=scale((0,.3,1),(78,.95,1),(250,1,1)))
    e.stroke(node,splits,INK,1,material=0,width=2.1)
    e.stroke(node,splits,VIOLET,1,material=2,width=1.8)
    e.stroke(node,splits,(1,.72,1),1,stop=377,width=.59)
    e.floor(0,124,15,9,VIOLET,[(0,.8),(67,.93),(140,.27),(238,0)])
    e.motes(8,31,21,82,405,VIOLET)
    e.spray(54,6,17,11,177,147,300,.45,(38,96,128),((.26,.04,.49),INK,INK),(61,190,0),blend=True)
    e.save(folder)

    e=Sun("SunShatter",686)
    for i in range(10):
        a=tau*i/10+rng.uniform(-.12,.12)
        size=rng.uniform(14,27)
        height=rng.uniform(47,106)
        at=rng.randrange(89,185)
        travel=e.joint("Chip"+str(i),trn=[(0,*polar(a,37,0,12)),(at,*polar(a,89,0,height)),
                     (at+95,*polar(a,113,0,height*.8)),(at+238,*polar(a,148,0,8))])
        spin=e.joint("Spin"+str(i),rot=[(0,0,0,36*i),(368,103,53,36*i+130)])
        e.data["bones"][spin]["parent"]=travel
        def plate(t,k):
            return size*k*taper(t),size*(t-.5)*1.83,size*(.55-abs(k)*.88)*taper(t)
        keys=[(0,0),(44,.89),(at,.9),(at+225,0)]
        e.panel(spin,plate,5,(.17,.05,.28),keys,6)
        e.panel(spin,plate,7,(.93,.49,1),keys,6)
    e.spray(74,3,29,37,118,299,980,.51,(19,14,4),(IVORY,(.83,.42,1),VIOLET),(251,227,0))
    e.spray(200,9,19,44,156,121,433,.44,(29,17,3),(ICE,VIOLET,AZURE),(247,197,0))
    e.save(folder)


def edict(folder):
    for p,gain in enumerate((1,.72,.48)):
        e=Sun("Edict"+str(p+1),620)
        e.border(GOLD,p*pi/8,gain)
        pulse=e.joint("Dial",rot=[(0,0,0,p*30),(609,0,0,p*30+18)],
                      scl=scale((0,.6,1),(116,.96,1),(569,1,1)))
        e.floor(pulse,183,11,12,GOLD,[(0,.25*gain),(71,.92*gain),(351,.67*gain),(600,0)])
        axis=e.joint("Counter",rot=[(0,0,0,0),(602,0,0,-47)])
        for i in range(8):
            def sweep(t,k):
                return polar(tau*i/8+t*.89,47+t*95+12*k*taper(t),0,14+(14+9*k)*taper(t))
            e.stroke(axis,[(29,sweep)],ICE,gain,24,568,3)
        e.motes(35,27,17,196,173,GOLD,power=gain)
        e.spray(83,9,18,22,227,76,75,.48,(22,18,5),(IVORY,GOLD,ICE),
                (int(222*gain),int(192*gain),0))
        e.save(folder)

    # A continuous, independent wing span above the ground pulses. The first beat unfurls
    # the outer primaries, the short inner feathers catch up, then both banks fold away.
    e=Sun("SunMantle",2110,520)
    root=e.joint("Ascent",trn=[(0,0,0,4),(230,0,0,60),(751,0,0,37),
                                (903,0,0,73),(1490,0,0,42),(1650,0,0,68),(2105,0,0,161)])
    for side in (-1,1):
        anchor=e.joint("Wing"+str(side),scl=[(0,.08,.25,.18),(171,1,1,1),
            (647,.87,.83,.8),(901,1,1,.98),(1389,.91,.86,.85),(1656,1,1,1),(2105,.55,.82,.68)],
            rot=[(0,0,side*-37,0),(225,0,-side*6,0),(650,0,side*7,0),
                 (942,0,-side*11,0),(1470,0,side*5,0),(1740,0,-side*8,0),(2105,0,-side*31,0)])
        e.data["bones"][anchor]["parent"]=root
        for j in range(2):
            bank=e.joint("Fan%d_%d"%(side,j),rot=[(0,0,0,side*17),(145+j*94,0,0,-side*6),
                 (721,0,0,side*7),(952,0,0,-side*7),(1840,0,0,0)])
            e.data["bones"][bank]["parent"]=anchor
            for i in range(6-2*j):
                f=i/(5-2*j)
                start=5+18*i+63*j
                keys=[(0,0),(start,0),(start+124,.98),(595,.62),(788,.91),
                      (1379,.43),(1571,.74),(1980-i*19,0)]
                def feather(t,k):
                    width=(28-j*6)*k*(.46+.96*t)
                    x=side*(27+(332-115*f-j*88)*t+22*sin(t*pi)-.34*width)
                    y=68+(1-f)*163*t+38*sin(t*pi)-j*68+width*.56
                    z=52+(160-188*f)*t+(74-102*f)*t*t+width+22*sin(t*pi)+j*13
                    return x,y,z
                e.panel(bank,feather,11,INK,keys,9,4)
                tint=(.046,.41,.74) if not j else (.66,.32,.045)
                e.panel(bank,feather,6,tint,keys,9,4)
                def spine(t,k):
                    return feather(t,.20*k*taper(t)+.16*sin(t*pi))
                e.stroke(bank,[(16,spine)],ICE if not j else IVORY,.37,start,1810-i*15)
    for i in range(3):
        for s in (-1,1):
            e.spray(134+i*733+(12 if s>0 else 0),9,17,123,114,152,345,.47,
                    (49,29,8),(IVORY,GOLD,ICE),(241,215,0),origin=(151*s,31))
    e.save(folder)


def build(folder=DEST):
    folder.mkdir(parents=True,exist_ok=True)
    for make in (brushes,bash,fortress,fracture,edict):
        make(folder)


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output",type=Path,default=DEST)
    build(cli.parse_args().output)
