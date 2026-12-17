from studio import *
from random import uniform as rnd,choice

PIV=V((0,6,1681))
ROT=Euler((.014,-.135,-.201)).to_matrix()
def head(p):return ROT@(V(p)-PIV)+PIV+V((-9,-14,0))
# A separate midface and cranial vault. Width maxima at different heights on the two axes.
outline=curve([(1624,1,2,-68),(1627,14,17,-54),(1637,33,43,-32),(1652,51,65,-16),
    (1675,69,85,-2),(1697,78,94,4),(1717,81,97,8),(1740,84,100,9),
    (1764,85,101,11),(1790,80,95,14),(1814,68,80,17),(1832,47,56,19),
    (1842,27,32,19),(1846,1,1,19)],12)
def plane(x,z):
    _,w,d,cy=interp(outline,z)
    f=sqrt(max(0,1-(x/w)**2))
    u=abs(x)
    y=cy-d*f
    y-=5.7*gauss(u-47,27)*gauss(z-1693,21)
    y+=4.1*gauss(u-36,27)*gauss(z-1719,16)
    y-=5.7*gauss(u-37,19)*gauss(z-1718,9)
    y-=3.3*gauss(u-35,34)*gauss(z-1736,12)
    y-=8*gauss(u,10)*gauss(z-1700,29)+10.5*gauss(u,8.8)*gauss(z-1682,8.5)
    y-=4.5*gauss(u-10,6)*gauss(z-1679,5)
    y-=4*gauss(u,24)*gauss(z-1658,13)+2.9*gauss(u,16)*gauss(z-1653,4.5)
    y-=2.9*gauss(u-6,10)*gauss(z-1661,3.5)
    y-=3*gauss(u,14)*gauss(z-1636,9)
    return y
def face():
    rows=[];mapping=[]
    for z,w,d,cy in outline:
        row=[];uv=[]
        for j in range(192):
            a=tau*j/192
            x=w*sin(a)
            y=plane(x,z) if cos(a)>0 else cy-d*cos(a)
            row.append((x,y,z))
            u=.5+x/165
            v=.632+(z-1718)/155-.023*gauss(z-1719,10)*sin((z-1719)*.12)
            if cos(a)<0:u=.01
            uv.append((max(.005,min(.995,u)),max(.01,min(.99,v))))
        rows.append(row);mapping.append(uv)
    sheet('face',rows,mapping)
    for s in (-1,1):
        ball('skin',(s*80,1,1698),(12,15,25),32,24)
        ball('rose',(s*86,-7,1698),(7,10,16),20,12)
        path('skin',[(s*81,-12,1684),(s*88,-13,1692),(s*94,-8,1714),(s*86,-6,1719),(s*78,-11,1713)],[2,3,3.2,3,1.5])
        beads('gold',(s*86,-10,1679),3)
        path('gold',[(s*86,-10,1679),(s*89,-12,1668),(s*90,-13,1656)],.63)
        ball('jade',(s*90,-13,1655),(2.8,2.8,6))
    finish('01 • Face and ears',head)
    for s in (-1,1):
        def at(x,z,r):return V((s*x,plane(x,z)-r,z))
        ridge=curve([(19,1712),(27,1719.8),(35,1722),(45,1722.2),(54,1719.8),(60,1719.6),(69,1725)],7)
        sweep('lid',[at(x,z,.54) for x,z in ridge],
              [.09+1.17*sin(pi*(i/(len(ridge)-1))**1.65)**.75 for i in range(len(ridge))],8)
        for i in range(21):
            x,z=ridge[8+i]
            a=i/21
            p=at(x,z,.99)
            path('black',[p,p+V((s*(1+3*a),-2.7,.6)),p+V((s*(1+6*a),-3,3+a*2+rnd(-1,1)))],[.29+.23*a,.23,.023],6,steps=4)
        for x in (35,45):
            beads('white',at(x,1718 if x==35 else 1715,.55),.74 if x==35 else .32)
    finish('02 • Upper eyelashes and eye lights',head)
