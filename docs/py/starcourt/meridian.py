"""H009, ground and beam. Animation starts at 0, stands at 200..1800.
The forward axis in all hit frames points away from the caster.
"""
from math import sin, cos, pi, tau, sqrt
from .stellar import tint, INK, GOLD, VIOLET, IRIS, SEA, MOON, SNOW

GILT = (1,.66,.25)
MINT = (.47,.95,1)
AZURE = (.035,.51,1.)
AMETHYST = (.61,.24,.97)
PEARL = (1,.97,.93)
ULTRA = (.019,.007,.075)


def add(a,b):
    return tuple(x+y for x,y in zip(a,b))


def mul(a,n):
    return tuple(n*x for x in a)


def unit(a):
    return mul(a,1/max(.000001,sqrt(sum(x*x for x in a))))


def cross(a,b):
    x,y,z=a
    u,v,w=b
    return y*w-z*v,z*u-x*w,x*v-y*u


def vec(a,r,z=0):
    return r*cos(a),r*sin(a),z


def side(a,r,x=0):
    return x,r*cos(a),r*sin(a)


def cycle(f,n=20):
    return [(0,*f(0)),(190,*f(0))]+[(200+round(1600*j/n),*f(j/n)) for j in range(n+1)]


class Glass:
    def __init__(self):
        self.p,self.f,self.uv,self.ids=[],[],[],[]

    def face(self,b,pts,c,v):
        k=len(self.p)
        self.p.extend(pts)
        self.f.append(tuple(range(k,k+len(pts))))
        self.uv.append([(.033+.93*max(0,min(1,l)),(c+.5)/16) for l in v])
        self.ids.extend([b]*len(pts))

    def gem(self,b,p,x,y,z,colors):
        q=[add(p,x),add(p,y),add(p,mul(x,-1)),add(p,mul(y,-1))]
        for j in range(4):
            i=(j+1)%4
            self.face(b,[q[j],q[i],add(p,z)],colors[j%len(colors)],[.27,.79,1.])
            self.face(b,[q[i],q[j],add(p,mul(z,-1))],colors[i%len(colors)],[.53,.84,.16])

    def foil(self,b,path,wide,axis,colors,n=12,depth=.36):
        last=None
        for j in range(n+1):
            u=j/n
            a=path(max(0,u-.002))
            z=path(min(1,u+.002))
            d=unit(add(z,mul(a,-1)))
            tangent=unit(cross(d,axis))
            normal=cross(tangent,d)
            p=path(u)
            w=max(.02,wide(u))
            q=[add(add(p,mul(tangent,w*x)),mul(normal,w*depth*y)) for x,y in
               ((-1.,0),(-.78,.41),(-.16,1),(.78,.51),(1.,0),(.05,-.87))]
            if last:
                for k,l in enumerate((.98,.45,.85,.67,.32,.5)):
                    i=(k+1)%6
                    v=l+.11*sin(u*8.7)
                    self.face(b,[last[k],last[i],q[i],q[k]],colors[k%len(colors)],[v*.92,v*.55,v*.7,v])
            last=q

    def lay(self,m,alpha,cut=True):
        m.layer((self.p,self.f,self.uv),(1,1,1),alpha,dark=True,texture=tint(m),solid=cut)
        g=m.data['geosets'][-1]
        order=list(dict.fromkeys(self.ids))
        g.update(matrix_groups=[[b] for b in order],vert_groups=[order.index(b) for b in self.ids])


