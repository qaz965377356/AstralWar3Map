"""Build the scarlet court. All distances are world units, all animation keys ms.
Run from the project root with python3 docs/py/remi_vfx.py.
"""
from math import cos, sin, pi, tau
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from build_spire_regalia import RES, button
from fang_vfx import DEST, Stage, taper
from war3_art_lib import encode_blp1_paletted

WINE = (.29, .006, .045)
DARK = (.033, .009, .073)
RED = (1., .022, .071)
ROSE = (1., .22, .35)
HOT = (1., .83, .69)


def hero_button():
    """Render both native buttons from the same portrait used by the hero and boss."""
    sys.path.insert(0, str(RES.parents[1] / "tools/vfx_studio"))
    from render_preview import BlpCache, parse_mdx_file, render_model_frame
    portrait = parse_mdx_file(RES / "wave/models/Remilia_Portrait.mdx", RES)
    seq = portrait["seqs"][0]
    interval = (seq["start"], seq["end"])
    frame = render_model_frame(portrait, BlpCache(RES), sum(interval) / 2,
                               seq_range=interval, width=320, height=320,
                               ground="black", camera_preset="cams")
    face = frame.crop((40, 0, 280, 240))
    button(RES / "common/icons/BTNH018Hero.blp", face.resize((64, 64), Image.Resampling.LANCZOS))


def paint():
    rng = np.random.default_rng(1807)

    def save(name, alpha, rgb=255):
        pixels = np.empty((*alpha.shape, 4), np.uint8)
        pixels[..., :3] = np.clip(rgb, 0, 255)
        pixels[..., 3] = np.clip(alpha*255 + .5, 0, 255)
        (DEST/'textures'/('Remi'+name+'.blp')).write_bytes(
            encode_blp1_paletted(Image.fromarray(pixels)))

    # Fractal turbulence displaces the backlit edge of the shock and dark ash.
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r, a = np.hypot(x,y), np.arctan2(y,x)
    n = np.zeros_like(r)
    for k in (5, 12, 25, 56, 115):
        for angle in rng.uniform(0, tau, 6):
            n += .21*(5/k)**.49 * np.sin(k*(x*cos(angle)+y*sin(angle))+rng.uniform(0,tau)+2.7*n)
    edge = np.clip((.99-r)*12,0,1)
    smoke = np.clip(1.25-1.4*r+.49*n, 0, 1)
    save('Ash', edge*smoke*(.81+.19*np.sin(12*n+7*r)))
    d = r-.8+.026*n
    rim = np.exp(-(d/.012)**2) + .44*np.exp(-(d/.052)**2)
    fire = (.5+.5*np.cos(103*r+5*n+8*a))**3
    save('Shock', edge*(rim+fire*np.exp(-((d-.03)/.123)**2)*(.46+.34*n)))
    # Lunar maria and a dark, irregular terminator. Shaded material, not a glow.
    ridge = np.clip(.53+.47*np.sin(7*n+4*x)+.14*n, 0, 1)
    light = np.clip(.95+.35*n-.62*ridge+.35*y, 0, 1)
    save('Moon', np.clip((.851-r)*145,0,1),
         np.stack((103+152*light, 4+94*light**3, 33+66*light**2),axis=-1))
    u = .5+.5*x
    v = y+.13*np.sin(7*u)+.049*np.sin(27*u+.6*n)
    fiber = np.exp(-(v/.47)**2)*(.57+.3*np.sin(27*v+3*n))
    for i in range(18):
        fiber += .46*np.exp(-((v+rng.uniform(-.57,.57)+.07*np.sin(i+14*u))/.026)**2)*np.sin(5*u+i)**2
    save('Veil', (fiber+.67*np.exp(-((v+.19)/.071)**2))*np.clip(10*u*(1-u),0,1)*np.clip((1-abs(y))*5,0,1))
    star = np.exp(-r*6)+np.exp(-abs(x*y)*218-r*3.3)
    save('Gleam', edge*star)
    # Astronomical dial: a pentacle with crescent apertures and a fine minute scale.
    ink = Image.new('L',(1024,1024))
    draw = ImageDraw.Draw(ink)

    def at(rad, t):
        return (512+rad*cos(t),512+rad*sin(t))

    for size, width in [(450,5),(439,2),(405,4),(399,2),(318,3),(142,3),(125,5)]:
        draw.ellipse((512-size,512-size,512+size,512+size),outline=240,width=width)
    for i in range(120):
        t = i*tau/120
        draw.line([at(408,t), at(437 if i%5==0 else 422,t)],fill=240,width=5 if i%5==0 else 3)
    for size in (395,378):
        draw.line([at(size,-pi/2+2*i*tau/5) for i in range(6)],fill=255,width=4)
    for i in range(10):
        t = i*tau/10-pi/2
        draw.polygon([at(297,t),at(357,t-.04),at(401,t),at(357,t+.04)], fill=245)
        cx,cy = at(259,t)
        draw.ellipse((cx-24,cy-24,cx+24,cy+24),fill=247)
        draw.ellipse((cx-12,cy-25,cx+30,cy+17),fill=0)
    seal = ink.resize((512,512),Image.Resampling.LANCZOS)
    save('Dial', np.array(seal)/255+.68*np.array(seal.filter(ImageFilter.GaussianBlur(3)))/255)
    # One bat profile is also used to cut the negative space in the command card.
    bat = Image.new('L',(256,256))
    wing = [(128,96),(144,71),(144,102),(175,68),(247,40),(221,73),(214,136),
            (191,121),(171,129),(155,168),(144,159),(128,211)]
    ImageDraw.Draw(bat).polygon(wing+[(256-i,j) for i,j in reversed(wing)], fill=255)
    save('Bat',np.asarray(bat)/255)
    hero_button()
    for key in ['Q','W','E','R','D']:
        glow = np.exp(-2*r*r)*(.89+.18*np.sin(a*12+4*r)+.21*n)
        rgb = np.array([18,5,30])+np.maximum(0,glow[...,None])*np.array([220,23,46])
        if key in ('R','Q'):
            rgb += np.exp(-((r-.64)/.05)**2)[...,None]*[250,125,95]
        tile = Image.fromarray(np.uint8(np.clip(rgb,0,255)))
        pen = ImageDraw.Draw(tile)
        if key=='Q':
            for xx,yy,wh in [(24,55,152),(126,26,93),(114,129,113)]:
                tile.paste('#ffe6ce',(xx,yy),bat.resize((wh,wh)))
        elif key=='D':
            pen.polygon([(127,23),(189,147),(188,181),(162,211),(110,220),(70,185),(66,138)],fill='#ff4460')
            pen.arc((79,102,180,208),80,188,fill='#fff2cd',width=12)
        elif key=='R':
            pen.ellipse((66,66,190,190), fill='#540524',outline='#ff7865',width=8)
            pen.polygon([(128,20),(144,113),(228,128),(143,145),(128,237),(113,145),(23,128),(112,112)],fill='#fff7df')
        else:
            for i in [-1,0,1]:
                points=[(100+44*i,207),(127+40*i,121),(128+93*i,23+54*abs(i)),(151+40*i,128)]
                if key=='W':
                    points=[(256-j,k*.76+26) for k,j in points]
                pen.polygon(points,fill='#ff6075',outline='#ffddbc',width=5)
                pen.line([points[0],points[2]],fill='#fff6ef',width=6)
            if key=='W':
                tile=tile.rotate(26,resample=Image.Resampling.BICUBIC)
        path='PASBTNH018' if key=='D' else 'BTNH018'+key
        button(RES/'common/icons'/(path+'.blp'),tile.resize((64,64),Image.Resampling.LANCZOS))


