"""Fitted panels with seam coordinates on the same surfaces as the brocade."""
from math import *
from mathutils import Vector as V
from mesh import sweep, grid, ball, bind, mat, arc, loft
from sculpt import curve

def jacket():
    bind('Chest')
    loft('skin',[(1.34,.068,.055),(1.423,.042,.043),(1.535,.043,.04)])
    # Separate front and rear shaping from neck to high waist.
    profile=curve([(1.14,.109,.089),(1.17,.118,.098),(1.205,.127,.109),
            (1.235,.137,.123),(1.28,.15,.133),(1.32,.15,.115),(1.355,.163,.095),
            (1.38,.15,.083),(1.402,.091,.067),(1.414,.06,.056),(1.452,.053,.051)],5)
    def uv(a,z,push=0):
        j=next((i for i,r in enumerate(profile) if r.x>=z),len(profile)-1)
        lo,hi=profile[max(0,j-1)],profile[j]
        _,w,d=lo.lerp(hi,(z-lo.x)/max(.0001,hi.x-lo.x))
        if cos(a)<0:d*=.87
        x=(w+push)*sin(a)
        y=-(d+push)*cos(a)
        if cos(a)>0:
            y-=.027*exp(-((abs(x)-.064)/.061)**2-((z-1.272)/.067)**2)*cos(a)
            y+=.0035*cos(22*a+z*35)*exp(-((z-1.205)/.038)**2)
        return V((x,y,z))
    grid('pearl',[[uv(i*tau/72,z) for i in range(72)] for z,w,d in profile])
    for z in [1.451,1.414]:
        sweep('red',[uv(i*tau/72,z,.001) for i in range(73)],.0036,8,ref=(0,0,1))
    seam=curve([(-.06,1.453),(-.01,1.41),(.34,1.38),(.63,1.347),(.72,1.318),
                (.38,1.303),(.22,1.282),(.15,1.234),(.048,1.178)],9)
    for off,key,r in [(0,'red',.005),(-.043,'wine',.002),(.052,'gold',.001)]:
        sweep(key,[uv(-a+off,z,.002) for a,z in seam],r,7)
    for a,z in [(0,1.421),(.34,1.38),(.6,1.351)]:
        for side in [-1,1]:
            d=.022 if z<1.41 else .015
            p=uv(-a,z,.003)
            q=uv(-a+side*.23,z+.004*side,.005)
            for dz in [-.002,.002]:
                sweep('gold',[p+V((0,0,dz)),q+V((0,0,dz))],.0025)
            ring=[q+V((.009*cos(i*pi/8),-.003,.006*sin(i*pi/8))) for i in range(17)]
            sweep('gold',ring,.0016)
        ball('rim',uv(-a,z,.009),(.005,.004,.006))
    for j in range(5):
        path=curve([(-.78+.1*j,1.16),(-.68+.08*j,1.216),(-.31+.05*j,1.236+.009*j),
                    (-.02+.02*j,1.231+.009*j)],10)
        sweep('gold',[uv(a,z,.003) for a,z in path],.001,5)
        for a,z in path[-15::2]:
            sweep('rim',[uv(a,z,.003),uv(a+.027,z+.004,.004),uv(a+.044,z+.008,.003)],
                  [.0006,.0017,.0001],5)
    # Curved leather girdle and three suspended stones
    def band(a,t,r=0):
        s=sin(a)
        k=.142-.036*sin(t*pi*.83)+.027*(1-t)**3+r
        return V((k*s,-k*.85*cos(a),1.009+.177*t+.023*abs(s)*cos(pi*t)-.015*(1-t)*max(0,cos(a))**5))
    grid('leather',[[band(i*tau/60,t/10) for i in range(60)] for t in range(11)])
    for t in [0,.072,.905,1]:
        sweep('gold' if t in [0,1] else 'tea',[band(i*tau/60,t,.003) for i in range(61)],.002,6,ref=(0,0,1))
    for side in [-1,1]:
        for a in [.55,.67,1.14,1.22]:
            sweep('gold' if a==.55 else 'tea',[band(side*a,t/12,.003) for t in range(13)],.0026)
        for t in [.17,.4,.63,.85]:
            sweep('gold',[band(side*a,t,.006) for a in [.57,.79,1.02,1.18]],.0036)
            for a in [.57,1.18]:
                ball('rim',band(side*a,t,.007),(.005,.006,.009))
    for i in [-1,0,1]:
        p=band(i*.33,.48,.007)
        for key,r,y in [('gold',.014,0),('jade',.011,-.003)]:
            sweep(key,[p+V((0,y,h)) for h in [-.021,-.017,-.007,.003,.022]],
                  [.003,r*.85,r,r*.81,.0005],12,.66)
        ball('rim',p+V((0,0,.024)),(.0045,.0045,.005))
        ball('ice',p+V((-.003,-.01,-.006)),(.002,.002,.004))

