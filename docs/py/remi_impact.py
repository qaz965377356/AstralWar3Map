"""World-space impact meshes for the Crimson encounter. Times are ms after contact."""
from math import cos, sin, pi, tau
from random import Random

import numpy as np
from PIL import Image

from fang_vfx import Stage, DEST, taper
from war3_art_lib import encode_blp1_paletted


INK, WINE, RED = (.037, .004, .02), (.43, .008, .044), (1., .034, .063)
EMBER, WHITE = (1., .245, .124), (1., .86, .74)


def brushes():
    # Fracture lengths vary along the circumference. Keep RGB straight into the mip chain.
    y,x = np.mgrid[-1:1:512j,-1:1:512j]
    r,a = np.hypot(x,y), np.arctan2(y,x)
    n = np.sin(37*x+2*np.sin(24*y))*np.sin(39*y+4*np.sin(20*x))
    a = a + .018*n + .038*np.sin(13*a+5*r)
    splinters = np.abs(np.sin(37*a + 3*np.sin(19*a)))**9
    shards = (.5+.5*np.sin(67*a+3*np.sin(31*a)+4*r))**4
    edge = .67+.07*np.sin(17*a)+.13*shards+.08*splinters+.024*n
    lip = np.clip(28*(edge-r),0,1)
    def save(name, mask):
        img = np.empty((512,512,4),np.uint8)
        img[:,:,:3] = 255
        img[:,:,3] = np.uint8(255*np.clip(mask,0,1))
        (DEST/'textures'/('Remi'+name+'.blp')).write_bytes(encode_blp1_paletted(Image.fromarray(img)))
    save('Gouge',lip*np.clip(1.36-r*.75+.32*n-.15*shards,0,1))
    save('Flare',lip*(.14+.30*n+.59*shards+splinters) * np.clip(5*r,0,1))
    front = .67+.055*n+.25*shards+.105*np.sin(19*a)
    save('Surge',np.exp(-((r-.56-.022*n)/.047)**2)
         +np.clip((front-r)*6,0,1)*np.clip((r-.34)*6,0,1)*(.25+shards+.44*splinters))


def stage(name, end):
    return Stage(name, end, 1800, source=False, prefix='Remi')


def plane(f, node, tex, radius, tint, keys, dark=False, level=12):
    r=radius
    v=[(-r,-r,level),(r,-r,level),(r,r,level),(-r,r,level)]
    f.add((v,[(0,1,2,3)],[[(0,0),(1,0),(1,1),(0,1)]]),node,tint,keys,
          'Remi'+tex,blend=dark,order=1 if dark else 5)


def rays(rng, radius, count, high):
    # Each tip travels out and up. Interrupted, torn edges leave dark space between jets.
    paths=[]
    for i in range(count):
        angle=tau*(i+rng.uniform(-.45,.45))/count
        start=rng.uniform(.08,.43)
        length=rng.uniform(.52,1.13)
        lift=rng.uniform(.08,high)
        width=rng.uniform(.009,.068)*radius
        bend=rng.uniform(-.07,.07)
        def blade(t,a=angle,b=start,l=length,h=lift,w=width,k=bend):
            u=(b+l*t)*radius
            q=a+k*t
            v=w*taper(t)*(1.25-t)*(.85+.15*sin(29*t))
            return u*cos(q),u*sin(q),20+h*radius*t,-v*sin(q),v*cos(q),v*.38
        paths.append((8,blade))
    return paths


def debris(f, rng, radius, start, duration, count=3):
    # Broken facets lift, spin past the flash and fall back into the crater.
    for j in range(count):
        t = start + j*37
        d = duration - j*47
        node='Basalt'+str(j)
        f.node(node,scl=[(0,.01),(t,.22),(t+int(d*.35),.86),(t+d,1.31)],
               trn=[(t,0,0,5),(t+int(d*.22),0,0,radius*.43),
                    (t+int(d*.44),0,0,radius*.56),(t+int(d*.66),0,0,radius*.44),(t+d,0,0,0)],
               rot=[(t,0,0,0),(t+d,0,0,18*(-1)**j)])
        paths=rays(rng,radius*.77,17,.42)
        keys=[(t,0),(t+38,1),(t+int(d*.77),.94),(t+d,0)]
        f.band(paths,node,INK,keys,1,tex='SessSoft',solid=True,blend=True)
        f.band(paths,node,EMBER,[(t,0),(t+46,1),(t+int(d*.57),0)],.12,.65,tex='SessSoft',solid=True)


