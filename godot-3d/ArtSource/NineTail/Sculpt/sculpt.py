"""Local sculpt pass on the reviewed fox. All control distances in mm, GLB axes."""
from collections import Counter
from pathlib import Path
import sys

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'Study'))
from build import Append, ROOT, TARGET as FIRST, unit, smooth

OUT = ROOT/'Review/NineTailSculpt'
TARGET = OUT/'NineTailSculpt.glb'
HAIR = {'hair_fall','hair_shadow','hair_sweep','hair_fine','hair_bang','hair_edge','dusty'}


def bell(x, radius):
    return np.exp(-(x/radius)**2)


def face(p):
    x, y, z = p.T
    a = abs(x)
    front = smooth(42, 78, z)*(1-smooth(1657, 1666, y))
    # Round the point without widening the temples or moving the neck seam.
    chin = front*bell(x, 32)*bell(y-1584, 15)
    dx = x*.082*front*bell(y-1604, 25)
    dy = 5.8*chin
    # Lower lip, labiomental groove and a gentler bridge into the nose tip.
    depth = (2.6*bell(y-1602, 12) - .95*bell(y-1613, 5.4)
             + .8*bell(y-1617, 3.5) + .6*bell(y-1626, 3.4)
             - 3.9*bell(y-1651, 7.4)*bell(x, 8.2))
    dz = front*(bell(x, 20)*depth + 1.4*bell(a-45, 26)*bell(y-1639, 19))
    return p+np.column_stack((dx,dy,dz))


def hair(p):
    x,y,z = p.T
    a = abs(x)
    side = np.sign(x)
    # Open the gathered lengths below each bell into an oblique, fanned cut.
    tips = (1-smooth(1065, 1233, y))*smooth(90, 145, a)*smooth(75, 112, -z)
    dx = (35+.21*(a-237))*tips*side
    dy = tips*(.28*(a-246) - 13 + 6*np.sin((z+.36*a)/15))
    dz = -tips*(11+.08*(-z-190))
    # The posterior silhouette swells above the ties, with an open center channel.
    back = smooth(1248,1340,y)*(1-smooth(1420,1715,y))*smooth(22,82,-z)
    dx += side*back*(7*smooth(0,35,a)+17*smooth(135,248,a))
    dz -= back*(9+5*np.sin(.043*a+.012*y))*smooth(85,224,-z)
    # Curl the part across the forehead. Lift the ends next to the outer lashes.
    fringe = smooth(84,112,z)*bell(y-1703,56)*(1-smooth(30,68,a))
    dx -= (6.3+3.4*np.sin(.082*x))*fringe
    dy += (2.7*np.sin(.13*x)+3.1)*fringe
    dz += 3.6*fringe*bell(y-1724,35)
    cheek = smooth(50,75,z)*smooth(37,61,a)*bell(y-1641,42)
    dx += side*cheek*5*np.sin((y-1636)/28)
    dy -= cheek*(6.5+2.8*np.sin(x*.093))
    # Keep the far temple tip from grazing the shorter chin in three-quarter view.
    temple = bell(a-91,24)*bell(z-28,24)*bell(y-1584,34)
    dy += 13*temple
    dz -= 5*temple
    return p+np.column_stack((dx,dy,dz))


def reshape(g, part, fn):
    attr = part['attributes']
    p = g.attr(part,'POSITION').astype(float)*1000
    n = g.attr(part,'NORMAL').astype(float)
    t = g.attr(part,'TANGENT').astype(float)
    result = fn(p)
    # Apply the local deformation gradient to the authored tangent frame.
    jac = np.stack([(fn(p+d)-fn(p-d))/.1 for d in np.eye(3)*.05], axis=-1)
    if np.min(np.linalg.det(jac)) <= 0:
        raise ValueError('Fold in '+g.name(part))
    n = unit(np.einsum('nji,nj->ni', np.linalg.inv(jac),n))
    t[:,:3] = unit(np.einsum('nij,nj->ni', jac, t[:,:3]))
    for target in part['targets']:
        old = g.array(target['POSITION']).astype(float)*1000
        if old.any():
            target['POSITION'] = g.stream((fn(p+old)-result)/1000,bounds=True)
    attr.update(POSITION=g.stream(result/1000,bounds=True), NORMAL=g.stream(n),
                TANGENT=g.stream(t,'VEC4'))


def dense(g, part):
    return {k:g.attr(part,k).copy() for k in ['POSITION','JOINTS_0','WEIGHTS_0','TEXCOORD_0']}


