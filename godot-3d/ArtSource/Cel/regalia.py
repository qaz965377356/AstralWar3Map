"""Scarlet's second costume and body. Bind coordinates in mm, +Y up, +Z forward.

The original 28 joint pivots are the pattern blocks. A piping or a row of
beads uses the same weight field as the cloth under it, including at folds.
"""
from io import BytesIO
import numpy as np
from numpy import cos, sin, pi
from PIL import Image
from scipy.interpolate import PchipInterpolator
from streams import smooth, unit
from vesper import linear, mix

TAU = 2*pi
PEARL = 'fff3eb'
PINK = 'f9c6cd'
BLOOD = 'b90938'
WINE = '530f31'
GOLD = 'ffcf87'
INK = '24132e'


def xyz(x, y, z):
    return np.stack(np.broadcast_arrays(x,y,z),-1)


def tint(a,b,t):
    return mix(linear(a),linear(b),np.clip(t,0,1)[...,None])


def along(table, t):
    return PchipInterpolator(np.linspace(0.,1.,len(table)),table)(t)


def domain(n,m,closed=False):
    return np.meshgrid(np.linspace(0,1,n,endpoint=not closed),np.linspace(0,1,m))


def two(a,b,t):
    return {a:1.-t,b:t}


def body(p):
    low = 1.-smooth(1250,1394,p[...,1])
    high = smooth(1430,1550,p[...,1])
    return {0:low,1:1.-low-high,2:high}


def skirt(p):
    x,y,z = p.T
    side = smooth(-130.,130.,x)
    edge = smooth(1210.,660.,y)
    outer = .29*edge*(2*side-1)**2
    inner = .30-.16*edge
    return {0:1.-outer-inner,19:inner*(1-side),24:inner*side,
            20:outer*(x<0),25:outer*(x>=0)}


def wings(side):
    def bones(p):
        a = 4 if side>0 else 7
        middle = smooth(223.,480.,abs(p[:,0]))
        tip = smooth(488.,702.,abs(p[:,0]))
        return {a:1.-middle,a+1:middle-tip,a+2:tip}
    return bones


class Cloth:
    def __init__(self):
        self.patches = []

    def add(self,p,bone,color,closed=False,reverse=False,uv=None):
        m,n,_ = p.shape
        row = np.arange(n*m).reshape(m,n)[:-1]
        i = row if closed else row[:,:-1]
        j = np.roll(row,-1,axis=1) if closed else i+1
        f = np.stack([i,j,i+n,j,j+n,i+n],-1).reshape(-1,3)
        if reverse:
            f = f[:,::-1]
        a = p.reshape(-1,3)
        w = bone(a) if callable(bone) else {bone:1.}
        joints = np.zeros((len(a),4),np.uint8)
        weights = np.zeros((len(a),4))
        for key,value in w.items():
            val = np.broadcast_to(value,(len(a),))
            active = val>0.
            slot = (weights[active]>0.).sum(axis=1)
            joints[active,slot],weights[active,slot] = key,val[active]
        assert np.max(abs(weights.sum(1)-1.))<1e-6
        c = linear(color) if isinstance(color,str) else color
        if uv is None:
            uv = np.stack(domain(n,m,closed),-1)
        self.patches.append((a,f,np.broadcast_to(c,p.shape).reshape(-1,3),
                             uv.reshape(-1,2),joints,weights))

    def bead(self,centre,r,bone,color,n=10,m=7,tilt=0.):
        u,v = domain(n,m,True)
        a,b = u*TAU,.025+v*(pi-.05)
        x,y,z = (xyz(sin(a)*sin(b),-cos(b),cos(a)*sin(b))*r).transpose(2,0,1)
        self.add(xyz(x*cos(tilt)-y*sin(tilt),x*sin(tilt)+y*cos(tilt),z)+centre,
                 bone,color,True)

    def cord(self,path,r,bone,color,n=7,depth=1.,guide=(0,0,1)):
        """Cross sections follow the centre line, also on curved piping."""
        path = np.asarray(path,float)
        t = unit(np.gradient(path,axis=0))
        guide = np.array(guide,float)
        if np.max(abs(t@guide))>.998:
            guide = np.eye(3)[np.argmin(np.max(abs(t),0))]
        l = unit(np.cross(t,guide))
        d = np.cross(l,t)
        a = np.arange(n)*TAU/n
        off = l[:,None,:]*cos(a)[:,None]+depth*d[:,None,:]*sin(a)[:,None]
        self.add(path[:,None,:]+np.asarray(r)[...,None,None]*off,bone,color,True,True)

    def emit(self,glb,part):
        p,f,c,uv,j,w = zip(*self.patches)
        idx = np.concatenate([tri+base for tri,base in zip(f,np.cumsum([0]+list(map(len,p))))])
        pos = np.concatenate(p)*.001
        a,b,d = pos[idx].transpose(1,0,2)
        cross = np.cross(b-a,d-a)
        assert np.min(np.linalg.norm(cross,axis=1))>1.e-12
        normal = np.zeros_like(pos)
        for corner in idx.T:
            np.add.at(normal,corner,cross)
        attrs = dict(POSITION=pos,NORMAL=unit(normal),TEXCOORD_0=np.concatenate(uv),
                     COLOR_0=np.concatenate(c),JOINTS_0=np.concatenate(j),WEIGHTS_0=np.concatenate(w))
        for key,i in part['attributes'].items():
            glb.put(i,attrs[key],bounds=key=='POSITION')
        i = part['indices']
        glb.access[i]['componentType'] = 5125 if len(pos)>65535 else 5123
        glb.put(i,idx.ravel())


