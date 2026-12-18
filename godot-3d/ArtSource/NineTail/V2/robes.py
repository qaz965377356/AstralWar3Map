"""NineTail V2. The robe is patterned around the posed arms and legs, in mm."""
from studio_nt import (
    V, np, sin, cos, pi, tau, sqrt, gauss, curve, interp, path, trace, strip,
    sheet, closed, loft, ball, finish, beads, sakura_flower, linepair, chinese_knot,
    tassel, scene, palette, pigment, petal)
import limbs
from tresses import lock
from brocade import textiles
from silhouette import sleeves, falls, brush
from studio_nt import bpy


def blossom(p, n, radius, layers=2):
    sakura_flower(p,n,(0,0,1),radius,layers,'petal_rose','petal_tint','gold_bright')


def torso():
    shape = curve([(1100,148,108),(1190,131,96),(1258,113,83),(1320,112,85),
                   (1368,127,95),(1417,136,94),(1478,139,83),(1514,126,73),
                   (1534,88,59),(1548,48,43),(1564,33,34),(1596,31,34),(1648,37,42)],8)

    def point(a,z,pad=0):
        _,w,d = interp(shape,z)
        sn,cs = sin(a),cos(a)
        front = max(0,cs)
        x = w*sn
        relief = (51*gauss(abs(x)-61,49)*gauss(z-1382,52)
                  - 12*gauss(x,17)*gauss(z-1400,45))*front**1.2
        relief += 2.1*gauss(z-1517+6*cos(a*4),5)*gauss(abs(x)-34,27)*front
        return V(((w+pad)*sn,-(d+pad)*cs-relief+4*gauss(z-1580,40),z))

    angles = [tau*(j/192-.5) for j in range(193)]
    shoulders = curve([(1380,0),(1405,3),(1422,35),(1440,55),(1475,48),
                       (1500,37),(1514,31),(1534,22),(1548,0),(1564,0)],6)
    def shoulder(a,z):
        p = point(a,z)
        if 1380 < z < 1548:
            p.x += interp(shoulders,z).y*sin(a)**5
        return p
    rows = [[shoulder(a,z) for a in angles] for z,_,_ in shape]
    uv = [[(j/192,(z-1100)/548) for j in range(193)] for z,_,_ in shape]
    sheet('skin_torso',rows,uv,False)
    finish('08 Continuous torso with sakura crest')

    # High collar with a split lower edge and hanging double tie.
    for s in (-1,1):
        col = []
        for i in range(17):
            u = i/16
            ring = []
            for j in range(65):
                a = pi*j/64
                z = 1541+7*gauss(a,1.2)-6*gauss(a-.23,.18)
                z += (1585-z)*u
                p = point(s*a,z,3.6)
                p.x += s*8*(1-u)**2*gauss(a,.55)
                p.y -= 4*gauss(a,.52)*(1-u)
                ring.append(p)
            col.append(ring)
        strip('cream',col,flip=s<0)
        for i in (0,-1):
            trace('gold_thread',col[i],1.35)
        trace('edging',[r[0] for r in col],.86)
        path('crimson_cord',[(0,-42,1561),(s*13,-42,1568),(s*21,-37,1564),
                              (s*15,-40,1556),(0,-43,1561),(s*3,-52,1546),
                              (s*4,-55,1538)],[2,2.35,2.3,2,2.1,2.2,2.8],9)
    for s in (-1,1):
        path('wine',[(0,-45,1562),(s*10,-44,1565),(s*17,-40,1563),
                     (s*10,-43,1559),(s*2,-45,1561)],.95)
        path('champagne',[(s*4,-55,1538),(s*4,-56,1535)],2.05)
    beads('gold_bright',(0,-46,1561),3.8)
    finish('09 Mandarin collar piped in old gold with red ties')

    # Woven foundation, with two overlapping gold-edged lotus petals per side.
    top = curve([(0,1360),(.18,1381),(.36,1388),(.54,1397),(.77,1405),
                 (1.1,1416),(1.5,1424),(1.91,1409),(2.64,1368),(pi,1357)],9)
    def cup(a,z,extra=0):
        p = point(a,z,7+6*gauss(z-1372,44)+extra)
        p.y -= 27*gauss(a,.29)*gauss(z-1352,33)
        p.y -= 16*gauss(abs(a)-1.13,.38)*gauss(z-1421,26)
        return p
    rows = []
    for i in range(43):
        rows.append([cup(a,1296+(interp(top,abs(a)).y-1296)*i/42) for a in angles])
    strip('cream',rows)
    # Under the folded side tabs, the piping is concealed.
    for border in (rows[-1][:49], rows[-1][74:119], rows[-1][144:]):
        trace('gold_thread',border,2.3,8)
    for s in (-1,1):
        for start,span,high,k,off in [(0,.27,17,'crimson_cord',4),
                                        (.12,.61,38,'petal_tint',6),
                                        (.17,.58,33,'cream',10),(.64,.71,22,'cream',6)]:
            petals = []
            for j in range(43):
                u = j/42
                a = start+span*u
                z = interp(top,a).y
                drop = 16*sin(pi*u)
                tip = high*u**1.27+8*sin(u*pi)+4*sin(u*2*pi)
                if k=='cream':
                    # Let the rim rise from the clasp, roll over and finish at the point.
                    tip += 5.5*sin(1.8*pi*u)*sin(pi*u)**.7
                petals.append([cup(s*a,z-drop+(tip+drop)*i/12,
                                       off+4*sin(pi*i/12)*sin(pi*u)) for i in range(13)])
            strip(k,petals,flip=s>0)
            if k=='cream':
                trace('gold_thread',[r[-1] for r in petals],2.05,9)
                trace('champagne',[r[-1]+V((0,-1.7,.5)) for r in petals],.71)
                trace('gold_thread',petals[-1],1.65,8)
        # A folded tab bridges the cup and sleeve braid over the underarm.
        # Continue from the folded petal itself, so the piping cannot poke
        # through the lining as the upper arm turns away from the camera.
        tab = curve([petals[27][-1], (s*139,-79,1428),(s*150,-64,1434),
                     (s*161,-49,1440)],7)
        edge = curve([petals[27][0],(s*137,-65,1396),(s*150,-50,1400),
                      (s*160,-46,1405)],7)
        linepair('cream',tab,edge,10,bulge=3,flip=s<0)
        trace('gold_thread',tab,1.92,9)
        path('gold_bright',[(0,-139,1350),(s*7,-146,1355),(s*14,-153,1358),
                             (s*20,-155,1354),(s*16,-154,1348),(s*7,-149,1348),
                             (0,-147,1352)],[1.9,1.9,1.8,1.7,1.7,1.85,1.9],10)
        path('champagne',[(0,-146,1358),(s*7,-149,1367),(s*14,-152,1362),
                          (s*17,-154,1355)],[1.6,1.9,1.5,.65])
        path('gold_thread',[(0,-140,1353),(s*24,-145,1345),(s*50,-151,1365),
                            (s*73,-147,1379)],[2.4,2,1.8,.45])
    ball('wine',(0,-137,1355),(11,11,10))
    ball('gold_thread',(0,-148,1353),(5,5,5),18,12)
    ball('crimson_silk',(0,-153,1353),(3.6,2,3.7),16,10)
    path('gold_bright',[(0,-148,1352),(0,-153,1340),(0,-161,1329)],[2.1,2.4,1.25])
    ball('wine',(0,-161,1327),(3.9,3,6.4))
    blossom(V((0,111,1317)),(0,1,0),42)
    beads('jade_bead',(0,126,1295),12)
    finish('10 Double lotus neckline with filigree clasp and back jewel')