def lock(points,widths,key='moon',guide=(1,0,0),thick=.38,threads=9,xf=None,twist=0):
    """Swept lenticular locks. Each carries continuous longitudinal UVs and fine offset fibres."""
    p=curve(points,9); w=curve([(r,0) for r in widths],9)
    if xf:p=[xf(q,i/(len(p)-1)) for i,q in enumerate(p)]
    if threads<0:
        sweep(key,p,[max(.02,v.x) for v in w],5,.8)
        return
    rows=[];mapping=[];frames=[]
    axis=V(guide)
    u0=rnd(.15,.85)
    for i,q in enumerate(p):
        t=i/(len(p)-1)
        tangent=(p[min(len(p)-1,i+1)]-p[max(i-1,0)]).normalized()
        axis=(axis-tangent.dot(axis)*tangent).normalized()
        up=tangent.cross(axis)
        a=twist*t
        l=axis*cos(a)+up*sin(a)
        n=tangent.cross(l)
        r=max(.09,w[i].x)
        frames.append((l,n,r))
        row=[];uv=[]
        for j in range(20):
            angle=j*tau/20
            wave=1+.044*sin(7*angle+.91*t)
            row.append(q+r*(cos(angle)*l+sin(angle)*thick*n*wave))
            uv.append((u0+.31*cos(angle),1-t))
        rows.append(row);mapping.append(uv)
    sheet(key,rows,mapping)
    for j in range(threads):
        phase=rnd(-pi,pi)
        swing=rnd(-.34,.34)
        offset=rnd(.25,1.24) if j%5 else rnd(2,6)
        start=rnd(0,.22)
        end=rnd(.85,1)
        line=[];rs=[]
        for i,q in enumerate(p):
            t=i/(len(p)-1)
            if not start<=t<=end:continue
            a=phase+t*swing
            l,n,r=frames[i]
            fly=offset*sin(pi*(t-start)/(end-start))
            line.append(q+l*((r+fly)*cos(a))+n*((thick*r+fly)*sin(a)))
            rs.append(.018+(.116+.062*(j%3))*sin(pi*(t-start)/(end-start))**.56)
        sweep(choice(['wisp','light','strand','wisp','light']),line,rs,4)
def cap():
    # Shallow hairline in front, lower temporal sides, deep rounded occiput.
    rows=[]
    for j in range(47):
        row=[]
        for i in range(144):
            a=tau*i/144
            b=.001+(1.02+1.22*((1-cos(a))/2)**.72)*(1-j/46)
            row.append((94*sin(b)*sin(a),12-109*sin(b)*cos(a),1747+113*cos(b)))
        rows.append(row)
    grid('roots',rows,cap=True)
    finish('03 • Scalp',head)
    for s in (-1,1):
        for i in range(16):
            t=i/15
            y=-79+183*t
            r=sqrt(1-((y-14)/116)**2)
            h=rnd(-1.4,3)
            pts=[]
            for j in range(7):
                a=-.12+j*.268
                pts.append((s*(101+h)*r*sin(a),y+sin(j*pi/6)*18+max(0,j-3)**2*2.8*(1-t),1745+(119+h)*r*cos(a)+3*sin(t*7+j*.41)+7*r*sin(j*.66)-(10*r if j==0 else 0)))
            pts.extend([(s*(91-15*t),y*.32+76,1704+14*t),(s*(72-24*t),106+28*t,1626+41*t)])
            lock(pts,[1,13,15,16,16,15,13,11,.2],choice(['moon','moon','pearlgrey','frost']),(0,1,0),.46,8)
    for i in range(9):
        x=i*3-20
        lock([(x,-81,1810),(x+3,-54,1843),(x-2,-10,1866),(x-3,23,1868),
              (x+3,71,1852),(2*x,105,1819),(x-29,130,1764),(x-41,135,1706)],
             [1,6,7,7,8,8,10,.15],choice(['moon','pearlgrey','frost']),(1,0,0),.56,6)
    for s in (-1,1):
        for i in range(8):
            f=i/7
            lock([(s*18,-28+65*f,1840),(s*77,-61+54*f,1810+28*f),(s*101,-58+67*f,1765+38*f),
                  (s*(111+5*sin(i)),-6+55*f,1720+46*f),(s*92,74+36*f,1714+21*f),
                  (s*52,121,1650+53*f)],[2,10,12,11,8,.04],choice(['frost','moon','pearlgrey']),(0,1,0),.51,11,twist=-.6*s)
    finish('04 • Crown and side sweep',head)
