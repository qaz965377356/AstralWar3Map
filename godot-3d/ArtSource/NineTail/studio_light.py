"""Neutral studio lighting and standardised camera suite for NineTail review renders."""
from pathlib import Path
from math import radians
import bpy
from mathutils import Vector as V

BASE = Path(__file__).resolve().parent
OUT = BASE.parents[1] / 'Review' / 'NineTail'
OUT.mkdir(parents=True, exist_ok=True)
sc = bpy.context.scene


def look(obj, pos, target):
    obj.location = pos
    obj.rotation_euler = (V(target) - V(pos)).to_track_quat('-Z', 'Y').to_euler()


def studio(quick=False):
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 6 if quick else 16
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.exposure = -0.34

    sc.world = bpy.data.worlds.new('NineTailSoftbox')
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    bg = nt.nodes['Background']
    lp = nt.nodes.new('ShaderNodeLightPath')
    mix = nt.nodes.new('ShaderNodeMixRGB')
    # Neutral warm-grey backdrop matching project studio standard.
    mix.inputs[1].default_value = (0.46, 0.42, 0.48, 1.0)
    mix.inputs[2].default_value = (0.76, 0.70, 0.72, 1.0)
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
    nt.links.new(mix.outputs[0], bg.inputs[0])

    # Four balanced studio softboxes (key, fill, cool rim, warm back rim).
    lights = [
        ((-1.7, -3.4, 3.4), (1.00, 0.96, 0.97), 156, 3.4, 3.6),
        ((1.8, -2.5, 1.5), (0.96, 0.90, 1.00), 58, 2.4, 2.8),
        ((-1.5, 1.6, 2.5), (0.88, 0.84, 1.00), 108, 0.65, 2.4),
        ((1.6, 1.8, 2.4), (1.00, 0.86, 0.92), 68, 0.75, 2.4),
    ]
    for pos, col, energy, w, h in lights:
        bpy.ops.object.light_add(type='AREA')
        lamp = bpy.context.object
        look(lamp, pos, (0, 0, 1.22))
        lamp.data.energy = energy
        lamp.data.color = col
        lamp.data.shape = 'RECTANGLE'
        lamp.data.size = w
        lamp.data.size_y = h

    bpy.ops.object.camera_add()
    cam = sc.camera = bpy.context.object
    look(cam, (0, -6.0, 0.99), (0, 0, 0.99))
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2.16
    sc.render.resolution_x = 1200
    sc.render.resolution_y = 1400


def shot(name, pos, target, w, h, scale, samples=None, out_dir=None):
    cam = sc.camera
    look(cam, pos, target)
    cam.data.type = 'ORTHO' if scale else 'PERSP'
    if scale:
        cam.data.sensor_fit = 'AUTO'
        cam.data.ortho_scale = scale
    else:
        cam.data.sensor_fit = 'VERTICAL'
        cam.data.angle = radians(38)
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    folder = out_dir if out_dir else OUT
    folder.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(folder / f'{name}.png')
    old = sc.cycles.samples
    if samples:
        sc.cycles.samples = samples
    bpy.ops.render.render(write_still=True)
    sc.cycles.samples = old


def close_head(name='Head', out_dir=None):
    shot(name, (0, -6.0, 1.765), (0, 0, 1.765), 960, 1080, 0.44, out_dir=out_dir)


def bust_front(name='Detail', out_dir=None):
    shot(name, (0, -5.5, 1.56), (0, 0, 1.56), 1080, 1280, 0.90, out_dir=out_dir)
