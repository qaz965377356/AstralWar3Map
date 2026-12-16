"""H004 · silver temple locks, open sun crown, inlaid enamel and a split solar crest."""
from math import cos, sin, pi
import numpy as np
from PIL import Image, ImageDraw
from lumina_sculpt import Surface


def face_paint():
    v, u = np.mgrid[0:1:512j, 0:1:512j]
    x = abs(u-.5)*2
    skin = np.array([255., 208., 166.]) - np.array([71.,85.,75.])*(
        .08 + .66*x**2 + .38*np.exp(-((v-.19)/.115)**2)
        + .34*np.exp(-((v-.435)/.056)**2-((x-.4)/.37)**2)
        + .22*np.exp(-((v-.86)/.075)**2))[...,None]
    skin += np.array([9.,-19.,-12.])*np.exp(-((v-.58)/.11)**2-((x-.54)/.22)**2)[...,None]
    # A cool five o'clock shadow picks out the jaw without painting the chin black.
    shadow = .32*np.clip((v-.82+.27*x**2)*13,0,1)
    skin = skin*(1-shadow[...,None])+np.array([75,66,79])*shadow[...,None]
    img = Image.fromarray(skin.clip(0,255).astype('uint8'))
    d = ImageDraw.Draw(img)
    for s in (-1,1):
        def poly(color, *pts):
            d.polygon([(256+s*x,y) for x,y in pts],fill=color)
        def dot(cx,cy,r,color):
            x=256+s*cx
            d.ellipse((x-r,cy-r,x+r,cy+r),fill=color)
        poly('#9e5744',(29,244),(87,215),(168,210),(112,237))
        poly('#f8ebdc',(34,248),(88,224),(161,217),(134,247),(92,259),(56,256))
        dot(90,238,20,'#14223d')
        dot(90,241,14,'#1485a5')
        dot(90,246,9,'#67e5ea')
        dot(90,234,9,'#102138')
        dot(84-s*6,231,5,'#ffffff')
        poly('#251c30',(31,249),(52,229),(102,211),(173,207),(151,222),(94,226))
        poly('#48374a',(20,214),(54,199),(137,164),(177,172),(140,181),(49,224))
        poly('#eee5cf',(36,206),(124,165),(160,163),(119,172))
        poly('#ac604a',(59,263),(112,259),(151,248),(115,264))
        poly('#c07755',(13,258),(31,308),(20,319))
        poly('#884737',(2,326),(26,316),(31,319),(12,327))
        poly('#75382f',(0,366),(31,365),(84,369),(45,374),(0,372))
        poly('#ffe7c9',(0,378),(32,378),(14,382),(0,382))
        poly('#aa654c',(0,395),(33,390),(17,398),(0,400))
    d.polygon([(252,259),(265,311),(246,309)],fill='#ffedcb')
    d.line([(391,174),(382,212),(367,265),(351,294)], fill='#b8644e',width=4)
    return img


def enamel(tile, u, v, original):
    if tile in (11,12):
        return brocade(tile,u,v)
    if tile not in (0,1,2,3,7,9,15):
        return original
    # Short directional highlights, etched chevrons and a dark bevel under the piping.
    arch = abs((u*6)%1-.5)
    line = v-.62-.26*arch
    grain = np.sin(174*u+6*v)*np.cos(291*v-34*u)
    ridge = np.exp(-((v-.22-.15*np.sin(2*pi*u))/.039)**2)
    result = original*(.78+.18*np.cos(pi*2*u)+.08*grain)[...,None]
    if tile in (1,9,15):
        result += np.array([38,88,116])*(.38*ridge+.26*(line<0))[...,None]
        result[abs(line+.035)<.018] = [14,31,58]
        result[abs(line)<.012] = [232,183,96]
    if tile == 3:
        result += np.array([110,131,103])*ridge[...,None]
    return result