def beam(api):
    """Pressure lance. One authored sweep at 4.5 s, retimed by Lua at other ranks.
    The axis is the damage segment. The visual timer only scales the YZ section.
    All incoming highlights, expanding shock fronts and turbulence move along +X.
    """
    m=api.Crown("AstralBeamRay",948,4550)
    m.data['tex_anims']=[[(0,0,0,0),(1175,-7,0,0),(2390,-18,0,0),
                          (3500,-32,0,0),(4500,-51,0,0),(4550,-52,0,0)]]
    levels=[(0,.21),(154,.03),(686,.12),(1210,.23),(2140,.47),
            (2745,.62),(3340,.83),(3750,.94),(4060,1.),(4515,1.)]

    def charge(lo,hi):
        return [(t,lo+(hi-lo)*x) for t,x in levels]

    def curve(w,n=3,offset=0,sweep=0,phase=0,uv="soft",noise=0):
        # No more twisted ribbons. Taper over the first 10% of the cannon,
        # then carry broad parallel planes all the way through contact.
        def pos(i,t,k):
            a=phase+(tau if offset else pi)*i/n
            amp=(.25+.68*min(1,t/.125)+(.08+sweep)*t)*(.66+.34*min(1,(1-t)/.12))
            jag=noise*(.5+.5*sin(76*t+2.38*i)*sin(t*41+i*.42))
            d=amp*(offset+k*w+jag)
            return side(a,d,t*760)
        return api.strips(n,48 if noise else 12,pos,uv)

    # The body is drawn in pigment first. Superposed additive tubes turn
    # the white center into a blur and erase all motion against a pale wall.
    # A cutout core, broad flat-color wedges and changing slashes of negative
    # space survive even when the glow pass is disabled.
    def wedge(i,u):
        return .064+.934*min(1.,u*9.2,.13+(1-u)*10.9)*(.88+.16*u+.074*sin(8*u+i*.9))
    def stipple(i,k):
        return .5+.5*sin(i*3.774+k*17.19)*cos(k*35.299-i*1.331)
    def inked(glass,alpha):
        glass.lay(m,alpha)
        material=m.data["materials"][m.data["geosets"][-1]["material_id"]]
        material.update(filter_mode="Transparent",no_depth_set=False,priority_plane=0)

    body=Glass()
    # Airfoil cross sections alternate tilted planes. The pale middle stays
    # connected for the entire 760 units. Blue shelves break in and out.
    for j in range(4):
        a=pi*j/4+.17
        for sign in (-1,1):
            v=a if sign>0 else a+pi
            domain=[0,.051,.089,.15,.29,.47,.58,.77,.84,.91,.963,1]
            def profile(k):
                u=domain[k]
                w=wedge(j,u)
                x=760*u
                return [side(v,r*w,x) for r in (0,7+3*stipple(j,k),15+5*stipple(j+1,k),23+7*stipple(j+2,k),33+7*stipple(j,k))]
            for k in range(1,len(domain)):
                p=profile(k-1)
                z=profile(k)
                for h,(c,l) in enumerate(((SNOW,.99),(MOON,.81),(MOON,.55),(SEA,.47))):
                    # Slivers cut sharply into the outline. Only a fraction
                    # of the axis ever has the same outer silhouette.
                    if h>=2 and (3*k+j+sign+h)%6 in ((0,1,2,3) if h==3 else (0,1)):
                        continue
                    body.face(0,[p[h],p[h+1],z[h+1],z[h]],c,
                              [min(1,l+.03),l,l,min(1,l+.03)])
    inked(body,[(0,1),(4532,1)])
    # Faint spill behind the keyline. No overlaid fog on the center.
    m.layer(curve(72,3),(.005,.018,.105),charge(.52,.78),dark=True)
    m.layer(curve(64,3),(.012,.27,.82),charge(.092,.18))
    m.layer(curve(19,2),(.53,.91,1.),[(0,.93),(73,.85),(151,0),(190,0)])
    m.layer(curve(44,3),MINT,[(0,.34),(49,.21),(164,0)])
    m.layer(curve(4,5,26,.02,.04,'flow',2),MINT,charge(.17,.55),flow=True)
    m.layer(curve(4,4,39,.04,.37,'flow',3),(.26,.26,.93),charge(.086,.33),flow=True)

    # A turbulent line of ignition left visible between the outer shards.
    # The angular cut varies in width. Keep only this thin sliver depth-independent.
    def needle(i,u,k):
        a=pi*i/3+.26
        width=8.0+2.2*sin(48*u+i*1.31)+2.3*sin(26*u+i*.77)+1.1*cos(129*u)
        w=width*min(1.,u*12+.13,(1-u)*8+.6)
        return side(a,k*w,760*u)
    m.layer(api.strips(3,62,needle,'solid'),(.76,.98,1.),charge(.86,.97))
    core=m.data['geosets'][-1]
    old=m.data['materials'][core['material_id']]
    core['material_id']=len(m.data['materials'])
    m.data['materials'].append(dict(old,no_depth_test=True,priority_plane=2))
    # A discontinuous edge discharge, exposed only over the wider reaches.
    def arcjet(i,u,k):
        f=stipple(i,6)
        a=i*2.4
        x=7+f*338+u*(239+104*stipple(i,4))
        return side(a,20+15*stipple(i,1)+k*4*sin(pi*u)+5*sin(2.8*u+i),x)
    m.layer(api.strips(12,17,arcjet,'flow'),(.075,.81,1.),charge(.14,.65),flow=True)

    # Needles and shattered axial facets travel downstream as isolated
    # chunks. Every edge is an authored point rather than a soft pen stamp.
    blots,glints=Glass(),Glass()
    for family in range(9):
        freq=502-23*family
        times=[(0,0,0,0)]
        fadein=[(0,.01,.01,.01)]
        start=13+31*family
        while start<4430:
            period=round(freq*(1-.44*start/4500))
            for h,d,b in ((0,0,.02),(.09,52,.79),(.23,127,1.),(.64,346,1.),(.87,502,.86),(.98,546,.02)):
                t=start+round(h*period)
                if t>4533:
                    break
                times.append((t,d,0,0))
                fadein.append((t,b,b,b))
            start+=period
        b=m.bone('Brush%d'%family,trn=times,scl=fadein)
        for j in range(4):
            a=2.4*family+1.6*j+.09*sin(family*2.97)
            material,lit=[(INK,.39),(MOON,.94),(SEA,.75),(SNOW,.97),(MOON,.68),(GOLD,.93)][(family*3+j)%6]
            radius=24+19*stipple(j,family)
            n=family*4+j
            width=1.3+5.7*stipple(n,j)
            z=102+90*stipple(3*n,family)
            def pos(u,r,h=0):
                return add(side(a,radius+r,5+z*u),side(a+pi/2,h))
            target=blots if j in (0,2) else glints
            target.face(b,[pos(0,-7),pos(.46,width+1,1),pos(.37,width*.26,1),
                           pos(.97,4,2)],material,[lit*.82,lit,lit,lit])
            target.face(b,[pos(.21,-1),pos(.83,width,2),pos(1,0),
                           pos(.62,-width*.29)],material,[lit,lit,.98,lit])
            if family%2==0:
                blots.face(b,[pos(.22,2),pos(.61,9),pos(.43,4)],INK,[.53,.21,.25])
    inked(blots,[(0,1),(4533,1)])
    inked(glints,[(0,1),(4533,1)])
    # Forked, narrow islands of contrasting pigment. The thin return stroke
    # flicks out from the main cut, like a sketch made with the tip of a nib.
    for j in range(4):
        flash=Glass()
        b=m.bone("Fringe%d"%j,rot=[(0,0,0,0),(1200,16,0,0),(2800,54,0,0),(4450,94,0,0)])
        for k in range(5):
            a=1.275*k+.34*j+.1
            pts=[(.024,17),(.17,38),(.25,33),(.372,50),(.334,41),(.48,49),(.72,42),(.675,51),(.86,32),(.961,23)]
            prev=None
            for q,(u,h) in enumerate(pts):
                v=side(a,h*(.79+.32*stipple(k*j+j,q)),u*760)
                w=side(a,h*(.79+.32*stipple(k*j+j,q))+1.4+3.5*sin(u*pi),u*760)
                if prev:
                    flash.face(b,[prev[0],prev[1],w,v],MOON if k%2 else IRIS,[.64,.88,.99,.62])
                prev=(v,w)
        alpha=[(0,0)]
        t=32+57*j
        while t<4400:
            alpha.extend([(t,0),(t+14,.43),(t+52,.71),(t+114,0)])
            t+=round(382-112*t/4500)
        flash.lay(m,alpha,False)

    # Expanding conical barrel ribs at the caster. Local chrome has real depth.
    gun=Glass()
    for i in range(6):
        a=tau*i/6+.13
        rot=[(0,0,0,0),(559,19,0,0),(1368,42,0,0),(2836,80,0,0),(4201,121,0,0),(4510,128,0,0)]
        b=m.bone('Breech%d'%i,rot=rot)
        def edge(u):
            return side(a+.13*u,25+22*sin(2.46*u),9+106*u)
        gun.foil(b,edge,lambda u:11*sin(pi*u)**.6,side(a+.33,1),
                 (GOLD,INK,SEA,MOON,INK,IRIS),9,.41)
        gun.gem(b,side(a+.08,42,42),(23,0,0),side(a+pi/2,7),side(a,8),(GOLD,SNOW,SEA,INK))
    gun.lay(m,[(0,.6),(147,.96),(3898,.86),(4511,.65)],False)

    # Perspective breakers: rim-scissors drive straight down the muzzle.
    # The visible facet advances in x. Reset only when fully contracted.
    hits=(8,620,1190,1700,2160,2580,2960,3300,3600,3862,4090,4302)
    shell=Glass()
    for j in range(3):
        travel,grow,alpha=[(0,0,0,0)],[(0,.01,.01,.01)],[(0,0)]
        for ordinal,t in enumerate(hits):
            if ordinal%3 != j:
                continue
            span=round(350-15*ordinal)
            for q,f,s in ((0,0,0),(.16,.038,.73),(.35,.22,1.),(.67,.78,.89),
                          (.9,.94,.64),(.99,1.,0),(1,0,0)):
                t1=t+round(span*q)
                z=max(.005,s)
                travel.append((t1,611*f,0,0))
                grow.append((t1,z,z*(.69+.043*ordinal),z*(.69+.043*ordinal)))
                alpha.append((t1,s))
        wave=m.bone('Mach%d'%j,trn=travel,scl=grow)
        for i in range(4):
            a=pi/2*i+.45*j
            def arc(u):
                return side(a+1.36*u,67+4*sin(pi*u),111+10*sin(pi*u))
            shell.foil(wave,arc,lambda u:8*sin(pi*u),(-1,0,0),
                       (SNOW,MOON,IRIS,SEA,INK,GOLD),12,.63)
        def expansion(i,u,k):
            return side(i*pi*.5+1.43*u+.45*j,66+14*k*sin(pi*u),106+16*sin(pi*u)+20*k)
        m.layer(api.strips(4,12,expansion),PEARL if j%2 else MINT,alpha,wave)
        m.layer(api.strips(6,13,lambda i,u,k:side(i*tau/6+.4*j,79-u*32+k*7*sin(pi*u),7+131*u)),
                GILT if j%2 else MINT,alpha,wave)
    shell.lay(m,charge(.56,.93),False)
    # A separate pressure front bursts out of the muzzle at each stage.
    # It opens perpendicular to the barrel. Fragments carry local velocity
    # away from the axis and vanish before the next wave.
    for i,(at,hue,w) in enumerate(((319,AZURE,1.),(1312,AMETHYST,.98),
                                  (2238,AZURE,1.1),(3062,MINT,1.13),
                                  (3670,GILT,1.03),(4133,PEARL,.93))):
        front=m.bone("Impulse%d"%i,
            scl=[(0,.01,.01,.01),(at,.07,.11,.11),(at+66,.93,.86,.86),
                 (at+142,1.,1.15*w,1.15*w),(at+309,.86,1.37*w,1.37*w)],
            trn=[(0,0,0,0),(at,0,0,0),(at+85,27,0,0),(at+312,104,0,0)])
        def collar(j,u,k):
            a=j*tau/6+.45*i+.89*u
            return side(a,66+6*sin(pi*u)+k*7*sin(pi*u),74+24*k+7*sin(pi*2*u))
        def cones(j,u,k):
            a=j*tau/9+1.07*i
            return side(a,41+u*(28+13*sin(4.44*j))+11*k*sin(pi*u),
                        88+u*(154+95*cos(j*2.2)))
        m.layer(api.strips(6,10,collar),hue,
            [(0,0),(at,0),(at+29,1),(at+109,.94),(at+288,0)],front)
        m.layer(api.strips(9,9,cones,"flow"),MINT if i<4 else GILT,
            [(0,0),(at,0),(at+28,1),(at+136,.81),(at+293,0)],front,flow=True)
    # Needle-thin ion channels have independent speeds around the beam.
    # Their transverse width is only 1-3 units. Let the dark ink show through.
    for j in range(4):
        spin = m.bone("CoronaThread%d"%j,rot=[
            (t, (1 if j%2 else -1)*(.046+.013*j)*(t+t*t/5220),0,0)
            for t in range(0,4551,130)])
        def jet(k,u,s):
            a = j*1.5+k*2.43
            x0 = 18+118*stipple(k,j)
            x = x0+u*(625+96*stipple(j,k+4)-x0)
            w = sin(pi*u)**.56
            r = (26+29*stipple(k+3,j)+5*sin(u*22+k+j))*w+7
            r += (3*sin(31*u+3*k)*cos(17*u+j)+1.72*sin(u*84+7.73*j))*w
            a += .09*sin(7*u+k)+.37*u+.071*cos(31*u+j)
            return add(side(a,r,x),side(a+1.08,s*w*(1.7+.88*sin(u*9+k))))
        m.layer(loft(4,66,jet),[MINT,(.45,.42,.99),GILT,(.46,.91,1.)][j],
                charge(.042+.044*j,.55 if j!=2 else .41),spin,texture=texture(m,"Nib"))
    # The dark-edged fins widen into a lance from the second half onwards.
    planes=Glass()
    for j in range(7):
        a=tau*j/7+.22
        axis=side(a,1.)
        b=m.bone("Plume%d"%j,rot=[(0,0,0,0),(1920,13,0,0),(3600,41,0,0),(4520,68,0,0)])
        planes.foil(b,lambda u:side(a+.07*u,15+43*u-19*u*u,15+u*(161+105*(.5+.5*sin(j*4.63)))),
                    lambda u:11*sin(pi*u)**.8,axis,(GOLD,INK,SEA,MOON,INK,SEA),9,.65)
    planes.lay(m,[(0,0),(985,0),(1570,.91),(2810,.95),(4281,.96),(4510,.86)],False)
    _corona(m,api)
    return m.spec(3500)


