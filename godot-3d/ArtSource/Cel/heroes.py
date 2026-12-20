"""Calibrate the two existing Court meshes, retaining original UVs, bones and timing."""
from collections import Counter
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
from streams import Glb, ROOT, unit, smooth

FACE = {
    'Redwing': ('Redwing/V4/Redwing.V4.glb', 'rose porcelain'),
    'NineTail': ('NineTail/V2/NineTail.V2.glb', 'face_porcelain'),
    'CenJi': ('Motion/CenJi.Motion.glb', 'face'),
}


def angle(a,b):
    a,b = unit(a),unit(b)
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(a,b),axis=1),np.sum(a*b,axis=1)))


def tangent_basis(tangent, normal):
    # Reproject the original +U derivative onto the new tangent plane. Keep
    # the original bitangent sign on mirror seams.
    projected = tangent-normal*np.sum(tangent*normal,axis=1,keepdims=True)
    weak = np.linalg.norm(projected,axis=1)<1.e-5
    if weak.any():
        # UV poles and zero-area parameterizations have no unique +U.
        # Pick the least parallel cardinal axis for a stable orthogonal basis.
        n = normal[weak]
        projected[weak] = np.cross(np.eye(3)[np.argmin(np.abs(n),axis=1)],n)
    return unit(projected)


def face_pass(model, hero):
    src,skin = FACE[hero]
    original = Glb(ROOT/'ArtSource'/src)
    master, = [p for m in original.doc['meshes'] for p in m['primitives'] if original.name(p)==skin]
    battle,field = [model.part(m,skin) for m in model.doc['meshes']]
    p,uv,n,tan,ao = (model.attr(battle,k) for k in ('POSITION','TEXCOORD_0','NORMAL','TANGENT','COLOR_0'))
    q,st,ref = (original.attr(master,k) for k in ('POSITION','TEXCOORD_0','NORMAL'))
    for k in ('POSITION','NORMAL','TANGENT','TEXCOORD_0','COLOR_0'):
        assert np.shares_memory(model.attr(battle,k),model.attr(field,k))
    # Position alone cannot distinguish the face from double-sided UV seams.
    def keys(pos, tex):
        return [row.tobytes() for row in np.column_stack([pos,tex]).astype('<f4')]
    source = keys(q,st)
    counts = Counter(source)
    idx = {key:i for i,key in enumerate(source) if counts[key]==1}
    pick = np.array([idx.get(key,-1) for key in keys(p,uv)])
    h = p[:,1]-p[:,1].min()
    measured = (p[:,2]>.070)&(h>.011)&(h<.130)
    if not measured.any() or (pick[measured]<0).any():
        raise ValueError('Recheck source match before transferring normals')
    before = n.astype(float)
    target = ref[np.maximum(pick,0)].astype(float)
    interpolated = np.zeros(len(p),bool)
    if hero!='CenJi':
        # A collapsed edge can create a non-original point near a temple.
        # Interpolate only within a 4 mm neighbourhood on the same UV island,
        # with a consistent normal fan. Keep ambiguous hard edges unchanged.
        front = (p[:,2]>.034)&(h<.162)
        need = np.flatnonzero(front & (pick<0))
        if need.size:
            distance,ids = cKDTree(np.c_[q,st*.08]).query(np.c_[p[need],uv[need]*.08],k=4)
            coherent = ((ref[ids]*ref[ids[:,0],None]).sum(2).min(1)>.98)
            use = coherent & (distance[:,-1]<.004) & (np.abs(st[ids]-uv[need,None]).max((1,2))<.03)
            if use.any():
                weights = 1./np.maximum(distance[use],1.e-7)**2
                affected = need[use]
                target[affected] = unit((ref[ids[use]]*weights[...,None]).sum(1))
                interpolated[affected] = True
        w = smooth(.034,.070,p[:,2])*smooth(.163,.132,h)*((pick>=0)|interpolated)
        changed = w>0.
        out = unit(before+w[:,None]*(target-before))
        n[changed] = out[changed]
        tan[changed,:3] = tangent_basis(tan[changed,:3],out[changed])
    else:
        assert np.percentile(angle(before[measured],target[measured]),95)<.01
    # The short AO rays at individual lash vertices can leave dark freckles
    # across the cheek. Keep the painted beauty mark and illustration intact.
    assert ao.dtype==np.uint16 and np.all(ao[:,0]==ao[:,1]) and np.all(ao[:,1]==ao[:,2])
    mask = smooth(.011,.056,p[:,2])*smooth(.003,.022,h)*smooth(.147,.114,h)
    ao[:,:3] = np.rint(ao[:,:3]+(65535.-ao[:,:3])*(.91*mask[:,None])).astype('<u2')
    stats = {}
    for layer,count in (('Battle',len(p)),('Field',len(model.attr(field,'POSITION')))):
        pick = np.flatnonzero(measured[:count])
        old,new = (angle(v[pick],target[pick]) for v in (before,n.astype(float)))
        assert np.max(new)<.002
        stats[layer] = dict(samples=len(pick), median_before=round(float(np.median(old)),4),
                            max_after=round(float(new.max()),6),
                            interpolated_outside_strip=int(interpolated[:count].sum()))
    return stats