def wave(f,node,radius,t):
    f.node(node,scl=[(0,.02),(t+1,.08),(t+66,.55),(t+136,.88),(t+328,1.24),(t+600,1.43)])
    plane(f,node,'Surge',1.58*radius,RED,[(t,0),(t+30,1),(t+184,.88),(t+518,0)],level=29)
    plane(f,node,'Surge',1.32*radius,WHITE,[(t,0),(t+47,1),(t+145,.96),(t+270,0)],level=32)


def shatter():
    f=stage('Shatter',1040)
    f.node('Burst',scl=[(0,.03),(57,.76),(154,1),(410,1.36)])
    plane(f,'Burst','Flare',490,RED,[(0,.2),(28,1),(130,.95),(385,0)])
    wave(f,'Surge',300,0)
    rng=Random(910)
    jets=rays(rng,330,42,.81)
    keys=[(0,0),(39,1),(134,.89),(295,0)]
    f.band(jets,'Burst',RED,keys,1.6,tex='RemiVeil')
    f.band(jets,'Burst',WHITE,keys,.31,tex='SessSoft',solid=True)
    debris(f,rng,290,42,855)
    f.sparks('Splinters','Burst',(0,0,43),(WHITE,EMBER,RED),12,148,196,life=.55,size=16,
             speed=516,gravity=1385,spread=73,tail=True)
    f.emitters[-1]['tail_length']=.23
    f.write()


def fault():
    """A dark, torn ground plane with a fast, directional ejection of rock."""
    f=stage('Fault',1870)
    f.node('Floor',scl=[(0,.09),(46,.72),(120,1),(441,1.07),(1810,1.12)])
    plane(f,'Floor','Gouge',458,INK,[(0,.3),(65,1),(974,.96),(1575,.62),(1840,0)],True)
    plane(f,'Floor','Flare',423,WINE,[(0,.3),(31,1),(549,.56),(1180,0)])
    rng=Random(456)
    for i in range(2):
        node='Fissure'+str(i)
        f.node(node,scl=[(0,.19),(55+i*50,.87),(221+i*31,1.08),(696,1.12)])
        slashes=rays(rng,416,29,.19)
        f.band(slashes,node,INK,[(0,.16),(56,1),(267,.92),(713,0)],1.6,tex='SessSoft',blend=True,solid=True)
        f.band(slashes,node,RED,[(0,.25),(50,.95),(328,0)],.17,-.54,tex='RemiVeil')
    debris(f,rng,341,12,1080,4)
    f.write()


