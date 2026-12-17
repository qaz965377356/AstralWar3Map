from studio import *
from stance import LIFT, fraction, leg_point

def posture(p):
    x,y,z=p
    s=max(0,min(1,(z-1025)/500))
    a=.09-.23*s
    return V((x*cos(a)-y*sin(a)+40-50*s,y*cos(a)+x*sin(a)+12-21*s,z+x*(.096-.178*s)))
def rot(p):
    x,y,z=p
    return V((x+40,y+12,z+x*.089))
def blouse():
    loft('skin',[(1504,71,68,0,0),(1540,51,52,0,0),(1580,42,43,0,0),(1634,39,42,0,3),(1694,51,60,1,10)],64)
    rings=curve([(1250,108,89),(1278,120,98),(1319,132,112),(1361,144,128),
       (1396,149,131),(1431,154,119),(1471,161,97),(1503,177,83),(1519,162,76),
       (1536,103,63),(1556,55,50),(1585,49,48),(1609,51,48)],7)
    def at(a,z,d=0):
        _,w,b=interp(rings,z)
        x=(w+d)*sin(a)
        y=-(b+d)*cos(a)
        if cos(a)>0:
            y-=29*gauss(abs(x)-64,58)*gauss(z-1387,70)*cos(a)
            y+=5*gauss(z-1308+21*abs(sin(a)),31)*sin(z*.22+10*a)
            y+=2.7*gauss(z-1460-23*sin(a),40)*cos(z*.14-4*a)
        else:y*=.83
        z+=min(1,max(0,(z-1555)/50))*(-21*gauss(sin(a),.17) if cos(a)>0 else 2)
        return V((x,y,z))
    grid('pearl',[[at(tau*i/160,z) for i in range(160)] for z,_,_ in rings])
    for z,k,r in [(1609,'garnet',3.6),(1603,'stitch',1.1)]:
        sweep(k,[at(tau*i/150,z,1) for i in range(151)],r,9,ref=(0,0,1))
    seam=curve([(0,1608),(0,1560),(-.06,1534),(-.42,1513),(-.79,1482),(-.79,1465),(-.55,1443),(-.37,1394),(-.31,1313),(-.3,1267)],12)
    for off,key,r in [(0,'garnet',4.6),(.051,'silk',1.4),(-.042,'stitch',1.2)]:
        sweep(key,[at(a+off,z,1.6) for a,z in seam],r,8)
    for a,z in [(0,1565),(-.045,1536),(-.4,1514),(-.79,1476)]:
        p=at(a,z,6)
        for s in [-1,1]:
            q=at(a+s*(.29 if z>1530 else .19),z+s*3,6)
            for dz in [-2,1.8]:
                sweep('gold',[p+V((0,0,dz)),q+V((0,0,dz))],1.9)
            for j in [-1,1]:
                path('gold',[q,q+V((s*4,-1,j*6)),q+V((s*10,-2,j*5)),q+V((s*7,-1,0)),q],1.6)
        beads('rim',p+V((0,-3,0)),4.6)
    for j in range(5):
        shape=curve([(-.46+.061*j,1281),(-.31+.041*j,1344),(-.034+.067*j,1394+12*j),
                (.24+.056*j,1402+10*j),(.38+.048*j,1394+9*j)],9)
        sweep('gold',[at(a,z,1.35) for a,z in shape],.94,6)
        for a,z in shape[18::2]:
            path('stitch',[at(a,z,1.7),at(a+.035,z+4,2),at(a+.082,z+5,1.8)],[.55,1.8,.08],5,steps=3)
    finish('10 • Ivory damask and frog fasteners',posture)
