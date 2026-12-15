"""Lumina bind surfaces, facing +X. The measured turnaround is in pixels, not game units.

Each surface shares joint rings and UV landmarks between the dense editable scene and
the MDX. Additional master samples come from shape-preserving cubic interpolation.
"""
from math import cos, pi, sin, tau
import numpy as np
from scipy.interpolate import PchipInterpolator
from hero_rig_retarget import matrix_groups

TIARA = (8.45,0,126/1.15)


def height(v):
    return (956-v)/8


def head_z(v):
    return TIARA[2]+(420-v)*.0226


def head_space(point):
    """Fit the cranium around the fixed casting gem. Ease out down the long locks."""
    x,y,z = point
    t = min(1.,max(0.,(z-83)/16))
    t *= t*(3-2*t)
    return (x + .17*t*(TIARA[0]-x), y*(1-.235*t),
            z + .175*t*(TIARA[2]-z))


class Surface:
    def __init__(self, ids, sheet, detail):
        self.ids, self.sheet, self.detail = ids,sheet,detail
        self.vertices, self.uv, self.weights, self.faces = [], [], [], []
        self.space = None

    def patch(self, rows):
        # Authoring cage knots are the retained game LOD. Never simplify across UV or weight boundaries.
        if self.space:
            rows = [[(self.space(p),bone,uv) for p,bone,uv in row] for row in rows]
        coords = np.array([[(*p,*uv) for p,_,uv in row] for row in rows],float)
        weights = [[tuple(self.ids[k] for k in joint.split()) for _,joint,_ in row] for row in rows]
        if self.detail>1:
            for axis in (0,1):
                n = coords.shape[axis]
                sample = np.arange((n-1)*self.detail+1)/self.detail
                coords = PchipInterpolator(np.arange(n),coords,axis=axis)(sample)
        width = coords.shape[1]
        for j,row in enumerate(coords):
            for i,(x,y,z,u,v) in enumerate(row):
                n = len(self.vertices)
                self.vertices.append((x,y,z))
                self.weights.append(weights[round(j/self.detail)][round(i/self.detail)])
                self.uv.append((u,v))
                if i and j:
                    self.faces.extend([(n-width-1,n-width,n),(n-width-1,n,n-1)])

    def data(self):
        groups, table = matrix_groups(self.weights,len(self.ids))
        return dict(_vertsBytes=np.array(self.vertices,'<f4').tobytes(),
                    _uvsBytes=np.array(self.uv,'<f4').tobytes(),
                    _indicesBytes=np.array(self.faces,'<u2').tobytes(),
                    _vgroupsBytes=bytes(groups),matrixGroups=table)

    def glow(self,x,y,z,w,bone):
        self.patch([[((x,y+(2*u-1)*w,z+(1-2*v)*w),bone,(u,v)) for u in (0,1)] for v in (0,1)])


def front(u,v):
    return ((u-45)/512,v/1024)


def back(u,v):
    return ((u-976)/512,v/1024)


def faceuv(u,v):
    return (u/1254,v/1254)


def trim(t):
    return faceuv(621+10*t,399)


def gem(t):
    return faceuv(618+17*t,420)


def ribbon(surface,points,axis,texture,bone,ridge=(1,0,0),n=2):
    rows=[]
    for j,(x,y,z,w,*override) in enumerate(points):
        row=[]
        for k in range(n+1):
            t=k/n
            pos=tuple(c+w*(a*(2*t-1)+b*.32*sin(pi*t)) for c,a,b in zip((x,y,z),axis,ridge))
            row.append((pos,override[0] if override else bone,texture(t,j/(len(points)-1))))
        rows.append(row)
    surface.patch(rows)


def jewel(m,center,w,h,bone,blue=False):
    x,y,z=center
    uv=gem if blue else trim
    ribbon(m,[(x,y,z+h,.025),(x,y,z,w),(x,y,z-h,.025)],(0,1,0),lambda t,v:uv(t),bone)