def _corona(m,api):
    """The narrow shaft stays on the damage axis. Staggered split nibs open
    outside it, drive forward, then fold into the next wedge before resetting.
    X remains in [0, 760], including each bone's translation.
    """
    # Two oppositely banked keels: an indigo underside, amber cutting edge
    # and a much thinner reflected edge. The tail splits before the tip.
    for j in range(2):
        sign=2*j-1
        start=880+267*j
        angle=.25+j*pi
        b=m.bone("CrownRail%d"%j,
            rot=[(0,-27*sign,0,0),(1350,-11*sign,0,0),(2850,14*sign,0,0),
                 (3710,36*sign,0,0),(4230,-6*sign,0,0),(4530,-24*sign,0,0)],
            scl=[(0,1,.47,.47),(start,1,.46,.46),(start+259,1,.83,.83),
                 (2300,1,.76,.76),(3330,1,1,1),(3930,1,1.16,1.16),
                 (4290,1,1.07,1.07),(4514,1,.84,.84)])
        backing=Glass()
        def rail(u,offset=0.):
            # Wide shoulder near the hilt. One slight bend, no cylindrical shell.
            a=angle+.16*sin(3.6*u+.4*j)+.12*u
            r=34+23*(1-abs(2*u-1))+12*sin(2*pi*u+.3*j)+offset
            return side(a,r,11+723*u)
        for k in range(2):
            def contour(u):
                return rail((.39+.07*k)*u+(.06 if not k else .48)+.034*j,12*k-4)
            backing.foil(b,contour,lambda u:(7.8-3.4*k)*sin(pi*u)**.68*(1-.55*u),
                         side(angle+.89,1),(INK,SEA,INK,IRIS,INK,INK),21,.69)
        backing.lay(m,[(0,0),(start-108,0),(start+110,.67),(2390,.71),(3490,.95),(4525,.97)],False)
        def line(i,u,k):
            s=(.035+.44*u if i==0 else .43+.48*u)+.036*j
            r=(-2 if not i else 10)+k*(2.45 if i else 4.1)*sin(pi*u)**.63
            return rail(s,r)
        m.layer(api.strips(2,29,line,'solid'),(1.,.78,.34),
                [(0,0),(start,0),(start+185,.59),(2700,.69),(3350,.97),(4220,1),(4535,.9)],b)
    # A pulse reads as a single oblique traveling front. Two swept blades
    # share its leading point. The second, smaller notch trails by 30 ms.
    for i,t in enumerate((0,966,1840,2560,3200,3720,4150)):
        d=(432,386,353,324,296,271,257)[i]
        amp=.77+.064*i
        kf=[(0.,0.,.32),(.09,.021,.92),(.20,.10,1.04),(.47,.49,.93),
            (.74,.84,.70),(.94,1,.18),(1,1,.01)]
        ticks=[(t+round(d*f),dx,amp*h)for f,dx,h in kf]
        b=m.bone('Sunstroke%d'%i,trn=[(p,480*dx,0,0)for p,dx,_ in ticks],
                 scl=[(p,1,h,h)for p,_,h in ticks],
                 rot=[(t,-22+21*i,0,0),(t+d,17+21*i,0,0)])
        def fork(j,u,k):
            ph=j*pi+.1+u*.48
            curve=11+112*(1-u)**1.8+18*sin(pi*u)
            return side(ph,curve+k*(.3+13*sin(pi*u)**.63),14+241*u)
        def counter(j,u,k):
            ph=j*pi+.1+u*.55+.068
            return side(ph,28+105*(1-u)**2+k*2.55*sin(pi*u)**.37,16+157*u)
        on=([(0,0),(t,0)]if t else [(0,.9)])+[(t+23,1),(t+round(d*.53),.91),(t+round(d*.86),.74),(t+d,0)]
        m.layer(api.strips(2,20,fork,'solid'),(1,.78,.27)if i>=2 else MINT,on,b)
        m.layer(api.strips(2,17,counter,'solid'),PEARL,on,b)



