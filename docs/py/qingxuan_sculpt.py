"""Qingxuan. Scholar's cross collar, ink landscape silk and a kingfisher crown.
The two companion jian are separate runtime instances, never part of the costume.
"""
from math import cos, sin, pi, tau

import numpy as np
from PIL import Image, ImageDraw

from founders_sculpt import SIDES, uv


def silk(i, u, v, tile):
    def color(hexcode):
        return np.array(list(bytes.fromhex(hexcode)), float)

    def mix(a, b, t):
        return a + (b - a) * np.clip(t, 0, 1)[..., None]

    if i in (1, 2, 7, 9, 15):
        # A wash of mountain ridges, deep pleats and two narrow woven borders.
        white = i in (1, 9)
        high, low = ("faf9e9", "b1e5ef") if white else ("218a99", "0c2848")
        if i == 2:
            high, low = "24456a", "0b162f"
        base = mix(color(high), color(low), v)
        if i in (9, 15):
            for j, (h, shade) in enumerate(zip((.55, .68, .78), ("66bac6", "267695", "0c3f60"))):
                a = (u + .13 * j) * tau
                d = v - h + .09 * np.sin(a * 2) + .043 * np.sin(a * 5) + .019 * np.sin(a * 13)
                base = mix(base, color(shade), .86 * (d > 0))
                base = mix(base, color("ffdc89"), abs(d + .012) < .006)
            edge = .93 - .08 * np.cos(2 * pi * u) ** 8
            base = mix(base, color("132540"), v > edge)
            base = mix(base, color("ffd98b"), (abs(v - edge) < .015) | (abs(v-.975) < .008))
            for k in range(3):
                star = abs(u-.5) + .58 * abs(v-.25-.058*k)
                base = mix(base, color("b69255" if white else "fce8a5"), star < .014)
        return base * (.88 + .12 * np.cos(tau * (u - .5)) + .075 * np.sin(4*tau*u + v))[..., None]
    if i in (8, 10):
        # Fine lengthwise locks over a broad curved reflection.
        d = v - .25 - .09 * np.cos(2*pi*u)
        base = mix(color("0a1023"), color("243655"), .65 + .35 * np.cos(tau*u))
        spec = np.exp(-(d/.1)**2) * (.7 + .25*np.sin(81*u+3*v))
        if i == 10:
            base = mix(base, color("1a6376"), v**3)
        return base + (spec*36 + 5*np.cos(118*u+v*4))[...,None] * [0.61,.84,1]
    if i == 3:
        return mix(color("ac5e2b"), color("fff3b0"), .45+.47*np.cos(12*u + 2*v))
    if i == 11:
        return mix(color("ffe9d2"), color("e0a28a"), abs(2*u-1))
    if i == 14:
        # Moon behind the temple in the portrait.
        d = np.hypot(u-.33, v-.44)
        return mix(tile, color("ffecbe"), np.exp(-10*d) * .42 + .58*(d < .102))
    return tile


def portrait():
    v, u = np.mgrid[0:1:512j, -1:1:512j]
    skin = [255,231,211] - np.abs(u[...,None])**2 * [36,66,64]
    skin -= np.clip((.4-v)*5,0,1)[...,None] * [22,47,47]
    for x, y, w, h, shade in [(.43,.48,.33,.065,[24,47,49]),
                                (.56,.608,.24,.074,[1,28,22]),
                                (.06,.636,.06,.052,[7,22,23]),
                                (.0,.78,.21,.023,[4,21,18])]:
        skin -= np.exp(-(((abs(u)-x)/w)**2 + ((v-y)/h)**2))[...,None]*shade
    face = Image.fromarray(skin.clip(0,255).astype("uint8"))
    d = ImageDraw.Draw(face)
    for s in (-1,1):
        def poly(pts, color):
            d.polygon([(256+s*x,y) for x,y in pts], color)

        def oval(x,y,w,h,color):
            x = 256+s*x
            d.ellipse((x-w,y-h,x+w,y+h),color)

        poly([(33,220),(113,193),(184,184),(145,195),(105,209),(46,228)],"#1b2037")
        poly([(47,234),(99,226),(156,224),(96,229)],"#b57869")
        poly([(37,268),(71,250),(155,239),(139,266),(111,278),(73,279)],"#fff7ed")
        oval(94,259,24,22,"#132135")
        oval(94,263,18,16,"#087477")
        oval(94,269,14,8,"#42d7bb")
        oval(94,257,9,15,"#081831")
        oval(84,253,6,5,"white")
        oval(105,267,3,3,"#e4ffed")
        poly([(31,270),(54,249),(82,242),(148,232),(179,219),(145,247),(86,252),(54,260)],"#14182c")
        poly([(109,280),(143,265),(153,253),(150,268)],"#6a3c41")
        poly([(39,269),(73,278),(44,276)],"#975e58")
    d.line([(261,311),(252,334),(264,338)],"#d8957b",3)
    d.line([(216,388),(251,385),(279,386),(298,382)],"#8a4c4a",5)
    d.line([(239,399),(268,398)],"#fff9e6",4)
    d.polygon([(256,143),(263,165),(256,179),(249,165)],fill="#128d8c")
    return face


