"""H005 / H006. Authored knot surfaces for the visor, wyrm, armour and pinions."""
from math import pi, sin, cos, tau

import numpy as np
from founders_sculpt import Cage, SIDES, body, wings, arms, uv


class DragonCage(Cage):
    # Spend the section budget on the face, overlapping scales and wing silhouette.
    def loft(self, part, tile, bone, rows, n=12):
        if part in ("Arms", "Greaves", "Suit"):
            n = min(n, 10 if part == "Suit" else 8)
        super().loft(part, tile, bone, rows, n)


def enamel(h, i, u, v):
    """Straight RGB atlas. Independent fluted metal, scale mail, sail and iris islands."""
    dark = np.array([14, 14, 31])
    red = np.array([152, 22, 37] if h == 5 else [115, 19, 49])
    brass = np.array([244, 150, 52])
    def band(x, w):
        return np.exp(-(x/w)**2)[..., None]
    def tint(c, x):
        return np.asarray(c)*x[..., None]
    # UV padding duplicates the seam, including the final line of gold piping.
    u, v = [np.clip((x-.06)/.88, 0, 1) for x in (u,v)]
    a = np.cos(tau*u)
    edge = np.abs(2*u-1)
    spec = band(v-.23+.1*a,.035)
    if i == 14:
        return dark + band(v-.54,.32)*[104,36,41] + band(v-.57,.04)*[42,15,2]
    if i == 6:  # hot iris with a recessed vertical pupil
        return [255,96,2] + band(v-.55,.34)*[0,150,80] - band(u-.5,.058)*[224,214,75]
    if i == 7:
        # Membrane veins converge at the wrist, with incandescent scalloped edges.
        veins = np.sin((u + .025*np.sin(9*v+7*u))*pi*6)
        rim = v-.92+.08*np.sin(pi*u)
        return (dark + tint([188,23,20], (1-edge**2)*(.45+.65*v))
                + band(veins,.19)*[48,9,4] + band(rim,.034)*[255,97,12]
                + band(rim+.072,.011)*[232,56,3])
    if i in (0,1,9,15):
        rows = 4 if i==15 else 6
        y = v*rows
        x = ((u*(5 if i == 15 else 10)+.5*np.floor(y))%1)*2-1
        d = y%1-.95+.37*x*x
        base = (dark+[21,17,26]) if i==0 else red
        color = tint(base,.5+.55*(1-x*x)+.25*(y%1)) + band(d+.10,.075)*[55,32,25]
        color *= 1-.72*band(d,.06)
        if i in (9,15):
            cut = v-.82+.13*abs(np.sin(pi*u*4))
            color = np.where((cut>0)[...,None],dark+band(cut-.09,.04)*[72,22,18],color)
            color += (band(cut,.028)+band(cut-.13,.018))*brass
        return color+spec*[53,39,25]
    base = {2:[44,30,49],3:brass,4:[255,224,171],5:[255,72,6],
            8:[44,41,65],10:red,11:[87,18,32],12:[239,193,106],13:[255,212,57]}[i]
    fac = .68+.23*np.cos(tau*4*u)+.22*np.sin(6*v+a)+.18*(1-v)
    return tint(base,fac)+spec*[120,102,79]+band(u-.43-.13*v,.025)*[100,71,35]


