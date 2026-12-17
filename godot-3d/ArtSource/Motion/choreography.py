"""Baked joint targets for Cen Ji. Metres, Blender Z up, faces -Y, 30 fps."""
from math import pi,tau,sin,cos,sqrt,radians
from mathutils import Vector as V, Matrix as M, Euler
FPS=30
DURATION={'Idle':96,'Walk':26,'Run':18,'Dodge':21}
VELOCITY={'Walk':1.6,'Run':4.6}
BONES={}
def joint(name,parent,xyz,end):
    BONES[name]=(parent,V(xyz),V(end))
joint('Root',None,(0,0,0),(0,0,.2))
joint('Hips','Root',(.04,.008,1.055),(.035,0,1.205))
joint('Spine','Hips',(.035,0,1.205),(.008,-.008,1.386))
joint('Chest','Spine',(.008,-.008,1.386),(-.01,-.01,1.576))
joint('Head','Chest',(-.01,-.01,1.636),(-.01,0,1.833))
joint('Hair','Head',(0,.11,1.698),(0,.19,1.372))
joint('Ends','Hair',(0,.19,1.372),(.05,.25,1.08))
joint('Braid','Head',(.104,-.043,1.68),(.109,-.165,1.409))
joint('Tassel','Braid',(.109,-.165,1.409),(.123,-.145,1.278))
for side,h,k,a,shoulder,elbow,wrist,hand in (
    ('L',(.142,-.003,1.055),(.091,-.066,.561),(.058,-.094,.15),(.164,-.018,1.494),(.323,-.009,1.271),(.17,-.128,1.224),(.095,-.124,1.204)),
    ('R',(-.056,.013,1.055),(-.082,.025,.561),(-.132,.149,.15),(-.161,.013,1.53),(-.255,-.013,1.274),(-.325,-.119,1.061),(-.362,-.156,.992))):
    joint('Thigh'+side,'Hips',h,k)
    joint('Shin'+side,'Thigh'+side,k,a)
    joint('Foot'+side,'Shin'+side,a,(a[0],a[1]-.137,.042))
    joint('Arm'+side,'Chest',shoulder,elbow)
    joint('Fore'+side,'Arm'+side,elbow,wrist)
    joint('Hand'+side,'Fore'+side,wrist,hand)
    s=1 if side=='L' else -1
    joint('Skirt'+side,'Hips',h,(h[0],-.13,.91))
    joint('Train'+side,'Hips',(s*.136,.068,1.076),(s*.218,.191,.71))
    joint('Hem'+side,'Train'+side,(s*.218,.191,.71),(s*.286,.276,.38))
joint('Sleeve','ArmL',(.208,-.015,1.386),(.402,0,1.142))
joint('Parasol','HandR',(-.362,-.158,.98),(-.455,-.291,.004))
P={k:b[1] for k,b in BONES.items()}
def rot(x=0,y=0,z=0):
    return Euler(tuple(map(radians,(x,y,z)))).to_matrix().to_4x4()
def at(p,r,q=None):
    return M.Translation(p if q is None else q)@r@M.Translation(-p)
def align(v,w):
    return v.rotation_difference(w).to_matrix().to_4x4()
def clamp(x):
    return max(0,min(1,x))
def ease(x):
    x=clamp(x)
    return x*x*(3-2*x)
def spline(u,controls):
    # Uniform Hermite segments, with independent pose times.
    for i in range(len(controls)-1):
        a,b=controls[i:i+2]
        if u<=b[0]:
            t=clamp((u-a[0])/(b[0]-a[0]))
            v0=controls[max(0,i-1)]; v3=controls[min(len(controls)-1,i+2)]
            return tuple(x+(y-x)*ease(t)+.5*t*(1-t)*((1-t)*(y-c)-t*(d-x))
                         for x,y,c,d in zip(a[1:],b[1:],v0[1:],v3[1:]))
    return controls[-1][1:]
def solve_leg(d,side,ankle,foot_rot):
    h,k,a=(P[n+side] for n in ('Thigh','Shin','Foot'))
    hip=d['Hips']@h
    upper=(k-h).length;lower=(a-k).length
    axis=(ankle-hip).normalized()
    span=(ankle-hip).length
    if span>upper+lower+.00001:
        raise ValueError(f'{side} leg target exceeds reach by {span-upper-lower:.4f} m')
    along=(upper**2-lower**2+span**2)/(2*span)
    pole=V((.07 if side=='L' else -.115,-1,0))
    bend=(pole-pole.dot(axis)*axis).normalized()
    knee=hip+axis*along+bend*sqrt(max(0,upper**2-along**2))
    d['Thigh'+side]=at(h,align(k-h,knee-hip),hip)
    d['Shin'+side]=at(k,align(a-k,ankle-knee),knee)
    d['Foot'+side]=at(a,foot_rot,ankle)
    return knee
