"""Face, hair and brocade for the articulated Cen Ji model."""
import bpy
from math import sin, cos, pi, tau, sqrt, exp, atan2
from mathutils import Vector as V
from mesh import strand_coords, mat, palette, bind, grid, ball, sweep, arc
from pathlib import Path


def curve(points, samples=5):
    p=list(map(V,points))
    out=[]
    for i in range(len(p)-1):
        a,b,c,d=p[max(0,i-1)],p[i],p[i+1],p[min(i+2,len(p)-1)]
        for j in range(samples):
            t=j/samples
            out.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*b-3*c+d-a))))
    return out+[p[-1]]


def sculpt():
    bind('Head')
    mat('face','ffffff',rough=.64)
    profile=[(1.468,.003,.005,-.061),(1.474,.022,.022,-.045),(1.489,.044,.047,-.032),
        (1.507,.063,.07,-.018),(1.532,.079,.084,-.006),(1.555,.086,.092,.001),
        (1.584,.089,.096,.004),(1.62,.092,.098,.007),(1.656,.088,.09,.012),
        (1.69,.065,.071,.013),(1.71,.022,.027,.016)]
    def gaussian(u,v): return exp(-u*u-v*v)
    rows=[]
    for z,w,d,cy in curve(profile,9):
        row=[]
        for i in range(112):
            a=tau*i/112
            x=w*sin(a)
            y=cy-d*cos(a)
            if cos(a)>0:
                # Continuous muzzle, nose bridge, orbital rim, lids, cheeks and lips.
                u=abs(x)
                y-=.0045*gaussian((u-.046)/.031,(z-1.544)/.022)
                y+=.0042*gaussian((u-.037)/.03,(z-1.571)/.014)
                y-=.0038*gaussian((u-.037)/.016,(z-1.568)/.009)
                y-=.0027*gaussian((u-.032)/.026,(z-1.589)/.01)
                y-=.008*gaussian(x/.011,(z-1.548)/.03)
                y-=.012*gaussian(x/.009,(z-1.531)/.009)
                y-=.005*gaussian((u-.01)/.006,(z-1.528)/.006)
                y-=.004*gaussian(x/.025,(z-1.506)/.015)
                y-=.0025*gaussian(x/.017,(z-1.501)/.0038)
                y-=.002*gaussian((u-.005)/.011,(z-1.511)/.003)
                y-=.004*gaussian(x/.017,(z-1.481)/.008)
            row.append((x,y,z))
        rows.append(row)
    grid('face',rows,cap=True)
    for s in [-1,1]:
        ball('skin',(.088*s,-.001,1.555),(.014,.011,.026))
        ball('rose',(.094*s,-.009,1.555),(.006,.004,.014))
        ball('gold',(.092*s,-.012,1.536),(.004,.004,.004))
        # Gold fittings sit against the ear, rather than floating beyond the hair.
        sweep('gold',[(s*.093,-.012,1.536),(s*.1,-.019,1.507)],.001)
        sweep('jade',[(s*.1,-.019,1.491),(s*.1,-.019,1.5),(s*.1,-.019,1.51)],[.001,.005,.001])


def texture(obj):
    folder=Path(__file__).parent/'Textures'
    hair={'lavender','silver','hair','snow','ash'}
    for key in ['face','red','silk','wine','pearl',*sorted(hair)]:
        material=palette[key]
        tree=material.node_tree
        node=tree.nodes.new('ShaderNodeTexImage')
        node.image=bpy.data.images.load(str(folder/('Face.png' if key=='face' else ('Hair.png' if key in hair else 'Brocade.png'))),check_existing=True)
        node.location=(-650,180)
        output=node.outputs['Color']
        if key!='face':
            mix=tree.nodes.new('ShaderNodeMixRGB')
            mix.location=(-365,180)
            mix.blend_type='MULTIPLY'
            mix.inputs[0].default_value=1
            mix.inputs[1].default_value=material.diffuse_color
            tree.links.new(output,mix.inputs[2])
            output=mix.outputs[0]
        tree.links.new(output,tree.nodes['Principled BSDF'].inputs['Base Color'])
    mesh=obj.data
    uv=mesh.uv_layers.new(name="Paint")
    for poly in mesh.polygons:
        key=mesh.materials[poly.material_index].name
        for j in poly.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[j].vertex_index].co
            if key=='face':
                # Prevent the face from wrapping round to the rear cranium.
                u=.5+x/.178
                v=.63+(z-1.568)/.162
                v-=.03*sin((z-1.568)*64)*exp(-((z-1.568)/.023)**2)
                v-=.018*exp(-((z-1.51)/.024)**2)
                if y>-.014: u=.02
                u=max(.01,min(.99,u));v=max(.02,min(.99,v))
            elif key in hair:
                u,v=strand_coords.get((x,y,z),(x*3,z))
            else:
                u,v=(x+.54*y)*3.7,z*3.7
            uv.data[j].uv=(u,v)
    for tex in bpy.data.images:
        if tex.source=='FILE' and tex.has_data: tex.pack()


