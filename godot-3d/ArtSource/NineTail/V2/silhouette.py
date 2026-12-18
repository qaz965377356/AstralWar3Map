"""Shaped open sleeves, ankle-length silk falls and the hooked silver brush."""
from studio_nt import (V, np, sin, cos, pi, tau, gauss, curve, path, trace, strip, sheet,
                       closed, ball, finish, beads, linepair, chinese_knot, petal, tassel,
                       sakura_flower)
from tresses import lock


def sleeves():
    for s in (-1,1):
        # Ring controls around the arm at the smocked band, elbow and wrist.
        # The cuff descends behind the fingers to the closed bottom of the sleeve.
        upper = [(215,0,1436),(197,-32,1429),(166,-43,1417),(134,-31,1404),
                 (126,0,1402),(135,31,1405),(166,43,1417),(203,34,1429)]
        elbow = [(255,0,1309),(243,-41,1303),(215,-56,1291),(186,-45,1275),
                 (171,0,1269),(186,43,1277),(215,56,1291),(245,40,1301)]
        # One unbroken open cuff, with a front edge over the wrist, deep return
        # behind the hand and a low point below the skirt. Each pattern ring
        # has 96 intervals, avoiding a slit or a seam at the wrist.
        cuff_rim = [(383,-47,1092),(365,-91,1072),(326,-117,1033),(306,-120,989),
                    (302,-107,951),(295,-80,903),(272,-41,840),(252,32,758),
                    (236,100,684),(264,150,703),(315,172,763),(349,157,847),
                    (362,131,926),(368,94,979),(373,59,1027),(380,14,1067)]
        def ring(points,steps):
            return curve([points[-1],*points,*points[:2]],steps)[steps:-steps]
        root,elbow,end = ring(upper,12),ring(elbow,12),ring(cuff_rim,6)
        outer,inner,tex = [],[],[]
        for i in range(53):
            t = i/52
            front,back,tx = [],[],[]
            for j,(a,b,c) in enumerate(zip(root,elbow,end)):
                u = j/96
                ph = tau*u
                if i<=16:
                    p = a.lerp(b,i/16)
                    p.x -= 2*sin(i*pi/16)
                else:
                    f = (i-16)/36
                    p = b.lerp(c,f)
                    p.x += sin(pi*f)*(12-16*cos(ph)-7*sin(ph))
                    p.y += sin(pi*f)*(6*cos(2*ph)-24*sin(ph))
                    p.z += sin(pi*f)*(1-cos(ph))*18
                fold = (4.5*sin(6*ph+5*t)+2.7*sin(4*ph-2*t))*sin(pi*t)
                p += V((fold*cos(ph),-fold*sin(ph),0))
                p.x *= s
                front.append(p)
                back.append(p+V((-2.6*s*cos(ph),2.6*sin(ph),1)))
                tx.append((.002+.996*u,max(.008,min(.992,(p.z-666)/773))))
            outer.append(front)
            inner.append(back)
            tex.append(tx)
        sheet('hanging_silk',outer,tex,False,flip=s<0)
        strip('lining',inner,flip=s>0)
        linepair('cream',outer[-1],inner[-1],3)
        trace('edging',outer[-1],1.55,8)
        trace('petal_tint',outer[-2],1.42)
        trace('cream',outer[-3],.94)
        # Shoulder flounce and a real two-strand braided band.
        def band(a,b,g=0):
            r = 43+6*b+g
            x = 174-12*b+r*cos(a)
            return V((s*x,2-r*sin(a),1400+47*b+15*cos(a)+b**3*6*cos(a*5)))
        for layer in range(2):
            cuff = []
            for i in range(14):
                b = i/13
                rr = []
                for j in range(97):
                    a = tau*j/96
                    lift = b**4*(9+15*max(0,cos(5*a))**3) if layer else 0
                    rr.append(band(a,b,-3*layer)+V((s*b*b*5*cos(a),0,lift)))
                cuff.append(rr)
            strip('cream' if layer else 'petal_tint',cuff,flip=s>0)
            if layer:
                trace('silver',cuff[-1][31:],1.15)
            else:
                trace('wine',cuff[-1],1.36)
        # Fanned inner facing, sewn along the upper smocking line.
        for root,tip,w in [((144,-44,1428),(195,-32,1490),14),
                           ((154,-45,1434),(206,-28,1476),11)]:
            def facing(t,u,h):
                x,y,z = V(root).lerp(V(tip),t)
                return V((s*(x+u*.76),y-h-9*sin(pi*t),z-u*.64+6*sin(pi*t)))
            petal('cream',facing,w,4.3,22,flip=s<0)
        for j in range(8):
            a = .36+.21*j
            beads('ivory_glow',band(a,.63,4),1.23)
        for strand in (0,1):
            cord = []
            for j in range(257):
                a = tau*j/256
                ph = a*23+pi*strand
                cord.append(band(a,.32+.064*sin(ph),2.8+2*cos(ph)))
            trace('crimson_cord' if strand else 'wine',cord,4.8,8)
        trace('gold_thread',[band(tau*j/100,.07,2) for j in range(101)],1.19)
        knot = V((s*211,-30,1427))
        for angle in (-.51,.54,1.71):
            ray = V((s*sin(angle),.46*sin(angle),cos(angle)))
            lateral = V((s*cos(angle),.46*cos(angle),-sin(angle)))
            wire = [knot+ray*d+lateral*w+V((0,-5,0)) for d,w in
                    [(0,0),(14,5),(21,0),(14,-5),(0,0)]]
            trace('gold_thread',curve(wire,6),1.94,8)
        beads('champagne',knot+V((0,-5,0)),4.8)
        for l in (-1,1):
            tip = knot+V((s*(8+8*l),-4,-31))
            path('crimson_cord',[knot,knot+V((s*(10*l+6),-5,-12)),tip],2.7)
            ball('crimson_silk',tip,(4.8,4.8,7.3))
    finish('11 Lined furisode with split opening and braided epaulets')


