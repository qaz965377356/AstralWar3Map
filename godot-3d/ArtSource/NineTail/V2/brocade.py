"""Baked UV-local embroidery. All colour fields are authored in sRGB."""
from studio_nt import paint, pigment, ramp, np, pi, tau, sin, cos


def fabric(name, stops, flowers, vines, *, aspect=1, edge=.11):
    # One atlas per cutting pattern. Pixel spacing accounts for the cloth's aspect.
    h,w = 1024, 768
    v,u = np.mgrid[0:1:1024j,0:1:768j].astype('f')
    knots = np.array([[t,*bytes.fromhex(c)] for t,c in stops])
    rgb = np.stack([np.interp(v,knots[:,0],ch) for ch in knots.T[1:]],-1)
    rgb *= 1-edge*(2*u[...,None]-1)**6
    rgb += (np.sin(3*u*512)*np.cos(2*v*512)*1.6)[...,None]

    def wash(dst,m,c):
        dst[:] += np.clip(m,0,1)[...,None]*(np.array(c)-dst)

    def stamp(cx,cy,r):
        xlo,xhi = max(0,int((cx-r)*w)),min(w,int((cx+r)*w)+2)
        ylo,yhi = max(0,int((cy-r/aspect)*h)),min(h,int((cy+r/aspect)*h)+2)
        sl = np.s_[ylo:yhi,xlo:xhi]
        return rgb[sl],(u[sl]-cx)/r,(v[sl]-cy)*(aspect/r)

    def brush(x,y,r,c,opacity):
        dst,dx,dy = stamp(x,y,r*1.35)
        wash(dst,opacity*np.clip(4-5*np.hypot(dx,dy),0,1),c)

    for x,y,r,sign,angle,color in vines:
        for i in range(270):
            t = i/269
            a = angle + sign*8.5*t
            b = r*(1-.92*t)**1.1
            brush(x+b*cos(a),y+b*sin(a)/aspect,r*(.014+.057*sin(pi*t)**2)+.0018,color,.62)
    for i,(x,y,r) in enumerate(flowers):
        dst,dx,dy = stamp(x,y,r*1.12)
        a = np.arctan2(dy,dx)+i*.81
        d = np.hypot(dx,dy)
        phase = (a*5+pi)%tau-pi
        radius = .25+.62*np.cos(phase*.5)**.48-.092*np.exp(-(phase/.3)**2)
        mask = np.clip((radius-d)*62,0,1)
        wash(dst,mask*.78,(187,96,124) if i%3 else (162,124,85))
        wash(dst,mask*np.clip((radius-.037-d)*90,0,1)*(.32+.73*d),
             (255,243,238) if i%3 else (249,209,141))
        wash(dst,np.clip((.135-d)*65,0,1),(236,167,121))
        for j in range(10):
            t = j*tau/10
            for k in range(1,14):
                b = .31*r*k/13
                brush(x+b*cos(t),y+b*sin(t)/aspect,r*(.04 if k<13 else .063),(255,246,230),.81)
    if name in ('hanging_silk','kimono_sakura','veil_sakura_cloud'):
        # Scattered knots of pale silk thread, concentrated along the lower edge.
        rng = np.random.default_rng(332)
        for _ in range(480):
            x,y = rng.uniform(.01,.99),rng.uniform(.045,.76)
            s = rng.uniform(.0011,.0034)
            brush(x,y,s,(255,249,235),.8*(1-y))
        if name=='hanging_silk':
            # The viewer sees the outer edge of the sleeve at u=0.
            wash(rgb,.52*np.exp(-((v-.54)/.21)**2),(244,210,213))
        elif name=='kimono_sakura':
            wash(rgb,.26,(242,230,225))
    paint(name,rgb,.65,.04,.075)