def coiffure():
    bind('Head')
    mat('snow','fffafa',rough=.39)
    mat('lavender','d6d1e5',rough=.44)
    mat('ash','aaa6be',rough=.52)
    ball('lavender',(0,.026,1.623),(.098,.098,.101),36,20)
    def strand(points,width,key='hair',ref=(0,-1,0),fine=False):
        p=curve(points,5)
        w=[]
        for j in range(len(p)):
            t=j/(len(p)-1)
            w.append(width*(.38+.62*sin(pi*t**.64)**.7)*(1-t**3)+.00006)
        sweep(key,p,w,8,.42,ref)
        if fine:return
        # Catchlights travel along the curved clump instead of forming flat bands.
        for k in [-.68,.38]:
            trace=[]
            last=None
            for i,v in enumerate(p):
                d=(p[min(i+1,len(p)-1)]-p[max(0,i-1)]).normalized()
                n=d.cross(ref) if last is None else last-last.dot(d)*d
                if n.length<.001:n=d.orthogonal()
                n.normalize()
                last=n
                trace.append(v+n*(w[i]*k)+d.cross(n)*(sqrt(1-k*k)*.43*w[i]))
            sweep('snow' if k < 0 else 'ash',trace,[.00006+.00039*e/width for e in w],4,.8,ref)
    # Long locks separated into broad S-curves with counterflowing tips.
    for i in range(17):
        a=pi*i/16
        c,s=cos(a),sin(a)
        wave=sin(4.3*i)
        strand([(-.016,.008,1.717),(.058*c,.036+.058*s,1.701),(.086*c,.04+.076*s,1.672),
            (.092*c,.043+.093*s,1.602),(.092*c+.016,.052+.103*s,1.467),
            (.108*c-.021+.009*wave,.087+.101*s,1.293),(.126*c+.026+.023*wave,.15+.07*s,1.14),
            (.131*c+.045*wave,.204+.063*s,1.006+.065*wave),
            (.092*c-.057,.225+.1*s,.892+.093*wave)],.035,
            ['lavender','hair','silver','hair'][i%4],(c,s,0))
    for i in range(15):
        j=i/14
        strand([(-.015,.013,1.721),(.021,.118,1.657),(.11*(j-.45),.145,1.532),
                (.17*(j-.52),.158,1.412),(.21*(j-.6),.189,1.297),
                (.26*(j-.33),.228,1.132+.044*sin(i)),(.19*(j-.5),.274,1.03+.049*cos(i)),
                (.15*(j-.9),.299,.99+.053*cos(i))],.019+.004*sin(i),
                ['hair','lavender','snow'][i%3],(0,1,0))
    # Distinct sweeping side part, moving from the temple across the brow.
    for s in [-1,1]:
        for j in range(7):
            t=j/6
            strand([(-.023,.001,1.717),(-.018+s*(.041+.021*t),-.063+.061*t,1.704+.006*sin(pi*t)),
               (s*(.07+.017*t),-.08+.064*t,1.663),
               (s*(.091+.016*t),-.047+.09*t,1.616),
               (s*(.093+.009*t),.028+.06*t,1.606),
               (s*(.086+.014*t),.102,1.529-.072*t)],.025,
               ['snow','hair','lavender'][j%3])
        for j in range(4):
            t=j/3
            strand([(-.022,-.009,1.721),(-.026+s*.04,-.072,1.676),
                    (s*(.068+.017*t),-.079,1.62),
                    (s*(.075+.007*t),-.067,1.565),
                    (s*(.08+.006*t),-.068-.016*t,1.486),
                    (s*(.056+.048*t),-.09,1.458-.048*t)],.009 if j<2 else .004,'hair')
    # Long asymmetrical fringe, with tapered flyaways and a visible off-center part.
    for side in [-1,1]:
        for i in range(6):
            t=i/5
            a=.88 if side>0 else .62
            strand([(-.026,-.006,1.714),(-.025+side*.02*t,-.056,1.703+.013*t),
                    (-.023+side*(.017+.038*t),-.097+.013*t,1.65+.023*t),
                    (-.024+side*(.043+.049*t)*a,-.112+.019*t,1.607+.028*t),
                    (-.02+side*(.063+.053*t)*a,-.099+.022*t,1.595+.046*t),
                    (-.012+side*(.088+.038*t)*a,-.074+.047*t,1.584+.051*t)],
                   .0038 if i==0 else .009+.002*t,['lavender','hair','snow'][i%3])
        for j in range(3):
            t=j/2
            strand([(-.02,-.009,1.718),(.059*side,-.069,1.702+.015*sin(j)),
                    (side*(.097+.016*t),-.053,1.639+.024*cos(j)),
                    (side*(.102+.005*t),-.051,1.59+.037*sin(j)),
                    (side*(.096+.005*t),-.069,1.544+.039*sin(j)),
                    (side*(.069+.01*sin(j)),-.089,1.46+.087*t)],
                    .00032+(j%3)*.00021,'snow' if j%2 else 'silver',fine=True)
        for j in range(10):
            strand([(-.024,-.013,1.719),(.038*side,-.063,1.711+.012*sin(j)),
                    (.081*side,-.078,1.672+.023*cos(j)),
                    (.115*side,-.044,1.631+.017*cos(j)),
                    (.129*side,-.012,1.558+.035*sin(j))],.002+.001*(j%4),
                    'silver' if j%2 else 'hair')
    # Soft layering over the part and loose tapered wisps across the temple.
    for j in range(16):
        t=j/15
        strand([(-.025,-.013,1.716),(-.016+.024*t,-.074,1.68+.013*t),
                (.016+.025*t,-.108+.012*t,1.635+.027*t),
                (.069+.02*t,-.095+.01*t,1.61+.029*t),
                (.111+.013*t,-.056,1.6+.038*t+.008*sin(j))],.0067 if j%3 else .002,
                ['hair','lavender','snow','hair'][j%4])
    for j in range(3):
        t=j/2
        strand([(-.028+t*.006,-.023,1.714),(-.031+t*.009,-.086,1.665),
                (-.026+.006*t,-.108,1.627+.014*t),
                (-.009+.011*t,-.116,1.595+.023*t),
                (.014+.021*t,-.112,1.576+.014*t+.003*cos(4*j))],
                .0035 if j<3 else .00075,'hair' if j%2 else 'silver',fine=True)
    # A loose front layer joins the brow fringe to the long temple strands.
    for j in range(6):
        t=j/5
        strand([(-.029,-.021,1.723),(-.067-.009*t,-.088,1.682),
            (-.069-.018*t,-.095,1.611+.02*t),(-.095-.007*t,-.067,1.574+.024*t),
            (-.092-.019*t,-.057,1.533+.045*t)],.005+.004*t,'hair')
    # Over-under plait rests across the chest, tapering from nape to clasp.
    for i in range(3):
        pts=[]; rs=[]
        for j in range(109):
            t=j/108
            a=3.65*t*tau+i*tau/3
            pts.append((.091+.036*sin(3.8*t)+(.016-.006*t)*cos(a),
                        .046-.181*min(1,t*2.42)+.012*sin(2*a+.5)-.015*sin(pi*t),
                        1.595-.434*t))
            rs.append(.016*(1-.40*t))
        sweep(['hair','silver','lavender'][i],pts,rs,9)
    ball('gold',(.067,-.135,1.156),(.019,.016,.014))
    strand([(.067,-.135,1.15),(.064,-.138,1.117),(.092,-.16,1.07)],.019,'hair')
    # Single swallow brooch with swept wings, gilded edges and inset enamel.
    p=V((.093,-.099,1.63))
    for side in (-1,1):
        for i in range(4):
            line=curve([p,p+V((.015*side,-.002,.009)),
                  p+V(((.035-i*.004)*side,.006,.018+i*.005)),
                  p+V(((.051-i*.006)*side,.011,.022+.009*i))])
            radii=[.0048*(1-(j/(len(line)-1))**2)+.0001 for j in range(len(line))]
            sweep('gold',line,radii,7,.68)
            sweep('tea',[q+V((0,-.0026,0)) for q in line],[r*.48 for r in radii],5,.6)
    sweep('gold',[p+V((-.008,-.005,.006)),p,p+V((.032,0,-.026))],[.003,.007,.0002])
    sweep('gold',[p,p+V((.01,0,-.032))],.0017)
    for m,dy,r in [('gold',0,.009),('jade',-.002,.0075)]:
        sweep(m,[p+V((.01,dy,-.052)),p+V((.01,dy,-.042)),p+V((.01,dy,-.024))],[.001,r,.001],12)
    ball('ice',p+V((.008,-.01,-.041)),(.0017,.001,.003))
