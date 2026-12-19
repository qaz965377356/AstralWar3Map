"""Tailoring on the provided bind pose. X forward, Y lateral, Z up in source units.
Share hinge weights between membrane, spars and trim. Keep seam vertices welded.
"""
import functools
import math
from math import cos, sin, pi, tau
import numpy as np


@functools.lru_cache(None)
def dye(name):
    return (np.array(list(bytes.fromhex(name))) / 255.) ** 2.2


def mix(a, b, w):
    return a * (1-w) + b * w


def norm(a):
    return a / max(.000001, np.linalg.norm(a))


def vec(*args):
    return np.array(args, dtype=float)


rose = dye("f7b7ca")
shell = dye("fff0e3")
berry = dye("970f3c")
ruby = dye("ee2949")
gold = dye("f3b55b")
honey = dye("ffdc88")
night = dye("21152e")
silk, metal, glass = range(3)


class Surface:
    def __init__(self):
        self.xyz, self.colors, self.bones, self.faces = [], [], [], []
        self.inlay = []

    def patch(self, nu, nv, fn, closed=False, flip=False, zone=0):
        base = len(self.xyz)
        if zone: closed=False  # matched duplicate edge for the brocade seam
        stride = nu if closed else nu+1
        for j in range(nv+1):
            for i in range(stride):
                p, w, c = fn(i/nu, j/nv)
                self.xyz.append(p)
                self.bones.append(w)
                self.colors.append(c)
                self.inlay.append((2*zone+i/nu, j/nv))
        for j in range(nv):
            for i in range(nu):
                a, b = base + j*stride + i, base + j*stride + ((i+1) % stride)
                if flip:
                    a, b = b, a
                self.faces.extend([(a,b,b+stride), (a,b+stride,a+stride)])

    def finish(self):
        p = np.asarray(self.xyz)
        f = np.asarray(self.faces)
        n = np.zeros_like(p)
        normals = np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])
        keep = np.linalg.norm(normals,axis=1)>1e-7
        f, normals = f[keep],normals[keep]
        for k in f.T:
            np.add.at(n, k, normals)
        lens = np.linalg.norm(n,axis=1)
        n[lens<1e-9] = (0,0,1)
        n /= np.linalg.norm(n,axis=1)[:,None]
        joints = np.zeros((len(p),4),np.uint8)
        weights = np.zeros((len(p),4))
        for j, group in enumerate(self.bones):
            values = {group:1} if isinstance(group,int) else group
            assert len(values)<=4 and min(values.values())>=-1e-7
            for i,(bone, weight) in enumerate(values.items()):
                joints[j,i] = bone-1
                weights[j,i] = weight
        weights /= weights.sum(axis=1)[:,None]
        assert len(p)<65535
        return p,n,np.clip(self.colors,0,1),joints,weights,f.reshape(-1)


def tube(mat, curve, samples, rad, shade, sides=7):
    rows = [curve(j/samples) for j in range(samples+1)]
    axes = []
    x = vec(1,0,0)
    for j,(p,w) in enumerate(rows):
        t = norm(rows[min(j+1,samples)][0]-rows[max(0,j-1)][0])
        if abs(x@t)>.98:
            x = vec(0,1,0) if abs(t[1])<.9 else vec(0,0,1)
        y = norm(np.cross(t,x))
        x = norm(np.cross(y,t))
        axes.append((x,y))
    def profile(u,v):
        j = round(v*samples)
        p,w = rows[j]
        x,y = axes[j]
        r = rad(v) if callable(rad) else rad
        return p + r*(x*cos(tau*u)+y*sin(tau*u)), w, shade
    mat.patch(sides,samples,profile,True)


def bead(mat, center, axes, w, c, sides=10, steps=6):
    def spot(u,v):
        phi = (v-.5)*3.13
        d = vec(cos(tau*u)*cos(phi),sin(tau*u)*cos(phi),sin(phi))
        return center+axes*d,w,c*(.76+.24*v)
    mat.patch(sides,steps,spot,True)