def sash_flower():
    """Two folded whorls, scalloped edges, vein stitches and gilt stamens."""
    c = V((0,-164,1290))
    for layer,count,r,w,key in [(0,8,50,15.8,'petals'),(1,5,29,13.5,'corolla')]:
        for i in range(count):
            a = tau*i/count + (.27 if layer else .06)
            ray = V((sin(a),0,cos(a)))
            cross = V((cos(a),0,-sin(a)))
            rows,uv = [],[]
            for j in range(21):
                t = j/20
                row,tex = [],[]
                for k in range(15):
                    u = k/7-1
                    width = w*(.075+sin(pi*t**.88)**.72)*(.73+.42*t)
                    notch = 1-(.085 if layer else .052)*t**7*gauss(u,.31)
                    length = r*t*notch
                    height = 4+8*layer+7*t**2+3.5*sin(pi*t)*(1-u*u)+2.5*u*t
                    row.append(c+length*ray+width*u*cross+V((0,-height,0)))
                    tex.append((.015+.97*t,.5+.48*u))
                rows.append(row)
                uv.append(tex)
            sheet(key,rows,uv,False)
            vein = [row[7]+V((0,-.4,0)) for row in rows[3:16]]
            trace('petal_tint' if not layer else 'ivory_glow',vein,
                  [.08+.47*sin(pi*j/(len(vein)-1)) for j in range(len(vein))],6)
            trace('petal_rose' if not layer else 'petal_tint',[row[0] for row in rows],.38)
    ball('champagne',c+V((0,-16,0)),(6.8,4.5,6.8),18,12)
    for i in range(12):
        a = tau*i/12
        radius=10.6+1.6*sin(5*a)
        tip = c+V((radius*sin(a),-21,radius*cos(a)))
        path('gold_bright',[c+V((0,-17,0)),tip],.58,6)
        beads('ivory_glow',tip,1.23)


