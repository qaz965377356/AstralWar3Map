"""Blender 3.4.1. Standalone, unrigged NineTail V2 in millimetres (Z up, -Y front)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from studio_nt import OUT, bpy, scene
from studio_light import studio, shot
from visage import portrait
from tresses import hair

flags = set(sys.argv[sys.argv.index('--') + 1:]) if '--' in sys.argv else set()
draft = OUT / 'DraftV2'
portrait()
hair()
if 'head' not in flags:
    from robes import dress
    dress()

studio(quick=bool(flags))
if 'head' in flags or 'draft' in flags:
    def view(label, x, y, z, scale, w, h):
        if not flags.intersection({'all', label}):
            return
        shot(label, (x, y, z), (0, 0, z), w, h, scale, samples=5, out_dir=draft)
    view('Head', 0, -6, 1.72, .54, 960, 940)
    view('Side', 3.5, -4.8, 1.71, .55, 850, 850)
    view('Detail', 0, -5.5, 1.5, 1.00, 960, 1152)
    view('Front', 0, -6, 1, 2.1, 840, 1200)
    view('Back', 0, 6, 1, 2.1, 840, 1200)
    view('Profile', 6, 0, 1, 2.1, 740, 1200)
    view('Angle', 3, -5, 1.38, 1.3, 920, 1150)
else:
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE / 'NineTail.V2.blend'), compress=True)
    for obj in scene.objects:
        if obj.type == 'MESH' and any(len(p.vertices) > 4 for p in obj.data.polygons):
            m = obj.modifiers.new('Caps', 'TRIANGULATE')
            m.min_vertices = 5
            m.keep_custom_normals = True
    bpy.ops.export_scene.gltf(filepath=str(HERE / 'NineTail.V2.glb'), export_format='GLB',
                              export_animations=False, export_tangents=True,
                              export_yup=True, export_apply=True)
