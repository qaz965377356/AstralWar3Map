"""Hero-specific ground boundaries, impact volumes and directional paths (MDX800)."""
import math
from build_spire_finishers import ribbon
from build_spire_insignia import RES, PALETTES
from mdx800_codec import compile_model
from vfx_model_forge import make_quad_xy, merge_meshes

def forge(name, line=False):
    n,ink,tip=PALETTES[name]
    color=tuple(c/255 for c in ink)
    light=tuple(c/255 for c in tip)
    shadow=(.12,.085,.21)
    white=(1,1,1)
    title=name+("Path" if line else "Seal")
    model=dict(name=title,bounds_radius=820 if line else 365,
        sequences=[("Birth",0,150,True),("Stand",180,830,True),("Death",860,1020,True)],
        textures=[r"common\textures\CommonScorch.blp",r"common\textures\LightFoil.blp",
                  r"common\textures\DewStar.blp"],
        bones=[dict(name="Anchor",pivot=(0,0,0))],geosets=[],materials=[],geoset_anims=[])
    def layer(mesh,tex,tint,opacity,bone=0,dark=False,fast=False):
        i=len(model["materials"])
        curve=[(0,0),(32,.63),(91,1),(150,.92),(180,.92),(302,.48 if fast else .87),
               (490,.05 if fast else .55),(680,0 if fast else .21),(795,0),(830,0),(860,0),(1020,0)]
        model["materials"].append(dict(tex_id=tex,filter_mode="Blend" if dark else "AddAlpha",
            two_sided=True,no_depth_set=True,unshaded=True,alpha=[(t,a*opacity) for t,a in curve]))
        model["geosets"].append(dict(geo=mesh,material_id=i,bone_id=bone))
        model["geoset_anims"].append(dict(geoset_id=i,color=tint,alpha=1.0))
    if line:
        # Local +X [0..600], +/-100 half width. Keep edges fixed as the surge travels.
        cone=name=="Ember"
        def extent(t):
            return (55/335+(1-55/335)*t) if cone else 1
        def rails(w):
            parts=[]
            for side in (-1,1):
                parts.append(ribbon(lambda t:(600*t,side*(100-w)*extent(t),9,0,extent(t),0),w))
                for j in (0,1,2):
                    def barb(t):
                        u=(j+1-.27*(1-t))/3
                        return 600*u,side*(42+50*t)*extent(u),11,0,extent(u),0
                    parts.append(ribbon(barb,w*1.6,steps=12))
            return merge_meshes(parts)
        model["bones"].append(dict(name="Surge",parent=0,pivot=(0,0,0),
            scl=[(0,.12,1,.35),(75,.7,1,.86),(150,1,1,1),(180,1,1,1),(430,1,1,.55),(830,1,1,.14)]))
        def surge(w,offset=0):
            def wave(t,k):
                a=math.tau*(t+k/3)
                z=38+24*math.sin(a)
                y=55*math.cos(a)
                if name=="Gale": y,z=(k-1)*53*(1-t),33+15*(k%2)
                if name=="Prism": y,z=(k-1)*52*abs(2*t-1),42+20*(k%2)
                if name=="Ember": y,z=(k-1)*69*extent(t),15+86*t+21*math.sin(a*2)
                if name=="Lunar": y,z=(k-1)*71*math.sin(math.pi*t),42+36*math.cos(a)
                return 600*t,y,z,0,extent(t),.45*extent(t)
            return merge_meshes([ribbon(lambda t:wave(t,k),w,offset) for k in range(3)])
        layer(rails(8),1,shadow,.85,dark=True)
        layer(rails(6),1,color,1)
        layer(rails(2),1,light,.96)
        layer(surge(23),1,shadow,.87,1,True,True)
        layer(surge(19),1,color,1,1,False,True)
        layer(surge(6,1.7),1,light,1,1,False,True)
    else:
        model["textures"].append("common\\textures\\"+name+"Filigree.blp")
        # The outer edge remains 185 through all stages. Only the inner structure moves.
        layer(make_quad_xy(200,6),0,shadow,.72,dark=True)
        layer(make_quad_xy(198,10),3,white,.82)
        def rim(w):
            def arc(t,k):
                a=(k+.025+.95*t)*math.tau/n
                c,s=math.cos(a),math.sin(a)
                return (185-w)*c,(185-w)*s,12,c,s,0
            return merge_meshes([ribbon(lambda t:arc(t,k),w,steps=18) for k in range(n)])
        layer(rim(9),1,shadow,.84,dark=True)
        layer(rim(7),1,color,1)
        layer(rim(2.8),1,light,1)
        spin={"Ember":95,"Gale":-85,"Lotus":22,"Lunar":-46,"Tide":65}.get(name,0)
        model["bones"].append(dict(name="Break",parent=0,pivot=(0,0,0),
            scl=[(0,.17,.17,.06),(72,.63,.63,.93),(150,.88,.88,1),(180,.88,.88,1),
                 (345,1,1,.67),(640,1,1,.08),(830,1,1,.02)],
            rot=[(0,0,0,-spin*.32),(150,0,0,0),(180,0,0,0),(460,0,0,spin*.82),(830,0,0,spin)]))
        def crest(t,k):
            a=k*math.tau/n
            h=math.sin(t*math.pi)
            if name=="Rift": # cracked strata
                a+=.11*math.sin(t*13)
                r,z=16+152*t,11+87*h**3*(1-.48*(k%2))
            elif name=="Aegis": # square ramparts, sun points
                u=(t-.5)*224
                c,s=math.cos(a),math.sin(a)
                return 116*c-u*s,116*s+u*c,38+75*h**8,.34*c,.34*s,1
            elif name=="Ember":
                a+=t*1.48
                r,z=144-85*t*t,9+(149-51*(k%2))*t
            elif name=="Gale":
                a+=3.48*t
                r,z=162-136*t,9+109*(1-t)**2
            elif name=="Lotus":
                a+=.28*math.sin(t*math.tau)
                r,z=26+133*t,11+100*t**2
            elif name=="Prism":
                a+=.52*t
                r,z=153-95*t,12+117*(1-abs(2*t-1))
            elif name=="Tide":
                a+=2.17*t
                r,z=40+113*t,12+103*h**1.4
            else:
                a+=2.7*t
                r,z=141-70*h,18+67*h+22*t
            c,s=math.cos(a),math.sin(a)
            return r*c,r*s,z,-s,c,.44 if name!="Gale" else .8
        def crown(w,offset=0):
            return merge_meshes([ribbon(lambda t:crest(t,k),w,offset,24) for k in range(n)])
        w={"Aegis":25,"Rift":13,"Lotus":20,"Gale":20,"Tide":21}.get(name,17)
        layer(crown(w*1.22),1,shadow,.83,1,True)
        layer(crown(w),1,color,1,1)
        layer(crown(w*.27,2.72),1,light,1,1)
        layer(make_quad_xy(115,18),2,light,.95,1,False,True)
        model["emitters"]=[dict(name="Spray",parent=0,pivot=(0,0,30),tex_id=2,speed=172,lat=43,
            grav=350,life=.54,rate=[(0,0),(50,108),(150,62),(180,62),(314,0),(830,0),(860,0),(1020,0)],
            l=185,w=185,c1=light,c2=light,c3=color,alpha=(0,225,0),scale=(3,12,1))]
    _,raw=compile_model(model)
    (RES/"models"/(title+".mdx")).write_bytes(raw)

if __name__=="__main__":
    for name in PALETTES:
        if name!="Spring": forge(name)
    for name in ("Gale","Lunar","Tide","Prism","Ember"):
        forge(name,True)

