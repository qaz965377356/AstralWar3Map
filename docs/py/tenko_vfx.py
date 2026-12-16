"""绯契天狐 · 独立重建技能，不写英雄、物编和按钮。时间为毫秒。"""
from math import cos, pi, sin, tau
from random import Random

from fang_vfx import taper
from tenko_materials import textures
from tenko_motion import (BLUE, FROST, GOLD, HONEY, ICE, INK, ROSE, RUBY, SMOKE, WHITE,
                          FoxStage, ease, fracture, splinters, unit)


def spirit_mask(f, node, keys, size):
    """A pitched, curved porcelain face with pointed ears and a projecting muzzle."""
    # v, width, height, ear rise, muzzle depth
    rings = [(0,.91,.47,.6,.04),(.18,.89,.44,.31,.12),(.29,.87,.42,.08,.2),
             (.46,.99,.19,.0,.29),(.61,.92,-.07,0,.4),(.75,.65,-.33,0,.56),
             (.84,.46,-.51,0,.59),(1,.12,-.76,0,.41)]
    vertices, faces, uv = [], [], []
    for j, (v, width, z, ear, depth) in enumerate(rings):
        for i in range(13):
            u = i/6-1
            h = z+ear*abs(u)**2
            y = .66*h-depth*(1-abs(u)**1.5)
            vertices.append((size*u*width, size*y, size*h))
            if not i or not j:
                continue
            n = j*13+i
            faces.append((n-14,n-13,n,n-1))
            lo, hi, prev = (i-1)/12, i/12, rings[j-1][0]
            uv.append([(lo,prev),(hi,prev),(hi,v),(lo,v)])
    f.add((vertices,faces,uv), node, (.89,.89,.93), keys, "TenkoMask", blend=True, order=5)
    f.disc(node, "Halo", GOLD, keys, size*1.56, (0,0,0), .24)
    for side in (-1,1):
        f.disc(node, "Glint", HONEY, keys, size*.31, (side*.38*size,-size*.44,0), .76)


def familiar():
    f = FoxStage("Familiar", 4000, 211)
    f.node("Spirit", trn=[(i*250,0,0,87+9*sin(i*pi/4)) for i in range(17)],
           rot=[(i*500,0,0,12*sin(i*pi/2)) for i in range(9)],
           scl=[(0,.23,.23,.23),(189,1.14,1.14,1.14),(372,1,1,1),(3720,1,1,1),(3990,.62,.62,.62)])
    keys = [(0,.22),(172,1),(3600,1),(3890,.74),(3999,0)]
    spirit_mask(f, "Spirit", keys, 55)
    f.node("Shadow")
    f.disc("Shadow","Soot",INK,keys,89,(0,0,11),dark=True)
    f.disc("Shadow","Seal",FROST,keys,78,(0,0,11),.58)
    # Two independent will-o'-the-wisps circle the mask and shed rising motes.
    for i in range(2):
        node = "Soul"+str(i)
        f.node(node,trn=[(j*125,82*cos(i*pi+j*pi/8),66*sin(i*pi+j*pi/8),
                          54+25*sin(j*pi/4+i*2)) for j in range(33)])
        f.disc(node,"Glint",WHITE,keys,49,(0,0,0))
        f.disc(node,"Halo",(ICE,ROSE)[i],keys,42,(0,0,0))
        f.sparks("SoulDust"+str(i),node,(0,0,0),(WHITE,(ICE,ROSE)[i],HONEY),6,3480,33,
                 size=17, life=.46, speed=65, gravity=-37)
    f.write()


def whirl(i, count, radius, height, sweep, width, delay=0, closing=False):
    """Every part of the curling flame follows the head with a different delay."""
    angle = tau*i/count
    def at(t, ms):
        age = ms-delay-74*(1-t)
        p = ease((age+67)/239)
        fall = ease((age-129)/338)
        a = angle+sweep*(t-.56)
        theta = a+.67*p-.23*fall+.081*sin(8*t+age*.014+i)
        d = radius*(.27+.65*t+.22*sin(t*pi))*(.57+.46*p)
        d *= 1-.86*fall if closing else 1+.12*fall
        z = 17+height*(.23+.77*p)*(.12+.88*t)*(.85+.52*fall)
        w = width*taper(t)*(.58+.42*p)*(1-.89*fall)
        return (d*cos(theta),d*sin(theta),z), w, (cos(a+.45),sin(a+.45),.52)
    return at


