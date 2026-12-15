"""Fifth Spirit. Distances in map units, times from each ON_WAVE_STEP cue in ms."""
from math import cos, sin, pi, tau, radians
from random import Random
import sys

import mdx800_codec as codec
from fang_vfx import DEST, Stage, taper
from kotori_fire import bake, eclipse_maps

WHITE = (1, 1, 1)
LIGHT = (1, .91, .61)
GOLD = (1, .51, .095)
FIRE = (1, .15, .018)
RED = (1, .038, .009)
CLAY = (.37, .058, .025)
ASH = (.095, .028, .04)
SOOT = (.05, .031, .047)
# Speeds in texture periods per second, independent of model lifetime.
SCROLL = {"KotoriCoal": -1.82, "KotoriVein": -1.82, "KotoriPenumbra": -1.82,
          "KotoriFlare": -1.38, "KotoriBlade": -2.47, "KotoriHeat": -.82}


class Fire(Stage):
    def __init__(self, name, duration, radius):
        super().__init__(name, duration, radius, source=False, prefix="H016_")
        self.node("Root")

    def flame_mesh(self, paths, bone, keys, width, power):
        # Subdivide across wide tapers. A single quad diagonal kinks the flowing UVs.
        vertices, faces, uv = [], [], []
        columns = 4
        for index, (steps, curve) in enumerate(paths):
            # Offset adjacent tongues so the same bright crest never repeats in a row.
            phase = (index*.61803399) % 1
            stretch = .72+.42*((index*.41+.72) % 1)
            base = len(vertices)
            for i in range(steps+1):
                x, y, z, dx, dy, dz = curve(i/steps)
                for j in range(columns+1):
                    k = width*(2*j/columns-1)
                    vertices.append((x+k*dx, y+k*dy, z+k*dz))
                    if not i or not j:
                        continue
                    idx = base+i*(columns+1)+j
                    faces.append((idx-columns-2,idx-columns-1,idx,idx-1))
                    uv.append([(phase+stretch*s/steps,t/columns) for s,t in
                               [(i-1,j-1),(i-1,j),(i,j),(i,j-1)]])
        self.add((vertices, faces, uv), bone, WHITE, keys, "KotoriFlare", power, order=2)

    def sheet(self, paths, bone, keys, width=1, power=1, core=True):
        # Heat, combustion and bright breaks convect at different speeds.
        self.band(paths, bone, ASH, keys, width*1.25, tex="KotoriHeat", blend=True,
                  order=0, opacity=.83*power)
        self.flame_mesh(paths, bone, keys, width, power)
        if core:
            self.band(paths, bone, LIGHT, keys, width*.35, tex="KotoriBlade", order=3, opacity=power*.78)

    def disk(self, bone, tex, radius, color, keys, power=1, z=8, dark=False, x=0, y=0):
        v = [(x+i*radius, y+j*radius, z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        self.add((v, [(0,1,2,3)], [[(0,0),(1,0),(1,1),(0,1)]]), bone, color, keys,
                 "Kotori"+tex, power, dark, 0 if dark else 1)

    def pulse_at(self, name, tex, n, start, duration, sizes, speed, gravity,
                 origin=(0,0,28), area=(40,40), cone=72, opacity=(255,205,0),
                 colors=(LIGHT, GOLD, RED), blend=False, tilt=None, roll=0):
        assert start+duration <= self.end
        cells = 4 if tex in ("Combust", "Fume", "Drift") else 1
        rate = ([(0, 0)] if start else []) + [(start, n), (start+1, 0), (self.end+10, 0)]
        self.emitters.append(dict(
            name=name, tex_id=self.texture("Kotori"+tex), pivot=origin,
            filter_mode="Blend" if blend else "Additive", priority_plane=4,
            rows=cells, cols=cells, squirt=True, rate=rate, life=duration/1000,
            scale=sizes, speed=speed, variation=.51, lat=cone, grav=gravity,
            w=area[0], l=area[1], time=.44, alpha=opacity, c1=colors[0], c2=colors[1],
            c3=colors[2], rot=[(0,0,tilt[0],tilt[1])] if tilt else ([(0,roll,0,0)] if roll else [])))

    def cloud(self, name, pos, area, start, size, count, life, speed=132):
        self.pulse_at(name+"Ash", "Fume", count, start+81, life-81, (size*.57, size*1.2, size*1.56),
                      speed, 195, pos, area, opacity=(0,104,0), colors=(CLAY, SOOT, SOOT), blend=True)
        self.pulse_at(name+"Fire", "Combust", count, start, int(life*.82),
                      (size*.36, size, size*1.12), speed, 210, pos, area,
                      colors=(GOLD, WHITE, FIRE), opacity=(33,145,0))
        self.pulse_at(name+"Embers", "Cinder", count+1, start+16, life-16,
                      (size*.49, size*.98, size*.43), speed*2.15, 323, pos, area, cone=87,
                      colors=(GOLD, FIRE, RED), opacity=(149,174,0))

    def write(self):
        tracks = []
        for mat in self.materials:
            name = self.tex[mat["tex_id"]].split("\\")[-1][:-4]
            if name in SCROLL:
                mat["tex_anim_id"] = len(tracks)
                tracks.append([(0, 0, 0, 0), (self.end, SCROLL[name]*self.end*.001, 0, 0)])
        name = self.prefix+self.name
        spec = dict(name=name, bounds_radius=self.radius,
                    sequences=[("Birth",0,self.end,True), ("Death",self.end+10,self.end+140,True)],
                    textures=self.tex, materials=self.materials, bones=self.bones,
                    geosets=self.geos, geoset_anims=self.anims, emitters=self.emitters,
                    tex_anims=tracks)
        raw = codec.compile_model(spec)[1]
        assert codec.parse_mdx_binary(raw)["format_version"] == 800
        (DEST/"vfx"/(name+".mdx")).write_bytes(raw)
        print(name, len(self.geos), "layers", len(self.emitters), "PRE2", len(raw), "bytes")


def jets(f, radius, height, count, node, keys, sector=tau, offset=0, power=1):
    """Irregular curved flame sheets. Keep their roots close to the ground on the way down."""
    rng = Random(count)
    paths = []
    for i in range(count):
        angle = offset + sector*(i+rng.random()*.75)/count
        h, reach = rng.uniform(.43, 1.1)*height, rng.uniform(.48, 1.02)*radius
        curl, phase = rng.uniform(-.49,.49), rng.uniform(0, tau)
        def tongue(t, a=angle, d=reach, h=h, curl=curl, p=phase):
            a += curl*t + .097*sin(t*9+p)
            r = d*(.24+.83*t**.67 + .046*sin(13*t+p))
            w = radius*.415*(.085+.915*taper(t))*(1-t**3)
            return r*cos(a), r*sin(a), 9+h*t, -w*sin(a), w*cos(a), w*.34
        paths.append((21, tongue))
    f.sheet(paths, node, keys, power=power, core=False)


def sparks(f, radius, height, origin=(0,0,0), count=38, delay=0):
    """Two envelopes for fast ejecta and slower hot fragments. Gravity changes only Z."""
    rng = Random(count)
    for j in range(2):
        name = "Ejecta"+str(j)
        finish = min(f.end-20, 420+j*164+delay)
        f.node(name, pivot=origin, scl=[(delay,.12), (delay+102,.64), (finish,1.22)],
               trn=[(delay,0,0,0), (delay+146,0,0,20), (finish,0,0,-114)])
        paths = []
        for i in range(count//2):
            a = rng.uniform(0,tau)
            dist = radius*rng.uniform(.46,1.28)
            high = height*rng.uniform(.12,1.22)
            def spark(t, a=a, d=dist, h=high, length=rng.uniform(.06,.39), width=rng.uniform(1.2,4.1)):
                p, w = 1-length*(1-t), width*taper(t)
                return (origin[0]+p*d*cos(a), origin[1]+p*d*sin(a), origin[2]+p*h,
                        -w*sin(a), w*cos(a), w*.33)
            paths.append((3, spark))
        k = [(delay,0),(delay+59,1),(delay+174,.98),(finish,0)]
        f.band(paths,name,GOLD if j else LIGHT,k,tex="KotoriGlow",order=4)


def axe():
    f = Fire("Axe", 650, 410)
    f.node("Swing", rot=[(0,0,0,29),(76,0,0,0),(194,0,0,-9),(420,0,0,-14)],
           scl=[(0,.56),(82,1),(382,1.06)])
    f.node("Torn", rot=[(0,0,0,33),(123,0,0,4),(405,0,0,-16)],
           scl=[(0,.38),(156,.98),(510,1.02)], trn=[(0,0,0,0),(510,0,0,73)])
    def edge(t):
        a = radians(58-114*t)
        r = 302-130*(1-t)**5-60*t**8
        w = 67*taper(t)
        return r*cos(a),r*sin(a),117-97*t,w*cos(a),w*sin(a),-w*.63
    k = [(0,.54),(56,1),(129,1),(258,.53),(362,0)]
    f.sheet([(54,edge)],"Swing",k,power=.93)
    f.band([(54,edge)],"Swing",LIGHT,k,.084,.37,1,"KotoriGlow",order=4)
    # Tangential ragged wakes turn inward behind the sharp leading edge.
    rng = Random(90)
    paths = []
    for i in range(13):
        def lick(t,a=.78-i*.14,h=rng.uniform(18,103),d=rng.uniform(80,208)):
            a += t*.57+.07*sin(t*13+a)
            r = 290-d*t
            w = (46-25*t)*taper(t)
            return r*cos(a),r*sin(a),58+45*a+h*t,w*cos(a),w*sin(a),w*.72
        paths.append((12,lick))
    f.sheet(paths,"Torn",[(0,.1),(75,.91),(185,.81),(488,0)],power=.61,core=False)
    f.disk("Root","Glow",215,RED,k,.51,x=165)
    f.cloud("Cut",(203,0,68),(73,385),47,129,4,503,125)
    sparks(f,137,139,(244,-61,63),28)
    f.write()


def crater():
    f = Fire("Crater",950,428)
    f.node("Shock",scl=[(0,.19),(62,.73),(139,.98),(490,1.12)])
    f.node("Vent",scl=[(0,.37,.37,.12),(98,.86,.86,1.08),(215,1,1,.84),(550,1.17,1.17,.16)],
           rot=[(0,0,0,0),(323,0,0,17),(567,0,0,25)])
    f.disk("Shock","Scorch",327,SOOT,[(0,1),(405,.94),(944,0)],1,4,True)
    f.disk("Shock","Surge",353,WHITE,[(0,.55),(92,1),(210,.91),(460,0)])
    f.disk("Shock","Glow",327,FIRE,[(0,1),(104,.91),(335,.29),(620,0)],.82)
    jets(f,221,225,11,"Vent",[(0,.24),(86,1),(195,1),(399,.41),(552,0)])
    # Branching fissures under the smoke, not a second circular wave.
    rng = Random(91)
    paths = []
    for i in range(11):
        angle = (i+rng.uniform(0,.83))*tau/11
        length = rng.uniform(166,283)
        bends = [rng.uniform(-.105,.105) for _ in range(11)]
        def fault(t,a=angle,d=length,b=bends):
            a += b[round(10*t)]
            r = 12+t*d
            w = (7+7*(1-t))*taper(t)
            return r*cos(a),r*sin(a),6,-w*sin(a),w*cos(a),0
        paths.append((10,fault))
    f.sheet(paths,"Shock",[(0,.96),(231,.89),(399,.55),(816,0)],power=.82)
    f.cloud("Blast",(0,0,43),(278,289),31,211,7,746,159)
    f.cloud("Fallout",(0,0,27),(367,353),136,133,4,713,165)
    f.pulse_at("Flash","Glow",2,0,151,(398,275,50),34,100,opacity=(214,86,0))
    f.pulse_at("Slag","Glow",28,40,648,(14,11,2),594,1650,area=(152,155))
    sparks(f,301,212,count=52)
    f.write()


def rekindle():
    f = Fire("Rekindle",950,260)
    f.node("Wings",scl=[(0,.12),(127,1),(382,.86),(770,.41)],
           trn=[(0,0,0,0),(214,0,0,26),(795,0,0,154)])
    paths = []
    for side in (-1,1):
        for i in range(5):
            def feather(t,side=side,i=i):
                w = 29*taper(t)
                return (-32*t-58*t*t,side*(13+(161-11*i)*t),
                        33+(115-21*i)*t*t+19*sin(t*pi),w*.49,side*w*.4,-w*.85)
            paths.append((16,feather))
    f.sheet(paths,"Wings",[(0,.2),(130,1),(381,.86),(754,0)],power=.88,core=False)
    f.disk("Root","Glow",143,GOLD,[(0,1),(220,.76),(616,0)])
    f.pulse_at("Lift","Cinder",14,34,838,(58,101,51),247,96,area=(142,144),cone=27)
    f.write()


def brand():
    end = 850
    f = Fire("Brand",end,367)
    k = [(0,0),(end*.24,.77),(end*.71,.87),(end*.93,1)]
    r = 250
    f.node("Draw",scl=[(0,.63),(end*.33,1),(end*.84,.89),(end,.31)],
           rot=[(0,0,0,0),(end*.61,0,0,87),(end,0,0,199)])
    f.disk("Root","Scorch",r*1.39,ASH,k,.73,4,True)
    f.disk("Root","Surge",r*1.36,WHITE,k,.84)
    rng = Random(108)
    paths = []
    for i in range(7):
        def strand(t,a=(i+rng.random()*.65)*tau/7,d=rng.uniform(.78,1.36)):
            a += 1.85*t + .083*sin(t*12+a)
            dist = r*d*(1-t**1.3)
            w = r*.187*taper(t)*(.8+.23*sin(34*t+a*2))
            return dist*cos(a),dist*sin(a),9+88*t*t,w*cos(a),w*sin(a),w*.38
        paths.append((23,strand))
    f.sheet(paths,"Draw",k,power=.73,core=False)
    f.pulse_at("Lift","Cinder",12,32,min(end-55,719),(91,128,59),216,137,area=(r*1.4,r*1.4))
    f.write()


def salvo():
    length, radius, end = (810,47,400)
    f = Fire("Salvo",end,length+155)
    k = [(0,.87),(40,1),(end*.28,.97),(end*.53,.57),(end*.83,0)]
    f.node("Jet",scl=[(0,1,.27,.27),(50,1,1.15,1.15),(120,1,.91,.91),
                       (end*.57,1,.62,.62),(end*.91,1,.08,.08)],
           rot=[(0,0,0,0),(end*.4,28,0,0),(end,56,0,0)])
    # A turbulent tapered jet. Neither the shell nor the whiter thread repeats a helix.
    def jet(t,a,phase):
        w = radius*(.67+.49*sin(t*pi)+.086*sin(t*23+phase)+.058*sin(44*t))*(1-t**12)
        d = w*.125*sin(17*t+phase)
        a += .36*sin(10*t+phase)
        # The ignition flare fills the near tip. Let the jet pinch into it.
        w *= .21+.79*min(1, t*18)
        return length*t,d*sin(a),d*cos(a),0,w*cos(a),w*sin(a)
    profiles = [(49,lambda t,i=i:jet(t,i*pi*.5,i*4.1)) for i in range(2)]
    f.sheet(profiles,"Jet",k,power=.93,core=False)
    f.band(profiles,"Jet",LIGHT,k,.31,tex="KotoriBlade",order=3,opacity=.79)
    f.band(profiles,"Jet",LIGHT,k,.12,tex="KotoriHeat",order=4)
    # Broken, incandescent slipstream tufts strip away from the surface downrange.
    rng = Random(16)
    f.node("Shear",trn=[(0,0,0,0),(end*.7,length*.15,0,0)],
           scl=[(0,1,.44,.44),(95,1,1,1),(end*.75,1,1.36,1.36)])
    wakes = []
    for i in range(14):
        def tuft(t,a=rng.random()*tau,x=rng.uniform(.04,.67),run=rng.uniform(.1,.25),
                 side=rng.uniform(.36,1.14)):
            a += .72*t
            d = radius*(.38+.82*side*t+.067*sin(14*t+a))
            w = radius*.29*taper(t)*(.86+.22*sin(a+15*t))
            return length*(x+t*run),d*cos(a),d*sin(a),0,w*cos(a),w*sin(a)
        wakes.append((9,tuft))
    f.sheet(wakes,"Shear",k,power=.61,core=False)
    f.node("Ignition",scl=[(0,.34),(49,1),(241,.24)])
    def fan(t,a,d):
        w = radius*.14*taper(t)
        return -21+48*t,d*t*cos(a),d*t*sin(a),0,-w*sin(a),w*cos(a)
    f.band([(6,lambda t,i=i: fan(t,i*tau/15,radius*(.54+i%4*.19))) for i in range(15)],
           "Ignition",GOLD,[(0,1),(70,.93),(230,0)],tex="KotoriBlade",order=4)
    f.pulse_at("Pressure","Glow",2,0,192,(radius*2.5,radius*1.76,21),17,50,
               (0,0,0),(17,18),colors=(LIGHT,GOLD,FIRE))
    f.cloud("Ignite",(19,0,1),(72,58),13,80,4,end-26,119)
    # Spall travels forward, outside the bright core.
    splinters = []
    for i in range(18):
        def streak(t,a=rng.uniform(0,tau),d=rng.uniform(.79,1.61),x=rng.uniform(.04,.77),
                   run=rng.uniform(.022,.13),size=rng.uniform(1.8,5.1)):
            w = size*taper(t)
            r = radius*d*(.73+t*.27)
            return length*(x+t*run),r*cos(a),r*sin(a),0,w,-w*.48
        splinters.append((4,streak))
    f.band(splinters,"Shear",GOLD,k,tex="KotoriGlow",order=4)
    f.pulse_at("Spray","Cinder",4,26,end-43,(101,168,58),216,239,
               (length*.45,0,0),(radius,radius*.87),cone=47,tilt=(78,0),opacity=(143,208,0))
    f.write()


# R: the emitter position is fixed by kotoriStep. Terrain pitch belongs only to the shot.
MUZZLE = (106, 0, 122)
INK = (.013, .006, .013)
IVORY = (1, .935, .795)


def glint(f, name, pos, start, span, size):
    f.pulse_at(name, "Glint", 2, start, span, (size*.47, size, size*.61),
               0, 0, pos, (0,0), colors=(LIGHT, IVORY, FIRE), opacity=(193,255,0))
    f.pulse_at(name+"Core", "Glow", 1, start, span, (size*.24, size*.34, size*.11),
               0, 0, pos, (0,0), colors=(IVORY, WHITE, GOLD))


def crown():
    f = Fire("Crown",2350,525)
    rng = Random(913)
    x,y,z = MUZZLE
    # A smaller dark disc holds the centre still while two planes of hot debris
    # wind in. The near-black break at 2.03 s makes the preflash read at game scale.
    k = [(0,0),(330,.35),(590,1),(1270,.94),(1850,1),(2020,.85),(2112,0)]
    f.node("Eclipse",pivot=MUZZLE,scl=[(0,.05),(355,.32),(680,.9),(1350,1),
                                        (1840,1.12),(2010,.67),(2110,.055)])
    f.disk("Root","Scorch",184,INK,[(0,0),(730,.41),(1970,.63),(2310,0)],1,34,True,x=x)
    f.disk("Eclipse","Scorch",117,INK,k,1,z,True,x=x)
    # Closed sphere under the moving corona, so the eclipse reads at side angles too.
    sphere = []
    for j in range(10):
        def latitude(t,j=j):
            lo,hi = (j-5)*pi/10, (j-4)*pi/10
            r = 25*(cos(lo)+cos(hi))
            w = 25*(cos(hi)-cos(lo))
            a = t*tau
            return (x+r*cos(a),r*sin(a),z+25*(sin(lo)+sin(hi)),
                    w*cos(a),w*sin(a),25*(sin(hi)-sin(lo)))
        sphere.append((28,latitude))
    f.band(sphere, "Eclipse", INK, k, tex="KotoriGlow", solid=True, blend=True)
    # Two tilted arcs roll around the sphere at a different rate than the intake.
    def limb(t, tilt):
        a = tau*t
        r, w = 51+1.8*sin(6*a), 6+1.5*sin(9*a)
        return (x+r*cos(a),r*sin(a)*cos(tilt),z+r*sin(a)*sin(tilt),
                w*cos(a),w*sin(a)*cos(tilt),w*sin(a)*sin(tilt))
    limbs = [(60,lambda t,b=b:limb(t,b)) for b in (-.81,.69)]
    f.band(limbs,"Eclipse",FIRE,k,2.31,tex="KotoriHeat",opacity=.88)
    f.band(limbs,"Eclipse",LIGHT,k,.56,tex="KotoriHeat",order=4)
    for j,sign in enumerate((1,-1)):
        node = "Corona"+str(j)
        rot = [(t, 17*sign, 24*sign, sign*a) for t,a in
               [(0,0),(820,83),(1470,198),(1810,303),(2020,437),(2150,555)]]
        f.node(node,pivot=MUZZLE,rot=rot,scl=[(0,.1),(532,.61),(870,1.12),
               (1430,.95),(1830,1.1),(2020,.55),(2130,.05)])
        curls = []
        for i in range(5):
            def curl(t,a=i*tau/5,delta=rng.uniform(-.18,.21),side=sign,outer=rng.uniform(18,46)):
                a += side*(1.89*t+delta)
                r = 38 + outer*(1-t)**2
                w = (16+11*t)*taper(t)
                return x+r*cos(a),r*sin(a),z+12*sin(2*a),w*cos(a),w*sin(a),w*.41
            curls.append((26,curl))
        f.band(curls,node,INK,k,1.48,tex="KotoriCoal",blend=True)
        f.band(curls,node,FIRE,k,1.38,tex="KotoriPenumbra",opacity=.84)
        f.band(curls,node,IVORY,k,tex="KotoriVein",opacity=.84)
        f.band(curls,node,GOLD,k,.17,-.66,tex="KotoriHeat",opacity=.92)
    f.node("Draw", pivot=MUZZLE,scl=[(0,1.45),(718,1),(1340,.91),(2020,.24),(2150,.04)],
           rot=[(0,0,0,0),(1190,0,0,54),(2180,0,0,154)])
    def thread(t,angle,d,h):
        a = angle+.48*t*t
        r = d*(1-.87*t)
        w = 1.6*taper(t)
        return x+r*cos(a), r*sin(a), z+h*(1-t), -w*sin(a),w*cos(a),w
    trails = [(9,lambda t,a=rng.random()*tau,d=rng.uniform(116,282),h=rng.uniform(-95,99):
               thread(t,a,d,h)) for _ in range(33)]
    f.band(trails,"Draw",GOLD,[(0,0),(190,.96),(523,.26),(1220,.63),(1980,1),(2080,0)],
           tex="KotoriBlade",order=4)
    glint(f,"Catch",MUZZLE,355,340,427)
    glint(f,"Collapse",MUZZLE,2070,280,768)
    f.pulse_at("CinderRise","Cinder",14,621,1254,(62,90,29),94,76,MUZZLE,(77,77),
               opacity=(159,227,0),colors=(GOLD,IVORY,RED))
    f.pulse_at("Radiance","Glow",2,2024,326,(57,202,160),0,0,MUZZLE,(0,0),
               opacity=(93,255,221),colors=(GOLD,IVORY,WHITE))
    f.disk("Eclipse","Glow",63,IVORY,k,.94,z+4,x=x)
    f.pulse_at("Centre","Glow",2,584,1430,(75,63,88),0,0,MUZZLE,(0,0),colors=(IVORY,GOLD,IVORY))
    # Rays gather locally at the muzzle. No screen filter or change to the player's camera.
    def ray(t,a,length):
        d = length*t
        w = (23+91*t)*(1-t**3)
        return x+d*cos(a),d*sin(a),z+5*t,-w*sin(a),w*cos(a),0
    f.band([(10,lambda t,i=i:ray(t,i*pi/3+.29,295 if i%3==0 else 181)) for i in range(6)],
           "Root",LIGHT,[(2075,0),(2185,.62),(2300,.86)],tex="KotoriGlow",order=5)
    f.write()


def sunfire():
    f = Fire("Sunfire",740,1260)
    rng = Random(16093)
    # First a hot filament, then a broad negative shape, then an extremely thin cut.
    # The tip is exactly local +1060, even during the switch from light to dark.
    k = [(0,0),(37,.45),(64,1),(237,1),(327,.91),(409,.18),(454,0)]
    f.node("Cut",scl=[(0,1,.02,.02),(49,1,.66,.66),(85,1,1.08,1.08),
                      (174,1,1,1),(291,1,.73,.73),(398,1,.067,.067),(495,1,.01,.01)])
    def profile(t,a):
        # Parallel sides through most of the lane, fraying and tapering into a point.
        w = 77*(.94+.045*sin(21*t)+.035*sin(41*t))*(1-t**12)*min(1,t*18)
        return 1060*t,0,0,0,w*cos(a),w*sin(a)
    planes = [(54,lambda t,a=a: profile(t,a)) for a in (0,pi/2)]
    f.band(planes,"Cut",INK,k,1.06,tex="KotoriCoal",blend=True)
    f.band(planes,"Cut",RED,k,1.35,tex="KotoriPenumbra",opacity=.51)
    f.band(planes,"Cut",FIRE,k,1.1,tex="KotoriPenumbra",opacity=.84)
    f.band(planes,"Cut",IVORY,k,1.035,tex="KotoriVein",order=4)
    for side in (-1,1):
        f.band(planes,"Cut",IVORY,k,.037,.73*side,tex="KotoriHeat",order=5,opacity=.81)
        # Sheets of fire peel off the cut and break apart before the echo.
        fringe = []
        for i in range(14):
            def wake(t,xx=i*59+rng.uniform(1,39),length=rng.uniform(131,242),phase=rng.random()*tau,
                     r=rng.uniform(9,51),side=side):
                w = (20+8*cos(phase+6*t))*taper(t)
                return (xx+t*length, side*(49+r*(1-t)+7*sin(phase+9*t)), 12*sin(phase+t*3)+16*t,
                        0, w*side, w*.52)
            fringe.append((9,wake))
        f.flame_mesh(fringe,"Cut",k,1,.71)
    f.node("Flash",scl=[(0,1,.29,.29),(34,1,1,1),(74,1,.04,.04)])
    flash = [(0,1),(30,1),(56,.54),(73,0)]
    f.band(planes,"Flash",LIGHT,flash,1.67,tex="KotoriGlow",order=4)
    f.band(planes,"Flash",WHITE,flash,.48,tex="KotoriHeat",order=5)
    f.band(planes,"Root",LIGHT,[(0,1),(54,.91),(72,0),(263,0),(365,1),(500,0)],
           .054,tex="KotoriHeat",order=5)
    # Forward scratches and reverse muzzle splinters make the shot's direction unambiguous.
    f.node("Spall",scl=[(0,.09),(76,.91),(249,1.16),(440,1.22)])
    strokes = []
    for _ in range(23):
        def recoil(t,a=rng.uniform(0,tau),reach=rng.uniform(18,80),d=rng.uniform(28,102),
                   width=rng.uniform(3,16)):
            w = width*taper(t)*(1-t)
            return -reach*t,d*t*cos(a),d*t*sin(a),0,-w*sin(a),w*cos(a)
        strokes.append((7,recoil))
    f.band(strokes,"Spall",INK,k,1.18,tex="KotoriCoal",blend=True)
    f.band(strokes,"Spall",GOLD,k,.17,.88,tex="KotoriHeat")
    f.node("Spray",trn=[(0,0,0,0),(195,106,0,0),(468,159,0,0)],
           scl=[(0,1,.55,.55),(214,1,1,1),(453,1,1.37,1.37)])
    streaks = []
    for i in range(58):
        def streak(t,a=rng.uniform(0,tau),r=rng.uniform(49,109),x=rng.uniform(0,656),
                   length=rng.uniform(41,231),width=rng.uniform(1.4,5)):
            d = r*(.79+.21*t)
            w = width*taper(t)
            return x+length*t,d*cos(a),d*sin(a),0,w,w*.74
        streaks.append((4,streak))
    f.band(streaks,"Spray",GOLD,k,tex="KotoriGlow",order=5)
    f.band(streaks[::3],"Spray",WHITE,k,.66,tex="KotoriHeat",order=5)
    glint(f,"Breach",(0,0,0),0,281,543)
    f.pulse_at("HotPoint","Glow",2,120,344,(146,97,40),0,0,(0,0,0),(0,0),colors=(WHITE,IVORY,FIRE))
    for side in (-1,1):
        f.pulse_at("Plasma"+str(side),"Drift",8,84,316,(52,113,154),106,241,
                   (713,side*47,14),(489,32),colors=(WHITE,IVORY,FIRE),opacity=(28,123,0),
                   cone=58,roll=-side*54)
    f.cloud("Exit",(1002,0,14),(61,103),84,151,6,593,166)
    f.pulse_at("Impact","Glow",2,39,181,(240,186,22),36,0,(1025,0,39),
               (19,51),colors=(IVORY,LIGHT,RED))
    for i in range(3):
        f.pulse_at("Sparks"+str(i),"Cinder",5,54+42*i,420,(68,122,47),216,367,
                   (237+296*i,0,0),(225,102),cone=49,tilt=(73,0))
    f.write()


def fault():
    f = Fire("Fault",1100,1170)
    rng = Random(704)
    # A compressed hot seam remains visible between the two banks of ejecta.
    f.node("Rift",pivot=(0,0,32),scl=[(0,1,1,1),(111,1,.69,1),(381,1,.32,1),(914,1,.055,1)])
    def scar(t):
        w = 32*taper(t)**.46
        return 1060*t,2.5*sin(19*t),32,0,w,0
    seam = [(48,scar)]
    k = [(0,1),(123,.98),(384,.89),(749,.38),(1023,0)]
    f.band(seam,"Root",INK,[(0,.9),(764,.81),(1095,0)],3.15,tex="KotoriHeat",blend=True)
    f.band(seam,"Rift",WHITE,k,.79,tex="KotoriFlare")
    f.band(seam,"Rift",IVORY,k,.26,tex="KotoriHeat",order=4)
    f.band(seam,"Rift",WHITE,k,.086,tex="KotoriGlow",order=5)
    for side in (-1,1):
        name = "Bank"+str(side)
        f.node(name,pivot=(0,0,28),scl=[(0,1,.26,.31),(134,1,.84,1),
               (360,1,1.07,1.13),(868,1,1.31,.18)])
        def ridge(t,side=side):
            w = (56+14*sin(22*t+side))*taper(t)**.63
            y = 68+8*sin(24*t)+7*cos(69*t+side)
            return 1060*t,side*y,35+18*taper(t),0,side*w,w*.38
        ridges = [(64,ridge)]
        fade = [(0,.76),(161,1),(513,.87),(1024,0)]
        f.band(ridges,name,SOOT,fade,1.24,tex="KotoriHeat",blend=True)
        f.band(ridges,name,CLAY,fade,tex="KotoriCoal",blend=True,opacity=.8,order=1)
        f.band(ridges,name,FIRE,[(0,.89),(162,.65),(478,.24),(698,0)],
               .79,-.35,tex="KotoriVein",order=3)
        # Thin chipped shelves split away from the trench, never a row of circular explosions.
        paths = []
        for i in range(23):
            px = i*43+rng.uniform(0,14)
            def stone(t,x=px,h=rng.uniform(6,51),y=rng.uniform(57,113),width=rng.uniform(3,15)):
                w = width*taper(t)
                return x+46*t,side*(y+27*t),29+h*t,0,w*.9,w*.48
            paths.append((5,stone))
        f.band(paths,name,INK,fade,tex="KotoriHeat",blend=True,order=2)
        f.band(paths,name,GOLD,[(0,1),(207,.59),(482,0)],.078,.78,tex="KotoriHeat")
        for j in range(3):
            t = 23+59*j
            pos = (165+339*j,side*81,52)
            f.pulse_at(name+"Ash"+str(j),"Drift",10,t,822,(121,210,235),122,225,pos,(369,68),
                       cone=57,opacity=(98,160,0),colors=((.65,.42,.29),(.25,.177,.149),SOOT),blend=True,roll=-side*46)
            f.pulse_at(name+"Fire"+str(j),"Drift",4,t+27,403,(60,136,180),118,219,pos,(317,68),
                       opacity=(142,91,0),colors=(LIGHT,FIRE,RED),roll=-side*39)
    f.pulse_at("Slag","Cinder",26,33,836,(82,144,46),238,514,(512,0,38),(954,154),
               colors=(GOLD,FIRE,RED),opacity=(237,174,0))
    f.write()

def ultimate():
    crown()
    sunfire()
    fault()


if __name__ == "__main__":
    if "--ultimate-only" in sys.argv:
        eclipse_maps()
    else:
        if "--mesh-only" not in sys.argv:
            bake()
        axe()
        crater()
        rekindle()
        brand()
        salvo()
    ultimate()