def hair(c, x, z):
    def lock(tile, bone, rows, n=6, side=(0,1,0)):
        c.sweep("Crown", tile, bone, [(x+a,b,z+d,w,r) for a,b,d,w,r in rows], side, n)
    c.loft("Crown",8,"Head",[(x-3,0,z+a,d,w) for a,d,w in
           [(14,.5,.5),(12,7,7),(8,10.5,10),(3,11,10.3),(-3,8.5,9.7),(-10,5,6)]],16)
    # A swept topknot, a lotus comb, and two long, split streams of hair.
    lock(8,"Head",[(-3,0,9,4,4),(-8,0,16,5.4,5.7),(-15,0,17,4,5),(-21,0,12,.5,.4)],10)
    for s,k in SIDES:
        for j in range(3):
            y = s*(4.5+j*2)
            lock(8,"Head",[(-4,0,12,3,2),(4-j,y*.67,11-j,3.2,2.8),
                (8.5-j,y,7-j,2.6,1.8),(8-j,y+s*1.7,4-2*j,1.8,1.4),
                (7-j,y+s*2.7,-3-3*j,.78,.84),(8-j,y+s*2.4,-6-4*j,.06,.08)])
        lock(8,"Head",[(0,0,13,2,2),(7,2*s,10,2,1.7),(9,4*s,6,1,1),(10,5*s,2,.07,.08)])
        for j in range(2):
            lock(10,"Train"+k,[(-6,s*3,12,3,2),(-13,s*(4+4*j),6,5,3),
                (-15,s*(5+5*j),-11,5,4),(-18,s*(4+7*j),-27,4,3),
                (-24,s*(6+9*j),-42,3,1.8),(-34,s*(4+12*j),-61+9*j,.06,.08)])
        lock(3,"Head",[(6,0,8,.6,.6),(6,s*7,8,1,.8),(0,s*10,7,.8,.6),(-10,s*6,10,.2,.2)],5,(0,0,1))
        for j in range(2):
            lock(3 if j else 5,"Head",[(2,s*2,10,1.2,1),(0,s*(3+3*j),14,2.4,1.35),
                (-3,s*(5+6*j),18-j*2,1.3,.9),(-9,s*(6+7*j),24-j*5,.07,.09)],5)
        lock(3,"Head",[(-4,0,13,.5,.6),(-6,s*10,14,1,1),(-8,s*17,15,.06,.06)],5,(0,0,1))
        lock(5,"Head",[(-7,s*14,15,.4,.4),(-7,s*14,8,.32,.32),(-7,s*14,6,1,1),(-7,s*14,3,.1,.1)],4)
        lock(7,"Train"+k,[(-8,s*4,14,1,.4),(-19,s*12,10,1.5,.4),
             (-27,s*19,-6,1.6,.4),(-39,s*16,-26,1.2,.26),(-48,s*23,-38,.08,.1)],4)
    c.gem("Crown","Head",x+9,0,z+9,1.65)