def bow(mats, center, size, w, front=1):
    # Each loop curves back to the knot, with a pinched centre and a gold selvedge.
    for side in (-1,1):
        def loop(u,v):
            s = sin(pi*u)
            k = (v-.5)*2
            x = front*size*(-.34*sin(tau*u) + .065*cos(2*pi*v) + .18*s)
            y = side*size*(.12+.96*s)
            z = size*(k*(.12+.29*s) + .24*s - .09*sin(tau*u))
            c = mix(berry,ruby,.4+.33*sin(pi*v)+.21*sin(tau*u))
            return center+vec(x,y,z), w, c
        mats[silk].patch(24,7,loop)
        for edge in (0,1):
            tube(mats[metal], lambda u: loop(u,edge)[:2],20,size*.018,gold,5)
    bead(mats[silk],center,vec(.20,.23,.25)*size,w,berry)
    bead(mats[metal],center+vec(.185*size*front,0,0),vec(.094,.205,.205)*size,w,honey)
    bead(mats[glass],center+vec(.247*size*front,0,0),vec(.083,.146,.152)*size,w,ruby)


def bonnet(mats, vesper=False):
    def cap(u,v):
        a = tau*u
        r = cos(v*1.555)
        scallop = .41*cos(14*a)*r
        p = vec(-2.52+cos(a)*r*(15.98+scallop),sin(a)*r*(15.55+scallop),
                143.35+11.51*sin(v*1.54)+3.05*r*cos(a)+.22*r*cos(14*a))
        return p,4,mix(dye("ed96b4"),shell,.5+.18*cos(a*14)+.27*v)
    mats[silk].patch(112,16,cap,True)
    bead(mats[silk],vec(-2.48,0,154.83),vec(1.73,1.73,.61),4,rose)
    def hem(u,v):
        a=tau*u
        c=cos(22*a)
        x=-2.52+cos(a)*(15.92+v*(4.27+.92*c))
        y=sin(a)*(15.63+v*(3.96+.95*c))
        z=143.66+3.08*cos(a) - (8.3-3.12*cos(a))*v**1.32 + (.73*c+.38*cos(44*a))*v
        return vec(x,y,z),4,mix(dye("df86a1"),shell,.58+.22*c+.18*v)
    mats[silk].patch(176,8,hem,True,True,zone=4 if vesper else 0)
    for t,r,c in ((1,.245,shell),(.87,.115,berry)):
        tube(mats[silk],lambda u: hem(u,t)[:2],176,r,c,6)
    def band(u,v):
        a=tau*u
        return vec(-2.52+cos(a)*(16.55+.38*v),sin(a)*(16.17+.21*v),144.18+3.05*cos(a)-v*2.38),4,mix(berry,ruby,.3+.38*v)
    mats[silk].patch(112,4,band,True,True)
    for t in [0,1]:
        tube(mats[metal],lambda u: band(u,t)[:2],112,.128,honey,6)
    for j in range(22):
        p=hem((j+.5)/22,.955)[0]
        bead(mats[metal],p,vec(.34,.34,.39),4,honey,7,4)
    bow(mats,vec(10.5,-12.6,146.35),6.25,4)
    # Garnet pendant and a fine chain draped over the left pleats.
    tube(mats[metal],lambda u:(vec(10.75-8.5*u,-13.1-5.4*u,146.3-5.6*u-2.2*sin(pi*u)),4),23,.154,honey)
    bead(mats[metal],vec(2.25,-18.53,140.32),vec(.64,.63,.67),4,honey)
    bead(mats[glass],vec(2.25,-18.53,138.91),vec(.64,.64,1.21),4,ruby,7,4)
    if vesper:
        # Two asymmetric sprays, gold teardrops and the lifted arcs of a comb.
        for j in range(7):
            a=-1.04+j*.31
            p=vec(-2.52+15.41*cos(a),15.55*sin(a),145.92+3.1*cos(a))
            reach=3.18+4.47*(1-abs(j-3)/4)
            def tip(v):
                return p+vec(-3.6*v*v,2.2*sin(a)*v,reach*v),4
            tube(mats[metal],tip,10,lambda v:.36-.23*v,gold,6)
            bead(mats[glass],tip(1)[0],vec(.48,.49,.81),4,ruby,8,6)
            if j:
                tower=tip(1)[0]
                tube(mats[metal],lambda v:(mix(last,tower,v)+vec(0,0,-2.41*sin(v*pi)),4),13,.126,honey,5)
            last=tip(1)[0]


