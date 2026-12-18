"""Blender 3.4.1: build NineTail (九尾狐仙) V1 static master, Z up, -Y front.
Supports quick draft modes (`head`, `skull`, `draft`) and full export (`final`).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from studio_nt import HERE, bpy, scene, FAST
from head import build_head
from studio_light import studio, shot, close_head, bust_front

if 'skull' in sys.argv:
    from head import build_face
    build_face()
else:
    build_head()

if not ('head' in sys.argv or 'skull' in sys.argv):
    from body import build_body
    from limbs import build_limbs
    build_body()
    build_limbs()

if FAST:
    studio(quick=True)
    draft_dir = HERE.parents[1] / 'Review' / 'NineTail' / 'Draft'
    if 'skull' in sys.argv or 'head' in sys.argv:
        close_head('HeadDraft', out_dir=draft_dir)
        shot('AngleDraft', (3.0, -4.2, 1.76), (0, 0, 1.76), 760, 820, 0.48, out_dir=draft_dir)
        shot('ProfileDraft', (5.0, 0.0, 1.76), (0, 0, 1.76), 760, 820, 0.48, out_dir=draft_dir)
    else:
        close_head('HeadDraft', out_dir=draft_dir)
        bust_front('BustDraft', out_dir=draft_dir)
        shot('FrontDraft', (0, -6.0, 1.00), (0, 0, 1.00), 960, 1200, 2.15, out_dir=draft_dir)
        shot('BackDraft', (0, 6.0, 1.00), (0, 0, 1.00), 960, 1200, 2.15, out_dir=draft_dir)
        shot('ProfileDraft', (5.5, 0.0, 1.00), (0, 0, 1.00), 760, 1200, 2.15, out_dir=draft_dir)
        shot('AngleDraft', (3.4, -5.0, 1.38), (0, 0, 1.38), 840, 1080, 1.35, out_dir=draft_dir)
else:
    # Triangulate n-gon end caps cleanly only on temporary export mesh; keep source editable!
    out_glb = HERE / 'NineTail.V1.glb'
    out_blend = HERE / 'NineTail.V1.blend'
    studio(quick=False)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True)

    # Add temporary triangulate modifier only on meshes with n-gon caps to preserve custom normals & quads
    mods = []
    for obj in scene.objects:
        if obj.type == 'MESH' and obj.name[:2].isdigit():
            if any(len(f.vertices) > 4 for f in obj.data.polygons):
                m = obj.modifiers.new('ExportTri', 'TRIANGULATE')
                m.min_vertices = 5
                m.keep_custom_normals = True
                mods.append((obj, m.name))

    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format='GLB',
        export_animations=False,
        export_yup=True,
        export_tangents=True,
        export_apply=True,
    )
    for obj, mname in mods:
        obj.modifiers.remove(obj.modifiers[mname])
    print('Exported', out_glb, 'and saved', out_blend)