def sculpt_dragon(h, f, ids, detail):
    c = DragonCage(ids,detail)
    body(c,h,f)
    beast = h==6
    if beast:
        wings(c,h,f)
        arms(c,h,f)
    x,_,z = f.head

    def crest(tile, rows, bone="Head", axis=(0,1,0), n=7):
        c.sweep("Crown",tile,bone,[(x+a,b,z+d,w,r) for a,b,d,w,r in rows],axis,n)

    c.loft("Crown",1 if beast else 8,"Head",[
        (x-3,0,z+13,.4,.6),(x-2,0,z+11,8,8),(x-1,0,z+7,11,11),
        (x,0,z+2,11,11.5),(x,0,z-4,10,10),(x+1,0,z-10,7,7),
        (x,0,z-12,3,4)],16)
    if beast:
        # Jaw pivots at (28,0,78), mouth socket is (47,0,81).
        crest(1,[(1,0,1,10,7),(10,0,0,9,6),(17,0,-2,6,4),
                 (22,0,-1,7,4.6),(25,0,-2,5,3),(26,0,-2,.1,.1)],n=12)
        crest(2,[(0,0,-6,9,5),(11,0,-9,8,4),(21,0,-10,6,3),
                 (25,0,-8,.1,.1)],"Jaw",n=10)
        crest(5,[(4,0,-6,6,2),(14,0,-7,6,1.3),(23,0,-7,.1,.1)],"Jaw")
    else:
        # Cheek lames frame a dark face opening. Keel ends beneath the chin.
        crest(3,[(-10,0,8,.1,.1),(-2,0,15,2,1),(7,0,11,3,1.8),
                 (12,0,4,1.7,2),(14,0,-4,1.1,1.3),(10,0,-13,.1,.1)])
        c.gem("Crown","Head",x+11,0,z+7,2.8)
    for s,k in SIDES:
        def ridge(tile, rows, **kwargs):
            crest(tile,[(a,b*s,d,w,r) for a,b,d,w,r in rows],**kwargs)
        # Tapered horns with a darker root and second, swept cheek spur.
        ridge(3,[(0,7,6,4,4),(-4,11,10,4.5,4),(-11,15,13,3,3),
                 (-18,17,19,1.9,2),(-21,16,27,.06,.06)])
        ridge(2,[(1,7,5,4,5),(-3,11,9,5,5),(-7,14,12,3,3)])
        ridge(3,[(4,8,-5,2,3),(-4,13,-2,2,3),(-17,15,4,.05,.05)])
        ridge(10,[(0,8,1,3,4),(-10,12,3,3,4),(-24,13,10,.08,.08)],bone="Train"+k)
        if beast:
            ridge(3,[(19,4,1,.2,.3),(10,8,4,2.5,2.6),(3,11,8,2.6,3),(-8,13,12,.1,.1)])
            ridge(2,[(15,7,0,.1,.1),(9,9,1,2,3),(1,10,5,.3,.1)])
            ridge(6,[(15,8,0,.1,.1),(10,11.2,1,2.3,2.3),(4,12.2,4,.1,.1)])
            ridge(0,[(25,3,0,.1,.1),(23,4,1,1.1,1.3),(20,5,2,.1,.2)])
            for i in range(4):
                a,b=21-3.4*i,5.3+.9*i
                ridge(4,[(a,b,-3,1.4,1.4),(a-.7,b,-5,1.1,1.1),
                         (a-1,b,-10 if i==0 else -7,.05,.05)], n=5)
            ridge(4,[(16,7,-10,1.7,1.6),(17,7,-5,.05,.05)],bone="Jaw")
            c.parts["Fire"].glow(x+11,12*s,z+1,4.7,"Head")
        else:
            ridge(10,[(11,0,4,2,2),(9,7,6,2.9,3),(2,12,9,2,3),(-9,15,14,.1,.1)],axis=(0,0,1))
            ridge(3,[(12,0,2,.6,1),(10,7,4,.9,1),(4,12,7,.3,.2)],axis=(0,0,1))
            ridge(13,[(12,0,0,.2,.1),(11,5,1,1.3,1),(6,10,3,.1,.1)],axis=(0,0,1))
            ridge(10,[(11,1,-11,.2,.3),(11,5,-6,2.8,1.6),(6,10,-2,2.5,2),(-6,12,1,.1,.1)],axis=(0,0,1))
            for j in range(3):
                ridge(3,[(12,1,-4-j*2,.1,.1),(11.5,5,-2-j*2,.5,.6),
                         (8,9,-1-j*2,.1,.1)],axis=(0,0,1),n=5)
            c.parts["Fire"].glow(x+12,5*s,z+1,4,"Head")

        # Rearward swept overlapping shoulder scales and raised pectoral plates.
        a=f.shoulder
        p=9 if beast else 0
        w=f.chest+5
        for i in range(3):
            y=s*(w+2*i)
            b=a+5-i*3
            c.sweep("Arms",3 if i==1 else 8,"Pad"+k,[
                (p+8,y,b-5,2,1),(p+3,y,b,6,3),(p-6,y+s*3,b+3,5,2.4),
                (p-18,y+s*(6+i*2),b+12-i*3,.08,.08)],n=6)
            c.sweep("Suit",10 if i==0 else 8,"Chest",[
                (p+5,s*14,a-i*4,1,1),(p+10,s*9,a-2-i*4,3.4,2.2),
                (p+12,s*4,a-5-i*4,2.5,2),(p+10,0,a-9-i*4,.1,.1)],(0,0,1),6)
        # Articulated vambrace, flared knee cop and sabaton. Leave joint rings free.
        for part,bone,xx,yy,zz in [
                ("Arms","LowerArm"+k,p,s*(w-2),a-22),
                ("Greaves","Calf"+k,0,s*f.stride*.89,(f.hip+8)/2-4)]:
            for j in (0,1):
                height = zz-4*j
                c.loft(part,8 if j else 3,bone,[
                    (xx,yy,height+3,6,6),(xx,yy,height+2,8-j,8-j),
                    (xx,yy,height+.5,8-j,8-j),(xx,yy,height-3,6-j,6-j)],8)
            c.sweep(part,10,bone,[(xx+4,yy,zz+11,.1,.1),
                (xx+8,yy,zz+3,5,2),(xx+7,yy,zz-3,3,1.5),(xx+4,yy,zz-10,.1,.1)],n=6)
            c.gem(part,bone,xx+9,yy,zz+2,2)
        for j in (-1,0,1):
            y=s*f.stride
            c.sweep("Greaves",4 if beast else 3,"Foot"+k,[
                (5,y+j*2,6,1,1),(10,y+j*3,4,2,2),
                (16-abs(j)*2,y+j*4,1,.1,.1)],n=6)
        if beast:
            for j in (0,1):
                c.sweep("Mantle",3 if j else 10,"Tip",[
                    (-80,10,25,2,2),(-94,18+5*s,30+j*2,4,2),
                    (-104,21+8*s,34+j*2,3,1.5),(-116,21+12*s,36,.1,.1)],n=6)
            # Secondary spur and knuckle over the membrane hinge.
            c.sweep("Mantle",3,"Wing"+k,[(-9,39*s,116,3,3),
                    (-11,45*s,121,4,3),(-17,58*s,136,.1,.1)],n=8)
        if not beast:
            # Folded vanes keep the human shoulders narrow beside the open wyrm wings.
            for i in range(4):
                b=a+7-i*5
                for tile,dy,r in [(10,0,5),(3,3,1.1)]:
                    c.sweep("Mantle",tile,"Wing"+k,[
                        (-5,s*9,b-8,2,1),(-15,s*(13+dy),b,r,2),
                        (-30,s*(15+dy+i*2),b+6-i*3,r*.75,1.4),
                        (-46+i*3,s*(19+i*3),b+6-i*5,.1,.1)],n=6)
    if not beast:
        # Raised centre, swept shoulders and a split ember inlay on both faces.
        def edge(tile,rows):
            c.sweep("Steel",tile,"MainSword",[(x,y-18,z+51,w,r) for x,y,z,w,r in rows],n=6)
        edge(2,[(-12,0,0,2,2),(11,0,0,2,2)])
        edge(3,[(-15,0,0,.1,.1),(-11,0,0,3,3),(-8,0,0,1,1)])
        edge(4,[(8,0,0,1,4),(17,0,0,2.6,8),(27,0,0,2,5),(55,0,1,1.1,4),(72,0,6,.1,.1)])
        edge(8,[(7,0,0,3,4),(18,0,0,3.3,6),(24,0,0,2.8,4),(64,0,3,.1,.1)])
        for s,_ in SIDES:
            edge(3,[(21,0,14*s,.1,.1),(10,0,8*s,3,2),(8,0,0,4,4)])
            edge(5,[(9,3*s,0,.1,.1),(18,3*s,0,1,2),(52,s,2,.1,.1)])
    return c