def foxfire():
    f = FoxStage("Foxfire", 840, 363)
    fracture(f,210,ICE)
    # The ground is hit first. A brief vertical eruption splits into three cold fox fires.
    f.node("Fountain", scl=[(0,.36,.36,.2),(61,1,1,1.14),(206,1.08,1.08,1.52)])
    splinters(f,"Fountain",[(0,.86),(49,1),(106,.74),(223,0)],137,19,16,ICE)
    paths = [whirl(i,3,185,h,2.37,48,i*27) for i,h in enumerate((139,196,93))]
    f.trails("Wisp",paths,[0,63,119,173,234,321,433,563],
             [(0,.62),(101,1),(235,.92),(397,.43),(562,0)],ICE,FROST,steps=16)
    f.node("Wreath", rot=[(0,0,0,72),(180,0,0,-68),(390,0,0,-139)])
    f.band([(21,lambda t: (161*cos(4*t),161*sin(4*t),27+78*t,25*cos(4*t)*taper(t),
                            25*sin(4*t)*taper(t),27*taper(t)))],
           "Wreath",ROSE,[(0,1),(99,.85),(394,0)],tex="TenkoWake",order=4)
    f.write()


def dash(recall):
    """Motion deforms within the 600 x 200 corridor. Damage occurs along it at t=0."""
    f = FoxStage("Recall" if recall else "Stride",610,774)
    tint, light = (RUBY,HONEY) if recall else (ICE,FROST)
    f.node("Path")
    f.disc("Path","Soot",INK,[(0,.83),(92,1),(278,.91),(589,0)],300,(300,0,13),dark=True,ry=100)
    f.burst("Slipstream","Smoke",11,14,513,(298,0,28),(490,95),(78,146,173),
            (INK,SMOKE,(.21,.20,.29)),124,100,tilt=55,alpha=(89,144,0),blend=True)
    f.burst("Motes","Petal",23,43,527,(292,0,35),(488,105),(16,22,5),
            (WHITE,light,ROSE),234,704,tilt=61)
    f.burst("Needles","Glint",19,3,259,(254,0,32),(441,100),(15,21,3),
            (WHITE,light,tint),487,292,cone=32,tilt=79,tail=.23)
    # A split stream converges at the landing point, then the wake narrows behind it.
    def stream(i):
        def at(t, ms):
            side = (-1,1,-1)[i]
            advance = ease((ms-41-i*17)/316)
            travel = advance*.94
            x = 600*(travel+(1-travel)*t)
            if recall:
                a = 2.34*pi*t+ms*.011+i*.51
                y = side*68*sin(a)*(.83+.17*taper(t))
                z = 57+side*49*cos(a)+i*19
            else:
                y = (side*63*sin(pi*t+.34*i)+16*sin(tau*t+i))*taper(t)
                z = 24+(31+61*i)*sin(pi*t)**2
            w = (38-6*i)*taper(t)**.6*(1-.93*advance)
            return (x,y*(1-advance),z*(1-.64*advance)), w, (0,1,.66*side)
        return at

    paths = [stream(i) for i in range(3 if recall else 2)]
    f.trails("Twist",paths,[0,44,92,144,192,252,329,403],
             [(0,.83),(53,1),(153,.92),(276,.61),(385,0)],tint,light,steps=21)
    # An instantaneous hairline leaves the much darker, longer-lived slash underneath.
    needle = [(18,lambda t: (600*t,0,28+14*t,0,17*taper(t),12*taper(t)))]
    f.band(needle,"Path",INK,[(0,1),(152,.93),(389,0)],1.65,tex="TenkoMist",blend=True,order=1)
    f.band(needle,"Path",WHITE,[(0,1),(77,.93),(237,0)],tex="TenkoWake",order=4)
    f.band(needle,"Path",WHITE,[(0,1),(132,.7),(295,0)],.145,tex="SessSoft",solid=True,order=5)
    f.node("Runner",trn=[(0,0,0,41),(55,304,0,54),(119,521,0,42),(177,600,0,31)])
    f.disc("Runner","Glint",WHITE,[(0,1),(137,1),(295,0)],118,(0,0,0))
    if not recall:
        # Crescent travelling in +X. The open side faces the point of departure.
        def bow(t):
            w = 27*taper(t)
            return -99*(2*t-1)**2-27,194*t-97,47*sin(t*pi),w,0,w*.69
        f.band([(21,bow)],"Runner",INK,[(0,0),(36,1),(155,.98),(259,0)],2.1,tex="TenkoMist",blend=True,order=1)
        f.band([(21,bow)],"Runner",BLUE,[(0,0),(45,1),(155,1),(260,0)],1.67,tex="TenkoMist")
        f.band([(21,bow)],"Runner",WHITE,[(0,0),(52,1),(168,.94),(249,0)],tex="TenkoWake",order=4)
    f.write()


