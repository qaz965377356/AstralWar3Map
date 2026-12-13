"""H012 authored gesture beats. +X forward, +Y left, +Z up. Times in ms.
All positions are model units. Angles are XYZ in degrees, relative to rest.
The game receives baked local transforms, with no runtime solver.
"""
from math import cos, pi, sin, sqrt

import numpy as np
from scipy.spatial.transform import Rotation as R

# Leave room for the second set of texture keys at +20000.
SEQUENCES = [
    ("Stand",0,2000,False),("Stand Ready",2333,4000,False),("Walk",4333,4893,False,320.),
    ("Attack - 1",5666,6666,True),("Attack - 2",7000,8000,True),
    ("Spell",8333,9500,True),("Spell Channel",9833,10733,True),
    ("Attack Slam",10900,11900,True),("Death",12166,13666,True),
    ("Dissipate",14000,15800,True),("Decay",16000,16600,True),
    ("Spell Slam",16800,18350,True),("Spell Throw",18500,19700,True)]
OFFSET = 20000

# x shift, squat, torso lean, shoulder yaw, lead step, right upper arm
# (open/lift), elbow, blade yaw & elevation, free arm (open/lift/bend),
# left/right ankle lift. Open is relative to the relaxed drawing.
def pose(x=0, down=1, lean=2, yaw=-8, step=4, ro=12, lift=0, bend=18,
         az=-48, up=-27, lo=-11, reach=-8, curl=19, left=0, right=0):
    return np.array([x,down,lean,yaw,step,ro,lift,bend,az,up,lo,reach,curl,left,right],float)


REST = pose()
GUARD = pose(-1,3,7,-18,9,9,12,38,-19,14,-4,15,42)
WIND = pose(-3,6,10,-42,10,-12,-28,55,-92,36,-12,41,38,3)
SLICE = pose(4,5,17,28,18,18,49,24,3,1,8,-38,20)
CROSS = pose(5,6,15,51,18,26,34,38,70,-12,13,-48,22)
REVERSE = pose(-1,5,7,-26,9,-20,16,38,-73,25,-6,22,43)
RISE = pose(1,2,-10,-23,7,-12,65,51,-32,58,27,9,27,11,3)
FLOAT = pose(2,3,-8,-37,11,-8,82,44,-52,74,34,12,17,16,6)
DROP = pose(4,10,25,25,20,17,30,19,0,-26,19,-42,26)
LAND = pose(3,13,32,32,20,20,14,17,13,-28,10,-51,35)
# The same suspended pose ends the 0.22s pre-roll + 0.20s channel and
# starts the uninterrupted, non-looping descent. No rewind at ANcl release.
AIR = pose(-1,2,-12,-26,9,1,56,67,-48,48,24,19,19,10,4)
BEATS = {
    "Attack - 1":[(0,REST),(95,GUARD),(156,WIND),(235,(WIND+SLICE)/2),
                  (285,SLICE),(375,CROSS),(515,.6*CROSS+.4*GUARD),(745,GUARD),(1000,REST)],
    "Attack - 2":[(0,REST),(105,GUARD),(156,pose(-3,6,12,27,9,25,12,65,59,48,14,-33,33)),
                  (285,pose(4,5,14,5,16,17,53,16,-6,-5,4,0,44)),
                  (395,REVERSE),(560,.65*REVERSE+.35*GUARD),(780,GUARD),(1000,REST)],
    # Q. Lead the outbound petal arc, then trace its return with a wrist reversal.
    "Attack Slam":[(0,REST),(82,GUARD),(146,WIND),(220,SLICE),(320,CROSS),
                   (380,.86*CROSS+.14*REVERSE),(463,REVERSE),(570,.87*REVERSE+.13*GUARD),
                   (785,GUARD),(1000,REST)],
    # W. Coil low before the instant relocation. Separate the arms on arrival.
    "Spell":[(0,REST),(117,pose(-4,10,22,28,8,26,-5,80,62,1,-13,38,52)),
             (220,pose(5,6,29,-12,19,4,37,34,-10,-9,8,-42,32,0,4)),
             (321,pose(7,5,21,-43,23,-24,30,32,-74,3,21,25,21,0,8)),
             (433,pose(4,4,10,-51,17,-27,4,36,-117,17,14,37,13,0,5)),
             (605,REVERSE),(825,GUARD),(1167,REST)],
    # E. Cast the circle at frame 220, lead with the free hand, gather and press
    # down at 220 + 450, the actual second damage tick.
    "Spell Throw":[(0,REST),(112,pose(-2,4,8,15,7,16,18,42,9,13,-17,2,73)),
             (220,pose(2,4,9,-30,14,-17,5,18,-85,-15,-15,57,25)),
             (402,pose(-2,2,-7,-39,11,-22,24,44,-92,34,-4,83,43)),
             (550,pose(-2,2,-11,-23,9,-13,41,57,-54,53,4,97,38)),
             (610,pose(0,3,-5,-16,10,-7,45,42,-34,42,2,89,32)),
             (670,pose(5,8,24,4,17,2,40,19,-14,-8,-3,28,20)),
             (765,pose(5,9,25,8,17,3,24,24,-22,-19,-4,17,25)),(948,GUARD),(1200,REST)],
    "Spell Channel":[(0,REST),(117,pose(-2,9,18,21,9,21,2,67,49,-2,-14,12,62)),
                     (220,pose(1,2,-3,-6,8,4,29,51,-9,26,13,3,27,4,1)),
                     (340,.82*AIR+.18*RISE),(420,AIR),(620,RISE),(900,AIR)],
    # R. Local 350ms = first rain, 550ms = high hold, 950ms = final landing.
    "Spell Slam":[(0,AIR),(185,RISE),(350,pose(3,2,7,-12,16,-12,52,43,-28,38,-6,48,24,14,5)),
                  (470,RISE),(550,FLOAT),(684,pose(-1,2,-16,-39,9,-2,105,40,-39,108,15,-8,39,18,7)),
                  (770,pose(0,3,-15,-32,12,2,109,39,-19,111,7,-19,47,15,6)),
                  (865,pose(3,4,1,1,16,10,79,33,-3,62,14,-31,32,7,3)),
                  (950,DROP),(1020,LAND),(1140,.85*LAND+.15*GUARD),(1340,GUARD),(1550,REST)],
}