def obi():
    loft('wine',[(1218,141,103),(1250,132,98),(1308,126,100),(1333,132,111)],96)
    for z,w,d in [(1222,142,103),(1327,133,111)]:
        closed('gold_thread',[(w*cos(i*tau/96),d*sin(i*tau/96),z) for i in range(96)],2)
    for s in (-1,1):
        def prof(points):
            return curve([(x*s,y,z) for x,y,z in points],10)
        obi_panel=linepair('obi_fold',prof([(0,-112,1303),(68,-104,1331),(128,-56,1336),
                                      (165,24,1325),(124,107,1312),(0,128,1303)]),
                 prof([(0,-112,1242),(66,-108,1244),(133,-79,1230),
                       (167,16,1221),(125,107,1228),(0,128,1250)]),18,6,ink='wine')
        # Embroidered borders sit on the curved belt, under the lavender bow.
        for col in (1,16):
            trace('gold_thread',[p[col] for p in obi_panel],1.13)
        # Fit gilt leaves to the obi coordinates, including the turn around the waist.
        def fitted(row,col,lift):
            i,j=int(row),int(col)
            a,b=obi_panel[i],obi_panel[i+1]
            p=a[j].lerp(a[j+1],col-j).lerp(b[j].lerp(b[j+1],col-j),row-i)
            return p+V((s*lift*.52,-lift,0))
        for angle,length,bend in [(-1.9,7,.45),(1.1,10,.4),(5,8,.65)]:
            def leaf(t,u,h):
                return fitted(18+angle*t+bend*sin(pi*t)+.14*u,13-t*length+.09*u,1.45+h)
            petal('gold_thread',leaf,9,2.2,18,flip=s<0)
            trace('champagne',[leaf(j/20,0,2.35*sin(j*pi/20)) for j in range(21)],.72)
        beads('champagne',fitted(18,13,1.6),4.4)
        linepair('lavender',prof([(0,-141,1298),(55,-144,1315),(97,-131,1289),(94,-110,1262),
                                  (47,-122,1267),(13,-139,1287)]),
                 prof([(0,-144,1275),(50,-140,1276),(88,-126,1248),(84,-112,1242),
                       (42,-126,1250),(11,-140,1273)]),14,4,ink='silvery')
        linepair('lavender',prof([(58,-136,1285),(94,-122,1254),(146,-89,1231),
                                  (170,-46,1226),(162,-1,1241)]),
                 prof([(49,-129,1257),(98,-121,1222),(153,-88,1196),
                       (179,-45,1199),(161,-3,1218)]),12,5,ink='silvery')
        # Keep the ribbon outboard of the white skirt panels all the way to the point.
        spine = curve([(25,-143,1288,11),(43,-165,1227,18),(70,-187,1145,22),
                       (99,-205,1051,23),(113,-227,1000,19),(114,-229,947,13),
                       (110,-226,905,.23)],9)
        rows = []
        for i,(x,y,z,w) in enumerate(spine):
            row = []
            for j in range(23):
                u = j/11-1
                row.append(V((s*(x+u*w),y-4*(1-u*u)+sin(i*.14)*u*4,z-5*u)))
            rows.append(row)
        strip('lavender',rows,flip=s<0)
        for j in (0,-1):
            trace('silvery',[r[j] for r in rows],.68)
        bead = V((s*46,-168,1255))
        path('crimson_cord',[(s*20,-156,1284),bead,(s*56,-181,1240)],2)
        tassel(bead,length=62,spread=12,axis=(s*.37,-.35,-.9),k='tassel_pink')
        beads('gold_bell',bead,10.3)
        for z in (-4,0,4):
            r = 10.8-.11*z*z
            closed('champagne',[bead+V((r*cos(tau*j/28),r*sin(tau*j/28),z)) for j in range(28)],.74)
        path('gold_thread',[(0,146,1240),(s*47,155,1235),(s*86,164,1217),
                            (s*83,163,1203),(s*65,166,1211)],[4,4,5,3,1.4])
        path('champagne',[(0,152,1240),(s*27,159,1228),(s*57,162,1221),
                           (s*79,162,1213)],[1.9,2.2,2.3,1.6])
        path('wine',[(0,144,1242),(s*35,155,1247),(s*83,153,1230)],4.4)
        linepair('wine',prof([(0,135,1303),(102,139,1326),(178,104,1327),(191,78,1293)]),
                 prof([(0,131,1249),(86,137,1222),(164,114,1215),(172,84,1220)]),
                 14,-13,ink='gold_thread')
    ball('gold_thread',(0,146,1250),(18,13,19),18,14)
    ball('jade_bead',(0,158,1250),(10,5,12),20,16)
    ball('wine',(0,-128,1291),(36,39,31),28,16)
    ball('gold_thread',(0,-155,1290),(34,10,30),26,12)
    sash_flower()
    finish('12 Wide obi with double sakura and full-length lavender ties')


