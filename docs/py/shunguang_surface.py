"""Ye Shunguang • calibrated sections on the two registered 1774 x 887 views.

Distances in drawing pixels. Model X faces forward, Y is lateral, v runs down.
Both forms share the same geometry, skin groups and UV landmarks.
"""
from math import cos, sin, pi, tau
import numpy as np

PANELS = [(744,0,1104,887), (1180,0,1692,887), (96,0,608,887), (200,0,488,288)]


def world(x, y, v):
    return (.14*x, .14*y, .14*(862-v))


def smooth(path):
    a = np.asarray(path,float)
    p = np.vstack((a[0],a,a[-1]))
    mid = (9*(a[1:]+a[:-1])-p[:-3]-p[3:])/16
    return np.vstack((np.stack((a[:-1],mid),axis=1).reshape(-1,a.shape[1]),a[-1]))


class Panel:
    def __init__(self, mat, rect):
        self.mat, self.rect = mat, rect
        self.points, self.faces, self.uv, self.weights = [], [], [], []

    def patch(self, grid):
        u0,v0,u1,v1 = self.rect
        start, w = len(self.points),len(grid[0])
        coords = []
        for j,row in enumerate(grid):
            for i,(pos,b,u,v) in enumerate(row):
                k = len(self.points)
                self.points.append(world(*pos))
                self.weights.append(b)
                coords.append(((u-u0)/(u1-u0),(v-v0)/(v1-v0)))
                if i and j:
                    quad = (k-w-1,k-w,k,k-1)
                    self.faces.append(quad)
                    self.uv.append([coords[n-start] for n in quad])

    def ring(self, sections, paint, steps=12, fold=None):
        grid = []
        for v,x,y,d,w,b in sections:
            row = []
            for a in np.linspace(-pi,pi,steps+1):
                pos = (x+d*cos(a), y+w*sin(a), v)
                if fold:
                    pos = fold(*pos,a)
                row.append((pos,b,*paint(*pos,a)))
            grid.append(row)
        self.patch(grid)

    def strand(self, path, bone, paint, n=5, curve=False):
        """Closed cross sections. Carry local across-strand direction through curls."""
        p = smooth(path) if curve else np.asarray(path,float)
        grid = []
        axis = np.array([0.,1.,0.])
        for j,(x,y,v,r) in enumerate(p):
            d = p[min(j+1,len(p)-1),:3]-p[max(j-1,0),:3]
            d /= np.linalg.norm(d)
            if abs(axis@d)>.99:
                axis = np.array([1.,0.,0.])
            u = np.cross(axis,d)
            u /= np.linalg.norm(u)
            axis = np.cross(d,u)
            row = []
            for a in np.linspace(0,tau,n+1):
                pos = (x,y,v)+max(.1,r)*(cos(a)*axis+sin(a)*u)
                row.append((pos,bone[j] if isinstance(bone,list) else bone,
                            *paint(*pos,j/(len(p)-1),a)))
            grid.append(row)
        self.patch(grid)

    def export(self, count):
        # MDX800 matrix groups blend all listed bones equally. Keep group
        # indices local so extra articulation does not inflate every geoset.
        groups, ids = [], {}
        indices = []
        for weight in self.weights:
            group = weight if isinstance(weight,tuple) else (weight,)
            if group not in ids:
                ids[group] = len(groups)
                groups.append(list(group))
            indices.append(ids[group])
        return dict(geo=(self.points,self.faces,self.uv), material_id=self.mat,
                    vert_groups=indices, matrix_groups=groups)