def wings(mats,vesper=False):
    # Four scallops. Ribs and trailing trim share the membrane's exact skinned endpoints.
    for side in (-1,1):
        first=5 if side>0 else 8
        def bones(y):
            x=min(2.,max(0.,(abs(y)-17.8)/18.4))
            i=min(1,int(x))
            t=(x-i)**2*(3-2*(x-i))
            return {first+i:1-t,first+i+1:t}
        def point(u,v):
            top=([5,25,43,61,79])
            low=([5,22,42,62,79])
            j=min(3,int(u*4))
            k=u*4-j
            q=sin(k*pi)
            yt=mix(top[j],top[j+1],k)
            yb=mix(low[j],low[j+1],k)
            zt=[114,124.8,136.5,130.7,92]
            zb=[111,96.2,88.8,93,92]
            high=mix(zt[j],zt[j+1],k)+[0.45,1.4,2.2,5.35][j]*q
            bottom=mix(zb[j],zb[j+1],k)+[2.7,5.1,6.5,5.6][j]*q
            y=mix(yt,yb,v)
            x=-7.6-5.5*sin(u*pi)-2.45*u-11.4*v*sin(u*pi)-2.2*q*sin(v*pi)
            z=mix(high,bottom,v)
            if vesper:
                y=y+43*u**1.3
                z+=9.4*sin(u*pi)*(1-v)+12.73*u**4-4.7*v*sin(u*pi)
                x-=3.74*u*u+3.26*u*sin(v*pi)
            return vec(x,side*y,z),bones(y)
        def web(u,v):
            p,w=point(u,v)
            sheen=abs(sin(u*4*pi))**.51
            crimson=(v**3)*.53
            c=mix(dye("251330"),dye("703557"),.23+.41*sheen+.17*sin(v*pi)+.08*sin(6*u+5*v))
            c=mix(c,dye("a4264a"),crimson)
            return p,w,c
        mats[silk].patch(112 if vesper else 80,30 if vesper else 23,web,False,side==1,zone=1 if vesper else 0)
        if vesper:
            for i in range(4):
                def arch(v):
                    p,w=point((i+v)*.25,.18+.48*sin(v*pi)**.78)
                    return p+vec(.28,0,0),w
                tube(mats[metal],arch,32,.142,gold,6)
                for j in range(1,5):
                    p,w=point((i+j/5)*.25,.964)
                    length=1.98+2.2*sin(pi*j/5)
                    tube(mats[metal],lambda v:(p+vec(.12,0,-v*length),w),5,.108,honey,5)
                    bead(mats[glass],p+vec(.12,0,-length-.66),vec(.48,.48,1.11),w,ruby,7,5)
                if i>0:
                    p,w=point(.25*i,.036)
                    axis=vec(-1.6,side*(3.4+i*.26),5.7-i*.44)
                    tube(mats[silk],lambda v:(p+v*axis+vec(0,side*2*v*v,-.42*v*v),w),
                         9,lambda v:1.13*(1-v)+.073,night,7)
                    bead(mats[metal],p,vec(1.17,1.32,1.35),w,gold)
        tube(mats[silk],lambda u:point(u,0),80,lambda u:1.35-1.13*u,night,9)
        tube(mats[silk],lambda u:point(u,1),80,.44,berry)
        tube(mats[metal],lambda u:point(u,.968),80,.14,gold,5)
        for i in (1,2,3):
            tube(mats[silk],lambda v:point(i/4,v),27,lambda v:.87-.55*v,night)
            p,w=point(i/4,0)
            bead(mats[metal],p,vec(.91,.89,1.12),w,gold)
            p,w=point(i/4,1)
            tube(mats[metal],lambda v:(p+vec(-.3*v,.8*side*v,-2.5*v),w),5,lambda v:.5-.45*v,honey)
        p,w=point(.5,0)
        tube(mats[silk],lambda v:(p+vec(1.6*v,side*3*v,5.21*v-1.51*v*v),w),8,lambda v:1.64*(1-.97*v),night,9)
        bead(mats[metal],p+vec(.42,side,1.07),vec(1.37,1.5,.64),w,honey)
        # The distal jewellery is a part of the outermost wing panel.
        for i in range(6):
            t=.53+i*.036
            q,w=point(t,.77-.085*sin(i*.55))
            bead(mats[metal],q+vec(.26,0,0),vec(.38,.43,.52),w,honey,7,4)


