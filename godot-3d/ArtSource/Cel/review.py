"""Blender background-only inspection of the delivered GLBs under a single cel key."""
import argparse
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'Studies/CelModel')]
from streams import ROOT, NAMES, filename
from portraits import shaded_material, orbit, CENTERS, CASES
from poses import set_view
from paint import STYLE

BOSS = 'ScarletVesper'
KEY = (-.48,.66,.59)
CENTERS[BOSS] = ((0,-.037,1.914),.515)
SCENES = {
    **{hero:[('Idle',.17), ('Walk',.12), ('Run',.16), ('Guard',.52), ('Slash2',.39)]
       for hero in NAMES if hero!=BOSS},
    BOSS: [('Hover',.5),('Glide',.23),('Lance',.46),('Cast',.56),('Dive',.48)]
}


def lighting(obj, hero, hard=False):
    """Emulate the UV2 paint only. This does not run the game's spatial shaders."""
    face = CASES[hero][1] if hero != BOSS else (
        'PorcelainScarlet' if obj.data.materials.get('PorcelainScarlet') else 'Portrait')
    lights = []
    for m in obj.data.materials:
        key = shaded_material(m,face,hard)
        lights.append(key)
        kind = m.name.lower().split('.')[0]
        if hard or len(obj.data.uv_layers)<2 or (m.name!=face and kind not in STYLE[hero][-1]):
            continue
        nodes,links = m.node_tree.nodes,m.node_tree.links
        uv = nodes.new('ShaderNodeUVMap')
        uv.uv_map = obj.data.uv_layers[1].name
        split = nodes.new('ShaderNodeSeparateXYZ')
        links.new(uv.outputs[0],split.inputs[0])
        # The glTF importer in Blender reverses the vertical texture axis.
        def math_node(op,a,b=0.):
            node = nodes.new('ShaderNodeMath')
            node.operation = op
            for i,x in enumerate((a,b)):
                if isinstance(x,(int,float)):
                    node.inputs[i].default_value = x
                else:
                    links.new(x,node.inputs[i])
            return node.outputs[0]
        mix = nodes.new('ShaderNodeMixRGB')
        em = next(n for n in nodes if n.type=='EMISSION' and n.outputs[0].is_linked)
        links.new(em.inputs[0].links[0].from_socket,mix.inputs[1])
        ramp = nodes.new('ShaderNodeValToRGB')
        a,b = ramp.color_ramp.elements
        ramp.color_ramp.interpolation = 'EASE'
        if m.name==face:
            a.position,b.position = .325,.635
            links.new(split.outputs[0],ramp.inputs[0])
            mix.blend_type = 'MULTIPLY'
            mix.inputs[2].default_value = (.867,.708,.777,1.)
            fac = ramp.outputs[0]
        else:
            a.position,b.position = .042,.079
            dev = math_node('ABSOLUTE',math_node('SUBTRACT',split.outputs[0],.5))
            links.new(dev,ramp.inputs[0])
            strength = math_node('SUBTRACT',1.,split.outputs[1])
            fac = math_node('MULTIPLY',strength,math_node('SUBTRACT',1.,ramp.outputs[0]))
            mix.blend_type = 'ADD'
            mix.inputs[2].default_value = {'Redwing':(.028,.009,.012,1.), 'CenJi':(.16,.144,.17,1.),
                                           'NineTail':(.14,.092,.11,1.), BOSS:(.075,.11,.174,1.)}[hero]
        links.new(fac,mix.inputs[0])
        links.new(mix.outputs[0],em.inputs[0])
    return lights


def load(name, path, layer, resolution, samples):
    assert bpy.app.background
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.render.fps = 30
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.seed = 7301
    sc.cycles.max_bounces = 0
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = sc.render.resolution_y = resolution
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.dither_intensity = 0
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.exposure = -.085
    sc.world = bpy.data.worlds.new('Slate')
    sc.world.color = (.042,.048,.091)
    bpy.ops.import_scene.gltf(filepath=str(path), import_shading='NORMALS')
    rig, = (o for o in sc.objects if o.type=='ARMATURE')
    objects = [o for o in sc.objects if o.type=='MESH']
    obj = objects[0] if name==BOSS else bpy.data.objects[name+layer]
    for ob in objects:
        ob.hide_render = ob != obj
    rig.animation_data_create()
    for track in rig.animation_data.nla_tracks:
        track.mute = True
    rig.data.pose_position = 'REST'
    cam = sc.camera = bpy.data.objects.new('Lens',bpy.data.cameras.new('Studio'))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    bpy.context.view_layer.update()
    return sc, cam, obj, rig


def render(name, args):
    layer = 'Field' if args.field else 'Battle'
    sc,cam,obj,rig = load(name, args.source/filename(name), layer, args.size, args.samples)
    stem = name+('-field' if args.field else '')
    lights = lighting(obj,name,args.hard)
    def shot(tag, key):
        for socket in lights:
            socket.default_value = key
        sc.render.filepath = str(args.out/f'{stem}-{tag}.png')
        bpy.ops.render.render(write_still=True)
    def pose(clip,u):
        rig.data.pose_position = 'POSE'
        a, = (a for a in bpy.data.actions if a.name.split('_')[0]==clip)
        rig.animation_data.action = a
        first,last = a.frame_range
        f = first + u*(last-first)
        sc.frame_set(math.floor(f),subframe=f%1)
        bpy.context.view_layer.update()
    if 'head' in args.shots:
        for tag,yaw,pitch in [('Front',0,0),('Turn',37,3),('Reverse',-42,3),('Profile',85,0)]:
            shot(tag,orbit(cam,*CENTERS[name],yaw,pitch,KEY))
    if 'figure' in args.shots:
        pose(*SCENES[name][0])
        target=(0.,0.,1.39 if name==BOSS else .98)
        span=4.4 if name==BOSS else 2.4
        for tag,yaw in [('Figure',0),('Back',180),('Side',83),('ThreeQuarter',-32)]:
            shot(tag,orbit(cam,target,span,yaw,4,KEY))
    if 'fight' in args.shots:
        key = set_view(sc,cam)
        if name == BOSS:
            cam.location.x *= -1
            cam.location.y *= -1
            cam.rotation_euler = ((Vector((0,0,1.4))-cam.location).to_track_quat('-Z','Y')).to_euler()
            sc.render.use_border = False
            key = cam.rotation_euler.to_quaternion() @ Vector(KEY).normalized()
        for clip,u in SCENES[name]:
            pose(clip,u)
            shot(clip,key)
    print('REIMPORTED',name,layer,len(obj.data.vertices),'vertices',len(obj.data.materials),'slots',flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source',type=Path,default=ROOT/'Game/Assets')
    parser.add_argument('--out',type=Path,default=ROOT/'Review/CelCut')
    parser.add_argument('--size',type=int,default=720)
    parser.add_argument('--samples',type=int,default=6)
    parser.add_argument('--field',action='store_true')
    parser.add_argument('--hard',action='store_true')
    parser.add_argument('--names',choices=NAMES,nargs='+',default=NAMES)
    parser.add_argument('--shots',nargs='+',default=['head','figure','fight'])
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    args.out = args.out.resolve()
    args.source = args.source.resolve()
    args.out.mkdir(exist_ok=True,parents=True)
    for name in args.names:
        render(name,args)