# Measured forefoot and heel contacts in the V6 boots after correcting toe-out.
WALK_FLAT=(.085,.372)
WALK_OFF=.565
def walk_foot(side,t):
    left=side=='L'
    yaw=rot(z=-6 if left else 13)
    distance=VELOCITY['Walk']*DURATION['Walk']/FPS
    x=.035+(.057 if left else -.057)
    heel=.043 if left else .042
    toe=-.152 if left else -.151
    def support(u):
        pitch=35*clamp((u-WALK_FLAT[1])/(WALK_OFF-WALK_FLAT[1]))**1.85-10*ease(1-u/WALK_FLAT[0])
        pivot=V((0,heel if pitch<0 else toe,-.15))
        return V((x,distance*u-.327,.15))+pivot-rot(pitch)@pivot,pitch
    if t<=WALK_OFF:
        pos,pitch=support(t)
    else:
        # Carry the ankle past toe-off, letting the trailing knee bend.
        # Match ground velocity at both ends so the heel doesn't jab forward.
        a,_=support(WALK_OFF)
        b,_=support(0)
        u=(t-WALK_OFF)/(1-WALK_OFF)
        y=a.y+(b.y-a.y)*ease(u)+(1-WALK_OFF)*u*(1-u)*(.16*(1-u)-distance*u)
        z,pitch=spline(u,[(0,a.z,35),(.19,.28,44),(.36,.244,28),
                          (.59,.193,6),(.8,.174,-6),(.93,.165,-11),(1,b.z,-10)])
        pos=V((x+(.012 if left else -.012)*sin(pi*u)**2,y,z))
    return pos,rot(pitch)@yaw

def walking_arms(d,phase):
    chest=d['Chest']
    shoulder,elbow,wrist=(P[k+'L'] for k in ('Arm','Fore','Hand'))
    # The free hand drops below the sleeve. Lead with the upper arm, then
    # let the elbow and wrist catch up, relaxing the fingers on the backswing.
    swing=cos(phase+.09)
    upper=rot(4+24*swing)@align(elbow-shoulder,V((.102,0,-.259)))
    lower=rot(-14+28*cos(phase-.23))@align(wrist-elbow,V((.053,0,-.2)))
    basis=chest.to_3x3().to_4x4()
    d['ArmL']=chest@at(shoulder,upper)
    d['ForeL']=at(elbow,basis@lower,d['ArmL']@elbow)
    # Pose the hand relative to the forearm to avoid the sculpt's hip-rest curl.
    palm=rot(-13+25*cos(phase-.49),3,81)@align(V((.089,-.139,1.193))-wrist,V((0,0,-1)))
    d['HandL']=at(wrist,basis@palm,d['ForeL']@wrist)
    d['Sleeve']=d['ArmL']@M.Translation(V((.028,.017,.075)))@at(elbow,rot(16+6*sin(phase),-3,2*swing))

    # The loaded arm takes a shorter arc. Keep the closed parasol trailing,
    # lift it clear of the ground and let its tip lag the hand.
    shoulder,elbow,wrist=(P[k+'R'] for k in ('Arm','Fore','Hand'))
    upper=rot(4-14*swing)@align(elbow-shoulder,V((-.097,0,-.26)))
    lower=rot(-13-15*cos(phase-.19))@align(wrist-elbow,V((-.078,0,-.22)))
    d['ArmR']=chest@at(shoulder,upper)
    d['ForeR']=at(elbow,basis@lower,d['ArmR']@elbow)
    grip=P['Parasol']
    d['HandR']=at(wrist,basis@rot(23-8*cos(phase-.38)),d['ForeR']@wrist)
    d['Parasol']=at(grip,rot(44-8*cos(phase-.58),25,3*sin(phase)),d['HandR']@grip)

def run_foot(side,t):
    # During support the ankle moves exactly opposite world travel. A toe roll
    # rotates about the forefoot contact, not the ankle, just before take-off.
    distance=VELOCITY['Run']*DURATION['Run']/FPS
    contact=.29
    half=contact*distance/2
    s=1 if side=='L' else -1
    if t<=contact:
        y=(t-contact/2)*distance
        roll=31*ease((t/contact-.68)/.32)
        up=0
    else:
        f=(t-contact)/(1-contact)
        y,up,roll=spline(f,(
            (0,half,0,31),(.18,.521,.204,58),(.39,.237,.364,48),
            (.61,-.15,.314,23),(.83,-.449,.12,5),(1,-half,0,0)))
    yaw=rot(z=(-9 if side=='L' else 17)+(3 if side=='L' else -4))
    pivot=V((0,-.155,-.15))
    toe=rot(roll)
    delta=(pivot-toe@pivot) if t<=contact else V((0,0,0))
    if t>contact:
        start=rot(31)
        delta=(pivot-start@pivot)*(1-ease(f/.29))
    pos=V((.034+s*.084,y,.15+up))+delta
    return pos,toe@yaw