def dress(mats,vesper=False):
    def weights(a,v):
        # Retain the original flutter but remove the severe fold at the knee.
        a1 = min(1.,max(0.,.5+sin(a)*2.3))
        lo = .32*v*v
        hi = .42-.31*v
        # Cross-fade at centre seams with no discontinuity in hinge weights.
        lo *= abs(2*a1-1)
        return {1:1-hi-lo,20:(1-a1)*hi,25:a1*hi,(26 if a1>=.5 else 21):lo}
    def gown(u,v,layer=0):
        a=tau*u
        pleat=cos(16*a+.35*v)
        scallop=cos(8*a)
        if layer==0:
            flare=sin(v*1.41)**1.13
            rx=11.55+17.45*flare
            ry=14.72+18.86*flare
            z=86.85-v*30.6+v**3*(1.64*scallop+1.13*cos(a))
            fold=(1.25*pleat+.62*cos(8*a)+.3*cos(24*a))*v
            c=mix(dye("d97896"),shell,.54+.17*pleat+.14*cos(8*a)+.16*(1-v))
            c=mix(c,rose,.49)
        else:
            rx=24.85+v*(6.45 if layer==1 else 4.42)
            ry=29.4+v*(6.49 if layer==1 else 4.62)
            z=(61.5 if layer==1 else 56.5)-v*9.5+v*(.89*cos(22*a)+.9*cos(a))+.57*scallop
            fold=(.65+v*.81)*cos(22*a)+.65*cos(8*a)
            c=mix(dye("c6678b") if layer==1 else dye("df8da5"),shell,.53+.29*cos(22*a)+.13*v)
        p=vec(-1.42+(rx+fold)*cos(a),(ry+fold)*sin(a),z)
        return p,weights(a,v if layer==0 else .91+.09*v),c
    for layer in (2,1,0):
        mats[silk].patch(176,18 if layer==0 else 8,lambda u,v:gown(u,v,layer),True,True,
                         zone=(2 if layer==0 else 3) if vesper else 0)
        tube(mats[silk],lambda u:gown(u,1,layer)[:2],176,.39,shell,6)
        tube(mats[metal],lambda u:gown(u,.94,layer)[:2],176,.158,honey,5)
    def band(u,v):
        p,w,_=gown(u,v)
        p=p+vec(cos(tau*u),sin(tau*u),0)*.36
        return p,w,mix(berry,ruby,.24+.33*cos(u*tau*16))
    for y,h in ((.89,.042),(.092,.091)):
        mats[silk].patch(176,4,lambda u,v:band(u,y+h*v),True,True)
        for j in (y,y+h):
            tube(mats[metal],lambda u:band(u,j)[:2],176,.18,honey,5)
    for j in range(8):
        a=j/8
        p,w,_=band(a,.82)
        bead(mats[metal],p,vec(.85,.85,1.23),w,honey,8,5)
        bead(mats[glass],p+vec(cos(tau*a),sin(tau*a),0)*.44,vec(.65,.65,.88),w,ruby,8,5)
        def chain(v):
            q,b,_=band(a+v/8,.818+.061*sin(v*pi))
            return q,b
        tube(mats[metal],chain,22,.152,gold,5)
        if vesper:
            def swag(v):
                q,b,_=band(a+v/8,.397+.19*sin(v*pi))
                return q,b
            tube(mats[metal],swag,26,.154,honey,6)
            for x in (.0,.5):
                q,b=swag(x)
                bead(mats[metal],q,vec(.94,.94,1.15),b,gold,8,6)
                bead(mats[glass],q+vec(cos(tau*(a+x/8)),sin(tau*(a+x/8)),0)*.6,
                     vec(.66,.66,.92),b,ruby,8,5)
    # Fold back the lowest flounce. Opaque lining travels with the same skirt weights.
    def lining(u,v):
        p,w,_=gown(u,1,2)
        return mix(p,vec(-1.5+17.4*cos(u*tau),20.3*sin(u*tau),69.7),v),w,dye("974562")
    mats[silk].patch(176,4,lining,True,True)
    bow(mats,vec(-15.5,0,85.4),12.3,1,-1)
    for side in (-1,1):
        def sash(u,v):
            w=27 if side>0 else 28
            x=-16.1-14.9*sin(v*1.26)-1.8*sin(u*pi)
            y=side*(3.3+12*v+4.25*(2*u-1)+1.6*sin(v*6))
            z=85.7-26*v+2.65*abs(2*u-1)*v
            return vec(x,y,z),{1:.71,w:.29},mix(berry,ruby,.52+.21*cos(tau*u))
        mats[silk].patch(8,21,sash)
        for edge in (0,1):
            tube(mats[metal],lambda v:sash(edge,v)[:2],21,.16,gold,5)
    # Small enamel clasp at the front of the waist.
    p,w,_=band(0,.14)
    bead(mats[metal],p+vec(.55,0,0),vec(1.44,2.3,2.65),w,honey)
    bead(mats[glass],p+vec(1.54,0,0),vec(.95,1.51,1.94),w,ruby)