def stage(name, end, bounds=620):
    return Stage(name,end,bounds,source=False,prefix='H018_')


def sheet(f, bone, tex, rgb, keys, center, size, blend=True, order=1, tilt=0):
    x,y,z = center
    w,h = size
    p = [(x+i*w,y+j*h*cos(tilt),z+j*h*sin(tilt)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    f.add((p,[(0,1,2,3)],[[(0,1),(1,1),(1,0),(0,0)]]),bone,rgb,keys,'Remi'+tex,blend=blend,order=order)


def arc(offset, radius, lift, width, sweep=2.15):
    def point(t):
        a = offset+sweep*t
        r = radius*(.81+.19*t)
        w = width*taper(t)
        return r*cos(a),r*sin(a),25+lift*t, .45*w*cos(a),.45*w*sin(a),w
    return 38, point


def fringe(f,node,paths,keys):
    f.band(paths,node,DARK,keys,1.22,tex='RemiVeil',blend=True,order=2)
    f.band(paths,node,RED,keys,.76,.2,tex='RemiVeil',order=3)
    f.band(paths,node,HOT,keys,.12,.48,tex='RemiVeil',order=4)


def embers(f,rad,stop=256):
    f.sparks('Rubies','Ground',(0,0,26),(HOT,ROSE,WINE),6,stop,117,size=18,life=.41,
             speed=322,gravity=703,area=(rad,rad))
    f.sparks('Cinders','Ground',(0,0,21),(DARK,WINE,DARK),9,stop,49,size=rad*.31,
             life=.49,speed=116,gravity=-51,area=(rad*1.3,rad*1.3))
    f.emitters[-1].update(filter_mode='Blend',tex_id=f.texture('RemiAsh'),
                          scale=(rad*.14,rad*.39,rad*.49),alpha=(155,175,0),priority_plane=1)


def bed(f,rad):
    f.node('Ground')
    sheet(f,'Ground','Ash', DARK, [(0,.9),(113,1),(425,.87),(850,0)], (0,0,15),(1.31*rad,1.31*rad))
    f.node('Rush',scl=[(0,.7,.7,1),(94,1,1,1),(432,1.04,1.04,1)])
    f.pulse('Rush',rad/.8,RED,[(0,1),(127,1),(470,0)],tex='RemiShock',center=(0,0,32))
    f.pulse('Ground',rad*.93,HOT,[(0,.85),(60,1),(255,0)],tex='RemiGleam')
    embers(f,rad)


def flight():
    f=stage('Vesper',1080)
    bed(f,245)
    f.node('Gale',rot=[(0,0,0,0),(260,0,0,109),(630,0,0,205),(980,0,0,269)])
    f.pulse('Gale',245/.8,ROSE,[(0,.85),(410,1),(720,.7),(990,0)],tex='RemiShock',center=(0,0,26))
    fringe(f,'Gale',[arc(i*tau/3,245,82,33,2.01) for i in range(3)],[(0,.76),(201,1),(647,.51),(870,0)])
    # Independent banks, altitude and wing beats; dark silhouettes against the hot rim.
    for i in range(11):
        node='Bat'+str(i)
        a=i*tau/11
        paths=[]
        for ms in range(0,1051,70):
            t=ms/1050
            b=a+(3.3+.4*(i%3))*t
            r=(157+25*(i%4))*(.42+.6*min(1,t*4)+.32*t**6)
            paths.append((ms,r*cos(b),r*sin(b),37+18*(i%4)+38*sin(pi*t)+119*t**6))
        f.node(node,trn=paths,rot=[(ms,15,0,360*i/11+ms*.17) for ms in (0,350,700,1050)],
               scl=[(ms,.75+.35*cos(.033*ms+i),1,1) for ms in range(0,1051,55)])
        size=39+8*(i%3)
        sheet(f,node,'Bat',RED,[(0,.03),(126,.59),(720,.53),(952,0)],(0,0,-1),
              (size*1.08,size*1.12),blend=False,order=4)
        sheet(f,node,'Bat',DARK,[(0,.1),(117,1),(763,1),(1003,0)],(0,0,0),(size,size),order=5)
    f.write()


def dash():
    f=stage('CrimsonStep',680,740)
    f.node('Trace')
    sheet(f,'Trace','Ash',DARK,[(0,1),(155,1),(612,0)],(300,0,19),(300,130))
    f.node('Silk',scl=[(0,1,1,.75),(105,1,1,1),(460,1,.06,.11)])
    def streak(i):
        def point(t):
            a=5*t+i*pi
            return 600*t,69*sin(a)*taper(t),61+40*cos(a),0,30*taper(t),24*taper(t)
        return 33,point
    fringe(f,'Silk',[streak(0),streak(1)],[(0,.9),(46,1),(265,.74),(470,0)])
    f.band([(10,lambda t:(600*t,0,59,0,20*taper(t),11*taper(t)))],'Trace',HOT,
           [(0,1),(115,1),(353,0)],tex='RemiVeil')
    f.node('Arrival',trn=[(0,0,0,49),(115,534,0,49),(160,600,0,49)])
    f.sparks('Bats','Arrival',(0,0,0),(DARK,WINE,DARK),1,217,76,size=39,life=.41,
             area=(30,87),speed=232,gravity=193)
    f.emitters[-1].update(filter_mode='Blend',tex_id=f.texture('RemiBat'))
    f.pulse('Arrival',143,HOT,[(0,1),(186,1),(485,0)],tex='RemiGleam',center=(0,0,0))
    f.write()


def dial(hostile=False):
    # Owned by the telegraph, which releases it at the actual contact frame.
    f=stage('Warning' if hostile else 'Omen',2100)
    f.node('Ground')
    keys=[(0,.84),(140,1),(1820,1),(2050,0)]
    sheet(f,'Ground','Ash',WINE,keys,(0,0,13),(401,401))
    f.node('Spin',rot=[(0,0,0,0),(920,0,0,45),(2100,0,0,161)])
    f.pulse('Spin',300*512/450,RED if hostile else (1,.52,.64),keys,tex='RemiDial',
            center=(0,0,28),opacity=.18 if hostile else 1)
    if hostile:
        f.pulse('Ground',375,RED,keys,tex='RemiShock',center=(0,0,29),opacity=.68)
        # Boss only: inward teeth and a second pulse at the actual danger boundary.
        # Boss AI maps the last contracting frame (1800 ms) to the individual hit delay.
        f.node('Countdown',scl=[(0,1),(900,.67,.67,1),(1560,.30,.30,1),(1800,.025,.025,1)])
        f.pulse('Countdown',375,HOT,[(0,.38),(1030,.62),(1640,.98),(1800,1),(1850,0)],
                tex='RemiShock',center=(0,0,32),opacity=.77)
        f.node('Teeth',scl=[(0,.97,.97,1),(708,.9,.9,1),(1440,.98,.98,1),(1800,1)])
        def tooth(i):
            a = i*tau/12
            def at(t):
                r = 300-52*t
                w = 21*(1-t)
                return r*cos(a), r*sin(a), 34, -sin(a)*w,cos(a)*w,0
            return 3,at
        f.band([tooth(i) for i in range(12)],'Teeth',HOT,keys,tex='SessSoft',solid=True,order=6)
        f.pulse('Ground',375,ROSE,[(0,.1),(610,.93),(830,.11),(1350,1),(1510,.21),(1900,1),(2080,0)],
                tex='RemiShock',center=(0,0,33),opacity=.87)
    else:
        f.pulse('Ground',375,(.72,.079,.24),keys,tex='RemiShock',center=(0,0,29))
    f.write()


def thorns():
    f=stage('Briar',880)
    bed(f,270)
    rng=np.random.default_rng(180)
    # Triangular facets in three sweeps. Each tip leans outwards from the epicentre.
    for j,(n,rad) in enumerate([(7,54),(14,131),(23,216)]):
        node='Thorns'+str(j)
        delay=j*31
        f.node(node,scl=[(0,.98,.98,.016),(delay+12,1,1,.11),(delay+91,1,1,1.07),
                         (delay+168,1,1,1),(delay+433,1,1,.59),(delay+589,1,1,.008)])
        paths=[]
        for i in range(n):
            a=i*tau/n+.6*j+rng.uniform(-.08,.08)
            h=rng.uniform(143,278)*(1.2-.18*j)
            def tip(t,a=a,h=h,rad=rad):
                w=(1-t)**.77*17
                r=rad+t*(rad*.185+10)
                return cos(a)*r,sin(a)*r,10+h*t,-w*sin(a),w*cos(a),.5*w
            paths.append((5,tip))
        keys=[(0,.4),(68,1),(339,1),(610,0)]
        for color,w,s,o in [(DARK,1.2,0,1),(WINE,1,0,2),(RED,.61,.35,3),(HOT,.075,.74,4)]:
            f.band(paths,node,color,keys,w,s,tex='SessSoft',solid=True,blend=o<3,order=o)
    f.write()


def eclipse():
    f=stage('Eclipse',1000,710)
    f.node('Rise',trn=[(0,0,0,49),(275,0,24,268),(668,0,45,314),(895,0,0,58),(974,0,0,19)],
           scl=[(0,.23,.23,.23),(240,.86,.86,.86),(639,1,1,1),(845,.54,.54,.54),(946,.02,.02,.02)])
    keys=[(0,.4),(126,1),(781,1),(950,0)]
    sheet(f,'Rise','Moon',(1,1,1),keys,(0,0,0),(144,144),tilt=.62)
    sheet(f,'Rise','Shock',ROSE,keys,(0,0,0),(153,153),blend=False,order=3,tilt=.62)
    # Scalloped membranes between the ribs of both wings. Fold inwards before impact.
    f.node('Mantle',scl=[(0,.04,.28,.11),(204,.45,.6,.77),(424,1,1,1),(711,.95,1,.94),(943,.09,.17,.19)],
           trn=[(0,0,0,0),(733,0,0,0),(960,0,0,-25)])
    for side in (-1,1):
        def membrane(t):
            arch=sin(t*pi)
            x=side*(53+368*t)
            upper=262+267*t+69*arch
            lower=upper-(1-t)**.55*(255+116*t-124*abs(sin(t*pi*4))**.69)
            return x,57+61*arch,(upper+lower)*.5,0,-18,(upper-lower)*.5
        path=[(72,membrane)]
        f.band(path,'Mantle',DARK,keys,tex='SessSoft',solid=True,blend=True,order=2)
        f.band(path,'Mantle',(.55,.013,.115),keys,tex='RemiVeil',order=3)
        f.band(path,'Mantle',ROSE,keys,.33,.77,opacity=.76,tex='RemiVeil',order=4)
        f.band(path,'Mantle',RED,keys,.036,.96,tex='SessSoft',solid=True,order=4)
        f.band(path,'Mantle',ROSE,keys,.033,-.96,tex='SessSoft',solid=True,order=4)
        def rib(i):
            x,y,z,_,_,h=membrane(i/4)
            return 20,lambda t: (side*176*(1-t)+x*t,109*(1-t)+(y+18)*t,
                                  378*(1-t)+(z-h)*t+35*sin(t*pi),13*taper(t),0,0)
        f.band([rib(i) for i in range(4)],'Mantle',ROSE,keys,tex='RemiVeil',order=4)
    f.node('Gather',rot=[(0,0,0,15),(425,0,0,150),(735,0,0,260),(946,0,0,391)],
           scl=[(0,1,1,.11),(409,1,1,.67),(681,.74,.74,1),(943,.03,.03,.39)])
    fringe(f,'Gather',[arc(i*tau/4,370,270,31,2.58) for i in range(4)],keys)
    f.sparks('Flare','Rise',(0,0,0),(HOT,ROSE,WINE),15,589,81,life=.33,speed=243,gravity=518,
             size=24,area=(185,74))
    f.write()


def judgement():
    f=stage('Coronation',1360,900)
    bed(f,380)
    f.node('Sun',scl=[(0,.21,.21,.27),(82,1.05,1.05,1.03),(193,.82,.82,.97),
                       (318,.53,.53,.91),(593,.01,.01,1)])
    keys=[(0,1),(188,1),(403,.77),(610,0)]
    # A column in crossed planes; three discontinuous ink scythes climb against it.
    for i in range(3):
        a=i*pi/3
        def column(t):
            w=99+115*(1-t)**6+32*sin(18*t+i)*t
            return 0,0,t*694,w*cos(a),w*sin(a),0
        path=[(34,column)]
        for color,width in [(RED,1.81),(ROSE,.96),(HOT,.42)]:
            f.band(path,'Sun',color,keys,width,tex='RemiVeil',order=4)
    f.pulse('Ground',523,RED,keys,tex='RemiGleam',center=(0,0,44),opacity=1)
    # Fine radial streaks lose light before the column contracts.
    def starburst(i):
        a = tau*(i + .14*sin(16*i))/39
        rad = 234+140*abs(sin(5*i))
        def ray(t):
            r = t*rad
            w = (4+9*abs(sin(i*13)))*taper(t)
            return r*cos(a),r*sin(a),32+t**3*(48+119*abs(cos(i))),w*sin(a),-w*cos(a),.6*w
        return 13,ray
    f.band([starburst(i) for i in range(39)], 'Ground', ROSE,
           [(0,.69),(80,1),(320,0)],tex='RemiVeil',order=4)
    f.node('Halo',rot=[(0,0,0,0),(207,0,0,-94),(569,0,0,-204),(991,0,0,-247)],
           scl=[(0,.39,.39,.03),(184,1,1,.78),(401,1.02,1.02,1.06),(943,1.09,1.09,1.25)])
    paths=[arc(i*tau/3,369,191,56,1.99) for i in range(3)]
    crest=[(0,.54),(145,1),(416,.96),(814,0)]
    f.band(paths,'Halo',DARK,crest,tex='SessSoft',solid=True,blend=True,order=5)
    f.band(paths,'Halo',RED,crest,.58,-.53,tex='RemiVeil',order=6)
    f.band(paths,'Halo',HOT,crest,.04,.97,tex='SessSoft',solid=True,order=7)
    for i in (0,1):
        def ray(j):
            a=j*tau/14+i*.17
            r=287+(j*79%107)
            return 12,lambda t: (r*t*cos(a),r*t*sin(a),42+t*(16+i*117),
                                 15*taper(t)*sin(a),-15*taper(t)*cos(a),0)
        f.band([ray(j) for j in range(14)],'Ground',HOT if not i else RED,
               [(0,1),(109,1),(267,0)],tex='RemiVeil',order=4)
    f.sparks('FallingStars','Ground',(0,0,46),(HOT,ROSE,RED),23,403,143,life=.79,
             speed=531,spread=56,gravity=1178,area=(379,379),tail=True)
    sheet(f,'Ground','Ash',DARK,[(0,.25),(263,.94),(715,.81),(1320,0)],(0,0,19),(496,496))
    f.write()


if __name__=='__main__':
    if "--hero-icon" in sys.argv:
        hero_button()
        sys.exit(0)
    paint()
    flight()
    dash()
    dial()
    dial(hostile=True)
    thorns()
    eclipse()
    judgement()