def corset():
    def band(a,t,d=0):
        r=165-54*sin(t*pi*.84)-4*t+9*(1-t)+d
        z=1090+196*t+abs(sin(a))**1.45*(48-68*t)-18*max(0,cos(a))**4*(1-t)
        return V((r*sin(a),-(r*.79+3)*cos(a),z))
    grid('leather',[[band(i*tau/144,j/36) for i in range(144)] for j in range(37)])
    for t,k,r in [(0,'gold',2.7),(.049,'onyx',3.1),(.083,'bronze',1.1),(.88,'bronze',1.3),(.95,'onyx',3),(1,'gold',2.1)]:
        sweep(k,[band(i*tau/144,t,1.6) for i in range(145)],r,9,ref=(0,0,1))
    for s in [-1,1]:
        for a in [.56,.64,1.05,1.24,1.64,2.11]:
            sweep('bronze' if a!=.56 else 'gold',[band(a*s,i/28,2.4) for i in range(29)],2.4)
        for t in [.13,.39,.64,.83]:
            path('gold',[band(a*s,t,4) for a in [.57,.72,.94,1.2]],3.6)
            for a in [.57,1.2]:
                ball('rim',band(s*a,t,6),(4.4,4.5,6))
        for j in range(5):
            t=.12+.026*j
            line=curve([(0,t),(.17,t+.13),(.39,t+.16),(.48,t+.129),(.42,t+.086),(.36,t+.11)],7)
            sweep('bronze',[band(s*a,b,2.1) for a,b in line],.83,6)
        for i in range(4):
            line=curve([(.04,.73+i*.033),(.18,.81+i*.019),(.42,.75+i*.03),(.44,.7+i*.025)],8)
            sweep('bronze',[band(s*a,t,1.1) for a,t in line],.95,6)
    for i in [-1,0,1]:
        p=band(i*.325,.523,6)
        for key,r,y in [('gold',14,0),('jade',11,-3.4)]:
            path(key,[p+V((0,y,h)) for h in [-19,-16,-7,5,23]],[1,r*.79,r,r*.72,.4],24,.63)
        beads('rim',p+V((0,0,26)),4.1)
        beads('white',p+V((-3,-10,-5)),1.95)
    finish('11 • Embossed leather and jade',posture)
def skirt():
    def pleat(a,t):
        fold=17*sin(19*a+1.5*t)+6*sin(38*a+3*t)
        r=103+129*t+19*sin(pi*t)+fold*t**.94
        # Room over the hips, tapering to the original opening and waistband.
        ease=28*gauss(t-.61,.295)+7*t
        # Flatten the hidden pleats where the train wraps over the side seam.
        r-=18*gauss(t-.57,.245)*abs(sin(a))**6
        return V(((r+ease)*sin(a),-(r*.815+ease*.61)*cos(a)-34*t*t,
                  1155-t*(295-14*cos(a*3+.3)-12*sin(a))))
    grid('silk',[[pleat(tau*i/304,j/32) for i in range(304)] for j in range(33)],True,True)
    for k in range(19):
        for w,key in [(0,'garnet'),(.14,'shadow')]:
            sweep(key,[pleat((k+w)*tau/19,j/32) for j in range(33)],1.7,6)
    sweep('garnet',[pleat(tau*i/304,1) for i in range(305)],2,7,ref=(0,0,1))
    for s in (-1,1):
        def flap(a,t,delta=0):
            ang=.66+2.47*a+.21*t*(1-a)-.18*a*t+.04*sin(t*pi*2)
            length=566+308*sin(pi*a)**.86+76*a
            r=103+321*t+46*sin(pi*t)+23*gauss(t-.21,.146)+t*(19*sin(a*21+t*2.7)+7*sin(40*a+.6*t))+delta
            ease=19*gauss(t-.203,.14)+14*gauss(t-.43,.21)
            # The front edge rolls forward over the pleats, then falls free below the hem.
            turn=gauss(a,.172)*gauss(t-.413,.178)
            return V((s*(r+ease)*sin(ang)-67*t*t,-(r*.79+ease*.75)*cos(ang)+190*t*t-65*turn,
                      1151-t*(length+17)))
        grid('silk',[[flap(i/140,j/68) for i in range(141)] for j in range(69)],False,s>0)
        for a in [0,1]:
            sweep('gold',[flap(a,t/80,1) for t in range(81)],2)
        for t,key,r in [(1,'stitch',2.4),(.987,'garnet',2.2),(.97,'gold',.95)]:
            sweep(key,[flap(i/144,t,2) for i in range(145)],r)
        def sew(pts,r=1.5,k='pearl'):
            c=curve(pts,6)
            line=[flap(min(1,max(0,a)),t,3) for a,t in c]
            if type(r)==list:r=[max(.02,p.x) for p in curve([(v,0) for v in r],6)]
            sweep(k,line,r,6)
        for edge,d in [(.014,1),(.981,-1)]:
            for j in range(5):
                a=edge+d*(.021+j*.031)
                h=.43+j*.082
                sew([(a,.99),(a+.008*d,.81),(a-.021*d,h+.11),(a+.02*d,h),(a+.113*d,h+.047)],1.23)
                for n in range(12):
                    q=a+d*(.009+n*.008)
                    t=h+.00046*(n-3)**2
                    sew([(q,t),(q+d*.016,t+.008),(q+d*.022,t+.023)],[.31,2.21,.04])
                for n in range(3):
                    t=.72+.081*n+.016*j
                    sew([(a,t),(a+.04*d,t-.096),(a+.106*d,t-.127)],[.4,3.42,.01])
        for i in range(12):
            sew([(.647,.62+i*.004),(.71,.661+.004*i),(.791,.666+i*.007)],[.4,3.3,.3])
        sew([(.674,.637),(.608,.59),(.646,.543),(.631,.512),(.6,.519)],[5.7,3.4,3.6,4.7,1])
        sew([(.615,.517),(.591,.52),(.563,.526)],[3,1.9,.06],'gold')
        for j in range(16):
            sew([(.692,.652),(.738+j*.003,.553),(.711+j*.013,.424+.014*j)],[2,4.4,.05])
        for j in range(2):
            sew([(.752,.681),(.828,.729+j*.019),(.877,.76+j*.013)],1.4,'gold')
    finish('12 • Pleats, split train and reed embroidery',rot)
