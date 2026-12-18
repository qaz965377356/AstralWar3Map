"""Offline preview of the Redwing model at Arena camera and simulation cadence.
Run Blender in background. Output frames are for comparison, not an engine capture.
"""

import sys
from itertools import pairwise
from math import ceil, cos, exp, pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from redwing_timing import CUT_TICKS, LENGTH, OLD_TICKS, PRE_ROLL, ROOT

args = sys.argv[sys.argv.index('--') + 1 :]
out = ROOT / 'Dist/Redwing-Tempo'
out.mkdir(parents=True, exist_ok=True)
assets = ROOT / 'Game/Assets'
before = assets / 'RedwingBattle.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.render.engine = 'CYCLES'
scene.cycles.samples = 8
if '--cycles-device' in sys.argv and 'OPTIX' in sys.argv:
    scene.cycles.device = 'GPU'
    scene.cycles.denoiser = 'OPTIX'
scene.cycles.max_bounces = 3
scene.cycles.use_denoising = True
scene.render.use_persistent_data = True
scene.cycles.seed = 18
scene.render.resolution_x = 1600
scene.render.resolution_y = 736
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.compression = 16
scene.world = bpy.data.worlds.new('Overcast')
scene.world.color = (0.30, 0.32, 0.40)


def material(name, col):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*col, 1)
    mat.roughness = 0.83
    mat.use_nodes = True
    mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (*col, 1)
    return mat


def aim(o, at):
    o.rotation_euler = (Vector(at) - o.location).to_track_quat('-Z', 'Y').to_euler()


def light(loc, energy, size, color):
    bpy.ops.object.light_add(type='AREA', location=loc)
    o = bpy.context.object
    o.data.shape = 'DISK'
    o.data.size = size
    o.data.energy = energy
    o.data.color = color
    aim(o, (0, 0, 1.05))


def actor(path, position):
    before = set(scene.objects)
    actions = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=str(path))
    obs = [x for x in scene.objects if x not in before]
    rig = next(o for o in obs if o.type == 'ARMATURE')
    holder = bpy.data.objects.new('Turntable', None)
    scene.collection.objects.link(holder)
    for ob in obs:
        if ob.parent is None:
            ob.parent = holder
        if ob.type == 'MESH' and ob.name.startswith('RedwingBattle'):
            ob.hide_render = True
    rig.animation_data.use_nla = False
    clips = {a.name.split('.')[0]: a for a in bpy.data.actions if a not in actions}
    holder.location.x = position
    return holder, rig, clips


scene.render.resolution_x = 1440
scene.render.resolution_y = 810
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 94
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.cycles.samples = 6
scene.cycles.max_bounces = 2
scene.world.color = (0.48, 0.50, 0.62)
bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
cam.data.sensor_fit = 'VERTICAL'
cam.data.angle_y = radians(38)


def floor():
    bpy.ops.mesh.primitive_plane_add(size=140, location=(0, 0, -0.73))
    bpy.context.object.data.materials.append(material('Water', (0.036, 0.114, 0.18)))
    bpy.ops.mesh.primitive_plane_add(size=20)
    mat = material('Court', (0.24, 0.33, 0.39))
    mat.use_nodes = True
    graph = mat.node_tree
    tex = graph.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(assets / 'Court.png'))
    bs = graph.nodes.get('Principled BSDF')
    graph.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 0.88
    bpy.context.object.data.materials.append(mat)
    for at, energy, col in [((-4, -5, 8), 2.18, (1, 0.84, 0.72)), ((3, 6, 4), 1.20, (0.59, 0.77, 1))]:
        bpy.ops.object.light_add(type='SUN', location=at)
        sun = bpy.context.object
        sun.data.energy = energy
        sun.data.color = col
        sun.data.angle = radians(12)
        aim(sun, (0, 0, 0))
    light((1, -3, 4), 255, 4, (0.96, 0.94, 1))