def rotation(x=0,y=0,z=0):
    return R.from_euler("xyz",[x,y,z],degrees=True)


def align(v,w):
    a,b = v/np.linalg.norm(v),w/np.linalg.norm(w)
    return R.from_quat([*np.cross(a,b),1+np.dot(a,b)])


def solve_leg(pivots, index, foot, hips, shift, target, toe):
    """Two-bone IK, knee pole pointing forward. Avoid hyperextension."""
    a,b,c = pivots[[index,index+1,foot]]
    start = pivots[1]+shift+hips.apply(a-pivots[1])
    ab,bc = np.linalg.norm(b-a),np.linalg.norm(c-b)
    delta = target-start
    axis = delta/np.linalg.norm(delta)
    d = min(ab+bc-.015,np.linalg.norm(delta))
    pole = np.array([1.,.11*np.sign(a[1]),0.])
    pole -= axis*(axis@pole)
    along = (d*d+ab*ab-bc*bc)/(2*d)
    knee = axis*along+pole/np.linalg.norm(pole)*sqrt(max(0,ab*ab-along*along))
    upper,lower = align(b-a,knee),align(c-b,axis*d-knee)
    return hips.inv()*upper,upper.inv()*lower,lower.inv()*rotation(0,toe,4*np.sign(a[1]))