def jewel(metal,stone,centre,r,bone,facing=1):
    p = np.array(centre)
    metal.bead(p,(r*1.1,r*1.34,r*.61),bone,GOLD)
    stone.bead(p+[0,0,r*.38*facing],(r*.82,r*1.1,r*.58),bone,'d90c41')
    stone.bead(p+[-r*.26,r*.46,r*.86*facing],(r*.19,r*.22,r*.10),bone,'fff5cf',8,5)


def ribbon(cloth,metal,stone,centre,span,bone,tilt=0.,facing=1,tails=0.):
    # Concave folded outer loops. A dark lining rolls back into the knot.
    x,y,z = centre
    def place(dx,dy,dz):
        return xyz(x+span*(dx*cos(tilt)-dy*sin(tilt)),
                   y+span*(dy*cos(tilt)+dx*sin(tilt)),z+facing*span*dz)
    for side in (-1,1):
        v,t = domain(16,18,True)
        angle = v*TAU
        q = .115+.29*t+.035*sin(pi*t)
        bend = .08*sin(t*pi*2+side*.48)
        along_loop = .055+t*.87+t**4*(.1*cos(angle)-.085*sin(angle)**2)
        h = q*cos(angle)+.27*t+bend
        thickness = (.13+.078*sin(pi*t))*sin(angle)+.07*sin(t*pi)-.155*t*t
        thickness += .042*(1.-t)*cos(angle*4+.4)
        surface = place(side*along_loop,h,thickness)
        colour = tint('72062a','ef163e',.51+.39*sin(angle)+.086*cos(angle*4)-.24*t)
        cloth.add(surface,bone,colour,True,side*facing<0)
        metal.cord(np.vstack([surface[-2],surface[-2,0]]),span*.012,bone,GOLD,5)
        if tails:
            u,t = domain(9,21)
            s = u*2.-1.
            r = .26+.36*t+.19*sin(t*4-.6)+.22*t*t
            dx = side*(r+s*(.122+.10*t))
            dy = -.07-t*tails+.23*t**5*(1.-abs(s))-.076*side*t
            dz = -.12+.14*sin(7*t+side*.6)+.034*cos(s*4)-.23*t
            if bone==3:
                # Both tails clear the temple, where the hair sweeps out.
                dx = -.12*t+side*(.24+.42*t+s*(.105+.06*t))
                dy = -.01-t*tails*(1. if side<0 else .42)+.21*t**5*(1.-abs(s))
                dz = .19+.092*sin(t*2.2)+.036*cos(s*4)
            elif bone==2:
                dz = .04+.06*sin(6*t)+.034*cos(s*4)
            flap = place(dx,dy,dz)
            cloth.add(flap,bone,tint('860731','e41b42',.52+.28*cos(4*s)+.18*sin(7*t)),reverse=side*facing>0)
            for k in [0,-1]:
                metal.cord(flap[:,k],span*.010,bone,GOLD,5)
    cloth.bead(centre,np.array([.205,.195,.167])*span,bone,BLOOD)
    jewel(metal,stone,[x,y,z+facing*.145*span],span*.126,bone,facing)


