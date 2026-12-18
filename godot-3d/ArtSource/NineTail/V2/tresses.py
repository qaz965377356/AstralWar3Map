"""Lofted locks with root parting, tapered tips and UV-following strand accents."""
from visage import skin
from studio_nt import (V, np, pi, tau, sin, cos, exp, curve, paint, pigment, ramp,
                       grid, sheet, strip, finish, trace, path, ball, golden_bell,
                       chinese_knot, closed, tassel, beads)


def dyes():
    v,u = np.mgrid[0:1:768j,-1:1:384j]
    for key,base,tip,lit in [
        ('hair_bang',(244,185,212),(160,91,130),.41),
        ('hair_sweep',(242,180,209),(152,85,125),.32),
        ('hair_fall',(222,153,186),(139,78,116),.23),
        ('dusty',(188,120,158),(126,72,105),.15),
        ('frost',(242,232,227),(189,166,179),.15),
        ('fox_tail_fur',(233,227,230),(91,83,105),.16)]:
        # The front of each elipsoid occupies the middle half of the UV island.
        side = np.minimum(1, np.abs(u)*2)
        shade = .46*side**2+.14*np.abs(np.sin(pi*u*2))**8
        shade += .16*np.exp(-((v-.025)/.12)**2)+.41*v**3
        shade += .25*np.exp(-((side-.82)/.046)**2)
        if key=='fox_tail_fur':
            shade = .18*side**2+.13*np.exp(-((v-.01)/.14)**2)+.9*np.clip((v-.58)/.38,0,1)**2
        m = np.minimum(1,shade)[...,None]
        rgb = (1-m)*np.array(base)+m*np.array(tip)
        light = np.exp(-((v-.46+.035*np.cos(8*u))/.055)**2)
        rib = np.cos(41*u+v*2.4)+.44*np.sin(92*u+3*v)+.27*np.sin(142*u-2*v)
        rgb += (rib*2.7)[...,None]
        if key.startswith('hair_'):
            rgb += (1-v[...,None]**2)*np.array([2,9,7])
            # Broken satin highlights follow the UVs of each clump, including its bends.
            if key!='hair_fall':
                wisp = u+.022*np.sin(v*6+u*4)
                streak = np.maximum(0, np.cos(58*wisp)+.45*np.sin(111*wisp))
                glint = np.exp(-((v-.434-.027*np.sin(10*u))/.028)**2)
                rgb += (.28*glint*streak*(1-side**2))[...,None]*(255-rgb)
                line = np.maximum(0,np.sin(57*wisp))**22
                rgb -= (line*(.35+.65*v)*(1-side**4))[...,None]*np.array([9,17,11])
        rgb += lit*(255-rgb)*((light*(.76+.24*rib)+.36*np.exp(-((v-.32)/.22)**2))*(1-side**2))[...,None]
        paint(key, rgb, .66, .045, .075)
    pigment('hair_edge','71384f',.69,.055,spec=.045)
    pigment('hair_fine','9c5372',.7,.065,spec=.04)
    pigment('silvery','8a7888',.7,.055,spec=.045)
    pigment('pearl','eedbdd',.37,.095,spec=.25)
    pigment('silver','ada1ac',.33,.15,.36)
    pigment('ear_edge','532d40',.72,.04,spec=.04)
    pigment('ear_rose','bc6b82',.72,.045,spec=.08)
    ns = np.array([[0,169,88,109],[.48,226,144,160],[.73,197,111,128],
                   [.85,124,65,83],[.96,55,32,47],[1,30,20,36]])
    c = np.stack([np.interp(v+.02*np.sin(28*u)*v,ns[:,0],ch) for ch in ns.T[1:]],axis=2)
    c += (np.cos(37*u+v)*3+np.sin(91*u+v*3)*1.6)[...,None]
    paint('fox_ear_coat',c,.73,.04,.05)
    tone = np.clip((v-.6)*3,0,1)[...,None]
    paint('ear_back', (1-tone)*np.array([221,154,182])+tone*c,.72,.045,.055)