def sculpt(count):
    skin = Panel(0,(0,0,1,1))
    mark = Panel(7,(0,0,1,1))
    brocade = Panel(8,(0,0,1,1))
    trim = Panel(9,(0,0,1,1))
    fur = Panel(10,(0,0,1,1))
    side,back,front,head = [Panel(m,r) for m,r in zip((1,2,3,6),PANELS)]
    # Narrow, curved face. Eyeliner and mouth use the standalone face map.
    rows = []
    for v,r,tip,edge in [(56,20,26,0),(76,37,41,0),(94,40,45,1),(107,39,44,3),
                         (115,38,43,3),(123,36,44,6),(128,34,46,8),(132,32,44,9),
                         (138,26,43,11),(145,17,41,14),(151,7,38,19),(154,1,34,24)]:
        row = []
        for a in np.linspace(-pi/2,pi/2,17):
            y = r*sin(a)
            x = edge+(tip-edge)*cos(a)+2.8*sin(2*a)**2
            x += 3*max(0,1-abs(v-128)/10)*max(0,1-abs(y)/8)
            row.append(((x,y,v),4,np.clip(.5+y/72,.003,.997),np.clip(.46+(v-115)/76,.01,.99)))
        rows.append(row)
    skin.patch(rows)
    for s in (-1,1):
        skin.patch([[((x*(1-t)+10*t,y*s*(1-t),v*(1-t)+151*t),4,.01,.62)
                     for (x,y,v),*rest in [row[-1] for row in rows[4:]]] for t in (0,1)])
    skin.ring([(129,0,0,16,13,4),(149,0,0,15,11,4),(167,0,0,19,14,3)],
              lambda *p:(.03,.62),8)
    # Headband, layered fringe, outward-curved drooping ears and three-petal pins.
    head.ring([(38,-9,0,13,10,4),(46,-6,0,32,28,4),(57,-4,0,47,42,4),
               (73,-2,0,54,52,4),(91,-1,0,51,53,4),(98,-3,0,48,53,4)],
              lambda x,y,v,a:(345+y*.74,max(43,min(92,v))),16)
    head.strand([(27,0,48,2),(48,-6,69,2.4),(53,1,90,1.8),(52,18,103,.3)],
                4,lambda x,y,v,t,a:(332+2*cos(a),74+17*t),4,True)
    head.strand([(12,0,49,2),(9,6,25,2.5),(5,23,10,2.5),(0,37,11,2),
                 (-4,42,21,1.7),(-8,37,35,.2)],4,
                lambda x,y,v,t,a:(np.interp(t,[0,.2,.4,.6,.8,1],[345,351,368,382,386,382]),
                                   np.interp(t,[0,.2,.4,.6,.8,1],[43,25,10,11,21,33])),4,True)
    for s in (-1,1):
        def mirror(points):
            return [(x,s*y,v,r) for x,y,v,r in points]

        def bang(path, color):
            grid = []
            for x,y,v,w,d,tilt in smooth(path):
                row = []
                for q in (-1,-.5,0,.5,1):
                    point = (x+d*(1-q*q)-tilt*q,s*(y+w*q),v)
                    row.append((point,4,*color(point[1],v,q)))
                grid.append(row)
            head.patch(grid)
        def fringe(y,v,q):
            return 345+y*.84,min(95,v)
        bang([(26,6,48,6,3,1),(43,9,62,12,5,2),(48,9,81,14,6,2),
              (47,8,96,12,5,2),(46,6,106,8,3,2),(44,4+s*4,112,.1,0,0)],fringe)
        bang([(27,18,53,6,2,2),(43,24,70,10,4,4),(44,26,92,11,4,6),
              (41,27,103,7,3,5),(38,31,111,.3,0,0)],fringe)
        bang([(16,36,94,.5,1,1),(32,41,97,10,5,6),(29,39,117,9,5,7),
              (33,33,129,6,4,6),(37,23,136,.1,0,0)],
             lambda y,v,q:(345+s*(41+5*q),max(112,v)))
        bang([(19,37,94,.4,1,1),(23,46,124,13,8,7),(31,40,151,11,7,4),
              (51,34,177,7,4,2),(69,37,198,5,3,3),(77,24,224,.1,0,0)],
             lambda y,v,q:(345+s*(40+4*q),max(139,min(160,v))))
        head.strand(mirror([(6,35,93,.3),(12,41,103,10),(12,42,131,14),(15,36,159,9),
                            (24,25,174,.3)]),4,lambda x,y,v,t,a:(307+5*cos(a),143+10*t),6)
        head.patch([[((x,s*y,v),4,345+s*y,v) for x,y,v in row] for row in
                    [[(0,10,30),(0,12,30)],[(2,3,45),(2,27,49)]]])
        # Ear profile follows the bent edge all the way to its raised tip.
        ear = [(0,6,44,5,4),(0,11,29,3,4),(0,24,47,16,11),
               (-1,47,80,17,14),(-1,62,115,22,17),(-5,79,137,17,15),
               (-12,102,149,11,9),(-20,127,150,.3,.3)]
        grid = []
        for j,(x,y,v,w,d) in enumerate(ear):
            row = []
            for a in np.linspace(0,tau,8):
                dy = cos(a)*w
                k = max(0,(j-3)*.39)
                p = x+d*sin(a),s*(y+dy*cos(k)),v-dy*sin(k)
                # Keep the pixels off the light background, also at grazing angles.
                u = (66,66,67,69,72,78,95,112)[j]
                h = (115,115,119,123,128,136,150,152)[j]
                row.append((p,4,345+s*(u+.32*dy*cos(k)),h-.36*dy*sin(k)))
            grid.append(row)
        head.patch(grid)
        for offset in (0,1):
            head.strand(mirror([(-3,53,102,9),(-4,73,132+offset*6,11),
                                (-8,91,142+offset*10,7),(-16,113-offset*13,145+offset*17,.25)]),
                        4,lambda x,y,v,t,a:(345+s*(70+32*t),124+25*t+3*sin(a)),5)
        # Pin and hanging white silk at the temple.
        grid = []
        for r in (.01,1):
            row = []
            for a in np.linspace(0,tau,13):
                dy,dv = (10+3*cos(3*a))*cos(a)*r,(10+3*cos(3*a))*sin(a)*r
                row.append(((36+6*(1-r*r)-dy*.36,s*(51+dy),103+dv),4,
                            (396 if s==1 else 293)+s*dy,104+dv))
            grid.append(row)
        head.patch(grid)
        head.strand(mirror([(37,51,108,1),(38,50,128,3),(38,54,137,.3)]),4,
                    lambda *p:(345,57),4)

    # Dark inner hair and the chestnut/silver outer waves are separate volumes.
    back.ring([(47,-18,0,12,18,4),(71,-20,0,36,49,4),(111,-25,0,40,55,4),
               (148,-35,0,39,59,4),(182,-51,0,32,66,5),(244,-67,0,30,79,5),
               (308,-86,0,32,94,5),(367,-99,0,28,108,15),(413,-102,0,21,92,15),
               (460,-98,0,9,47,15)],lambda x,y,v,a:(1434-y*.84,min(350,v)),12)
    for i,f in enumerate(back.faces):
        if 3 <= i%12 < 9:
            back.uv[i] = [((1357+5*(k%2)-1180)/512,(339+24*(k//2))/887) for k in range(4)]
    for s in (-1,1):
        def mirrored(path):
            return [(x,s*y,v,r) for x,y,v,r in path]
        for i in range(3):
            path = [(-31,28+i*6,109,13),(-53,39+i*9,170,19),(-68,41+i*14,243,19),
                    (-85,63+i*15,323,20),(-93,81+i*17,387,18),
                    (-101,84+i*14,447-i*12,13),(-92,69+i*13,505-i*14,9),
                    (-81,78+i*24,533-i*27,.1)]
            back.strand(mirrored(path),[4,5,5,5,15,15,15,15],
                        lambda x,y,v,t,a:(1434-s*(70+10*cos(a)),294+94*t),5)
        back.strand(mirrored([(-49,18,80,9),(-68,34,156,17),(-87,48,261,22),
                              (-106,76,311,16),(-113,45,355,9),(-97,20,359,.2)]),
                    [4,5,5,5,15,15],lambda x,y,v,t,a:(1434-s*(22+8*sin(a)),187+119*t),5)
        back.strand(mirrored([(-15,44,91,6),(-41,56,185,7),(-59,94,274,7),
                              (-72,137,392,6),(-60,141,445,5),(-46,123,473,.2)]),
                    [4,5,5,15,15,15],lambda x,y,v,t,a:(1450+5*sin(a),188+119*t),5)
        back.strand(mirrored([(-60,3,104,7),(-64,31,99,16),(-60,50,88,.5)]),
                    4,lambda x,y,v,t,a:(1434-y*.88,93+9*(1+sin(a))),7)
        grid = []
        for x,y,v,w,b in [(-66,6,102,5,4),(-77,19,143,10,4),(-89,32,213,10,5),
                           (-112,46,279,11,5),(-127,43,323,.1,5)]:
            grid.append([((x+3*q*q,s*(y+q*w),v),b,1434-s*(y+q*w*.8),v) for q in (-1,0,1)])
        back.patch(grid)


    # Mandarin collar, crossover silk, waist and fitted underlayer.
    def dress(x,y,v,a):
        return 345+.95*y,v
    head.ring([(157,1,0,20,18,3),(169,1,0,23,20,3),(182,0,0,30,52,3),
                (201,1,0,42,56,3),(217,8,0,53,53,3),(230,16,0,58,56,3),
                (244,16,0,59,55,3),(260,5,0,48,44,3),(277,1,0,40,39,2)],dress,20,
               lambda x,y,v,a:(x-13*max(0,1-abs(v-236)/24)*max(0,1-abs(y)/20),y,v))
    trim.ring([(277,1,0,40,39,2),(300,0,0,38,40,(1,2)),(316,0,0,42,44,1)],
              lambda x,y,v,a:(.25+.235*a/pi,.508+.482*(v-277)/39),20)
    # Curve the back through the sacrum, sit bones and tops of the thighs.
    # Raise the leg opening at each side, keep the centre panel tucked under.
    pelvis = [(316,0,42,44),(330,-2,46,53),(347,-5,51,64),(366,-8,56,72),
              (382,-9,56,75),(398,-8,53,74),(411,-6,46,70)]
    rows = []
    for v,x,d,w in pelvis:
        row = []
        for a in np.linspace(-pi,pi,21):
            t = (v-316)/95
            h = max(0,(v-347)/64)
            y = w*sin(a)
            z = v-32*h*h*abs(sin(a))**2
            rear = max(0,-cos(a))
            curve = x+d*cos(a)-rear*6*sin(2*a)**2*sin(pi*t)
            row.append(((curve,y,z),1,.75+.228*a/pi,.16+.77*t))
        rows.append(row)
    # Roll the silk edge inwards. The last ring sits inside the thighs and
    # closes the gap visible from the flank during an extended stride.
    rows.append([((x*.92,y*.94,z+4),b,u,.971) for (x,y,z),b,u,_ in rows[-1]])
    brocade.patch(rows)
    for s in (-1,1):
        grid = []
        for x,w,v,b in [(44,27,316,1),(56,35,351,1),(58,34,390,1),(52,29,445,18),
                        (58,29,500,18),(63,28,551,18)]:
            row = []
            for q in np.linspace(-1,1,9):
                drape = (v-316)/235
                z = v-10*q*drape*drape
                row.append(((s*(x+(17*sin(pi*min(1,drape*1.6)) if s<0 else 0)-15*q*q+2*cos(3*pi*q)),w*q,z),b,
                            .25+.243*q,.01+.98*drape**1.28))
            grid.append(row)
        brocade.patch(grid)
        arm,leg = (6,10) if s==1 else (8,12)
        def local(path):
            return [(x,s*y,v,r) for x,y,v,r in path]

        foot = 22 if s>0 else 23
        wrist = 7 if s>0 else 21
        # Separated armband, bare shoulder, tailored glove and hand.
        sleeve = [(178,0,47,8),(187,0,54,17),(203,0,62,19),(229,1,74,17),
                  (236,2,77,18),(244,3,80,17),(274,7,95,14),(286,12,102,17),
                  (309,21,120,19),(349,32,149,14),(370,39,165,10),
                  (386,43,171,16),(393,45,173,15)]
        mark.ring([(v,x,s*y,r,r,(3,arm) if v<=187 else arm) for v,x,y,r in sleeve[:4]],
                  lambda x,y,v,a:(.25+.232*a/pi,.1+.7*(v-178)/51),8)
        brocade.ring([(v,x,s*y,r,r,(arm,arm+1) if v==286 else arm+(v>286)) for v,x,y,r in sleeve[3:]],
                     lambda x,y,v,a:(.75+.23*a/pi,.01+.98*(v-229)/164),8)
        skin.strand(local([(44,172,387,10),(48,179,401,11),(50,183,411,9)]),
                    wrist,lambda *p:(.1,.6),6)
        for i in range(5):
            y = 172+5*i
            end = (421,426,433,428,420)[i]
            fingers = ([(48,y,404,3),(51,y+i-2,414,2.6),(54,y+2.8*(i-2),end,1.1)]
                       if s>0 else [(44+4*i,182,400,3),(43+4*i,179,409,3),(39+4*i,172,406,2)])
            skin.strand(local(fingers),wrist,lambda *p:(.12,.58),4)
        # Ribbon from the arm ring sweeps behind the wrist. Both tips get their own lag.
        grid = []
        for x,y,v,w,u,h,b in [(0,89,234,3,485,487,arm),(-23,121,265,4,489,496,arm),
                               (-45,151,307,7,492,505,(arm,19+(s<0))),(-67,169,356,9,495,514,19+(s<0)),
                               (-78,155,422,6,500,525,19+(s<0)),(-81,164,509,9,504,542,19+(s<0)),
                               (-91,177,578,13,513,580,19+(s<0)),(-102,164,632,.2,510,622,19+(s<0))]:
            grid.append([((x+q*w*.45,s*(y+q*w),v),b,u+q*w*.64,h) for q in (-1,0,1)])
        front.patch(grid)
        # Independently measured depth and width. Shift the knee inwards, retain
        # the ankle position and ease the calf into the boot. Match both cuff edges.
        thigh = [(355,-6,35,32,28),(378,-8,37,42,34),(390,-7,37,45,36),
                 (406,-5,38,44,35),(425,-2,38,40,34),
                 (463,1,39,35,32),(503,2,40,30,28),(541,5,42,26,24),
                 (565,6,44,25,23),(585,1,48,24,23),(603,-2,53,27,25)]
        def cuff(a):
            return 9*max(0,cos(a))**4
        # Give the two hemispheres distinct seams. Only the left anterior
        # hemisphere may reach the painted half of the texture.
        for half in (0,1):
            grid = []
            u = .75 if s>0 and half==0 else .25
            for v,x,y,d,w in thigh:
                row = []
                for a in np.linspace(-pi/2,pi/2,7):
                    angle = a+half*pi
                    z = v+(cuff(angle) if v==603 else 0)
                    joint = (1 if v<=378 else (1,leg) if v==390 else
                             leg if v<565 else (leg,leg+1) if v==565 else leg+1)
                    row.append(((x+d*cos(angle),s*y+w*sin(angle),z),joint,
                                u+.46*a/pi-(.052 if u>.5 else 0)*cos(a),
                                .014+.965*((z-355)/264)**.87))
                grid.append(row)
            mark.patch(grid)
        boot = [(603,-2,53,27,25),(617,-4,56,30,27),(641,-7,60,32,28),
                (670,-9,65,30,26),(710,-8,71,23,20),(749,-4,75,17,16),
                (768,-2,76,19,17),(792,0,77,19,16)]
        # Compress the V embroidery vertically near the cuff. Continue only
        # its outside piping around the calf so the black gem stays on the front.
        boot_v = [.009,.107,.279,.345,.389,.436,.473,.491]
        grid = []
        for (v,x,y,d,w),tex_v in zip(boot,boot_v,strict=True):
            row = []
            for a in np.linspace(-pi,pi,13):
                z = v+cuff(a)*max(0,(641-v)/38)
                u = .25+.238*max(-1,min(1,a*2/pi))
                row.append(((x+d*cos(a),s*y+w*sin(a),z),(leg+1,foot) if v==792 else leg+1,u,tex_v))
            grid.append(row)
        trim.patch(grid)
        feet = [(792,0,19,16),(816,8,27,17),(839,26,30,18),(855,39,30,18),(861,43,25,15)]
        front.ring([(v,x,s*77,d,w,(leg+1,foot) if v==792 else foot) for v,x,d,w in feet],
                   lambda x,y,v,a:(344+s*77+13*sin(a),min(858,v)),12)
        side.strand(local([(-12,77,791,10),(-16,77,812,12),(-14,77,851,4),(-15,77,859,3)]),
                    foot,lambda x,y,v,t,a:(887+2*cos(a),min(856,v)),5)
        side.strand(local([(1,77,804,15),(15,77,825,19),(42,77,843,17),
                           (60,77,851,10),(71,77,855,.1)]),foot,
                    lambda x,y,v,t,a:(max(810,872-x*.87),min(858,max(813,v))),8)
        # Hip disc and long gold pendant.
        grid = []
        for r,depth in [(0.01,5),(1,0)]:
            row = []
            for a in np.linspace(0,tau,13):
                q,h = r*cos(a),r*sin(a)
                row.append(((32-10*q+depth,s*(58+9*q+depth),351+16*h),
                            1,.75+.236*q,.244+.235*h))
            grid.append(row)
        trim.patch(grid)
        front.strand(local([(35,63,362,2),(40,69,406,5),(40,74,429,5)]),1,
                     lambda x,y,v,t,a:(418+4*cos(a),405+15*t),5)
        front.strand(local([(42,22,272,2),(54,23,312,4),(62,24,350,6)]),2,
                     lambda x,y,v,t,a:(370+3*cos(a),313+28*t),5)

    # The plume hangs down the back, with a curled tip and a separate outer tuft.
    plume = [(-44,0,357,14),(-98,0,397,47),(-130,11,442,68),(-149,20,493,76),
             (-167,39,555,74),(-164,63,611,68),(-151,70,659,51),(-121,68,693,31),
             (-98,44,716,17),(-80,16,726,8),(-73,-7,720,.1)]
    ids = [14,14,14,16,16,16,17,17,17,17,17]
    fur.strand(plume,ids,lambda x,y,v,t,a:(.514+.47*a/tau,.516+.46*t),12)
    for s in (-1,1):
        for i in range(3):
            x,y,v,r = plume[2+i]
            fur.strand([(x-18,y+s*r*.5,v-42,13),(x-28,y+s*r*.8,v+12,17),
                        (x-20,y+s*(r+27),v+46,.2)],ids[i+2],
                       lambda x,y,v,t,a:(.56+.19*a/tau,.54+.08*i+.24*t),5)
    return [g.export(count) for g in (skin,front,back,side,head,mark,brocade,trim,fur)]
