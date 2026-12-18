"""Soft jaw, painted complexion, wraparound eyelids and plum irises."""
from studio_nt import (V, curve, finish, gauss, interp, np, paint, path, pi, pigment,
                       ramp, sheet, sin, cos, sqrt, strip, tau, trace, ball)

# Height, temple radius, depth radius, sagittal offset. Do not scale the neck.
PROFILE = curve([
    (1585, .5, .6, -78), (1588, 7, 10, -71), (1594, 21, 27, -57),
    (1603, 38, 47, -40), (1616, 56, 68, -24), (1631, 71, 83, -13),
    (1650, 81, 94, -6), (1672, 87, 100, -2), (1700, 91, 103, 1),
    (1736, 94, 105, 5), (1766, 92, 102, 8), (1793, 81, 94, 13),
    (1815, 61, 72, 16), (1828, 37, 45, 17), (1833, .3, .4, 18)], 10)


def skin(x, z):
    _, w, d, cy = interp(PROFILE, z)
    a = abs(x)
    f = sqrt(max(0, 1 - (a / max(.1, w))**2))
    # Flatten the facial plane below the fringe, retain a rounded skull at the sides.
    y = cy - d*f - 15.5*(1-f)*f*gauss(z-1678, 80)
    y -= (6.3*gauss(a-52, 25)*gauss(z-1656, 22)
          + 4.8*gauss(a-45, 28)*gauss(z-1678, 20)
          + 3.2*gauss(a-41, 26)*gauss(z-1699, 16)
          + 5.3*gauss(a, 9)*gauss(z-1667, 24)
          + 9.6*gauss(a, 8)*gauss(z-1650, 7.8)
          + 4.5*gauss(a, 21)*gauss(z-1622, 10)
          + 1.8*gauss(a-4, 8)*gauss(z-1623, 2.4)
          + 2.4*gauss(a, 10)*gauss(z-1617, 3.5)
          + 2.4*gauss(a, 12)*gauss(z-1603, 9))*min(1, f*4)
    return y


def paints():
    v, u = np.mgrid[0:1:1024j, -1:1:1024j]
    z = 1585 + v*248
    x = u * np.interp(z, [p.x for p in PROFILE], [p.y for p in PROFILE])
    a = np.abs(x)
    rgb = np.full((*v.shape, 3), (245, 214, 194), dtype='f')

    def glaze(m, color):
        rgb[:] += np.clip(m, 0, 1)[..., None]*(np.array(color)-rgb)

    def spot(cx, cz, w, h):
        return np.exp(-((a-cx)/w)**2-((z-cz)/h)**2)

    glaze(.55*spot(0, 1652, 58, 48), (255, 237, 215))
    glaze(.38*spot(53, 1653, 24, 14) + .18*spot(47, 1664, 21, 6), (250, 132, 125))
    glaze(.17*spot(54, 1652, 14, 6) * (np.cos(2.3*x-1.28*z) > .91), (216, 98, 114))
    glaze(.36*spot(45, 1690, 26, 10)+.25*spot(57, 1671, 16, 5), (187, 87, 118))
    glaze(.28*spot(0, 1648, 7.5, 8), (228, 138, 130))
    glaze(.62*spot(0, 1645, .58, 2.2), (142, 74, 74))
    glaze(.75*spot(.5, 1650, .8, 1.5), (255, 253, 236))
    glaze(.31*spot(0, 1621, 11, 2.7), (222, 113, 110))
    glaze(.78*spot(0, 1618, 3.7, .6), (255, 248, 239))
    glaze(.29*np.abs(u)**6 + .22*spot(0, 1726, 150, 29), (202, 124, 126))
    paint('face_porcelain', rgb, .78, .115, .055)

    v, u = np.mgrid[-1:1:768j, -1:1:768j]
    a = np.arctan2(v, u)
    r = np.hypot(v, u)
    rgb = np.full((*v.shape, 3), (61, 38, 82), dtype='f')
    fibers = np.sin(a*44+r*5)*.032 + np.cos(a*31-r*6)*.043
    glaze(.35-.91*v+fibers, (194, 128, 207))
    glaze(np.exp(-((r-.67)/.18)**2) * (.2-.68*v+fibers), (236, 161, 222))
    glaze(np.exp(-((r-.46)/.042)**2)*(.21-v), (243, 174, 221))
    glaze(np.clip((r-.82)*6, 0, 1)*.9, (52, 25, 56))
    glaze((.355-np.hypot(u, v*.88))*21, (65, 32, 84))
    # A faceted reflected arc above the dark limbal ring.
    crescent = np.exp(-((r-.63-.024*np.sin(9*a))/.103)**2)
    glaze(crescent*np.maximum(0,-v)*(.87+.26*np.sin(12*a)),(255,204,242))
    glaze(np.exp(-(u/.22)**2-((v+.21)/.16)**2)*.6, (128, 63, 137))
    glaze(.49*np.exp(-((u+.11)/.31)**2-((v-.14)/.2)**2), (228, 181, 229))
    glaze(.47*np.exp(-((u+.26)/.14)**2-((v+.29)/.12)**2), (254,210,242))
    for i in range(22):
        t = -pi*(.09+.8*i/21)
        rr = .59+.16*sin(i*1.74)
        glaze(.64*np.exp(-((u-rr*cos(t))/.033)**2-((v-rr*sin(t))/.055)**2), (255, 212, 226))
    paint('violet_iris', rgb, .69, .14, .08)
    ramp('shell', [(0,'e4bdbc'),(.12,'f6e8e7'),(.49,'fffaf6'),(.8,'dcc7d4'),(1,'9f7998')], .68, .08)
    ramp('kohl', [(0,'36192e'),(.35,'291327'),(.8,'4b2637'),(1,'824550')], .72, .05, spec=.04)
    pigment('lash', '351c2d', .72, .045, spec=.04)
    pigment('cinnamon', '853f51', .77, .06, spec=.035)
    pigment('carmine', '974b46', .75, .08, spec=.03)
    pigment('glaze', 'ffedf9', .58, .4, spec=.08)