def head(face,hair,metal,light):
    rows=[]
    # The jaw tapers below the cheek. Keep the eye line open and compress the lip UV.
    for v,rx,ry,span,nose in [(224,4.1,5,190,0),(307,6.6,6.5,248,0),(420,7.9,7.5,272,0),
            (544,8.04,7.86,275,0),(612,8,7.9,261,.035),(673,7.98,7.68,248,.16),
            (731,7.94,7.03,214,.65),(769,7.79,6.22,197,.22),(820,7.59,5.71,183,.17),
            (868,7.28,5.18,153,.05),(915,6.96,4.87,138,.04),(953,6.49,4.68,120,0)]:
        row=[]
        for i in range(21):
            a=(i-10)*pi/20
            x=rx*cos(a)+nose*max(0,1-abs(a)*3.9)
            if v>730:
                x+=min(2,(v-730)*.011)*(1-cos(a))
            # Narrow the texture toward the far temple instead of duplicating hair or a second eye.
            u=627+span*sin(a)
            # Move the outer canthus up a little, rounding the lower eyelids in profile.
            eye = max(0,1-abs(v-612)/106)
            z = head_z(v) - .70*np.tanh((v-615)/39) + eye*.36*sin(a)**2
            # As the jaw sweeps back, lift the sides above the tip and stay inside skin UVs.
            jaw = min(1.,max(0.,(v-775)/178))
            rise = jaw*(1.78*sin(a)**2+.87*(1-cos(a)))
            z += rise + max(0,v-868)*.004
            row.append(((x,ry*.84*sin(a),z),'Head',faceuv(u,v-rise*42)))
        rows.append(row)
    face.patch(rows)
    # Carry a shaded chin underside back to the collar.
    throat=[]
    for i in range(len(rows[-1])):
        a = (i-10)*pi/20
        throat.append(((2.4*cos(a),2.96*sin(a),98.25+1.67*sin(a)**2),'Head',faceuv(627+21*sin(a),948)))
    face.patch([rows[-1],throat])

    # Continue the dome into the nape on shared meridians to avoid a horizontal shelf in profile.
    cap = []
    for v,x,rx,ry in [(140,-2.1,.3,.3),(161,-1.7,3.8,4.15),(226,-1.1,6.8,6.68),
                      (321,-1.1,8.1,7.81),(391,-1.1,8.44,8.02)]:
        cap.append([((rx*cos(a)+x,ry*sin(a),head_z(v)),'Head',
                     faceuv(627+ry*31*sin(a),min(288,v))) for a in np.linspace(0,tau,21)])
    hair.patch(cap)
    # Share positions, but start a new UV island for the nape to avoid sampling the eyes.
    rows=[[(p,bone,faceuv(298+61*(i%3)/2,804)) for i,(p,bone,_) in enumerate(cap[-1][3:18])]]
    for v,rx,ry,dip in [(544,8.78,8.28,.1),(694,8.38,8.22,.19),(833,7.63,7.89,.76),
                        (943,6.51,7.1,1.46),(989,5.38,6.34,2.7)]:
        rows.append([((rx*cos(a)-1,ry*sin(a),head_z(v)-dip*sin(a)**2),
                     'Head',faceuv(298+61*(i%3)/2,804+(v-391)*.5))
                     for i,a in enumerate(np.linspace(.3*pi,1.7*pi,15))])
    hair.patch(rows)
    hair.patch([[((rx*cos(a)-2.1,ry*sin(a),head_z(v)),'Head',
                  faceuv(627+ry*36*sin(a),v+74)) for a in np.linspace(-pi,pi,13)]
                for v,rx,ry in [(88,.11,.13),(102,2.26,2.65),(134,3.2,3.68),(176,3.02,3.32)]])
    # Sweep each fringe along its own guide, from centre part to a pointed tip behind the cheek.
    for s in (-1,1):
        # Forehead follows the underside of the parted fringe even from a low oblique view.
        ribbon(hair,[(2.22,s*1.75,115.64,1.15),(5.86,s*2.72,113.56,2.27),
                     (7.88,s*3.44,111.25,1.96),(7.22,s*4.78,109.52,1.23),
                     (6.83,s*5.78,106.4,.12)],(-.45,s,0),
               lambda u,v:faceuv(627+s*(14+114*u+135*v),173+345*v),'Head',n=3)
        for sweep in [
            [(155,2.45,.16,.28,4,24),(218,5.28,1.96,2.43,8,180),
             (316,7.22,3.63,2.16,64,224),(428,7.91,4.96,1.91,108,266),
             (546,7.19,6.29,1.78,151,335),(632,6.8,7.5,1.61,207,363),
             (688,4.8,8.9,1.09,260,385),(712,2.58,9.96,.02,364,371)],
            [(191,4.15,3.6,2.15,86,201),(290,5.98,5.75,2.58,139,285),
             (412,5.9,7.78,2,192,354),(560,4.85,8.37,1.96,226,376),
             (673,3.66,9.36,1.56,247,388),(769,.93,10.55,.03,362,370)]]:
            rows=[]
            for v,x,y,w,a,b in sweep:
                row=[]
                for t in np.linspace(0,1,5):
                    k=2*t-1
                    pos=(x+w*(.39*sin(pi*t)-.56*k),s*(y+w*k)*.88,head_z(v)-.24*k)
                    row.append((pos,'Head',faceuv(627+s*(a+(b-a)*t),v)))
                rows.append(row)
            hair.patch(rows)

        # Longer wisps overlap the cap/side UV boundary and arc back behind the comb.
        for j in range(2):
            ribbon(hair,[(.8-j*2,s*5.24,113.7,.27),(-.55-j*2.8,s*7.37,112.1,2.11),
                         (-1.27-j*3.25,s*7.91,109.9,2.6),(-2.6-j*3,s*8.57,107,1.91),
                         (-4.4-j*2.75,s*7.7,104.4,1.11),(-7-j,s*5.22,102.38,.02)],
                   (1,s*.17,0),lambda u,v:faceuv(280+71*u,829+287*v),'Head',ridge=(0,s,0),n=2)
        for j in range(3):
            def streak(u,v):
                return faceuv(627+s*(270+57*u+14*j),800+314*v)
            ribbon(hair,[(3-j*2,s*(6.7+j*.4),106,2),(3.5-j*2,s*(7.2+.42*j),101,1.6),
                         (4-j*2.5,s*(7.3+j),96,1.67),(7.8-j*4,s*(7.41+j*1.4),91,1.21),
                         (8.24-j*7,s*(9.6+j*1.8),84,.08)],(.57,s*.84,0),streak,'Head',n=3)
        # Fill the temple behind the free lock, curving down to the jaw.
        ribbon(hair,[(3.85,s*3.5,114,2.6),(5.52,s*5.23,111,2.45),
                     (5.71,s*6.76,109,2.24),(4.3,s*7.4,104,2.1),(3.9,s*7.16,101,.22)],
               (-.7,s*.68,0),lambda u,v:faceuv(297+61*u,812+263*v),'Head',n=3)
        # Fine inner strand over the shoulder and along the edge of the collar.
        ribbon(hair,[(4.23,s*6.8,103,1),(4.65,s*6.32,99,1.02),
                     (5.64,s*6.68,95,.93),(7.22,s*6.32,92,.65,'Head Chest'),
                     (9.2,s*5.01,87,.06,'Chest')],(.3,s,0),
               lambda u,v:faceuv(627+s*(295+39*u),796+344*v),'Head')
        # A narrow cheek strand and a longer off-centre bang keep the brow and iris clear.
        ribbon(hair,[(7.14,s*5.75,108,1.16),(6.53,s*6.7,105.75,1.17),
                     (5.47,s*6.72,103,.86),(6.36,s*5.28,101.75,.46),(7.15,s*4.11,100.98,.01)],
               (-.53,s*.83,0),lambda u,v:faceuv(294+71*u,802+321*v),'Head')
        if s<0:
            ribbon(hair,[(6.21,-1.2,113.66,.66),(8.04,-2.42,111.37,1.13),
                         (8.85,-2.89,109.14,.79),(8.81,-2.63,107.28,.48),(8.21,-1.74,105.93,.02)],
                   (.24,1,0),lambda u,v:faceuv(336+53*u,813+319*v),'Head')
        # Physical gold comb and separate dangling chains with blue drops.
        for j in range(3):
            ribbon(metal,[(1,s*9.1,107,.34),(0,s*11,107.7-j,.68),
                          (-1,s*(11.34+j*1.13),112.8-j*1.62,.05)],(.35,s*.6,.5),lambda t,v:trim(t),'Head')
        jewel(metal,(2,s*10,107.5),1.53,2.08,'Head')
        jewel(metal,(2.54,s*10,107.5),.96,1.29,'Head',True)
        for x,y,z in [(2,11.82,98.25),(5.62,7.32,97.1)]:
            ribbon(metal,[(2,s*9.9,107,.21),(x,s*y,104.4,.15),(x,s*y,z,.12)],(0,1,0),lambda t,v:trim(t),'Head',n=1)
            jewel(metal,(x,s*y,z),.68,1.52,'Head')
            jewel(metal,(x+.27,s*y,z),.48,1.16,'Head',True)
        light.glow(3,s*10,107.5,2.9,'Head')
    jewel(metal,TIARA,.64,1.12,'Head',True)
    light.glow(8.9,0,TIARA[2],2.02,'Head')
    for radius in (11.98,12.55):
        metal.patch([[((-7.85,(radius+k*.19)*cos(a),109.6+(radius+k*.19)*sin(a)),
                       'Halo',trim(.5+.47*k)) for k in (-1,0,1)] for a in np.linspace(-.37,pi+.37,29)])
    jewel(metal,(-7.65,0,121.9),1.45,2.24,'Halo')
    light.glow(-7.19,0,122.2,4.9,'Halo')