def groom(name, p, weight):
    """A smooth, orientation-preserving bend of existing solid locks and tufts."""
    x,y,z = p.T
    if name=='Redwing':
        # Stagger the points of the indigo mantle, leaving the claret underlayer
        # in the same deformation field. Break the flat line across the tips.
        w = weight*smooth(1.52,1.095,y)
        u = x + .30*(z+.15)
        scallop = np.cos(44.*u+.2)+.46*np.sin(80.*u-1.1)
        offset = [x*.081+.014*np.sin(24.*u+.17),
                  .025*scallop-.016-.026*np.cos(12.*x),
                  -.021-.012*np.sin(34.*u)]
    elif name=='NineTail':
        # Fox brush: fuller through the middle with an upturned asymmetric tip.
        w = weight*smooth(1.15,.92,y)
        tip = smooth(.895,.656,y)
        offset = [x*(.125-.17*tip)-.031*tip**2,
                  .028*tip**2+.008*np.sin(35*x), -.065*tip**2+.014*np.sin(x*34.)]
    else:
        # Carry the white lengths in one sweep; the braid, brooch, train
        # embroidery and parasol are separately rigged and stay out of it.
        w = weight*smooth(1.46,.91,y)
        offset = [.069*np.cos(6.*(y-.97))+.058*x,
                  .011*np.sin(23*x)-.021, -.025+.025*np.sin(16*x+3*y)]
    return p+w[:,None]*np.stack(offset,axis=1)


