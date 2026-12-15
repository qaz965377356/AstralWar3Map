"""Sylvia's authored cage. Distances in model space, UV landmarks in Turnaround / Face pixels."""
from math import cos, pi, sin, tau
from pathlib import Path

from PIL import Image
from lumina_sculpt import Surface
from war3_art_lib import encode_blp1_jpeg, encode_blp1_paletted

ART = Path(__file__).resolve().parents[1]/'art/kestrel'


def sheets():
    with Image.open(ART/'Turnaround.png') as master:
        yield 'KestrelCoat', master.crop((42,0,554,1024))
        yield 'KestrelTrain', master.crop((983,0,1495,1024))
    with Image.open(ART/'Face.png') as face:
        yield 'KestrelFace', face.resize((1024,1024),Image.Resampling.LANCZOS)
    import numpy as np
    v,u = np.mgrid[-1:1:128j,-1:1:128j]
    glow = Image.new('RGBA',(128,128),(76,255,211))
    glow.putalpha(Image.fromarray((255*np.exp(-4*(u*u+v*v))*(1-u*u)*(1-v*v)).astype('uint8')))
    yield 'KestrelLight',glow
    sky = np.array([6,21,32]) + np.exp(-3*((u+.1)**2+v*v))[...,None]*[34,113,93]
    yield 'KestrelSky',Image.fromarray(sky.astype('uint8'))


def textures(folder):
    out = {}
    for key,im in sheets():
        out[key] = folder/(key+'.blp')
        if im.height > 512:
            im = im.resize((512,512), Image.Resampling.LANCZOS)
        data = encode_blp1_paletted(im) if key=='KestrelLight' else encode_blp1_jpeg(im.convert('RGB'),quality=95,has_alpha=False)
        out[key].write_bytes(data)
    return out


def coat(u,v):
    return ((u-42)/512,v/1024)


def rear(u,v):
    return ((u-983)/512,v/1024)


def face(u,v):
    return (u/1254,v/1254)


def loft(mesh, rows, n=12, uv=coat):
    """Centre, independent sagittal and lateral radii, joint and UV half section."""
    angles = [tau*i/n for i in range(n+1)]
    mesh.patch([[((x+rx*cos(a),y+ry*sin(a),z),bone,uv(u+w*sin(a),v)) for a in angles]
                for x,y,z,rx,ry,bone,u,v,w in rows])