def bonnet(cloth,metal,stone):
    # Soft gathered crown, narrow velvet ribbon and two independently fluted brims.
    u,t = domain(91,17,True)
    a = u*TAU
    h = .012+1.82*t
    gather = cos(13*a+.65*t)
    r = (213+9*gather*t+4*cos(6*a))*sin(h)
    p = xyz(r*sin(a),2037+132*cos(h)+6*gather*t-11*sin(a),-22+r*cos(a)*1.07)
    cloth.add(p,3,tint('d48a9f','fff4e9',.62+.26*gather+.11*cos(a)),True,True)
    for layer in range(2):
        u,t = domain(147,10,True)
        a = u*TAU
        g = cos(21*a+layer*.25)
        r = 213+37*t-3*layer+t*(11*g+5*cos(42*a))
        y = 2043-49*t-25*layer+14*t*g+14*cos(a)-11*sin(a)-13*t*(1.-cos(a))
        rim = xyz(r*sin(a),y,r*cos(a)*1.04-22)
        tone = tint('ce839d' if layer else 'f1afbc','fff6e9',.54+.37*g+.09*t)
        cloth.add(rim,3,tone,True,True)
        for edge,col,rad in [(-1,'fff0de',3.),(-3,'b70c3d',1.9)]:
            row = rim[edge]
            cloth.cord(np.vstack((row,row[0])),rad,3,col,6,guide=(0,1,0))
    u,t = domain(112,6,True)
    a = TAU*u
    r = 235-8*t+2*cos(13*a)
    p = xyz(r*sin(a),2029+35*t+14*cos(a)-11*sin(a),r*cos(a)*1.063-22)
    cloth.add(p,3,tint('760b2f','df0a39',.34+.37*t+.16*cos(a*13)),True)
    for edge in (0,-1):
        metal.cord(np.vstack((p[edge],p[edge,0])),1.8,3,GOLD,5,guide=(0,1,0))
    # The satin band folds in towards the gathered crown.
    a,t = domain(112,6,True)
    a *= TAU
    r = 227-41*t+2*cos(13*a)
    cloth.add(xyz(r*sin(a),2064+8*t+14*cos(a)-11*sin(a),r*cos(a)*1.063-22),3,WINE,True)
    ribbon(cloth,metal,stone,(-178,2060,189),155,3,-.21,tails=1.37)
    # A small moon-shaped hair slide balances the large knot.
    t = np.linspace(0.,1.,27)
    a = -.66*pi+t*1.32*pi
    metal.cord(xyz(143+19*cos(a),1918+25*sin(a),144-9*cos(a)),.25+5*sin(t*pi),3,GOLD)
    jewel(metal,stone,[141,1917,151],6,3)

def pinions(cloth,metal,stone):
    # The reference has one long swept leading edge and hooked, concave bays.
    # Shape the wing in its open pose, allowing for the 79 degree upstroke.
    for side in (-1,1):
        weight = wings(side)
        def point(u,v):
            arc = np.clip(u*4,0,4)
            k = np.minimum(3,arc.astype(int))
            s = arc-k
            bow = sin(pi*s)
            def interp(row):
                a = np.array(row)
                return mix(a[k],a[k+1],s)
            # Tip is slightly open to keep a nonzero-area final ring.
            x = interp([59,398,716,1016,1422])
            top = interp([1584,1854,1946,1860,1477])+bow*interp([8,22,9,18,61])
            bottom = interp([1462,1186,1078,1130,1475])+bow*interp([44,167,134,158,128])
            back = -126-105*sin(u*pi)-139*u-113*v*sin(u*pi)-41*bow*sin(v*pi)
            return xyz(side*(x+v*interp([0,-142,-86,26,0])-23*bow*v),
                       mix(top,bottom,v),back)
        u,v = domain(85,20)
        p = point(u,v)
        light = .17+.45*v+.32*sin(pi*v)*abs(sin(4*pi*u))**.65
        col = tint('180e2c','752044',light)
        col = mix(col,linear('bb2148'),(.50*v**5)[...,None])
        cloth.add(p,weight,col,reverse=side>0,uv=np.stack([2+u,v],-1))
        t = np.linspace(0.,1.,85)
        cloth.cord(point(t,0.),28.-23*t,weight,INK,11)
        cloth.cord(point(t,1.),7.8-5*t,weight,'3c102d',8)
        cloth.cord(point(t,.989)+[0,0,3],3.-1.6*t,weight,'eb2952',6)
        for i in range(1,4):
            a = np.full(29,i/4.)
            s = np.linspace(0.,1.,29)
            rib = point(a,s)
            cloth.cord(rib,18.-13*s,weight,'24122e',9)
            end = rib[-1]
            q = np.linspace(0,1,12)
            cloth.cord(end+xyz(side*(14*q+31*q*q),-100*q,12*q*q),9*(1.-q)+.7,weight,INK)
            joint = rib[0]
            spur = xyz(side*(34*q-7*q*q),79*q-16*q*q,26*q*q)
            cloth.cord(joint+spur,22*(1.-q**.64)+.55,weight,INK,9)
            metal.bead(joint,(20,17,23),weight,'df9a53')
            jewel(metal,stone,joint+[0,0,17],11,weight)
        # Fine inner band at the leading edge, no screen-space lattice.
        metal.cord(point(t,.048)+[0,0,5],2.25,weight,'cf885b',5)
        cloth.bead((side*120,1560,-144),(76,81,76),weight,INK)


