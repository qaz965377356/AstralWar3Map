"""Cen Ji, articulated first-pass maquette. Mesh surfaces built in bind space."""
import bpy, sys
from pathlib import Path
from math import *
from mathutils import Vector as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mesh import mat, bind, ball, loft, arc, sweep, grid, geo, build
root=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
for key,color in dict(skin='e7b5a7',rose='df756d', lip='ac3844',ink='28172a',white='fff8ef',
        jade='177f87',mint='71f7ec',pearl='fff6e7',hair='f1efff',silver='bfc0d6',
        shade='8885a5',tea='4c3044',wine='740c26',red='a10f29',silk='e4333a',
        tights='51404a',coal='201927',leather='3d2328',blade='96d5f4').items():
    mat(key,color,rough=.35 if key in ['hair','leather','coal'] else .60)
mat('gold','f4bb60',.65,.28)
mat('rim','ffe29c',.42,.3)
mat('ice','cffcff',.18,.27,.55)
both=(-1,1)

from sculpt import sculpt, coiffure, texture

from tailoring import jacket, skirt, sleeve, sword, proportions

def limbs():
    for s,side in [(-1,"R"),(1,"L")]:
        x=.088*s
        bind("Thigh"+side)
        loft('tights',[(.473,.048,.052,x),(.54,.054,.054,x),(.7,.073,.077,x),
             (.84,.086,.087,x),(.955,.081,.092,.076*s)])
        bind("Shin"+side)
        ball('tights',(x,0,.491),(.048,.05,.046))
        loft('leather',[(.067,.05,.06,x),(.154,.042,.045,x),(.232,.044,.054,x),
             (.34,.063,.065,x,.012),(.43,.054,.056,x),(.47,.057,.056,x)])
        # Pointed, scalloped boots with a dark central panel and a rolled gold rim.
        cuff=[]
        for k in range(7):
            row=[]
            for i in range(49):
                a=tau*i/48
                z=.428+k/6*(.047+.033*abs(sin(a))-.012*cos(a))
                row.append((x+.059*sin(a),-.060*cos(a),z))
            cuff.append(row)
        grid('coal',cuff,False)
        sweep('gold',cuff[-1],.0026,6)
        for z,w,d in [(.162,.045,.048),(.145,.044,.046)]:
            arc('gold',(x,0,z),w,d,.003)
        for sign in both:
            sweep('gold',[(x+sign*.044,-.041,.483),(x,-.063,.423),(x+sign*.044,-.052,.339),(x+sign*.034,-.039,.182)],.003)
        ball('rim',(x,-.063,.423),(.009,.006,.014))
        loft('coal',[(.022,.048,.108,x,-.047),(.055,.049,.112,x,-.047),
            (.088,.045,.074,x,-.023),(.134,.04,.048,x)])
        arc('gold',(x,-.047,.04),.053,.111,.003)
        loft('coal',[(0,.022,.021,x,.029),(.008,.022,.021,x,.029),(.066,.035,.031,x,.024)])
        loft('coal',[(0,.038,.053,x,-.092),(.012,.043,.06,x,-.093),(.036,.05,.07,x,-.081)])
        arc('gold',(x,-.088,.014),.045,.067,.0018)
        for h in [0,.03,.06]:
            sweep('rim',[(x-.036,-.032,.136+h),(x,-.059,.11+h),(x+.036,-.032,.136+h)],.0018,5)
        shoulder=(.148*s,0,1.34)
        elbow=(.232*s,-.035,1.106)
        hand=(.312*s,-.16,.909)
        bind("Arm"+side)
        ball('red' if s==1 else 'pearl',shoulder,(.054,.052,.047))
        sweep('red' if s==1 else 'pearl',[shoulder,elbow],[.059,.04],20)
        if s==1:
            sleeve()
        else:
            sweep('gold',[(s*.224,-.03,1.134),(s*.232,-.035,1.11)],[.049,.046],16)
            sweep('pearl',[shoulder,(s*.176,-.008,1.296),(s*.191,-.013,1.24),(s*.226,-.03,1.129)],[.055,.06,.059,.046],22)
            for t in (.37,.41,.56):
                a=V(shoulder).lerp(V(elbow),t)
                v=V(elbow)-V(shoulder)
                sweep('gold',[a,a+v*.018],.060,24)
        bind("Fore"+side)
        v=V(hand)-V(elbow)
        ball('tea',elbow,(.046,.046,.046))
        sweep('coal',[elbow,hand],[.049,.032],16)
        for t in [.04,.14,.83,.96]:
            sweep('gold',[V(elbow)+t*v,V(elbow)+(t+.025)*v],[.052-.016*t]*2,14)
        for i in range(3):
            t=.19+.2*i
            a=V(elbow)+t*v
            r=.049-.016*t
            sweep('gold',[a+V((s*r,0,0)),a+V((s*r*.8,-r*.69,.013)),a+V((0,-r*.89,.032)),a+V((-s*r*.84,-r*.69,.013))],.0022)
        ball('tea' if s<0 else 'skin',hand,(.031,.036,.042),14)
        for i in range(4):
            ball('leather' if s<0 else 'skin',(s*.313,-.191,.937-i*.016),(.028,.016,.0087))
        ball('leather' if s<0 else 'skin',(s*.286,-.18,.928),(.018,.018,.029))