def sculpt(ids,detail=1):
    pieces = {}
    def part(name,tex='Coat'):
        pieces[name] = Surface(ids,'Kestrel'+tex,detail)
        return pieces[name]

    body, legs, arms, tail = part('Bodice'),part('Legs'),part('Gauntlets'),part('Cloak','Train')
    head, hair, crest = part('Face','Face'),part('Locks','Train'),part('Plumes','Face')
    bow, light = part('Longbow'),part('Light','Light')
    # Mandible, cheek, brow and forehead. Keep the eyes on the forward hemisphere.
    profile = [(122,.6,2,2,161,98),(120,0,6.6,6.5,248,278),(117,0,8.5,8.3,383,338),
               (114,.3,8.7,8.4,518,339),(112,.55,8.6,8.2,610,330),(110,.65,8.35,7.95,722,318),
               (108,.9,8.14,7.8,804,309),(106,1.3,7.95,7.25,873,290),
               (104.6,1.65,7.2,6.6,948,254),(102.6,2.6,6,4.5,1030,177),
               (101.1,4.2,3.8,2.3,1096,95),(100.7,5.7,1.5,.55,1112,24)]
    angles = [pi*(i/20-.5) for i in range(21)]
    head.patch([[((x+rx*cos(a)+(.85 if z==106 and abs(a)<.1 else 0),ry*sin(a),z),
                  'Head',face(627+w*sin(a),v)) for a in angles] for z,x,rx,ry,v,w in profile])
    hair.patch([[((x-rx*cos(a)-1.1*cos(a),ry*sin(a),z),'Head',rear(1247+36*sin(a),v))
                 for a in angles] for z,x,rx,ry,v in [(122,.6,2,2,36),(120,0,6.6,6.5,50),
                 (117,0,8.5,8.3,70),(114,.3,8.7,8.4,85),(112,.55,8.6,8.2,96),
                 (110,.65,8.35,7.95,106),(108,.9,8.14,7.8,120),(106,1.3,7.95,7.25,133),
                 (103,2.4,6,6,144),(100,1,4,4,155)]])
    loft(hair,[(x,0,z,r,r,'Head',1250,v,w) for x,z,r,v,w in
               [(-4,123.4,.25,14,3),(-4,122,5,37,22),(-4,119,7.2,53,30),(-5,116,6.7,70,27)]],20,rear)
    # Swept ponytail. Stagger three locks and the free tips so the waves separate in motion.
    for i in (-1,0,1):
        loft(hair,[(x,y+i*r,z-i*1.5,r*.81,r,b,1250+13*i+off,v,w) for x,y,z,r,b,v,w,off in [
            (-6,0,120,2.6,'Head',46,9,0),(-9,0,123.85,2.3,'Head Pony',54,9,0),
            (-11,0,124.5,.24,'Head Pony',60,7,0),(-13,0,123.35,2.8,'Pony',65,13,0),
            (-15,0,120.6,3.9,'Pony',77,13,0),(-16,1,112,3.7,'Pony',114,12,0),
            (-19,4,104,3.7,'Pony Curl',145,13,15),(-17,6,94,3.25,'Curl',181,10,22),
            (-16,4,88,2.8,'Curl End',236,10,10),(-19,1,81,2.2,'End',266,7,0),
            (-22,-2,77,1.3,'End',302,4,0),(-24,-4,79,.15,'End',319,1,4)]],12,rear)
    loft(body,[(x,0,z,d,w,b,298,v,r) for z,x,d,w,b,v,r in [
        (106,0,3.8,3.7,'Head',146,13),(101,0,4,4,'Head Chest',156,21),
        (99,0,5,5,'Chest',174,32),(96,0,6.3,8,'Chest',193,60),(93,0,6.4,10,'Chest',214,69),
        (90,1,7.3,9.1,'Chest',232,62),(87,1,7.8,8.5,'Chest',256,59),
        (84,.5,6.7,7.9,'Chest Spine',280,58),(80,0,5.3,6.45,'Spine',313,47),
        (78,0,5.7,6.7,'Spine',322,50),(75,0,5.7,6.8,'Spine Pelvis',349,50),
        (72,0,6.5,8.2,'Pelvis',371,62),(68,0,7.6,10.5,'Pelvis',397,81),
        (63,-.3,8.1,12.3,'Pelvis',431,97),(61,0,6.8,9.7,'Pelvis',442,74)]],24)
    loft(body,[(0,0,z,d,w,'Chest',298,v,r) for z,d,w,v,r in
               [(100,5.4,5.3,177,27),(98,7,7.6,186,48),(96,8,9,199,61),(94,7.2,9,210,45)]],16)
    for side,key in ((1,'L'),(-1,'R')):
        # Pointed ears, twin vanes and lifted temple locks.
        def fan(rows):
            crest.patch([[((x+.5*(1-k*k),side*y,z+k*h),'Head',face(627+side*u,v+k*dv))
                          for k in (-1,0,1)] for x,y,z,h,u,v,dv in rows])
        fan([(1,6.6,108,2.7,322,765,-74),(1,9,109,2,392,713,-56),
             (0,12,110,1,490,670,-27),(-1,14.1,112,.08,570,625,-2)])
        for j in range(2):
            fan([(1,7,112,1.3,370,541,-45),(0,9,114,2,434,411,-64),
                 (-2,11+j,116+j*2,2.3,470,342,-43),(-4,14-j*.25,118+4*j,.06,502,249,-2)])
        loft(crest,[(x,side*y,z,d,w,'Head',627+side*u,v,r) for x,y,z,d,w,u,v,r in [
            (6,2.9,120,1.55,2.4,115,302,72),(7.6,4.7,117,1.6,2.4,177,414,64),
            (7.35,6.4,114,1.33,1.9,252,507,54),(6.2,7.6,111,1.36,1.4,298,590,32),
            (5,8.1,108,1.2,1,330,681,22),(4,8,103,.74,.73,345,891,19),
            (4.6,7.3,98,.09,.07,357,1010,4)]],8,face)
        light.glow(1,side*10,114,2,'Head')
        # Split cape with visible ridges, tapered hems and separate secondary chains.
        tail.patch([[((x-2*cos(k*pi),side*(y+1.23*w*k),z-k*3),b+key,rear(1237+side*(u+r*k),v))
                     for k in (-1,-.5,0,.5,1)] for x,y,z,w,b,u,v,r in [
            (-5,6,74,3,'Cape',50,366,12),(-8,9,66,4,'Cape',76,430,23),
            (-9,13,53,5,'Cape',101,533,19),(-12,16,42,5,'Hem',139,632,25),
            (-15,20,32,4.4,'Hem',166,709,29),(-17,24,24,2.7,'Hem',197,776,13),
            (-18,25,15,.15,'Hem',213,837,1)]])
        loft(legs,[(x,side*y,z,d,w,b,298+side*u,v,r) for x,y,z,d,w,b,u,v,r in [
            (0,5,68,5.6,5,'Thigh'+key,49,458,18),(0,5,61,6.2,5.1,'Thigh'+key,49,510,33),
            (1,6,50,5,4.25,'Thigh'+key,55,595,26),(1,7,43,3.8,3.45,'Thigh'+key+' Calf'+key,64,642,24),
            (1,7,40,3.75,3.28,'Calf'+key,69,680,19),(0,8,36,4.7,4.25,'Calf'+key,76,708,24),
            (0,8,32,4.85,4.4,'Calf'+key,77,741,24),(-1,9,26,4.2,3.8,'Calf'+key,84,790,21),
            (0,10,14,3,2.6,'Calf'+key,90,871,12),(0,10,9,3.3,2.9,'Calf'+key+' Foot'+key,91,904,13),
            (2,10,5,5.3,3.25,'Foot'+key,91,953,12),(3.5,10,3,7.3,3.5,'Foot'+key,94,980,17),
            (3.5,10,0,7.2,3.5,'Foot'+key,94,999,19),(3.5,10,0,.1,.1,'Foot'+key,94,1004,1)]],16)
        upper,lower,hand = 'Arm'+key,'LowerArm'+key,'Hand'+key
        loft(arms,[(0,side*10,z,d,w,b,298+side*u,v,r) for z,d,w,b,u,v,r in [
            (98,.5,.6,upper,84,192,2),(96,4.7,4.5,upper,86,210,14),(93,5,4.9,upper,91,224,18),
            (89,4.8,4.9,upper,95,243,9),(88,3.4,3.15,upper,97,267,10),
            (82,3,2.8,upper,106,301,18),(77,2.8,2.75,upper+' '+lower,120,340,19),
            (75,3.4,3.24,lower,128,362,17),(72,3.5,3.4,lower,143,384,11),
            (66,2.8,2.6,lower,169,420,14),(63,2.2,2.1,lower,183,440,12),
            (61,1.9,2,lower+' '+hand,191,455,13),(58,2.5,2.3,hand,194,467,13),
            (55.7,2,1.6,hand,196,475,11),(55,.4,.4,hand,196,475,3) ]],12)
        # The central knot follows the drawing hand until release, then snaps forward.
        def limb(rows):
            loft(bow,[(x,10,58+side*z,d,w,'Bow',u,v,r) for x,z,d,w,u,v,r in rows],8)
        limb([(0,0,1.3,1.2,461,400,7),(0,6,1.4,1.4,383,218,7),
              (3,10,2.7,2.2,385,217,15),(5,16,3.4,2.1,388,227,17),
              (4,21,2.1,1.5,388,219,13),(-1,28,1.4,1.1,385,206,9),
              (-9,36,1.3,1,385,220,7),(-10,40,.85,.7,382,218,4),(-8,45,.07,.1,383,218,2)])
        limb([(2,8,.3,.35,317,192,2),(7,14,2.7,1.6,320,194,13),
              (9,20,2.1,1.25,321,198,10),(9,26,.6,.6,320,198,3),(11,31,.1,.1,318,199,1)])
        for j in (0,1):
            bow.patch([[((x+(0 if j else k*.27),10+(k*.27 if j else 0),58+side*z),b,coat(381+5*k,214))
                        for k in (-1,1)] for x,z,b in [(-10,40,'Bow'),(-10,0,'String')]])
        light.glow(9,10,58+side*15,5,'Bow')
    # Quiver and individually fletched shafts silhouette against the right shoulder.
    loft(body,[(-8,-y,z,d,d,'Chest',378,v,r) for y,z,d,v,r in [
        (3,72,2.9,845,7),(4,74,3.5,829,14),(11,93,3.6,775,12),
        (11.6,94,4,743,11),(12,95,4,713,11),(12,95.1,2.9,744,9)]],12)
    for i in (-1,0,1):
        loft(body,[(-8+i*1.6,-y-i,z+2*i,d,d,'Chest',u,v,r) for y,z,d,u,v,r in [
            (10,92,.45,380,221,5),(14,100,.45,380,214,5),
            (14.5,101,1.15,318,198,7),(16,105,1.12,317,188,7),(17,107,.1,316,189,2)]],6)
    sky = part('Sky','Sky')
    sky.patch([[((-45,100*(u-.5),110+100*(.5-v)),'Root',(u,v)) for u in (0,1)] for v in (0,1)])
    return pieces