def lock(key, control, widths, depth, *, axis=(1,0,0), ink=0, thread=0, tilt=0, steps=6, n=32):
    """Transport flattened elliptical cross-sections along a spline, in mm."""
    line = curve(control,steps)
    depths = depth if isinstance(depth,list) else [depth*min(1,w/9) for w in widths]
    sizes = curve(list(zip(widths, depths)),steps)
    ax = V(axis).normalized()
    rows = []
    for i,(p,wh) in enumerate(zip(line,sizes)):
        tangent = (line[min(len(line)-1,i+1)]-line[max(i-1,0)]).normalized()
        a = (ax-tangent*tangent.dot(ax)).normalized()
        b = tangent.cross(a)
        t = i/(len(line)-1)
        a,b = (a*cos(tilt*t)+b*sin(tilt*t)),(b*cos(tilt*t)-a*sin(tilt*t))
        row = []
        for j in range(n+1):
            ang = tau*(j/n-.5)
            row.append(p + a*max(.07,wh.x)*sin(ang) + b*max(.08,wh.y)*cos(ang))
        rows.append(row)
    strip(key,rows,flip=True)
    for weight,col,idx in [(ink,'hair_edge',n//4),(ink,'hair_edge',3*n//4),
                           (thread,'hair_fine',n*5//8)]:
        if weight:
            if key in ('frost','fox_tail_fur'):
                col='silvery'
            trace(col,[r[idx] for r in rows],[.025+weight*sin(pi*i/(len(rows)-1))**.42 for i in range(len(rows))],5)
    return rows


def ears():
    for s in (-1,1):
        # Root, channel, folded shell and dark outer edge. Tips continue the ear's curve.
        profile = curve([(1782,63,20,10),(1808,71,40,18),(1843,78,39,18),
                         (1884,88,30,13),(1928,102,13,7),(1961,111,.24,.2)],8)
        front,back = [],[]
        for i,(z,c,w,d) in enumerate(profile):
            v = i/(len(profile)-1)
            f,b = [],[]
            for j in range(49):
                a = pi*(j/48-.5)
                x = c+w*sin(a)
                y = 4+14*v+sin(a)*d*.31
                f.append(V((s*x,y-d*(.52*cos(a)+.7*sin(2*a)**2),z)))
                b.append(V((s*x,y+1.5*d*cos(a),z)))
            front.append(f)
            back.append(b)
        strip('fox_ear_coat',front,flip=s<0)
        strip('ear_back',back,flip=s>0)
        for j in (0,-1):
            trace('ear_edge',[r[j] for r in front],.89)
        trace('ear_rose',[r[4] for r in front[:-12]],1.6)
        # Fan the white tufts toward the outside rim instead of stacking round pads.
        for i,(x0,z0,x1,z1,w) in enumerate([
                (61,1806,76,1867,13), (76,1824,101,1881,14), (88,1819,110,1864,11),
                (82,1816,96,1863,12), (64,1810,61,1857,10), (83,1811,106,1847,11),
                (75,1811,81,1850,12), (70,1812,59,1841,7)]):
            y=-9-i*1.75
            lock('frost',[(s*x0,y,z0),(s*(x0*.71+x1*.29),y-5,z0*.62+z1*.38),
                          (s*(x0*.42+x1*.58),y-4,z0*.28+z1*.72),(s*x1,y,z1)],
                 [3,w,.52*w,.08],[2,6,3,.09],ink=.46,thread=.22,axis=(-1,0,0),n=20)
        for x,z,h in [(110,1821,53),(108,1809,38)]:
            lock('ear_rose',[(s*(x-6),7,z),(s*x,8,z+16),(s*(x+10),9,z+h)],
                 [7,6,.13],4,axis=(-1,0,0),ink=.43,n=16)
    finish('04 Cuplike fox ears with charcoal tips and nested down')


def forelocks():
    # Rounded base underneath the parting. Only the hairline along the forehead is exposed.
    dome = []
    for j in range(45):
        row = []
        for i in range(161):
            a = tau*(i/160-.5)
            b = (1.14+1.12*(1-max(0,cos(a))**2.8)+.32*max(0,-cos(a)))*(1-.999*j/44)
            row.append((103*sin(a)*sin(b),9-116*cos(a)*sin(b),1716+126*cos(b)))
        dome.append(row)
    strip('hair_fall',dome)
    finish('03 Fitted crown and temple underlayer')
    # Bridge the ends of the longitudinal locks at the crown with cross-combed roots.
    ball('hair_shadow',(0,8,1818),(57,74,29),52,26)
    lock('hair_sweep',[(0,33,1836),(0,0,1842),(0,-31,1835),(0,-62,1816)],
         [16,25,26,9],[5,7,9,6],n=40)
    for s in (-1,1):
        for j in range(4):
            y = -49+25*j
            h = 1847-4*abs(j-2)
            lock('hair_sweep',[(s*.3,y,1834),(s*13,y+4,h-3),
                 (s*34,y+14,h-6),(s*62,y+17,h-24),(s*93,y+23,h-70)],
                 [4,16,19,20,.2],[3,6,8,7,.15],axis=(0,s,0),ink=.32,n=22)
    # Small part on the character's left. Fringe sweeps across the nose, leaving
    # one eyebrow visible. Lower edges are fitted independently of the eye mesh.
    for i,(root,xmid,xend,z,width) in enumerate([
            (-10,-52,-45,1697,11),(-8,-36,-27,1695,13),
            (-4,-22,-12,1688,17),(0,-8,6,1683,17),(6,7,14,1686,14),(12,16,22,1685,9)]):
        y = -119+.007*xmid**2-.75*i
        lock('hair_bang',[(root,-50,1832),(xmid*.54,-85,1802),(xmid*.95,y+4,1753),
                          (xmid,y,1714),(xmid*.71+xend*.29,y+2,z+11),(xend,y+5,z)],
             [5,width*.9,width,width*.9,width*.49,.10],[3,8,7,5,3,.15],
             ink=.66,thread=.31,tilt=-.05)
    lock('hair_bang',[(1,-48,1828),(21,-80,1808),(39,-98,1768),(55,-93,1733),
                     (72,-76,1695)],[4,17,19,12,.2],[2,8,8,5,.14],ink=.76,thread=.38,tilt=-.37)
    for s in (-1,1):
        def mirror(points):
            return [(s*x,y,z) for x,y,z in points]
        # A large S curve, a tucked cheek lock, then the flipped temple wing.
        lock('hair_sweep',mirror([(0,-8,1840),(29,-32,1841),(68,-50,1811),
              (96,-44,1752),(107,-34,1697),(104,-29,1646),(91,-28,1584)]),
             [5,20,26,29,24,17,.1],[3,15,24,29,27,18,.1],ink=.88,thread=.38,tilt=-s*.65)
        lock('hair_bang',mirror([(-1,-44,1823),(21,-58,1836),(51,-78,1813),
              (80,-83,1768),(91,-74,1709),(86,-67,1654),(65,-66,1617)]),
             [1,12,20,23,21,15,.12],[2,8,12,16,17,11,.1],ink=.73,thread=.36,tilt=-s*.67)
        lock('hair_bang',mirror([(1,-50,1821),(37,-82,1803),(68,-96,1765),
              (81,-88,1713),(79,-80,1669),(57,-81,1642)]),
             [.1,14,14,12,10,.12],[.2,8,8,8,6,.1],ink=.54,tilt=-s*.49)
        lock('hair_sweep',mirror([(83,-18,1756),(99,-25,1712),(128,-31,1680),
              (156,-30,1665),(188,-26,1664)]), [9,19,21,12,.12],[5,12,15,9,.14],
             axis=(0,0,1),ink=.8,thread=.44)
        # A strand held by a two-pearl ferrule curves outward at the shoulder.
        for k in range(2):
            lock('hair_sweep' if k else 'hair_bang',
                 mirror([(69,-61,1652),(66,-70,1614),(72+k*4,-80,1577),
                         (90+k*9,-87,1526),(93+k*14,-90,1499),(76+k*21,-92,1484+k*4)]),
                 [4,6,9,9.7,6.1,.09],[4,5,6,6,3.8,.1],ink=.67,thread=.27,tilt=s*.23)
        for z,r in [(1625,4.8),(1612,5.7)]:
            ball('pearl',(s*66,-74,z),(r,r,1.19*r),18,12)
            closed('silver',[(s*66+5.5*cos(tau*j/24),-74+5.5*sin(tau*j/24),z-4) for j in range(24)],.84)
        beads('glaze',(s*66-1.5,-79,1615),1.4)
    lock('hair_bang',[(-7,-69,1817),(-46,-95,1784),(-58,-104,1738),
         (-58,-104,1705),(-54,-100,1692)],[.8,10,8,4,.1],[.7,6,5,3,.1],ink=.41)
    lock('hair_bang',[(1,-67,1820),(-8,-101,1786),(-14,-123,1735),
         (-8,-124,1702),(5,-120,1684)],[.2,8,9,6,.05],[.1,3,3,2,.1],ink=.41,thread=.2)
    def clear_lids(p):
        x,y,z = p
        # Fit the fringe around the brow ridge. Sweep the side locks away
        # from the lash ends without moving the pearls or temple wings.
        weight = exp(-((z-1687)/39)**4)
        if y < -32 and abs(x)>53:
            x += (1 if x>0 else -1)*7*weight*exp(-((abs(x)-74)/27)**2)
        if 1652<z<1757 and abs(x)<78 and y < -53:
            strength = min(1,(z-1652)/18,(1757-z)/23,(78-abs(x))/7,(-y-53)/9)
            depth = skin(x,z)-6
            diff = y-depth
            y -= strength*.5*(diff+(diff*diff+2)**.5)
        return V((x,y,z))
    finish('05 Side part curved cheek locks and pearl drops',clear_lids)


def hair():
    dyes()
    forelocks()
    ears()
    cascade()
    ornaments()


def cascade():
    """Split at the crown, turn around the shoulders, then gather into the back bells."""
    controls = [(1846, 14, 21, 16, 24), (1827, 34, 35, 46, 63),
                (1784, 54, 53, 58, 80), (1708, 62, 71, 63, 80),
                (1602, 78, 99, 77, 73), (1505, 107, 133, 103, 79),
                (1416, 124, 152, 113, 93), (1347, 127, 164, 102, 87),
                (1295, 146, 167, 70, 61), (1256, 182, 157, 30, 31)]
    centers = curve([(x,y,z) for z,x,y,w,d in controls],9)
    radii = curve([(w,d) for z,x,y,w,d in controls],9)
    for s in (-1,1):
        def sample(i,a,offset=0):
            x,y,z = centers[i]
            w,d = radii[i]
            t = i/(len(centers)-1)
            a += .3*sin(t*6.5)-.33*t
            wave = 2.6*cos(12*a+4*t)+1.4*cos(20*a+8*t)+1.7*sin(8*a-3*t)
            return V((s*(x+(w+offset+wave)*sin(a)),y+(d+offset+wave)*cos(a),z))
        rows = [[sample(i,tau*(j/112-.5)) for j in range(113)] for i in range(len(centers))]
        strip('dusty',rows,flip=s<0)
        # Long curved flutes with independent roots and tapered ends.
        count = 14
        for k in range(count):
            a = tau*(k/count-.5)
            rows = []
            for i in range(len(centers)):
                t = i/(len(centers)-1)
                drift = .06*sin(8*t+3*k)+.11*cos(5*t+k)*sin(pi*t)
                row = []
                for j in range(21):
                    u = j/20
                    angle = a+drift+(u-.5)*tau/count*1.4
                    amp = (2+(7+k%3)*sin(pi*t)**.7)*sin(pi*u)**.86
                    row.append(sample(i,angle,amp+.25))
                rows.append(row)
            strip(('hair_sweep','hair_fall','hair_sweep','hair_bang')[k%4],rows,flip=s<0)
            trace('hair_fine',[r[3] for r in rows],.61)
            if k%3==1:
                trace('hair_edge',[r[17] for r in rows],.48)
        lock('hair_sweep',[(s*5,40,1840),(s*18,131,1795),(s*25,161,1690),
              (s*34,195,1555),(s*57,237,1414),(s*90,238,1344),(s*179,184,1256)],
             [6,21,27,36,39,29,9],[4,10,12,17,20,15,7],axis=(-1,0,0),ink=.85,thread=.43)
        lock('hair_fall',[(s*2,17,1830),(s*6,105,1765),(s*10,134,1628),
              (s*18,166,1510),(s*33,161,1312)], [8,19,23,17,.2],12,axis=(-1,0,0),ink=.61)
        # Short brushes spreading below the ferrules, with a rounded cut end.
        for k in range(12):
            a = tau*k/12
            r = V((cos(a),sin(a),s*.36*cos(a)))
            points = [V((s*x,y,z))+r*w for x,y,z,w in
                      [(183,157,1254,19),(197,161,1209,33),(227,178,1148,50),
                       (250,194,1095,57),(252,197,1076+5*sin(4*a),46)]]
            lock('hair_sweep' if k%3 else 'hair_fall',points,[8,13,18,18,5],[4,7,9,7,2],
                 axis=(sin(a),-cos(a),0),ink=.65,n=20)
        ball('dusty',(s*244,194,1091),(46,46,25),28,14)
    finish('06 Twin sakura falls swept into two bell brushes')


def suzu(p,r,n):
    golden_bell(p,r,axis=n,mount_dir=-V(n))
    ax=V(n).normalized()
    ball('ink_dark',p+ax*(.98*r),(r*.207,r*.13,r*.19),16,12)
    # A dark undercut makes the spun metal seam legible from the front.
    b=ax.cross(V((1,0,0))).normalized()
    a=b.cross(ax)
    for h,material,width in [(.12,'gold_dark',.045),(.04,'gold_bright',.053)]:
        closed(material,[p+r*(h*ax+1.03*(a*cos(tau*i/52)+b*sin(tau*i/52)))
                         for i in range(52)],r*width,9)


def ornaments():
    for s in (-1,1):
        cb = V((s*185,197,1253))
        closed('crimson_deep',[(s*182+39*cos(tau*j/44),158+39*sin(tau*j/44),1255) for j in range(44)],6)
        suzu(cb, 51, (s*.19,.83,-.5))
        bow=cb+V((s*14,47,-26))
        for j in range(4):
            a=j*pi*.5+.1*s
            dx=V((cos(a),-.03*s,-sin(a)))
            dz=V((sin(a),.06,cos(a)))
            pts=[bow+dx*x+dz*z+V((0,y+4,0)) for x,z,y in
                 [(0,0,0),(35,15,6),(56,5,5),(53,-12,3),(34,-17,0),(0,0,0)]]
            trace('crimson_cord',curve(pts,8),5.2,10)
        ball('crimson_deep',bow,(12,10,12))
        beads('gold_bright',bow+V((0,10,0)),5.5)
        knots = [(101,2,1730),(129,2,1742),(163,2,1735),
                 (171,0,1720),(159,0,1710),(128,-2,1721),(104,0,1726)]
        trace('crimson_cord',curve([(s*x,y,h) for x,y,h in knots],8),3.85,10)
        path('crimson_cord',[(s*112,0,1734),(s*156,3,1693),(s*173,2,1658),
                             (s*167,0,1633),(s*132,0,1634)],3.42)
        path('crimson_cord',[(s*111,-7,1702),(s*125,-20,1669),(s*132,-37,1634),
                             (s*145,-44,1596),(s*166,-40,1580)],2.4)
        for x,y,z,r in [(132,-38,1634,20),(145,-45,1597,13.5),(170,-42,1581,11.5)]:
            suzu(V((s*x,y,z)),r,(s*.18,-.71,-.69))
        for j,(end_x,end_z) in enumerate([(305,1456),(218,1422)]):
            start = (s*169,-41,1581) if not j else (s*144,-38,1598)
            end = V((s*end_x,12 if j else -24,end_z))
            path('crimson_cord',[start,(s*(217 if not j else 161),-42,1536),
                                (s*(267 if not j else 204),-35 if not j else 3,1491),end],2.62,10)
            tassel(end,length=39,spread=8.2,axis=(s*.42,.04,-.94),k='crimson_tassel')
            beads('gold_bright',end,7.8)
    finish('07 Suzu triplets temple loops and knotted bell ties')