def parasol():
    # Separate canopy meshes allow an unambiguous guard silhouette and a closed carry pose.
    cx=.312
    bind('Grip')
    sweep('gold',[(cx,-.06,.912),(cx,-.96,.912)],.01,10)
    sweep('tea',[(cx,-.065,.912),(cx,-.201,.912)],.013,10)
    for j in range(7):
        y=-.061-.012*j
        sweep('rim',[(cx,y,.912),(cx,y-.009,.912)],.0165,12)
    bind('Fold')
    sweep('red',[(cx,-.215,.912),(cx,-.28,.912),(cx,-.78,.912)],[.041,.047,.019],24)
    for i in range(16):
        u=V((cos(i*pi/8),0,sin(i*pi/8)))
        sweep('wine',[V((cx,-.216,.912))+u*.042,V((cx,-.28,.912))+u*.048,
            V((cx,-.785,.912))+u*.019],[.0028,.0027,.0014],5)
    sweep('gold',[(cx,-.772,.912),(cx,-.796,.912)],[.021,.014],12)
    bind('Open')
    def disk(r,a):
        return V((cx+r*cos(a),-.802+.39*r**1.5,.912+r*sin(a)))
    rings=[]
    for r in [.006,.19,.39,.514,.535]:
        rings.append([disk(r,i*tau/48) for i in range(49)])
    grid('red',rings,False,True)
    for i in range(24):
        sweep('gold',[q[2*i]+V((0,-.002,0)) for q in rings],.0031,5)
    for row in rings[-2:]: sweep('rim',row,.003,5)
    ball('gold',(cx,-.823,.912),(.036,.043,.036))
    # A white egret, relief on the curved lacquered shell.
    def bird(points,width):
        sweep('pearl',[disk(hypot(x,z),atan2(z,x))+V((0,-.01,0)) for x,z in points],width,7,.42)
    bird([(-.33,-.16),(-.24,-.112),(-.153,-.06),(-.136,.012),(-.169,.088),(-.139,.15),(-.101,.156),(-.034,.142)],
        [.001,.041,.029,.013,.013,.018,.016,.001])
    for i in range(6):
        bird([(-.21,-.093),(-.25,.012),(-.37+i*.029,.143+i*.015)],[.017,.024,.001])
    for i in range(2):
        bird([(-.25,-.123),(-.35,-.195-i*.03),(-.4,-.21-i*.036)],[.005,.003,.001])