def legs():
    for s in [-1,1]:
        def pose(p):
            return leg_point(p,s)

        # Cross sections in mm. Keep the kneecap narrower than the quadriceps.
        # The outer sweep peaks higher than the softer medial contour above the knee.
        shape=curve([(410,45,48),(490,54,55),(534,58,59),(561,60,63),(600,63,68),
                     (662,77,78),(732,87,89),(797,94,98),(866,97,105),
                     (938,91,100),(982,83,90),(1019,72,80)],10)
        rows=[]
        for z,w,b in shape:
            row=[]
            for j in range(80):
                a=tau*j/80
                outer=s*sin(a)
                fullness=(4.6*gauss(z-756,114)*max(0,outer)**2
                          +4.2*gauss(z-615,47)*max(0,-outer)**2)
                x=(w+fullness-5*gauss(z-818,99)*max(0,-outer)**2)*sin(a)
                y=-b*cos(a)-4.8*gauss(z-720,102)*max(0,cos(a))**3
                row.append((x,y,z))
            rows.append(row)
        grid('hose',rows,cap=True)
        profile=curve([(78,41,55,5),(130,39,45,4),(177,36,40,6),(214,38,43,5),
                       (265,45,52,6),(317,55,61,9),(369,62,69,11),(408,61,68,10),
                       (467,57,60,4),(498,59,61,1),(533,66,68,0)],9)
        def boot(a,z,d=0):
            _,w,b,y=interp(profile,z)
            f=gauss(z-165,43)*2.4*sin(z*.15+3*a)
            h=(34*abs(sin(a))-18*cos(a))*max(0,(z-430)/103)**2
            calf=3.2*gauss(z-377-21*s*sin(a),65)
            return V(((w+d+f+calf)*sin(a),y-(b+d+f)*cos(a),z+h))
        grid('boot',[[boot(i*tau/80,z) for i in range(80)] for z,_,_,_ in profile])
        for z,k,r in [(533,'gold',3),(526,'bronze',2),(518,'onyx',3),(193,'bronze',2),(160,'gold',2)]:
            sweep(k,[boot(i*tau/80,z,2) for i in range(81)],r,9,ref=(0,0,1))
        for d in (-1,1):
            for off,k,w in [(0,'gold',2.4),(.09,'bronze',1.5)]:
                c=curve([(.02,518),(.52,493),(.79,388),(.74,265),(.81,211),(1.21,172)],12)
                sweep(k,[boot(d*(a+off),z,1) for a,z in c],w)
        for z in (511,176):
            ball('gold',boot(0,z,4),(6,3,10))
        # Tapered toe box, high arch, separate heel and forefoot sole.
        shoe=curve([(-172,2,3,37),(-160,24,19,35),(-133,40,28,34),(-91,45,35,37),
              (-60,43,44,54),(-27,39,50,83),(5,37,44,102),(35,36,33,104),(52,28,27,102),(57,2,3,99)],8)
        def foot(a,row,d=0):
            y,w,b,z=row
            return V(((1.065*w+d)*sin(a),y,z-(b+d)*cos(a)))
        grid('boot',[[foot(tau*i/64,row) for i in range(64)] for row in shoe],True,True,True)
        for d in [-1,1]:
            sweep('gold',[foot(d*.99,row,.7) for row in shoe],1.75)
        loft('onyx',[(0,32,40,0,-113),(6,39,49,0,-111),(16,43,54,0,-107)],40)
        loft('boot',[(0,9,9,0,34),(10,8,8,0,34),(46,12,14,0,31),(77,25,29,0,25),(89,30,33,0,24)],40)
        loft('gold',[(5,9,9,0,34),(9,9,9,0,34)],32)
        finish('13 • Supporting leg' if s>0 else '14 • Relaxed leg',pose)