def section(m,rings,n=16):
    """Cross sections share projected garment landmark widths; close the seam on the back."""
    rows=[]
    for v,x,y,rx,ry,u,half,bone,*sample in rings:
        rows.append([((x+rx*cos(a),y+ry*sin(a),height(v)),bone,front(u+half*sin(a),sample[0] if sample else v))
                     for a in np.linspace(-pi,pi,n+1)])
    m.patch(rows)


def bodice(m,metal,light):
    # Independent sternum, underbust and lumbar depths from the side view.
    # High neck and collar use the close-up texture at portrait resolution.
    metal.patch([[((x+rx*cos(a),ry*sin(a),z),bone,faceuv(627+span*sin(a),v))
                   for a in np.linspace(-pi,pi,17)]
                 for x,z,rx,ry,span,v,bone in [(0,101.15,3.59,3.38,99,963,'Head'),
                      (0,97.4,3.65,3.46,124,1025,'Head Chest'),(0,95.75,4.25,5.22,191,1107,'Chest'),
                      (0,94,5.43,7.28,248,1178,'Chest'),(.15,92.58,6.18,8.55,312,1243,'Chest')]])
    section(m,[(204,.12,0,5.45,7.75,301,44,'Chest'),
               (211,1.14,0,6.91,8.65,301,58,'Chest'),
               (231,1.63,0,8.91,8.5,301,57,'Chest'),(249,1.35,0,8.18,8.22,301,54,'Chest'),
               (265,.41,0,6.53,7.09,301,49,'Chest Spine'),(282,0,0,5.19,6,301,41,'Spine'),
               (300,0,0,5.34,5.93,301,40,'Spine'),(322,0,0,6.3,7.26,301,49,'Spine Pelvis'),
               (347,-.15,0,6.94,9.19,301,60,'Pelvis'),(382,-.58,0,7.66,10.94,301,67,'Pelvis')],20)
    # Shoulder caps share the joint with the sleeve root.
    for s,k in [(-1,'R'),(1,'L')]:
        section(m,[(176,0,s*5,2.2,2.6,301+s*55,6,'Chest',195),
                   (186,0,s*6,3.75,3.63,301+s*55,8,'Chest Arm'+k,196),
                   (204,.04,s*6.32,4.56,4.03,301+s*56,11,'Chest Arm'+k)],9)
    for x,v,w,h,bone in [(8.23,206,1.47,1.41,'Chest'),(7.21,326,1.43,2.18,'Pelvis')]:
        jewel(metal,(x,0,height(v)),w,h,bone)
        jewel(metal,(x+.58,0,height(v)),w*.67,h*.72,bone,True)
        light.glow(x+.89,0,height(v),3.44,bone)