class Surfaces:
    """Batch new geometry by existing material. One skin vector for each cross section."""
    def __init__(self, g, mesh):
        self.g, self.mesh = g, mesh
        self.groups = {}
        self.parts = {g.name(p):p for p in mesh['primitives']}

    def rail(self, material, center, across, depth, width, height, weights, count):
        # 'across' and 'depth' set section orientation, independently of handedness.
        phi = np.linspace(-np.pi, np.pi, count+1)[None,:,None]
        u = unit(across)[:,None,:]*np.broadcast_to(width,(len(center),))[:,None,None]
        v = unit(depth)[:,None,:]*np.broadcast_to(height,(len(center),))[:,None,None]
        xyz = center[:,None,:]+u*np.sin(phi)+v*np.cos(phi)
        tangent = unit(u*np.cos(phi)-v*np.sin(phi))
        along = np.gradient(xyz, axis=0)
        normal = unit(np.cross(along,tangent))
        flip = (normal*(xyz-center[:,None,:])).sum()<0
        if flip:
            normal *= -1
        tex = np.stack(np.meshgrid(np.linspace(.002,.998,count+1),
                                   np.linspace(.998,.002,len(center))),axis=2)
        j,w = weights
        rows, indices = self.groups.setdefault(material,([],[]))
        start = sum(len(a) for a in rows)
        data = np.column_stack((xyz.reshape(-1,3)/1000,normal.reshape(-1,3),
                                tangent.reshape(-1,3),tex.reshape(-1,2),
                                np.repeat(j,count+1,axis=0),np.repeat(w,count+1,axis=0),
                                np.full(xyz.shape[0]*xyz.shape[1],1 if not flip else -1)))
        rows.append(data)
        a = np.arange(len(data)).reshape(len(center),-1)[:-1,:-1].ravel()+start
        b = a+count+1
        tri = np.stack([a,b,a+1,a+1,b,b+1],axis=1).reshape(-1,3)
        indices.append(tri[:,::-1] if flip else tri)

    def export(self):
        g = self.g
        for name,(rows,indices) in self.groups.items():
            v = np.concatenate(rows)
            assert len(v)<65535 and np.allclose(v[:,15:19].sum(1),1,atol=1e-4)
            attrs = dict(POSITION=g.stream(v[:,:3],bounds=True),
                         NORMAL=g.stream(v[:,3:6]),
                         TANGENT=g.stream(np.c_[v[:,6:9],v[:,19]],'VEC4'),
                         TEXCOORD_0=g.stream(v[:,9:11],'VEC2'),
                         JOINTS_0=g.stream(v[:,11:15],'VEC4',index=True),
                         WEIGHTS_0=g.stream(v[:,15:19],'VEC4'))
            if name in HAIR:
                attrs['TEXCOORD_1'] = g.stream(np.c_[v[:,10],np.full(len(v),.64)],'VEC2')
            zero = g.stream(np.zeros((len(v),3)),bounds=True)
            self.mesh['primitives'].append(dict(attributes=attrs,
                material=self.parts[name]['material'],
                indices=g.stream(np.concatenate(indices).ravel(),'SCALAR',index=True),
                targets=[dict(POSITION=zero) for _ in self.mesh['weights']]))


# Back-view layers, controlled at the crown, nape, shoulder and bell.
LOCKS = [
    [(12,1820,-71,3),(29,1740,-150,12),(43,1620,-177,14),(81,1500,-224,17),
     (92,1400,-273,15),(121,1316,-267,8),(168,1263,-222,.15)],
    [(51,1794,-98,4),(82,1705,-159,10),(110,1573,-190,16),(154,1441,-250,20),
     (173,1355,-267,16),(163,1305,-253,6),(151,1273,-226,.2)],
    [(57,1770,-87,3),(110,1660,-143,6),(157,1547,-190,9),(216,1433,-236,13),
     (224,1360,-246,9),(202,1313,-241,4),(193,1288,-226,.15)],
    [(89,1702,-83,2),(146,1610,-120,5),(224,1500,-145,7),(263,1428,-165,8),
     (260,1372,-170,6),(242,1343,-183,3),(212,1310,-194,.15)],
    [(88,1658,-112,2),(145,1585,-137,3),(207,1526,-161,3),
     (262,1463,-167,2.3),(275,1381,-172,.15)],
    [(182,1240,-165,3),(217,1195,-203,8),(255,1134,-250,12),
     (271,1077,-276,7),(240,1017,-273,.15)],
    [(197,1236,-158,3),(246,1193,-205,8),(315,1134,-223,10),
     (352,1087,-225,6),(338,1031,-215,.15)],
    [(175,1225,-170,4),(192,1170,-216,7),(214,1121,-243,8),
     (211,1074,-247,5),(179,1024,-217,.15)],
    [(195,1239,-187,2),(238,1172,-238,10),(291,1126,-262,11),
     (307,1076,-271,7),(285,1034,-259,.12)]
]


