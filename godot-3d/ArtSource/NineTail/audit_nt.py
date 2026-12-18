"""Blender-side shader finiteness and BVHTree contact audit for imported NineTail GLB."""
import numpy as np
from mathutils.bvhtree import BVHTree


def audit(parts):
    images = set()
    materials = {m for p in parts.values() for m in p.data.materials}
    for m in materials:
        assert m and m.use_nodes, f'Material without node tree: {m}'
        for node in m.node_tree.nodes:
            if node.type == 'TEX_IMAGE':
                assert node.image and min(node.image.size) > 0, f'Broken image on {m.name}'
                images.add(node.image)
            for slot in node.inputs:
                if slot.type in ('RGBA', 'VALUE', 'VECTOR'):
                    assert np.isfinite(slot.default_value).all(), (m.name, slot.name)

    for im in images:
        pixels = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(pixels)
        assert pixels.size and np.isfinite(pixels).all(), f'Non-finite pixels in {im.name}'

    trees = {}

    def tree(k):
        if k not in trees:
            o = parts[k]
            pts = [o.matrix_world @ v.co for v in o.data.vertices]
            trees[k] = BVHTree.FromPolygons(
                pts, [t.vertices[:] for t in o.data.loop_triangles], all_triangles=True
            )
        return trees[k]

    # Separate expected contact vs clearance-required pairs
    clearance_pairs = [
        ('02', '05'),  # Eyes / lashes vs front bangs
        ('11', '24'),  # Wide sleeves vs right hand
        ('11', '25'),  # Wide sleeves vs left hand
        ('13', '16'),  # Layered skirt vs right leg
        ('13', '17'),  # Layered skirt vs left leg
        ('15', '16'),  # Fox tail vs right leg
        ('15', '17'),  # Fox tail vs left leg
        ('14', '16'),  # Rear streamers vs right leg
        ('14', '17'),  # Rear streamers vs left leg
        ('16', '17'),  # Right leg vs left leg
    ]
    contact_pairs = [
        ('16', '20'),  # Right foot vs right shoe lining/collar
        ('17', '21'),  # Left foot vs left shoe lining/collar
        ('16', '18'),  # Right leg vs gold cuff / ankle bell
        ('17', '19'),  # Left leg vs braided crimson thigh cord
    ]

    counts = {}
    contact_materials = {}
    for a, b in clearance_pairs + contact_pairs:
        hits = tree(a).overlap(tree(b))
        key = f'{a}-{b}'
        counts[key] = len(hits)
        if hits:
            mats_a, mats_b = set(), set()
            oa, ob = parts[a], parts[b]
            for ha, hb in hits:
                ta = oa.data.loop_triangles[ha]
                tb = ob.data.loop_triangles[hb]
                mats_a.add(oa.data.materials[ta.material_index].name)
                mats_b.add(ob.data.materials[tb.material_index].name)
            contact_materials[key] = {'a_mats': sorted(mats_a), 'b_mats': sorted(mats_b)}

    return dict(
        imported_materials=len(materials),
        images_checked=len(images),
        triangle_contacts=counts,
        contact_materials=contact_materials,
    )