def texture(m, name):
    key = r"common\textures\Brush" + name + ".blp"
    m.data["textures"]=list(m.data["textures"])
    if key not in m.data["textures"]:
        m.data["textures"].append(key)
    return m.data["textures"].index(key)


def stream(m,name,brush,position,rate,life,width,speed,gravity,sizes,colors,alpha,
           *,spread=83,mode="Additive",cells=4):
    # Non-squirt emission gives the impact plume temporal thickness. It stops
    # on Death or when the owning handle is aborted.
    m.data['emitters'].append(dict(
        name=name,parent=0,pivot=position,tex_id=texture(m,brush),squirt=False,filter_mode=mode,
        speed=speed,variation=.42,lat=spread,grav=gravity,life=life,rows=cells,cols=cells,
        w=width,l=width,rate=[(0,rate*1.6),(133,rate*1.1),(190,rate),(200,rate),
                            (627,rate*1.27),(1032,.78*rate),(1593,rate*1.19),(1800,rate),
                            (1810,0),(2150,0)],
        visibility=[(0,1),(1800,1),(1810,0),(2150,0)],alpha=alpha,scale=sizes,
        c1=colors[0],c2=colors[1],c3=colors[2]))


def loft(count,steps,point,*,lengthwise=True):
    pts,faces,uv=[],[],[]
    for j in range(count):
        for k in range(steps+1):
            for sideSign in (-1,1):
                pts.append(point(j,k/steps,sideSign))
            if k:
                i=len(pts)-4
                faces.append((i,i+1,i+3,i+2))
                a,b=(k-1)/steps,k/steps
                if lengthwise:
                    uv.append([(.005,a),(.995,a),(.995,b),(.005,b)])
                else:
                    uv.append([(a,.005),(a,.995),(b,.995),(b,.005)])
    return pts,faces,uv