def fringe():
    # Open side part sweeping away from the eye. Broken contours at both temples.
    S=[
    ([(-20,-45,1826),(6,-75,1843),(32,-98,1814),(47,-104,1775),(74,-94,1750),(104,-59,1746),(125,-31,1772)],
       [3,17,22,20,15,7,.08],(0,1,-.6),.43),
    ([(-23,-24,1834),(6,-53,1851),(50,-65,1834),(73,-66,1790),(88,-57,1764),(106,-35,1753),(105,-2,1756)],
       [3,21,23,24,22,16,.1],(0,1,-.5),.5),
    ([(-16,-24,1832),(-9,-77,1837),(6,-106,1795),(28,-113,1756),(62,-99,1742),(85,-77,1740)],
       [2,8,12,9,5,.07],(1,0,0),.52),
    ([(-13,-51,1829),(-20,-89,1800),(-14,-112,1767),(4,-114,1737),(27,-107,1726)],
       [3,13,11,7,.06],(1,0,0),.42),
    ([(-14,-43,1841),(-45,-72,1845),(-72,-90,1802),(-78,-97,1756),(-95,-93,1718),(-120,-90,1691),(-143,-77,1693)],
       [4,19,23,21,14,5,.05],(0,1,-.5),.51),
    ([(-10,-47,1831),(-36,-93,1812),(-49,-108,1771),(-61,-104,1737),(-82,-102,1708),(-102,-89,1704)],
       [2,10,12,11,6,.06],(1,0,0),.48),
    ([(-18,-28,1851),(-54,-43,1849),(-89,-55,1802),(-100,-52,1751),(-107,-43,1705),(-114,-57,1669),(-144,-65,1615)],
       [3,16,20,22,19,10,.1],(0,1,0),.55),
    ([(-60,-33,1781),(-84,-67,1742),(-85,-72,1694),(-83,-82,1651),(-71,-105,1627),(-62,-125,1610)],
       [4,13,13,9,5,.05],(1,0,0),.4),
    ([(63,-47,1771),(79,-53,1733),(82,-49,1699),(78,-58,1664),(69,-79,1624),(70,-93,1602)],
       [4,9,6,5,2,.04],(1,0,0),.5)]
    for i,(pts,w,g,d) in enumerate(S):
        lock(pts,w,['moon','moon','frost','moon','frost','moon','moon','pearlgrey','moon'][i],g,d,26,twist=(-1)**i*.55)
        for j in range(5):
            a=rnd(-1.05,1.05);b=rnd(-.31,.31)
            q=[V(p)+V((a*r,-r*d*(1-abs(a))-.9-j*.76,r*b)) for p,r in zip(pts,w)]
            q[-1]+=V((rnd(-9,9),rnd(-6,6),rnd(-10,10)))
            lock(q,[.05]+[rnd(.3,1.05)]*(len(w)-2)+[.02],choice(['wisp','strand','light']),threads=-1)
    for j in range(9):
        y=j*.85
        pts=[(-22,-44,1837),(-19+y,-95,1803),(-16+y,-119,1767),(3+y,-122,1731),
             (24+y*2,-114,1716+2*j)]
        lock(pts,[.08,.34,.58,.26,.02],choice(['light','wisp','strand']),threads=-1)
    for s in (-1,1):
        for j in range(8):
            d=j-3
            pts=[(s*72,-55,1800),(s*(80+d*.8),-80,1741),(s*(88+d),-70,1684),
                 (s*(88+d),-80,1628+d*3),(s*(62+d*5),-96,1588+d*8)]
            lock(pts,[.2,1.8,.96,.49,.03],choice(['wisp','strand','light']),threads=-1)
    from random import getstate, setstate
    previous=getstate()
    # Tie the part to the temples with a few thinner, overlapping arcs.
    for i in range(8):
        w=i/7
        lock([(-21,-49,1816),(-16,-68,1830+w*8),(-2+13*w,-91,1821+17*w),
              (13+22*w,-108+w*9,1782+22*w),(39+16*w,-110+w*6,1758+18*w),
              (72+18*w,-93,1746+13*w),(102,-66,1748+15*w)],
             [1,3,5,6,5,2,.02],['pearlgrey','moon','moon','frost'][i%4],(1,0,0),.58,7,twist=.55)
    for i in range(4):
        v=i/3
        lock([(-14,-38,1823),(-23,-61,1844+4*v),(-38-13*v,-83,1834+5*v),
             (-54-12*v,-97,1809),(-68-8*v,-104,1766),(-84,-100,1733+6*v)],
             [.3,4,5,5,3,.03],['moon','frost'][i%2],(1,0,0),.55,6)
    setstate(previous)
    finish('05 • Fringe • sculpted locks and fibres',head)
