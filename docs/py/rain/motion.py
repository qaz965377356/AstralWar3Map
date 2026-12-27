"""Retime the vault master by contact, with the grip solved in wrist space.

Frames here are milliseconds. The separate canopy rig consumes the opening
fraction and torsion of each clip. Rest pivots stay in MDX model space.
"""
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.interpolate import PchipInterpolator

# Name, duration, source action, time warp, blend-in/out, canopy, added yaw.
# Weapon edge crosses the forward axis at 235 ms (attack), 135 ms (Q).
CLIPS = [
    ("Stand", 2000, 5, [(0,0),(2000,2000)], (0,0), [(0,1)], []),
    ("Walk", 666, 6, [(0,0),(666,666)], (0,0), [(0,0)], []),
    ("Attack", 770, 0, [(0,0),(85,120),(175,315),(235,419),(314,537),(510,863),(770,1400)], (91,188),
     [(0,1),(60,.58),(131,0),(342,0),(490,.78),(590,1),(770,1)], []),
    ("Spell One", 668, 0, [(0,139),(51,243),(105,354),(135,423),(182,514),(290,640),(495,990),(668,1450)], (58,145),
     [(0,1),(51,.22),(100,0),(209,0),(352,.81),(477,1)], [(0,0),(67,22),(216,-26),(420,-8),(668,0)]),
    ("Spell Two", 805, 0, [(0,2139),(65,2348),(119,2440),(275,2488),(477,2511),(534,2443),(715,2110),(805,1978)], (75,196),
     [(0,1),(42,.25),(70,.21),(133,1),(486,1),(595,.63),(790,1)], [(0,0),(71,12),(143,5),(411,8),(510,4),(805,0)]),
    ("Spell Three", 602, 3, [(0,654),(84,845),(192,969),(366,1212),(602,1720)], (65,209),
     [(0,1),(63,.08),(109,0),(306,0),(423,.25),(569,1)], [(0,0),(118,-21),(305,5),(602,0)]),
    ("Spell Four", 1260, 0, [(0,78),(147,208),(244,431),(376,570),(555,845),(750,1169),(1022,1650),(1260,2140)], (156,295),
     [(0,1),(115,.39),(235,.13),(330,.57),(487,1),(1260,1)],
     [(0,0),(157,21),(324,-102),(453,-252),(600,-366),(725,-354),(1001,-362),(1260,-360)]),
    ("Spell Slam", 676, 0, [(0,2465),(75,2482),(195,2655),(366,2962),(676,3660)], (0,267),
     [(0,1),(99,1),(239,.17),(340,0),(552,.98),(676,1)], [(0,4),(105,5),(289,-26),(676,0)]),
    ("Spell Channel", 2000, 5, [(0,0),(2000,2000)], (0,0), [(0,1)], []),
    ("Death", 1590, 1, [(0,0),(170,222),(710,940),(1590,2000)], (90,0),
     [(0,1),(250,1),(513,.82),(745,0)], []),
    ("Dissipate", 1240, 1, [(0,2000),(1240,2000)], (0,0), [(0,0)], []),
]
PORTRAIT = [
    ("Portrait", 4000, 5, [(0,0),(4000,4000)], (0,0), [(0,1)], []),
    ("Portrait Talk", 2200, 5, [(0,0),(2200,2000)], (0,0), [(0,1)], []),
]

def curve(knots, t):
    if len(knots)<2:
        return np.full_like(t, float(knots[0][1]) if knots else 0., dtype=float)
    a,b = np.array(knots,dtype=float).T
    return PchipInterpolator(a,b)(np.clip(t,a[0],a[-1]))

def smooth(q):
    q=np.clip(q,0.,1.)
    return q*q*(3-2*q)

def normalized(q):
    return q/np.maximum(1.e-12,np.linalg.norm(q,axis=-1,keepdims=True))

def sample(node, field, span, t):
    track=node.get(field) or {}
    keys=[k for k in track.get("keys",[]) if span["start"]<=k["t"]<=span["end"]]
    default={"rot":[0.,0.,0.,1.],"trn":[0.,0.,0.],"scl":[1.,1.,1.]}[field]
    if not keys:
        return np.tile(default,(len(t),1))
    times=np.array([k["t"]-span["start"] for k in keys],float)
    v=np.array([k["v"] for k in keys],float)
    if field=="rot":
        flip=np.where((v[1:]*v[:-1]).sum(axis=1)<0,-1.,1.)
        v[1:]*=np.cumprod(flip)[:,None]
    q=np.stack([np.interp(t,times,col) for col in v.T],axis=1)
    return normalized(q) if field=="rot" else q