def shell(m,api,b,base,width,height,color,alpha,tilt=0,spin=.0):
    # A real curved shock front. Across each hoop the v coordinate goes
    # from its inner lip up over the crest and down the trailing edge.
    pts,faces,uv=[],[],[]
    # The near ring is seen at eye level. Give each crest no less than
    # 16 samples. The smaller secondary wake can use a lower tessellation.
    count,rings=(144,14) if not m.end else (96,10)
    row=count+1
    for j in range(rings+1):
        v=j/rings
        for i in range(row):
            u=i/count
            a=tau*u+spin*v
            acc=sin(3*a+3.9*v)+.51*sin(7*a-5*v)+.44*cos(11*a+3*v)
            r=(base+width*(2*v-1))*(.975+.047*sin(a*5+2*v)+.038*sin(3*a-2.3*v))
            z=5+height*(.03+sin(pi*v)**1.7)*(.69+.24*acc+.09*cos(8*a+1.7*v))
            pts.append(add(vec(a,r,z),(z*tilt,0,0)))
            if j and i:
                k=len(pts)-1
                faces.append((k-row-1,k-row,k,k-1))
                uv.append([((i-1)/count,(j-1)/rings),(u,(j-1)/rings),(u,v),((i-1)/count,v)])
    m.layer((pts,faces,uv),color,alpha,b,texture=texture(m,"Foam"))


