"""星庭的四域入口、外墙、星空和浮岛。所有本地模型的 +Y 指向场外。"""
from pathlib import Path
from math import sin, cos, pi
import random
from PIL import Image

import mdx800_codec
import war3_art_lib

GEMS = [(103,194,255), (64,201,142), (255,106,37), (169,103,243)]


def atlas():
    im = Image.new("RGB", (256,256))
    px = im.load()
    rng = random.Random(211)
    for index, color in enumerate([(55,67,91),(168,183,201),(200,143,61),(228,216,180),*GEMS]):
        for y in range(128):
            for x in range(64):
                u, v = x/63, y/127
                if index < 2:
                    vein = sin(31*u + 20*v + 1.8*sin(18*v+4*u))
                    level = .93 + .08*vein - .17*(vein > .97) + rng.uniform(-.045,.045)
                    level *= .74+.26*sin(pi*u)**.35
                elif index < 4:
                    level = .72+.37*sin(3*pi*u)**2+.23*sin(pi*v)**10
                else:
                    level = (.4+1.02*(1-v))*(.70 + .30*(u > v) + .22*(u < .08))
                px[x+64*(index%4),y+128*(index//4)] = tuple(min(255, round(c*level)) for c in color)
    return im


def outlets(direction):
    # 避让拱门和柱座，水口两侧用不规则岩脊收边。
    for sign in (-1,1):
        for i, offset in enumerate((524,1100,1825)):
            width = [39,98,65,47][direction] * (.68 if i == 0 else 1)
            yield sign*(offset + sign*23*(i-1)), width


def geometry(direction, part="gate"):
    vertices, faces, uv = [], [], []
    def panel(points, tile):
        i = len(vertices)
        vertices.extend(points)
        faces.append(tuple(range(i,i+len(points))))
        u,v = (tile%4)/4,(tile//4)/2
        uv.append([(u+x/4,v+y/2) for x,y in [(.05,.96),(.95,.96),(.95,.04),(.05,.04)][:len(points)]])

    def drum(x, y, z, h, r, top, tile, sides=8, lean=0):
        def ring(cx, radius, elevation):
            return [(cx+radius*cos((2*k+1)*pi/sides),y+radius*sin((2*k+1)*pi/sides),elevation)
                    for k in range(sides)]
        low, high = ring(x,r,z), ring(x+lean,top,z+h)
        for k in range(sides):
            panel([low[k-1],low[k],high[k],high[k-1]],tile)
            panel([high[k-1],high[k],(x+lean,y,z+h)],tile)

    def gem(x,y,z,h,r,lean):
        drum(x,y,z,h*.68,r*.84,r,4+direction,5,lean*.68)
        drum(x+lean*.68,y,z+h*.68,h*.32,r,1,4+direction,5,lean*.32)

    def arch(inner, outer, thickness, tile):
        for step in range(14):
            a,b = step*pi/14+.003,(step+1)*pi/14-.003
            def pt(r,t,y):
                return (r*cos(t),y,348+r*sin(t))
            for face in (-thickness,thickness):
                panel([pt(inner,a,face),pt(outer,a,face),pt(outer,b,face),pt(inner,b,face)],tile)
            for r in (inner,outer):
                panel([pt(r,a,-thickness),pt(r,a,thickness),pt(r,b,thickness),pt(r,b,-thickness)],tile)

    def block(x,y,z,w,d,h,tile):
        corners = [(x-w,y-d),(x+w,y-d),(x+w,y+d),(x-w,y+d)]
        for k,(px,py) in enumerate(corners):
            qx,qy = corners[(k+1)%4]
            panel([(px,py,z),(qx,qy,z),(qx,qy,z+h),(px,py,z+h)],tile)
        panel([(px,py,z+h) for px,py in corners],tile)

    def column(x,y,z,h):
        drum(x,y,z,28,104,92,0)
        drum(x,y,z+28,12,92,88,2)
        drum(x,y,z+40,28,81,64,1)
        drum(x,y,z+68,h,59,48,1,10)
        for j in range(5):
            angle = 2*pi*j/5
            drum(x+51*cos(angle),y+51*sin(angle),z+68,h,6,4,2,4)
        drum(x,y,z+h+68,16,66,70,2)
        drum(x,y,z+h+84,23,72,92,1)
        drum(x,y,z+h+107,8,93,93,2)
        drum(x,y,z+h+115,14,89,74,0)
        drum(x,y,z+h+129,7,60,54,1)
        gem(x,y,z+h+136,95,26,0)

    rng = random.Random(37+direction)
    if part == "rim":
        # 场内平面到边缘为 128，台阶与立柱全部在寻路边界之外。
        # 嵌铜压边由独立的倒角石块和宝石组成，露出地面，保留中线入口。
        for sign in (-1,1):
            for j in range(12):
                x = sign*(310+j*195)
                block(x,61,-5,96,51,10,0)
                block(x,22,5,96,5,5,2)
                block(x,96,5,96,8,7,2)
                if j%2 == 0:
                    drum(x,61,4,8,52,40,2,4)
                    drum(x,61,12,12,34,16,4+direction,4)
                if j%3 == 2:
                    for d in (-1,1):
                        panel([(x,16,6),(x+d*89,-69,6),(x+d*89,-55,9),(x,30,9)],2)
        # 只占据每一侧的右角，四次旋转后正好闭合。
        block(2540,-20,-4,124,124,11,0)
        for radius,z,tile in [(128,7,2),(102,15,0),(79,24,2),(57,33,4+direction)]:
            drum(2540,-20,z,9,radius,radius*.86,tile,8)
        gem(2540,-20,42,104,42,16)
        height = [1.15,0.86,0.64,1.02][direction]
        for x,width in outlets(direction):
            for sign in (-1,1):
                for k in range(4):
                    r = rng.uniform(43,85)
                    bx = x + sign*(width+.56*r)
                    by = 172 + k*72
                    h = rng.uniform(98,183) * (1.35 if direction == 2 else 1)
                    drum(bx,by,-94,h,r*.85,r,0,6)
                    if k == 2 or direction == 2:
                        gem(bx,by,h-105,r*1.45,r*.58,sign*r*.43)
            drum(x,172,30,18,width*1.19,width*1.08,4+direction,9)
        # 以 2560 为原点，石槛连接泉台外圈和整段阶梯。两侧压入墙脚，避免斜视漏缝。
        block(0,64,-38,230,155,44,0)
        for sign in (-1,1):
            block(sign*205,64,6,8,155,3,2)
            block(sign*184,64,6,3,155,2,3)
        for y in (-81,208):
            block(0,y,6,196,5,2,2)
        for r,z,tile in [(74,6,2),(66,9,0),(45,12,4+direction)]:
            drum(0,128,z,3,r,r*.93,tile,12)
        # 门槛底纹指向泉台，星仪与宝石底座共用距场心 2688 的轴线。
        for sign in (-1,1):
            panel([(0,40,7),(sign*80,-8,7),(sign*80,-20,7),(0,28,7)],2)
            panel([(0,3,7),(sign*80,-45,7),(sign*80,-51,7),(0,-3,7)],3)
        # 每级实体压住下一级 2 码，末级仍高于 z=-112 的星空。
        for k in range(8):
            z = 2-14*k
            block(0,238+42*k,z-28,226,22,28,1)
            block(0,220+42*k,z,226,4,2,2)
        for sign in (-1,1):
            for n in range(10):
                x = sign*(343+n*244)
                block(x,196,-107,121,64,116,0)
                block(x,194,9,121,65,12,2)
                block(x,192,21,121,66,19,0 if direction in (2,3) else 1)
                if n%3 == 1:
                    block(x,200,39,32,40,36,0)
                    gem(x,200,75,63,20,0)
            for j,(off,r,h) in enumerate([(782,194,204),(1470,257,400),(2220,200,278),(2630,224,365)]):
                x = sign*(off + rng.randint(-44,44))
                y = 291 + rng.randint(-38,55)
                drum(x,y,-125,153,r*.60,r,0,7)
                drum(x,y,28,19,r,r*.93,1 if direction == 0 else 0,7)
                # 半塌断柱与完整立柱交错，切断连续的剪影。
                if (j+direction+(sign==1))%3 == 0:
                    drum(x,y,43,27,98,85,2)
                    drum(x,y,70,h*.32,76,55,1,7,sign*43)
                    gem(x+sign*40,y,90,h*.56,41,sign*76)
                else:
                    column(x+sign*47,y+35,46,h*height)
                if direction == 0:
                    drum(x-90,y,44,57,145,101,3,7)
                if direction in (0,3):
                    gem(x-sign*81,y+52,42,h*1.32,84,-sign*116)
                for k in range(6):
                    offset = (k-2.5)*59
                    radius = rng.uniform(28,66)
                    rise = (85+rng.randrange(245)) * height
                    bx,by = x+offset,y-85+rng.randrange(-65,80)
                    if direction == 2:
                        drum(bx,by,16,rise,radius*1.32,7,0,5,offset*.51)
                        gem(bx+42,by-16,26,rise*1.28,radius*.76,offset*.43)
                    elif direction == 1:
                        drum(bx,by,23,rise*.37,radius*1.15,radius,0,6)
                        gem(bx,by,23+rise*.37,rise*.48,radius*.68,offset*.22)
                    else:
                        gem(bx,by,16,rise,radius,offset*.55)
        return vertices,faces,uv
    if part == "islands":
        for sign in (-1,1):
            for j in range(18):
                x = sign*rng.uniform(160,3300)
                y = rng.uniform(625,1180)
                z = rng.uniform(25,190)
                r = rng.uniform(28,87)
                if j == 0 or (j == 13 and sign == 1):
                    x = sign*(rng.uniform(490,1060)+j*138)
                    y = rng.uniform(735,900)
                    r = 146
                    column(x,y,z+29, rng.uniform(85,263))
                drum(x,y,z-r*.8,r*.8,9,r,0,6,r*.21)
                drum(x+r*.21,y,z,28,r,r*.85,1 if j%4 == 0 else 0,6)
                if j%3 == 2:
                    gem(x,y,z+27,r*1.3,r*.48,sign*24)
        return vertices,faces,uv

    arch(230,276,34,1)
    arch(222,231,38,2)
    arch(275,286,38,2)
    for side in (-1,1):
        x = side*254
        for z,h,r,top,tile in [(-58,124,118,145,0),(66,26,138,126,1),(92,11,127,127,2),
                               (103,34,102,73,0),(137,14,76,76,2),(151,153,59,52,1),
                               (304,14,68,68,2),(318,26,65,94,0),(344,12,93,93,2),
                               (356,30,87,68,3),(386,10,76,76,2)]:
            drum(x,0,z,h,r,top,tile)
        for k in range(8):
            drum(x+54*cos(k*pi/4),54*sin(k*pi/4),151,153,5,4,2,4)
        gem(x,0,396,151,38,0)
        for j,(off,r,h) in enumerate([(144,53,190),(213,78,320),(315,46,175),(352,29,105)]):
            y = (-1)**j*48
            drum(x+side*off,y,-60,118,r*1.4,r,0,6)
            gem(x+side*off,y,58,h,r,side*(off//3))
    drum(0,0,600,34,56,40,2)
    gem(0,0,634,97,33,0)
    gem(0,0,506,66,23,0)
    return vertices,faces,uv


def relief(kind, direction=0):
    """齐地的嵌铜浮雕。每个倒角有独立法线，最高点留在单位脚踝以下。"""
    verts, faces, uvs = [], [], []
    def face(points, tile):
        n = len(verts)
        verts.extend(points)
        faces.append(tuple(range(n,n+len(points))))
        u,v = tile%4*.25,tile//4*.5
        uvs.append([(u+a*.25,v+b*.5) for a,b in
                    [(.03,.95),(.97,.95),(.97,.05),(.03,.05)][:len(points)]])

    def polar(r,a,z):
        return (r*cos(a),r*sin(a),z)

    def ring(r,h,w,tile,steps=64):
        # 外缘与内缘倒角，环带底面埋入地面。
        profile = [(r-w,-2),(r-w*.58,h),(r+w*.57,h),(r+w,-2)]
        for j in range(steps):
            a,b = j*2*pi/steps,(j+1)*2*pi/steps
            for (r1,z1),(r2,z2) in zip(profile,profile[1:]):
                face([polar(r1,a,z1),polar(r2,a,z2),polar(r2,b,z2),polar(r1,b,z1)],tile)

    def jewel(x,y,a,length,width,h,tile,base=0):
        rim = [(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),base)
               for u,v in [(length,0),(0,width),(-length,0),(0,-width)]]
        for j in range(4):
            face([rim[j-1],rim[j],(x,y,h)],tile)

    if kind == "Compass":
        for r,h,w,tile in [(790,7,13,2),(757,5,7,2),(630,5,8,2),(608,4,5,3),
                           (374,4,5,2),(153,8,13,2),(102,8,10,3),(81,8,9,2)]:
            ring(r,h,w,tile,48)
        for j in range(64):
            a = pi*j/32
            if j%8 == 0:
                jewel(776*cos(a),776*sin(a),a,85,58,15,2,7)
                jewel(776*cos(a),776*sin(a),a,55,34,21,4,13)
            else:
                jewel(721*cos(a),721*sin(a),a,29 if j%4 else 55,7,6,2)
        for j in range(8):
            a = pi*j/4
            end = polar(603 if j%2==0 else 453,a,2)
            core = polar(113,a,12)
            for sign in [-1,1]:
                root = polar(158,a+sign*pi/8,6)
                mid = polar(252,a,17)
                points = [core,root,end,mid]
                if sign>0: points.reverse()
                face([points[0],points[1],points[3]],2)
                face([points[1],points[2],points[3]],2 if sign>0 else 3)
                # 一侧嵌蓝钢。独立三角面避免与原来的金属共面。
                if sign<0:
                    face([polar(191,a-.22,12),polar(257,a,19),polar(382 if j%2 else 506,a-.012,10)],4)
        for j in range(12):
            face([polar(76,j*pi/6,6),polar(76,(j+1)*pi/6,6),(0,0,20)],4)
    elif kind == "Causeway":
        for x in (-124,124):
            for j in range(8):
                y = -417+j*105
                for u,z,v,t,tile in [(-11,-1,-6,6,2),(-6,6,6,6,2),(6,6,11,-1,3)]:
                    face([(x+u,y,z),(x+v,y,t),(x+v,y+103,t),(x+u,y+103,z)],tile)
            for y in (-300,0,300):
                jewel(x,y,0,26,42,11,2,6)
                jewel(x,y,0,15,25,15,4,9)
        for y in (-225,0,225):
            for j in range(4):
                a,b=j*pi/2,(j+1)*pi/2
                face([(r*cos(theta),y+r*.76*sin(theta),4) for r,theta in
                      [(56,a),(67,a),(67,b),(56,b)]],2)
            jewel(0,y,0,22,18,10,3)
    else:
        for r,h,w,tile in [(403,7,13,2),(375,5,6,3),(276,6,10,2),(246,5,8,4+direction)]:
            ring(r,h,w,tile)
        for j in range(16):
            a = pi*j/8
            x,y = 325*cos(a),325*sin(a)
            jewel(x,y,a,43,21,9,2)
            jewel(x,y,a,31,13,16,4+direction,6)
            if j%4 == 0:
                jewel(391*cos(a),391*sin(a),a,45,39,14,2,7)
    return verts,faces,uvs


# 保守的项目预算。各批次使用独立的局部索引，禁止把多个批次串成一个大网格。
SECTORS = 6
SECTOR_WIDTH = 896
BATCH_VERTICES = 1500


def sector_origin(i):
    return (i - (SECTORS-1)/2)*SECTOR_WIDTH


def rotate(x,y,direction):
    return ((x,y),(y,-x),(-x,-y),(-y,x))[direction]


def batches(geo, material=0, bone=0, sector=None, direction=0):
    """按完整面分批，不拆三角形。每个面沿用原 UV、材质、法线硬边和骨骼。"""
    points, faces, uv = geo
    assert len(faces) == len(uv)
    origin = sector_origin(sector) if sector is not None else 0
    vertices, polygons, coords = [], [], []
    def group():
        radius = max((x*x+y*y+(abs(z)+36)**2)**.5 for x,y,z in vertices)
        return dict(geo=(vertices,polygons,coords),material_id=material,bone_id=bone,
                    min_radius=radius+8,unselectable=True)
    for face, tex in zip(faces,uv):
        if sector is not None:
            cx = sum(points[k][0] for k in face)/len(face)
            part = int(cx//SECTOR_WIDTH)+SECTORS//2
            if min(SECTORS-1,max(0,part)) != sector:
                continue
        if len(vertices)+len(face)>BATCH_VERTICES:
            yield group()
            vertices, polygons, coords = [], [], []
        first = len(vertices)
        for k in face:
            x,y,z = points[k]
            vertices.append((*rotate(x-origin,y,direction),z))
        polygons.append(tuple(range(first,len(vertices))))
        coords.append(tex)
    if vertices:
        yield group()


def compile_court(spec):
    sizes = [len(g["geo"][0]) for g in spec["geosets"]]
    if not sizes or max(sizes)>BATCH_VERTICES or sum(sizes)>7500:
        raise ValueError((spec["name"],sizes))
    spec["bounds_radius"] = max(g["min_radius"] for g in spec["geosets"])
    return mdx800_codec.compile_model(spec)[1]


def write_relief(folder, name, kind, direction=0):
    spec = dict(name="Court"+name, sequences=[("Stand",0,1000,False)],
                textures=[r"court\Ruins.blp"],
                materials=[dict(tex_id=0,filter_mode="None",two_sided=True,no_depth_set=False,unshaded=False)],
                bones=[dict(name="Root",pivot=(0,0,0))],
                geosets=list(batches(relief(kind,direction))))
    (folder/(name+".mdx")).write_bytes(compile_court(spec))


def current_atlas():
    """沿 U 无缝的四条流纹。每个方向仅采样所在条带的中间区域。"""
    tex = Image.new("RGB",(256,256))
    px = tex.load()
    for i,color in enumerate(((158,219,255),(33,203,196),(255,68,9),(156,82,249))):
        for y in range(64):
            for x in range(256):
                u = 2*pi*x/256
                v = y/64
                t = sin(4*u + 5*sin(27*v+sin(u))) + .42*sin(9*u+64*v) + .4*cos(93*v+2*u)
                k = (.82 + .24*t) * (.85+.15*cos((v-.5)*2*pi))
                sheen = max(0,t-.9)*88
                px[x,i*64+y] = tuple(min(255,int(c*k+sheen)) for c in color)
    return tex


def falls(direction):
    # 沿着破碎的外沿滚下，靠近战场的一侧比圣泉更低。
    verts, faces, coords = [],[],[]
    for i,(x,width) in enumerate(outlets(direction)):
        spine = [(151,49),(228,47),(328,37),(399,30),(443,9),(457,-54),(470,-110)]
        for j,(y,z) in enumerate(spine):
            dx = x + 13*sin(j*1.3+i)
            r = width*(1+.16*cos(j+i)) * (1,1,.91,.93,.86,.68,.36)[j]
            verts.extend([(dx-r,y,z),(dx+r,y,z)])
            if j == 0:
                continue
            a = len(verts)-4
            faces.append((a,a+1,a+3,a+2))
            v = direction*.25
            coords.append([((j-1)/6,v+.022),((j-1)/6,v+.228),(j/6,v+.228),(j/6,v+.022)])
    return verts,faces,coords


def sky_mesh(direction,sector):
    # 同一节点由整数行列号计算。相邻分段共享边界，整圈按世界坐标连续采样。
    points,faces,uv = [],[],[]
    cols,rows = 8,12
    for row in range(rows+1):
        r = 2704 + 3312*row/rows
        for col in range(cols+1):
            x = (2*(sector*cols+col)/(cols*SECTORS)-1)*r
            points.append((*rotate(x-sector_origin(sector),r-2560,direction),-112))
            uv.append(tuple(a/4096 for a in rotate(x,r,direction)))
            if row and col:
                n = len(points)-1
                faces.append((n-cols-2,n-cols-1,n,n-1))
    return points,faces,[[uv[k] for k in face] for face in faces]


def rim_specs(direction,name):
    wall = geometry(direction,"rim")
    islands = geometry(direction,"islands")
    currents = falls(direction)
    for sector in range(SECTORS):
        geos = list(batches(wall,0,0,sector,direction))
        geos.extend(batches(islands,0,1,sector,direction))
        geos.extend(batches(sky_mesh(direction,sector),1))
        geos.extend(batches(currents,2,0,sector,direction))
        yield rim_spec(f"{name}_{sector}",geos)


def rim_spec(name,geos):
    return dict(name="CourtRim_"+name, sequences=[("Stand",0,6000,False)],
        textures=[r"court\Ruins.blp",r"court\Stars.blp",r"court\Currents.blp"],
        tex_anims=[[(0,0,0,0),(6000,-5,0,0)]],
        # 不透明场景需要写深度，否则后绘制的星空会覆盖近处的浮岛和岩壁。
        materials=[dict(tex_id=0,filter_mode="None",two_sided=True,no_depth_set=False,unshaded=False),
                   dict(tex_id=1,filter_mode="None",two_sided=True,no_depth_set=False,unshaded=True),
                   dict(tex_id=2,filter_mode="None",two_sided=True,no_depth_set=False,unshaded=True,tex_anim_id=0)],
        bones=[dict(name="Root",pivot=(0,0,0)),
               dict(name="Drift",parent=0,pivot=(0,0,0),
                    trn=[(0,0,0,0),(750,0,0,6),(1500,0,0,18),(2250,0,0,30),
                         (3000,0,0,36),(3750,0,0,30),(4500,0,0,18),(5250,0,0,6),(6000,0,0,0)])],
        geosets=geos)


def orbit(direction):
    """东北象限为母版。星轨与星座采用细嵌线，留出大片低对比度的战斗区。"""
    points, faces, uv = [], [], []

    def face(vertices, tile):
        first = len(points)
        for x,y,z in vertices:
            points.append((*rotate(x-1408,y-1408,direction),z))
        faces.append(tuple(range(first,len(points))))
        uv.append([((tile%4+u)/4,(tile//4+v)/2)
                   for u,v in [(.08,.9),(.92,.9),(.92,.1),(.08,.1)][:len(vertices)]])

    def pos(r,a,z):
        return (r*cos(a),r*sin(a),z)

    def arc(r,width,a,b,tile,z,steps):
        for k in range(steps):
            t,s = a+(b-a)*k/steps,a+(b-a)*(k+1)/steps
            face([pos(r-width,t,z),pos(r+width,t,z),pos(r+width,s,z),pos(r-width,s,z)],tile)

    def star(x,y,r,z,tile):
        for j in range(8):
            a,b = j*pi/4,(j+1)*pi/4
            p,q = (r,r*.26) if j%2==0 else (r*.26,r)
            face([(x+p*cos(a),y+p*sin(a),z),(x+q*cos(b),y+q*sin(b),z),
                  (x,y,z+3)],tile if j%2 else 3)

    # 双轨刻度与长短交替的指向标。
    for r,w,tile in [(1270,4,1),(1304,7,2),(1616,7,2),(1652,3,1)]:
        arc(r,w,.18,pi/2-.18,tile,6,48)
    for j in range(-12,13):
        a = pi/4+j*pi/64
        length = 105 if j%4 == 0 else 53 if j%2 == 0 else 26
        face([pos(1596,a-.004,6),pos(1596,a+.004,6),pos(1596-length,a,6)],1)
        if j%4 == 0:
            star(1420*cos(a),1420*sin(a),36,7,4+direction)
    # 月牙和内侧的星图。尖端收束，中心保留能看见地砖的负空间。
    def edge(j,fraction):
        t = j/56
        angle = pi/4+(t-.5)*4.68
        r = 380-110*fraction*sin(t*pi)
        return (1448+r*cos(angle),1448+r*sin(angle),7+3*sin(fraction*pi))
    for k in range(56):
        for lo,hi,tile in [(0,.14,2),(.14,.22,3),(.22,.84,0),(.84,1,2)]:
            face([edge(k,hi),edge(k,lo),edge(k+1,lo),edge(k+1,hi)],tile)
        if 8 <= k <= 48 and k%8==0:
            x,y,_ = edge(k,.53)
            star(x,y,18,11,4+direction)
    star(1420,1420,180,8,4+direction)
    for sign in (-1,1):
        trail = [(1860,1760),(2110,1470),(2020,1150),(2230,960),(2150,636)]
        if sign < 0:
            trail = [(y,x) for x,y in trail]
        for j,(x,y) in enumerate(trail):
            star(x,y,70 if j in (1,4) else 41,7,4+direction)
            if j:
                u,v = trail[j-1]
                dx,dy = (v-y)*.012,(x-u)*.012
                face([(x+dx,y+dy,5),(u+dx,v+dy,5),(u-dx,v-dy,5),(x-dx,y-dy,5)],1)
    return points,faces,uv


def orrery():
    """场外浑天仪。两枚斜置的金属圈与晶核共享一个慢转骨骼。"""
    verts,faces,uv = [],[],[]

    def facet(vertices,tile):
        n = len(verts)
        verts.extend(vertices)
        faces.append(tuple(range(n,len(verts))))
        uv.append([((tile%4+u)/4,(tile//4+v)/2)
                   for u,v in [(.05,.95),(.95,.95),(.95,.05),(.05,.05)]])

    for radius,angle,width in [(372,.34,16),(303,-.94,13),(233,1.25,9)]:
        def point(j,r,h):
            x,y = r*cos(j*pi/24),r*sin(j*pi/24)
            return (x,y*cos(angle)-h*sin(angle),430+y*sin(angle)+h*cos(angle))
        section = [(radius-width,0),(radius,15),(radius+width,0),(radius,-15)]
        for j in range(48):
            for k,p in enumerate(section):
                q = section[k-1]
                facet([point(j,*p),point(j+1,*p),point(j+1,*q),point(j,*q)],
                      3 if j%6 == 0 else 2)
    for j in range(8):
        a,b = j*pi/4,(j+1)*pi/4
        for sign in (-1,1):
            facet([(110*cos(a),110*sin(a),430),(110*cos(b),110*sin(b),430),
                   (0,0,430+sign*240)],4)
            facet([(117*cos(a),117*sin(a),430),(117*cos(b),117*sin(b),430),
                   (107*cos(b),107*sin(b),430+sign*22),(107*cos(a),107*sin(a),430+sign*22)],2)
    return verts,faces,uv


def write(folder):
    with Image.open(Path(__file__).resolve().parents[1]/"art/astral_court_stars.png") as sky:
        sky = sky.convert("RGB").resize((512,512),Image.Resampling.LANCZOS)
        path = folder/"Stars.blp"
        path.write_bytes(war3_art_lib.encode_blp1_jpeg(sky,quality=94))
        war3_art_lib.decode_and_verify_blp1(path,sky)
    stream = current_atlas()
    flow = folder/"Currents.blp"
    flow.write_bytes(war3_art_lib.encode_blp1_jpeg(stream,quality=95))
    war3_art_lib.decode_and_verify_blp1(flow,stream)
    tex = folder/"Ruins.blp"
    im = atlas()
    tex.write_bytes(war3_art_lib.encode_blp1_jpeg(im,quality=93))
    war3_art_lib.decode_and_verify_blp1(tex,im)
    write_relief(folder,"Compass","Compass")
    write_relief(folder,"Causeway","Causeway")
    metal = dict(tex_id=0,filter_mode="None",two_sided=True,no_depth_set=False,unshaded=False)
    instrument = dict(name="CourtOrrery", sequences=[("Stand",0,32000,False)],
        textures=[r"court\Ruins.blp"], materials=[metal],
        bones=[dict(name="Axle",pivot=(0,0,430),rot=[(4000*k,0,0,45*k) for k in range(9)])],
        geosets=list(batches(orrery())))
    (folder/"Orrery.mdx").write_bytes(compile_court(instrument))
    for direction,name in enumerate(("north","east","south","west")):
        plate = dict(name="CourtOrbit_"+name,sequences=[("Stand",0,1000,False)],
            textures=[r"court\Ruins.blp"],materials=[metal],bones=[dict(name="Root",pivot=(0,0,0))],
            geosets=list(batches(orbit(direction))))
        (folder/f"Orbit_{name}.mdx").write_bytes(compile_court(plate))
        write_relief(folder,"Well_"+name,"Well",direction)
        spec = dict(name="CourtGate_"+name, bounds_radius=1024,
                    sequences=[("Stand",0,1000,False)],
                    textures=[r"court\Ruins.blp"],
                    materials=[dict(tex_id=0,filter_mode="None",two_sided=True,no_depth_set=False,unshaded=False)],
                    bones=[dict(name="Root",pivot=(0,0,0))],
                    geosets=list(batches(geometry(direction))))
        raw = compile_court(spec)
        if mdx800_codec.parse_mdx_binary(raw)["format_version"] != 800:
            raise ValueError(name)
        (folder/("Gate_"+name+".mdx")).write_bytes(raw)
        for index, spec in enumerate(rim_specs(direction,name)):
            (folder/f"Rim_{name}_{index}.mdx").write_bytes(compile_court(spec))
