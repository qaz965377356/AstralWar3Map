"""Sculpt and groom the supplied Vesper model in its own bind space (Y up, +Z front).

The bonnet, costumes, neck, wings and animation stay in the original skeleton.
The face, eye surfaces, eyelashes and hair masses follow the same head joint.
"""
from functools import lru_cache
from io import BytesIO
from math import cos, sin, pi, tau
import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator
from streams import unit, smooth


def mix(a, b, x):
    return a + (b-a)*x


@lru_cache(None)
def linear(hex_code):
    c = np.frombuffer(bytes.fromhex(hex_code), np.uint8)/255.
    return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)


def ruby():
    """One opaque UV chart for two curved eyes. X increases in world space on both."""
    x, y = np.meshgrid(np.linspace(-2., 2., 512), np.linspace(2., -2., 512))
    r = np.hypot(x, y)
    a = np.arctan2(y, x)

    def paint(old, code, mask):
        return mix(old, linear(code), np.clip(mask, 0., 1.)[..., None])

    def spot(cx, cy, rx, ry):
        return 1.-smooth(.87, 1., np.hypot((x-cx)/rx, (y-cy)/ry))

    c = paint(linear('280d34'), 'be0737', smooth(.37, -.48, y))
    c = paint(c, 'ff5641', smooth(-.27, -.89, y))
    c = paint(c, 'ffb966', .83*np.exp(-((r-.753)/.097)**2)*smooth(-.03, -.73, y))
    # Speckled light reaches only the lower iris. The upper lid stays dark.
    spokes = (.5+.5*np.cos(51*a+2.1*np.sin(13*a)))*(.5+.5*np.cos(29*a+r*3))
    c = paint(c, 'ff9962', .55*spokes*smooth(.41,.66,r)*smooth(.89,.76,r)*smooth(.3,-.5,y))
    c = paint(c, '5b0d38', smooth(.75, .94, r))
    c = paint(c, '1e0a27', smooth(.89, .95, r))
    c = paint(c, 'e33449', .75*np.exp(-((np.hypot(x/.32, (y-.06)/.54)-1.18)/.13)**2)*smooth(.4,-.2,y))
    c = paint(c, '21081e', 1.-smooth(.92, 1., np.hypot(x/.33, (y-.08)/.54)))
    c = paint(c, 'fcf4fa', smooth(.986, 1.012, r))
    c = paint(c, 'a4799e', .67*smooth(.47,.83,y)*smooth(1.,1.08,r))
    c = paint(c, '9161ba', .29*spot(-.28,.41,.59,.25)*smooth(.94,.73,r))
    c = paint(c, 'ffacc0', .63*spot(-.37,.34,.29,.245))
    c = paint(c, 'fffaff', spot(-.39,.36,.213,.157) + spot(-.15,.52,.072,.062))
    c = paint(c, 'ffefd6', spot(.46,-.42,.12,.077) + spot(.61,-.30,.050,.043))
    c = paint(c, 'ffe2bc', .78*spot(-.27,-.66,.035,.087))
    png = BytesIO()
    Image.fromarray(np.round(np.clip(c,0.,1.)**(1/2.2)*255).astype('uint8')).save(png, format='PNG')
    return png.getvalue()