def coat(fronts,train):
    # Ruffled apron and lining. Map only fabric between the original wavy hem and belt.
    for s in (-1,1):
        rows=[]
        for j,(v,r,w,half,bone) in enumerate([(323,6.6,7.92,47,'Pelvis'),(363,7.96,10.9,63,'Pelvis'),
                 (415,9.53,12.8,69,'Skirt Pelvis'),(460,11.15,13.2,66,'Skirt'),
                 (511,11.9,13.6,60,'Skirt'),(550,12.71,13.92,52,'Skirt')]):
            row=[]
            for i in range(13):
                q=i/12
                a=q*1.26
                fold=cos(4*pi*q)*j*.22
                edge=max(0,(j-2)/3)**2
                u=301+s*q*half
                z=height(v)+(2.1*sin(3*pi*q)+1.52*sin(7*pi*q))*edge
                x=(r+fold)*cos(a)+.72
                row.append(((x,s*(w+fold)*sin(a),z),bone,front(u,v-edge*(12+23*sin(pi*q)))))
            rows.append(row)
        fronts.patch(rows)

        # Twin ivory cascades backed by a wide embroidered train, open at the knee.
        for layer in (0,1):
            rows=[]
            for j,(v,inside,outside,depth,bone) in enumerate([
                    (332,.39,1.6,8,'Pelvis'),(380,.57,1.8,11,'Pelvis'),
                    (467,.7,1.92,14,'Pelvis Skirt'),(553,.75,1.98,16,'Skirt'),
                    (642,.69,2.03,18,'Skirt Train'),(724,.74,2.13,20,'Train'),
                    (814,.81,2.13,21.4,'Train'),(887,1.08,2.09,22,'Train')]):
                row=[]
                inner=[15,37,55,46,50,60,57,76][j]
                outer=[62,78,96,104,116,124,113,92][j]
                for i in range(10):
                    q=i/9
                    a=inside+(outside-inside)*q+.18*layer
                    r=depth+.81*sin(4*pi*q+j*.74)-layer*1.4
                    x=r*cos(a)-j*.94
                    y=s*(r+2)*sin(a)
                    z=height(v)+(1.98*sin(q*3*pi+j*.54)-layer*2.7)*j/7
                    row.append(((x,y,z),bone,front(301+s*(inner+(outer-inner)*q),v-21*layer)))
                rows.append(row)
            fronts.patch(rows)
        rows=[]
        for j,(v,x,y,w,ua,ub,bone) in enumerate([
                (320,3,6.2,1.25,37,46,'Pelvis'),(375,5,11.4,2.17,63,74,'Pelvis'),
                (471,7,15,3.25,85,98,'Pelvis Skirt'),(581,8,18,3.65,102,115,'Skirt'),
                (695,7,20,3.5,120,137,'Train'),(788,3,22,3.8,147,174,'Train'),
                (873,-4,25,4.75,173,219,'Train'),(927,-13,29,3.6,197,254,'Train'),
                (946,-26,38,.05,244,248,'Train')]):
            rows.append([((x+w*.5*sin(pi*t),s*(y+w*(2*t-1)),height(v)+w*(1-t)*.41),
                          bone,front(301+s*(ua+(ub-ua)*t),v)) for t in np.linspace(0,1,5)])
        fronts.patch(rows)
    # The back is its own volume. U follows the rear embroidery, not the front skirt.
    rows=[]
    for v,x,r,w,half,bone in [(326,0,7.43,8.9,52,'Pelvis'),(393,-1,9.2,12.6,64,'Pelvis'),
                              (505,-3.2,12.9,16.5,85,'Skirt'),(610,-5,15,19.8,98,'Skirt Train'),
                              (715,-7.4,17,22.3,112,'Train'),(806,-10,17.9,23.5,132,'Train'),
                              (854,-12,18,24.5,143,'Train'),(920,-14,19,25,106,'Train')]:
        row=[]
        for a in np.linspace(-1.59,1.59,19):
            pleat=1+.039*cos(12*a)
            row.append(((x-r*pleat*cos(a),w*pleat*sin(a),height(v)+1.2*cos(8*a)),bone,
                        back(1232-half*sin(a),min(855,v))))
        rows.append(row)
    train.patch(rows)


