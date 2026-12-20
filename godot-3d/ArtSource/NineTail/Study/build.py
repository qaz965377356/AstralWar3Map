"""NineTail's non-destructive portrait study. Coordinates for sculpting are in mm."""
from pathlib import Path
import sys

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator, LinearNDInterpolator

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'Cel'))
from streams import Glb, ROOT, smooth, unit

SOURCE = ROOT / 'Game/Assets/NineTailBattle.glb'
OUT = ROOT / 'Review/NineTailStudy'
TARGET = OUT / 'NineTailStudy.glb'
KEYS = ['Blink', 'Smile']


class Append(Glb):
    """Append packed streams without rewriting shared Battle / Field views."""
    def stream(self, values, kind='VEC3', bounds=False, index=False):
        data = np.ascontiguousarray(values, '<u2' if index else '<f4')
        assert np.isfinite(data).all()
        start = len(self.buffer)
        self.buffer.extend(data.tobytes())
        self.buffer.extend(bytes(-len(self.buffer) % 4))
        a = dict(bufferView=len(self.views), componentType=5123 if index else 5126,
                 count=len(data), type=kind)
        if bounds:
            a.update(min=data.reshape(len(data), -1).min(0).tolist(),
                     max=data.reshape(len(data), -1).max(0).tolist())
        view = dict(buffer=0, byteOffset=start, byteLength=data.nbytes)
        if kind != 'SCALAR':
            view['target'] = 34962  # vertex or morph attribute
        elif index:
            view['target'] = 34963  # element array
        self.views.append(view)
        self.access.append(a)
        self.doc['buffers'][0]['byteLength'] = len(self.buffer)
        return len(self.access)-1


# Cubic guide for the upper eyeliner from the V2 sculpt, extended to its wing.
upper = PchipInterpolator([20, 24, 30, 39, 47, 55, 60, 65, 67.2, 70, 74],
                          [1675.2, 1680.5, 1685, 1687.7, 1687.9, 1686.9,
                           1685.4, 1683.9, 1682.3, 1683.1, 1686.4])


def expressions(name, points, surface):
    p = points.astype(float)*1000
    shut, smile = p.copy(), p.copy()
    x, y, z = p.T
    a = abs(x)
    # The mouth and lids sit on the existing uninterrupted porcelain surface.
    if name in ('shell', 'violet_iris', 'glaze', 'kohl', 'lash', 'cinnamon'):
        eye = y > 1660
        t = (a-43)/24
        arc = 1670.8 + 5.0*t**2 + 1.7*t
        if name in ('shell', 'violet_iris', 'glaze'):
            # Keep the sclera and iris visible until they meet behind the liner.
            # A deep retraction here exposes skin halfway through the blink.
            layer = {'shell': .29, 'violet_iris': .46, 'glaze': .62}[name]
            mid = smooth(21, 32, a[eye]) * (1-smooth(60, 67, a[eye]))
            shut[eye, 1] = arc[eye] + .65*mid + .012*(y[eye]-1678)
            shut[eye, 2] = surface(x[eye], shut[eye, 1]) + layer - .6*(1-mid)
        elif name == 'cinnamon':
            fold = y < 1703
            shut[fold, 1] = arc[fold]+5+.23*(y[fold]-1691)
            shut[fold, 2] = surface(x[fold], shut[fold, 1])+.65
            smile[~fold, 1] += 3.2-4*smooth(22, 60, a[~fold])
        else:
            above = y > 1675 + .12*(a-27)
            offset = np.where(above, (y-upper(a))*.52, -.18)
            if name == 'kohl':
                offset = (y-upper(a))*.54
            shut[:, 1] = arc + offset
            shut[:, 2] = surface(x, shut[:, 1]) + (1.45 if name=='lash' else 1.12)
        # Lift the outer corners gently. Keep the eye layers together.
        moving = eye & (y < 1703)
        smile[moving, 1] += (1.9*smooth(21, 60, a[moving])
                             + 1.4*(1-smooth(1668, 1686, y[moving])))
        smile[moving, 2] += (surface(x[moving], smile[moving, 1])
                             - surface(x[moving], y[moving]))
    elif name == 'carmine':
        smile[:, 0] *= 1.22
        smile[:, 1] += 3.6*(a/15)**1.7
        smile[:, 2] = surface(smile[:, 0], smile[:, 1]) + .62 + z-surface(x, y)
    return [(v-p)/1000 for v in (shut, smile)]


# Hand-placed finer locks. Each tuft grows from inside an existing large lock.
# Guide entries are (lateral, height, forward, half-width), in the GLB basis.
GUIDES = [
    [(-7,1811,71,1),(-34,1777,111,3),(-45,1731,116,3.7),(-42,1706,116,2.4),(-32,1690,115,.08)],
    [(3,1815,66,1),(-14,1770,120,4),(-19,1738,129,3.3),(-14,1702,128,2.6),(-3,1681,121,.08)],
    [(12,1801,78,1),(18,1761,117,4.4),(20,1727,126,3.8),(18,1696,126,2),(11,1678,118,.07)],
    [(17,1808,75,2),(42,1779,104,4.8),(50,1751,108,3.6),(59,1723,100,2),(70,1706,91,.08)],
    [(-59,1770,89,1),(-78,1738,102,4),(-83,1688,96,4.7),(-70,1651,94,2.6),(-50,1637,90,.08)],
    [(66,1773,85,1),(81,1736,96,3.7),(87,1681,92,4),(75,1642,88,2.7),(53,1626,82,.08)],
    [(-80,1773,60,1),(-107,1730,72,4.2),(-114,1682,67,3.6),(-109,1636,58,2.7),(-95,1601,54,.08)],
    [(88,1754,63,1),(108,1716,76,4.1),(118,1668,61,3.1),(115,1632,52,2),(104,1599,50,.08)],
    [(-16,1828,33,1),(-57,1834,54,3.6),(-95,1801,57,3),(-116,1755,51,2),(-122,1719,46,.08)],
    [(10,1834,36,1),(47,1841,48,3),(87,1815,57,3.6),(108,1781,62,2),(117,1749,65,.08)],
]