class Parts:
    """Join disconnected shaped patches into a single draw surface per paint treatment."""
    def __init__(self):
        self.xyzn = []
        self.count = 0

    def grid(self, pos, color, uv=None, loop=False, flip=False, normals=None):
        # rows run along the lock/latitude, columns around the cross section.
        m,n,_ = pos.shape
        idx = np.arange(m*n).reshape(m,n)
        i = idx[:-1, :] if loop else idx[:-1, :-1]
        j = np.roll(idx[:-1, :], -1, axis=1) if loop else i+1
        faces = np.stack((i,j,i+n, j,j+n,i+n), -1).reshape(-1,3)
        if flip:
            faces = faces[:,[0,2,1]]
        t = pos.reshape(-1,3)
        a,b,c = t[faces].transpose(1,0,2)
        cross = np.cross(b-a,c-a)
        assert np.isfinite(cross).all() and np.min(np.linalg.norm(cross,axis=1))>1.e-11
        if normals is None:
            normals = np.zeros_like(t)
            for k in faces.T:
                np.add.at(normals, k, cross)
            normals = unit(normals)
        colour = np.broadcast_to(color, pos.shape).reshape(-1,3)
        if uv is None:
            u,v = np.meshgrid(np.linspace(0,1,n,endpoint=not loop), np.linspace(0,1,m))
            uv = np.stack([u,v],-1)
        self.xyzn.append((t, normals.reshape(-1,3), colour, uv.reshape(-1,2), faces+self.count))
        self.count += m*n

    def emit(self, glb, name, head, existing=None, texture=False):
        if existing is None:
            material = len(glb.doc['materials'])
            glb.doc['materials'].append({})
            part = dict(attributes={}, material=material)
            glb.doc['meshes'][0]['primitives'].append(part)
        else:
            part = existing
        props = dict(metallicFactor=0., roughnessFactor=.86)
        if texture:
            props.update(baseColorTexture=dict(index=1))
        glb.doc['materials'][part['material']] = dict(
            name=name, doubleSided=True, pbrMetallicRoughness=props)
        pos, normal, color, uv, triangles = (np.concatenate(a) for a in zip(*self.xyzn))
        joints = np.zeros((len(pos),4),np.uint8)
        weights = np.zeros((len(pos),4))
        joints[:,0], weights[:,0] = head, 1.
        attrs = part['attributes']
        for k,v,kind,typ in (('POSITION',pos,'VEC3',5126),('NORMAL',normal,'VEC3',5126),
                             ('TEXCOORD_0',uv,'VEC2',5126),('JOINTS_0',joints,'VEC4',5121),
                             ('WEIGHTS_0',weights,'VEC4',5126),('COLOR_0',color,'VEC3',5126)):
            if k=='COLOR_0' and texture:
                continue
            attrs[k] = glb.put(attrs.get(k),v,kind,typ,bounds=k=='POSITION')
        part['indices'] = glb.put(part.get('indices'),triangles,'SCALAR',5123)


# Sections in metres. Deliberately broad at eye level, with a low, tapering jaw.
# The front depth and temple are independent to keep the far eye in a 3/4 view.
Y = [1.770,1.777,1.790,1.809,1.834,1.863,1.895,1.930,1.973,2.015,2.044,2.063,2.070]
RADIUS, FORE, CENTER, BACK = [PchipInterpolator(Y, v) for v in (
    [.004,.034,.060,.085,.106,.120,.128,.130,.126,.112,.084,.044,.004],
    [.078,.108,.117,.126,.130,.128,.123,.124,.120,.100,.074,.038,.009],
    [.077,.066,.050,.037,.021,.011,.002,-.004,-.010,-.009,-.003,.005,.007],
    [.074,.032,-.021,-.071,-.118,-.144,-.162,-.164,-.151,-.135,-.092,-.038,.004])]


def bell(x,y,w,h):
    return np.exp(-((x/w)**2+(y/h)**2))


def surface(x,y):
    c = np.sqrt(np.maximum(0., 1.-(x/RADIUS(y))**2))
    # Blend into circular temples with a slightly flatter central facial plane.
    z = CENTER(y) + (FORE(y)-CENTER(y))*c*(1.+.29*(1.-c*c))
    z += .011*bell(x,y-1.851,.010,.009)+.006*bell(x,y-1.862,.013,.031)
    z -= .0036*bell(np.abs(x)-.050,y-1.875,.032,.017)
    z += .0021*bell(x,y-1.813,.019,.009)
    return z