def knot():
    f = FoxStage("Knot",840,385)
    fracture(f,235,ROSE)
    f.node("Slash", rot=[(0,0,0,-73),(114,0,0,54),(301,0,0,182),(453,0,0,237)])
    for i in range(2):
        paths = [whirl(j,2,214,54+72*i,(-1)**i*3.43,41-8*i,42*i,True) for j in range(2)]
        f.trails("Knot"+str(i),paths,[0,64,125,219,295,356,417,541],
                 [(0,.84),(77,1),(238,.94),(419,.28),(531,0)],
                 (RUBY,GOLD)[i],(ROSE,HONEY)[i],steps=17,parent="Slash")
    f.node("Snap", scl=[(0,.43,.43,.24),(63,1,1,1),(211,1.05,1.05,1.19)])
    splinters(f,"Snap",[(0,.88),(45,1),(129,.19),(178,0)],144,17,92,HONEY)
    f.write()


def festival():
    f = FoxStage("Festival",840,493)
    fracture(f,330,BLUE,heavy=True)
    # The ash stays between beats, but the leading edge has vacated the centre by 130 ms.
    f.node("Pulse", scl=[(0,.46,.46,.3),(46,1,1,1),(135,1.06,1.06,1.32)])
    splinters(f,"Pulse",[(0,.97),(39,1),(92,.49),(151,0)],188,26,131,FROST)
    f.node("Ripple", rot=[(0,0,0,-31),(185,0,0,47),(461,0,0,92)],
           scl=[(0,.57,.57,.54),(108,.87,.87,1),(286,1,1,1),(522,1.04,1.04,1.27)])
    curves = []
    for i in range(5):
        def foam(t, i=i):
            a = i*tau/5 + (1.61+.16*sin(i))*t
            d = 272+22*sin(3*t+3*i)+17*t
            w = (15+11*sin(5*t+i))*taper(t)
            return d*cos(a),d*sin(a),37+(36+24*cos(i))*t,w*cos(a),w*sin(a),w*.7
        curves.append((17,foam))
    f.band(curves,"Ripple",FROST,[(0,.87),(88,1),(251,.56),(466,0)],tex="TenkoWake")
    f.write()


def station(i):
    # Three opposed pairs. The second round starts at the final lamp positions.
    return .21+i*pi/3


def lamp_body(profile, paper=False):
    """Lathed paper lantern with a hexagonal frame and one panel per side."""
    verts, faces, uv = [], [], []
    for z, radius in profile:
        for k in range(6):
            a = tau*k/6
            verts.append((radius*cos(a), radius*sin(a), z))
    for j in range(0, len(verts)-6, 6):
        for k in range(6):
            u, v = j+k, j+(k+1)%6
            faces.append((u, v, v+6, u+6))
            v0, v1 = j/6/(len(profile)-1), (j/6+1)/(len(profile)-1)
            uv.append([(0,v0),(1,v0),(1,v1),(0,v1)] if paper else [(.5,.5)]*4)
    return verts, faces, uv