def helm(c, f):
    x, _, z = f.head
    # Local portrait cage maps to a 17.5-unit head on a 115-unit body.
    def fit(point):
        a,b,h=point
        return (x+(a-x)*.70, b*.65, z+(h-z)*.70)
    head = "Head"
    c.parts["Crown"].space = fit
    c.parts["Fire"].space = fit
    skin = Surface(c.parts["Suit"].ids, "Visage", c.parts["Suit"].detail)
    c.parts["Face"] = skin
    skin.space = fit
    # Height, anterior offset, depth, half width, vertical UV. Preserve a strong jaw.
    profile = [(10,0,5,4,.04),(7,0,9,8,.17),(4,0,10,9,.31),
               (1,.4,10,9.15,.46),(-1,1,9.65,9,.53),(-3,1.2,9.65,8.5,.61),
               (-4,1.4,9.15,8.1,.645),(-6,2,8.9,7.25,.72),
               (-8,2.8,7.45,6.05,.82),(-10,4,6,4.15,.91),(-11,5,4,2,.975)]
    skin.patch([[((x+dx+d*cos(a)+(1.5 if dz==-3 else .65 if dz in (-1,-4) else 0)*cos(a)**48,
                   w*sin(a),z+dz),head,(.50+.475*sin(a),v))
                 for a in np.linspace(-pi/2,pi/2,25)] for dz,dx,d,w,v in profile])

    def trim(tile, rows, bone=head, axis=(0,1,0), n=6):
        c.sweep("Crown",tile,bone,[(x+i,y,z+j,w,d) for i,y,j,w,d in rows],axis,n)
    c.loft("Crown",0,head,[(x+i,0,z+j,d,w) for i,j,d,w in [
        (-2,13,1,1),(-2,11,8,8),(-2,6,11,10),(-3,1,9,10),(-3,-6,8,9),(-2,-10,6,6)]],16)
    c.loft("Crown",1,head,[(x,0,z+j,d,w) for j,d,w in [
        (14,.5,.5),(12,7,7),(9,10,10),(6,11.3,10.8)]],16)
    for s,side in ((-1,'R'),(1,'L')):
        def fan(tile, points, bone=head, axis=(0,0,1), n=6):
            trim(tile,[(a,s*b,h,w,d) for a,b,h,w,d in points],bone,axis,n)
        # Folded brow and cheek guards leave the eyes and mouth uncovered.
        fan(3,[(11.2,0,5,.9,.9),(10.7,4,6.8,1.25,1),(7,9,7.4,1.5,1),(0,11,7,.4,.4)])
        fan(4,[(11.3,0,5,.1,.3),(10.9,5,6.1,.32,.35),(7,10,6.7,.2,.1)])
        fan(1,[(4,9,6,2,2),(3,10,1,3,2),(5,9,-5,2,1.5),(8,6,-10,.2,.2)],axis=(1,0,0))
        fan(3,[(6,9,5,.6,.4),(6,10,-1,1,.6),(7,8,-6,.6,.6),(9,6,-10,.1,.1)],axis=(1,0,0))
        for i in range(3):
            fan(7,[(6,6+i,7,1.2,1),(8-i,7.7+i,4,1.45,1.25),
                   (8-i,7+i,1-i,1,.85),(8-i,7.4+i,-3-i,.08,.12)],axis=(0,1,0),n=5)
            fan(3,[(2,8,5,1,1),(-1,10,9-i,2.4,1.5),
                   (-5-i*2,12+i*2,14-i*3,1.9,1),(-8-i*4,13+i*4,24-i*6,.1,.1)],
                'Train'+side,axis=(1,0,0))
            fan(4,[(3,9,5,.4,.4),(0,10,10-i,.8,.52),(-6-i*4,13+i*4,22-i*6,.08,.08)],
                'Train'+side,axis=(1,0,0),n=4)
        c.gem("Crown",head,x+4,s*10,z+4,1.9)
    trim(3,[(11,0,5,1,1),(9,0,10,2,1.6),(1,0,14,1.5,1),(-6,0,13,.1,.1)])
    c.gem("Crown",head,x+11.8,0,z+7.8,2.55)
    c.parts["Fire"].space = None


def heraldry(c, shield):
    for s in (-1,1):
        for i in range(3):
            c.sweep("Steel", 3 if i!=1 else 4, "HandL",
                    [(*shield(s*u,v-i*5,d),w,w*.65) for u,v,d,w in
                     [(1,0,12,.55),(6,5,11,2),(11,8,9,1.45),(16,15,6,.1)]],
                    (0,0,1),5)
    c.gem("Steel","HandL",*shield(0,0,14),6)