def porcelain(face):
    a,y = np.meshgrid(np.arange(112)*tau/112, np.linspace(Y[0],Y[-1],82))
    x = RADIUS(y)*np.sin(a)
    z = np.where(np.cos(a)>0.,surface(x,y),CENTER(y)+(CENTER(y)-BACK(y))*np.cos(a))
    xyz = np.stack([x,y,z], -1)
    # Art-directed cheek normals: avoid a dark shape around each nostril.
    across = np.roll(xyz,-1,axis=1)-np.roll(xyz,1,axis=1)
    geo = unit(np.cross(across,np.gradient(xyz,axis=0)))
    guide = unit(np.stack([x/.149, (y-1.891)/.20, (z+.006)/.122], -1))
    w = smooth(.018,.093,z) * (.87-.24*bell(x,y-1.850,.010,.011))
    normals = unit(mix(geo,guide,w[...,None]))
    tint = mix(linear('ffe4d8'), linear('ff949e'),
               (.41*bell(np.abs(x)-.073,y-1.842,.033,.013)*smooth(.016,.085,z))[...,None])
    tint = mix(tint, linear('d4768c'), (.47*smooth(1.903,1.988,y))[...,None])
    tint = mix(tint,linear('f4989c'),(.51*bell(x,y-1.852,.008,.006))[...,None])
    tint = mix(tint,linear('f78c93'),(.36*bell(x,y-1.811,.022,.007))[...,None])
    face.grid(xyz,tint,loop=True,normals=normals)


def eyes_and_ink(eyes, ink):
    # A fitted shell meets the lids along the same analytic curve. All the
    # surfaces below use the same head weight, including the two tapered canthi.
    def line(xs,ys,thick,col,zlift=.004):
        xs,ys = np.array(xs),np.array(ys)
        dx,dy = np.gradient(xs),np.gradient(ys)
        inv = 1/np.hypot(dx,dy)
        t = np.linspace(-.5,.5,4)[:,None]*np.maximum(thick,.00009)
        x,y = xs-t*dy*inv,ys+t*dx*inv
        ink.grid(np.stack([x,y,surface(x,y)+zlift],-1),linear(col))
    for side in (-1,1):
        def arc(t):
            curve = np.sin(np.pi*t).clip(0.)
            x = side*(.015+.071*t)
            base = 1.865+.014*t
            return x,base+.0208*curve**.74+.002,base-.0165*curve**.74
        t,v = np.meshgrid(np.linspace(0.,1.,49),np.linspace(0.,1.,14))
        x,high,low = arc(t)
        y = mix(low,high,v)
        z = surface(x,y)+.0012+.0043*np.sin(np.pi*v)*np.sin(np.pi*t)
        u = .5 + (x-side*.0485)/.090
        uv = np.stack([u, .5-(y-1.875)/.105],-1)
        eyes.grid(np.stack([x,y,z],-1),1.,uv=uv,flip=side<0)
        t = np.linspace(0,1,49)
        x,high,low = arc(t)
        line(x, high+.0009,.001+.0062*np.sin(pi*t*.86)**.75,'341126',.0043)
        line(x, low-.0001,.00042+.0013*t**2,'84374b',.0022)
        # A fold of warm shadow, then three differently pitched lash flicks.
        line(x,high+.008+.0018*t,.00135*np.sin(pi*t),'b2616a',.002)
        for root,reach,rise,width in ((.78,.026,.001,.006),(.86,.016,.010,.0034),(.70,.012,.009,.0022)):
            x0,y0,_ = arc(root)
            line(x0+side*reach*t,y0+rise*t-.0042*np.sin(pi*t),
                 width*(1.-t**1.68),'2b1029',.005)
        line(side*(.017+.065*t),1.911+.014*t+.006*np.sin(pi*t),
             .0041*(1.-t**2.5),'584174',.003)
        # Fine cheek strokes under each outer corner.
        for j in range(3):
            line(side*(.058+j*.006+.003*t),1.840+.004*t+.001*j,.00076*np.sin(pi*t),'f0979b',.0014)
    u = np.linspace(-1.,1.,57)
    y = 1.812+.0039*u*u+.00085*u+.00055*np.cos(pi*u*2)
    line(.020*u, y, .0019*(1.-u**4), '842e48',.0016)
    line(.008*u, 1.807-.00095*(1.-u*u),.0013*(1.-u**2),'fff6e9',.0013)
    line(.002*u,1.8517-.00066*u**2,.0019*(1.-u*u),'fff6ec',.0008)