def dress():
    blouse();corset();skirt();legs();arms();umbrella()

def limb(points,radii,key,depth=1,fabric=False):
    rows=[]
    line=curve(points,11)
    for n,(p,r) in enumerate(zip(line,curve([(w,0) for w in radii],11))):
        t=n/(len(line)-1)
        axis=(line[min(n+1,len(line)-1)]-line[max(0,n-1)]).normalized()
        u=axis.cross(V((0,-1,0))).normalized()
        v=axis.cross(u)
        row=[]
        for i in range(72):
            a=tau*i/72
            w=r.x
            if fabric:w+=sin(t*pi)*((3+4*t)*sin(a*8+3*t)+4*t*sin(38*t+a*5)+3*sin(5*a+5*t))
            row.append(p+w*(u*cos(a)+depth*v*sin(a)))
        rows.append(row)
    grid(key,rows,cap=True)
    return rows
def arms():
    # Open folding sleeve projects beyond the elbow, exposing the hand on the belt.
    E=V((323,-9,1235)); W=V((170,-128,1188))
    limb([(166,-18,1446),(226,-6,1377),E],[26,35,36],'silk')
    limb([E,(294,-26,1229),(233,-80,1205),W],[41,42,34,23],'skin',.84)
    for layer in range(2):
        rows=[]
        for step in range(37):
            t=step/36
            row=[]
            for j in range(136):
                a=tau*j/136
                r=23+23*layer+(100+34*layer)*t+24*(1-layer)*sin(t*pi)**.72+(13*sin(12*a+.7*t)+6*sin(24*a+.8*t))*t**.75
                x=149+85*layer+t*(124+5*layer)+r*cos(a)-max(0,t-.58)**2*185*layer
                y=-18+22*layer+r*sin(a)*.89
                z=1501-105*layer-(151+73*layer)*t-(27+58*layer)*cos(a)*t+18*t*sin(3*a)-63*layer*t*t*max(0,cos(a))
                if layer==1:
                    z-=t*t*90*max(0,sin(a))**2
                    z+=t*t*38*max(0,-sin(a))**2
                if layer==0:
                    z-=2*cos(a)*(1-t)**4
                    z+=14*sin(t*pi)
                row.append((x,y,z))
            rows.append(row)
        grid('silk',rows,True,True)
        for i,k,r in [(-1,'garnet',4.1),(-2,'gold',1.6),(-3,'poppy',1.9)]:
            sweep(k,rows[i]+[rows[i][0]],r,7)
        for j in range(4,136,12):
            sweep('garnet',[row[j] for row in rows],1.13,6)
    loft('silk',[(1433,42,41,160,-18),(1471,32,42,159,-18),(1494,25,33,154,-18),
                 (1506,16,19,143,-17),(1509,3,3,137,-17)],48)
    limb([(186,-111,1194),(164,-134,1184),(139,-146,1185),(122,-144,1187)],[20,27,32,28],'skin',.55)
    for i in range(4):
        z=1201-i*14
        a=V((136,-147,z));b=V((115,-152,z+5-i*5));c=V((93+i*4,-147,z-3-i*8));d=V((78+i*6,-134,z-14-i*10))
        path('skin',[a,b,c,d],[8.6,7.6,6.4,4.7],14)
        ball('skin',d,(4.8,5,5),12)
        path('nails',[c.lerp(d,.5)+V((0,-5,0)),d+V((0,-4,0))],[3.6,2.6],9,.42)
        if i==1:sweep('gold',[b,b.lerp(c,.17)],8.2,16)
    path('skin',[(155,-132,1190),(146,-116,1219),(134,-104,1230),(122,-93,1221)],[14,10,9,5.3],13)
    for i in range(2):
        p=W.lerp(E,.063+.047*i)
        sweep('gold',[p,p+V((4,3,1))],27,30,.95,ref=(0,0,1))
    def elbow_clearance(p):
        return p+V((0,46*gauss(p.z-1190,58)*gauss(p.x-120,86),0))
    finish('15 • Scarlet fan sleeve and resting hand',elbow_clearance)
    # White gathered blouse on the opposite arm.
    shoulder=V((-161,13,1494)); elbow=V((-255,-13,1238));wrist=V((-325,-119,1025))
    rows=limb([(-116,12,1481),(-152,11,1478),(-186,9,1452),(-217,8,1378),(-249,1,1307),
            (-256,-5,1279),elbow],[35,53,57,56,67,61,43],'pearl',1.04,True)
    for ix,k,r in [(-3,'garnet',2),(-5,'gold',2.7),(-7,'bronze',1.2)]:
        sweep(k,rows[ix]+[rows[ix][0]],r,7)
    line=curve([elbow,(-263,-30,1207),(-283,-54,1151),(-313,-97,1066),wrist],12)
    radii=curve([(49,0),(49,0),(44,0),(31,0),(28,0)],12)
    sweep('boot',line,[r.x for r in radii],48)
    for i in [0,4,16,41,45]:
        path('gold',[line[i],line[i+1]],[radii[i].x+3,radii[i+1].x+3],36)
    for s in [-1,1]:
        pts=[]
        for i,(q,r) in enumerate(zip(line,radii)):
            t=i/(len(line)-1)
            ang=s*(.19+sin(t*pi)*.72)
            pts.append(q+V((r.x*sin(ang),-r.x*cos(ang),18*cos(ang))))
        sweep('bronze',pts,2,8)
    limb([wrist,(-337,-135,999),(-361,-149,965),(-371,-151,948)],[26,30,36,27],'onyx',.76)
    for i in range(4):
        p=V((-384+13*i,-161,962-6*i))
        path('onyx',[p,p+V((-3,-19,-21)),p+V((4,-17,-42)),p+V((11,0,-51))],[9,8,7,5.7],14)
    path('onyx',[(-326,-133,991),(-331,-163,962),(-348,-177,955),(-360,-177,942)],[15,11,10,6],14)
    finish('16 • Gathered sleeve, vambrace and glove')