def impact(api):
    """Continuous hit. Keep cracks in the wake, haze in the volume, the
    fine white streaks in steeply inclined and partially transparent sheets.
    """
    m=api.Crown("AstralBeamImpact",274)
    m.layer(api.flare(138,5),(.71,.83,1.),[(0,.23),(97,.56),(190,.38),(200,.38),(974,.51),(1800,.38)],
            dark=True,texture=texture(m,"Scorch"))
    # Sparse ceramic fragments have a folded return and a pinprick of
    # gold. There are no bulb meshes or faceted billboard stars.
    rims,cores=Glass(),Glass()
    for j in range(6):
        s=1 if j%2==0 else -1
        k=j//2
        a=s*(.38+.59*k)
        q=lambda u:(.5+.5*sin(tau*u*4+j*3.61))
        b=m.bone('Notch%d'%j,
               scl=cycle(lambda u:(.61+.44*q(u),.66+.35*q(u),.33+.69*q(u)),36),
               rot=cycle(lambda u:(-4*sin(tau*2*u+j),3*cos(tau*4*u+j),s*8*sin(tau*3*u+j)),32))
        def hook(u):
            return vec(a-s*.52*(1-u),9+u*(82-6*k),4+u*u*(71-12*k)+14*sin(u*pi))
        rims.foil(b,hook,lambda u:5.4*sin(pi*u)**.92,vec(a,1,.63),
                  (MOON,SEA,INK,SNOW,SEA,INK),14,.59)
        cores.foil(b,lambda u:add(hook(.04+.91*u),vec(a+pi/2,3.5,3)),
                   lambda u:2.13*sin(pi*u)**.7,vec(a,1,.63),
                   (GOLD,MOON,SNOW,SEA,INK,MOON),13,.74)
    rims.lay(m,1)
    cores.lay(m,1)
    # Layer the shock crown behind the visible filaments. It breathes out,
    # breaks into little radial fins, then slides into the first frame.
    for j in range(2):
        b=m.bone('Spray%d'%j,
                 rot=cycle(lambda u:(0,0,(-1 if j else 1)*360*u),24),
                 scl=cycle(lambda u:(.94+.14*sin(tau*4*u+j*pi),.94+.14*sin(tau*4*u+j*pi),
                                     .83+.29*sin(4*tau*u+.5+j*pi)),32))
        shell(m,api,b,73+23*j,47-5*j,48-29*j,MINT if not j else AZURE,
              [(0,.49),(93,.82),(190,.63),(200,.63),(478,.48),(788,.64),(1178,.49),(1561,.62),(1800,.63)],.12,.41)
    for g in range(3):
        b=m.bone('Splinter%d'%g,scl=cycle(lambda t:(.88+.19*cos(4*tau*t+g*1.87),
                              .87+.2*cos(4*tau*t+g*1.87),.82+.24*sin(4*tau*t+g*1.87)),40),
                 rot=cycle(lambda u:(1.7*sin(4*tau*u),0,6*sin(5*tau*u+g)),40))
        def jet(i,u,k):
            j=i+5*g
            a=2.39996*j
            x=(66+82*(.5+.5*sin(j*8.61)))*u
            radius=(35+88*(.5+.5*cos(j*4.7)))*u
            h=8+u*(63+121*(.5+.5*cos(j*3.54)))
            w=(15+13*(.5+.5*sin(j*4.49)))*(1.07-.74*u)
            return add((x+radius*cos(a),radius*sin(a),h-24*sin(pi*u)),vec(a+pi/2,k*w))
        m.layer(loft(5,18,jet),[MINT,PEARL,(.55,.4,1.)][g],
                [.87,.64,.73][g],b,texture=texture(m,'Nib'))
    # Angularly staggered fan. Each slice has its own internal alpha; no
    # triangle corner survives either end of the strip in a side view.
    r=m.bone("Fan",rot=cycle(lambda u:(0,0,360*u),24))
    def outer(i,u,k):
        a=i*2.4+.33
        d=107+53*(.5+.5*sin(i*4.7))
        return add(vec(a+.26*u,5+d*u,16+u*u*(21+31*(1+sin(i*34.1)))),vec(a+pi/2,k*21*(1.07-.54*u)))
    m.layer(loft(11,12,outer),(.46,.76,1.),.49,r,texture=texture(m,'Nib'))
    bright=[(0,1),(102,.87),(190,.92)]+[(200+40*j,.64+.19*cos(tau*8*j/40)) for j in range(41)]
    def flare(i,u,k):
        p=(u-.5)*228
        return (p,k*53,34+k*82) if i==0 else (k*41,p,34+k*73)
    m.layer(loft(2,9,flare,lengthwise=False),(.91,.99,1.),bright,texture=texture(m,"Aster"))
    m.layer(api.flare(141,18),PEARL,bright,texture=texture(m,'Aster'))
    m.layer(api.flare(186,12),(.22,.38,.96),.72,texture=texture(m,'Aster'))
    # Numeric rate follows a Stand loop. Smoke remains in world space while
    # the attack retargets. The 4x4 frames erode, change shape and fade.
    stream(m,'Curl','Vapour',(12,0,16),19,.61,78,182,381,(13,52,86),
           ((.76,.88,1),(.67,.91,1),(.38,.52,.77)),(57,132,0),mode="Blend",spread=83)
    stream(m,'Fulgur','Arc',(11,0,34),27,.35,75,224,349,(19,43,14),
           (PEARL,(.62,.92,1),AMETHYST),(228,201,0),spread=77)
    stream(m,'Grit','Aster',(16,0,16),45,.53,68,296,511,(4,8,2),
           (PEARL,MINT,AZURE),(242,237,0),spread=81,cells=1)
    stream(m,'Glint','Aster',(34,0,25),14,.42,93,231,563,(9,14,2),
           (PEARL,GILT,AMETHYST),(232,223,0),spread=82,cells=1)
    return m.spec(413)