def robes(c,f):
    # Narrow central silhouette and a continuous skirt. The overlap follows
    # the lead leg. Independent outer panels open behind the knees.
    c.loft("Suit",1,"Spine",[(0,0,98,4,5,"Chest"),(0,0,93,7.5,13,"Chest"),
        (0,0,86,9,14,"Chest"),(0,0,77,7.8,11,"Spine Chest"),(0,0,67,6,9,"Pelvis"),
        (0,0,59,7.5,10,"Pelvis")],16)
    c.loft("Suit",11,"Head",[(2,0,99,4,4),(1,0,94,4,4),(0,0,89,6,6,"Chest")],10)
    c.loft("Suit",2,"Pelvis",[(0,0,71,7,10),(0,0,66,8.3,11),(0,0,62,8,11)],14)
    for h in (63,69):
        c.loft("Suit",3,"Pelvis",[(0,0,h+1,8.4,11.4),(0,0,h,8.35,11.5)],14)
    c.gem("Suit","Pelvis",8.6,0,66,2.7)
    for s,k in SIDES:
        arm, lower, hand = "Arm"+k, "LowerArm"+k, "Hand"+k
        thigh, calf, foot = "Thigh"+k,"Calf"+k,"Foot"+k
        # A stand collar behind the lapels, and two wisps falling over the shoulders.
        c.sweep("Suit",2,"Chest",[(-6,s*3,99,3,1.8),(0,s*6,97,3.5,1.8),
              (6,s*6,94,3,1.4),(9,s*3,88,1.1,.85)],(0,0,1),8)
        c.sweep("Suit",3,"Chest",[(-6,s*4,101,1,.65),(0,s*7,99,.8,.61),
              (5,s*7,96,.67,.59),(9,s*4,90,.15,.23)],(0,0,1),6)
        c.sweep("Crown",10,"Head",[(2,s*9,109,2,1.75),(4,s*10,102,1.7,1.6),
            (6,s*11,96,1.5,1.15),(9,s*12,88,1,1,"Head Chest"),
            (10,s*10,82,.1,.08,"Chest")],n=6)
        # Folded lapels cross over the ribs into the belt.
        for j, (tile,w) in enumerate([(3,3.5),(2,2.85),(7,1.4)]):
            offset = .41*j + .68*(s>0)
            c.sweep("Suit",tile,"Chest",[(-5,s*6,96,w,.55),(2,s*7,95,w,.85),
              (7.6+offset,s*6,90,w,.87),(9.3+offset,0,82,w,.87,"Chest Spine"),
              (6.85+offset,-s*6,72,w,.7,"Spine"),(4,-s*8,69,1,.2,"Pelvis")],n=5)
        y = s*15
        c.loft("Arms",9,arm,[(0,y,94,3,3),(0,y,90,6.3,6.3),(0,y,82,6,5.4),
            (0,y,75,6,5.5,arm+" "+lower),(0,y,69,7.5,7,lower),
            (-2,y,62,9,8,lower),(-2,y,60,8.7,7.6,lower)],10)
        c.loft("Arms",2,lower,[(0,y,69,3.6,4),(0,y,59,3.7,3.8),(0,y,56,3,3,hand)],8)
        c.loft("Arms",11,hand,[(0,y,59,2,2),(0,y,56,3.3,2.6),(0,y,53,2.8,2.2),(1,y,52,.8,.5)],8)
        if s>0:
            for dx in (-1,1):
                c.loft("Arms",11,hand,[(dx,y,55,1.1,1),(dx,y,49,.78,.79),(dx,y,48,.26,.24)],5)
        # Gilt folded shoulder and a split teal scarf.
        c.sweep("Arms",2,"Chest",[(-6,s*5,93,2,1.7),(0,s*11,95,5,2.4),
            (1,s*16,94,5,2.7,arm+" Chest"),(-2,s*21,90,.1,.1,arm)],(1,0,0),8)
        c.sweep("Arms",3,"Chest",[(4,s*7,94,.8,.6),(6,s*12,95,1.1,.85),
            (5,s*17,93,.9,.7,arm+" Chest"),(-2,s*22,90,.1,.1,arm)],(0,0,1),5)
        c.gem("Arms",arm,5,s*16,91,1.7)
        # Kingfisher pauldrons, slim gold borders to read the shoulder turn from above.
        pad = "Pad"+k
        for j in range(3):
            c.sweep("Arms",(3,7,2)[j],pad,[(0,s*8,96-j,1,.62),
                (-3,s*14,96-j*1.7,3.4,1.38,pad+" Chest"),
                (-6,s*19,95-j*2.1,2.62,.98,pad),(-11,s*(26-j),98-j*4,.13,.08,pad)],(1,0,0),6)
        # Interleaved cuff lining and fitted wrist bangles.
        c.loft("Arms",7,lower,[(-2,y,62,8.55,7.64),(-2,y,59,8,7),(0,y,59.8,3.6,3.8)],10)
        c.loft("Arms",3,lower,[(0,y,60,3.88,3.98),(0,y,58.2,3.73,3.9)],10)
        # A pair of braided cords, hanging jade and tassels at the waist.
        c.sweep("Mantle",3,"Pelvis",[(8,s*2,68,.55,.4),(7,s*9,61,.72,.56),
            (3,s*14,59,.53,.55),(-6,s*11,65,.39,.5)],n=5)
        c.sweep("Mantle",7,"Pelvis",[(6,s*9,65,.61,.66),(9,s*12,57,.5,.56,"Thigh"+k),
            (11,s*14,51,2.1,1.55,"Thigh"+k),(11,s*15,48,.72,.96,"Thigh"+k),
            (12,s*18,36,1.82,1.14,"Thigh"+k),(11,s*18,34,.12,.12,"Thigh"+k)],n=6)
        y = s*f.stride
        c.loft("Greaves",2,thigh,[(0,s*5,64,5.8,5.8),(0,s*7,48,5,5),
              (0,y,35,4,4,thigh+" "+calf),(0,y,23,3.8,3.8,calf),(0,y,8,3,3,calf)],8)
        c.loft("Greaves",0,foot,[(0,y,15,3.6,3.6,calf),(0,y,8,4,4),
            (3,y,5,8,4.2),(3,y,1,8,4.2),(3,y,0,7,4)],8)
        c.loft("Greaves",3,foot,[(3,y,2,8.3,4.25),(3,y,1,8.3,4.25)],8)
        # Bridge the side opening between the wrapped front and the trailing robe.
        c.loft("Greaves",7,thigh,[(0,s*5,62,5,6),(0,s*7,47,9,8.5),
            (-1,y,34,10,9,thigh+" "+calf),(-2,y,25,9,8,calf)],10)
        for j in range(3):
            rows = []
            for t in (0,.17,.42,.62,.83,1):
                row = []
                for a in range(11):
                    u = a/10
                    theta = (1.72*u - .14 + s*(.26-.18*t)) if not j else (1.02+2.21*u if j==1 else 1.15+1.32*u)
                    r = (10.6+10*t + j*1.7 + .74*cos(6*pi*u))
                    xx = (.81*r)*cos(theta) - (23 if j else 3)*t*t + (3*t if not j else 0)
                    yy = s*(r*sin(theta) + (3*j*t if j else -.46))
                    zz = 64 - (42 + 6*sin(u*pi) - 4*j - (s*5*u if not j else 0))*t
                    bone = "Hem"+k if j else (thigh if t<.42 else thigh+" "+calf if t<.62 else calf)
                    if not j and u < .21:
                        bone = "ThighL ThighR" if t<.62 else "CalfL CalfR"
                    row.append(((xx,yy,zz),"Pelvis" if not t else bone,uv((9,15,9)[j],u,t)))
                rows.append(row)
            c.parts["Mantle"].patch(rows)
        c.sweep("Mantle",7,"Hem"+k,[(0,s*9,66,1,.6,"Pelvis"),(-9,s*14,58,3,.55),
              (-23,s*22,44,3.2,.55),(-41,s*21,39,2.6,.47),(-58,s*27,29,.15,.1)],(0,0,1),5)
    c.sweep("Mantle",15,"Pelvis",[(9,0,63,4,.7),(13,0,52,5,.76,"ThighL ThighR"),
        (16,0,36,5.8,.72,"ThighL ThighR"),(17,0,22,5,.72,"CalfL CalfR"),
        (17,0,18,.12,.2,"CalfL CalfR")],n=6)