def bodice(cloth,metal,stone):
    # An ivory fitted bodice over a dark waist with a pointed velvet basque.
    u,t = domain(80,49,True)
    a = TAU*u
    rx,rz = along([(155,131),(131,104),(119,96),(124,101),(152,124),
                   (182,124),(158,91),(62,64)],t).transpose(2,0,1)
    y = 1127+579*t
    fold = (4.2+2.1*cos(3*a))*cos(a*16+t)*smooth(1350,1520,y)
    blouse = xyz((rx+fold)*sin(a),y,(rz+fold)*cos(a)-6)
    cloth.add(blouse,body,tint('d08299','ffece1',.67+.13*cos(16*a+t)+.12*sin(10*t)),True)

    # Follow the actual front vertices, all the way to the yoke.
    for i in (3,4,-3,-4):
        row = blouse[19:36,i]+[0,0,1.65]
        metal.cord(row,1.9,body,'f1bc76',6)
    def corset(a,t,off=0.):
        front = (cos(a)+1)*.5
        y = 1153+208*t-51*front**6*(1.-t)**2+52*t**2*sin(a)**2
        r = 133+37*(1.-t)**2+(5+2*sin(a)**2)*t**4+off+1.2*cos(a*12)
        return xyz(r*sin(a),y,(r*.827+4)*cos(a)-5)
    a = TAU*u
    cloth.add(corset(a,t),body,tint('3a1033','b10b36',.46+.21*cos(12*a)+.18*t),True)
    ring = np.linspace(0.,TAU,97)
    for level,radius,col in [(0,3.7,GOLD),(.078,1.9,'da854d'),(.94,1.6,GOLD),(1.,4.,GOLD)]:
        metal.cord(corset(ring,level,1),radius,body,col,6,guide=(0,1,0))
    v = np.linspace(.03,.99,29)
    for s in (-1,1):
        for j in range(3):
            metal.cord(corset(s*(.25+.56*j+.13*v),v,2),2.,body,'f1b45e',5)
        for j in range(4):
            f = np.linspace(-1,1,12)
            a = s*(.26+.029*j)*f
            metal.cord(corset(a,.19+.202*j+.081*f,3),2.,body,GOLD,5)
    # Two scalloped yoke tiers cover the shoulder seams.
    for layer in [1,0]:
        a,t = domain(104,11,True)
        a *= TAU
        k = cos(18*a+.43*layer)
        r = 53+t*(133+11*layer+9*k)
        h = 1738-113*t-20*layer+9*t*k-31*t*cos(a)**4
        yoke = xyz(1.075*r*sin(a),h,.857*r*cos(a)-7)
        cloth.add(yoke,2,tint('cc7088','fff0df',.69+.25*k),True,True)
        cloth.cord(np.vstack([yoke[-1],yoke[-1,0]]),4.1,2,BLOOD,7,guide=(0,1,0))
    u,t = domain(40,6,True)
    a = u*TAU
    cloth.add(xyz(64*sin(a),1733+t*23,64*cos(a)),2,WINE,True)
    metal.cord(xyz(64*sin(ring),1754,64*cos(ring)),2,2,GOLD,6,guide=(0,1,0))
    jewel(metal,stone,(0,1744,67),10,2)
    ribbon(cloth,metal,stone,(0,1623,149),112,2,-.03,tails=1.7)
    for i in [33,29,25,22]:
        jewel(metal,stone,blouse[i,0]+[0,0,3],7,body)