def lanterns():
    """Six falling paper lights. Contact advances in opposite pairs; light goes out before smoke."""
    f = FoxStage("Lanterns",810,535)
    f.node("Sites")
    body = lamp_body([(-36,18),(-24,28),(0,30),(24,28),(36,18)], paper=True)
    for i in range(6):
        a = station(i)
        x, y = 231*cos(a), 231*sin(a)
        lag = 69*(i%3)
        hit = 45+lag
        node = "Wick"+str(i)
        f.node(node,trn=[(0,x*.89,y*.89,245+lag*.91),(hit,x,y,51),(hit+43,x,y,54),
                         (hit+146,x,y,117),(467,x,y,168),(603,x,y,138),(736,x*.85,y*.85,110)],
               rot=[(0,0,0,32*i),(616,0,0,32*i+101)])
        keys = [(0,.63),(82,1),(461,.95),(563,.84),(669,0)]
        f.add(body,node,WHITE,keys,"TenkoPaper",blend=True,order=3)
        f.add(lamp_body([(34,24),(44,14),(48,0)]),node,INK,keys,"SessSoft",blend=True,order=4)
        f.add(lamp_body([(34,25),(39,21)]),node,HONEY,keys,"SessSoft",.76,order=5)
        f.disc(node,"Halo",GOLD,keys,72,(0,0,4),.91)
        f.band([(9,lambda t: (6*sin(7*t),0,-31-58*t,9*taper(t),2,0))],
               node,ROSE,keys,tex="TenkoWake",order=5)
        f.sparks("Ember"+str(i),node,(0,0,-19),(WHITE,HONEY,RUBY),hit,464,33,
                 life=.31,size=16,speed=102,gravity=218)
        # A travelling white front and a thin broken after-ring under each lamp.
        flash = [(0,0),(hit-17,0),(hit,1),(hit+54,.94),(hit+157,0)]
        ash = [(0,0),(hit-5,0),(hit+18,1),(481,.95),(754,0)]
        foot = (x,y,32)
        f.disc("Sites","Rift",INK,ash,104,foot,dark=True)
        f.disc("Sites","Seal",HONEY,[(0,0),(hit-5,0),(hit+35,1),(hit+175,.84),(hit+412,0)],96,foot)
        f.disc("Sites","Glint",WHITE,flash,161,(x,y,48))
        f.disc("Sites","Halo",FROST,flash,97,(x,y,56))
        f.burst("Puff"+str(i),"Smoke",3,hit,443,foot,(84,84),(58,102,147),
                (INK,SMOKE,SMOKE),86,155,alpha=(69,131,0),blend=True)
    for i in range(3):
        a = station(i)
        hit = 45+69*i
        # Short-lived white pillars punch out of the ink. Their axes are slightly offset.
        node = "Flares"+str(i)
        f.node(node,scl=[(0,1,1,.11),(hit-8,1,1,.2),(hit+54,1,1,1),(hit+197,1,1,1.21)])
        keys = [(0,0),(hit-18,0),(hit,1),(hit+69,.96),(hit+171,0)]
        jets = []
        rand = Random(i+116)
        for side in (-1,1):
            for j in range(10):
                b = rand.uniform(0,tau)
                h = rand.uniform(46,128) if j else 265
                s = rand.uniform(29,81) if j else 11
                def at(t, b=b, h=h, s=s, side=side, a=a):
                    d = 231*side
                    w = (1-t)**1.27*17
                    return (d*cos(a)+s*t*cos(b),d*sin(a)+s*t*sin(b),36+h*t,w,.28*w,w*.22)
                jets.append((4,at))
        f.band(jets,node,ICE,keys,1.87,tex="TenkoMist")
        f.band(jets,node,WHITE,keys,.49,tex="SessSoft",solid=True,order=4)

        def ray(t, a=a):
            s = (2*t-1)*323
            w = 24*taper(t)
            return s*cos(a),s*sin(a),49+12*sin(t*tau),-w*sin(a),w*cos(a),.52*w
        slash = [(18,ray)]
        f.band(slash,"Sites",INK,[(0,0),(hit-32,1),(hit+77,.84),(hit+193,0)],1.08,
               tex="TenkoMist",blend=True,order=1)
        f.band(slash,"Sites",BLUE,keys,1.63,tex="TenkoMist")
        f.band(slash,"Sites",WHITE,keys,.72,tex="TenkoWake",order=4)
        f.band(slash,"Sites",WHITE,keys,.16,tex="SessSoft",solid=True,order=5)
    f.batch_rigid()
    f.write()