def level_portrait(model):
    """Take the Atelier portrait pose out of CenJi's *mesh*, before painting.

    portrait.head baked an XYZ Euler into the face and accessories. Apply its
    inverse in glTF (X, Z, -Y), at the original pivot after stance.LIFT. Keep
    the artist's slight downward gaze. The idle take supplies the living pose.
    """
    pivot = np.array([-.009, 1.717, .008])
    turn = Rotation.from_euler('zy', [.135, -.201]).inv().as_matrix()
    lengths = {'moon','frost','pearlgrey','slate'}
    rigid = {'face','rose','lid','black','white','roots','gold','onyx','rim','jade'}
    seen = set()
    for mesh in model.doc['meshes']:
        for part in mesh['primitives']:
            name = model.name(part).split('.')[0]
            # FieldTint groups merge e.g. eyelids with plain wardrobe surfaces.
            # Use the clear gap between the collar top and the earring tips.
            merged = name.startswith('FieldTint_')
            if not merged and name not in rigid | lengths | {'skin'}:
                continue
            pos, n, tan = (model.attr(part,k) for k in ('POSITION','NORMAL','TANGENT'))
            # The field mesh can be a prefix of the same attribute stream.
            start = pos.ctypes.data
            if start not in seen:
                seen.add(start)
                # Fade to the unchanged braid and back hair above the shoulders.
                # The neck joins the skull under the jaw, inside the collar.
                lo, hi = ((1.656,1.668) if merged else
                          (1.490,1.686) if name in lengths else
                          (1.620,1.687) if name=='skin' else (1.617,1.655))
                mask = pos[:,1]>lo
                point = pos[mask].astype(float)-pivot
                u = np.clip((pos[mask,1].astype(float)-lo)/(hi-lo),0.,1.)
                w = u*u*(3.-2.*u)
                delta = point @ (turn-np.eye(3)).T
                jac = np.eye(3)+w[:,None,None]*(turn-np.eye(3))
                jac[:,:,1] += delta*(6.*u*(1.-u)/(hi-lo))[:,None]
                if np.any(np.linalg.det(jac)<.45):
                    raise ValueError('Folded neck or lock: '+name)
                pos[mask] = pivot+point+w[:,None]*delta
                n[mask] = unit(np.linalg.solve(jac.transpose(0,2,1),n[mask,:,None])[...,0])
                tan[mask,:3] = tangent_basis((jac@tan[mask,:3,None])[...,0],n[mask])
            spec = model.access[part['attributes']['POSITION']]
            spec.update(min=pos.min(0).tolist(),max=pos.max(0).tolist())


def silhouette(model, hero):
    names = {'Redwing': ('Hair','Ends'), 'CenJi': ('Hair','Ends'),
             'NineTail': ('Tail01','Tail02','Tail03','Tail04')}[hero]
    joints = model.doc['skins'][0]['joints']
    include = np.array([model.doc['nodes'][j]['name'] in names for j in joints])
    seen, changed = set(), 0
    for mesh in model.doc['meshes']:
        for part in mesh['primitives']:
            # The training LOD either shares the high-detail prefix, or has
            # a separately packed tint surface that needs the same treatment.
            pos,normal,tan,skin,weights = (model.attr(part,k) for k in
                ('POSITION','NORMAL','TANGENT','JOINTS_0','WEIGHTS_0'))
            offset = pos.__array_interface__['data'][0]
            if offset not in seen:
                seen.add(offset)
                w = smooth(.01,.94,np.sum(include[skin]*weights,axis=1))
                band = (w>0.) & (pos[:,1] < {'CenJi':1.46,'NineTail':1.15,'Redwing':1.52}[hero])
                if not np.any(band):
                    continue
                v = pos[band].astype(float)
                updated = groom(hero,v,w[band])
                # Differential of the same warp for normals and the tangent frame.
                jac = np.stack([(groom(hero,v+axis,w[band])-groom(hero,v-axis,w[band]))/2.e-5
                                for axis in np.eye(3)*1.e-5],axis=2)
                if np.linalg.det(jac).min() < .35:
                    raise ValueError('Groom would invert the bind surface')
                new_n = unit(np.linalg.solve(jac.swapaxes(1,2),normal[band,:,None])[...,0])
                new_t = (jac @ tan[band,:3,None])[...,0]
                pos[band] = updated
                normal[band] = new_n
                tan[band,:3] = tangent_basis(new_t,new_n)
                changed += int(np.count_nonzero(band))
            spec = model.access[part['attributes']['POSITION']]
            spec.update(min=pos.min(0).tolist(),max=pos.max(0).tolist())
    return changed


# A quiet pose, basic locomotion, and the attack envelope. All offsets are
# relative to the authored rotation, in the original parent's rest axes.
CHAINS = {
    'CenJi': {'TrainL':(13.,22.,16.), 'TrainR':(14.,23.,17.),
              'HemL':(7.,12.,9.), 'HemR':(7.,12.,9.)},
    'Redwing': {'Hair':(6.,11.,7.), 'Ends':(7.,12.,9.)},
    'NineTail': {'Tail01':(9.,14.,12.), 'Tail02':(8.,13.,10.),
                 'Tail03':(12.,18.,15.), 'Tail04':(5.,10.,8.)}
}


