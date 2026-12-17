"""Redwing V4 skeleton in Blender metres. Author in model space, -Y forward."""
from math import cos, sin, pi, tau, sqrt, degrees
from choreography import P, V, M, rot, at, align, ease, clamp, spline, walk_foot, run_foot

RED = {
    'Root': (None, (0,0,0)), 'Hips': ('Root', (0,0,1.057)),
    'Spine': ('Hips',(0,0,1.18)), 'Chest': ('Spine',(0,0,1.375)),
    'Head': ('Chest',(0,0,1.61)), 'Hair': ('Head',(0,.1,1.678)),
    'Ends': ('Hair',(0,.16,1.4))
}
for side,s in [('R',-1),('L',1)]:
    RED.update({
        'Thigh'+side: ('Hips',(.095*s,0,1.057)),
        'Shin'+side: ('Thigh'+side,(.101*s,.014*s-.017,.549)),
        'Foot'+side: ('Shin'+side,(.131*s,.027*s,.112)),
        'Skirt'+side: ('Hips',(.109*s,0,1.171)),
        'Arm'+side: ('Chest',(.135*s,0,1.526)),
        'Fore'+side: ('Arm'+side,(.226*s,-.016,1.288)),
        'Hand'+side: ('Fore'+side,((.329 if s>0 else -.293),-.047 if s>0 else -.065,1.044)),
    })
R = {k:V(v) for k,(_,v) in RED.items()}
# V4 loafer contact offsets, measured after taking out toe-out.
SOLE={'L':(.0546,-.175),'R':(.05,-.180)}

def weights(i, p):
    x,y,z=p
    def between(a,b,u):
        k=round(ease(u)*48)/48
        return {a:1-k,b:k}
    if i in (1,2,3,5,7,17,18):return {'Head':1}
    if i in (4,6):
        if z>1.52:return between('Hair','Head',(z-1.52)/.18)
        return between('Ends','Hair',(z-1.23)/.24)
    if i in (8,9,10,19,20):
        if z>1.56:return between('Chest','Head',(z-1.56)/.085)
        if z<1.27:return between('Hips','Spine',(z-1.15)/.12)
        return between('Spine','Chest',(z-1.27)/.13)
    if i==11:return {'Hips':1}
    if i in (12,13,16):
        w=ease((1.17-z)/.205)
        left=ease((x+.072)/.144)
        return {'Hips':1-w,'SkirtR':w*(1-left),'SkirtL':w*left}
    if i in (14,15):
        side='R' if i==14 else 'L'
        if z>.3:return between('Shin'+side,'Thigh'+side,(z-.47)/.16)
        return between('Foot'+side,'Shin'+side,(z-.112)/.096)
    if i in (28,29):return {'FootR' if i==28 else 'FootL':1}
    if i in (21,22):
        side='R' if i==21 else 'L'
        if z>1.426:return between('Arm'+side,'Chest',(.16-abs(x))/.065)
        if z<1.093:return between('Hand'+side,'Fore'+side,(z-1.03)/.063)
        return between('Fore'+side,'Arm'+side,(z-1.211)/.136)
    if i in (23,25,26,30):return {'HandR':1}
    if i in (24,27,31):return {'HandL':1}
    raise ValueError(i)

def leg(d,side,target,angle):
    h,k,a=(R[key+side] for key in ('Thigh','Shin','Foot'))
    hip=d['Hips']@h
    axis=target-hip
    n=axis.length
    axis.normalize()
    upper=(k-h).length
    lower=(a-k).length
    assert n<=upper+lower+.0001, (n,side)
    u=(upper**2-lower**2+n*n)/(2*n)
    pole=V((.12 if side=='L' else -.12,-1,0))
    bend=(pole-axis*pole.dot(axis)).normalized()
    knee=hip+axis*u+bend*sqrt(max(0,upper**2-u*u))
    d['Thigh'+side]=at(h,align(k-h,knee-hip),hip)
    d['Shin'+side]=at(k,align(a-k,target-knee),knee)
    d['Foot'+side]=at(a,angle,target)
    return knee