def textiles():
    pigment('lining','bc808f',.72,.04,spec=.07)
    pigment('cream','ebdfd9',.62,.04,spec=.085)
    pigment('petal_rose','db839c',.67,.065,spec=.08)
    pigment('petal_tint','f4c0c3',.62,.07,spec=.09)
    pigment('edging','8b4e5f',.65,.06,spec=.06)
    pigment('wine','771623',.59,.09,spec=.12)
    pigment('gold_thread','bc844b',.47,.065,.37,.19)
    ramp('lavender',[(0,'786083'),(.07,'b8aadd'),(.25,'d3c9ed'),(.65,'b6aadc'),
                     (.91,'ddd9ef'),(1,'88729f')],.6,.055,weave=1.4,spec=.07)
    ramp('petals',[(0,'c86587'),(.28,'de7d99'),(.7,'f3aac2'),(1,'ffcddb')],.62,.04,spec=.08)
    ramp('corolla',[(0,'f8a8a1'),(.3,'fad6c8'),(.7,'fff3e7'),(1,'ffe2de')],.64,.06,spec=.08)
    ramp('obi_fold',[(0,'521220'),(.08,'781626'),(.24,'952134'),(.51,'771322'),
                     (.68,'8c1b2c'),(.9,'a52732'),(1,'571324')],.59,.06,weave=1.25)
    pigment('champagne','ebc483',.48,.08,.46,.16)
    v,u = np.mgrid[0:1:1024j,0:1:1024j]
    z = 1100+v*548
    a = tau*(u-.5)
    rgb = np.full((*v.shape,3),[242,208,188],dtype='f')

    def glaze(m,c):
        rgb[:] += np.clip(m,0,1)[...,None]*(np.array(c)-rgb)

    glaze(.54*np.exp(-((z-1465)/64)**2-(a/.76)**2),(253,225,206))
    glaze(.28*np.exp(-((z-1410)/36)**2-(a/.14)**2),(172,80,77))
    glaze(.3*np.exp(-((z-1517+6*np.cos(a*4))/5.4)**2-(a/.63)**2),(220,141,129))
    dx,dy = a*132,z-1466
    d = np.hypot(dx,dy)
    lobe = (np.arctan2(dx,dy)*5+pi)%tau-pi
    radius = 12*np.cos(.5*lobe)**.52-1.9*np.exp(-(lobe/.27)**2)
    petals = np.clip((radius-d)*.89,0,1)*np.clip((d-1.8)*1.08,0,1)
    glaze(.77*petals,(186,64,90))
    glaze(np.clip(2.2-d,0,1),(236,165,94))
    paint('skin_torso',rgb,.74,.09,.085)

    rose,gilt,white = (199,122,141),(186,138,92),(254,231,229)
    fabric('kimono_sakura',[(0,'b7b4d8'),(.24,'e9cddb'),(.56,'eddee1'),(1,'e7d9d7')],
           [(.43,.13,.113),(.32,.27,.086),(.28,.34,.046),(.65,.22,.07),
            (.52,.21,.036),(.39,.38,.075),(.52,.55,.09),(.18,.46,.087),
            (.38,.61,.054),(.78,.37,.14),(.6,.67,.08),(.48,.78,.04)],
           [(.36,.42,.22,1,4.2,gilt),(.17,.26,.11,1,2.1,rose),
            (.4,.64,.19,-1,3.9,gilt),(.62,.38,.22,1,2.5,white)],aspect=1.14)
    fabric('hanging_silk',[(0,'a7a1d0'),(.32,'d5acc5'),(.59,'f0cfd2'),(.8,'eadbd8'),(1,'e4d1d0')],
           [(.2,.53,.028),(.137,.64,.049),(.24,.49,.041),(.36,.21,.105),
            (.44,.12,.083),(.21,.18,.072),(.27,.31,.033),(.49,.28,.057),(.69,.2,.11),
            (.73,.54,.09),(.82,.45,.055),(.68,.28,.065),(.14,.11,.086),
            (.18,.61,.016),(.106,.61,.019),(.148,.563,.012)],
           [(.29,.38,.15,1,2,rose),(.32,.37,.1,-1,1,white),(.4,.21,.15,-1,2.2,white),
            (.2,.3,.12,1,1.7,white),(.71,.36,.17,1,2.5,white),
            (.154,.53,.083,-1,.41,rose),(.146,.535,.069,-1,.41,white)],aspect=1.15,edge=.015)
    fabric('streamer_crimson_gold',[(0,'671126'),(.34,'921f29'),(.76,'831827'),(1,'540f20')],[],
           [(.47,.31,.36,1,1,gilt),(.53,.37,.28,-1,1.8,gilt),(.52,.41,.2,1,1,gilt),
            (.51,.19,.29,-1,2.1,gilt)],aspect=5,edge=.29)
    fabric('veil_sakura_cloud',[(0,'ddb5c5'),(.33,'d6acc6'),(.77,'b397bf'),(1,'8b7298')],
           [(.64,.09,.068),(.27,.22,.066),(.73,.3,.055),(.53,.14,.045)],
           [(.58,.06,.32,1,3,white),(.47,.21,.45,-1,1.2,white),(.63,.31,.24,1,4,white)],aspect=6)