def gown(cloth,metal,stone):
    # The petticoat continues underneath both high sides, with the longest
    # train behind the moving legs. Flounces deepen towards the hem.
    def cut(a,t,layer):
        front = cos(a)
        gather = cos(12*a+.34*t)
        scallop = .5+.5*cos(8*a)
        pleat = 19*gather+6*cos(24*a+.51*t)+9*cos(6*a)
        if layer==0:
            flare = sin(t*1.41)**1.22
            r = 155+357*flare+t*pleat
            y = 1144-438*t+t**2*(70*front+29*scallop+24*front**7)
        elif layer==1:
            r = 382+t*151+t*pleat+(8+t*21)*cos(24*a)
            y = 817-190*t+79*front+30*scallop+19*t*cos(24*a)
        elif layer==2:
            r = 361+t*144+t*pleat+(9+t*20)*sin(24*a)
            y = 748-173*t+73*front+31*scallop+17*t*sin(24*a)
        else:
            # Split petal overskirt. The front opening exposes the pale tiers.
            split = (.5+.5*front)**5
            reach = 1.-.62*split
            flare = sin(t*reach*1.41)**1.15
            r = 174+375*flare+pleat*t
            y = 1148-403*t*reach+t*t*(53*front+22*cos(6*a))
        return xyz(r*sin(a),y,.875*r*front-.064*r-4)

    for layer in (2,1,0,3):
        u,t = domain(145,18 if layer in (0,3) else 9)
        a = TAU*u
        fold = .48+.31*cos(12*a+.34*t)+.14*cos(24*a)
        if layer==3:
            colour = tint('830729','e82046',.10+.66*fold+.17*t)
        elif layer==2:
            colour = tint('702044','e78096',fold)
        else:
            colour = tint('d58199','fff3e6',.51+.46*fold-.19*(1-t))
        uv = np.stack([(4+u if layer==0 else 6+u if layer==3 else u),t],-1)
        surface = cut(a,t,layer)
        cloth.add(surface,skirt,colour,reverse=True,uv=uv)
        cloth.cord(surface[-1],4,skirt,PEARL if layer!=3 else WINE,6,guide=(0,1,0))
        for row,col in [(-2,GOLD),(-3,'e59d64' if layer==3 else BLOOD)]:
            edge = surface[row]
            band = metal if row==-2 else cloth
            band.cord(edge,2.4 if row==-2 else 2.9,skirt,col,6,guide=(0,1,0))
    # Tied sash, front cameo and tails. The streamers keep the two original
    # Point attachment tracks and emerge from the rear of the knot.
    a,t = domain(80,8,True)
    a *= TAU
    r = 206-36*t+2.6*cos(5*t*pi)
    cloth.add(xyz(r*sin(a),1122+96*t-9*cos(a),(r*.90)*cos(a)-14),0,
              tint('840528','e82645',.57+.24*cos(t*5*pi)),True)
    jewel(metal,stone,[0,1175,175],27,0)
    metal.cord(np.array([[0,1152,181],[0,1134,211],[0,1118,235]]),3.8,0,GOLD)
    stone.bead((0,1113,244),(8,15,7),0,'de0b41')
    for s in [-1,1]:
        t = np.linspace(0,1,32)
        a = s*(.14+1.65*t)
        chain = xyz((184+95*sin(pi*t))*sin(a),1165-82*sin(pi*t),(189+84*sin(pi*t))*cos(a)-14)
        metal.cord(chain,3.,0,GOLD)
        jewel(metal,stone,chain[-1],10,0)
        bone = 26 if s>0 else 27
        u,t = domain(14,40)
        w = (u-.5)*2
        x = s*(69+484*t+51*sin(t*5.1)+w*(45+39*t))
        y = 1197-603*t+62*t**6*(1.-abs(w))+83*sin(t*5)
        z = -213-334*sin(t*1.8)-17*cos(w*5.1)+33*w*sin(t*9)
        p = xyz(x,y,z)
        cloth.add(p,bone,tint('680528','d01c40',.47+.23*sin(t*11)+.22*cos(5*w)),reverse=s<0)
        for col in [1,-2]:
            metal.cord(p[:,col],2.7,bone,GOLD)
    ribbon(cloth,metal,stone,(0,1193,-228),309,0,.03,-1)