def flap(side,a,t):
    # a runs from the cut front edge to the rear opening of each tail.
    ang=side*(.60+2.53*a+.15*t*t*(1-a)-.13*t*a)
    length=.535+.26*sin(pi*a)+.083*a
    r=.127+.251*t+.027*sin(pi*t)+(.009*sin(29*a+1.5*t)+.007*cos(12*a))*t
    return V((sin(ang)*r,-cos(ang)*r*.81+.102*t*t,1.045-(length+.018)*t))

def skirt():
    bind('Hips')
    rows=[]
    for j in range(13):
        t=j/12
        row=[]
        for i in range(144):
            a=tau*i/144
            r=.123+.087*t+.014*t*sin(18*a)+.007*t*sin(36*a)
            row.append((sin(a)*r,-cos(a)*r*.87,1.047-t*(.268-.013*cos(3*a)+.008*sin(a))))
        rows.append(row)
    grid('red',rows,True,True)
    sweep('wine',rows[-1]+[rows[-1][0]],.0025,6,ref=(0,0,1))
    for i in range(0,144,8):
        sweep('wine',[row[i+5] for row in rows],.002,5)
    for side in [-1,1]:
        rows=[[flap(side,i/60,j/20) for i in range(61)] for j in range(21)]
        grid('red',rows,False,side>0)
        for i in [0,-1]:
            sweep('gold',[row[i] for row in rows],.002,6)
        sweep('rim',rows[-1],.002,6)
        def stitch(points,width,key='pearl'):
            pts=[]
            for a,t in curve(points,6):
                p=flap(side,a,t)
                pts.append(p+V((p.x,p.y-.08,0)).normalized()*.003)
            sweep(key,pts,width,6)
        # Curving ivory rice stems and tapered leaves on both sides of each split panel.
        for origin,sign in [(.018,1),(.965,-1)]:
            def reed(u,t):
                return (origin+sign*u,t)
            for j in range(4):
                peak=.48+.088*j
                base=.018+.048*j
                stitch([reed(base,.976),reed(base+.01,.81+.021*j),
                        reed(base-.014,.61+.077*j),reed(base+.046,peak),
                        reed(base+.114,peak+.051)],.0019)
                for n in range(8):
                    u=base+.021+.011*n
                    t=peak+.0011*(n-2)**2
                    stitch([reed(u,t),reed(u+.009,t+.009),reed(u+.018,t+.024)],.0026)
                for n in range(3):
                    t=.77+.064*n+.013*j
                    stitch([reed(base,t),reed(base+.033,t-.067),reed(base+.082,t-.085)],
                        [.0005+.003*sin(pi*i/12) for i in range(13)])
            stitch([reed(.004,.98),reed(.116,.951),reed(.291,.88)],.0013,'rim')
        # White egret encircling the flared edge, with long pinfeathers.
        for j in range(8):
            stitch([(.67,.62+j*.006),(.742,.66+j*.007),(.855,.67+j*.011)],.004)
        stitch([(.68,.64),(.608,.591),(.654,.531),(.618,.512),(.565,.516)],.0055)
        for j in range(12):
            stitch([(.73,.675),(.764+.008*j,.59),(.73+.019*j,.45+.012*j)],.0035)
        for j in range(2):
            stitch([(.79,.69),(.877,.787+j*.014),(.902,.83+j*.01)],.0014)