def pose(angles, name, t, duration):
    """Offset the planted torso, front shield and recovering arm in clip milliseconds."""
    phase = 2*pi*t/duration
    walk = name == "Walk"
    angles["Cape"] = (1.4*cos(phase), -1.6+2*sin(phase), 1.7*sin(phase))
    for side in ("L","R"):
        angles["Tail"+side]=(0, (6 if walk else 3)*sin(phase-1.05), 2*cos(phase))
    if name.startswith("Stand") or name == "Walk":
        walk = name == "Walk"
        angles["Spine"] = (1.8*cos(phase), 1.6*sin(phase), -3*cos(phase) if walk else -2)
        angles["ArmL"] = (10, -12-3*sin(phase-.5) if walk else -20-4*sin(phase-.5), 2)
        angles["LowerArmL"] = (0, -37+3*sin(phase-.9), 0)
        angles["HandL"] = (-8, (70 if walk else 85)+2*cos(phase), -6)
        if not walk:
            angles["Chest"] = (-3+1.3*sin(phase),5-1.7*sin(phase),-12+1.9*cos(phase))
            angles["Head"] = (1,-5+sin(phase+.3),11-3*cos(phase))
        angles["HandR"] = (-7, 51+6*sin(phase-.8), -14)
        angular = 4 if walk else 2
        for s,k in ((1,"L"),(-1,"R")):
            angles["Train"+k] = (s*angular*sin(phase-1.1), angular*cos(phase-.8),0)
        return
    if not name.startswith(("Attack","Spell")):
        return
    attack = name.startswith("Attack")
    command = name == "Spell Channel"
    brace = name == "Spell Slam"
    sign = -1 if name.endswith("2") else 1

    def impulse(offset):
        # Ease through a counter-pose, drive, compress, settle and release.
        times = [0,100+offset*.4,185+offset,228+offset,293+offset,390+offset,
                 duration-110,duration]
        values = [0,-.36,.62,1,.94,.83 if command else .52,.38 if command else .08,0]
        # Monotone Hermite interpolation keeps reversals smooth between protected times.
        from scipy.interpolate import PchipInterpolator
        return float(PchipInterpolator(times, values)(t))

    core, arm, elbow, wrist, cloth = map(impulse, (-32,-14,0,25,57))
    angles["Cape"] = (2*core, (18 if command else -4)*arm, -8*elbow)
    for side in ("L","R"):
        angles["Tail"+side] = (2*cloth,(-4 if command else -9)*cloth,9*cloth)
    turn = -10+(-19 if attack else -10 if brace else 22)*core
    angles["Spine"] = (-3*core, -4*core, turn*.4)
    angles["Chest"] = (sign*5*arm, 3+(-13 if command else 11 if attack else 9)*core, turn*.6)
    angles["Head"] = (-sign*2*arm, -2+(6 if command else -6)*elbow, -turn*.7)
    # Brace the large shield rather than flipping it overhead with the forearm.
    lift = (52 if attack else 36 if brace else 22)*arm
    bend = 37-(30 if attack else 16)*elbow
    angles["ArmL"] = (10+sign*5*arm, -20-lift+8*arm, -12*arm)
    angles["LowerArmL"] = (0,-bend,0)
    angles["HandL"] = (-8-6*wrist, 48+lift+bend-13*wrist, -6+11*wrist)
    extension = 118 if command else 28 if attack else 62
    angles["ArmR"] = (-12-(24 if command else 12)*arm, -8-extension*arm, sign*12*arm)
    angles["LowerArmR"] = (0,-24-16*(arm-wrist),0)
    angles["HandR"] = (-7,51+extension*arm-(86 if command else 24)*wrist,-12+13*wrist)
    for s,k in ((1,'L'),(-1,'R')):
        angles["Pad"+k] = (s*6*arm,-7*arm,0)
        angles["Train"+k] = (4*s*cloth,8*(cloth-core),0)
        angles["Hem"+k] = (s*(2+6*cloth),4+12*cloth,0)


