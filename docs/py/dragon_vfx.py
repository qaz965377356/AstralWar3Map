"""H005/H006 local +X. Cross sections are in map units, time in milliseconds."""
from math import sin, cos, pi, tau
from pathlib import Path

import numpy as np
from PIL import Image

from mdx800_codec import compile_model
from war3_art_lib import encode_blp1_paletted

DEST = Path(__file__).resolve().parents[2] / "map/resource/founders/vfx"
COAL = (.105,.023,.054)
RUBY = (.84,.042,.008)
FLAME = (1,.24,.018)
GOLD = (1,.70,.13)
HOT = (1,.92,.58)


def textures(folder):
    v,u = np.mgrid[0:1:128j,0:1:256j]
    # Periodic along both axes, so the seam round each jet closes as it rolls.
    a = tau*u
    b = tau*v+.53*np.sin(2*a)+.16*np.cos(5*a)
    f = .5+.22*np.sin(3*b+a)+.13*np.sin(7*b-2*a)+.10*np.sin(13*b+4*a)+.05*np.sin(21*b)
    masks = {"Magma": .055+.945*np.clip(1.48*f-.24,0,1), "Flare": np.exp(-6*((u-.5)**2+(v-.5)**2)*4)}
    for name,alpha in masks.items():
        tex = Image.new("RGBA",(256,128),"white")
        tex.putalpha(Image.fromarray((255*alpha).astype("uint8")))
        (folder/(name+".blp")).write_bytes(encode_blp1_paletted(tex))


def skin(count, steps, sides, fn):
    """Grid of closed rings, split only at the UV seam. fn(i,t,cos,sin) -> xyz."""
    verts, faces, uv = [], [], []
    for i in range(count):
        for j in range(steps+1):
            t=j/steps
            for k in range(sides+1):
                a=tau*k/sides
                n=len(verts)
                verts.append(fn(i,t,cos(a),sin(a)))
                if j and k:
                    faces.append((n-sides-2,n-sides-1,n,n-1))
                    uv.append([((j-1)/steps,(k-1)/sides),((j-1)/steps,k/sides),
                               (t,k/sides),(t,(k-1)/sides)])
    return verts,faces,uv


def polar(a,r,w,z):
    return r*cos(a)-w*sin(a), r*sin(a)+w*cos(a),z


def taper(t):
    return max(.003,sin(pi*t))**.68


def scale(*rows):
    return [(t,r,r,z) for t,r,z in rows]


class Effect:
    def __init__(self,name,end,bound):
        self.end=end
        self.data=dict(name=name,bounds_radius=bound,preview_ortho=bound,
            sequences=[("Birth",0,end,True),("Death",end+10,end+110,True)],
            textures=[r"founders\vfx\Magma.blp",r"founders\vfx\Flare.blp"],
            tex_anims=[[(0,0,0,0),(end,-end/270,0,0)]],
            materials=[dict(tex_id=0,filter_mode=m,two_sided=True,unshaded=True,
                            no_depth_set=True,tex_anim_id=0 if j else None)
                       for j,m in enumerate(("Blend","AddAlpha"))],
            bones=[dict(name="Root",pivot=(0,0,0))],geosets=[],geoset_anims=[],emitters=[])

    def joint(self,name,**keys):
        bones=self.data["bones"]
        bones.append(dict(name=name,parent=0,pivot=(0,0,0),**keys))
        return len(bones)-1

    def layer(self,bone,mesh,color,power,start=0,stop=None,shade=False):
        end=stop or self.end
        keys=[(0,0),(start,0)] if start else []
        if not start:
            keys.append((0,.62*power))
        keys += [(start+30,power),(start+100,.94*power),
                 (int(start+.64*(end-start)),.53*power),(end,0),
                 (self.end+10,0),(self.end+110,0)]
        g=self.data["geosets"]
        self.data["geoset_anims"].append(dict(geoset_id=len(g),color=color,alpha=keys))
        g.append(dict(geo=mesh,material_id=0 if shade else 1,bone_id=bone))

    def fire(self,bone,n,steps,fn,start=0,stop=None,power=1,colors=(FLAME,HOT)):
        # Full shells, then saturated flame, then a hot filament along the ridge.
        for size,shade,color,alpha in [(1.10,True,COAL,.85),(2.05,False,RUBY,.105),
                                      (.94,False,colors[0],.62),(.32,False,colors[1],.80)]:
            mesh=skin(n,steps if size<1 or steps>=16 else max(6,steps-3),6 if size>1 else 5,lambda i,t,c,s:fn(i,t,c*size,s*size))
            self.layer(bone,mesh,color,alpha*power,start,stop,shade)

    def sparks(self,at,count,speed,area,z=24,x=0):
        life=min(.39,(self.end-at-12)/1000)
        self.data["emitters"].append(dict(name="Cinders"+str(at),parent=0,pivot=(x,0,z),
            tex_id=1,l=area,w=area,speed=speed,variation=.47,lat=73,grav=560,life=life,
            rate=[(0,0),(at-1,0),(at,count),(at+1,0),(self.end,0),(self.end+10,0)],
            squirt=True,c1=HOT,c2=FLAME,c3=RUBY,alpha=(255,234,0),scale=(12,8,0)))

    def save(self,folder):
        (folder/(self.data["name"]+".mdx")).write_bytes(compile_model(self.data)[1])