def bob(hair):
    # Place roots beneath the existing hat. Individual locks are flattened,
    # curved solids, each with a dark underside and its own tapered end.
    u,t = np.meshgrid(np.arange(88)*tau/88, np.linspace(0,1,32))
    front = smooth(.03,.81,np.cos(u))
    end = 1.756+.199*front+.008*np.sin(5*u)
    y = mix(2.096,end,t)
    radius = np.sqrt(np.maximum(.035,1.-((y-1.884)/.223)**2))
    x = .165*radius*np.sin(u)
    z = -.027+(.185-.016*front)*radius*np.cos(u)
    c = mix(linear('494064'),linear('8e8cbe'),(.26+.64*front-.10*t)[...,None])
    hair.grid(np.stack([x,y,z],-1),c,loop=True,flip=True)

    def lock(controls, width, depth, yaw=0., roll=0., tint='b3b8ee', shade='6d639c',
             slender=False, feather=0., skew=0.):
        ring,rows = (8,16) if slender else (12,23)
        v = np.linspace(0,1,rows)[:,None]
        a = np.arange(ring)[None,:]*tau/ring
        p,q,r,s = np.asarray(controls,dtype=float)
        center = p*(1.-v)**3 + 3*q*v*(1.-v)**2 + 3*r*(1.-v)*v*v + s*v**3
        tangent = unit((q-p)*(1.-v)**2 + 2*(r-q)*v*(1.-v)+(s-r)*v*v)
        angle = np.radians(yaw+roll*v)
        guide = np.hstack([np.cos(angle),np.zeros_like(angle),-np.sin(angle)])
        out = unit(np.cross(tangent,guide))
        side = np.cross(out,tangent)
        # Flat edges with a ridge down the front, eccentric as it reaches the tip.
        k = (.79+.26*np.sin(v*pi))*(1.-v**(3.25+skew))+.012
        width_u = k*width*np.cos(a)
        depth_u = k*depth*(np.sin(a)+.10*np.sin(3*a))
        xyz = center[:,None,:]+width_u[...,None]*side[:,None,:]+depth_u[...,None]*out[:,None,:]
        tone = np.clip(.47+.27*np.sin(a)-.075*np.cos(2*a+.14)+.16*v+feather,0,1)
        c = mix(linear(shade),linear(tint),tone[...,None])
        c = mix(c,linear('675684'),(.31*(1.-smooth(.01,.36,v)))[...,None])
        hair.grid(xyz,c,loop=True)

    # The nape opens slightly as it leaves the head; side pieces sweep forward.
    for i,angle in enumerate(np.linspace(66,294,15)):
        a = np.radians(angle)
        def p(radius,h,da=0.,squash=1.):
            return [sin(a+da)*radius,h,-.028+cos(a+da)*radius*squash]
        tip = 1.699+.018*cos(3*a)+.024*sin(7*a+.6)
        lock([p(.114,2.053),p(.177,1.944,.01,1.17),p(.216,1.802,.08,1.12),
              p(.178+.026*sin(i*2.2),tip,-.071,1.04)],.040+.003*(i%3),.022,angle,16*sin(i),
             tint='9c9edc',shade='4a406d',skew=-.62)
    for sign in (-1,1):
        def side(points,width,depth,yaw,twist,**kw):
            lock([(sign*x,y,z) for x,y,z in points],width,depth,sign*yaw,sign*twist,**kw)
        offset=.010*sign
        side([(.071,2.046,.078),(.136,1.948,.119),(.190,1.849,.070),(.119,1.735+offset,.114)],
             .037,.021,53,26,skew=-1.1)
        side([(.113,2.021,.055),(.180,1.934,.073),(.140,1.790,.121),(.204,1.764+offset,.057)],
             .032,.021,63,-17,tint='a4a6e1')
        side([(.069,2.010,.098),(.129,1.929,.154),(.082,1.824,.113),(.138,1.786-offset,.138)],
             .023,.013,31,24,tint='b8c6fb',skew=-1.2)
        side([(.087,1.956,.108),(.112,1.920,.132),(.164,1.835,.136),(.095,1.801+offset,.134)],
             .005,.004,33,9,slender=True,tint='c6d2ff')
        side([(.131,1.997,.042),(.184,1.948,.062),(.213,1.795,-.006),(.180,1.727+offset,.028)],
             .009,.005,72,-12,slender=True,shade='595486')
        side([(.110,1.984,.051),(.191,1.918,.044),(.183,1.785,.023),(.233,1.799-offset,-.008)],
             .006,.0035,64,-24,slender=True,tint='a5a5de')
    # An untidy, asymmetric fringe with gaps directly above both eyes.
    for points,w,d,angle in [
        ([(-.077,2.044,.085),(-.127,1.966,.130),(-.104,1.905,.120),(-.093,1.855,.119)],.027,.021,-39),
        ([(-.052,2.037,.115),(-.062,1.939,.171),(-.122,1.922,.102),(-.111,1.868,.124)],.030,.019,-24),
        ([(-.036,2.038,.116),(-.087,1.963,.154),(-.056,1.941,.156),(-.043,1.910,.139)],.024,.017,-15),
        ([(.080,2.040,.091),(.127,1.976,.112),(.118,1.918,.096),(.086,1.864,.139)],.027,.018,38),
        ([(.050,2.043,.110),(.067,1.976,.169),(.116,1.947,.114),(.103,1.892,.137)],.023,.016,28),
        ([(.021,2.043,.130),(.089,1.967,.172),(.022,1.930,.155),(.066,1.913,.152)],.030,.015,18),
        ([(.002,2.039,.142),(.059,1.981,.183),(.012,1.941,.159),(.026,1.890,.166)],.023,.014,9),
        ([(-.033,2.058,.133),(-.012,1.978,.189),(-.051,1.946,.163),(-.014,1.902,.161)],.029,.018,-12),
        ([(-.007,2.050,.128),(-.022,1.984,.186),(.015,1.945,.179),(.000,1.891,.161)],.020,.014,-3)]:
        lock(points,w,d,angle,14.,tint='b9c6f4',skew=-.78)
    for x,dx in ((-.081,.023),(-.013,.037),(.053,-.021)):
        lock([(x,2.024,.145),(x+dx,1.987,.204),(x-dx*.66,1.941,.170),(x+dx,1.904,.159)],
             .0039,.0028,x*350.,-25.,tint='ced8ff',slender=True)


