"""Original court sentries. Blender 3.4 background only; Z up, -Y front.
Each animated pivot is a single mesh. UV0.x stores per-vertex enamel radiance.
Run from anywhere with blender -b --factory-startup --python-exit-code 1 -P forge.py.
"""
from pathlib import Path
from math import pi, tau, sin, cos, sqrt
from mathutils import Vector as V
import bpy
import json

ROOT=Path(__file__).resolve().parents[2]
out=ROOT/'Game'/'Assets'
review=ROOT/'Review'/'Watch'
review.mkdir(parents=True,exist_ok=True)

navy='211b3c'; ink='16152d'; black='090b22'; violet='5b457d'; indigo='373060'
silver='cad4f7'; white='fff6e5'; gold='e69538'; sun='ffde81'; bronze='8f492a'
red='cf1640'; rose='ff4264'; wine='751537'; lilac='bda8fa'; blue='356bce'
ice='5feaf9'; teal='114161'; mint='c9ffff'; ember='fff5a2'
radiance={rose:.66,ice:1.0,mint:1.5,ember:1.65,sun:.16,lilac:.16,white:.1,red:.14}
def color(c):
    return [((a/255+.055)/1.055)**2.4 for a in bytes.fromhex(c)]+[1]
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global material,parts
    parts=[]
    material=bpy.data.materials.new('Glass and chased metal')
    material.use_nodes=True
    nt=material.node_tree; bs=nt.nodes.get('Principled BSDF')
    col=nt.nodes.new('ShaderNodeVertexColor'); col.layer_name='Color'
    nt.links.new(col.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value=.4
    bs.inputs['Metallic'].default_value=.20
    bs.inputs['Specular'].default_value=.29

class Craft:
    def __init__(self,name,pivot=(0,0,0)):
        self.name=name; self.o=V(pivot); self.points=[]; self.faces=[]; self.cols=[]; self.smooth=[]
        parts.append(self)
    def rings(self,loops,colors,smooth=True,close=True):
        m=len(loops[0]); base=len(self.points)
        if isinstance(colors,str): colors=[colors]
        for ring in loops: self.points.extend([V(p)-self.o for p in ring])
        for j in range(len(loops)-1):
            for i in range(m if close else m-1):
                a=base+j*m+i; b=base+j*m+(i+1)%m
                self.faces.append((a,b,b+m,a+m))
                self.cols.append(colors[j%len(colors)])
                self.smooth.append(smooth)
    def lathe(self,center,profile,c,n=16,ratio=1,smooth=False,angle=0):
        orig=V(center)
        rings=[[orig+V((r*cos(i*tau/n+angle),ratio*r*sin(i*tau/n+angle),h)) for i in range(n)]
               for h,r in profile]
        self.rings(rings,c,smooth)
    def oval(self,p,r,c,n=14,h=8,faceted=False):
        x,y,z=r
        self.lathe(p,[(z*sin(t*pi/h-pi/2),x*max(.002,cos(t*pi/h-pi/2))) for t in range(h+1)],
                    c,n,y/x,not faceted)
    def tube(self,path,width,c,n=8,soft=True):
        pts=[V(p) for p in path]
        width=width if isinstance(width,(tuple,list)) else [width]*len(pts)
        axis=None; loops=[]
        for i,p in enumerate(pts):
            d=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            if axis is None: axis=V((0,1,0)) if abs(d.y)<.93 else V((1,0,0))
            right=d.cross(axis).normalized()
            axis=right.cross(d).normalized()
            loops.append([p+width[i]*(axis*cos(tau*k/n)+right*sin(tau*k/n)) for k in range(n)])
        self.rings(loops,c,soft)
    def foil(self,spine,widths,colors,flat=.32,side=(0,1,0),bevel=.8):
        # Curved, ridged blades. Front face, narrow bevels, coloured spine, back.
        pts=[V(p) for p in spine]; rail=V(side); rings=[]
        for i,p in enumerate(pts):
            d=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            w=d.cross(rail).normalized(); b=w.cross(d).normalized()
            rings.append([p+widths[i]*(x*w+y*b*flat) for x,y in
                          [(1,0),(bevel,-.45),(.16,-1),(-.16,-1),(-bevel,-.45),(-1,0),(0,.65)]])
        col=colors if len(colors)==7 and not isinstance(colors,str) else [gold,colors,sun,colors,gold,navy,indigo]
        base=len(self.faces)
        self.rings(rings,[white],False)
        for i in range(base,len(self.faces)): self.cols[i]=col[(i-base)%7]
    def hoop(self,p,r,thick,c,tilt=0,spin=0,steps=48):
        p=V(p)
        def pt(a):
            x=r*cos(a); z=r*sin(a)
            return p+V((cos(spin)*x-sin(spin)*sin(tilt)*z,sin(spin)*x+cos(spin)*sin(tilt)*z,cos(tilt)*z))
        self.tube([pt(tau*j/steps) for j in range(steps+1)],thick,c,7)
    def finish(self):
        m=bpy.data.meshes.new(self.name+' enamel')
        # Split each colour boundary explicitly. The 3.4 glTF exporter reads
        # the active attribute as point data even on a legacy loop layer.
        ids={}; faces=[]
        for face,hue in zip(self.faces,self.cols):
            faces.append(tuple(ids.setdefault((k,hue),len(ids)) for k in face))
        m.from_pydata([self.points[k] for k,hue in ids],[],faces);m.update()
        assert not m.validate() and min((p.area for p in m.polygons))>=0
        obj=bpy.data.objects.new(self.name,m);obj.location=self.o
        bpy.context.collection.objects.link(obj); m.materials.append(material)
        m.uv_layers.new(name='Enamel')
        v=m.color_attributes.new(name='Color',type='FLOAT_COLOR',domain='POINT')
        for (k,hue),i in ids.items(): v.data[i].color=color(hue)
        u=m.uv_layers['Enamel']
        for f,c,s in zip(m.polygons,self.cols,self.smooth):
            f.use_smooth=s
            for k in f.loop_indices:
                u.data[k].uv=(radiance.get(c,0)*.54,.55)
def floret(m,p,r,c):
    x,y,z=p
    m.oval((x,y+.04,z),(r*1.09,r*.47,r*1.20),gold,12,6,True)
    m.oval(p,(r*.82,r*.53,r*.98),c,10,6,True)
    m.oval((x-r*.24,y-r*.45,z+r*.32),(r*.17,r*.09,r*.22),white,8,5)
def drop(m,pos,length,c):
    x,y,z=pos
    m.tube([(x,y,z),(x,y,z-.105*length)],[.019,.014],gold)
    m.lathe((x,y,z),[(-length,.002),(-.52*length,.086*length+.02),(-.14*length,.014),
                      (-.112*length,.036),(-.07*length,.036),(-.03*length,.006)],
            [c,c,bronze,sun,bronze],7)
def wing():
    m=Craft('Heart')
    m.oval((0,0,.98),(.245,.32,.265),navy,18,11)
    m.oval((0,-.12,1.14),(.19,.21,.16),wine,18,10)
    m.lathe((0,-.17,1.07),[(-.25,.012),(-.115,.175),(.02,.231),(.05,.226),(.18,.167),(.22,.01)],
            [ink,indigo,gold,red,rose],14,.95)
    m.foil([(0,-.29,1.19),(0,-.407,1.084),(0,-.493,.94),(0,-.476,.86)],[.02,.108,.05,.002],sun,.62)
    floret(m,(0,-.311,.905),.094,rose)
    for s in (-1,1):
        m.foil([(s*.032,-.388,1.114),(s*.12,-.36,1.143),(s*.225,-.238,1.183),(s*.375,-.13,1.29)],
               [.012,.068,.07,.002],[gold,ink,red,ink,sun,navy,violet],.62)
        m.oval((s*.116,-.371,1.065),(.056,.038,.046),ember)
        m.oval((s*.12,-.407,1.065),(.009,.007,.029),red,8,6)
        m.foil([(s*.028,-.26,1.22),(s*.095,-.133,1.33),(s*.21,.125,1.43)],
               [.02,.077,.001],red)
        w=Craft('Plume'+('L' if s<0 else 'R'),(s*.158,.022,1.058))
        w.tube([(s*.12,0,1.05),(s*.442,-.068,1.195),(s*.74,-.022,1.23),(s*.966,.086,1.42)],
               [.085,.092,.053,.002],[indigo,red,sun],10)
        for j in range(6):
            x=.63-j*.072
            w.foil([(s*x,-.026,1.202-j*.02),
                    (s*(x+.12),.012+j*.013,1.222-j*.072),
                    (s*(.955-j*.117),.139+j*.025,1.293-j*.13),
                    (s*(1.257-j*.144),.31+j*.055,1.552-j*.202)],
                   [.036,.107,.078,.001],[sun,wine,rose,red,gold,navy,wine] if j%2==0
                   else [gold,navy,violet,indigo,red,wine,indigo],.52)
        for j in range(4):
            w.foil([(s*(.213+j*.101),-.083,1.13+j*.028),(s*(.35+j*.12),-.097,1.087+j*.036),
                   (s*(.49+j*.13),-.077,.96+j*.072)],[.012,.085,.001],gold if j==0 else red)
        floret(w,(s*.285,-.157,1.105),.058,rose)
    tail=Craft('Tail',(0,.15,.91))
    for i in range(-2,3):
        t=abs(i)
        tail.foil([(0,.071,.888),(.08*i,.32,.837),(.152*i,.511,.773+t*.06),
                   (.223*i,.86-.104*t,.322+.128*t)],[.04,.101,.082,.001],
                   [sun,wine,rose,red,gold,red,wine] if i%2==0 else indigo,.32,(0,0,1))
    drop(m,(0,-.09,.79),.326,rose)

def bell():
    m=Craft('Heart')
    m.oval((0,0,1.09),(.316,.316,.411),blue,24,12,True)
    m.oval((0,-.014,1.09),(.319,.319,.354),ice,18,10,True)
    for s in (-1,1):
        m.lathe((0,0,1.09),sorted([(s*h,r) for h,r in [(.175,.30),(.24,.337),(.258,.34),(.289,.295),
                 (.318,.277),(.33,.282),(.42,.113),(.445,.102),(.45,.01)]]),
                [teal,gold,sun,teal,gold,indigo,bronze,gold][::s],12,1,False,pi/12)
    for i in range(8):
        a=i*pi/4
        def pt(r,z):return (cos(a)*r,sin(a)*r,z+1.09)
        m.tube([pt(.25,-.315),pt(.322,-.18),pt(.342,0),pt(.322,.18),pt(.25,.315)],
            [.021,.025,.012,.025,.021],gold,7)
        m.foil([pt(.105,.409),pt(.283,.327),pt(.42,.323),pt(.51,.427)],
               [.025,.113,.071,.001],teal,.44,(0,0,1))
        if i%2: drop(m,pt(.39,.32),.345,ice)
    floret(m,(0,-.34,1.09),.157,navy)
    floret(m,(0,-.418,1.09),.086,mint)
    m.oval((0,-.456,1.09),(.012,.013,.071),blue,8,5)
    m.hoop((0,0,1.684),.133,.021,sun)
    m.oval((0,0,1.683),(.054,.055,.076),ice)
    g=Craft('Halo',(0,0,1.09))
    g.hoop((0,0,1.09),.572,.026,gold,.35)
    g.hoop((0,0,1.09),.604,.008,sun,.35)
    for i in range(12):
        a=i*pi/6
        p=(cos(a)*.585,sin(a)*.20,1.09+sin(a)*.55)
        g.oval(p,(.042,.04,.095 if i%3==0 else .047),mint if i%3==0 else gold,7,4,True)
    t=Craft('Tail',(0,0,.67))
    m.oval((0,0,.647),(.11,.11,.095),gold)
    for i in range(5):
        x=cos(i*tau/5)*.058; y=sin(i*tau/5)*.058
        t.foil([(x,y,.66),(x,y,.508),(x*1.7,y*1.3+.045,.29),(x*2.6,y*2.1+.14,.103+.056*(i%2))],
                [.018,.052,.05,.001],[gold,blue,ice,blue,gold,teal,indigo],.68)
    for s in (-1,1):
        w=Craft('Plume'+('L' if s<0 else 'R'),(s*.29,0,1.19))
        for i in range(3):
            w.foil([(s*.26,.04,1.18),(s*.491,.13,1.09-i*.079),
                    (s*(.76-i*.10),.20,1.18-i*.176),(s*(.938-i*.15),.28,1.50-i*.33)],
                    [.026,.104,.067,.002],[sun,teal,mint,blue,gold,indigo,blue],.57)

def marshal():
    m=Craft('Heart')
    m.lathe((0,0,1.22),[(-.48,.23),(-.39,.34),(-.269,.282),(-.158,.331),(.063,.502),(.21,.434),
            (.24,.355),(.25,.22),(.3,.163),(.37,.04)],
            [navy,gold,ink,indigo,navy,sun,red,wine,navy],12,.77,False,pi/12)
    m.oval((0,.103,1.60),(.326,.29,.355),wine)
    m.lathe((0,-.053,1.676),[(-.303,.064),(-.184,.241),(-.097,.302),(.013,.299),(.094,.343),
            (.226,.252),(.287,.119),(.32,.004)],[ink,navy,black,gold,indigo,navy,gold],16,1)
    m.oval((0,-.348,1.651),(.216,.048,.064),black,16,7)
    m.oval((0,-.379,1.65),(.169,.025,.025),rose)
    m.oval((0,-.406,1.65),(.081,.01,.014),ember)
    m.foil([(0,-.22,1.899),(0,-.385,1.722),(0,-.38,1.54),(0,-.305,1.35)],
            [.02,.063,.053,.001],indigo,.49)
    for s in (-1,1):
        m.foil([(s*.224,-.16,1.63),(s*.145,-.28,1.568),(s*.074,-.301,1.38)],
                   [.066,.118,.001],navy,.45)
        m.foil([(s*.02,-.379,1.702),(s*.216,-.338,1.778),(s*.474,-.154,1.942),(s*.618,-.03,2.337)],
             [.036,.129,.091,.001],[sun,gold,wine,sun,gold,bronze,gold],.72)
        m.foil([(s*.079,-.208,1.883),(s*.181,.048,2.109),(s*.236,.377,2.158),(s*.135,.642,1.793)],
               [.017,.122,.112,.001],red,.62)
        for i in range(3):
            m.foil([(s*.435,-.153,1.44-i*.141),(s*.244,-.35,1.333-i*.125),(s*.02,-.36,1.232-i*.13)],
              [.022,.114-i*.011,.014],[gold,violet,indigo,navy,sun,indigo,navy],.32)
        m.oval((s*.508,0,1.31),(.23,.259,.27),indigo)
        for i in range(3):
            m.foil([(s*.305,-.097,1.402-i*.063),(s*(.578-i*.019),-.082,1.547-i*.14),
                    (s*(.875-i*.062),-.057,1.649-i*.209)],
                   [.124,.149,.005],[sun,wine,red,navy,gold,indigo,wine],1.22)
        floret(m,(s*.54,-.268,1.393),.089,rose)
        m.tube([(s*.479,0,1.311),(s*.574,0,1.032),(s*.619,-.28,.978)],[.13,.114,.149],navy,10)
        m.oval((s*.619,-.298,.978),(.143,.128,.142),indigo,10,6,True)
        m.hoop((s*.605,-.181,1.01),.142,.028,gold)
        t=Craft('Plume'+('L' if s<0 else 'R'),(s*.291,.118,1.375))
        for j in range(4):
            x=.096+j*.093
            t.foil([(s*x,.142,1.495),(s*(x+.117),.365,1.02),(s*(x+.155+.039*j),.46,.561),
                    (s*(x+.13+j*.119),.596,.145+.115*j)],
                  [.067,.162,.136,.001],[gold,wine,rose,red,gold,red,wine] if j%2 else wine,.62,(0,1,0))
    floret(m,(0,-.401,1.284),.129,rose)
    m.lathe((0,0,.771),[(-.082,.302),(-.019,.325),(.011,.337),(.075,.285)], [bronze,sun,gold],12,.82)
    for j in range(10):
        a=tau*j/10
        def pt(r,h):return (r*sin(a),-.79*r*cos(a),h)
        m.foil([pt(.241,.888),pt(.353,.68),pt(.44,.405),pt(.434,.198+.09*(j%2))],
             [.094,.119,.139,.001],[sun,indigo,violet,navy,gold,navy,wine],.48,(sin(a),-cos(a),0))
    drop(m,(0,-.343,.696),.576,rose)
    sword=Craft('Sword',(.631,-.352,.996))
    x=.666; y=-.493
    sword.tube([(x,y,.526),(x,y,1.26)],.043,ink)
    for i in range(10):
        sword.hoop((x,y,.56+.062*i),.045,.012,gold,pi/2,0,12)
    sword.oval((x,y,.544),(.088,.088,.083),gold)
    sword.oval((x,y,.475),(.053,.053,.074),rose)
    sword.foil([(x,y,1.119),(x+.093,y,1.467),(x+.23,y,2.326),(x+.221,y,2.805)],
              [.064,.174,.125,.001],[white,silver,rose,violet,sun,indigo,wine],.58)
    for s in (-1,1):
        sword.foil([(x,y,1.163),(x+s*.237,y,1.225),(x+s*.389,y,1.511)],[.079,.101,.001],navy,.62)
    floret(sword,(x,y-.062,1.18),.091,rose)
    guard=Craft('Shield',(-.62,-.386,1.04))
    guard.oval((-.658,-.41,.997),(.373,.182,.48),navy,12,6,True)
    guard.foil([(-.638,-.427,1.534),(-.655,-.509,1.217),(-.664,-.533,.914),(-.709,-.395,.271)],
               [.03,.406,.317,.002],[sun,indigo,red,wine,sun,navy,indigo],.38)
    for s in (-1,1):
        guard.foil([(-.675,-.666,.875),(-.675+.152*s,-.643,1.101),(-.675+.319*s,-.556,1.352)],
                   [.018,.07,.002],gold,.41)
    floret(guard,(-.668,-.689,.951),.111,rose)

def export():
    stats={}
    for name,make in [('Wing',wing),('Bell',bell),('Marshal',marshal)]:
        reset()
        make()
        for part in parts:part.finish()
        bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),export_format='GLB',export_colors=True,
             export_animations=False,export_cameras=False,export_lights=False,export_yup=True)
        names=sorted(p.name for p in parts)
        reset()
        bpy.ops.import_scene.gltf(filepath=str(out/(name+'.glb')))
        assert sorted(o.name for o in bpy.context.scene.objects if o.type=='MESH')==names
        tris=0
        for o in bpy.context.scene.objects:
            if o.type!='MESH':continue
            assert len(o.data.uv_layers)==1 and len(o.data.color_attributes)>0
            assert all(0<=v.uv[0]<=1 and abs(v.uv[1]-.55)<.0001 for v in o.data.uv_layers[0].data)
            assert len({tuple(round(k,3) for k in c.color) for c in o.data.color_attributes[0].data})>=2
            assert max(abs(v) for p in o.data.vertices for v in p.co)<4
            tris+=len(o.data.polygons)
        stats[name]=dict(draws=len(names),triangles=tris,parts=names)
        print('WATCH READBACK',name,stats[name])
    (review/'readback.json').write_text(json.dumps(stats,indent=2))