def portrait():
    paints()
    rows, uv = [], []
    for z, w, d, cy in PROFILE:
        row, coords = [], []
        for i in range(241):
            a = tau*(i/240-.5)
            x = w*sin(a)
            row.append((x, skin(x,z) if cos(a) >= 0 else cy-d*cos(a), z))
            coords.append((.5+.499*sin(a), (z-1585)/248))
        rows.append(row)
        uv.append(coords)
    sheet('face_porcelain', rows, uv, False)
    for s in (-1,1):
        ball('skin_warm', (s*88, 0, 1666), (12, 14, 24), 24, 16)
    head = finish('01 Soft cheek planes and tapered jaw').data
    head.use_auto_smooth = True
    normals = []
    for vert in head.vertices:
        x,y,z = vert.co*1000
        guide = V((x*.51,y-21,(z-1698)*.47)).normalized()
        normals.append(vert.normal.lerp(guide, .91*gauss(z-1660,93)*min(1,max(0,(-y-5)/45))).normalized())
    head.normals_split_custom_set_from_vertices(normals)

    # Width, lower lid, upper lid, kohl thickness.
    lid = curve([(20,1675,1675.2,.2),(24,1672,1680.5,2.4),(30,1669,1685,4),
                 (39,1668,1687.7,5.3),(47,1668,1687.9,6),(55,1669,1686.9,5.6),
                 (60,1671.5,1685.4,5),(65,1676,1683.9,4),(67.2,1682,1682.3,3.4)], 8)
    for s in (-1,1):
        def point(x,z,h=1):
            return V((s*x, skin(x,z)-h, z))

        def sag(x,z,h):
            _,lo,hi,_ = interp(lid,x)
            return point(x,z,h+.016*max(0,(hi-z)*(z-lo)))

        def stroke(key, coords, rad, off=1.3):
            sizes = curve([(r,0) for r in rad],8)
            trace(key,[point(x,z,off) for x,z in curve(coords,8)], [p.x for p in sizes], 7)

        strip('shell', [[sag(x,lo+(hi-lo)*j/20,.62) for j in range(21)] for x,lo,hi,h in lid], flip=s>0)
        cx,cz,rx,rz = 42, 1678.5, 13.6, 14.3
        iris,uv = [],[]
        for j in range(87):
            u = .999*(j/43-1)
            x,r = cx+u*rx,rz*sqrt(1-u*u)
            _,lo,hi,_ = interp(lid,x)
            zs = np.linspace(max(lo,cz-r),min(hi,cz+r),25)
            iris.append([sag(x,z,.97) for z in zs])
            uv.append([(.5+.5*u, .5+.5*(z-cz)/rz) for z in zs])
        sheet('violet_iris',iris,uv,False,s>0)
        for x,z,w,h in [(-6.6,3.3,2.63,1.95),(-3,5.6,.96,.74),(6,-4,1.65,1.37),(-2,-7,1.04,.8)]:
            ball('glaze',sag(cx+s*x,cz+z,1.5),(w,.95,h),14,10)
        top = [[point(x,hi+(j/8)*h, 1.72+max(x-55,0)*.13) for j in range(9)] for x,lo,hi,h in lid]
        for x,z,h in curve([(67.2,1682.3,3.4),(70,1683.1,2.7),(74,1686.4,.08)],6)[1:]:
            top.append([V((s*x,top[-1][j].y+.28,z+j*h/8)) for j in range(9)])
        strip('kohl',top,flip=s>0)
        trace('lash',[r[0] for r in top],.39)
        stroke('lash',[(24,1672),(32,1668.6),(45,1668),(56,1669.4),(62,1673),(67.2,1682)],
               [.03,.28,.37,.48,.86,1.6],1.63)
        stroke('cinnamon',[(23,1686),(34,1694),(50,1697),(61,1693)],[.04,.49,.56,.06])
        stroke('cinnamon',[(20,1713),(33,1718),(49,1718),(65,1711)],[.3,1.35,1.26,.09])
        for x,z,dx,dz,r in [(49,1692,5,5.1,.94),(56,1690,6,4.9,1),(61,1688,7,3,.85),
                            (65,1685,7,1.5,.8),(46,1668,.8,-2,.3),(56,1669,1.4,-2,.42),(60,1671,2,-2,.42)]:
            p = point(x,z,2.36)
            path('lash',[p,p+V((s*dx*.65,-.4,dz*.46)),p+V((s*dx,-.6,dz))],[r,.48*r,.04],6)
        stroke('carmine',[(0,1621.5),(3,1621.3),(8,1621.7),(12,1622.8),(15,1624.6)],
               [.24,.3,.44,.5,.07],.48)
    finish('02 Lavender eyes double lids and a quiet smile')