def breath(folder):
    e=Effect("Breath",610,880)
    # Keep the muzzle fixed through expansion. The two banks bound the real 55 -> 335 fan.
    jaw=e.joint("Exhale",scl=[(0,.24,.32,1),(95,1,1,1),(315,1,1,1),(548,1,.93,.7)],
                trn=[(0,50.54,0,0),(95,0,0,0),(548,0,0,25)])
    # The head recoils after the native contact. Bridge the short gap into the jet.
    def ignition(i,t,c,s):
        w = taper(t)*(9+12*t)
        return 46+83*t, w*c, 76+10*t+w*s
    e.fire(e.joint("Throat"),1,9,ignition,stop=476,power=.69)
    def jet(i,t,c,s):
        k=i-2
        f=taper(t)
        width=(17+62*t)*f*(1+.18*sin(17*t+3*i))
        return (66.5+(681-abs(k)*23)*t,
                k*123*t+f*24*sin(11*t+i*2)+width*c,
                84.3-28*t+f*(20*sin(12*t+i*4)+width*.88*s+22))
    e.fire(jaw,5,24,jet,stop=548,power=.70)
    def bank(i,t,c,s):
        w = min(1, t*12, (1-t)*12)
        return 750*t,(1-2*i)*(55+280*t-(12-11*c)*w),14+7*s*w+7*sin(t*pi)
    e.layer(0,skin(2,28,6,bank),COAL,.62,shade=True)
    e.layer(0,skin(2,28,6,bank),FLAME,.48)
    billow=e.joint("Updraft",trn=[(90,0,0,0),(595,20,0,76)])
    def tongues(i,t,c,s):
        w=24*taper(t)
        return (390+42*(i%4)+169*t+w*c, (i-4)*51+24*sin(5*t+i)+w*s,
                34+(103+48*cos(2*i))*t+22*sin(pi*t))
    e.fire(billow,9,9,tongues,90,595,.75,(RUBY,GOLD))
    e.sparks(105,34,355,210,60,499)
    e.save(folder)


def seal(folder):
    e=Effect("EmberSeal",560,211)
    # Low charred scale imprint with a broken raised rim. Never grow past radius 185.
    b=e.joint("Footprint",scl=scale((0,.88,.48),(70,1,1),(560,1,.48)))
    def pad(i,t,c,s):
        a=t*tau
        return polar(a,158+21*c+4*cos(13*a),0,13+8*s+3*cos(11*a))
    e.layer(b,skin(1,64,10,pad),COAL,.55,shade=True)
    def rim(i,t,c,s):
        a=(i+.96*t)*tau/8
        r=157+13*t+6*cos(t*pi)
        return polar(a,r+9*c*taper(t),0,18+8*s*taper(t)+14*t**4)
    e.fire(b,8,12,rim,power=.69,colors=(RUBY,GOLD))
    e.sparks(46,16,172,210)
    e.save(folder)


def melee(folder):
    e=Effect("DragonTalon",510,348)
    b=e.joint("Cleave",rot=[(0,0,0,-48),(110,0,0,13),(510,0,0,57)],
              scl=scale((0,.61,.76),(110,1,1),(510,1.10,.68)))
    def cut(i,t,c,s):
        a=-2+3.95*t-.23*i
        w=(32-8*i)*taper(t)
        return polar(a,204-43*i+w*c,0,90+68*sin(a)+i*17+w*s)
    e.fire(b,3,36,cut)
    e.sparks(48,28,345,140)
    e.save(folder)

    e=Effect("Spines",510,320)
    b=e.joint("Impale",scl=scale((0,.46,.27),(92,1,1),(242,1,.76),(510,.94,.08)))
    def spine(i,t,c,s):
        w=(26-15*t)*taper(t)
        return polar(i*tau/9,42+(200+25*sin(4*i))*t+w*c,40*t*t+w*s,15+(136+66*cos(i*4))*t*t+w*c)
    e.fire(b,9,10,spine)
    e.sparks(66,31,420,188)
    e.save(folder)