def tresses():
    def flow(p,t):
        # Fade out the head rotation at the shoulder and carry the lengths away from the dress.
        q=head(p).lerp(p,min(1,max(0,(1700-p.z)/144)))
        f=max(0,min(1,(1510-q.z)/490))
        q.x+=f**1.6*(62+6*sin(.035*q.x))
        q.y+=f*17
        return q
    for i in range(23):
        t=i/22
        a=pi*(.03+.94*t)
        x=91*cos(a);y=102*sin(a);v=sin(i*7.12)
        fall=rnd(-128,109)+85*abs(cos(a))
        q=[(-13,32,1857),(x*.63,63+.44*y,1823),(x,32+y,1748),(x*1.08,32+y,1672),
              (x*1.13-15,62+y,1574),(x*1.26-42,114+.92*y,1453+v*26),
              (x*1.43-23+19*v,166+y*.93,1301+v*30),(x*1.58+62+26*v,170+y*1.21,1155+55*v),
              (x*1.32+57+47*v,191+1.37*y,1011+fall),(x*.91-4+33*v,215+y*1.22,953+fall),
              (x*.75-58+35*v,226+y,917+fall+v*69)]
        lock(q,[2,14,21,20,25,27,25,18,9,3.4,.06],choice(['moon','slate','frost','pearlgrey']),(0,1,0) if abs(x)>72 else (1,0,0),.53,14,flow,twist=rnd(-1.1,1.1))
    for i in range(13):
        x=rnd(-1,1);v=rnd(-1,1)
        pts=[(35*x,62,1839),(80*x,128,1752),(88*x,146,1645),(115*x-40,195,1485),
         (118*x-60+v*42,259,1333),(146*x+35,313,1177+v*31),(107*x+78+42*v,357,1023+v*82),
         (101*x+55*v,387,938+v*144),(91*x-49,362,922+v*162)]
        lock(pts,[2,7,12,17,19,16,9,3,.05],choice(['frost','moon','pearlgrey']),(1,0,0),.47,12,flow,twist=x)
    for j in range(33):
        s=(-1)**j
        x=rnd(75,116)*s
        c=rnd(-98,100)
        pts=[(x*.6,93,1795),(x,88,1663),(x-26,152,1545),(x*1.38-79,192,1387+c),
             (x*1.63-20,206,1218+c),(x*1.53+73,232,1129+c),
             (x*.87+45,263,988+c),(x*.48-22,317,996+c*.86)]
        lock(pts,[.4,1.5,3.1,3.4,3,2,.94,.03],choice(['moon','slate','pearlgrey']),(1,0,0),.48,3,flow,twist=.81*s)
    for j in range(11):
        x=102*sin(j*4.35)
        a=sin(j*7.89)
        pts=[(.6*x,108,1804),(x,137,1706),(x*1.1,164,1584),(x*1.21-60,232,1474),
            (x*1.18-82+23*a,306,1354+a*53),(x*1.43-24+40*a,337+a*42,1215+a*91),(x*1.34+42+36*a,345+a*46,1110+a*84),
            (x*1.14+37+21*a,392+a*37,1012+a*97),(x*.72-39,407,954+a*133),(x*.8-110,380,996+a*173)]
        lock(pts,[1,8,10,8,8+5*a,8+5*a,6+4*a,3,1,.02],choice(['pearlgrey','frost','moon']),(1,0,0),.41,7,flow,twist=a)
    finish('06 • Cascading hair • rear layers')
