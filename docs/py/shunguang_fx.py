"""H012. Sculpted sections in Blender, MDX800 choreography in milliseconds."""
import math
import random

import numpy as np
from PIL import Image


def surfaces(texture):
    y,x = np.mgrid[-1:1:256j,-1:1:256j]
    r = np.hypot(x,y)
    def tex(name,alpha,lum=1.):
        rgba = np.stack([np.ones_like(x)*lum]*3+[alpha],axis=-1)
        return texture(name,Image.fromarray((255*rgba.clip(0,1)).astype("uint8")))
    def bell(q):
        return np.exp(-q*q)
    def ramp():
        # Eight reflective facet finishes. Sampled by material slot, never projected.
        bands = np.array([[13,20,44],[255,246,219],[86,221,255],[255,183,90],
                          [152,49,46],[99,95,177],[170,208,255],[255,255,255]])
        v,u = np.mgrid[:256,:256]/256
        glint = 90*bell(21*(u-.3+v*.17)) + 68*bell(24*(u-.68+v*.19))
        rgb = bands[(v*8).astype(int)]*(.62+.49*(v*8%1))[...,None]+glint[...,None]
        return texture("Prism",Image.fromarray(rgb.clip(0,255).astype("uint8")),True)
    # All scrolling layers tile along U, with no fade along the direction of travel.
    t = x*math.pi
    fiber = y+.064*np.sin(t*3+y*6)+.027*np.sin(t*7+13*y)
    ink = (.61+.23*np.cos(fiber*12)+.16*np.cos(fiber*42))*(1-y*y)**.75
    brush = (.58*bell(2.55*fiber)+.5*bell(11*fiber)+.63*bell(45*(fiber-.45))+
             .54*bell(71*(fiber+.63))+.35*bell(43*(fiber+.38)))
    flare = bell(3.1*r)+.9*bell(24*x)*bell(2.4*y)+.9*bell(24*y)*bell(2.4*x)
    return [tex("Void",np.maximum(0,1-r*r)**1.5),tex("Vortex",ink),
            tex("Cut",brush),ramp(),tex("Glint",flare),
            tex("Ripple",bell(10*y)+.5*bell(2.8*y))]