def umbrella():
    def pose(p):
        x,y,z=p
        # Carry the grip up with the hand. The ferrule stays on the ground.
        lengthened=z+LIFT*fraction(z,141,809)
        return V((x-455+z*.098,y-291+.14*z,lengthened))
    loft('onyx',[(4,4,4),(12,5,5),(104,8,8),(142,12,12)],24)
    loft('gold',[(95,9,9),(115,14,14),(155,27,27),(161,26,26)],32)
    def point(a,t,d=0):
        r=21+t*30+5*sin(t*pi)+2.8*t*sin(24*a)+d
        return V((sin(a)*r,-cos(a)*r,141+668*t+5*cos(24*a)*t))
    grid('silk',[[point(tau*i/240,t/68) for i in range(240)] for t in range(69)])
    for i in range(24):
        a=i*tau/24
        sweep('garnet',[point(a,t/48,1) for t in range(49)],1.8,7)
        ball('gold',point(a,1,1),(2.4,2.4,6.5))
    for i in range(11):
        a=-1.4+i*.24
        for j in range(5):
            c=curve([(a,.025),(a-.17,.12),(a+.08,.19+.016*i),(a+.3+j*.1,.23+.017*i-j*.014)],8)
            sweep('stitch',[point(u,t,2) for u,t in c],.77,5)
    loft('gold',[(785,26,26),(810,31,31),(829,26,26),(832,17,17)],40)
    loft('onyx',[(830,13,13),(853,15,15),(959,14,14),(966,13,13)],36)
    for i in range(14):
        z=844+i*7.1
        loft('pearl',[(z,16,16),(z+3,17,17),(z+7,16,16)],28)
    for z in [828,839,932]:
        loft('gold',[(z,20,20),(z+5,21,21),(z+8,19,19)],32)
    finish('17 • Listening Snow • closed oilpaper parasol',pose)
