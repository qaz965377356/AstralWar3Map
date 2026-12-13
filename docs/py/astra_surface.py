"""Loft a bespoke dragon from the three calibrated drawings. No imported body or rig.
All profiles use pixel distances on Turnaround.png, with y relative to the midline.
X points towards the nose, Y to her left and v down from the top of the sheet.
"""
from math import pi, tau, sin, cos
import numpy as np

FRONT, BACK, SIDE, FACE, LIGHT, SILK, HAIR, SATIN, LEGS = range(9)
PANELS = [(239,0,471,464),(1086,0,1686,887),(704,0,1164,887)]
LEG_BOX = (291,391,419,855)
NAMES = ["Front","Back","Profile","Face","Starlight","SilkGown","SilverLocks","WingSilk","Stockings"]
BONES = ["Root","Pelvis","Waist","Ribcage","Head","Mantle","Arm.L","Forearm.L",
         "Arm.R","Forearm.R","Thigh.L","Shin.L","Thigh.R","Shin.R","Wing.L","Wing.R",
         "Train","Locks"]+[f"Tail.{i}" for i in range(5)]


def world(x,y,v):
    return (.145*x,.145*y,.145*(841-v))


def atlas(panel,u,v):
    if panel >= FACE and panel != LEGS:
        return u,v
    x,y,w,h = LEG_BOX if panel == LEGS else PANELS[panel]
    return (u-x)/(w-x), (v-y)/(h-y)


def sample(path):
    a = np.array(path,dtype=float)
    padded = np.vstack([a[0],a,a[-1]])
    mid = (9*(a[1:]+a[:-1])-padded[:-3]-padded[3:])/16
    return np.vstack([np.stack([a[:-1],mid],1).reshape(-1,a.shape[1]),a[-1]])


class Surface:
    def __init__(self, panel):
        self.points,self.faces,self.tex,self.groups = [],[],[],[]
        self.panel = panel

    def patch(self,rows):
        width = len(rows[0])
        start = len(self.points)
        uv = []
        for j,row in enumerate(rows):
            for i,(p,b,u,v) in enumerate(row):
                k = len(self.points)
                self.points.append(world(*p))
                self.groups.append(b)
                uv.append(atlas(self.panel,u,v))
                if i and j:
                    quad = (k-width-1,k-width,k,k-1)
                    self.faces.append(quad)
                    self.tex.append([uv[t-start] for t in quad])

    def part(self):
        return dict(geo=(self.points,self.faces,self.tex),material_id=self.panel,
                    vert_groups=self.groups,matrix_groups=[[i] for i in range(len(BONES))])

    def tube(self,path,bone,paint,n=6,rounding=False):
        """Sweep a section along its transported normal frame. UVs follow the centreline."""
        rows = []
        path = sample(path) if rounding else np.array(path,dtype=float)
        axis = np.array([0.,1.,0.])
        for i,(x,y,v,r) in enumerate(path):
            d = path[min(i+1,len(path)-1),:3]-path[max(0,i-1),:3]
            d /= np.linalg.norm(d)
            if abs(axis@d)>.98:
                axis = np.array([1.,0.,0.])
            side = np.cross(axis,d)
            side /= np.linalg.norm(side)
            axis = np.cross(d,side)
            row = []
            for a in np.linspace(0,tau,n+1):
                p = (x,y,v)+max(.1,r)*(cos(a)*axis+sin(a)*side)
                b = bone[i] if isinstance(bone,list) else bone
                row.append((p,b,*paint(*p,i/(len(path)-1),a)))
            rows.append(row)
        self.patch(rows)