def build(api):
    Mesh, material, write = api.Mesh, api.material, api.write_model
    tau, sin, cos = math.tau, math.sin, math.cos
    rng = random.Random(12012)
    tx = surfaces(api.texture)
    white,rose,gold,ice = (1,1,1),(1,.27,.15),(1,.73,.41),(.55,.81,1)
    ink = (.055,.14,.29)
    shadow, wash, foil, pulse, flow, star, line, dark, steel = range(9)
    mats=[material(0,"Blend"),material(1,"Blend",tex_anim_id=0),
          material(3,"Blend"),material(3,"AddAlpha"),material(2,"AddAlpha",tex_anim_id=0),
          material(4,"AddAlpha"),material(5,"AddAlpha"),material(5,"Blend"),
          material(3,"Transparent")]
    end, spec = 0, {}
    def start(name,ms):
        nonlocal end, spec
        end = ms
        spec = dict(name=name,bounds_radius=1250,sequences=[("Birth",0,end,True),("Death",end+10,end+110,True)],
                    textures=tx,materials=mats,tex_anims=[[(0,0,0,0),(end,-end/480,0,0)]],
                    bones=[dict(name="Root",pivot=(0,0,0))],geosets=[],geoset_anims=[],emitters=[])

    def node(name,**keys):
        spec["bones"].append(dict(name=name,parent=0,pivot=(0,0,0),**keys))
        return len(spec["bones"])-1

    def add(mesh,mat,b,col,keys,gain=1):
        alpha = [(0,0),*((t,v*gain) for t,v in keys if 0<t<end),(end,0),(end+10,0),(end+110,0)]
        spec["geoset_anims"].append(dict(geoset_id=len(spec["geosets"]),color=col,alpha=alpha))
        spec["geosets"].append(dict(geo=mesh.geo,material_id=mat,bone_id=b,unselectable=True))

    def plane(size,z):
        mesh=Mesh()
        mesh.face([(-size,-size,z),(size,-size,z),(size,size,z),(-size,size,z)])
        return mesh

    def point(a,r,z):
        return (r*cos(a),r*sin(a),z)

    def band(mesh,fn,steps):
        mesh.strip([tuple(fn(i/steps,k) for k in (-1,1)) for i in range(steps+1)])

    def scatter(t,color):
        spec["emitters"].append(dict(name="Petals",parent=0,pivot=(0,0,36),tex_id=4,speed=545,lat=85,grav=785,
            life=.44,l=190,w=190,rate=[(0,0),(t-1,0),(t,140),(t+96,46),(t+210,0),(end+10,0)],
            c1=white,c2=color,c3=gold,alpha=(245,235,0),scale=(39,24,5)))

    def motes(t,r):
        # Tiny, solid lozenges catch the light between the dark bands.
        for j in range(2):
            b = node(f"Motes{j}",rot=[(0,0,0,0),(t//2,0,0,57+j*31),(t,0,0,128+j*51)],
                     trn=[(0,0,0,0),(t,0,0,63+j*42),(t+318,0,0,135+j*53)])
            sparks = Mesh()
            for i in range(46):
                angle = rng.uniform(0,tau)
                d = rng.uniform(.33,1.16)*r
                z = rng.uniform(11,172)
                w = rng.uniform(1.2,5.4)
                x,y,_ = point(angle,d,z)
                for axis,sz in ((0,1),(1,2.6)):
                    sparks.face([(x-w*sz,y,z),(x,y+w*.62,z+w*axis),
                                 (x+w*sz,y,z),(x,y-w*.62,z-w*axis)])
            add(sparks,pulse,b,ice if j else white,
                [(33,0),(t//3,.91),(t//2,.49+j*.37),(t,1),(t+314,0)])

    def splinters(t,radius,count,peach=False):
        # Offset pivots let the facets tumble independently instead of rotating one plane.
        for i in range(count):
            a = i*tau/count+rng.uniform(-.18,.18)
            dist = radius*rng.uniform(.52,1.12)
            h = rng.uniform(.08,.36)*radius
            size = radius*rng.uniform(.12,.47 if peach else .32)
            b = node(f"Shard{t}_{i}",trn=[(t-35,*point(a,dist*.18,18)),(t+100,*point(a,dist*.81,h)),
                 (t+380,*point(a+.19,dist*1.22,21))],rot=[(t-35,34,77,math.degrees(a)),
                 (t+100,rng.randint(-66,85),54,math.degrees(a)+44),(t+389,146,124,math.degrees(a)+79)],
                 scl=[(t-35,.04),(t+60,1),(t+180,.87),(t+394,.06)])
            shard,edge = Mesh(),Mesh()
            api.instance(shard,"Mirror",lambda x,y,z:(size*x,size*y,size*(z-.36)),
                         (4,1,3,7,4,3,1,1) if peach else (0,1,2,3,4,5,6,2),edge)
            add(shard,foil,b,white,[(t-35,0),(t+30,1),(t+180,.92),(t+360,0)])
            add(edge,pulse,b,gold if peach else ice,[(t-35,0),(t+55,.6),(t+247,0)])

    def impact(t,r,peach=False):
        tint = gold if peach else ice
        b = node("Shatter",scl=[(t-30,.065),(t+42,.54),(t+138,1),(t+356,1.1)])
        rays,cracks,spray = Mesh(),Mesh(),Mesh()
        for i in range(31):
            a = i*2.4
            d = r*rng.uniform(.4,1.26)
            height = r*rng.uniform(.09,.91)
            w = rng.uniform(.02,.13)
            rays.face([point(a-w,d*.26,9),point(a,d,height),point(a+w,d*.3,15)])
            for j in range(3):
                k = rng.uniform(.51,1.23)
                spray.face([point(a,d*k,height*k),point(a-.014,d*k,height*k+9),point(a+.03,d*(k+.15),height*k+15)])
            if i%3==0 and not peach:
                rows=[]
                for j in range(9):
                    k = j/8
                    ang = a+rng.uniform(-.14,.14)
                    rows.append([point(ang+s*.084*(1-k+.04),d*k,7) for s in (-1,1)])
                    if j in (3,5):
                        cracks.face([rows[-1][0],point(ang+.24,d*(k+.21),9),rows[-1][1]])
                cracks.strip(rows)
        if not peach:
            add(cracks,dark,b,ink,[(t-15,0),(t+37,1),(t+346,.83),(t+540,0)],.46)
            add(cracks,line,b,ice,[(t-12,0),(t+91,1),(t+322,.56),(t+480,0)])
        flash=[(t-38,0),(t+15,1),(t+138,0)]
        add(plane(r*.83,42),star,0,tint,flash)
        add(rays,line,b,tint,[(t-6,0),(t+15,1),(t+129,0)])
        add(spray,pulse,b,tint,[(t-30,0),(t+75,1),(t+366,0)])
        if not peach:
            # The strike is only a few frames long. A tall asymmetrical fan
            # of ejecta reads even when the fastest part falls between frames.
            spray_core = Mesh()
            for i in range(17):
                a=i*2.4
                d = rng.uniform(.31,.94)*r
                z = rng.uniform(.2,1.28)*r
                spray_core.face([point(a-.31,32,9),point(a,d,z),point(a+.31,31,25)],
                                [(0,.28),(.8,.49),(1,.68)])
            add(spray_core,line,0,(.72,.86,1),[(t-2,0),(t+10,1),(t+45,.83),(t+100,0)])
        scatter(t,tint)

    def crescent(b,r,mirror,keys):
        metal,edge,light,fibers = Mesh(),Mesh(),Mesh(),Mesh()
        api.instance(metal,"Crescent",lambda x,y,z:(r*x,mirror*r*y,r*z),(4,1,3,3,4,3,1,7),edge)
        # A separate heated wake bends away from the ridgeline along its inner face.
        for j in range(9):
            a = rng.uniform(-.4,.3)
            dr = rng.uniform(-.36,.24)
            height = rng.uniform(-.21,.2)
            def wake(u,k):
                angle = -2.38+u*3.78
                envelope = sin(math.pi*u)**.69
                width = .375 if j==0 else .018+.011*(j%3)
                radius = .75+.26*u+envelope*((dr if j else .048)+k*width)
                z = .42+.27*sin(angle)+.19*(u-.5)+envelope*(height if j else .055)
                return point((angle+(a if j else 0))*mirror,r*radius,r*z)
            band(fibers if j else light,wake,24 if j else 44)
        flakes = Mesh()
        # Flying fragments continue along the tangent of the two cutting edges.
        for i in range(23):
            u = (i+.47)/23
            a = (-2.38+3.78*u)*mirror
            d = r*(.89+.27*u+.131*sin(i*7))
            h = r*(.45+.27*sin(a*mirror)+.105*sin(i*31))
            p = point(a,d,h)
            q = point(a-.14*mirror,d*.96,h+9)
            v = point(a-.09*mirror,d-8,h+4)
            w = point(a-.09*mirror,d-4,h-6)
            flakes.face([p,q,v],[(.52,.42)]*3)
            flakes.face([p,w,q],[(.14,.18)]*3)
        add(flakes,foil,b,(1,.8,.71),keys)
        add(light,wash,b,(.58,.053,.093),keys,.92)
        add(metal,foil,b,(1,.78,.66),keys)
        add(edge,pulse,b,(1,.87,.61),keys)
        add(light,flow,b,(1,.37,.26),keys,.87)
        add(fibers,line,b,(1,.69,.44),keys,.71)

    start("PetalCut",710)
    b = node("Draw",rot=[(0,0,0,-112),(98,0,0,-20),(162,0,0,37),(340,0,0,118),(509,0,0,163)],
             scl=[(0,.32),(103,1),(287,1.07),(476,1.13)])
    crescent(b,215,1,[(12,.81),(74,1),(153,1),(307,.44),(476,0)])
    b = node("Return",rot=[(83,0,0,170),(183,0,0,81),(375,0,0,-17)],
             trn=[(77,0,86,25),(218,-40,-34,0),(446,-52,-92,0)])
    crescent(b,148,-1,[(79,0),(165,.82),(249,.74),(392,0)])
    splinters(99,197,6,True)
    impact(96,208,True)
    write(spec)

    start("CrossingEchoes",740)
    for s in (-1,1):
        b = node("WingLeft" if s<0 else "WingRight",
                 trn=[(0,-205,s*201,0),(158,-61+s*34,s*85,28+28*s),(336,104,-s*92,18)],
                 rot=[(0,0,0,-s*126),(158,0,0,-s*41),(375,0,0,s*91)],
                 scl=[(0,.31),(125,1),(302,.91),(452,.42)])
        crescent(b,198,s,[(17,0),(65,1),(206,1),(378,.45),(462,0)])
    splinters(161,240,8,True)
    impact(161,235,True)
    write(spec)

    start("SilkStep",750)
    glide = node("Thread",scl=[(0,.12,.7,1),(75,1,1,1),(503,1,.14,.18)])
    trails, petals = Mesh(), Mesh()
    for i in range(6):
        def weave(u,k):
            w=sin(math.pi*u)**.62
            a=tau*u*.78+i*2.4
            return (600*u, (cos(a)*68+k*(55 if not i else 9))*w,62+sin(a)*49*w)
        band(trails,weave,28)
    for i in range(25):
        x,y,z=rng.uniform(0,590),rng.uniform(-68,68),rng.uniform(7,111)
        petals.face([(x,y,z),(x+42,y-6,z+8),(x+8,y+4,z+3)])
    add(trails,wash,glide,(.6,.045,.115),[(30,.87),(184,.75),(375,0)])
    add(trails,flow,glide,(1,.55,.28),[(20,1),(141,.92),(386,0)])
    add(petals,pulse,glide,gold,[(55,1),(256,.74),(495,0)])
    write(spec)

    def court(r,t,ult):
        # Convex chunks of obsidian rise independently from the fracture. No
        # rotating ground image. Leave the open center clear for the strike.
        ground = node("Ink",scl=[(0,.06),(135,.94),(t-69,1),(t+33,1.035),(t+391,.82)])
        add(plane(r*1.24,3),shadow,ground,ink,[(58,.24),(t-51,.36),(t+152,.31),(t+410,0)])
        # Lift disconnected, asymmetric pieces only at the actual blow.
        rocks=Mesh()
        for i in range(53):
            a = 2.4*i
            d = rng.uniform(.38,1.04)*r
            length = r*rng.uniform(.053,.22)
            h = rng.uniform(.14,.74)*length
            angle = rng.uniform(-.11,.12)
            w = rng.uniform(.04,.14)
            p = point(a,d-length,5)
            q = point(a+angle-w,d,4)
            u = point(a+angle+w,d+length*.26,7)
            v = point(a+angle,d+length*.18,h)
            for face,c in (([p,q,v],5),([p,v,u],2),([u,v,q],6)):
                rocks.face(face,[(x,(c+y)/8) for x,y in ((.17,.14),(.51,.31),(.82,.8))])
        lift=node("Uplift",scl=[(t,.79,.79,.01),(t+48,1,1,1),(t+147,1.038,1.038,.76),
                                  (t+376,1.06,1.06,.025)])
        add(rocks,foil,lift,(.46,.69,.94),[(t,0),(t+17,.74),(t+157,.56),(t+364,0)])
        if not ult:
            return
        # A hollow, feathered lip. The old solid fan sampled one near-black
        # atlas texel over the entire target, including the player's feet.
        pool=Mesh()
        def lip(u,k):
            a = u*tau
            d = .84+.056*sin(5*a)+.035*sin(14*a)+k*.105
            z = 6+(.12+.07*cos(a*3)+.055*sin(a*9))*(.55+.45*k)*r
            return point(a+.08*k,d*r,z)
        band(pool,lip,112)
        add(pool,line,ground,(.10,.49,.94),[(95,.57),(t,.83),(t+190,.42),(t+369,0)])
        # Brushes roll up in depth like broken waves and fold outward on impact.
        for i in range(4):
            a = i*1.59 + .15*sin(i*17)
            b=node(f"Crest{i}",rot=[(0,0,0,111),(410,0,0,21),(883,0,0,-76),
                                    (t-35,0,0,-121),(t+132,0,0,-145)],
                   scl=[(0,.33,.33,.01),(351,1,1,.84),(953,.94,.94,1),
                        (t-20,.79,.79,1.23),(t+76,1.14,1.14,.37),(t+235,1.25,1.25,.015)])
            body,ridge,silk = Mesh(),Mesh(),Mesh()
            for j in range(7):
                phase = rng.uniform(-.39,.23)
                height = rng.uniform(.18,.52)
                def wave(u,k):
                    w=sin(math.pi*u)**.72
                    d=.115+.88*u+(k*.107-.023*j)*w+.032*sin(u*10+j+.7*i)
                    z=.017+u**3*height+(.094*k+.091+.056*sin(9*u+i))*w
                    return point(a+phase+(2.6+.79*cos(i+j))*u,d*r,max(6,z*r))
                band(body,wave,12)
                if j%3==0:
                    band(ridge,lambda u,k:wave(u,.53+.87*k),21)
                band(silk,lambda u,k:wave(u,1+.071*k),13)
            keys=[(68,0),(300,1),(t-87,1),(t+45,.83),(t+204,0)]
            # Seven overlapping strips per crest. Keep moving water luminous
            # even when War3 draws it after the highlights or another spell.
            add(body,flow,b,(.036,.29,.67),keys,.38)
            add(ridge,flow,b,(.28,.77,1),keys,.83)
            add(silk,line,b,(.88,.92,1),keys,.76)
        # As the giant blade sets, jets of ink and silver spall rise off
        # the lip. Their silhouettes taper in both width and depth.
        fins, inlay = Mesh(),Mesh()
        for i in range(44):
            a = i*2.4
            d = rng.uniform(.72,1.04)*r
            h = rng.uniform(.13,.62)*r*(.72+.28*sin(3*a))
            w = rng.uniform(.018,.063)
            p = point(a,d*.77,10)
            q = point(a-w,d,19)
            u = point(a+w,d,23)
            v = point(a-.22,d+34,h)
            fins.face([p,q,v],[(.08,.05)]*3)
            fins.face([p,v,u],[(.57,.66)]*3)
            if i%2==0:
                inlay.face([q,point(a-w+.025,d,21),v],[(0,.33),(.8,.59),(.8,.51)])
        b=node("Riptide",rot=[(415,0,0,0),(880,0,0,-104),(t,0,0,-142)],
               scl=[(404,.77,.77,.01),(779,1,1,1.15),(t-55,.86,.86,.74),(t+120,1.28,1.28,.02)])
        keys=[(423,0),(667,.84),(t-14,.98),(t+87,0)]
        add(fins,pulse,b,(.39,.72,1),keys,.74)
        add(inlay,line,b,ice,keys)

    def swarm(ult):
        t = 550 if ult else 450
        # Per-blade approach, roll to expose the flats, then lock XY *before*
        # the plunge. Tip is the local origin. The body never scales in Z on hit.
        count = 16 if ult else 12
        radius = 384 if ult else 286
        streaks, sparks, cracks = Mesh(),Mesh(),Mesh()
        for i in range(count):
            a = tau*i/count + .18
            r = radius*(.98 if i%3 else .53)
            x,y,_=point(a,r,0)
            delay = 11*((i*5)%count)
            lock = t-126+(i%4)*9
            h = 263+39*cos(3*a)-77*sin(a)
            length = 280+32*sin(5*a)+32*(i%3==0)
            if ult:
                length *= 1.06
            yaw = -84+32*cos(a*3)
            tilt = -11*cos(a)
            # Impact stays at the gameplay tick. The last 25 ms cover >60%.
            b=node(f"Spiral{i}",trn=[(delay,*point(a-1.42,r*1.46,111)),
                   (delay+82,*point(a-.68,r*1.19,h*.76)),(lock-27,*point(a-.06,r*1.01,h*.98)),
                   (lock,x,y,h),(t-69,x,y,h+12),(t-46,x,y,.97*h),
                   (t-25,x,y,.73*h),(t-11,x,y,.41*h),(t,x,y,0),(t+340,x,y,0)],
                   rot=[(delay,59,31,yaw-96),(delay+99,39,18,yaw-37),
                        (lock,tilt,-7,yaw),(t,tilt,-7,yaw),(t+241,tilt,-7,yaw)],
                   scl=[(delay,.04,.04,.38),(delay+78,1,1,1),(t+133,1,1,1),
                        (t+206+delay//3,.01,.01,1)])
            sword=Mesh()
            api.instance(sword,"Edict",lambda x,y,z:(length*x,length*y,length*z))
            add(sword,steel,b,white,[(delay,0),(delay+23,1),(t+205+delay//3,1),(t+212+delay//3,0)])
            # A tail of wisps peels off along the bank, not the plunge.
            # The mesh follows the sword and cuts off before it changes direction.
            wake = Mesh()
            for j in range(3):
                def sweep(u,k):
                    d=length*(.05+.62*u)
                    angle=u*1.79+j*.35
                    return (d*cos(angle)+length*k*.045*sin(math.pi*u),
                            d*sin(angle),length*(.14+.97*u))
                band(wake,sweep,8)
            add(wake,flow,b,(.37,.71,1),[(delay,0),(delay+55,.91),(lock-52,.7),(lock,0)])
            # Streaks sit on the fixed impact coordinates. Afterwards they
            # collapse down to the pin points independently of the swords.
            for k in range(3):
                off = (k-1)*11
                side = 5 if k!=1 else 11
                peak = h+length*(.8 if k==1 else .42)
                band(streaks,lambda u,s:(x+off+side*s*sin(math.pi*u),y+off*.4,u*peak+10),4)
            for j in range(7):
                ang = a+2.4*j+.48*sin(i*j)
                d = rng.uniform(32,108)
                def p(dist,w,z):
                    return (x+dist*cos(ang)-w*sin(ang),y+dist*sin(ang)+w*cos(ang),z)
                sparks.face([p(0,-6,9),p(d,0,rng.uniform(45,147)),p(0,6,9)],
                            [(0,.35),(.73,.49),(1,.65)])
                if j<4:
                    cracks.strip([[p(0,s*4,9) for s in (-1,1)],
                                  [p(d*.44,s*2+12*sin(i+j),12) for s in (-1,1)],
                                  [p(d,s*.3,17) for s in (-1,1)]],.21,.73)
        b=node("Plunge",scl=[(t-74,1,1,.93),(t,1,1,1),(t+62,1,1,.015)])
        add(streaks,line,b,ice,[(t-67,0),(t-25,.6),(t,.99),(t+59,0)])
        s=node("Splashes",scl=[(t-1,1,1,.04),(t+35,1,1,1),(t+132,1,1,.16)])
        add(sparks,line,s,ice,[(t-1,0),(t+12,.93),(t+55,.64),(t+101,0)])
        add(cracks,line,0,white,[(t-1,0),(t+8,1),(t+85,.91),(t+211,0)])

    def fault(t,r):
        # Low fractured pressure front outruns the heavier fragments. The
        # position keys below are samples of separate ballistic trajectories.
        for k in range(3):
            b=node(f"Eject{k}",trn=[(t+dt,0,0,(84+47*k)*4*u*(1-u))
                         for dt in range(0,301+60*k,30)
                         for u in (dt/(300+60*k),)],
                   scl=[(t,.16,.16,.51),(t+53,.69,.69,1),(t+189,1,1,1),
                        (t+300+60*k,1.28,1.28,.53)])
            flecks=Mesh()
            for j in range(13):
                a=2.4*j+1.8*k
                d=r*rng.uniform(.26,1.11)
                size=rng.uniform(.023,.096)*r
                def chip(x,y,z):
                    return point(a+y*size/d,d+size*(z+x),size*(z*.8-y))
                api.instance(flecks,"Mirror",chip,(0,1,5,3,4,0,6,7))
            add(flecks,foil,b,(.59,.72,.93),[(t-1,0),(t+10,1),(t+188,1),(t+304+60*k,0)])
        b=node("Pressure",scl=[(t,.04,.04,.1),(t+27,.61,.61,.91),
            (t+58,.96,.96,1),(t+132,1.17,1.17,.25),(t+188,1.22,1.22,.04)])
        front=Mesh()
        for j in range(18):
            a=tau*j/18
            z=r*rng.uniform(.06,.27)
            band(front,lambda u,k:point(a+.33*u,r*(.93+k*.1*sin(math.pi*u)),9+z*(1-u)*(k+1)*.5),7)
        add(front,flow,b,ice,[(t-1,0),(t+15,1),(t+82,.8),(t+174,0)])

    start("SpiralRain",1120)
    court(329,450,False)
    swarm(False)
    motes(450,330)
    fault(450,330)
    impact(450,330)
    write(spec)

    start("MirrorVerdict",1920)
    court(465,1150,True)
    swarm(True)
    motes(1150,465)
    splinters(550,460,12)
    # Assemble in place, cock upwards, then drive straight through the breach.
    # Neither the angle nor the length changes while the tip is planted.
    giant = node("Qingming",trn=[(541,0,0,238),(718,0,0,273),(949,0,0,275),
                    (1038,0,0,330),(1081,0,0,336),(1100,0,0,329),
                    (1125,0,0,244),(1138,0,0,149),(1150,0,0,0),(1680,0,0,0)],
                 rot=[(535,-2,0,-169),(764,0,0,-92),(951,0,0,-73),(1081,0,0,-76),(1680,0,0,-76)],
                 scl=[(535,.01,.01,.71),(714,1,1,1),(1478,1,1,1),(1600,.03,.03,1)])
    great = Mesh()
    api.instance(great,"Qingming",lambda x,y,z:(x*580,y*609,z*540))
    add(great,steel,giant,white,[(553,0),(571,1),(1600,1),(1601,0)])
    # Counterwound trails taper behind the guard, leaving its facets readable.
    ribbons=Mesh()
    for j in range(5):
        def coil(u,k):
            a = .6+j*2.4+u*4.2
            d = 15+u*(83+j*8)+k*(8 if j%2 else 14)*sin(math.pi*u)
            return point(a,d,68+366*u+33*cos(2*a))
        band(ribbons,coil,26)
    orbit=node("Silk",trn=[(551,0,0,238),(1040,0,0,330),(1120,0,0,280)],
               rot=[(550,0,0,160),(802,0,0,38),(1099,0,0,-109)])
    add(ribbons,flow,orbit,ice,[(557,0),(700,.93),(957,.76),(1108,0)])
    # Edge sparks shed outwards from the spine in the last instant.
    column = Mesh()
    for i in range(14):
        a=i*2.4
        d=rng.uniform(30,100)
        h=rng.uniform(420,861)
        band(column,lambda u,k:point(a,d*(.42+u)+k*13*sin(math.pi*u)**.66,h*u),8)
    plunge=node("Skybreak",scl=[(1065,.22,.22,.62),(1145,1,1,1),(1189,1.22,1.22,.23),(1255,1.5,1.5,.01)])
    add(column,line,plunge,ice,[(1074,0),(1121,.62),(1150,1),(1225,0)])
    add(plane(315,47),star,0,ice,[(540,0),(555,.97),(611,0)])
    add(plane(142,3),star,giant,ice,[(612,0),(763,.46),(1015,.13),(1092,1),(1149,0)])
    splinters(1150,464,10)
    fault(1150,465)
    impact(1150,465)
    write(spec)