def arms(m,metal,glow):
    for s,k in [(-1,'R'),(1,'L')]:
        up,low,hand='Arm'+k,'LowerArm'+k,'Hand'+k
        def tube(marks,n=10):
            section(m,[(v,x,s*y,rx,ry,301+s*idx,w,b) for v,x,y,rx,ry,idx,w,b in marks],n)
        tube([(177,0,7.1,1.7,2.3,49,9,up+' Chest'),(187,.1,8.6,3.7,3.7,59,13,up),
              (206,.28,9.47,3.8,3.4,72,13,up),(226,.16,10.41,3.44,3.23,78,13,up),
              (242,.24,10.9,3.27,3.11,81,14,up),(275,-.4,12.3,2.5,2.53,84,9,up),
              (299,-.73,13.47,2.3,2.32,97,7,up+' '+low),(321,-.15,14.3,2.8,2.53,109,9,low),
              (384,2.2,18.5,2.11,2.04,139,12,low),(416,3.21,21.3,1.55,1.79,165,9,low)])
        # Bell sleeve falls below the forearm and stays open at the wrist.
        rows=[]
        for v,x,y,r,w,span,mid,bone,drop in [(242,0,11.4,3.46,3.15,17,84,up,0),
                (295,-1,13.6,3.29,3.16,18,101,up+' '+low,4),(340,.1,15.8,3.71,4,22,119,low,12),
                (375,.7,18,4.83,4.54,25,134,low,19),(400,1.57,19.8,5.5,4.81,26,150,low,29)]:
            row=[]
            for a in np.linspace(-pi,pi,17):
                f=(1-cos(a))*.5
                dx=(1+.12*sin(6*a))*r*cos(a)-.4*f*drop
                row.append(((x+dx,s*(y+w*sin(a)-.22*drop*f),height(v)-drop*f),bone,
                            front(301+s*(mid+span*sin(a)-drop*.95*f),v+drop*5*f)))
            rows.append(row)
        m.patch(rows)
        tube([(217,.16,10,4.03,3.82,78,15,up),(231,.14,10.75,4.24,3.86,80,18,up),
              (246,.29,11.4,3.75,3.66,82,15,up)],12)
        jewel(metal,(4.45,s*10.7,height(233)),1.4,2.34,up)
        jewel(metal,(5.07,s*10.7,height(233)),.88,1.47,up,True)
        tube([(414,3.2,21.3,1.58,1.65,167,8,hand),(436,4,22.52,2,1.36,185,8,hand),
              (454,4.8,23.81,1.92,1.09,191,8,hand)],8)
        for i in range(4):
            x=3.25+i*.98
            tube([(450,x,23.5,.58,.72,190,3,hand),(473,x+.5,24.89,.46,.59,200,3,hand),
                  (490-abs(1-i)*4,x+1.37,25.3,.24,.23,209,2,hand)],5)
        tube([(430,5.1,22.45,.78,.79,183,3,hand),(444,6.81,22.46,.62,.69,187,4,hand),
              (457,7.62,22.78,.29,.37,191,3,hand)],5)
    for r in (5.55,6.45):
        metal.patch([[((9,-28+(r+k*.24)*cos(a),66+(r+k*.24)*sin(a)),'Focus',trim(.49+k*.46))
                      for k in (-1,0,1)] for a in np.linspace(-pi*.63,pi*.92,22)])
    jewel(metal,(9,-28,66),2.23,6.7,'Focus')
    jewel(metal,(9.8,-28,66),1.47,4.42,'Focus',True)
    glow.glow(10.65,-28,66,9,'Focus')


