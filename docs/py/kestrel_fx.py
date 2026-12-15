"""H007: native missile, travelling afterimage, wind vanes and falling ice/solar arrows."""
from math import cos, pi, sin, tau
from pathlib import Path

from astral_crown import Crown, GOLD, ICE, WHITE, flare, rays, ring, strips
from mdx800_codec import compile_model

RES = Path(__file__).resolve().parents[2]/'map/resource'
JADE, INK = (.06,1,.64), (.015,.11,.12)


def arrow(native):
    # The engine moves the missile. Only the instantaneous-hit afterimage animates along +X.
    m = Crown('KestrelFlight' if native else 'KestrelPierce',145 if native else 625, None if native else 400)
    if native:
        m.data['sequences'] = [('Stand',200,1800,False),('Death',1810,2150,True)]
    travel = 0 if native else m.bone('Arrowhead',trn=[(0,65,0,0),(95,302,0,0),(230,600,0,0)])
    z = 0 if native else 65
    def shaft(length,width,offset=0):
        def edge(i,t,k):
            a = i*pi/3
            r = offset+k*width*(sin(pi*t)**.65)
            return (t-1)*length,r*cos(a),z+r*sin(a)
        return strips(3,10,edge)
    def tip(i,t,k):
        s = 1 if i%2 else -1
        a = (i//2)*pi/2
        r = s*(1-t)*(17+k*6)
        return -32*(1-t),r*cos(a),z+r*sin(a)
    alpha = .94 if native else [(0,.92),(205,1),(262,.93)]
    m.layer(shaft(118,18),INK,alpha,travel,dark=True)
    m.layer(shaft(135,21),JADE,.42 if native else [(0,.4),(220,.45)],travel)
    m.layer(shaft(111,8),JADE,alpha,travel)
    m.layer(shaft(89,4),WHITE,alpha,travel)
    m.layer(strips(4,3,tip,'solid'),GOLD,alpha,travel)
    if not native:
        m.data['tex_anims'] = [[(0,0,0,0),(400,-2,0,0)]]
        # Thin contact cue at time zero, followed by a moving tip and a segmented wake.
        def rail(i,t,k):
            return 600*t,k*26*sin(pi*t),z
        m.layer(strips(1,16,rail),INK,[(0,.81),(100,.76),(260,0)],dark=True)
        m.layer(strips(1,16,rail),JADE,[(0,.97),(80,.92),(185,0)])
        for j in range(5):
            def vane(i,t,k):
                a = (j+t)*1.44+i*pi
                r = (9+23*sin(pi*(j+t)/5)+k*12)*sin(pi*t)**.44
                return (j+t)*120,r*cos(a),z+r*sin(a)
            t = 15+j*41
            m.layer(strips(2,16,vane,'flow'),JADE if j%2 else GOLD,
                    [(0,0),(t-1,0),(t,.96),(t+85,.73),(t+173,0)],flow=True)
        m.sparks('Fletching',z,8,195,.26,9,at=7,color=JADE)
    return m.data


def wind(contact):
    m = Crown('KestrelHit' if contact else 'KestrelDraw',125 if contact else 240,350 if contact else 640)
    z = 58 if contact else 9
    if contact:
        m.layer(flare(78,z),INK,[(0,.93),(87,.8)],star=True,dark=True)
        m.layer(flare(82,z+2),WHITE,[(0,1),(78,1),(192,0)],star=True)
        m.layer(rays(6,8,69,10,z,33,.25),JADE,[(0,1),(87,.96),(258,0)])
        m.sparks('Splinters',z,6,200,.24,10,at=5,color=GOLD)
    else:
        spin = m.bone('Wind',rot=[(i*150,0,0,57*i) for i in range(5)],
                      scl=[(0,1.3),(135,.77),(320,1.05),(600,1.34)])
        m.layer(ring(98,27,8,3,.08),INK,[(0,.94),(205,.8)],spin,dark=True)
        m.layer(ring(98,14,10,3,.08),JADE,[(0,1),(218,.96)],spin)
        def feather(i,t,k):
            a = tau*i/6+t*1.31
            r = 94-52*t+k*14*sin(pi*t)
            return r*cos(a),r*sin(a),11+117*t*t
        m.layer(strips(6,28,feather),GOLD,[(0,.11),(116,.92),(290,.75)],spin)
        m.sparks('Gust',20,15,310,.37,12,at=108,color=JADE)
    return m.data


def rain(ice):
    m = Crown('KestrelRime' if ice else 'KestrelSunfall',540,610)
    color = (.18,.67,1) if ice else GOLD
    # Three staggered groups per descending fan. Their shared footprint is radius 300.
    for j in range(3):
        start = j*54
        bone = m.bone('Flight'+str(j),trn=[(start,66,0,350),(start+151,0,0,0),(start+284,0,0,0)])
        def arrows(width):
            def edge(i,t,k):
                a = (i//2+j/3)*tau/4
                r = (72,174,267)[j]
                side = k*width*(sin(pi*t)**.65)
                return r*cos(a)+31*t+side*(i%2),r*sin(a)+side*(1-i%2),8+163*t
            return strips(8,8,edge)
        keys = ([(0,0),(start-1,0)] if j else [])+[(start,.93),(start+176,.97),(start+310,0)]
        m.layer(arrows(26),INK,keys,bone,dark=True)
        m.layer(arrows(17),color,keys,bone)
        m.layer(arrows(6),WHITE,keys,bone)
        def barbs(i,t,k):
            a = (i//2+j/3)*tau/4
            r = (72,174,267)[j]
            w = (1 if i%2 else -1)*t*(19+k*5)
            return r*cos(a)+7*t-w*sin(a),r*sin(a)+w*cos(a),8+42*t
        m.layer(strips(8,2,barbs,'solid'),ICE if ice else GOLD,keys,bone)
    expand = m.bone('Impact',scl=[(0,.35),(205,.83),(410,1.04),(600,1.1)])
    m.layer(ring(261,28,17,6,.11),color,[(0,.4),(165,.92),(340,.75)],expand)
    m.layer(rays(12,36,298,18,14,13,.1,.28),ICE if ice else JADE,[(0,.6),(110,.8),(420,0)],expand)
    m.sparks('Shards',15,14,401,.31,15,at=153,color=color)
    return m.data


def export(root):
    for data in [arrow(True),arrow(False),wind(True),wind(False),rain(True),rain(False)]:
        dest = root/'ranger/models'/(data['name']+'.mdx')
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(compile_model(data)[1])
        print(dest.name,dest.stat().st_size)


if __name__=='__main__':
    export(RES)