def sleeve():
    # A folded fan. The inside corner follows the elbow while the outer hem hangs free.
    loft('red',[(1.30,.044,.042,.174,-.01),(1.35,.045,.047,.159,-.008),
                (1.381,.042,.045,.149,-.006),(1.392,.027,.028,.135,0),(1.394,.008,.009,.128,0)])
    arc('red',(.15,-.006,1.355),.049,.049,.002)
    for j in range(3):
        rows=[]
        for step in range(10):
            t=step/9
            row=[]
            for i in range(80):
                a=tau*i/80
                fluting=sin(11*a+.3*t)*.014*t
                r=.061+(.033+.022*j)*t+fluting
                z=1.382-.02*(1-t)*(1+cos(a))*(1 if j==0 else 0)-j*.096-(.13+.027*j)*t+.017*t*cos(3*a)-(.052+.045*j)*t*cos(a)
                x=.154+j*.023+t*(.047+.012*j)+r*cos(a)
                row.append((x,-.007-j*.013+r*sin(a),z))
            rows.append(row)
        grid('red',rows,True,True)
        sweep('wine',rows[-1]+[rows[-1][0]],.0028,5)
        sweep('rim',rows[-2]+[rows[-2][0]],.0011,5)

def sword():
    bind('Sword')
    h=V((-.312,-.16,.909))
    axis=V((-.52,-.48,-.763)).normalized()
    edge=axis.cross(V((0,-1,0))).normalized()
    normal=axis.cross(edge)
    def P(d,x=0,y=0):
        return h+axis*d+edge*x+normal*y
    sweep('tea',[P(-.084),P(.098)],.013,14)
    for j in range(12):
        d=-.081+j*.013
        sweep('pearl',[P(d),P(d+.011)],.014,14)
    for x in [-.084,.074,.107]:
        sweep('gold',[P(x),P(x+.013)],.017,14)
    ball('rim',P(-.09),(.02,.017,.017))
    for s in [-1,1]:
        for n in range(3):
            line=curve([P(.094),P(.092,.026*s),P(.1+.004*n,.046*s),
                    P(.12+n*.01,(.048-n*.008)*s)])
            sweep('gold',line,[.007*(1-i/len(line)) for i in range(len(line))],7)
    ball('jade',P(.094,0,.012),(.01,.009,.012))
    # Sharpened hexagonal cross section, slim ridge, chased golden ricasso.
    def metal(u,v,w=0):
        return P(.115+.862*u,-.094*u**2.55+v*(1.13-.48*u)*min(1,(1-u)*8),w*min(1,(1-u)*8))
    for side in [-1,1]:
        for a,b,depth1,depth2,key in [(-.018,-.01,0,.003,'ice'),(-.01,.004,.003,.005,'blade'),
                                      (.004,.016,.005,0,'rim')]:
            grid(key,[[metal(j/40,a,side*depth1),metal(j/40,b,side*depth2)] for j in range(41)],False,side>0)
        for j in range(2):
            sweep('rim',[metal(t*.008,.004+.008*sin(t*.34+j*pi),side*.0054) for t in range(29)],.0009,5)
        for i in range(8):
            sweep('ice',[metal(.245+i*.067+k*.004,.003*sin(k*.7),side*.005) for k in range(8)],.00068,5)

def proportions(name,pt):
    # Retain the face, shorten the cranium above the brows. Lengthen both leg segments.
    x,y,z=pt
    if name=='Head':
        x*=.96
        y*=.957
        if z>=1.593:
            z=1.609+.633*(z-1.593)-.012*min(1,(z-1.593)/.069)*(x/.11)**2
        elif z>1.455:
            z+=.016*min(1,(z-1.455)/.08)
    if name.startswith(('Shin','Thigh')):
        x*=.94
    if name=='Chest' and z<1.265:
        x*=1-.055*exp(-((z-1.11)/.088)**2)
    if name.startswith(('Arm','Fore')) or name in ('Grip','Sword','Open','Fold'):
        x-=copysign(.026*min(1,max(0,(1.35-z)/.29)),x) if name.startswith('Arm') else (.026 if name in ('Grip','Open','Fold','ForeL') else -.026)
    if name.startswith(('Shin','Thigh')) or name=='Root':
        z*=1.159
    else: z+=.145
    return x,y,z