def sculpt():
    front,back,side,face,light,silk,hair,satin,legs = sheets = [Surface(i) for i in range(len(NAMES))]
    # Centre, half-width and the two depth extrema are measured independently.
    def body(profiles, paint, n=14, surface=front, deform=None, seam=-pi):
        rows = []
        for j,(v,cy,ry,near,far,bone) in enumerate(profiles):
            row = []
            for a in np.linspace(seam,seam+tau,n+1):
                y = cy+ry*sin(a)
                x = (near+far+(near-far)*cos(a))/2
                p = (x,y,v) if not deform else deform(x,y,v,a)
                row.append((p,bone,*paint(*p,j,a)))
            rows.append(row)
        surface.patch(rows)

    def dress(x,y,v,j,a):
        return 355+y*.96,v

    def skin(x,y,v,j,a):
        return .001,.18

    # Skull, cheeks, tapered jaw and forward nasal ridge. Side cheeks share a clear
    # margin of the face map so lashes cannot smear across the temples.
    head = [(62,4,3,-10),(70,30,28,-31),(78,40,40,-39),(96,43,47,-45),
            (111,40,46,-39),(121,37.5,45,-37),(129,36,46,-32),(135,33.6,47,-26),
            (140,30.6,46,-20),(146,25,46.6,-13),(152,17,43.6,0),(158,7,40,16),(161,1,37,30)]
    rows = []
    for v,r,x1,x0 in head:
        row = []
        for a in np.linspace(-pi/2,pi/2,15):
            y = r*sin(a)
            x = (x1+x0+(x1-x0)*cos(a))/2
            if cos(a)>0:
                x += 3.6*max(0,1-abs(y)/9)*max(0,1-abs(v-135)/12)
                x += 2.6*sin(2*a)**2
            u = .5+max(-.496,min(.496,y/70))
            vv = max(.01,min(.99,.45+(v-122.5)/83))
            if abs(y)>37:
                u = .002 if y<0 else .998
            row.append(((x,y,v),4,u,vv))
        rows.append(row)
    # The back of the cranium sits entirely inside the hair.
    face.patch(rows)
    # A recessed neck and a continuous underside keep the smile clear of the collar.
    chin = []
    for t in (0,.42,1):
        line = []
        for row in rows[6:]:
            x,y,v = row[-1][0]
            line.append(((x*(1-t)+11*t,y*(1-t)+11*t,v*(1-t)+155*t),4,354,163))
        chin.append(line)
    for s in (-1,1):
        front.patch([[((x,s*y,v),b,u,w) for (x,y,v),b,u,w in r] for r in chin])
    body([(134,0,15,18,-14,4),(153,0,14,18,-14,4),(166,0,14,19,-13,3),
          (183,0,22,24,-20,3)],lambda *p:(354,165),10)
    body([(162,0,21,29,-17,3),(178,0,28,30,-25,3),(191,0,53,39,-35,3),
          (207,0,60,47,-39,3),(225,0,55,64,-40,3),(241,0,54,78,-39,3),
          (255,0,51,75,-38,3),(270,0,44,58,-37,3),(286,0,38,51,-35,2),
          (304,0,34,48,-32,2),(324,0,46,52,-39,1),(344,0,56,58,-52,1),
          (362,0,61,62,-57,1)],dress,18,
         deform=lambda x,y,v,a:(x-13*max(0,1-abs(v-244)/27)*max(0,1-abs(y)/21),y,v))
    # Independent flounces allow actual undercuts under the embroidered bodice.
    for i in range(3):
        rows = []
        for t in (0,.6,1):
            row = []
            for a in np.linspace(-pi,pi,19):
                w = sin(9*a+i*.8)
                v = 335+32*i+(68-i*7)*t+w*t*4
                r = 49+9*i+(19+5*w)*t
                x,y = (r+10)*cos(a),r*sin(a)
                row.append(((x,y,v),1,355+y*.81,min(451,v)))
            rows.append(row)
        front.patch(rows)

    # Open, undulating train. Left and right borders are cut on the bias.
    train = [(325,47,48,1.0,1),(395,85,71,.87,1),(445,99,83,.69,1),
             (509,116,90,.77,16),(562,125,96,.68,16),(629,153,114,.61,16),
             (698,171,123,.70,16),(759,204,135,.93,16),(798,214,139,.78,16)]
    for s in (-1,1):
        rows = []
        for j,(v,w,d,opening,b) in enumerate(train):
            row = []
            for q in np.linspace(0,1,13):
                a = opening+(pi-opening)*q
                wave = cos(10*a+j*.5)
                p = ((d+11*wave)*cos(a)-j*3,s*(w+10*wave)*sin(a),v+wave*j*1.6)
                row.append((p,b,.008+q*.984,.012+.98*(v-325)/473))
            rows.append(row)
        silk.patch(rows)

    # Place the UV seam inside the mane. No hair surface samples the turnaround.
    mane = [(52,4,7,-10,4),(57,29,30,-34,4),(70,48,47,-51,4),
            (84,54,52,-59,4),(99,54,51,-64,4),
            (117,56,9,-70,4),(154,61,4,-78,4),(190,78,-31,-93,5),
            (231,85,-45,-103,5),(274,78,-50,-113,5),(315,94,-71,-118,17),
            (356,91,-82,-125,17),(396,81,-80,-124,17),(424,45,-92,-109,17)]
    def fluted(x,y,v,a):
        f = min(1,max(0,(v-130)/110))
        return (x+f*7*cos(7*a+v*.051),y+f*9*sin(v*.06+3*a),v+f*(7*sin(4*a)+max(0,(v-356)/68)*14*cos(7*a)))
    body([(v,0,r,a,b,k) for v,r,a,b,k in mane],
         lambda x,y,v,j,a:(.012+.976*a/tau,.01+.98*(mane[j][0]-52)/372),18,hair,fluted,0)
    # Sculpted side locks close the gap behind the temples.
    for sign in (-1,1):
        hair.tube([(12,sign*36,76,15),(8,sign*42,110,15),(7,sign*41,141,16),
                   (11,sign*50,170,12),(10,sign*58,188,.2)],4,
                  lambda x,y,v,t,a:(.12+.19*a/tau,.03+.92*t),5)
    # Layer the asymmetric bangs over the continuous crown.
    for s in (-1,1):
        def mirror(points):
            return [(x,s*y,z,r) for x,y,z,r in points]

        # Thigh, kneecap, calf, narrow ankle, instep. Skin tones follow the leg on the drawing.
        leg,arm = (10,6) if s==1 else (12,8)
        body([(v,s*cy,r,xf,xb,leg+(v>=559)) for v,cy,r,xf,xb in [
            (411,29,26,51,-40),(457,30,28,49,-34),(492,29,26,42,-30),
            (544,22,20,32,-22),(559,19,18,32,-15),(580,20,17,26,-21),
            (622,23,21,24,-37),(664,21,18,19,-32),(733,17,11,14,-16),
            (754,17,12,13,-16),(772,17,12,13,-16),(793,17,13,24,-15),(823,18,14,44,9)]],
             lambda x,y,v,j,a:(355+y*.89+s*2,v),8,legs)
        side.tube(mirror([(-20,17,792,9),(-13,17,790,16),(3,17,801,13),(25,17,824,14),
                          (51,17,830,11),(69,17,837,1)]),leg+1,
                  lambda x,y,v,t,a:(min(834,max(750,814-x)),min(838,max(813,v))),7)
        front.tube(mirror([(-14,17,791,7),(-15,17,840,2)]),leg+1,
                   lambda *q:(353,389),5)
        # Shoulders and bare upper arms, narrow clasp, full gathered sleeve.
        body([(v,s*cy,r,xf,xb,arm+(v>=300)) for v,cy,r,xf,xb in [
            (189,51,7,10,-17),(197,57,15,20,-22),(214,61,15,19,-25),
            (242,67,14,18,-22)]],skin,12,face)
        body([(v,s*cy,r,xf,xb,arm+(v>=300)) for v,cy,r,xf,xb in [
            (242,67,14,18,-22),(255,70,16,19,-21),(277,74,19,20,-25),
            (300,80,21,21,-26),(339,99,31,31,-34),(366,110,32,38,-34),
            (383,116,21,21,-25),(390,120,14,17,-18),(399,121,17,20,-16),
            (420,125,20,24,-21)]],
             lambda x,y,v,j,a:(.25+.235*a/pi,.015+.97*(v-242)/178),12,satin)
        # A separate palm and five tapered finger chains, angled toward the skirt.
        face.tube(mirror([(0,123,412,10),(3,130,430,11),(3,139,446,10)]),arm+1,skin,7)
        for f in range(5):
            y = 129+4.2*f
            end = (457,474,480,475,469)[f]
            face.tube(mirror([(5,y,440,3.5),(6,y+(f-2)*1.5,453,2.7),
                              (3,y+(f-2)*3,end,1.3)]),arm+1,skin,4)
        face.tube(mirror([(0,42,125,8),(-6,54,126,7),(-15,74,120,.4)]),4,skin,6)

        for i in range(3):
            def silver(x,y,v,t,a,offset=.08+.24*i):
                return (offset+.21*a/tau,.018+.96*t)
            y0 = 52+20*i
            path = [(-31,36+6*i,119,14),(-55,y0*.81,183,20),(-68,y0+14,225,19),
                    (-85,y0-4,272,21),(-90,y0+17,320,21),(-95,y0+8,353,24),
                    (-106,y0-7,390-i*9,16),(-111,y0+4,417-i*11,10),(-101,y0+22,405-i*11,1)]
            hair.tube(mirror(path),[4]*3+[5]*5+[17]*9,silver,4,True)
        # A lock has a convex surface with a dark outer edge and a tapered tip.
        # Each bang uses its own narrow strip along the strand direction.
        def lock(path, tint=0):
            rows = []
            for x,y,v,width,depth,tilt in sample(path):
                row = []
                for q in (-1,-.6,0,.6,1):
                    p = (x+depth*(1-q*q)-tilt*q, s*(y+width*q), v)
                    row.append((p,4,.5+.013*tint+.038*q,.025+.0031*(v-path[0][2])))
                rows.append(row)
            hair.patch(rows)

        # Tuck the longer wave behind the ears, wrap a finer lock around each cheek.
        hair.tube(mirror([(14,40,77,16),(22,46,110,15),(17,44,139,11),(14,41,164,9),
                          (50,44,189,8),(54,38,203,5),(55,46,216,.3)]),4,lambda x,y,v,t,a:(.72+.15*a/tau,.02+.46*t),5,True)
        lock([(22,33,72,9,5,5),(33,39,94,10,5,6),(27,39,120,9,5,7),
              (28,34.5,134,9,5,7),(33,28,142,5,3,4),(35,20,147,.2,0,0)],17)
        lock([(33,32,80,9,4,6),(40,36,106,10,4,6),(30,36,122,7,4,6),
              (34,30,135,3,2,3),(36,23,142,.1,0,0)],-18)
        # Asymmetric part. Keep both outer lashes clear at v=121.
        lock([(23,14,58,6,5,1),(43,22,72,12,7,4),(47,27,90,11,6,6),
              (43,30,107,8,5,6),(34,34.5,118,4,3,4),(30,39,130,.2,0,0)],9)
        if s < 0:
            lock([(18,6,57,5,4,1),(44,10,72,13,5,3),(51,14,90,12,5,2),
                  (50,16,102,10,5,2),(48,14,110,6,3,2),(47,9,117,.2,0,0)],-11)
            lock([(31,-3,61,4,4,1),(48,2,77,11,6,0),(53,5,95,9,6,1),
                  (53,4,112,6,4,1),(50,0,120,2,2,1),(47,-5,125,.2,0,0)])
        else:
            lock([(32,9,62,5,6,2),(46,12,74,9,7,2),(51,14,91,9,6,2),
                  (49,19,102,6,4,2),(47,24,111,.3,0,0)],-7)
        # Project horn striations along the actual arc rather than horizontal UV rows.
        front.tube(mirror([(0,43,82,15),(-7,58,82,17),(-13,77,75,14),
                           (-22,79,65,11),(-33,68,51,9),(-45,57,37,5),(-55,69,25,.25)]),
                   4,lambda x,y,v,t,a:(354+y*.96,max(29,v)),7,True)

        root,elbow,wrist = (-36,38,220),(-81,108,265),(-125,132,202)
        wid = 14 if s==1 else 15
        def wing_paint(x,y,v,t,a):
            return .09+.19*a/tau,.015+.97*t
        satin.tube(mirror([(*root,11),(*elbow,8),(*wrist,8),(-145,111,173,.5)]),wid,wing_paint,6,True)
        tips = [elbow,(-164,181,382),(-181,225,343),(-208,268,437)]
        for j in range(3):
            a,b = (np.array(t) for t in tips[j:j+2])
            rows = []
            for t in np.linspace(0,1,4):
                row = []
                for f in np.linspace(0,1,6):
                    x,y,v = (1-t)*np.array(wrist)+t*((1-f)*a+f*b)
                    v -= t*sin(pi*f)*(32+14*j)
                    y += (j+f-1)*t*(1-t)*46
                    x -= t*18*sin(pi*f)
                    row.append(((x,y*s,v),wid,.518+.466*f,.02+.96*t))
                rows.append(row)
            satin.patch(rows)
            edge = [(*r[-1][0],6*(1-i/3)+.32) for i,r in enumerate(rows)]
            satin.tube(edge,wid,lambda x,y,v,t,a:(.18+.14*a/tau,.16+.67*t),5)
            light.tube(edge,wid,lambda x,y,v,t,a:(t,.5+.49*cos(a)),3)

    # The crest follows the temple slope. Curl its rim into the hair so it
    # stays seated when viewed from the ear and does not read as a flat card.
    rows = []
    for r in (0.02,.65,.91,1):
        row = []
        for a in np.linspace(0,tau,17):
            u,v = r*cos(a),r*sin(a)
            pos = (46-10*u+3*(1-r*r)-max(0,r-.91)*75, 39+13*u, 95+15*v)
            row.append((pos,4,395+14*u,96+15*v))
        rows.append(row)
    front.patch(rows)

    # The white tail follows both silhouettes. The first rings always leave the train behind.
    tail = [(-58,0,370,22),(-108,-12,415,31),(-150,-31,469,36),(-194,-69,511,37),
            (-225,-117,552,34),(-251,-178,584,30),(-274,-242,602,24),(-294,-291,602,17),
            (-305,-316,586,11),(-314,-322,556,7),(-321,-309,531,.3)]
    def scales(x,y,v,t,a):
        # Follow the illustrated scale rows along the curve of the back view.
        u = np.interp(t,[0,.15,.4,.6,.8,1],[1427,1443,1494,1560,1620,1660])
        vv = np.interp(t,[0,.15,.4,.6,.8,1],[470,506,551,583,600,606])
        return u-9*sin(a),vv+(21-7*t)*sin(a)
    ids = [18,18,19,19,20,20,21,21,22,22,22]
    back.tube(tail,ids,scales,12)
    for (x,y,v,r),b in zip(tail[2:9],ids[2:]):
        back.tube([(x,y,v-.68*r,r*.39),(x-15,y-18,v-r-12,.3)],b,
                  lambda *p:(1484,555),5)
    return [s.part() for s in sheets], [world(*p[:3]) for p in tail[::2][:5]]
