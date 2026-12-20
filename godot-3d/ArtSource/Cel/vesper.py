"""Sculpt and groom the supplied Vesper model in its own bind space (Y up, +Z front).

The body and wings are cut by regalia.fit against the same skeleton.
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


# Sections in metres. A sloping jaw and a flatter, longer cheek below the eyes.
# The front depth and temple are independent to keep the far eye in a 3/4 view.
Y = [1.770,1.777,1.790,1.809,1.834,1.863,1.895,1.930,1.973,2.015,2.044,2.063,2.070]
RADIUS, FORE, CENTER, BACK = [PchipInterpolator(Y, v) for v in (
    [.005,.026,.048,.075,.101,.117,.124,.129,.127,.114,.085,.048,.004],
    [.084,.102,.114,.126,.131,.130,.124,.127,.120,.100,.074,.038,.009],
    [.077,.066,.050,.037,.021,.011,.002,-.004,-.010,-.009,-.003,.005,.007],
    [.074,.032,-.021,-.071,-.118,-.144,-.162,-.164,-.151,-.135,-.092,-.038,.004])]


def bell(x,y,w,h):
    return np.exp(-((x/w)**2+(y/h)**2))


def surface(x,y):
    c = np.sqrt(np.maximum(0., 1.-(x/RADIUS(y))**2))
    # Blend into circular temples with a slightly flatter central facial plane.
    z = CENTER(y) + (FORE(y)-CENTER(y))*c*(1.+.29*(1.-c*c))
    z += .013*bell(x,y-1.851,.010,.010)+.008*bell(x,y-1.862,.012,.034)
    z -= .0041*bell(np.abs(x)-.052,y-1.886,.030,.018)
    z += .0044*bell(np.abs(x)-.059,y-1.850,.028,.021)
    z += .0037*bell(x,y-1.816,.019,.007)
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
               (.39*bell(np.abs(x)-.064,y-1.850,.034,.015)*smooth(.016,.085,z))[...,None])
    tint = mix(tint, linear('d4768c'), (.58*smooth(1.902,1.979,y))[...,None])
    tint = mix(tint,linear('f4989c'),(.51*bell(x,y-1.852,.008,.006))[...,None])
    tint = mix(tint,linear('f78c93'),(.54*bell(x,y-1.816,.020,.006))[...,None])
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
            x = side*(.019+.066*t)
            base = 1.876+.014*t
            return x,base+.015*curve**.83+.001,base-.0138*curve**.71
        t,v = np.meshgrid(np.linspace(0.,1.,49),np.linspace(0.,1.,14))
        x,high,low = arc(t)
        y = mix(low,high,v)
        z = surface(x,y)+.0012+.0043*np.sin(np.pi*v)*np.sin(np.pi*t)
        u = .5 + (x-side*.0495)/.072
        uv = np.stack([u, .5-(y-1.886)/.085],-1)
        eyes.grid(np.stack([x,y,z],-1),1.,uv=uv,flip=side<0)
        t = np.linspace(0,1,49)
        x,high,low = arc(t)
        line(x, high+.0009,.001+.0063*np.sin(pi*t*.75)**.94,'290b25',.0043)
        line(x, low-.0001,.00042+.0013*t**2,'84374b',.0022)
        # A fold of warm shadow, then three differently pitched lash flicks.
        line(x,high+.008+.0021*t,.0015*np.sin(pi*t),'af5563',.002)
        for root,reach,rise,width in ((.70,.032,.006,.0067),(.84,.018,.014,.0036),(.72,.012,.011,.0022),(.62,.008,.010,.0019)):
            x0,y0,_ = arc(root)
            line(x0+side*reach*t,y0+rise*t-.0042*np.sin(pi*t),
                 width*(1.-t**1.68),'2b1029',.005)
        line(side*(.017+.065*t),1.909+.013*t+.009*np.sin(pi*t),
             .0041*(1.-t**2.5),'584174',.003)
        # Fine cheek strokes under each outer corner.
        for j in range(3):
            line(side*(.058+j*.006+.003*t),1.847+.004*t+.001*j,.00076*np.sin(pi*t),'f0979b',.0014)
    u = np.linspace(-1.,1.,57)
    y = 1.816+.0039*u*u+.0021*u+.00065*np.cos(pi*u*2)
    line(.023*u, y, .0027*(1.-u**4), '791630',.0021)
    line(.008*u, 1.810-.00095*(1.-u*u),.0013*(1.-u**2),'fff6e9',.0013)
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
        tip = 1.711+.026*cos(3*a)+.027*sin(7*a+.6)
        lock([p(.114,2.053),p(.177,1.944,.01,1.17),p(.210,1.802,.09,1.08),
              p(.209+.035*sin(i*2.2),tip,-.12,1.04)],.040+.003*(i%3),.022,angle,16*sin(i),
             tint='b3c6e8',shade='51456d',skew=-.62)
    for sign in (-1,1):
        def side(points,width,depth,yaw,twist,**kw):
            lock([(sign*x,y,z) for x,y,z in points],width,depth,sign*yaw,sign*twist,**kw)
        offset=.010*sign
        side([(.071,2.046,.078),(.136,1.948,.119),(.164,1.823,.102),(.112,1.758+offset,.125)],
             .037,.021,53,26,skew=-1.1)
        side([(.113,2.021,.055),(.180,1.934,.073),(.151,1.785,.113),(.234,1.797+offset,.078)],
             .032,.021,63,-17,tint='a4a6e1')
        side([(.069,2.010,.098),(.129,1.929,.154),(.082,1.824,.113),(.138,1.786-offset,.138)],
             .023,.013,31,24,tint='b8c6fb',skew=-1.2)
        side([(.087,1.956,.108),(.112,1.920,.132),(.164,1.835,.136),(.095,1.801+offset,.134)],
             .005,.004,33,9,slender=True,tint='c6d2ff')
        side([(.131,1.997,.042),(.184,1.948,.062),(.213,1.795,-.006),(.180,1.727+offset,.028)],
             .009,.005,72,-12,slender=True,shade='595486')
        side([(.110,1.984,.051),(.191,1.918,.044),(.183,1.785,.023),(.233,1.799-offset,-.008)],
             .006,.0035,64,-24,slender=True,tint='a5a5de')
        for j in range(4):
            side([(.092,2.018,.07),(.151+j*.013,1.93,.093-j*.02),
                  (.130+j*.013,1.785-.009*j,.076-j*.034),
                  (.193+j*.021,1.811-.014*j,.095-j*.046)],
                 .021-j*.002,.009,50+j*10,46,tint='cbd9ff',shade='575382')
    # An untidy, asymmetric fringe with gaps directly above both eyes.
    for points,w,d,angle in [
        ([(-.077,2.044,.085),(-.127,1.966,.130),(-.104,1.905,.120),(-.093,1.855,.119)],.027,.021,-39),
        ([(-.052,2.037,.115),(-.062,1.939,.171),(-.122,1.922,.102),(-.111,1.868,.124)],.030,.019,-24),
        ([(-.036,2.038,.116),(-.087,1.963,.154),(-.056,1.941,.156),(-.043,1.910,.139)],.024,.017,-15),
        ([(.080,2.040,.091),(.127,1.976,.112),(.118,1.918,.096),(.086,1.864,.139)],.027,.018,38),
        ([(.050,2.043,.110),(.067,1.976,.169),(.116,1.947,.114),(.103,1.892,.137)],.023,.016,28),
        ([(.021,2.043,.130),(.089,1.967,.172),(.022,1.930,.155),(.066,1.913,.152)],.030,.015,18),
        ([(.002,2.039,.142),(.044,1.981,.183),(.026,1.947,.166),(.067,1.922,.142)],.023,.014,9),
        ([(-.033,2.058,.133),(-.065,1.978,.189),(-.017,1.940,.169),(-.050,1.908,.149)],.029,.018,-12),
        ([(-.007,2.050,.128),(-.040,1.984,.193),(.011,1.937,.179),(-.010,1.882,.154)],.020,.014,-3)]:
        lock(points,w,d,angle,14.,tint='b9c6f4',skew=-.78)
    for x,dx in ((-.081,.023),(-.013,.037),(.053,-.021)):
        lock([(x,2.024,.145),(x+dx,1.987,.204),(x-dx*.66,1.941,.170),(x+dx,1.904,.159)],
             .0039,.0028,x*350.,-25.,tint='ced8ff',slender=True)


def tailor(glb):
    import regalia
    mesh, = glb.doc['meshes']
    assert mesh['name']=='Scarlet'
    head = glb.doc['skins'][0]['joints'].index(glb.bones()['Bone20'])
    regalia.fit(glb)
    image = glb.doc['images'][1]
    glb.block(image['bufferView'], ruby())
    image['name'] = 'VesperRuby'
    eyes, face, ink, hair = (Parts() for _ in range(4))
    porcelain(face)
    eyes_and_ink(eyes,ink)
    bob(hair)
    # Scale around the head pivot, including the iris and facial ink. Keep
    # enough forehead clearance for a low, scalloped brim.
    for part in (eyes,face,ink,hair):
        for p,n,*_ in part.xyzn:
            stretch = np.array([1.115,1.054,1.062])
            p[:] = (p-[0,1.774,0])*stretch+[0,1.774,0]
            n[:] = unit(n/stretch)
    eyes.emit(glb,'IrisScarlet',head,glb.part(mesh,'Portrait'),texture=True)
    face.emit(glb,'PorcelainScarlet',head)
    ink.emit(glb,'LashScarlet',head)
    hair.emit(glb,'HairScarlet',head)
    return {glb.name(p):glb.access[p['indices']]['count']//3 for p in mesh['primitives']}