def harness(c, f):
    """H004's own anatomical cage. Hip 57, knee 32.5, ankle 8, shoulder 91."""
    from founders_sculpt import uv
    # Articulated cuirass over a continuous dark gambeson. Ribs narrow at the belt.
    c.loft("Suit",0,"Pelvis",[
        (0,0,96,4.6,5,"Chest"),(0,0,90,7,14,"Chest"),
        (0,0,81,8.3,13,"Chest Spine"),(0,0,70,7,10,"Spine"),
        (0,0,61,7,10,"Spine Pelvis"),(0,0,57,7.6,11),(0,0,52,6,10),(0,0,50,3,6)],16)
    c.loft("Suit",9,"Chest",[
        (0,0,94,6,8),(0,0,91,8,14),(1,0,86,9,15.2),
        (1,0,81,9,14),(1,0,77,8,12.1,"Spine Chest"),(1,0,75,7,11.4,"Spine Chest")],16)
    for i in range(3):
        z=77-i*4
        c.loft("Suit",1,"Spine",[(0,0,z+2,8.7-.25*i,12.8-i),
                (.7,0,z-1,8.4-.25*i,12.2-i),(.8,0,z-3,7.7-.25*i,11.5-i)],12)
    for tile,z,r in ((2,63,11),(3,65.5,11.2),(3,60.5,11.6)):
        h=2.6 if tile==2 else .65
        c.loft("Suit",tile,"Pelvis",[(0,0,z+h,8.7,r),(0,0,z-h,8.8,r+.25)],14)
    c.gem("Suit","Pelvis",9,0,63,2.35)
    c.gem("Suit","Chest",10.7,0,86,2.85)
    c.loft("Suit",0,"Chest",[(1,0,101,4.3,4.2),(1,0,96,5.3,5),(0,0,91,7,7)],12)
    c.loft("Suit",2,"Chest",[(0,0,96,6.6,7.4),(0,0,93,7,8),(0,0,91,8,9)],12)
    # Front tabard. Its sides separate when the knees rise.
    for s,k in ((1,"L"),(-1,"R")):
        c.sweep("Suit",3,"Chest",[(6,s*2,94,.6,.5),(5,s*6,96,1,.6),
            (-2,s*8,98,1,.7),(-7,s*4,97,.6,.35)],(0,0,1),6)
        for j in (0,1,2):
            c.sweep("Suit",3 if j!=1 else 7,"Chest",[
                (11.1,s*.8,85-2*j,.46,.6),(10,s*6,86-1.6*j,1.1,.7),
                (7,s*12,90-2*j,1,.8),(3,s*15,92-2*j,.09,.1)],(0,0,1),5)
        y=s*17
        thigh,calf,foot='Thigh'+k,'Calf'+k,'Foot'+k
        c.loft("Greaves",0,thigh,[(0,s*5.9,59,5.8,5.1),(0,s*6,53,6.1,5.55),
            (.4,s*7,46,5.7,5.1),(.25,s*8,38,4.7,4.2),(0,s*8.6,32.5,4.1,3.9,thigh+" "+calf),
            (-.9,s*9,26,4.6,4,calf),(0,s*10,8,3.1,3,calf)],12)
        c.loft("Greaves",9,calf,[(0,s*8.8,32,4.6,4.3),(-.2,s*9,28,5.1,4.6),
            (-.6,s*9.4,22,5.2,4.3),(0,s*10,12,3.7,3.4),(.5,s*10,8,3.7,3.5)],12)
        c.loft("Greaves",3,calf,[(0,s*9,29.5,5.3,4.8),(0,s*9,28.4,5.4,4.8)],10)
        c.loft("Greaves",1,calf,[(4,s*8.6,37,.2,.3),(4,s*8.6,33,2.2,4.5),
            (4.7,s*9,29,1.6,3.5),(4.9,s*9,25,.2,.4)],8)
        c.sweep("Greaves",3,calf,[(6,s*8.6,34,1,.48),(5.5,s*9,26,.85,.6),
            (4.7,s*9.4,19,.5,.45),(3.5,s*10,11,.15,.2)],n=5)
        for tile,rows in ((2,[(0,11,3.7,3.4),(1,7,5,3.95),(3,4,8,4.35),(3,1.5,8.5,4.4)]),
                          (0,[(3,2,8.6,4.45),(3,0,8.5,4.4),(3,0,.8,1)])):
            c.loft("Greaves",tile,foot,[(x,s*10,z,d,w) for x,z,d,w in rows],10)
        c.loft("Greaves",9,foot,[(7,s*10,5,1,3),(7,s*10,3.7,4,4.1),(7.3,s*10,2,4.6,4.1)],8)
        arm,fore,hand='Arm'+k,'LowerArm'+k,'Hand'+k
        c.loft("Arms",0,arm,[(0,y,94,3,3),(0,y,90,5.3,5),(0,y,81,4.65,4.4),
             (0,y,73,3.7,3.6,arm+' '+fore),(0,y,69,4,4,fore),(0,y,54,3,3,fore+' '+hand),
             (0,y,52,3.6,3.4,hand),(0,y,47,3.3,3,hand),(0,y,46,1,1,hand)],10)
        c.loft("Arms",9,fore,[(0,y,74,4.1,4.1),(0,y,70,5.35,5),(0,y,64,4.9,4.8),
             (0,y,55,3.5,3.4),(0,y,53.5,3.7,3.65)],10)
        c.loft("Arms",3,fore,[(0,y,56,4,3.9),(0,y,54.5,4.3,3.95)],10)
        # Faceted pauldrons overlap the arm root, leaving the elbow visible.
        for j in range(2):
            b=97-j*6
            c.loft("Arms",9,"Pad"+k,[(0,y,b,3,2.6),(.2,y,b-2,7,6.2),
                (0,y+s*1.1,b-6,8.5,7.55),(0,y+s*1.1,b-8,8.2,7.15)],10)
            c.loft("Arms",3,"Pad"+k,[(0,y+s,b-6,8.65,7.7),(0,y+s,b-7.1,8.7,7.75)],10)
        for j in range(3):
            c.sweep("Arms",7 if j==1 else 3,"Pad"+k,
                [(6,y,91-j*2,.75,.65),(3,s*22,94-j*2,1.4,.82),
                 (-6-j*2,s*(27-j),98-j*4,.08,.09)],(0,0,1),5)
        c.gem("Arms","Pad"+k,8.6,y,90,1.7)
        # Side plates, forward embroidered split and long trailing cape.
        for j in (0,1):
            c.loft("Mantle",9,"Hem"+k,[(0,s*9,61-6*j,6,3.1),
                 (0,s*11,55-6*j,7,4.1),(0,s*12,51-6*j,6,3.7)],8)
        for front in (False,True):
            rows=[]
            for j in range(9):
                t=j/8
                row=[]
                for i in range(9):
                    u=i/8
                    if front:
                        point=(8.2+t*(8+1.6*sin(2*pi*u)),s*(.16+t*2+u*(6+3*t)),60-t*(24-7*u))
                        bone='Pelvis' if j==0 else thigh
                    else:
                        point=(-6-38*t+5*u-3*sin(4*pi*u+t*3)*t,
                               s*((13+10*t)*u-.25),92-64*t+9*t*u**2-3*t*sin(pi*u))
                        bone="Chest" if j<2 else "Chest Cape" if j==2 else "Cape" if j<5 else "Cape Tail"+k if j==5 else "Tail"+k
                    row.append((point,bone,uv(11 if front else 12,u,t)))
                rows.append(row)
            c.parts["Mantle"].patch(rows)