def legs(m):
    for s,k in [(-1,'R'),(1,'L')]:
        hip,calf,foot='Thigh'+k,'Calf'+k,'Foot'+k
        # Top, knee, calf, ankle and shoe share ring positions at the skinning boundaries.
        rings=[(392,0,4.24,5.01,4.06,571,hip),(514,1,4.03,4.47,3.81,576,hip),
               (580,1.35,3.83,3.82,3.44,580,hip),(632,1.8,3.8,2.87,2.85,632,hip+' '+calf),
               (674,1.23,3.9,3.16,2.8,667,calf),(697,.61,4.11,3.48,3.12,697,calf),
               (732,.12,4.32,3.58,3.16,732,calf),(793,0,4.58,2.71,2.38,793,calf),
               (856,0,4.74,1.93,1.84,856,calf),(884,0,4.84,2.45,2.17,884,calf+' '+foot),
               (900,.71,4.89,3.29,2.19,900,foot),(923,2.6,5,5.31,2.56,923,foot),
               (941,4.05,5.04,6.72,2.65,941,foot),(956,4.73,5.04,6,2.51,953,foot)]
        # Avoid sampling the navy train between the narrow lower boots at a grazing angle.
        rows=[]
        for v,x,y,rx,ry,uv,bone in rings:
            centre,half = (21,14) if v<740 else ((20,8) if v<856 else (17,6))
            rows.append((v,x,s*y,rx,ry,301+s*centre,half,bone,uv))
        section(m,rows,10)
        section(m,[(897,-.6,s*4.83,2.44,1.96,301+s*17,6,foot),
                   (936,-1.2,s*4.83,1.13,1.31,301+s*17,6,foot),
                   (956,-1.3,s*4.83,.85,1.12,301+s*17,6,foot,949)],7)