def skirt():
    # Pleat openings are staggered above a scalloped white foundation.
    for outer in (False,True):
        for k in range(20):
            rows = []
            for i in range(27):
                t = i/26
                row = []
                for j in range(19):
                    u = j/18
                    a = tau*(k+u-.5)/20
                    fold = (2+7*t)*sin(tau*u+.36) if outer else 3*cos(2*tau*u)
                    x = (142+76*t+fold+(8 if outer else -8))*sin(a)
                    y = -(112+67*t+fold+(9 if outer else -8))*cos(a)
                    z = 1248-t*((278 if outer else 307)+13*cos(a)**4)+3*sin(tau*u)*t
                    row.append(V((x,y,z)))
                rows.append(row)
            strip('pleat_crimson' if outer else 'cream',rows,flip=True)
            trace('wine' if outer else 'silvery',rows[-1],1.58 if outer else .87)
    for s in (-1,1):
        rows,inside = [],[]
        for j in range(81):
            t = j/80
            front = .078+.51*t**1.77
            sweep = 2.6-.18*t
            row = []
            for k in range(81):
                u = k/80
                a = front+(sweep-front)*u
                fold = (4*sin(u*pi*6+2*t)+3*sin(14*u*pi))*t
                x = s*(145+152*t**1.22+fold)*sin(a)
                y = -(131+92*t**.84+fold)*cos(a)
                z = 1273-(264+79*sin(pi*u**.76)+22*u)*t
                row.append(V((x,y,z)))
            rows.append(row)
            inside.append([V((p.x*.973,p.y*.969,p.z-8*t**5)) for p in row])
        strip('kimono_sakura',rows[::-1],flip=s<0)
        strip('wine',inside,flip=s<0)
        for j in [0,-1]:
            linepair('crimson_silk',[r[j] for r in rows],[r[j] for r in inside],6)
            trace('wine',[r[j] for r in rows],3.7,9)
            trace('gold_thread',[r[j]+V((0,-2.7,0)) for r in rows],2.1)
        linepair('crimson_silk',rows[-1],inside[-1],6)
        trace('gold_thread',rows[-1],2.3)
        trace('wine',inside[-1],3)
        for j in (1,6):
            trace('gold_thread',[r[j] for r in rows],1.4 if j==1 else .96)
        center = rows[65][20]
        for a in [-.83,-.32,.39]:
            def leaf(t,u,h):
                return center+V((s*(t*45*sin(a)+u*cos(a)+3),-h-3,t*45*cos(a)-u*sin(a)))
            petal('gold_thread',leaf,10,3)
        chinese_knot(center+V((s*4,-6,0)),(s*.52,-.85,0),(0,0,1),22,2.4,'gold_thread')
    finish('13 Sakura overskirt pleated crimson underskirt and white hem')