def blend(a,b,s,rot=False):
    if rot:
        b=b*np.where((a*b).sum(axis=1,keepdims=True)<0,-1.,1.)
    out=(1-s[:,None])*a+s[:,None]*b
    return normalized(out) if rot else out

def clip_pose(d, clip):
    name,duration,source,warp,(attack,release),canopy,spin=clip
    # Critical poses are pinned even when between capture steps.
    step=33 if name in ("Stand","Spell Channel","Walk","Dissipate","Portrait","Portrait Talk") else 16
    times=np.array(sorted({*range(0,duration,step),duration,
                           *(k[0] for group in (warp,canopy,spin) for k in group),
                           *(range(4,134,4) if name in ("Spell One","Spell Two","Spell Three","Attack") else ()),
                           *(range(615,852,6) if name=="Death" else ())}))
    t=curve(warp,times)
    if name=="Portrait":
        t=t%2000
    nodes=d["nodesById"]
    mix=np.ones(len(times))
    if attack: mix*=smooth(times/attack)
    if release: mix*=smooth((duration-times)/release)
    def mat(i,key):
        v=sample(nodes[i],key,d["seqs"][source],t)
        if attack or release:
            rest=sample(nodes[i],key,d["seqs"][5],np.zeros(len(times)))
            v=blend(rest,v,mix,key=="rot")
        return v
    poses={i:{key:mat(i,key) for key in ("trn","rot","scl")} for i in range(241)}
    base=poses[226]
    if spin:
        base["rot"]=(Rotation.from_euler("z",curve(spin,times)[:,None],degrees=True)*Rotation.from_quat(base["rot"])).as_quat()
    if name=="Spell Four":
        base["trn"][:,2] +=curve([(0,0),(140,-5),(345,14),(521,20),(714,2),(754,-3),(863,1),(975,0)],times)
    if name=="Spell Three":
        base["trn"][:,2] +=curve([(0,0),(65,-6),(175,7),(229,-3),(366,0)],times)
    if name=="Spell Two":
        base["trn"][:,0] +=curve([(0,0),(83,5),(191,-4),(350,0),(537,4),(805,0)],times)
    if name=="Dissipate":
        base["trn"][:,2]-=smooth(times/1100)*165
    if name in ("Stand","Portrait","Portrait Talk","Spell Channel"):
        # A long, small glance followed by a quicker refocus; keep both loops closed.
        u=times/duration
        gaze=4.4*np.sin(2*np.pi*u)**3 if name.startswith("Portrait") else 1.95*np.sin(2*np.pi*u)
        nod=1.8*(1-np.cos(2*np.pi*u)) if name=="Portrait Talk" else 1.2*np.sin(2*np.pi*u)**3
        head=Rotation.from_euler("zy",np.c_[gaze,nod],degrees=True)
        poses[5]["rot"]=(head*Rotation.from_quat(poses[5]["rot"])).as_quat()
    def global_rot(idx):
        n=nodes[idx];parent=n["parentId"];r=Rotation.from_quat(poses[idx]["rot"])
        return global_rot(parent)*r if parent>=0 else r
    # The source weapon floats on an independent root. Re-parent it to the palm
    # and solve its orientation AFTER the windup/idle crossfade.
    world=global_rot(224)
    if spin:
        world=Rotation.from_quat(base["rot"])*world
    if name in ("Spell Two","Spell Slam"):
        facing=Rotation.from_euler("xyz",[0,74,-4],degrees=True).as_quat()
        strength=smooth(times/108)*smooth((673-times)/198) if name=="Spell Two" else smooth((320-times)/260)
        world=Rotation.from_quat(blend(world.as_quat(),np.tile(facing,(len(times),1)),strength,True))
    # Cant the canopy off the silhouette. In a 3/4 gameplay camera a straight
    # overhead pose hides everything except the canopy and the boots.
    def place(i,point):
        pts=np.broadcast_to(np.array(point,dtype=float),(len(times),3))
        while i>=0:
            p=np.array(d["pivots"][i])
            b=poses[i]
            pts=Rotation.from_quat(b['rot']).apply((pts-p)*b['scl'])+p+b['trn']
            i=nodes[i]["parentId"]
        return pts
    # Rotate about the actual shoulder and elbow, never translate the
    # wrist. Extend the right arm out from the torso as the guard relaxes.
    # This also keeps its length stable at the boundaries of the clips.
    idle=1-mix
    if source==5:
        idle=np.ones(len(times))
    elif source==0 and name in ("Spell One","Spell Four","Attack"):
        idle=np.maximum(idle,smooth((t-775)/525))
    if name not in ("Walk","Dissipate") and not name.startswith("Portrait"):
        for joint,distal,desired in [(93,98,[-7.,-14.,-16.]),(98,99,[12.,-16.,-1.])]:
            current=normalized(place(distal,d["pivots"][distal])-place(joint,d["pivots"][joint]))
            dest=normalized(np.asarray(desired,dtype=float))
            diff=np.cross(current,dest)
            q=normalized(np.c_[diff,1+current@dest])
            local=global_rot(nodes[joint]["parentId"])
            tilt=Rotation.from_rotvec(Rotation.from_quat(q).as_rotvec()*idle[:,None])
            poses[joint]["rot"]=(local.inv()*tilt*local*Rotation.from_quat(poses[joint]["rot"])).as_quat()
    hand=place(99,[.08,-43.41,92.28])
    head=place(5,[1.,0.,146.])
    def redirect(r,target):
        old=r.apply([0,0,1.])
        vec=np.cross(old,target)
        cos_angle=np.einsum("ij,ij->i",old,target)
        adjust=normalized(np.c_[vec,1+cos_angle])
        return Rotation.from_quat(adjust)*r
    if name not in ("Walk","Dissipate"):
        aim=np.array([-.45,-.834,.344]) if not name.startswith("Portrait") else np.array([-.54,.22,.84])
        reach=world.apply([0,0,1.])
        goal=normalized(aim)
        world=redirect(world,normalized(reach+(goal-reach)*idle[:,None]))
    # Compute the angular clearance of the shaft and every ring as it folds.
    # A single shoulder offset only solves the idle pose, especially for a dash.
    offset=head-hand
    center=normalized(offset)
    dist=np.linalg.norm(offset,axis=1)
    minimum=np.arcsin(np.clip(19./dist,0,1))
    canopy_at=curve(canopy,times)
    # Park the canopy partly folded, while fully opening it on the guard.
    # The separate portrait still uses the painted backdrop at full span.
    if name not in ("Walk","Dissipate") and not name.startswith("Portrait"):
        breathe=(1-np.cos(times*np.pi/1000))*.5 if source==5 else 0
        canopy_at*=1-(.345-.040*breathe)*idle
    for f in np.linspace(.12,1.,20):
        ring_z=81-3*f-21*f*f+(-59*f+21*f*f+3*f)*(1-canopy_at)
        ring_r=60*f*(canopy_at+(.092+.045*(1-f))*(1-canopy_at))
        radius=np.hypot(ring_z,ring_r)
        delta=np.arccos(np.clip((dist*dist+radius*radius-22**2)/(2*radius*dist),-1,1))
        minimum=np.maximum(minimum,np.where(delta>0,np.arctan2(ring_r,ring_z)+delta,0))
    # Keep the envelope continuous as each rib passes the face.
    for k in range(1,len(times)):
        minimum[k]=max(minimum[k],minimum[k-1]-(times[k]-times[k-1])*.012)
    for k in reversed(range(len(times)-1)):
        minimum[k]=max(minimum[k],minimum[k+1]-(times[k+1]-times[k])*.012)
    axis=world.apply([0,0,1.])
    # The grip used to turn through a near-antipodal vector while the hero
    # changed footing. Guide the tip around the wrist instead. Preserve
    # the original contact samples, with independent follow-through.
    def tip_path(targets):
        end=targets[-1][0]
        def component(col):
            return curve([(row[0],row[col]) for row in targets],np.minimum(times,end))
        target=normalized(np.column_stack([component(k) for k in (1,2,3)]))
        return np.where((times<=end)[:,None],target,axis)
    if name=="Spell One":
        axis=tip_path([
            (0,-.45,-.834,.344),(21,.09,-.87,.52),(43,.75,-.37,.54),
            (68,.73,.37,.54),(91,.39,.87,.34),(106,.55,.81,.08),
            (135,.96,.29,-.22),(163,.86,-.46,-.13),(197,.06,-.94,.32),
            (232,-.44,-.68,.59),(298,-.62,-.18,.74),(421,-.54,-.14,.82),
            (575,-.47,-.74,.47),(668,-.45,-.834,.344)])
    elif name=="Spell Three":
        axis=tip_path([
            (0,-.45,-.834,.344),(23,-.16,-.98,.09),(47,.13,-.90,-.45),
            (76,.33,-.56,-.76),(122,.35,-.36,-.86),(185,.43,-.22,-.86)])
    elif name=="Spell Two":
        axis=tip_path([
            (0,-.45,-.834,.344),(26,.19,-.89,.47),(52,.79,-.44,.50),
            (88,.972,-.12,.24),(113,.96,-.068,.276)])
    elif name in ("Spell Four","Attack"):
        f=curve([(0,0),(20,.38),(37,.92),(51,.45),(92,0)],times/1.8)
        path=np.array([.69,-.52,.51]) if name!="Spell Four" else np.array([.64,-.46,.73])
        axis=normalized(axis+(path-axis)*f[:,None])
    elif name=="Death":
        guide=tip_path([(0,0,1,0),(644,-.41,-.37,.84),(690,-.69,-.17,.73),
                        (740,-.74,.39,.49),(792,-.21,.78,.56),(848,.05,.82,.56)])
        amount=smooth((times-592)/67)
        axis=normalized(axis+(guide-axis)*amount[:,None])
    c=np.einsum('ij,ij->i',axis,center)
    tilt=np.maximum(minimum,np.arccos(np.clip(c,-1,1)))
    right=normalized(axis-c[:,None]*center)
    axis=np.cos(tilt[:,None])*center+np.sin(tilt[:,None])*right
    world=redirect(world,axis)
    local=global_rot(99).inv()*world
    poses[224]={"rot":local.as_quat()}
    if name in ("Portrait","Portrait Talk","Stand","Walk","Spell Channel"):
        for node in poses.values():
            for v in node.values():
                v[-1]=v[0]
    return times,poses,canopy_at