def waterfall(m,metal):
    # Swept shoulder-length locks overlap the two independently swaying hip-length waves.
    for s,k in [(-1,'R'),(1,'L')]:
        mid,end='Hair'+k,'Tip'+k
        for j in range(4):
            rows=[]
            for i,(x,y,v,w,bone) in enumerate([(-4,3,87,2,'Head'),(-5.9,4,130,3.8,'Head'),
                    (-7.4,5,164,4.1,mid),(-10,6,215,3.86,mid),(-12.5,5,256,4.14,mid+' '+end),
                    (-10.9,4,295,3.98,end),(-12,5,330,3.1,end),(-13,4,366,1.83,end),
                    (-12,3,399,.03,end)]):
                row=[]
                a=1.3*i+j*1.7
                for t in np.linspace(0,1,4):
                    dx=-2.1*sin(pi*t)-.72*j+1.42*sin(a)
                    dy=(j-1.5)*2.55+w*(2*t-1)+sin(a+.66)*min(3.3,i*.62)
                    uv=faceuv(627+s*(266+17*j+49*t),800+40*i)
                    row.append(((x+dx-2.7*min(1,i/4),s*(y+dy)*(.72+.19*min(1,i/5)),height(v)+j*max(0,i-4)*.76),bone,uv))
                rows.append(row)
            m.patch(rows)
        for j in range(2):
            # Braids on the curved back of the skull.
            pts=[]
            for i in range(10):
                a=i*pi/18
                pts.append((-8.55*sin(a)-.41*cos(i*2.2+j*pi),s*8.32*cos(a),
                            106.4+sin(i*2.2+j*pi)*.52-j*1.2,1.34))
            ribbon(m,pts,(0,0,1),lambda t,v:faceuv(300+60*t,813+277*v),'Head',ridge=(-1,s*.66,0))
    jewel(metal,(-10,0,105.88),1.54,3.5,'Head')
    jewel(metal,(-10.15,0,105.88),1.13,1.8,'Head',True)


def mantle(m,glow):
    # Three overlapping rows of individually arched flight feathers, indigo at the root.
    for s,k in [(-1,'R'),(1,'L')]:
        wing='Wing'+k
        for tier,count in enumerate((8,6,4)):
            for j in range(count):
                f=j/(count-1)
                length=(1-.245*tier)
                rows=[]
                for t in np.linspace(0,1,5):
                    a=.48-1.13*f
                    d=length*(37+6*sin(pi*f))*t
                    mid=7+d*cos(a)
                    z=88+d*sin(a)+5*sin(pi*t)-tier
                    w=(3.84-.41*tier)*(.04+sin(pi*t**1.3)**.66)
                    row=[]
                    for h in [-1,0,1]:
                        pos=(-6-9*t-2.1*sin(pi*t)+tier*1.65+(1-abs(h))*.83,
                             s*(mid-w*h*sin(a)),z+w*h*cos(a))
                        uv=back(1232+s*(72+6*h+7*f),224+(97-27*tier)*t)
                        row.append((pos,wing,uv))
                    rows.append(row)
                m.patch(rows)
                if tier==0 and j%2==0:
                    glow.glow(-14,s*mid,z,4.41,wing)


def sculpt(ids,detail=1):
    sheets={'Face':'LuminaFace','Hair':'LuminaFace','Jewels':'LuminaFace','Waterfall':'LuminaFace',
            'Bodice':'LuminaFront','Arms':'LuminaFront','Legs':'LuminaFront','Coat':'LuminaFront',
            'Train':'LuminaBack','Wings':'LuminaBack','Light':'LuminaLight','Backdrop':'LuminaSky'}
    p={k:Surface(ids,v,detail) for k,v in sheets.items()}
    # Keep the face, combs, halo and emissive overlays in one coordinate space.
    for part in p.values():
        part.space = head_space
    head(p['Face'],p['Hair'],p['Jewels'],p['Light'])
    waterfall(p['Waterfall'],p['Jewels'])
    for part in p.values():
        part.space = None
    bodice(p['Bodice'],p['Jewels'],p['Light'])
    coat(p['Coat'],p['Train'])
    arms(p['Arms'],p['Jewels'],p['Light'])
    legs(p['Legs'])
    mantle(p['Wings'],p['Light'])
    p['Backdrop'].patch([[((-38,11+90*(u-.5),103+90*(.5-v)),'Root',(u,v)) for u in (0,1)] for v in (0,1)])
    return p