def redwing(clip,t):
    phase=t*tau
    running=clip=='Run'
    moving=running or clip=='Walk'
    dodge=clip=='Dodge'
    swing=cos(phase) if moving else 0
    breath=sin(phase)
    effort=sin(pi*t)**2 if dodge else 1 if running else .55 if moving else 0
    lean=effort*(17 if running else 23 if dodge else 5)+breath
    twist=8*swing+effort*12
    shift=.021*breath if moving else .105*effort if dodge else .007*breath
    drop=.084+.037*sin(phase*2) if running else .17*effort if dodge else .004*(1-cos(phase))
    pelvis=rot(0,0,-swing*5)
    feet={}
    # Reuse the same support velocities, with V4 ankle heights and toe-out.
    for side,s in [('L',1),('R',-1)]:
        foot=R['Foot'+side]
        target,angle=foot.copy(),rot()
        if moving:
            u=(t+(0 if s>0 else .5))%1
            target,angle=(run_foot if running else walk_foot)(side,u)
            target.x+=-.034+.014*s
            target.z-=.038
            # Correct the hinge height at the shoe instead of translating the skeleton.
            pitch=(angle@V((0,0,1))).angle(V((0,0,1)))
            if angle[1][2]>0:pitch=-pitch
            heel,toe=SOLE[side]
            oldHeel,oldToe=(.043,-.152) if side=='L' else (.042,-.151)
            offset=toe+.155 if running else heel-oldHeel if pitch<0 else toe-oldToe
            pivot_delta=V((0,offset,.038))
            target+=pivot_delta-rot(x=degrees(pitch))@pivot_delta
            # Remove V4 toe-out before rolling around the floor-space lateral axis.
            angle=rot(x=degrees(pitch))@rot(z=-20.6 if s>0 else 3.44)
        elif dodge:
            target+=V((effort*(.216 if s>0 else -.10),-.066*s*effort,.09*effort*(1+s*cos(phase-.85))))
        feet[side]=target,angle
        h,k=(R[key+side] for key in ('Thigh','Shin'))
        reach=(k-h).length+(foot-k).length-.00015
        delta=pelvis@(h-R['Hips'])+R['Hips']+V((shift,0,0))-target
        low=delta.z-sqrt(reach*reach-delta.x**2-delta.y**2)
        drop=.5*(drop+low+sqrt((drop-low)**2+.004**2))
    d={'Root':M.Identity(4)}
    d['Hips']=M.Translation((shift,0,-drop))@at(R['Hips'],pelvis)
    d['Spine']=d['Hips']@at(R['Spine'],rot(.6*lean,2*breath,twist*.6))
    d['Chest']=d['Spine']@at(R['Chest'],rot(.4*lean,-breath,twist*.4))
    d['Head']=d['Chest']@at(R['Head'],rot(-lean*.7,1.7*breath,-twist*.52+2*breath))
    d['Hair']=d['Head']@at(R['Hair'],rot(26*effort+1.5*breath,4*breath,-3*swing))
    d['Ends']=d['Hair']@at(R['Ends'],rot(9*effort+3*sin(phase-.7),3*breath,0))
    for side,s in [('L',1),('R',-1)]:
        knee=leg(d,side,*feet[side])
        forward=max(0,-knee.y)
        lift=ease(forward/.36)
        d['Skirt'+side]=d['Hips']@M.Translation((.014*s*effort,-.025*lift,.035*lift))@at(
            R['Skirt'+side],rot(-75*forward+40*max(0,knee.y),-s*8*effort,0))
        a,f,h=('Arm'+side,'Fore'+side,'Hand'+side)
        d[a]=d['Chest']@at(R[a],rot(s*swing*(23 if running else 16)+6*effort,-s*(6*effort+.85*breath),0))
        d[f]=d[a]@at(R[f],rot(-23*effort-2*breath))
        d[h]=d[f]@at(R[h],rot((53 if s<0 else 23)*effort-s*12*swing,0,-6*effort))
    return d

def combat(t,guard,red,base):
    # Lead with the chest, follow with the blade and recover into the original grip.
    p=R if red else P
    d=base.copy()
    if guard:
        load,sweep,twist=1,0,19
    else:
        load,sweep,twist=spline(t,[(0,0,0,0),(.22,.75,-.65,-19),(.46,1,.15,12),
                                     (.68,.93,.91,34),(.84,.55,.53,16),(1,0,0,0)])
    d['Chest']=base['Chest']@at(p['Chest'],rot(7*load,-3*load,twist))
    torsion=d['Chest']@base['Chest'].inverted()
    for k in ('Head','Hair','Ends','ArmL','ForeL','HandL','Braid','Tassel','Sleeve'):
        if k in d:d[k]=torsion@base[k]
    neck=at(d['Head']@p['Head'],rot(-5*load,0,-twist*.65))
    for k in ('Head','Hair','Ends'):d[k]=neck@d[k]
    d['ArmR']=d['Chest']@at(p['ArmR'],rot(-48*load,8*load,17*sweep))
    d['ForeR']=d['ArmR']@at(p['ForeR'],rot(-38*load,0,12*sweep))
    wrist=p['HandR']
    # The sword, guard, hilt and fingers share the same rigid transform.
    angle=rot(-114 if guard else -79*load, -36*load if guard else -28*load-25*sweep,
              14*load if guard else 61*sweep)
    d['HandR']=at(wrist,angle,d['ForeR']@wrist)
    if not red:d['Parasol']=d['HandR']
    return d