def plait():
    ctrl=curve([(80,18,1738),(96,16,1694),(102,-14,1651),(104,-77,1575),
                  (109,-115,1496),(110,-157,1426),(91,-171,1344),(89,-157,1292)],24)
    for j in range(3):
        pts=[];widths=[]
        for i,p in enumerate(ctrl[::3]):
            t=i/((len(ctrl)-1)/3)
            a=i*pi/6+j*tau/3
            q=p+V((17*cos(a),10*sin(2*a),3*sin(a)))*(1-.59*t)
            pts.append(q);widths.append(14.5-7*t)
        lock(pts,widths,['moon','pearlgrey','frost'][j],(1,0,0),.80,13)
    for z,r in [(1293,18),(1288,17),(1283,16)]:
        sweep('gold',[(89,-157,z),(89,-157,z-5)],r,32)
    for i in range(7):
        a=i*tau/7
        lock([(89,-157,1279),(90+12*cos(a),-152+11*sin(a),1257),(104+18*cos(a),-146+15*sin(a),1220),
          (113+21*cos(a),-149+15*sin(a),1177+13*sin(a)),(100+13*cos(a),-164,1156+14*sin(a))],
          [5,11,10,5,.03],'moon',(1,0,0),.55,6)
    finish('07 • Plait and clasp',lambda p: p+V((max(0,1425-p.z)*.088,0,83*max(0,min(1,(1456-p.z)/238)))))
def brooch():
    p=V((100,-74,1762))
    def goldline(points,r):
        pp=[p+V((x,x*.48,z)) for x,z in points]
        path('gold',pp,r,10)
        path('onyx',[q+V((0,-1.05,.2)) for q in pp],[x*.55 for x in r],8)
    for s in (-1,1):
        for i in range(5):
            goldline([(0,0),(12*s,6),(s*(23+i*1.5),16+i*2),(s*(45-i*4),24+i*5)],[1.3,3,2.4,.06])
    for i in (0,1):
        goldline([(-22,-1),(-10,2),(3,-1),(20,-6),(40+18*i,-29+i*15)],[.24,3.6,5,3,.05])
    beads('rim',p+V((-12,-8,4)),1.6)
    path('gold',[p,p+V((6,0,-8)),p+V((10,2,-20))],1.15)
    for key,dy,r in [('gold',0,8.4),('jade',-2.3,6.7)]:
        path(key,[p+V((10,dy,z)) for z in [-43,-40,-34,-23,-17]],[.3,r*.79,r,r*.34,.45],18,.67)
    beads('white',p+V((7,-6,-31)),1.3)
    finish('08 • Gilded swallow',head)
def portrait():
    face();cap();fringe();tresses();plait();brooch()