def back_locks(batch, low):
    source = dense(batch.g,batch.parts['hair_sweep'])
    pos = source['POSITION']*1000
    support = np.where(pos[:,2]<-70)[0]
    tree = cKDTree(pos[support])
    for side in (-1,1):
        for i,guide in enumerate(LOCKS):
            count = 17 if low else 32
            sample = np.linspace(0,1,count)
            path = CubicSpline(np.linspace(0,1,len(guide)),guide)(sample)
            line = path[:,:3].copy()
            line[:,0] *= side
            line[:,1] += side*(3+i%3)*sample**2
            line[:,0] += 4*np.sin(np.pi*sample)*np.cos(i+sample*5)
            tangent = unit(np.gradient(line,axis=0))
            across = unit(np.cross([0.,0.,-1.],tangent))
            depth = unit(np.cross(tangent,across))
            # Interpolate nearby skin weights, respecting the original joint indices.
            dist, idx = tree.query(line,k=10)
            idx = support[idx]
            blends = np.zeros((count,len(batch.g.bones())))
            factors = 1/(1+dist**2)
            np.add.at(blends,(np.arange(count)[:,None,None],source['JOINTS_0'][idx]),
                      factors[:,:,None]*source['WEIGHTS_0'][idx])
            joints = np.argsort(-blends,axis=1)[:,:4]
            w = np.take_along_axis(blends,joints,axis=1)
            skin = np.where(w>0,joints,0),w/w.sum(1)[:,None]
            r = np.maximum(.14,path[:,3])
            batch.rail('hair_sweep',line,across,depth,r,r*.44,skin,6 if low else 10)
            # Tapered ink on the outward edge, carried by the same bone weights.
            if not low:
                ink = .055+.67*np.sin(sample*np.pi)**.6
                batch.rail('hair_fine',line+side*across*r[:,None],across,depth,ink,ink,skin,5)


CUFF = np.array([(383,1092,47),(365,1072,91),(326,1033,117),(306,989,120),
                 (302,951,107),(295,903,80),(272,840,41),(252,758,-32),
                 (236,684,-100),(264,703,-150),(315,763,-172),(349,847,-157),
                 (362,926,-131),(368,979,-94),(373,1027,-59),(380,1067,-14)])


def trim(batch,low):
    # Follow the actual decimated boundaries. Filtering by the V2 sewing pattern
    # excludes shoulder/side seams even when the cuff is folded in projection.
    for name in ['hanging_silk','kimono_sakura']:
        part = batch.parts[name]
        src = dense(batch.g,part)
        xyz = src['POSITION'].astype(float)*1000
        uv = src['TEXCOORD_0']
        tri = batch.g.array(part['indices']).reshape(-1,3).copy()
        edges = Counter(tuple(sorted(e)) for row in tri for e in zip(row,np.roll(row,1)))
        boundary = np.unique([e for e,n in edges.items() if n==1])
        for side in (-1,1):
            ids = boundary[xyz[boundary,0]*side>0]
            if name=='hanging_silk':
                t = (uv[ids,0]-.002)/.996
                guide = CubicSpline(np.arange(17)/16,np.vstack([CUFF,CUFF[:1]]),
                                    bc_type='periodic')(t)
                ids = ids[np.linalg.norm(xyz[ids]-guide*[side,1,1],axis=1)<10]
            else:
                ids = ids[uv[ids,1]>.992]
            ids = ids[np.argsort(uv[ids,0])]
            ids = ids[np.r_[True,np.linalg.norm(np.diff(xyz[ids],axis=0),axis=1)>1]]
            line = xyz[ids]
            gaps = np.linalg.norm(np.diff(line,axis=0),axis=1)
            # Long straight spans of the lower sleeve have already been simplified.
            assert len(line)>40 and gaps.max()<75, (name,side,len(line),gaps.max())
            skin = src['JOINTS_0'][ids],src['WEIGHTS_0'][ids]
            along = unit(np.gradient(line,axis=0))
            if name=='hanging_silk':
                # Softly rolled plum silk with a lighter piping line.
                outward = unit(np.cross(along,[side,-1.,-.22]))*side
                across = unit(np.cross(along,outward))
                batch.rail('edging',line,across,outward,5.8,4.6,skin,6 if low else 10)
                batch.rail('petal_tint',line+4.3*across,across,outward,2,3.9,skin,6)
            else:
                # The inner petal layer is visible below the outer embroidered panel.
                normal = unit(np.cross(along,[0.,1.,0.]))*side
                down = unit(np.cross(along,normal))*side
                phase = uv[ids,0]*np.pi*10
                scallop = 6.5+6*np.sin(phase)**2
                under = line+down*(scallop+4)[:,None]-normal*3
                batch.rail('petal_tint',under,down,normal,scallop,4,skin,6 if low else 10)
                batch.rail('wine',line+down*3,down,normal,6,5,skin,8)
                batch.rail('gold_bright',line+normal*4,down,normal,2.1,2,skin,6)


def finish():
    g = Append(FIRST)
    for i,mesh in enumerate(g.doc['meshes']):
        for p in mesh['primitives']:
            name = g.name(p)
            if name in ('face_porcelain','carmine'):
                reshape(g,p,face)
            elif name in HAIR:
                reshape(g,p,hair)
        batch = Surfaces(g,mesh)
        back_locks(batch,i==1)
        trim(batch,i==1)
        batch.export()
    OUT.mkdir(parents=True, exist_ok=True)
    g.save(TARGET)


if __name__=='__main__':
    finish()