def collar(glb, cap):
    """Dress the angular neck/shoulder transition in a gathered standing collar."""
    lace = Parts()
    def rings(y, width, depth, colour):
        a = np.arange(128)[None,:]*tau/128
        xyz = np.stack(np.broadcast_arrays(width*np.sin(a),y+0*a,depth*np.cos(a)-.014),-1)
        lace.grid(xyz,colour,loop=True,flip=True)
    a,v = np.meshgrid(np.arange(128)*tau/128,np.linspace(0,1,6))
    fold = np.cos(16*a)
    front = np.clip(np.cos(a),0,1)
    # Velvet throat ribbon and double gold welt.
    for start,end,offset,paint in [(0,1,.0,'851138'), (0,.09,.0012,'ffcf83'),(.86,1,.0012,'efb765')]:
        s = mix(start,end,v)
        radius = .059+.012*s+.0014*fold+offset
        rings(1.777-.042*s-.006*front**3,radius,radius,linear(paint))
    # Two ruffles. Their yoke hugs the shoulder and drops to either side of
    # the central bow. Both hems and the piping share the same phase.
    for layer in (0,1):
        for lo,hi,lift,hue in [(0.,1.,0.,None),(.82,.855,.0014,'ae254b'),(.95,1.,.0014,'ffd38d')]:
            s = mix(lo,hi,v)
            r = .065+(.140-.047*layer)*s+.009*s*fold
            y = 1.749+.009*layer-s*(.042+.025*front-.015*layer)+.009*fold*s+lift
            z = .063+(.062-.025*layer)*s+.005*s*fold-.019*s*front**9
            tint = linear(hue) if hue else mix(linear('cb7d9b'),linear('fff1e1'),
                                                (.73+.22*fold-.18*layer)[...,None])
            rings(y,r,z,tint)
    pos,normal,color,uv,triangles = (np.concatenate(a) for a in zip(*lace.xyzn))
    j = glb.doc['skins'][0]['joints'].index(glb.bones()['Bone09'])
    append_cloth(glb,cap,pos,normal,color,uv,triangles,np.tile([j,0,0,0],(len(pos),1)),
                 np.tile([1.,0.,0.,0.],(len(pos),1)))