def falls():
    for s in (-1,1):
        crimson = [(105,123,1230,28),(115,170,1160,42),(146,200,1040,48),
                   (162,224,913,50),(182,246,778,52),(201,259,640,56),
                   (228,259,531,66),(236,268,455,55),(239,269,386,32),(255,279,357,2)]
        veil = [(82,120,1215,16),(119,178,1100,29),(146,196,921,31),
                (143,220,720,32),(146,230,510,35),(170,245,323,44),
                (239,323,184,58),(300,370,97,60)]
        for red,controls in [(False,veil),(True,crimson)]:
            rows = []
            for j,(x,y,z,w) in enumerate(curve(controls,9)):
                t = j/(len(controls)*9-9)
                row = []
                for k in range(29):
                    u = k/14-1
                    camber = (7+sin(t*9)*6)*(1-u*u)+4*sin(u*pi+t*8)
                    dz = 9*u*sin(t*6)
                    if not red:
                        dz += t**8*(26*u+12*sin(3*u)+29*gauss(u+.28,.06))
                    row.append(V((s*(x+u*w),y+camber-.18*w*u,z+dz)))
                rows.append(row)
            strip('streamer_crimson_gold' if red else 'veil_sakura_cloud',rows[::-1],flip=s>0)
            for k in (0,-1):
                trace('gold_thread' if red else 'petal_tint',[r[k] for r in rows],1.85 if red else 1.0)
            if not red:
                trace('petal_tint',rows[-1],1.2)
                continue
            trace('gold_thread',[r[25] for r in rows],1.15)
            garland = []
            for j,r in enumerate(rows[:51]):
                garland.append(r[round(16+6*sin(j*.14))]+V((0,4,0)))
            trace('gold_bright',garland,1.9)
            for i,j in enumerate([9,15,22,30,39,48]):
                p = garland[j]+V((0,2,0))
                sakura_flower(p,(0,1,.05),(0,0,1),[25,32,18,37,24,28][i],1,
                              'petal_tint' if i%2 else 'petal_rose','sakura_light')
            p = rows[65][14]
            ball('gold_thread',p,(29,28,29),20,14)
            for d in (-1,1):
                for ang in [-1.23,-.63,.12,1.02,2.14]:
                    def leaf(t,u,h):
                        dx = sin(ang)*t*79+cos(ang)*u
                        dz = cos(ang)*t*79-sin(ang)*u
                        return p+V((s*dx,d*(12+h+.18*abs(dx)),dz))
                    petal('gold_thread',leaf,21,5)
                sakura_flower(p+V((0,d*24,0)),(0,d,.1),(0,0,1),53,2,'petal_rose','petal_tint')
            tip = rows[-1][14]
            chinese_knot(tip,(0,1,0),(0,0,1),32,4.4,'crimson_cord')
            tassel(tip+V((s*8,2,-10)),length=109,spread=22,axis=(s*.49,.18,-.86),k='crimson_tassel')
    finish('14 Sakura garlands on red silk and flared cloud trains')


def brush():
    # One visible tail in both reference views. The upper locks wrap over a hooked core.
    lock('fox_tail_fur',[(0,109,1235),(0,190,1146),(0,251,1012),(0,285,870),
                         (4,337,765),(1,405,699),(-17,461,667),(-49,496,658)],
         [33,73,93,94,77,48,20,.15],[36,67,90,89,63,43,17,.2],
         axis=(-1,0,0),ink=.95,thread=.44,n=48)
    for s in (-1,1):
        lock('fox_tail_fur',[(s*9,167,1195),(s*46,244,1113),(s*85,289,993),
                           (s*101,308,907),(s*117,321,820)],
             [12,34,35,20,.17],[12,26,33,19,.19],axis=(-1,0,0),ink=.88)
        lock('frost',[(s*5,181,1194),(s*33,260,1105),(s*61,338,974),
                      (s*49,383,897),(s*8-18,405,819-38*s)],
             [13,36,51,36,.13],[12,31,38,27,.14],axis=(-1,0,0),ink=.98,thread=.41)
        lock('fox_tail_fur',[(s*44,221,1117),(s*75,270,1001),(s*86,302,845),
                             (s*74,373,763),(s*61-10,448,720)],
             [26,42,32,21,.23],[26,37,36,24,.21],axis=(-1,0,0),ink=.78)
    lock('frost',[(-8,186,1200),(-10,288,1094),(-28,363,999),(-36,391,936),(-64,408,882)],
         [9,33,39,26,.17],[9,25,26,16,.2],axis=(-1,0,0),ink=1,thread=.38)
    finish('15 Silver fox brush with overlapping tufts and smoke tip')