def wake(api):
    m=api.Crown("AstralBeamWake",214,410)
    mark=m.bone("Crack",scl=[(0,.63,.63,1),(34,.86,.83,1),(101,.87,.84,1),(213,1,1,1),(390,1.04,1.04,1)])
    m.layer(api.flare(148,7),(.93,.94,.98),[(0,.7),(65,.97),(151,.77),(368,.09),(401,0)],
            mark,dark=True,texture=texture(m,'Scorch'))
    m.layer(api.flare(115,9),MINT,[(0,.84),(45,.49),(91,.16),(221,.12),(333,0)],mark,texture=texture(m,"Aster"))
    b=m.bone("Wave",scl=[(0,.35,.36,.75),(38,.48,.48,.49),(108,1.22,1.22,1.27),(329,1.40,1.40,.13),(396,1.48,1.48,.011)])
    shell(m,api,b,81,41,27,(.86,.63,1.),[(0,.38),(55,.76),(191,.33),(357,0)],.35,-.25)
    m.sparks("Dust",9,9,190,.255,3.68,at=11,tail=False)
    m.sparks("Spray",22,4,177,.257,3.31,at=16)
    return m.spec(123)


def halo(api):
    # Only a moving shadow and two inclined crescents below the suspended unit.
    m=api.Crown("AstralCrownHalo",285)
    small,large=Glass(),Glass()
    m.layer(api.strips(2,32,lambda i,u,k:vec(tau*u,82+k*81,3+i*.8)),
            ULTRA,[(0,.04),(190,.34),(200,.34),(734,.21),(1172,.32),(1800,.34)],dark=True)
    dial=m.bone('Orbit',rot=cycle(lambda u:(0,0,360*u)))
    for i in range(2):
        a=pi*i+.9
        def path(u):
            return vec(a+2.18*u,136+29*sin(pi*u),11+32*u+13*sin(u*2*pi))
        large.foil(dial,path,lambda u:6.6*sin(u*pi)**.72,(0,0,1),(GOLD,INK,MOON,INK,SEA,GOLD),17,.79)
        p=path(.44)
        small.gem(dial,p,vec(a,15,3),vec(a+pi/2,8),(-3,2,25),(GOLD,MOON,INK,SEA))
    for i in range(6):
        a=i*tau/6+.92
        b=m.bone("Rise%d"%i,rot=cycle(lambda t:(0,0,-360*t-23*sin(tau*t))),
                 trn=cycle(lambda t:(0,0,54+39*sin(t*tau+a)+12*sin(2*t*tau+a))))
        p=vec(a,99+9*sin(a*3.7),24)
        small.gem(b,p,(4.,2,4),(0,5,-1),(-4,2,21 if i%2 else 13),(INK,SEA,GOLD,SNOW))
    small.lay(m,1)
    large.lay(m,1)
    m.layer(api.strips(2,21,lambda i,u,k:vec(pi*i+2.18*u+.88,136+(29+11*k)*sin(pi*u),16+32*u+13*sin(u*2*pi))),
            MINT,.92,dial)
    m.layer(api.strips(3,29,lambda i,u,k:vec(tau*i/3+1.3*u,122-54*u+10*k*sin(pi*u),11+202*u*u)),
            AMETHYST,.51,dial)
    m.layer(api.strips(2,30,lambda i,u,k:vec(pi*i+3.7*u,5+112*u+5*k*sin(pi*u),11+21*u)),
            AZURE,.74,dial)
    m.layer(api.flare(70,19),MINT,[(0,.8),(186,.38),(200,.38),(1000,.56),(1800,.38)],star=True)
    return m.spec(715)

