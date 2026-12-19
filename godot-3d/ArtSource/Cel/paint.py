"""Bind-space guides for controlled anime highlights, fringe shadows and ink."""
import numpy as np
from streams import smooth

# Height of the principal light curve, half-width in m, and the profile's
# apparent radius. The light moves with the hair rather than the screen.
STYLE = {
    'Redwing': (1.784,.010,.100,'rose porcelain',
                ('bang','fall','under','blue','deep','sweep','gossamer','navyink','wine','liner')),
    'NineTail': (1.774,.016,.114,'face_porcelain',
                 ('hair_fall','hair_shadow','hair_sweep','hair_edge','hair_bang','hair_fine')),
    'CenJi': (1.831,.015,.111,'face',('moon','frost','pearlgrey','slate','roots')),
    'ScarletVesper': (1.942,.013,.167,'PorcelainScarlet',('hairscarlet',)),
}


def shadow_field(points, faces):
    """A compact projection of the actual bangs onto the rest face, once per bake.

    This is a stationary cosmetic mask. It does not query the arena shadow map
    or add per-frame shadow rays. Forehead and cheek blending survive decimation.
    """
    from scipy.ndimage import gaussian_filter, maximum_filter, map_coordinates
    def raster(xyz):
        x,y,z = xyz.T
        return np.stack([y+.42*z, x-.16*z],axis=1)*1024

    offset = raster(faces).min(0)-12
    size = np.ceil((raster(faces)-offset).max(0)+13).astype(int)
    h = np.full(size,-.3)
    ij = np.rint(raster(points)-offset).astype(int)
    ok = ((ij>=0)&(ij<size)).all(1)
    np.maximum.at(h,tuple(ij[ok].T),points[ok,2])
    # Fill sub-centimetre gaps between samples in the same bang. Gaussian
    # integration of binary visibility, not of depth, avoids light leaking
    # around the eyes from a strand far behind the face.
    z = maximum_filter(h,9)
    uv = (raster(faces)-offset).T
    def at(depth):
        return map_coordinates(gaussian_filter((z>depth).astype(float),2.6),uv,order=1)
    steps = np.arange(-.1,.251,.01)
    table = np.asarray([at(s) for s in steps])
    k = np.clip((faces[:,2]+.1025)*100,0.,len(steps)-1.001)
    i = k.astype(int)
    j = np.arange(len(k))
    return table[i,j]*(1.-k+i)+table[i+1,j]*(k-i)


def finish(model,hero):
    height,width,radius,skin,hair = STYLE[hero]
    all_meshes = model.doc['meshes']
    sample = []
    # Build one casting field for both detail levels, from the better groom.
    for part in all_meshes[0]['primitives']:
        if model.name(part).lower().split('.')[0] not in hair:
            continue
        pos = model.attr(part,'POSITION')
        tri = pos[model.array(part['indices']).reshape(-1,3)]
        tri = tri[(tri[:,:,1].max(1)>height-.18)&(tri[:,:,2].max(1)>.013)]
        if len(tri):
            sample += [tri.reshape(-1,3),tri.mean(1),((tri+np.roll(tri,1,1))*.5).reshape(-1,3)]
    points = np.concatenate(sample)
    painted = {}
    for mesh in all_meshes:
        count = 0
        for part in mesh['primitives']:
            name = model.name(part)
            kind = name.lower().split('.')[0]
            if kind not in hair and name!=skin:
                continue
            pos = model.attr(part,'POSITION')
            x,y,z = pos.T
            if name==skin:
                cover = shadow_field(points,pos)
                cover *= smooth(.019,.072,z)*smooth(height-.144,height-.083,y)
                # Leave the jaw visible, stop the hull from tracing the nose.
                pressure = 1.-.85*smooth(.034,.084,z)*smooth(y.min()+.007,y.min()+.051,y)
                assert cover.max()>.73
                model.control(part,np.c_[cover,pressure])
            else:
                # Vary the glint in broad groups. No oscillating UV-frequency
                # noise, and no repeating highlights down long straight strands.
                side = (x+.017 if hero=='CenJi' else x)/radius
                a = np.arctan2(side,z/radius+.11)
                lift = .017*np.minimum(side*side,1.25)
                split = .004*np.sin(7*a+.6)+.002*np.cos(13*a)
                main = height+lift+split
                band = np.clip(.5+(y-main)/(.104+3.*width),0.,1.)
                cluster = .68+.18*np.cos(5*a+.22)+.11*np.sin(11*a+2.*z)
                hairline = .17 if kind in ('hair_fine','hair_edge','gossamer') else 1.
                fade = smooth(height-.98,height-.66,y)
                strength = hairline*cluster*(.31+.69*fade)
                if kind in ('navyink','wine','liner'):
                    # Some batches also contain the jacket, sleeves and sword.
                    joints = model.attr(part,'JOINTS_0')
                    names = model.doc['skins'][0]['joints']
                    chain = np.array([model.doc['nodes'][k]['name'] in ('Hair','Head','Ends')
                                      for k in names])
                    strength *= smooth(.19,.89,(model.attr(part,'WEIGHTS_0')*chain[joints]).sum(1))
                model.control(part,np.c_[band,strength])
            count += len(pos)
        painted[mesh['name']] = count
    return painted