def beacon(x, y, tower):
    stone = material('Stone', (0.018, 0.035, 0.066))
    gold = material('Gold', (0.6, 0.275, 0.072))
    ruby = material('Core', (1, 0.053, 0.092))
    r = 1.96 if tower else 1.0
    rb = ruby.node_tree.nodes.get('Principled BSDF')
    rb.inputs['Emission Color'].default_value = (1, 0.09, 0.14, 1)
    rb.inputs['Emission Strength'].default_value = 1.4
    for z, a, b, h, mat in [
        (0.075, 0.33, 0.41, 0.15, stone),
        (0.17, 0.28, 0.33, 0.05, gold),
        (0.29, 0.19, 0.28, 0.19, stone),
        (0.40, 0.25, 0.19, 0.06, gold),
        (0.63, 0.19, 0, 0.38, ruby),
        (0.97, 0, 0.19, 0.30, ruby),
    ]:
        bpy.ops.mesh.primitive_cone_add(
            vertices=8, radius1=r * b, radius2=r * a, depth=r * h, location=(x, y, z * r)
        )
        bpy.context.object.data.materials.append(mat)
    for i in range(4):
        a = i * pi / 2
        bpy.ops.mesh.primitive_cube_add(
            size=1, location=(x + 0.245 * r * sin(a), y - 0.245 * r * cos(a), 0.58 * r)
        )
        o = bpy.context.object
        o.scale = (0.043 * r, 0.07 * r, 0.48 * r)
        o.rotation_euler = (0.24, 0, a)
        o.data.materials.append(gold)
    if tower:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.402 * r, minor_radius=0.013 * r, location=(x, y, 0.685 * r)
        )
        bpy.context.object.data.materials.append(gold)


floor()
env = set(scene.objects)
for x in [-3, -1.5, 0, 1.5, 3]:
    beacon(x, 2.1, False)
beacon(0, 4, True)
targets = list(set(scene.objects) - env)
LEGS = {
    'Hips',
    'ThighL',
    'ShinL',
    'FootL',
    'ToeL',
    'ThighR',
    'ShinR',
    'FootR',
    'ToeR',
    'SkirtL',
    'SkirtR',
    'SkirtB',
    'SkirtF',
}
COUNTS = [18, 18, 20, 24]


def mix(a, b, t, mask=None):
    result = {}
    for k, (p, q) in a.items():
        r, s = b[k]
        w = t if mask is None or k in mask else 0
        result[k] = (p.lerp(r, w), q.slerp(s, w))
    return result