def complexion():
    # UV rows are shared by the arm, neck and leg lofts. A gentle warm flush
    # at the elbow and knee leaves the joints legible under the cel shader.
    u,v = domain(256,256)
    tone = np.exp(-((v-.50)/.086)**2)*.32+.13*(1.-cos(u*TAU))
    col = tint('ffebdc','ed8891',tone)
    image = BytesIO()
    Image.fromarray(np.round(255*col**(1/2.2)).astype(np.uint8)).save(image,format='PNG')
    return image.getvalue()


def arms(skin,cloth,metal,stone):
    u,t = domain(28,12,True)
    a = TAU*u
    r = 53+13*t**2+13*(1.-t)**3
    skin.add(xyz(r*sin(a),1640+201*t,r*cos(a)),lambda p:two(2,3,smooth(1726,1799,p[:,1])),PEARL,True)
    for s in (-1,1):
        upper = 10 if s>0 else 13
        fore = upper+1
        hand = upper+2
        def arm(p):
            f = smooth(353.,443.,abs(p[:,0]))
            h = smooth(595.,653.,abs(p[:,0]))
            return {upper:1.-f,fore:f-h,hand:h}
        # Circular elbow section, then flatten gradually towards the wrist.
        def sleeve(t,a,r):
            return xyz(s*(161+469*t),1653-117*t-38*t*t+r*cos(a),
                       -27-26*sin(pi*t*.71)+r*sin(a)*(.99-.23*t))
        u,t = domain(24,35,True)
        a = TAU*u
        r = along([37,56,52,44,39,36,40,36,31,26,25],t)
        skin.add(sleeve(t,a,r),arm,PEARL,True,s<0)
        u,t = domain(48,16,True)
        a = u*TAU
        r = 51+42*sin(t*pi)**.75+4*cos(12*a)+2*cos(24*a)
        shell = sleeve(-.045+.389*t,a,r)
        cloth.add(shell,upper,tint('d88b9b',PEARL,.62+.22*cos(12*a)),True,s<0)
        for start,length,rad,expand,col in [(.306,.062,64,0,BLOOD),(.355,.078,58,21,PEARL),
                                          (.819,.059,37,23,PEARL),(.876,.075,36,0,WINE)]:
            b = upper if start<.5 else fore
            p = sleeve(start+t*length,a,rad+expand*t*(.81+.19*cos(12*a)))
            cloth.add(p,b,col,True,s<0)
            metal.cord(np.vstack([p[-1],p[-1,0]]),2,b,GOLD,6,guide=(1,0,0))
        # Pearl gloves. Four curling digits and a lower opposing thumb form a
        # shallow arch when the two hands meet in Hover.
        u,t = domain(20,17,True)
        a = TAU*u
        gauntlet = sleeve(.862+.14*t,a,along([36,33,30,28,26],t))
        cloth.add(gauntlet,arm,'fff5ee',True,s<0)
        x = 621+t*90
        w,h = along([(24,20),(27,22),(38,21),(36,16),(31,9)],t).transpose(2,0,1)
        p = xyz(s*x,1502-36*t+w*cos(a),-48+9*t+h*sin(a))
        cloth.add(p,hand,'fff6f0',True,s<0)
        v = np.linspace(0.,1.,14)
        for k,length in enumerate([65,74,70,54]):
            j = k-1.5
            path = xyz(s*(699+length*v),1470+16*j-27*v+3*j*v,
                       -39+6*v+29*v*v+2*j)
            cloth.cord(path,(9.4-.47*k)*(1.-.18*v-.74*v**9),hand,'fff5ef',9,.94)
        thumb = xyz(s*(651+63*v),1510+25*sin(pi*v*.67),-46+34*v)
        cloth.cord(thumb,13-4*v-7*v**8,hand,'fff5ef',9)
        jewel(metal,stone,(s*580,1522,-14),8,fore)