def simplify(x,y,eps):
    """Bound the largest error of linear (short-arc for rotations) interpolation."""
    is_q=y.shape[1]==4
    if is_q:
        y=y.copy()
        y[1:]*=np.cumprod(np.where((y[1:]*y[:-1]).sum(axis=1)<0,-1.,1.))[:,None]
    if np.max(np.abs(y-y[0]))<eps*.28:
        return [[int(x[0]),y[0].tolist()]]
    keep={0,len(x)-1}
    todo=[(0,len(x)-1)]
    while todo:
        a,b=todo.pop()
        if a+1==b:continue
        f=(x[a+1:b]-x[a])/(x[b]-x[a])
        z=y[a]+(y[b]-y[a])*f[:,None]
        if is_q:z=normalized(z)
        error=np.sum((z-y[a+1:b])**2,axis=1)
        best=np.argmax(error)
        if error[best]>eps*eps:
            mid=a+1+best
            keep.add(mid);todo.extend(((a,mid),(mid,b)))
    return [[int(x[j]),y[j].tolist()]for j in sorted(keep)]

def author(d,portrait=False):
    clips=[];tracks={};at=150
    for clip in (PORTRAIT if portrait else CLIPS):
        name,duration=clip[:2]
        times,poses,open_curve=clip_pose(d,clip)
        span=times+at
        clips.append(dict(name=name,start=at,end=at+duration,
                          loop=name in ("Walk","Stand","Spell Channel","Portrait","Portrait Talk"),
                          parasol=simplify(span,open_curve[:,None],.012)))
        for i,node in poses.items():
            if i>239:continue
            for key,v in node.items():
                default=np.array({"rot":[0.,0.,0.,1.],"trn":[0.,0.,0.],"scl":[1.,1.,1.]}[key])
                if key=="rot" and np.max(np.abs(v[:,:3]))<.0002:continue
                if key!="rot" and np.max(np.abs(v-default))<.00035:continue
                eps={"rot":.008,"trn":.085,"scl":.005}[key]
                if i in (0,1,2,3,4,5,93,98,99,122,123,124,224,226):eps*=.40
                tracks.setdefault(i,{}).setdefault(key,[]).extend(simplify(span,v,eps))
        at+=duration+200
    return dict(seqs=clips,tracks=tracks)