class Player:
    def __init__(self, path, new):
        self.h, self.rig, self.clips = actor(path, 0)
        self.meshes = {
            s: next(m for m in self.h.children_recursive if m.name.startswith('Redwing' + s))
            for s in ('Battle', 'Field')
        }
        self.new = new
        self.cache = {}

    def shot(self, clip, key):
        ident = (clip, round(key, 5))
        if ident not in self.cache:
            rig = self.rig
            action = self.clips[clip]
            rig.animation_data.action = action
            t = action.frame_range[0] + key
            scene.frame_set(int(t), subframe=t - int(t))
            self.cache[ident] = {
                b.name: (b.location.copy(), b.rotation_quaternion.copy()) for b in rig.pose.bones
            }
            rig.animation_data.action = None
        return self.cache[ident]

    def combo(self, t, move=False):
        def gait():
            return self.shot('Run', (t * 0.5 + 4) % 20) if move else self.shot('Idle', 0)

        duration = CUT_TICKS if self.new else OLD_TICKS

        def sample(i, f):
            n = COUNTS[i]
            rate = n * 2 / duration
            return self.shot('Slash' + str(i + 1), min(n, rate * 0.5 * f))

        i = min(3, max(0, t // duration))
        if t < 0:
            return gait()
        elapsed = t - i * duration
        out = sample(i, elapsed)
        fade = 2
        if elapsed < fade:
            prev = sample(i - 1, duration + elapsed) if i else gait()
            out = mix(prev, out, elapsed / fade)
        recovery = 4 * duration
        if t >= recovery:
            out = mix(out, gait(), min(1, (t - recovery) / 5))
        if move:
            out = mix(out, gait(), 1, LEGS)
        return out

    def show(self, pose, x, y, yaw, high=False, visible=True):
        for key, m in self.meshes.items():
            m.hide_render = not visible or ((key == 'Battle') != high)
        self.h.location = (x, y, 0)
        self.h.rotation_euler.z = yaw
        for b in self.rig.pose.bones:
            p, q = pose[b.name]
            b.location = p
            b.rotation_mode = 'QUATERNION'
            b.rotation_quaternion = q


first = Player(before, False)
second = Player(assets / 'RedwingBattle.glb', True)


def sample_blade(player, t, move, x, y, yaw):
    player.show(player.combo(t, move), x, y, yaw)
    bpy.context.view_layer.update()
    b = player.rig.pose.bones['Blade']
    mat = player.rig.matrix_world @ b.matrix @ b.bone.matrix_local.inverted()
    return [
        tuple(mat @ Vector((a, -z, h)))
        for a, h, z in (
            [(-0.350, 0.855, 0.111), (-0.525, 0.553, 0.179), (-0.677, 0.204, 0.255)]
            if player.new
            else [(-0.558, 0.480, 0.194), (-0.665, 0.235, 0.248), (-0.677, 0.204, 0.255)]
        )
    ]


def edge_mat():
    mat = bpy.data.materials.new('tip sample')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    color = tree.nodes.new('ShaderNodeVertexColor')
    color.layer_name = 'trail'
    mix = tree.nodes.new('ShaderNodeMixShader')
    clear = tree.nodes.new('ShaderNodeBsdfTransparent')
    glow = tree.nodes.new('ShaderNodeEmission')
    glow.inputs[1].default_value = 2.1
    tree.links.new(color.outputs[0], glow.inputs[0])
    tree.links.new(color.outputs[1], mix.inputs[0])
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(glow.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs['Surface'])
    return mat


stroke_mat = edge_mat()


def ribbon(player, t, move, x, y, yaw):
    if t < 0 or t >= 4 * OLD_TICKS:
        return
    stage = t // OLD_TICKS
    lower = stage * OLD_TICKS + (3 if stage == 0 else 2)
    age = t % OLD_TICKS
    if t <= lower or age > (8 if stage < 2 else 7):
        return
    pts = [sample_blade(player, j, move, x, y, yaw) for j in range(t, max(t - 4, lower - 1), -1)]
    curve = []
    # Cubic interpolation through the same sampled positions as RedwingTrail.
    for j, (a, b) in enumerate(pairwise(pts)):
        c, e = pts[max(0, j - 1)], pts[min(len(pts) - 1, j + 2)]
        for u in (0, 0.25, 0.5, 0.75):

            def cubic(p0, p1, p2, p3, u=u):
                return 0.5 * (
                    2 * p1
                    + (-p0 + p2) * u
                    + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                    + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u
                )

            curve.append([cubic(*map(Vector, row)) for row in zip(c, a, b, e)])
    pts = curve + [pts[-1]]
    vs = []
    faces = []
    colors = []
    for j, (a, b) in enumerate(pairwise(pts)):
        f, g = 1 - j / (len(pts) - 1), 1 - (j + 1) / (len(pts) - 1)
        for k, (l, h) in enumerate(((0, 0.26), (0.62, 0.94))):
            ix = len(vs)
            vs.extend([a[k], a[k + 1], b[k + 1], b[k]])
            colors.extend(
                [(1, 0.74 if k else 0.24, 0.51, alpha) for alpha in (l * f, h * f, h * g, l * g)]
            )
            faces.extend([(ix, ix + 1, ix + 3), (ix + 3, ix + 1, ix + 2)])
    mesh = bpy.data.meshes.new('Ribbon')
    mesh.from_pydata(vs, [], faces)
    col = mesh.color_attributes.new('trail', 'FLOAT_COLOR', 'CORNER')
    for l in mesh.loops:
        col.data[l.index].color = colors[l.vertex_index]
    o = bpy.data.objects.new('Trail', mesh)
    scene.collection.objects.link(o)
    o.visible_shadow = False
    o.data.materials.append(stroke_mat)
    return o


def shine_material():
    mat = bpy.data.materials.new('Blade light')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    color = tree.nodes.new('ShaderNodeVertexColor')
    color.layer_name = 'shine'
    add = tree.nodes.new('ShaderNodeAddShader')
    clear = tree.nodes.new('ShaderNodeBsdfTransparent')
    glow = tree.nodes.new('ShaderNodeEmission')
    tree.links.new(color.outputs[0], glow.inputs[0])
    tree.links.new(clear.outputs[0], add.inputs[0])
    tree.links.new(glow.outputs[0], add.inputs[1])
    tree.links.new(add.outputs[0], output.inputs['Surface'])
    return mat


shine_mat = shine_material()


def smooth(a, b, v):
    f = max(0, min(1, (v - a) / (b - a)))
    return f * f * (3 - 2 * f)


def luminance(u, v):
    # Sample the additive fragment profile on a subdivided preview strip.
    red = Vector((1, 0.055, 0.18))
    if u < 1.5:
        arc = abs(u - 0.915)
        veil = smooth(0.08, 0.83, u) * (1 - smooth(0.87, 1, u))
        c = red * (0.48 * veil + 0.72 * exp(-arc * 15))
        c += Vector((1, 0.58, 0.29)) * 2.1 * exp(-arc * 47)
        return c * (1 - smooth(0, 1, v))
    width = abs(u - 3)
    ends = smooth(0, 0.17, v) * (1 - smooth(0.9, 1, v))
    c = red * 1.1 * exp(-width * 4.8) + Vector((2.9, 2, 1.45)) * exp(-width * width * 88)
    return c * ends * (1 - smooth(0.74, 1, width))


def blade_light(player, t, move, x, y, yaw):
    if not 0 <= t < 4 * CUT_TICKS:
        return
    stage, age = divmod(t, CUT_TICKS)
    phase = age / CUT_TICKS
    start = 0.25 if stage == 0 else 0.125
    end = 0.6875 if stage == 3 else 0.8125
    if not start <= phase < end:
        return
    strength = smooth(start - 0.07, start + 0.07, phase) * (1 - smooth(end - 0.2, end, phase))
    lower = stage * CUT_TICKS + ceil(start * CUT_TICKS)
    pts = [
        [Vector(point) for point in sample_blade(player, j, move, x, y, yaw)]
        for j in range(t, max(t - 6, lower - 1), -1)
    ]
    vs = []
    faces = []
    colors = []

    def band(points, marks, positions):
        base = len(vs)
        for j, (row, v) in enumerate(zip(points, positions, strict=True)):
            for i, u in enumerate(marks):
                f = (u - marks[0]) / (marks[-1] - marks[0])
                if len(row) == 3:
                    xyz = (
                        row[0].lerp(row[1], f / 0.47)
                        if f <= 0.47
                        else row[1].lerp(row[2], (f - 0.47) / 0.53)
                    )
                else:
                    xyz = row[0].lerp(row[1], f)
                vs.append(tuple(xyz))
                colors.append((*tuple(luminance(u, v) * strength), 1.0))
                if i and j:
                    k = base + j * len(marks) + i
                    faces.append((k - len(marks) - 1, k - len(marks), k, k - 1))

    if len(pts) > 1:
        rows = [pts[0]]
        for j, (a, b) in enumerate(pairwise(pts)):
            c = pts[max(j - 1, 0)]
            e = pts[min(j + 2, len(pts) - 1)]
            for u in (0.25, 0.5, 0.75, 1.0):
                rows.append(
                    [
                        p1
                        + 0.5
                        * u
                        * (
                            (p2 - p0)
                            + u * (2 * p0 - 5 * p1 + 4 * p2 - p3 + u * (-p0 + 3 * p1 - 3 * p2 + p3))
                        )
                        for p0, p1, p2, p3 in zip(c, a, b, e, strict=True)
                    ]
                )
        band(rows, [i / 100 for i in range(101)], [i / 20 for i in range(len(rows))])
    p, m, b = pts[0]
    side = (b - p).cross(cam.location - m).normalized() * 0.145
    rows = []
    positions = []
    for j in range(41):
        f = j / 40
        pos = p.lerp(m, f / 0.47) if f <= 0.47 else m.lerp(b, (f - 0.47) / 0.53)
        pos += (cam.location - m).normalized() * 0.022
        rows.append((pos - side, pos + side))
        positions.append(f)
    band(rows, [2 + i / 30 for i in range(61)], positions)
    mesh = bpy.data.meshes.new('Blade glow')
    mesh.from_pydata(vs, [], faces)
    col = mesh.color_attributes.new('shine', 'FLOAT_COLOR', 'POINT')
    for item, rgba in zip(col.data, colors, strict=True):
        item.color = rgba
    obj = bpy.data.objects.new('Glow', mesh)
    scene.collection.objects.link(obj)
    obj.visible_shadow = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    mesh.materials.append(shine_mat)
    return obj


def screen(mode, t):
    active = mode in ('field', 'run', 'far')
    for o in targets:
        o.hide_render = not active
    move = mode in ('run', 'stride')
    test = mode in ('pair', 'stride', 'front', 'side', 'back')
    close = mode in ('pair', 'stride', 'front', 'side', 'back')
    large = mode in ('front', 'side', 'back')
    yaw = {'front': -0.28, 'side': 1.25, 'back': pi, 'pair': pi - 0.31, 'stride': pi}.get(mode, pi)
    x, y = (0, (t - 4 * CUT_TICKS) * 4.6 / 60 + 0.85) if move else (0, 0)
    zoom = 1.25 if mode == 'far' else 1
    focus = Vector((x * 0.74, y * 0.74, 0.46))
    if close:
        focus = Vector((0, y, 1.01 if not large else 1.22))
        cam.location = focus + (Vector((0, -5.43, 1.11)) if large else Vector((0, -4.4, 5.74))) * (
            0.85 if large else 0.8
        )
    else:
        cam.location = focus + Vector((0, -8.9, 11.6)) * zoom
    aim(cam, focus)
    lights = []
    if active:
        lights.append(blade_light(second, t, move, x, y, yaw))
    elif mode in ('pair', 'stride'):
        lights.append(ribbon(first, t, move, x - 1.65, y, yaw))
        lights.append(blade_light(second, t, move, x + 1.65, y, yaw))
    if test:
        before_pose = first.combo(t, move)
        after_pose = second.combo(t, move)
        first.show(before_pose, x - 1.65, y, yaw, large)
        second.show(after_pose, x + 1.65, y, yaw, large)
    else:
        first.show(first.shot('Idle', 0), 0, y, yaw, visible=False)
        second.show(second.combo(t, move), x, y, yaw)
    scene.render.filepath = str(out / f'{mode}-{t + PRE_ROLL:03d}.jpg')
    bpy.ops.render.render(write_still=True)
    for trail in lights:
        if trail is None:
            continue
        obj = trail.data
        bpy.data.objects.remove(trail, do_unlink=True)
        bpy.data.meshes.remove(obj)
    print('SHOT', mode, t, flush=True)


for m in args[0].split(','):
    indices = (
        range(-PRE_ROLL, LENGTH - PRE_ROLL, 2 if args[1] == 'half' else 1)
        if args[1] in ('half', 'all')
        else map(int, args[1].split(','))
    )
    for i in indices:
        screen(m, i)