def pose(clip,t):
    d={'Root':M.Identity(4)}
    run=clip=='Run'
    moving=clip in VELOCITY
    dodge=clip=='Dodge'
    phase=t*tau
    breath=sin(phase); sway=sin(phase-.72)
    lean=0; twist=0; tilt=0; turn=0; strength=0
    drop=0; shift=0; pitch=0; arm=0; flare=0
    walking=clip=='Walk'
    if walking:
        # Advance the striking hip, opening the opposite shoulder.
        lean=1.35+.5*cos(2*phase-.5)
        twist=-8*cos(phase+.12)
        turn=6*cos(phase-.06)
        shift=.030*sin(phase-.07)
        tilt=-1.1*sin(phase)
        drop=.014+.015*cos(phase*2-.09)
        strength=.65
        flare=.52*sin(phase*2-1.13)
    elif run:
        # Each formula is periodic over one full two-step cycle.
        arm=cos(phase-.26)
        lean=18
        tilt=3.5*sin(phase-.66)
        twist=8*cos(phase)
        turn=-12*arm
        shift=.023*sin(phase+.08)
        drop=.104+.048*cos(phase*2-1.51)
        strength=1
        flare=sin(phase*2-1.13)
    elif dodge:
        # Gather, cut laterally to her left, settle on the leading leg, recover.
        shift,drop,lean,turn,tilt,strength,flare=spline(t,[
            (0,0,0,0,0,0,0,0),(.13,-.046,.112,14,-10,-6,.46,-.15),
            (.31,.11,.227,32,21,19,1,1),(.5,.14,.124,25,31,15,1,.78),
            (.68,.063,.169,18,14,-4,.78,.57),(.84,.017,.058,6,-3,-4,.3,.22),
            (1,0,0,0,0,0,0,0)])
        twist=.35*turn
        arm=-.64*strength
    else:
        shift=.009*breath;drop=.004*(1-cos(phase))
        lean=1.05*breath;turn=2.8*sway;tilt=-.86*breath
    hips=P['Hips']
    pelvis=rot(0,tilt*.35,twist)
    if walking:
        # The V6 bind pose has a shorter supporting leg on the left.
        roll=4.8-2.6*sin(phase)
        pelvis=rot(0,roll,twist)
        feet={}
        # Keep a small knee reserve even at maximum separation. A smooth
        # maximum avoids snapping as support passes between the feet.
        for side,offset in [('L',0),('R',.5)]:
            feet[side]=walk_foot(side,(t+offset)%1)
            ankle=feet[side][0]
            h,k,a=(P[n+side] for n in ('Thigh','Shin','Foot'))
            reach=(k-h).length+(a-k).length-.0025
            v=hips+V((shift,0,0))+pelvis@(h-hips)-ankle
            minimum=v.z-sqrt(reach*reach-v.x**2-v.y**2)
            drop=.5*(drop+minimum+sqrt((drop-minimum)**2+.004**2))
    d['Hips']=at(hips,pelvis,hips+V((shift,0,-drop)))
    spine_tilt=tilt*.48-roll if walking else tilt*.48
    chest_tilt=tilt*.52 if walking else tilt*.17
    d['Spine']=d['Hips']@at(P['Spine'],rot(lean*.66,spine_tilt,(turn-twist)*.63))
    d['Chest']=d['Spine']@at(P['Chest'],rot(lean*.34,chest_tilt,(turn-twist)*.37))
    d['Head']=d['Chest']@at(P['Head'],rot(-lean*.68, -tilt*.4, -turn*.72+(.7*breath if moving else 3.1*breath)))
    for side,s in [('L',1),('R',-1)]:
        if moving:
            pos,angle=feet[side] if walking else run_foot(side,(t+(0 if s==1 else .5))%1)
            knee=solve_leg(d,side,pos,angle)
        elif dodge:
            lift,spread,sweep=spline(t,[
                (0,0,0,0),(.14,.04,.04,0),(.32,.125,.221,-.064),
                (.50,.05,.295,-.098),(.63,0,.234,-.071),(.82,.025,.09,-.024),(1,0,0,0)
            ] if s==1 else [
                (0,0,0,0),(.17,0,0,0),(.36,.02,-.16,.08),(.52,.22,-.121,.158),
                (.67,.145,-.065,.112),(.88,0,0,0),(1,0,0,0)])
            foot=P['Foot'+side]
            pos=foot+V((spread,sweep,max(0,lift)))
            knee=solve_leg(d,side,pos,rot(0,0,(-14 if s==1 else -7)*strength))
        else:
            foot=P['Foot'+side]
            knee=solve_leg(d,side,foot,rot())
        forward=max(0,-knee.y-.04)
        back=max(0,knee.y-.025)
        lift=ease((forward-.08)/.35)
        room=V((s*(.068*lift+.055*strength*dodge),-.067*lift,.036*lift))
        drape=rot(-63*forward-3*strength,-s*(6*strength+abs(tilt)*.7),0)
        d['Skirt'+side]=d['Hips']@M.Translation(room)@at(P['Skirt'+side],drape)
        trail=(20 if run else 8)*strength+46*back+flare*3.4+2*s*sway
        d['Train'+side]=d['Hips']@at(P['Train'+side],rot(trail,-s*(4+strength*6)+tilt*1.1,-twist*.46))
        d['Hem'+side]=d['Train'+side]@at(P['Hem'+side],rot(3.6*breath+5*strength-4*flare,-tilt*.7,s*3*breath))
    # Inertial arcs. The upper braid is attached to the head, the tail follows the chest.
    wind=(24 if run else 8)*strength
    d['Hair']=d['Head']@at(P['Hair'],rot(wind+2.7*sway+2.2*flare,tilt*1.4+2*breath,turn*.4))
    d['Ends']=d['Hair']@at(P['Ends'],rot(5*sin(phase-1.9)+wind*.28+4*flare,tilt+4*sway,2*sway))
    d['Braid']=d['Chest']@at(P['Braid'],rot(-strength*6-2*breath,2*sway,0))
    d['Tassel']=d['Braid']@at(P['Tassel'],rot(-3.5*strength+3.4*sway,3*breath+3*tilt,0))
    if walking:
        walking_arms(d,phase)
        return d
    # The free arm opens from the hip. Control shoulder and forearm separately.
    shoulder=P['ArmL'];elbow=P['ForeL'];wrist=P['HandL']
    chest=d['Chest']
    amount=(.65 if run else .48)*arm
    target=V((.10 if dodge else .152,.035+amount*.27,-.25))
    if dodge:target=V((.21,-.097,-.144))
    ua=align(elbow-shoulder,target)
    fa=align(wrist-elbow,V((.132,-.178,-.02)) if dodge else V((.049,-.198+amount*.17,-.073 if run else -.145)))
    def mixrot(q):
        return M.Identity(3).to_quaternion().slerp(q.to_quaternion(),clamp(strength)).to_matrix().to_4x4()
    d['ArmL']=chest@at(shoulder,mixrot(ua))
    d['ForeL']=at(elbow,chest.to_3x3().to_4x4()@mixrot(fa),d['ArmL']@elbow)
    d['HandL']=d['ForeL']@at(wrist,rot(0,8*strength,8*strength))
    d['Sleeve']=d['ArmL']@M.Translation(V((.033,.01,.078))*strength)@at(elbow,rot(19*strength+3*breath+4*flare,2*sway,3*flare))
    # Umbrella arm. Fingers and handle share the grip pivot.
    swing=(-22 if run else -13)*arm if moving else 0
    d['ArmR']=chest@at(P['ArmR'],rot(swing-11*strength,7*strength,0))
    d['ForeR']=d['ArmR']@at(P['ForeR'],rot(-24*strength-1.6*breath))
    grip=P['Parasol']
    hand=d['ForeR']@at(P['HandR'],rot(11*strength))
    target=hand@grip
    tilt_p=(65 if run else 39)*strength+4*strength*flare
    if dodge:tilt_p=71*strength
    orient=rot(tilt_p,(13 if not dodge else 35)*strength,turn*.18)
    if not moving:
        orient=rot(tilt_p+1.4*breath,(35 if dodge else 12)*strength,turn*.18)
    ferrule=V((-.454608,-.29044,.004))
    shaft=ferrule-grip
    if not moving:
        # Pivot about the planted tip through idle and ease into the lift.
        anchor=V((ferrule.x,ferrule.y,0))
        planted=target.copy()
        planted.z=sqrt(shaft.length_squared-(target.x-anchor.x)**2-(target.y-anchor.y)**2)
        blend=ease(strength*1.35)
        target=planted.lerp(target,blend)
        pivot=align(shaft,anchor-planted)
        orient=pivot.to_quaternion().slerp(orient.to_quaternion(),blend).to_matrix().to_4x4()
    target.z=max(target.z,-(orient@shaft).z)
    d['HandR']=M.Translation(target-hand@grip)@hand
    d['Parasol']=at(grip,orient,target)
    return d

if __name__=='__main__':
    for clip,frames in DURATION.items():
        for i in range(frames+1):
            try:pose(clip,i/frames)
            except ValueError as e:print(clip,i,e)