def brocade(tile,u,v):
    # Woven sapphire and ivory panels with a gold drop and a double keyline.
    field=np.array([17,43,89]) if tile==12 else np.array([208,218,219])
    folds=.85+.2*np.cos(4*pi*u+v*3)+.08*np.sin(8*pi*u-2*v)
    rgb=field*folds[...,None]
    d=abs((u-.47)*.65)+abs(v-.62)
    hem=v-.82-.07*np.cos(2*pi*u)
    rgb[(d<.175)&(d>.145)]=[193,133,46]
    rgb[(u>.91)|(v>.96)|(abs(hem)<.015)]=[255,201,99]
    rgb[(u>.955)|(v>.98)]=[80,48,32]
    rgb[(abs(hem+.045)<.01)|(abs(d-.12)<.01)]=[246,236,174]
    if tile==12:
        # Mirrored halves of the sun emblem meet at the cape seam.
        y=(v-.35)*2.4
        r=np.hypot(u,y)
        a=np.arctan2(y,u)
        rays=.26+.22*np.maximum(0,np.cos(12*a))**3
        rgb[((r>.245)&(r<rays)) | (abs(r-.193)<.024)]=[240,182,78]
        rgb[abs(u)+abs(y)*.58<.087]=[245,232,175]
    return rgb
