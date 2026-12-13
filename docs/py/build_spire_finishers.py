"""Paired short opener and finisher signatures. All ribbons are local meshes, no runtime trail timers."""
import math
import numpy as np
from PIL import Image
from build_spire_insignia import RES, PALETTES
from mdx800_codec import compile_model
from war3_art_lib import encode_blp1_paletted
from vfx_model_forge import make_quad_xy, merge_meshes

TAU = math.tau

def foil():
    y, x = np.mgrid[0:64, 0:128]
    v = abs(y/31.5-1)
    u = x/127
    spark = np.exp(-((v-.22)/.075)**2)
    alpha = np.clip((1-v**2)*np.sin(math.pi*u)**.35,0,1)
    shine = np.clip(.58+.41*u+.6*spark-.16*v,0,1)
    rgba=np.stack([shine]*3+[alpha],axis=-1)
    (RES/"textures/LightFoil.blp").write_bytes(encode_blp1_paletted(Image.fromarray((rgba*255).astype("uint8"))))

def ribbon(curve, width, offset=0, steps=32):
    verts, faces, uv = [],[],[]
    for i in range(steps+1):
        t=i/steps
        x,y,z,dx,dy,dz=curve(t)
        w=width*(.015+math.sin(t*math.pi)**.68)
        for side in [-1,1]:
            d=w*(side+offset)
            verts.append((x+dx*d,y+dy*d,z+dz*d))
        if i:
            a=i*2
            faces.append((a-2,a,a+1,a-1))
            uv.append([((i-1)/steps,0),(t,0),(t,1),((i-1)/steps,1)])
    return verts,faces,uv

def sweep(style,k,n,t):
    phase=k*TAU/n
    h=math.sin(math.pi*t)
    if style=="Rift":     # crossing fracture planes
        x=(t-.5)*392
        y=(k-1)*50 + x*(k-1)*.6
        return x,y,16+135*h*(1-.19*k),0,.58,1
    if style=="Aegis":    # crenellated walls
        a,r,z=phase+(t-.5)*1.36,147,66+45*h**5
    elif style=="Ember":  # spiraling spires
        a,r,z=phase+1.8*t,42+99*h,9+225*t
    elif style=="Gale":   # curved falling shafts
        a,r,z=phase+.75*t,173-80*t,252*(1-t)**1.7+8
    elif style=="Lotus":  # cupped petals
        a,r,z=phase+.23*h,28+155*t,10+114*t*t+14*h
    elif style=="Prism":  # rising constellation
        a,r,z=phase+1.02*t,159-102*t,16+146*h
    elif style=="Tide":   # breaking wave crests
        a,r,z=phase+2.7*t,59+115*t,15+142*h*t
    else:                 # twin moons
        a,r,z=phase+4.85*t,155+21*h,45+67*h+32*math.cos(phase+TAU*t)
    c,s=math.cos(a),math.sin(a)
    if style in ("Gale","Lotus","Ember"):
        return r*c,r*s,z,-s,c,.28
    return r*c,r*s,z,.55*c,.55*s,1

