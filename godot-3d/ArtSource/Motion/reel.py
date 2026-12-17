"""A silent studio reel. Ground translates under the imported in-place motion."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
from choreography import DURATION, VELOCITY, FPS, ease
from math import sin,cos,pi
draft='draft' in sys.argv
cam=scene.camera
scene.render.resolution_percentage=100
scene.render.resolution_x=960;scene.render.resolution_y=640
scene.cycles.samples=4
scene.cycles.max_bounces=2
scene.cycles.use_denoising=True
scene.render.use_persistent_data=True
scene.render.fps=FPS
scene.render.image_settings.file_format='PNG'
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.27,.22,.30,1)
bpy.data.objects['Studio floor'].active_material.diffuse_color=(.41,.35,.37,1)
def material(name,tint,lit=False):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*tint,1)
    if lit:
        mat.use_nodes=True
        tree=mat.node_tree
        e=tree.nodes.new('ShaderNodeEmission')
        e.inputs[0].default_value=(*tint,1)
        e.inputs[1].default_value=2.6
        tree.links.new(e.outputs[0],tree.nodes['Material Output'].inputs[0])
    return mat
# Twin brass rails and inlaid lozenges make the planted phase legible.
verts=[];faces=[]
def shape(points):
    j=len(verts)
    verts.extend((x,y,-.0007) for x,y in points)
    faces.append(tuple(range(j,len(verts))))
for s in [-1,1]:
    for x in [.915,.935]:
        x*=s
        shape([(x,-17),(x+.006,-17),(x+.006,4),(x,4)])
    for i in range(-16,4):
        x=.925*s
        shape([(x-.047,i),(x,i-.114),(x+.047,i),(x,i+.114)])
        for j in range(1,5):
            y=i+j/5
            shape([(x-.023,y-.004),(x+.023,y-.004),(x+.023,y+.004),(x-.023,y+.004)])
        x=.516*s
        shape([(x-.085,i),(x,i-.012),(x+.085,i),(x,i+.012)])
mesh=bpy.data.meshes.new('Footwork marks')
mesh.from_pydata(verts,[],faces)
ground=bpy.data.objects.new('Footwork marks',mesh)
scene.collection.objects.link(ground)
mesh.materials.append(material('Inlay',(.81,.573,.307)))
# Titles are camera-space 3D text, outside the character's silhouette.
ivory=material('Lettering',(1,.927,.834),True)
amber=material('Ochre',(1,.62,.28),True)
def font(paths):
    return next((bpy.data.fonts.load(p) for p in paths if Path(p).is_file()),None)
cn=font(['/System/Library/Fonts/STHeiti Light.ttc','C:/Windows/Fonts/msyh.ttc'])
def caption(value,pos,size,mat,face=None):
    cu=bpy.data.curves.new(value,'FONT')
    if face:cu.font=face
    cu.body=value;cu.size=size;cu.offset=.00075
    text=bpy.data.objects.new(value,cu)
    scene.collection.objects.link(text);text.parent=cam
    text.location=(*pos,-1)
    cu.materials.append(mat)
    text.visible_shadow=False;text.visible_diffuse=False;text.visible_glossy=False
    return text
rig.animation_data.action=None
for tr in rig.animation_data.nla_tracks:tr.mute=True
track=rig.animation_data.nla_tracks.new()
# First frame, number of frames, clip, repetition, playback stretch, view angle, camera span.
shots=[(1,96,'Idle',1,1,(-13,13),3.35),(97,78,'Walk',3,1,(55,-56),3.56),
       (175,72,'Run',4,1,(-38,-67),3.71),(247,36,'Dodge',1,1,(0,0),3.97),
       (283,54,'Dodge',1,2,(-32,-32),3.88)]
titles=['持伞待机','行走','奔跑','侧向闪避','闪避慢放']
objects=[cam,cam.data,ground,rig]
for i,(start,count,name,repeat,stretch,angles,width) in enumerate(shots):
    strip=track.strips.new(name,start,actions[name])
    strip.scale=stretch;strip.repeat=repeat
    strip.extrapolation='HOLD_FORWARD'
    caption1=caption('C E N   J I     /     0'+str(i+1),(-.448*width,.264*width),.018*width,amber)
    caption2=caption(titles[i] if cn else name.upper(),(-.45*width,.212*width),.039*width,ivory,cn)
    for title in [caption1,caption2]:
        for frame,size in [(0,0),(start,1),(start+count,0)]:
            title.scale=(size,)*3
            title.keyframe_insert('scale',frame=frame)
        for fc in title.animation_data.action.fcurves:
            for key in fc.keyframe_points:key.interpolation='CONSTANT'
    for tick in range(count):
        f=start+tick
        u=tick/(count-1)
        a=radians(angles[0]+(angles[1]-angles[0])*ease(u))
        shift=0
        if name=='Dodge':
            shift=3*(ease((tick/stretch-3)/11)-.5)
        # Follow most of the preview displacement so the rapid side-step stays in frame.
        ground.location=(-.63*shift,VELOCITY.get(name,0)*tick/FPS,0)
        rig.location=(.37*shift,0,0)
        ground.keyframe_insert('location',frame=f)
        rig.keyframe_insert('location',frame=f)
        cam.data.ortho_scale=width
        cam.data.keyframe_insert('ortho_scale',frame=f)
        centre=.927 if name=='Idle' else .877
        look((8*sin(a),-8*cos(a),centre+1.35),(0,0,centre))
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_euler',frame=f)
scene.frame_start=1;scene.frame_end=336
if draft:
    for f in [1,112,185,255,300,328]:
        scene.frame_set(f)
        scene.render.filepath=str(out/f'Test{f}.png')
        bpy.ops.render.render(write_still=True)
else:
    scene.render.image_settings.file_format='FFMPEG'
    scene.render.ffmpeg.format='MPEG4'
    scene.render.ffmpeg.codec='H264'
    scene.render.ffmpeg.constant_rate_factor='HIGH'
    scene.render.ffmpeg.ffmpeg_preset='GOOD'
    scene.render.ffmpeg.audio_codec='NONE'
    scene.render.filepath=str(out/'CenJi.mp4')
    scene.render.use_file_extension=True
    bpy.ops.render.render(animation=True)