def crescents(f, node, rad, height, count):
    """Short, tapered strokes with a second, independently drifting inner track."""
    def arc(i, trail=False):
        # Leave irregular gaps between strokes instead of outlining a solid disc.
        phase = i + .045*sin(5*i)
        span = .49 + .13*cos(4*i)
        if trail:
            phase += .33
            span *= .74

        def profile(t):
            a = (phase + span*t)*tau/count
            r = rad*(.84 + .12*t + .018*sin(5*t+i))
            w = rad*(.014 + .016*(1-t))*taper(t)
            z = height*(.16 + .52*t*t + .08*sin(i+4*t))
            return r*cos(a), r*sin(a), z, w*cos(a), w*sin(a), .32*w
        return 18 if trail else 26, profile

    life = f.end
    body = [arc(i) for i in range(count)]
    keys = [(0,0),(102,.91),(int(life*.79),.86),(int(life*.92),.53),(life-12,0)]
    f.band(body,node,INK,keys,1,tex='SessSoft',solid=True,blend=True,order=8)
    f.band(body,node,RED,keys,.88,.48,tex='RemiVeil',order=9)
    f.band(body,node,WHITE,keys,.21,.82,.94,tex='SessSoft',solid=True,order=10)

    wake = node+'Wake'
    f.node(wake,parent=f.ids[node],scl=[(0,.79),(life//3,.92),(life,.82)],
           rot=[(0,0,0,-8),(life//2,0,0,28),(life,0,0,64)])
    glints = [arc(i,True) for i in range(count)]
    fade = [(53,0),(237,.82),(life//2,.56),(int(life*.78),.87),(life-24,0)]
    f.band(glints,wake,WINE,fade,.71,tex='SessSoft',solid=True,blend=True,order=8)
    f.band(glints,wake,WHITE,fade,.33,.38,.86,tex='SessSoft',solid=True,order=11)


def eclipse():
    f=stage('Undertow',3510)
    f.node('Underside',scl=[(0,.24),(310,1),(1180,.97),(2130,.35),(2400,.1),(2600,1.25)])
    plane(f,'Underside','Gouge',952,INK,[(0,0),(411,.88),(1850,.96),(2390,.83),(2670,.8),(3440,0)],True)
    f.node('Wings',rot=[(t,0,0,-t*.38) for t in range(0,3501,250)],
           scl=[(0,.05),(187,.85),(672,1),(1420,1.02),(2250,.56),(2450,.16),(2700,1.10),(3490,.96)])
    crescents(f,'Wings',626,295,7)
    # Replace the former cut-in with ascending trails converging on the final flare.
    f.node('Descent',rot=[(t,0,0,t*.45) for t in range(0,3501,250)],
           scl=[(0,.05),(995,.95),(1420,1.08),(2230,.46),(2480,.02),(2630,1.15),(3080,1.51)])
    def helix(i):
        def at(t):
            a=i*tau/12+2.85*t
            r=660*(1-.72*t)
            v=taper(t)*(12+25*t)
            return r*cos(a),r*sin(a),36+456*t,v*cos(a),v*sin(a),v*.36
        return 30,at
    paths=[helix(i) for i in range(12)]
    k=[(900,0),(1270,.8),(2180,.9),(2460,1),(2820,0)]
    f.band(paths,'Descent',RED,k,1.56,tex='RemiVeil')
    f.band(paths,'Descent',WHITE,k,.12,.36,tex='SessSoft',solid=True)
    wave(f,'Release',573,2450)
    f.write()


def judgment():
    f=stage('Tribunal',3150)
    f.node('Rim',rot=[(t,0,0,-.32*t) for t in range(0,3151,210)],
           scl=[(0,.18),(135,.9),(664,1.02),(1210,.77),(1655,1.07),(2025,.74),(2405,1.05),(3120,.96)])
    crescents(f,'Rim',704,272,5)
    f.node('Counter',rot=[(t,0,0,.51*t) for t in range(0,3151,175)],
           scl=[(0,.11),(246,.88),(1340,1.06),(1880,.96),(2140,.25),(2410,1.04),(2850,.91)])
    crescents(f,'Counter',489,191,4)
    # The ninth strike throws ash and a second, faster pressure front through the rings.
    wave(f,'Last',617,2100)
    debris(f,Random(831),645,2110,920,4)
    f.write()


def lance():
    f=stage('Fallout',4210)
    f.node('Floor',scl=[(0,.18),(98,.86),(306,1),(2820,1.03),(4200,1.2)])
    plane(f,'Floor','Gouge',809,INK,[(0,.18),(85,.99),(2140,.97),(3120,.87),(4190,0)],True)
    plane(f,'Floor','Flare',798,RED,[(0,.02),(46,.93),(310,.41),(1160,.17),(1850,0)])
    wave(f,'Sonic',477,0)
    f.node('Wind',scl=[(0,.03),(92,.25),(511,.67),(1040,.94),(1770,1.04),(2570,1.12),(4080,1.01)],
           rot=[(t,0,0,t*.27) for t in range(0,4201,300)])
    crescents(f,'Wind',618,272,6)
    rng=Random(965)
    debris(f,rng,454,15,1150)
    f.node('Fan',scl=[(0,.05),(94,.82),(204,1.14),(460,1.44)])
    paths=rays(rng,505,47,.89)
    f.band(paths,'Fan',RED,[(0,.3),(66,.91),(345,0)],1.7,tex='RemiVeil')
    f.band(paths,'Fan',WHITE,[(0,.3),(58,.92),(245,0)],.23,tex='SessSoft',solid=True)
    f.write()


def wake():
    f=stage('Wake',2130)
    for j in range(6):
        # Match the six original Comet keys along local -X.
        x=423-198*j
        t=83*j
        node='Wake'+str(j)
        f.node(node,trn=[(0,x,0,0),(2120,x,0,0)],
               scl=[(t,.02),(t+68,.81),(t+136,.97),(t+512,1.07)])
        plane(f,node,'Gouge',289,INK,[(t,0),(t+60,1),(1530,.96),(2110,0)],True)
        plane(f,node,'Flare',277,EMBER,[(t,0),(t+54,1),(t+180,.59),(t+820,0)])
        plane(f,node,'Surge',225,WHITE,[(t,0),(t+53,1),(t+185,0)])
        f.sparks('Ash'+str(j),node,(0,0,40),(WHITE,EMBER,WINE),t+2,t+113,101,
                 size=20,life=.53,speed=403,gravity=1320,spread=76)
    f.write()


def cleave():
    f=stage('Cleave',1130)
    f.node('Slash',scl=[(0,.13),(118,.87),(298,1),(769,1.09),(1120,1.02)],
           rot=[(t,0,0,-540*(1-(1-t/1120)**2)) for t in range(0,1121,112)])
    crescents(f,'Slash',344,114,3)
    wave(f,'Lip',283,0)
    f.write()


def build():
    brushes()
    shatter()
    fault()
    eclipse()
    judgment()
    lance()
    wake()
    cleave()


if __name__=='__main__':
    build()