def pose_limbs():
    pigment('skin_warm','efcbb2',.74,.062,spec=.055)
    pigment('shoe_lacquer','211d23',.38,.03,.11,.25)
    limbs.build_limbs()
    for s in (-1,1):
        name = '22 Right arm' if s<0 else '23 Left arm'
        bpy.data.objects.remove(bpy.data.objects[name],do_unlink=True)
        arm = curve([(140,3,1487,4),(150,3,1465,16),(160,3,1440,24),
                     (169,3,1414,29),(204,6,1296,26),
                     (235,-3,1174,25),(261,-11,1082,18),(270,-14,1052,15),
                     (272,-16,1040,11)],8)
        strip('skin_warm',[[V((s*(x+r*cos(a)),y+r*sin(a),z)) for a in
                           (tau*j/40 for j in range(41))] for x,y,z,r in arm],flip=s>0)
        finish(name)
    for obj in scene.objects:
        if obj.name[:2] not in {'22','23','24','25','26'}:
            continue
        vs = obj.data.vertices
        xyz = np.empty(3*len(vs),dtype='f')
        vs.foreach_get('co',xyz)
        x,y,z = xyz.reshape(-1,3).T
        sign = np.sign(x)
        slide = np.interp(z,[.89,1.052,1.18,1.296,1.44,1.56],[.078,.073,.051,.016,.008,.003])
        x += sign*slide
        y -= .023*np.clip((1.3-z)/.25,0,1)
        z -= .021*np.clip((z-1.4)/.09,0,1)
        vs.foreach_set('co',xyz)
        obj.data.update()


def hem_details():
    # Embroidered stocking scrolls, anklet tassel and gold clasps. Keep the leg,
    # shoe and accessories in the same local coordinates until the last step.
    def fuse(key):
        original = next(o for o in scene.objects if o.name.startswith(key))
        trim = finish('Trim')
        bpy.ops.object.select_all(action='DESELECT')
        for obj in (original,trim):
            obj.select_set(True)
        bpy.context.view_layer.objects.active = original
        bpy.ops.object.join()

    def on_tights(a,z,depth):
        p = limbs.leg_section_pt(a,interp(limbs.leg_contours,z),-1)
        return limbs.leg_pose(p+V((p.x,p.y,0)).normalized()*depth,-1)
    for side in [-1,1]:
        for i in range(2):
            pts,rs = [],[]
            for j in range(65):
                t=j/64
                r=(14 if i else 23)*(1-.88*t)
                a=.43+(.8+i*.16)*tau*t
                x=(38 if not i else 19)+r*cos(a)
                z=(797 if not i else 815)+r*sin(a)
                pts.append(on_tights(side*x/72,z,2.7))
                rs.append(.34+sin(pi*t)**.69*(6.5 if not i else 4.2))
            trace('gold_thread',pts,rs,9)
    p=limbs.leg_pose(V((-39,-26,130)),-1)
    tassel(p,length=30,spread=4.5,axis=(-.19,0,-1),k='crimson_tassel')
    beads('gold_bell',p,7)
    fuse('18')
    for s in (-1,1):
        p = limbs.leg_pose(V((0,-118,59)),s)
        for h in (-1,1):
            path('gold_thread',[p+V((0,0,-5)),p+V((h*8,1,3)),
                                p+V((h*10,4,5)),p+V((h*6,0,-3)),p+V((0,-3,-9))],
                 [1.5,1.8,1.1,1.9,.8])
        beads('gold_bright',p,3.3)
        fuse('20' if s<0 else '21')
    for obj in scene.objects:
        if obj.name[:2] not in {'16','17','18','19','20','21'}:
            continue
        vs = obj.data.vertices
        xyz = np.empty(len(vs)*3,dtype='f')
        vs.foreach_get('co',xyz)
        x,y,z = xyz.reshape(-1,3).T
        side = 1 if obj.name[:2] in {'17','19','21'} else -1
        toe = np.clip((-y-.061)/.11,0,1)
        axis = side*(.092 if side==-1 else .097)
        local = x-axis+side*(.09 if side==-1 else .17)*(y-(.01 if side==1 else -.005))
        # Round out the almond toe and slightly turn the shoe inward.
        z += np.clip((.026-z)/.024,0,1)*np.clip((-y-.134)/.053,0,1)**1.3*(.004+9*local**2)
        arch = np.clip((abs(local)-.018)/.018,0,1)
        z += .010*arch**2*np.clip((.029-z)/.028,0,1)*np.clip((-y-.07)/.018,0,1)
        z += side*local*.37*np.clip((.029-abs(z-.132))/.017,0,1)
        x -= side*.011*toe
        x += local*(.04*toe-.06*np.exp(-((z-.795)/.19)**2))
        x -= side*.007*np.clip((.49-z)/.25,0,1)
        z += .025*np.exp(-((z-.837)/.133)**2)
        vs.foreach_set('co',xyz)
        obj.data.update()


def dress():
    textiles()
    torso()
    obi()
    skirt()
    pose_limbs()
    hem_details()
    sleeves()
    falls()
    brush()