def render():
    reset()
    sc=bpy.context.scene
    sc.render.engine='CYCLES'; sc.cycles.samples=5; sc.cycles.use_denoising=True
    sc.render.resolution_x=1440;sc.render.resolution_y=836;sc.render.resolution_percentage=100
    sc.view_settings.view_transform='Standard'
    sc.world=bpy.data.worlds.new('Ink')
    sc.world.use_nodes=True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.025,.021,.064,1)
    def light(p,energy,c,size=5):
        bpy.ops.object.light_add(type='AREA',location=p)
        l=bpy.context.object;l.data.energy=energy;l.data.color=c;l.data.size=size
        l.rotation_euler=(V((0,0,1.3))-V(p)).to_track_quat('-Z','Y').to_euler()
    light((-3,-5,5),455,(1,.87,.75))
    light((4,-2,2),265,(.6,.72,1))
    light((1,2,4),525,(1,.42,.39))
    for row in range(2):
        for i,name in enumerate(('Wing','Bell','Marshal')):
            prev=set(sc.objects)
            bpy.ops.import_scene.gltf(filepath=str(out/(name+'.glb')))
            new=set(sc.objects)-prev
            bpy.ops.object.empty_add();root=bpy.context.object
            for ob in new:
                if not ob.parent: ob.parent=root
            root.location=((i-1)*2.965,0,2.41*(1-row)-1.10)
            root.rotation_euler=(.55*row,0,.21 if not row else 2.69)
            root.scale=(.88,.88,.88) if name=='Marshal' else (1.13,)*3
    bpy.ops.object.camera_add(location=(0,-12,2.66))
    cam=sc.camera=bpy.context.object;cam.data.type='ORTHO'; cam.data.ortho_scale=9.29
    cam.rotation_euler=(V((0,0,1.285))-cam.location).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=str(review/'Sentries.png')
    bpy.ops.render.render(write_still=True)
export()
render()