sculpt()
coiffure()
jacket()
skirt()
limbs()
sword()
parasol()
arm=bpy.data.armatures.new('CenJi')
rig=bpy.data.objects.new('CenJi',arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
def bone(name,parent,pos):
    b=arm.edit_bones.new(name)
    b.head=proportions(name,pos)
    b.tail=V(b.head)+V((0,0,.08))
    if parent:b.parent=arm.edit_bones[parent]
bone('Root',None,(0,0,0))
bone('Hips','Root',(0,0,.91))
bone('Chest','Hips',(0,0,1.018))
bone('Head','Chest',(0,0,1.454))
for s,side in [(-1,'R'),(1,'L')]:
    bone('Thigh'+side,'Hips',(.088*s,0,.911))
    bone('Shin'+side,'Thigh'+side,(.088*s,0,.50))
    bone('Arm'+side,'Chest',(.148*s,0,1.34))
    bone('Fore'+side,'Arm'+side,(.232*s,-.035,1.106))
bone('Sword','ForeR',(-.312,-.16,.909))
bone('Grip','ForeL',(.312,-.16,.909))
for part in ['Fold','Open']:bone(part,'Grip',(.312,-.802,.912))
bpy.ops.object.mode_set(mode='OBJECT')
body=build('CenJi_Silk',rig)
texture(body)
for v in body.data.vertices:
    v.co=proportions(body.vertex_groups[v.groups[0].group].name,v.co)
body.data.update()
scene=bpy.context.scene
scene.render.fps=30
bpy.context.preferences.filepaths.save_version=0
rig.animation_data_create()
# local X lifts the arms with negative angles, local Y twists about global Z
for name,samples in [('Idle',[(1,0),(31,1),(61,0)]),('Walk',[(1,0),(7,1),(13,0),(19,-1),(25,0)]),
                     ('Guard',[(1,0),(4,1),(21,1),(25,0)]),('Slash',[(1,0),(4,-.3),(8,1),(15,0)])]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame,t in samples:
        guard=t if name=='Guard' else 0
        slash=t if name=='Slash' else 0
        walk=t if name=='Walk' else 0
        idle=t if name=='Idle' else 0
        for b in rig.pose.bones:
            b.rotation_mode='XYZ'
            angles={'Head':(.036+idle*.018,-.06*idle+.05,-.058),'ArmL':(-.82*guard+.31*walk-.12,.1*guard,.13),
                    'ForeL':(-.12*guard,0,0),'Grip':(1.05*guard+1.25*(1-guard),0,-.19*(1-guard)),
                    'ArmR':(-.92*slash-.36*walk-.03*idle-.11,.78*slash,-.025),'Sword':(0,.72*slash,.115),
                    'Chest':(.08*guard,.32*slash-.063,.02*idle),'ThighL':(.42*walk-.13*guard-.066,0,-.018),
                    'ThighR':(-.42*walk+.13*guard+.066,0,.01),'ShinL':(.48*max(0,walk),0,0),
                    'ShinR':(.48*max(0,-walk),0,0)}
            b.rotation_euler=angles.get(b.name,(0,0,0))
            b.keyframe_insert('rotation_euler',frame=frame)
            if b.name in ('Fold','Open'):
                active=(b.name=='Open')==(guard==1)
                b.scale=(1 if active else .0001,)*3
                b.keyframe_insert('scale',frame=frame)
    rig.animation_data.action=None
    track=rig.animation_data.nla_tracks.new()
    track.name=name
    track.strips.new(name,1,act)
    track.mute=True
rig.animation_data.nla_tracks[0].mute=False
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'ArtSource/CenJi.blend'),compress=True)
for track in rig.animation_data.nla_tracks: track.mute=False
def export(glb):
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',
        export_nla_strips=True,export_animations=True,export_force_sampling=True,export_skins=True)

    # Blender 3.4's glTF exporter can discard the constant tint on MixRGB Multiply.
    # Restore the PBR factor without altering any image, mesh or animation bytes.
    import struct, json
    from mesh import palette

    data=glb.read_bytes()
    size=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+size])
    for material in doc['materials']:
        key=material['name']
        if key in ['red','silk','wine','pearl','ash','silver','lavender','hair','snow']:
            material['pbrMetallicRoughness']['baseColorFactor']=list(palette[key].diffuse_color)
    for node in doc['nodes']:
        if node.get('name')=='Open':node['scale']=[.0001]*3
    chunk=json.dumps(doc,separators=(',',':')).encode()
    chunk+=b' '*(-len(chunk)%4)
    blob=struct.pack('<I4s',len(chunk),b'JSON')+chunk+data[20+size:]
    glb.write_bytes(struct.pack('<4sII',b'glTF',2,len(blob)+12)+blob)

export(root/'ArtSource/CenJi.high.glb')
# The working .blend and close-up export stay intact. Reduce geometry in rest pose only.
rig.data.pose_position='REST'
bpy.context.view_layer.objects.active=body
simplify=body.modifiers.new('Crowd view','DECIMATE')
simplify.ratio=.34
bpy.ops.object.modifier_move_up(modifier=simplify.name)
bpy.ops.object.modifier_apply(modifier=simplify.name)
rig.data.pose_position='POSE'
export(root/'Game/Assets/CenJi.glb')