def converge():
    """Second beat. Each stream takes a different aerial route into the same dark centre."""
    f = FoxStage("Converge",810,566)
    def route(i):
        a = station(i)
        def at(t, ms):
            # The trailing end leaves the lamp later than the advancing tip.
            age = ms - (i%3)*44 - i*4
            p = ease((age+51)/282)
            tail = ease((age-176)/263)
            u = tail+(p-tail)*t
            angle = a+(1.36+.39*sin(i*4))*u + .23*sin(pi*u)
            d = (1-u)*(231 + 206*u) + 16*sin(7*u+i)*sin(pi*u)
            z = 137*(1-u)+49*u+(123+76*cos(2*i))*sin(pi*u)
            w = (48+8*cos(i))*taper(t)**.63*(.11+.89*ease((p-tail)*2))
            return (d*cos(angle),d*sin(angle),z), w, (cos(a+.47),sin(a+.47),.68)
        return at

    paths = [route(i) for i in range(6)]
    f.trails("Return",paths,[0,34,75,125,162,215,267,325,391,453,512],
             [(0,.67),(77,1),(219,1),(365,.79),(510,0)],ICE,FROST,steps=15)
    for i, path in enumerate(paths):
        node = "Head"+str(i)
        f.node(node,trn=[(ms,*path(1,ms)[0]) for ms in range(0,361,20)])
        f.disc(node,"Glint",WHITE,[(0,.89),(128,1),(217,.92),(318,0)],99,(0,0,0))
        f.sparks("Snow"+str(i),node,(0,0,0),(WHITE,ICE,BLUE),9,287,41,size=20,
                 life=.39,speed=112,gravity=395)
    f.node("Vortex",rot=[(0,0,0,0),(157,0,0,106),(346,0,0,262),(593,0,0,396)],
           scl=[(0,1,1,.67),(174,.83,.83,1),(336,.34,.34,1.69),(566,.15,.15,2)])
    arcs = []
    for i in range(3):
        def arc(t, i=i):
            a = tau*i/3 - 3.62*t
            d = 184-96*t
            w = 36*taper(t)
            return d*cos(a),d*sin(a),25+86*t,w*cos(a),w*sin(a),w
        arcs.append((21,arc))
    f.band(arcs,"Vortex",HONEY,[(0,.87),(118,.97),(307,.74),(497,0)],tex="TenkoWake",order=4)
    f.node("Clash",scl=[(0,.33,.33,.34),(208,.33,.33,.34),(302,1,1,1),(485,1.24,1.24,1.17)])
    splinters(f,"Clash",[(0,0),(197,0),(261,.95),(319,.86),(454,0)],145,14,68,ICE)
    f.disc("Clash","Seal",FROST,[(0,0),(164,0),(269,.92),(364,.65),(552,0)],168,(0,0,21))
    f.burst("Ash","Smoke",7,237,529,(0,0,23),(137,137),(63,128,185),
            (INK,INK,SMOKE),94,169,alpha=(49,108,0),blend=True)
    f.burst("Sparks","Petal",25,224,548,(0,0,58),(135,135),(19,26,5),
            (WHITE,FROST,ROSE),327,753)
    f.write()