def nova(api):
    """Collapse into a prismatic spear that breaks the floor at the caster.
    First bright frame belongs to damage. The pressure front and loose
    fragments outlive the white core. Radius 460 is the last ground strike.
    """
    m=api.Crown("AstralSupernova",980,1450)
    def sizes(keys):
        return [(t,max(.004,x),max(.004,x),max(.004,z)) for t,x,z in keys]
    # Ground shadow and moving rim have their own terrain-aligned instance (AstralFront).
    uplift=m.bone("Ascendant",scl=sizes([(0,.74,1.),(22,.91,1.),(53,.42,.86),(106,1.33,1.08),
        (125,1,1),(199,.78,.88),(327,.48,.79),(398,.64,1.),(626,.055,.57),(768,.01,.25)]),
        rot=[(0,0,-8,-17),(188,5,9,77),(419,-7,2,153),(740,0,0,222)])
    def column(w,n,spiral=0,spin=0):
        def pt(i,u,k):
            v=(.39+.98*sin(u*pi)**.65+.22*sin(9*u))*(1-u**4)
            return vec(pi*i/n+spin+spiral*u,w*k*v,5+665*u)
        return api.strips(n,43,pt)
    hot=[(0,.98),(26,1),(59,.29),(105,.83),(166,.92),(265,.52),(374,.63),(523,.37),(695,0)]
    m.layer(column(119,3,2.11),AZURE,hot,uplift)
    m.layer(column(68,3,-1.48),MINT,hot,uplift)
    m.layer(column(25,3),PEARL,hot,uplift)
    m.layer(column(221,3,.9),AMETHYST,[(0,0),(45,.36),(172,.47),(310,.15),(436,.41),(607,0)],uplift)
    # Splintered streaks climb out of the column in different directions.
    def jet(i,u,k):
        a=i*2.4+2.3*u
        h=227+297*(.5+.5*sin(i*4.1))
        p=vec(a,(33+66*sin(i*4.61)**2)*sin(u*pi)**.42+21*u,11+h*u)
        return add(p,vec(a+pi/2,k*(4+6*sin(i*3.7)**2)*sin(pi*u)**.55))
    m.layer(api.strips(13,14,jet),GILT,[(0,0),(117,.96),(298,.89),(386,1),(622,.31),(814,0)],uplift)
    # A clear, asymmetric V from the elevated game camera. Long isolated
    # metal-edged splinters push up behind the hero. Low pieces in front.
    shards,lip=Glass(),Glass()
    for i in range(13):
        a=tau*i/13+.11
        h=148+149*(1+sin(a))+43*cos(5*a)
        reach=179+72*cos(5.96*i)+23*sin(17*i)
        lag=11*(i*5%8)
        b=m.bone("Shear%d"%i,
            scl=sizes([(0,.035,.02),(19+lag,.18,.14),(108+lag,.91,.9),(168+lag,1.01,1.11),
                       (279+lag,.99,.85),(414+lag,.97,.69),(599+lag,.76,.10),(692+lag,.1,.01)]),
            rot=[(0,0,0,-21),(136+lag,0,0,4),(356+lag,0,0,0),(702+lag,0,0,24)])
        def spine(u):
            return vec(a-.59*(1-u)**2,30+reach*(.72*u+.28*u*u),5+h*u-43*sin(u*pi))
        axis=vec(a,.75,.62)
        shards.foil(b,spine,lambda u:(29+9*sin(i*2.99))*sin(pi*u)**.76,
                    axis,(GOLD if i%3==1 else SNOW,SEA,IRIS,MOON,GOLD if i%2 else MOON,INK),13,.76)
        def spine2(u):
            return add(spine(u),vec(a+pi/2,11+31*sin(pi*u),4))
        lip.foil(b,spine2,lambda u:7*sin(pi*u),axis,(GOLD,GOLD,SEA,INK,MOON,INK),8)
        scatter=spine(.76)
        lip.gem(b,scatter,vec(a,23,0),vec(a+pi/2,28),vec(a,23,53),(SEA,IRIS,MOON,INK))
    shards.lay(m,[(0,0),(46,.95),(161,1),(391,.95),(609,.26),(758,0)])
    lip.lay(m,[(0,0),(69,1),(361,.96),(616,.5),(775,0)])
    pulse=m.bone("Impact",scl=sizes([(0,.28,.3),(74,1.16,.95),(173,1,1),(358,.42,.77),
        (419,.66,.75),(571,.025,.03)]))
    m.layer(api.flare(362,133),MINT,[(0,.85),(26,.92),(52,.15),(113,.51),(224,.18),(401,.19),(504,0)],pulse,star=True)
    m.layer(api.flare(208,181),PEARL,[(0,.88),(23,1),(57,.14),(116,.63),(205,.19),(410,.31),(588,0)],pulse,star=True)
    def line(i,u,k):
        a=tau*i/23+.17
        return add(vec(a,(98+(216+132*cos(i*5))*u),13+(119+92*sin(i*2.19))*u*u),
                   vec(a+pi/2,(5+5*sin(i*1.7))*k*sin(u*pi)**.7))
    m.layer(api.strips(23,10,line),PEARL,[(0,.98),(24,1),(64,.27),(150,.39),(207,0)],pulse)
    flicks=Glass()
    for j in range(31):
        a=2.39996*j
        d=43+j*71%247
        rr=212+189*(.5+.5*cos(j*5.12))
        hh=179+191*(.5+.5*sin(j*3.77))
        b=m.bone("Cinder%d"%j,trn=[(0,0,0,0),(d,0,0,0),(d+186,*vec(a-.52,rr*.69,hh*.83)),
            (d+357,*vec(a-.18,rr*.88,hh)),(d+582,*vec(a+.06,rr*.94,hh*.64)),(d+846,*vec(a+.27,rr,16))],
            rot=[(0,0,0,0),(d+318,77,12,150),(d+610,99,106,265),(d+864,163,91,341)],
            scl=sizes([(0,.01,.01),(d,.01,.01),(d+142,1,1),(d+393,.83,.79),(d+842,.02,.01)]))
        flicks.gem(b,(0,0,0),(12,0,0),(0,6,0),(-6,0,31),(GOLD if j%3 else SNOW,MOON,INK,VIOLET))
    flicks.lay(m,[(0,0),(127,1),(671,1),(998,.62),(1185,0)])
    m.sparks("Daybreak",66,37,446,.92,16,at=82,color=MINT)
    m.sparks("After",233,43,214,.93,11,at=368,tail=False)
    m.sparks("Fireflies",75,26,170,.59,8,at=736,tail=False,color=MINT)
    return m.spec(231)