def legs(skin,cloth,metal,stone):
    for s in (-1,1):
        thigh = 21 if s>0 else 16
        shin,foot = thigh+1,thigh+2
        def leg(p):
            thigh_w = smooth(537.,674.,p[:,1])
            foot_w = 1.-smooth(131.,200.,p[:,1])
            return {thigh:thigh_w,shin:1.-thigh_w-foot_w,foot:foot_w}
        def limb(y,a,r):
            x = 77+.018*(y-168)+3*sin(y/109.)
            arch = -11+16*sin((y-169)/146.)-28*np.exp(-((y-415)/99.)**2)
            return xyz(s*x+r*sin(a),y,arch+1.06*r*cos(a))
        u,t = domain(28,28,True)
        a = u*TAU
        r = along([57,61,65,68,73,78,82,85,90,93,88],t)
        skin.add(limb(454+t*648,a,r),leg,PEARL,True)
        u,t = domain(28,22,True)
        a = TAU*u
        r = along([43,39,40,53,64,73,71],t)
        hose = limb(108+t*392,a,r)
        cloth.add(hose,leg,tint('dabac9','fff6ee',.70+.16*cos(a)-.23*t),True)
        for h,col in [(475,BLOOD),(492,PEARL)]:
            a,t = domain(70,6,True)
            a *= TAU
            band = limb(h+24*t+4*t*cos(14*a),a,72+t*(17+7*cos(14*a)) if h==492 else 74)
            cloth.add(band,shin,col,True)
            metal.cord(np.vstack([band[-1],band[-1,0]]),1.8,shin,GOLD,5,guide=(0,1,0))
        # Tie the ribbed stockings at the outer calf with a wine-red bow.
        ribbon(cloth,metal,stone,(s*124,484,36),47,shin,s*.17,tails=1.47)
        # Last, sole and curved, closed heel. Smooth instep under crossing straps.
        u,t = domain(30,31,True)
        a = TAU*u
        x = s*77
        z,y,w,h = along([(-79,98,1,2),(-69,100,36,55),(-23,101,52,71),
                          (18,97,53,62),(62,71,56,44),(110,58,63,40),
                          (154,58,59,37),(180,60,39,28),(191,59,1,1)],t).transpose(2,0,1)
        last = xyz(x+w*cos(a),y+h*sin(a),z)
        cloth.add(last,foot,tint('5b0c2d','d2123b',.54+.28*sin(a)+.12*cos(8*t)),True)
        for lift,col in [(0,INK),(10,'db955c')]:
            v,b = domain(36,4,True)
            angle = v*TAU
            sole = xyz(x+(56-10*cos(angle)+2*b)*sin(angle),
                       5+13*b+lift+29*(1.-smooth(-.55,.55,cos(angle))),
                       56+132*cos(angle))
            cloth.add(sole,foot,col,True)
        v,b = domain(24,9,True)
        cloth.add(xyz(x+(31+9*b)*sin(v*TAU),3+b*58,-32+(38+10*b)*cos(v*TAU)),foot,WINE,True)
        u,t = domain(36,6,True)
        a = TAU*u
        p = xyz(x+45*sin(a),167+22*t,-12+49*cos(a))
        cloth.add(p,foot,WINE,True)
        for edge in [0,-1]:
            metal.cord(np.vstack((p[edge],p[edge,0])),1.8,foot,GOLD,5,guide=(0,1,0))
        jewel(metal,stone,(x,178,37),8,foot)
        for d in [-1,1]:
            t = np.linspace(-1.,1.,19)
            strap = xyz(x+51*sin(t*1.49),146-42*t*t+15*d*t,35+24*d*t)
            cloth.cord(strap,7.,foot,WINE,8)
        ribbon(cloth,metal,stone,(x,101,113),51,foot,s*.13)


def fit(glb):
    mesh, = glb.doc['meshes']
    names = [glb.doc['nodes'][i]['name'] for i in glb.doc['skins'][0]['joints']]
    assert names == ['Bone%02d'%i for i in (7,8,9,20,21,22,23,24,25,26,10,11,12,27,28,29,
                                         4,5,6,18,19,1,2,3,16,17)]+['Point04','Point05']
    skin,cloth,metal,stone = [Cloth() for _ in range(4)]
    bonnet(cloth,metal,stone)
    pinions(cloth,metal,stone)
    bodice(cloth,metal,stone)
    gown(cloth,metal,stone)
    arms(skin,cloth,metal,stone)
    legs(skin,cloth,metal,stone)
    for name,part in zip(['Silk','Brocade','Filigree','Garnet'],[skin,cloth,metal,stone]):
        part.emit(glb,glb.part(mesh,name))
    m = glb.doc['materials'][glb.part(mesh,'Silk')['material']]
    m['name'] = 'SkinScarlet'
    for key in ('alphaMode','alphaCutoff','emissiveFactor','emissiveTexture'):
        m.pop(key,None)
    image = glb.doc['images'][0]
    glb.block(image['bufferView'],complexion())
    image['name'] = 'RoseSkin'