def meteor(folder):
    e=Effect("Molten",510,486)
    b=e.joint("Meteor",trn=[(0,118,0,242),(80,63,0,146),(148,0,0,37),(201,0,0,5)])
    def rock(i,t,c,s):
        w=42*taper(t)*(1+.19*sin(t*19+c*5))
        return w*c,w*s,85*(t-.5)
    e.layer(b,skin(1,10,10,rock),COAL,1,stop=202,shade=True)
    def wake(i,t,c,s):
        a=tau*i/5+2*t
        w=(22-8*t)*taper(t)
        r=38*(1-t)+12
        return 108*t+r*cos(a)+w*c,r*sin(a)+w*s,-35+(211+38*sin(i*4))*t
    e.fire(b,5,13,wake,stop=204)
    b=e.joint("Ejecta",scl=scale((138,.18,.36),(236,.87,1),(510,1.09,.15)))
    def splash(i,t,c,s):
        w=(20-10*t)*taper(t)
        return polar(tau*i/7+.14*cos(i*4),10+(88+17*sin(i*7))*t,16*t+w*c,
                     14+sin(2.65*t)*(62+40*cos(i*4))+w*s)
    e.fire(b,7,10,splash,138)
    def debris(i,t,c,s):
        w=13*taper(t)
        return polar(tau*(i+.33)/7,38+45*t+w*c, w*s, 10+(48+33*cos(i*4))*t)
    e.layer(b,skin(7,5,5,debris),COAL,.93,138,shade=True)
    e.sparks(148,20,352,46)
    e.save(folder)

    e=Effect("Caldera",510,460)
    b=e.joint("Rupture",scl=scale((0,.43,.18),(92,.88,.86),(201,1,1),(510,1.07,.18)))
    def column(i,t,c,s):
        a=tau*i/11+.45*t
        w=54*taper(t)*(1-.48*t)
        return polar(a,124+151*t+w*c,24*sin(7*t+i)+w*s,9+(219+101*sin(i*4))*t)
    e.fire(b,11,16,column,colors=(RUBY,GOLD))
    def shard(i,t,c,s):
        w=31*taper(t)
        return polar(tau*(i+.5)/11,176+122*t+w*c,w*s,12+(83+51*sin(i*7))*t)
    e.layer(b,skin(11,5,5,shard),COAL,1,shade=True)
    e.sparks(79,56,603,340)
    e.save(folder)

def guard(folder):
    e=Effect("Scales",740,188)
    b=e.joint("Carapace",rot=[(0,0,0,-21),(740,0,0,51)],
              scl=scale((0,.68,.22),(133,1,1),(501,1,1),(740,.64,.42)))
    def facet(t):
        return min(t*2.8,1,(1-t)*4)
    def plate(i,t,c,s):
        a=i*tau/8
        span=34*facet(t)
        return polar(a,66+26*sin(pi*t)+8*c,span*s,9+111*t)
    e.layer(b,skin(8,9,8,plate),COAL,.83,shade=True)
    e.layer(b,skin(8,9,8,plate),RUBY,.44)
    def seam(i,t,c,s):
        a=(i//2)*tau/8
        return polar(a,68+26*sin(pi*t)+6*c,(1-2*(i%2))*34*facet(t)+6*s,9+111*t)
    e.fire(b,16,9,seam,power=.56,colors=(FLAME,GOLD))
    e.sparks(99,16,259,120)
    e.save(folder)

    e=Effect("Unfurl",760,385)
    b=e.joint("Pinions",scl=scale((0,.18,.19),(156,1,1),(386,1.06,1),(760,.87,.67)),
              trn=[(0,0,0,0),(360,0,0,0),(760,0,0,83)])
    def wing(i,t,c,s):
        j=i//2
        w=(25-2*j)*taper(t)
        return (-43*t-38*j*t+w*c, (1-i%2*2)*(21+(239-26*j)*t),
                49+101*t-j*23*t+82*taper(t)+w*s)
    e.fire(b,10,21,wing,colors=(RUBY,GOLD))
    e.sparks(91,44,530,147)
    e.save(folder)

    e=Effect("Kindle",265,85)
    b=e.joint("Ignition",scl=scale((0,.38,.32),(72,1,1),(265,.14,.12)))
    e.fire(b,5,8,lambda i,t,c,s:polar(i*tau/5,53*t,10*taper(t)*c,31*t+10*taper(t)*s))
    e.sparks(18,11,178,22)
    e.save(folder)

    e=Effect("Recharge",470,160)
    b=e.joint("Intake",scl=scale((0,1,1),(470,.14,.56)),trn=[(0,0,0,0),(470,0,0,70)])
    e.fire(b,4,26,lambda i,t,c,s:polar(i*tau/4+t*2,117-80*t+11*taper(t)*c,0,
                                     11+58*t+11*taper(t)*s),colors=((.05,.35,1),(.56,.99,1)))
    e.sparks(71,11,188,77)
    e.save(folder)


def build(folder=DEST):
    folder.mkdir(parents=True,exist_ok=True)
    for fn in (textures,breath,seal,melee,meteor,guard):
        fn(folder)


if __name__ == "__main__":
    build()