def strands(g, mesh, rows, sides):
    samples = np.linspace(0, 1, rows)
    theta = np.linspace(-np.pi, np.pi, sides+1)
    verts, faces = [], []
    for guide in GUIDES:
        path = CubicSpline(np.linspace(0, 1, len(guide)), guide)(samples)
        radius = np.maximum(path[:, 3:], .06)
        axis = unit(np.gradient(path[:, :3], axis=0))
        left = unit(np.cross([0., 0., 1.], axis))
        front = np.cross(axis, left)
        # Elliptical tapered volume with a longitudinal UV seam on the underside.
        ring = (left[:, None]*np.sin(theta)[None,:,None] +
                front[:, None]*np.cos(theta)[None,:,None]*.58)
        xyz = path[:, None, :3]+ring*radius[:, None]
        tangent = unit(left[:, None]*np.cos(theta)[None,:,None] -
                       front[:, None]*np.sin(theta)[None,:,None]*.58)
        normal = unit(np.cross(np.gradient(xyz, axis=0), tangent))
        for i, u in enumerate(samples):
            for j in range(sides+1):
                a = len(verts)
                verts.append([*xyz[i,j], *normal[i,j], *tangent[i,j], j/sides, 1-u])
                if i < rows-1 and j < sides:
                    b = a+sides+1
                    faces.extend([a,b,a+1, a+1,b,b+1])
    v = np.array(verts)
    tri = np.array(faces).reshape(-1, 3)
    p, q, r = v[tri, :3].transpose(1, 0, 2)
    assert np.all((np.cross(q-p, r-p)*v[tri[:,0],3:6]).sum(1) > 0)
    head = g.doc['skins'][0]['joints'].index(g.bones()['Head'])
    attrs = dict(POSITION=g.stream(v[:,:3]/1000, bounds=True),
                 NORMAL=g.stream(v[:,3:6]),
                 TANGENT=g.stream(np.c_[v[:,6:9], np.ones(len(v))], 'VEC4'),
                 TEXCOORD_0=g.stream(v[:,9:], 'VEC2'),
                 TEXCOORD_1=g.stream(np.c_[v[:,10], np.full(len(v), .58)], 'VEC2'),
                 JOINTS_0=g.stream(np.tile([head,0,0,0], (len(v),1)), 'VEC4', index=True),
                 WEIGHTS_0=g.stream(np.tile([1,0,0,0], (len(v),1)), 'VEC4'))
    mesh['primitives'].append(dict(attributes=attrs, indices=g.stream(tri.flatten(), 'SCALAR', index=True),
                                   material=g.part(mesh,'hair_bang')['material']))


def build():
    g = Append(SOURCE)
    if [m['name'] for m in g.doc['meshes']] != ['NineTailBattle','NineTailField']:
        raise ValueError('Expected the two NineTail meshes')
    face = g.attr(g.part(g.doc['meshes'][0], 'face_porcelain'), 'POSITION')*1000
    face = face[face[:,2] > 30]
    surface = LinearNDInterpolator(face[:,:2], face[:,2])
    zero = {}
    for i, m in enumerate(g.doc['meshes']):
        if 'weights' in m:
            raise ValueError('Source already has expressions')
        strands(g, m, *[(28,10), (17,6)][i])
        m.update(weights=[0., 0.], extras={'targetNames':KEYS})
        for part in m['primitives']:
            p = g.attr(part, 'POSITION').copy()
            targets = []
            for delta in expressions(g.name(part), p, surface):
                if delta.any():
                    idx = g.stream(delta, bounds=True)
                else:
                    # Share the all-zero displacement for every unmodified primitive of this size.
                    if len(p) not in zero:
                        zero[len(p)] = g.stream(np.zeros_like(p), bounds=True)
                    idx = zero[len(p)]
                targets.append(dict(POSITION=idx))
            part['targets'] = targets
    idle, = [a for a in g.doc['animations'] if a['name']=='Idle']
    timeline = np.array([[0,0,0],[.63,0,0],[.70,.65,0],[.73,1,0],[.77,1,0],
                         [.83,.32,0],[.90,0,0],[1.12,0,0],[1.55,0,.88],[1.8,0,1],
                         [2.12,0,1],[2.19,.73,.98],[2.22,1,.96],[2.26,1,.93],
                         [2.34,.22,.84],[2.4,0,.78],[2.94,0,0],[3.2,0,0]])
    sampler = dict(input=g.stream(timeline[:,0], 'SCALAR', bounds=True),
                   output=g.stream(timeline[:,1:].flatten(), 'SCALAR'), interpolation='LINEAR')
    idle['samplers'].append(sampler)
    for i, node in enumerate(g.doc['nodes']):
        if 'mesh' in node:
            idle['channels'].append(dict(sampler=len(idle['samplers'])-1,
                                         target=dict(node=i, path='weights')))
    OUT.mkdir(parents=True, exist_ok=True)
    g.save(TARGET)
    print(TARGET)


if __name__ == '__main__':
    build()