def author_motion(bones):
    pivots = np.array([b["pivot"] for b in bones])
    def frame(t,p,phase=0,walk=False,sway=0,trail=0):
        x,down,lean,yaw,step,ro,lift,bend,az,up,lo,reach,curl,left,right=p
        shift = np.array([x,sway,-down])
        bones[1].setdefault("trn",[]).append((t,*shift))
        pelvis = rotation(-sway*1.4,lean*.18,yaw*.32)
        spine = rotation(-sway,lean*.46,yaw*.62)
        chest = rotation(-sway*1.3-yaw*.105,lean,yaw)
        turns = {1:pelvis,2:pelvis.inv()*spine,3:spine.inv()*chest,
                 4:chest.inv()*rotation(1.2*sway,lean*.27-3-up*.1,yaw*.24+trail*.07)}
        # Right forearm and wrist have different spaces. Anchor the hand
        # to the cuff; bake the desired screen arc in the parent frame.
        turns[8] = rotation(ro,-lift,0)
        turns[9] = rotation(7,-bend,8)
        turns[21] = (chest*turns[8]*turns[9]).inv()*rotation(0,-up-10,az)
        turns[6] = rotation(lo,-reach,0)
        turns[7] = rotation(-10,-curl,-15)
        for sign,leg,foot,h in ((1,10,22,left),(-1,12,23,right)):
            dx = sign*step
            if walk:
                # Five planted intervals travel 5 * .035 * 320 / 1.15 units.
                k = (round(phase*8/pi)+(8 if sign<0 else 0))%16
                dx = (24.35-9.74*k if k<=5 else
                      (-29,-28,-21,-11,1,11,19,25,28,28)[k-6])
            target = pivots[foot]+[dx,sign*min(3.,abs(yaw)*.05),h]
            turns[leg],turns[leg+1],turns[foot] = solve_leg(
                pivots,leg,foot,pelvis,shift,target,min(25,h*2.3))
        # Lag of locks, plume, ribbons and hem responds to the turn and
        # change of level. Preserve the neutral drape during slow breathing.
        turns[5] = rotation(sway*2,-lean*.47-up*.08-4,-.22*yaw+trail*.22)
        turns[15] = rotation(2*sway,-4-abs(trail)*.09,trail*.23+3*sin(phase-.5))
        turns[14] = rotation(-sway*2,-7-.65*down-.09*abs(up),-.35*yaw+trail*.3)
        turns[16] = rotation(sway*2,-6*cos(phase-.7)-.12*abs(trail),trail*.33+7*sin(phase-1))
        turns[17] = rotation(-sway,6*cos(phase-1.6),.23*trail+9*sin(phase-1.7))
        turns[18] = rotation(.14*yaw,-9-.78*abs(step)-.58*max(left,right)-.35*lean,
                             -yaw*.22+trail*.25)
        for idx,arm in ((19,6),(20,8)):
            counter = R.from_rotvec(-.78*(chest*turns[arm]).as_rotvec())
            turns[idx] = counter*rotation(2*sway,-8-.19*abs(trail),.26*trail+7*sin(phase-idx))
        for i,q in turns.items():
            bones[i]["rot"].append((t,*q.as_euler("xyz",degrees=True)))

    for name,start,end,*_ in SEQUENCES:
        if name in ("Stand","Stand Ready","Walk"):
            walk = name=="Walk"
            n = 16 if walk else 6
            for k in range(n+1):
                a = k*2*pi/n
                t = start+round((end-start)*k/n)
                if walk:
                    s,c = sin(a+.53),cos(a+.53)
                    lift = [0,0,0,0,0,0,5,11,16,19,19,16,13,10,8,4]
                    down = [6,6.5,7,7,6,5.9,3.5,3.5][k%8]
                    p = pose(0,down,12+2*sin(2*a),12*c,13,
                             4,28*c,33-14*s,-42+17*c,-19+10*s,-8,-28*c,42+12*s,
                             lift[k%16],lift[(k+8)%16])
                    frame(t,p,a,True,1.5*s,20*s)
                else:
                    p = (GUARD if name=="Stand Ready" else REST).copy()
                    p += np.array([0,.53,1.6,3.3,0,1,-1,3,4,5,2,1,3,0,0])*sin(a)
                    frame(t,p,a,sway=.62*sin(a-.6),trail=4*cos(a))
        elif name in BEATS:
            keys = BEATS[name]
            assert keys[-1][0] == end-start
            for j,(ms,p) in enumerate(keys):
                prev = keys[max(0,j-1)][1]
                trail = 0 if j in (0,len(keys)-1) else np.clip(prev[3]-p[3],-65,65)
                phase = 2*pi*ms/(end-start)
                if name=="Spell Channel" and ms==420:
                    phase,trail = 0,0
                frame(start+ms,p,phase,sway=1.7*sin(phase),trail=trail)
        elif name=="Death":
            frame(start,REST)
            frame(start+260,LAND)
            frame(end,LAND)
    bones[0]["rot"] = [(12166,0,0,0),(12600,0,-11,0),(13100,0,-89,0),
                      (13666,0,-84,0),(14000,0,-84,0),(15800,0,-84,0),
                      (16000,0,-84,0),(16600,0,-84,0)]
    bones[0]["trn"] = [(12166,0,0,0),(13100,0,0,-8),(13666,0,0,-8),
                      (14000,0,0,-8),(15800,0,0,-48),(16000,0,0,-8),(16600,0,0,-26)]
    # A sequence with no root samples must not inherit a death rotation.
    for track in ("rot","trn"):
        for _,a,b,*_ in SEQUENCES:
            if a>16600:
                bones[0][track].extend([(a,0,0,0),(b,0,0,0)])
    return SEQUENCES


def rotation_tolerance(i, name):
    if name in ("Spell Channel", "Spell"):
        return None
    if name == "Walk" and i in (1, 10, 11, 12, 13, 22, 23):
        return .85
    return 6 if i in (5, 14, 15, 16, 17, 18, 19, 20) else 2.75


# H012: Q uses a cast animation named Attack Slam. R switches to a Lua-timed clip.
BAKE_OPTIONS = {
    "alternate_offset": OFFSET,
    "rotation_tolerance": rotation_tolerance,
    "interpolation": "nlerp",  # Preserve the accepted arm and ribbon key selection.
    "udp1": .285, "ucpt": .220, "contact_bones": (21,),
    "contacts": {"Attack Slam": (220,), "Spell Slam": (350,)},
}


def animate(bones):
    """Shared by the legacy sculpt and the D7RS build."""
    from hero_motion_bake import bake_motion
    return bake_motion(bones, author_motion(bones), **BAKE_OPTIONS)