def pose_chains(model, hero):
    d=model.doc
    parents = {child:i for i,node in enumerate(d['nodes']) for child in node.get('children',())}
    skin=d['skins'][0]
    bind = model.array(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    index = {node:i for i,node in enumerate(skin['joints'])}
    touched=set()
    for clip in d['animations']:
        mode = clip['name']
        supplied = set()
        for c in clip['channels']:
            node=c['target']['node']
            joint=d['nodes'][node]['name']
            if c['target']['path']!='rotation' or joint not in CHAINS[hero]:
                continue
            sampler=clip['samplers'][c['sampler']]
            i=sampler['output']
            assert i not in touched
            supplied.add(joint)
            touched.add(i)
            time = model.array(sampler['input']).ravel()
            q=model.array(i)
            t=(time-time[0])/(time[-1]-time[0])
            rest,run,action = CHAINS[hero][joint]
            depth = list(CHAINS[hero]).index(joint)
            # Ease to the idle offset at either end of every non-looping action.
            speed = {'Idle':0.,'Walk':.44,'Run':1.}.get(mode)
            if speed is None:
                wave = np.sin(np.pi*t)**2
                pitch = rest+(action-rest)*wave
                swing = wave*np.sin(2*np.pi*t-.33*depth)
            else:
                wave = np.sin(2*np.pi*t-.38*depth)
                # Pin the quiet frame to both ends of the attack chain.
                # Otherwise phase lag in the tips creates a small pop on Slash1.
                pitch = rest+(run-rest)*speed+(wave-wave[0])*(.71+speed*.73)
                swing = np.sin(2*np.pi*t-.41*depth+.72)
                swing = swing-swing[0]
            if hero=='CenJi':
                lateral = (1. if joint.endswith('L') else -1.)*(1.65+.42*swing)
                if mode=='Walk' and joint.endswith('R'):
                    # The parasol swings back beside HemR on the second step.
                    # Ease the right panel into its authored clearance pose for
                    # that part of the cycle. Keep the left panel billowing.
                    clearance = smooth(.11,.34,np.abs(t-.645))
                    pitch = pitch*clearance
                    lateral = lateral*clearance
            elif hero=='NineTail':
                lateral = 1.2+swing*(1.24+.16*depth)
            else:
                lateral = .72*swing
            local = Rotation.from_matrix(bind[index[parents[node]],:3,:3])
            offset = Rotation.from_euler('xz',np.stack([pitch,lateral],axis=1),degrees=True)
            out = (local*offset*local.inv()*Rotation.from_quat(q)).as_quat()
            out[np.sum(q*out,axis=1)<0] *= -1
            q[:] = out
            if speed is not None:
                assert np.abs(np.dot(q[0],q[-1]))>.99999
        assert supplied==set(CHAINS[hero]),(hero,mode,supplied)
    return len(touched)


def finish(model,hero):
    assert [m['name'] for m in model.doc['meshes']]==[hero+'Battle',hero+'Field']
    report = dict(face=face_pass(model,hero), reshaped_vertices=silhouette(model,hero),
                  secondary_tracks=pose_chains(model,hero))
    if hero=='CenJi':
        level_portrait(model)
    repaired = 0
    for mesh in model.doc['meshes']:
        for part in mesh['primitives']:
            n = model.attr(part,'NORMAL').astype(float)
            t = model.attr(part,'TANGENT')[:,:3]
            weak = (np.abs(np.sum(t*n,axis=1))>1.e-4)|(abs(np.linalg.norm(t,axis=1)-1.)>1.e-4)
            if weak.any():
                t[weak] = tangent_basis(t[weak],unit(n[weak]))
                repaired += int(weak.sum())
    report['repaired_tangents'] = repaired
    return report