def regalia(mats):
    # A double lapel with actual piping replaces the painted tie card.
    for s in (-1,1):
        def lapel(u,v):
            y=s*(2.8+8.7*u)*(1-.65*v)
            x=6.5+3.6*v-3.7*u*u+sin(pi*u)*.47
            z=123.8-3.3*u-v*(11.7-7.8*u)+v*.24*cos(10*pi*u)
            return vec(x,y,z),3,mix(rose,shell,.54+.35*cos(10*pi*u))
        mats[silk].patch(32,12,lapel)
        tube(mats[metal],lambda u:lapel(u,1)[:2],32,.126,honey)
        tube(mats[silk],lambda v:lapel(0,v)[:2],16,.19,berry)
        def tie(u,v):
            return vec(7.1+4.37*v+.3*sin(u*pi),s*(.72+v*1.31+3.31*u),121.7-12.6*v+.93*v*u),3,mix(berry,ruby,.4+.41*sin(pi*u))
        mats[silk].patch(9,16,tie)
        tube(mats[metal],lambda v:tie(1,v)[:2],16,.121,gold)
        # Pleated sleeve and cuffs use the arm's local rest axis.
        elbow=11 if s==1 else 14
        def puff(u,v):
            a=tau*u
            r=(4.3+1.71*sin(v*pi)+.39*cos(10*a))*(1-.13*v)
            y=s*(12.5+11.8*v)
            return vec(-2.4-v+r*cos(a),y,117.75-3.21*v+r*sin(a)),elbow,mix(dye("ec86a2"),shell,.55+.21*cos(10*a)+.13*cos(v*pi))
        mats[silk].patch(60,14,puff,True,s>0)
        for j in (.73,.88):
            tube(mats[metal],lambda u:puff(u,j)[:2],60,.135,honey,5)
        def cuff(u,v):
            a=tau*u
            r=2.05+v*(.88+.36*cos(9*a))
            return vec(-3.44+r*cos(a),s*(40.82+v*2.7),108.85-v*.89+r*sin(a)),elbow+1,mix(rose,shell,.54+.39*cos(9*a))
        mats[silk].patch(54,5,cuff,True,s>0)
        tube(mats[metal],lambda u:cuff(u,.09)[:2],54,.186,gold,5)
        tube(mats[silk],lambda u:cuff(u,.32)[:2],54,.24,berry,6)
        foot=24 if s>0 else 19
        bow(mats,vec(6.21,s*5.68,8.34),2.62,foot)
        tube(mats[metal],lambda u:(vec(4.85+9.16*cos(tau*u),s*5.78+4.23*sin(tau*u),2.5+.5*cos(u*tau)),foot),48,.15,gold,6)
        # Detail locks use the original head bone and curl inwards past the ear.
        for j in range(3):
            def lock(u,v):
                a=tau*u
                k=(sin(v*pi)*.65+.57)*(1-v**3)+.035
                y=s*(8.3+2.69*j+2.48*sin(v*2.76)+.61*cos(a)*k)
                x=6.8-j*3.11+sin(v*4.3+j*.44)*1.3+k*1.72*sin(a)
                z=141.6-v*(16.9+1.53*j)
                return vec(x,y,z),4,mix(dye("706da1"),dye("cddaff"),.55+.2*sin(a)+.21*cos(v*8.1+.5))
            mats[silk].patch(9,19,lock,True,s==1)
    bow(mats,vec(7.93,0,120.7),4.33,3)
    for i in range(4):
        bead(mats[metal],vec(7.19-.16*i,0,107.2-i*3.5),vec(.55,.6,.64),2,honey,9,6)


def tailor(vesper=False):
    mats = [Surface(),Surface(),Surface()]
    bonnet(mats,vesper)
    wings(mats,vesper)
    dress(mats,vesper)
    regalia(mats)
    if vesper: return [(*m.finish(),np.asarray(m.inlay)) for m in mats]
    return [m.finish() for m in mats]


def keep_original(indices, groups):
    # Only remove the replaced panels. Face, hair, upper garment, hands,
    # legs, shoes and all original animation tracks remain the local master.
    def replaced(i):
        return (38<=i<=55 or 323<=i<=326 or 365<=i<=370 or 439<=i<=555 or 755<=i<=784
                or bool(set(groups[i]) & {20,21,25,26,27,28}))
    return np.asarray([f for f in indices.reshape(-1,3) if not all(replaced(i) for i in f)]).reshape(-1)