def build(name,n,width,spin):
    _,ink,tip=PALETTES[name]
    color=tuple(c/255 for c in ink)
    light=tuple(c/255 for c in tip)
    # Birth snaps open. Stand dissipates. No energy reappears on DestroyEffect.
    seq=[("Birth",0,180,True),("Stand",200,820,True),("Death",860,1100,True)]
    model=dict(name=name+"Coda",sequences=seq,bounds_radius=385,
               textures=[r"common\textures\CommonScorch.blp",r"common\textures\LightFoil.blp",
                         r"common\textures\DewStar.blp"],
               bones=[dict(name="Root",pivot=(0,0,0)),
                      dict(name="Bloom",parent=0,pivot=(0,0,0),
                           scl=[(0,.26,.26,.18),(82,.67,.67,.84),(180,.94,.94,1),(200,.94,.94,1),
                                (355,1.06,1.06,.88),(820,1.22,1.22,.16)],
                           rot=[(0,0,0,-20*spin),(180,0,0,0),(200,0,0,0),
                                (460,0,0,64*spin),(820,0,0,85*spin)]),
                      dict(name="Wake",parent=0,pivot=(0,0,0),
                           scl=[(0,.2),(180,.84),(200,.84),(530,1.25),(820,1.36)])],
               geosets=[],materials=[],geoset_anims=[])
    def layer(mesh,tex,bone,rgb,peak,shadow=False):
        i=len(model["materials"])
        model["materials"].append(dict(tex_id=tex,filter_mode="Blend" if shadow else "AddAlpha",
            two_sided=True,no_depth_set=True,unshaded=True,
            alpha=[(0,0),(48,peak*.55),(126,peak),(180,.94*peak),(200,.94*peak),
                   (320,.7*peak),(575,.22*peak),(775,0),(820,0),(860,0),(1100,0)]))
        model["geosets"].append(dict(geo=mesh,material_id=i,bone_id=bone))
        model["geoset_anims"].append(dict(geoset_id=i,color=rgb,alpha=1.0))
    def fan(w,offset=0):
        return merge_meshes([ribbon(lambda t:sweep(name,k,n,t),w,offset) for k in range(n)])
    layer(make_quad_xy(206,7),0,0,(.16,.19,.32),.54,True)
    layer(fan(width*1.18),1,1,(.12,.095,.23),.73,True)
    layer(fan(width),1,1,color,.95)
    layer(fan(width*.32,2.3),1,1,light,1)
    def wake(t):
        a=TAU*t
        r=164+9*math.sin(n*a)
        return r*math.cos(a),r*math.sin(a),12,math.cos(a),math.sin(a),.1
    layer(ribbon(wake,13,steps=96),1,2,color,.93)
    model["emitters"]=[dict(name="Shards",parent=0,pivot=(0,0,32),tex_id=2,speed=185,lat=58,
        grav=295,life=.53,rate=[(0,0),(55,94),(150,50),(180,0),(200,0),(820,0),(860,0),(1100,0)],
        l=176,w=176,c1=light,c2=color,c3=color,alpha=(60,205,0),scale=(4,13,1))]
    _,raw=compile_model(model)
    (RES/"models"/f"{name}Coda.mdx").write_bytes(raw)

def spark(name,n):
    """A small inward sweep at surviving enemies. Keep the center open for feet and selection."""
    _,ink,tip=PALETTES[name]
    model=dict(name=name+"Spark",sequences=[("Birth",0,160,True),("Stand",190,710,True),
              ("Death",750,960,True)],bounds_radius=148,
              textures=[r"common\textures\LightFoil.blp",r"common\textures\DewStar.blp"],
              bones=[dict(name="Focus",pivot=(0,0,0),scl=[(0,1.6),(100,1.16),(160,1),(190,1),(710,.78)],
                    rot=[(0,0,0,-63),(160,0,0,0),(190,0,0,0),(710,0,0,72)])],
              geosets=[],materials=[],geoset_anims=[])
    def curve(k,t):
        a=TAU*(k+.84*t)/n
        r=43+18*(1-t)
        return (r*math.cos(a),r*math.sin(a),10+43*t*t,math.cos(a),math.sin(a),.62)
    for idx,(w,c,add) in enumerate([(14,(20,30,56),False),(11,ink,True),(4,tip,True)]):
        mesh=merge_meshes([ribbon(lambda t:curve(k,t),w,steps=28) for k in range(n)])
        model["geosets"].append(dict(geo=mesh,material_id=idx,bone_id=0))
        model["materials"].append(dict(tex_id=0,filter_mode="AddAlpha" if add else "Blend",
            two_sided=True,no_depth_set=True,unshaded=True,
            alpha=[(0,0),(75,.94),(160,.83),(190,.83),(430,.54),(710,0),(750,0),(960,0)]))
        model["geoset_anims"].append(dict(geoset_id=idx,color=tuple(x/255 for x in c),alpha=1.0))
    model["emitters"]=[dict(name="Glimmer",parent=0,pivot=(0,0,72),tex_id=1,speed=45,lat=24,
        grav=38,life=.38,rate=[(0,0),(45,27),(160,0),(190,0),(710,0),(750,0),(960,0)],
        l=54,w=54,c1=(1,1,1),c2=tuple(x/255 for x in tip),c3=(.2,.1,.3),alpha=(0,220,0),scale=(4,15,2))]
    _,raw=compile_model(model)
    (RES/"models"/f"{name}Spark.mdx").write_bytes(raw)

if __name__=="__main__":
    foil()
    for params in [("Rift",3,27,.22),("Aegis",4,50,.18),("Ember",5,31,1),
                   ("Gale",6,22,-.54),("Lotus",8,35,.32),("Prism",6,23,-.8),
                   ("Tide",4,29,.92),("Lunar",2,19,-1)]:
        build(*params)
        spark(params[0], min(5,params[1]))