def nine_tails():
    """The mask surges upwards; nine independent plumes curl over it, then shed their tips."""
    f = FoxStage("NineTails",960,689)
    f.node("Veil",trn=[(0,0,-12,40),(101,0,-29,95),(216,0,-61,129),(449,0,-74,156),
                       (649,0,-55,186),(811,0,-22,213)],
           scl=[(0,.14,.14,.14),(154,1.12,1.12,1.12),(275,1,1,1),(546,.97,.97,.97),(835,.39,.39,.39)],
           rot=[(0,0,-17,-7),(174,0,4,6),(407,0,0,15),(792,0,-12,5)])
    spirit_mask(f,"Veil",[(0,0),(86,.66),(165,.99),(473,1),(621,.58),(772,0)],83)
    f.node("Core",scl=[(0,.31,.31,.21),(74,.89,.89,1.22),(175,1,1,1.39),(288,1.08,1.08,1.53)])
    splinters(f,"Core",[(0,1),(53,1),(103,.52),(226,0)],278,23,100,HONEY)
    f.disc("Core","Halo",RUBY,[(0,.67),(139,.68),(363,.29),(648,0)],237,(0,0,91))
    f.burst("Torrent","Glint",32,19,368,(0,0,52),(298,137),(19,28,5),
            (WHITE,HONEY,RUBY),638,987,cone=64,tail=.23)

    def tail(i):
        def at(t, ms):
            # A wave travels from the spine to the tip. Neighbouring tips have unequal
            # delays, lengths and lean; the outermost pair curls toward the camera.
            lag = 8*abs(i) + 7*(i%3) + t*59
            age = ms-lag
            spread = ease((age+91)/227)
            peel = ease((age-329)/285)
            a = i*.401
            wave = sin(6.1*t-age*.0091+i*.66)
            angle = a*(.49+.51*spread)+.38*(1-spread)+.046*wave
            angle += (.16+.037*cos(i))*sin(t*5.2-age*.005) + .11*peel
            s = (.34+.66*spread)*(.26+.74*t)
            reach = s*(297-26*(i%2)+9*sin(i*3))*(1+.09*peel)
            lift = s*(321-29*(i%2)+14*cos(i*2))
            x = reach*sin(angle)+7*wave*t
            y = 9+64*t*cos(a)+18*sin(pi*t+i)-35*abs(i/4)**4*t
            z = 83+lift*cos(angle)+45*t+peel*(28+44*t)
            w = (14+58*t)*taper(t)**1.48*(.26+.74*spread)*(1-.49*peel)
            return (x,y,z), w, (cos(a),-.32*sin(a),-sin(a))
        return at

    # Two alternating depths and temperatures leave visible gaps through the fan.
    times = [0,59,119,178,229,284,353,434,515,603,699,778,873]
    glow = [(0,.29),(95,.83),(237,1),(407,.9),(528,.69),(640,.25),(746,0)]
    for family, ids, tint, edge in [("Pearl",(-4,-2,0,2,4),RUBY,HONEY), ("Flame",(-3,-1,1,3),ROSE,FROST)]:
        f.trails(family,[tail(i) for i in ids],times,glow,tint,edge,steps=12,fur=True)
    # A second, low vortex moves in the opposite direction to the fan.
    f.node("Hem",rot=[(0,0,0,-52),(154,0,0,-178),(348,0,0,-308),(682,0,0,-430)],
           scl=[(0,.45,.45,.35),(174,.83,.83,.91),(365,.99,.99,1),(679,1.04,1.04,1.42)])
    curves = []
    for i in range(4):
        def hem(t, i=i):
            a = i*pi/2+(1.82+.22*sin(i*3))*t
            d = 232+69*t+22*sin(3.7*t+i)
            w = (28+17*sin(6*t+i))*taper(t)
            return d*cos(a),d*sin(a),35+(49+26*cos(i))*t**1.6,w*cos(a),w*sin(a),w*.76
        curves.append((22,hem))
    wave = [(0,.42),(143,1),(314,.78),(438,.54),(598,.17),(718,0)]
    f.band(curves,"Hem",BLUE,wave,1.38,tex="TenkoMist",opacity=.83)
    f.band(curves,"Hem",FROST,wave,.9,tex="TenkoWake",order=4)
    # Chipped radial sparks skip along the lower edge well after the face is visible.
    f.burst("Spray","Petal",26,219,525,(0,0,56),(412,287),(15,22,3),
            (WHITE,ICE,ROSE),433,1275,cone=87)
    f.burst("Dust","Smoke",8,362,571,(0,0,26),(445,387),(81,141,176),
            (INK,SMOKE,SMOKE),135,111,alpha=(41,107,0),blend=True)
    f.burst("Cinders","Glint",27,296,541,(0,0,49),(462,376),(14,33,5),
            (WHITE,ICE,BLUE),276,358)
    # Burnt petals rise on the rear updraft; hot fragments fall through the silhouette.
    f.burst("Sparks","Glint",23,138,561,(0,0,157),(428,129),(17,33,6),
            (HONEY,WHITE,ROSE),318,396,cone=35)
    f.burst("AshRain","Petal",24,277,642,(0,0,242),(479,147),(24,27,7),
            (HONEY,GOLD,RUBY),269,1638)
    f.burst("Wash","Smoke",6,167,705,(0,0,19),(498,264),(78,125,176),
            (INK,SMOKE,(.32,.26,.31)),104,245,alpha=(38,92,0),blend=True)
    f.write()


def build():
    textures()
    familiar()
    foxfire()
    dash(False)
    dash(True)
    knot()
    festival()
    lanterns()
    converge()
    nine_tails()


if __name__ == "__main__":
    build()
