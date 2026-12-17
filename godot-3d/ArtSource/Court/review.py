"""Reimport the actual battle files; bake icons and check 30 Hz motion samples."""
import bpy, sys, json
import numpy as np
from pathlib import Path
from mathutils import Vector as V
from math import radians

base=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(base/'ArtSource/Motion'),str(base/'ArtSource/Court')]
from choreography import FPS, P, VELOCITY, WALK_FLAT, WALK_OFF, rot
from movement import R, SOLE
out=base/'Review/Court'
out.mkdir(parents=True,exist_ok=True)
assets=base/'Game/Assets'

def support(name,rig,clip,i,n,contacts):
    """Remove designed travel from the exported foot, switching to the toe at heel lift."""
    red=name=='Redwing'
    drift=0
    for side,offset in [('L',0),('R',n//2)]:
        tick=(i+offset)%n
        phase=tick/n
        key='Foot'+side
        bone=rig.pose.bones[key]
        world=rig.matrix_world@bone.matrix@bone.bone.matrix_local.inverted()
        ankle=(R if red else P)[key]
        if clip=='Run':
            if phase>.29*.68:continue
            markers=[('ankle',ankle)]
        else:
            if phase>WALK_OFF:continue
            heel,toe=(.043,-.152) if side=='L' else (.042,-.151)
            if red:heel,toe=SOLE[side]
            undo=(20.6 if side=='L' else -3.44) if red else (6 if side=='L' else -13)
            markers=[(y,ankle+rot(z=undo)@V((0,y,-ankle.z))) for y,active in
                     [(heel,phase<=WALK_FLAT[1]),(toe,phase>=WALK_FLAT[0])] if active]
        for key,p in markers:
            point=world@p
            point.y-=VELOCITY[clip]*tick/FPS
            origin=contacts.setdefault((side,key),point)
            drift=max(drift,(origin-point).length)
    return drift

def check(name):
    bpy.ops.wm.open_mainfile(filepath=str(base/'ArtSource/Motion/CenJi.Motion.blend'))
    scene=bpy.context.scene
    for o in list(scene.objects):
        if o.type in ('MESH','ARMATURE'):bpy.data.objects.remove(o,do_unlink=True)
    for a in list(bpy.data.actions):bpy.data.actions.remove(a)
    scene.render.fps=30
    bpy.ops.import_scene.gltf(filepath=str(assets/(name+'Battle.glb')))
    rig=next(o for o in scene.objects if o.type=='ARMATURE')
    body=next(o for o in scene.objects if o.type=='MESH')
    for track in rig.animation_data.nla_tracks:track.mute=True
    clips={}
    for a in bpy.data.actions:
        clip=next(k for k in ['Idle','Walk','Run','Dodge','Guard','Slash'] if k in a.name)
        clips[clip]=a
    assert len(clips)==6
    def sample(clip,i):
        rig.animation_data.action=clips[clip]
        scene.frame_set(int(clips[clip].frame_range[0])+i)
    report={}
    coords=np.empty((len(body.data.vertices),3),dtype=np.float32)
    for k,action in clips.items():
        n=round(action.frame_range[1]-action.frame_range[0])
        lowest=1
        drift=0
        contacts={}
        for i in range(n+1):
            sample(k,i)
            if k in VELOCITY:drift=max(drift,support(name,rig,k,i,n,contacts))
            mesh=body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            mesh.vertices.foreach_get('co',coords.ravel())
            assert np.isfinite(coords).all()
            lowest=min(lowest,float(coords[:,2].min()))
            if i==0:first=coords.copy()
        delta=float(abs(first-coords).max())
        assert delta<.0001,(k,delta)
        report[k]={'intervals':n,'min_z':round(lowest,5),'seam_max':round(delta,7)}
        if k in VELOCITY:
            report[k]['support_mm']=round(drift*1000,5)
            assert len(contacts)==(2 if k=='Run' else 4)
            assert drift<.001,(name,k,drift)
        assert lowest>-.004,(k,lowest)
    print('REVIEW',name,report,flush=True)
    (out/(name+'.json')).write_text(json.dumps(report,indent=2)+'\n')
    if "--check" in sys.argv:return
    cam=scene.camera
    def shot(path,w,h,scale,z,samples):
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        scene.render.resolution_percentage=100
        cam.data.type='ORTHO'
        cam.data.ortho_scale=scale
        cam.location=(0,-6,z+.1)
        cam.rotation_euler=(V((0,0,z))-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.cycles.samples=samples
        scene.cycles.max_bounces=3
        scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
    sample('Idle',0)
    scene.render.film_transparent=True
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGBA'
    shot(assets/(name+'Icon.png'),288,288,.425,1.707,12)
    scene.render.film_transparent=False
    for j,(clip,i,yaw) in enumerate([('Idle',0,0),('Idle',0,168),('Run',4,56),('Slash',4,-28),('Guard',6,20)]):
        sample(clip,i)
        mesh=bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        o=bpy.data.objects.new(clip+' sample',mesh)
        scene.collection.objects.link(o)
        o.location.x=(j-2)*1.46
        o.rotation_euler.z=radians(yaw)
    body.hide_render=True
    shot(out/(name+'.png'),1840,552,7.5,.967,6)

args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for name in [a for a in args if a!='--check'] or ['CenJi','Redwing']:check(name)