def append_cloth(glb, cap, pos, normal, color, uv, triangles, joints, weights):
    attrs = dict(POSITION=pos,NORMAL=normal,COLOR_0=color,TEXCOORD_0=uv,
                 JOINTS_0=joints,WEIGHTS_0=weights)
    base = len(glb.attr(cap,'POSITION'))
    for key,i in cap['attributes'].items():
        glb.put(i,np.concatenate([glb.array(i),attrs[key]]),bounds=key=='POSITION')
    i = cap['indices']
    glb.put(i,np.r_[glb.array(i).ravel(),triangles.ravel()+base])


def doublet(glb,cap):
    """A tailored waistcoat with a scalloped yoke, garnet panels and gilt braid."""
    parts = Parts()
    def panel(a,t,lift=0.):
        # The shirred centre sits just outside the old fitted waist.
        wide = .145+.019*t**3+.020*(1.-t)**4
        deep = .119+.017*t**3+.022*(1.-t)**4
        rib = .0019*np.cos(14*a)+.001*np.cos(26*a)
        h = 1.235+.348*t+.023*t**3*np.cos(2*a)-.024*(1-t)**4*np.cos(4*a)
        return np.stack([(wide+rib+lift)*np.sin(a),h,(deep+rib+lift)*np.cos(a)-.004],-1)
    a,v = np.meshgrid(np.arange(112)*tau/112,np.linspace(0.,1.,23))
    side = np.abs(np.sin(a))
    edge = .30+.16*v+.21*v**3
    shade = mix(linear('edb4c0'),linear('fff2e5'),(.67+.28*np.cos(a*14))[...,None])
    satin = mix(linear('570b33'),linear('c62049'),(.34+.56*v+.09*np.cos(a*14))[...,None])
    color = mix(shade,satin,smooth(-.045,.045,side-edge)[...,None])
    parts.grid(panel(a,v),color,loop=True)
    for y,w,code in ((.023,.09,'811340'),(.01,.015,'ffcc7a'),(.113,.011,'ffcc7a'),
                     (.95,.042,'8e1332'),(.946,.012,'ffc774')):
        a,s = np.meshgrid(np.arange(112)*tau/112,np.linspace(y,y+w,3))
        parts.grid(panel(a,s,.0029),linear(code),loop=True)
    for side in (-1,1):
        for shift,w,c in [(0.,.032,'efab49'),(.063,.012,'ffe1a1'),(-.22,.018,'b32c4f')]:
            offset,t = np.meshgrid(np.linspace(-w,w,3),np.linspace(.112,.948,36))
            a = side*(np.arcsin(.30+.16*t+.21*t**3)+shift)+offset
            parts.grid(panel(a,t,.00375),linear(c))
        # Alternating crossed cords terminate on the two shaped front seams.
        for j in range(4):
            s,w = np.meshgrid(np.linspace(-1,1,19),np.array([-.006,.006]))
            t = .196+.166*j+.069*side*s+w
            a = s*np.arcsin(.30+.16*t+.21*t**3)
            parts.grid(panel(a,t,.0046+side*.00048),linear('a41b45'))
    # Gold mounts with solid enamel centres, seated on the crossovers.
    for j in range(4):
        for off,size,c in [(.0052,.011,'ffc463'),(.007,.0064,'bc103e')]:
            u,t = np.meshgrid(np.arange(12)*tau/12,np.linspace(.025,pi-.025,7))
            centre = panel(np.array(0.),np.array(.196+.166*j),off)
            q = np.stack([np.cos(u)*np.sin(t),np.cos(t)*1.34,np.sin(u)*np.sin(t)*.6],-1)
            parts.grid(centre+size*q,linear(c),loop=True)
    p,n,c,uv,f = (np.concatenate(a) for a in zip(*parts.xyzn))
    y = p[:,1]
    low = 1.-smooth(1.345,1.459,y)
    high = smooth(1.491,1.557,y)
    w = np.column_stack([low,1.-low-high,high,np.zeros_like(y)])
    bones = [glb.doc['skins'][0]['joints'].index(glb.bones()[b]) for b in ('Bone07','Bone08','Bone09')]
    append_cloth(glb,cap,p,n,c,uv,f,np.tile([*bones,0],(len(y),1)),w)


def gloves(glb,silk,cap):
    """Keep the finger topology and skin. Reassign the yellow atlas patches to pearl gloves."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    j = glb.attr(silk,'JOINTS_0')
    faces = glb.array(silk['indices']).reshape(-1,3)
    graph = coo_matrix((np.ones(faces.size),(faces.ravel(),np.roll(faces,-1,axis=1).ravel())),(len(j),)*2)
    _, groups = connected_components(graph,directed=False)
    hands = [glb.doc['skins'][0]['joints'].index(glb.bones()[b]) for b in
             ('Bone11','Bone12','Bone28','Bone29')]
    chosen = np.isin(groups,np.unique(groups[np.isin(j[:,0],hands)]))
    idx,f = np.unique(faces[chosen[faces[:,0]]],return_inverse=True)
    p,n,w = (glb.attr(silk,k)[idx] for k in ('POSITION','NORMAL','WEIGHTS_0'))
    assert np.abs(p[:,0]).min()>.37 and np.abs(p[:,0]).max()<.83
    u = (np.abs(p[:,0])-.38)/.44
    tone = .56+.37*smooth(.27,.88,u)
    color = mix(linear('c3b7da'),linear('ffefe9'),tone[...,None])
    uv = np.column_stack([u, (p[:,1]-1.39)*4.])
    append_cloth(glb,cap,p,n,color,uv,f,j[idx],w)
    subset(glb,silk,chosen)


def subset(glb, part, drop):
    f = glb.array(part['indices']).reshape(-1,3)
    if np.any(drop[f].any(1) != drop[f].all(1)):
        raise ValueError('Cannot remove an island joined to retained garment')
    keep, ids = np.unique(f[~drop[f[:,0]]], return_inverse=True)
    for name, i in part['attributes'].items():
        glb.put(i,glb.array(i)[keep],bounds=name=='POSITION')
    glb.put(part['indices'],ids.reshape(-1))


def tailor(glb):
    mesh, = glb.doc['meshes']
    assert mesh['name']=='Scarlet'
    head = glb.doc['skins'][0]['joints'].index(glb.bones()['Bone20'])
    silk, cap = (glb.part(mesh,n) for n in ('Silk','Brocade'))
    # The old fringe and side cards are separate islands. Retain the short
    # neck strip between the collar and the new jaw, even though it shares Bone20.
    p = glb.attr(silk,'POSITION')
    j = glb.attr(silk,'JOINTS_0')[:,0]
    neck = (abs(p[:,0])<.045)&(p[:,1]<1.821)&(np.abs(p[:,2])<.060)
    assert np.sum(neck & (j==head))==8
    subset(glb,silk,(j==head)&~neck)
    # Isolate the six old locks by their connected components.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    f = glb.array(cap['indices']).reshape(-1,3)
    joint = glb.attr(cap,'JOINTS_0')[:,0]
    graph = coo_matrix((np.ones(f.size),(f.ravel(),np.roll(f,-1,axis=1).ravel())),(len(joint),)*2)
    _, groups = connected_components(graph,directed=False)
    locks = (np.bincount(groups)[groups]==180)&(joint==head)
    assert locks.sum()==1080
    subset(glb,cap,locks)
    collar(glb,cap)
    doublet(glb,cap)
    gloves(glb,silk,cap)
    image = glb.doc['images'][1]
    glb.block(image['bufferView'], ruby())
    image['name'] = 'VesperRuby'
    eyes, face, ink, hair = (Parts() for _ in range(4))
    porcelain(face)
    eyes_and_ink(eyes,ink)
    bob(hair)
    eyes.emit(glb,'IrisScarlet',head,glb.part(mesh,'Portrait'),texture=True)
    face.emit(glb,'PorcelainScarlet',head)
    ink.emit(glb,'LashScarlet',head)
    hair.emit(glb,'HairScarlet',head)
    return {glb.name(p):glb.access[p['indices']]['count']//3 for p in mesh['primitives']}
