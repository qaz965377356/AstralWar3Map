"""War3 unit attachments, selection sphere, portrait, animated extents and command art."""

from copy import deepcopy
from pathlib import Path

import numpy as np
from mdx800_codec import compile_model
from mdx_animated_bounds import animated_bounds
from mdx_parser import parse_mdx_bytes
from PIL import Image

SOCKETS = {
    "Origin": ("Root",),
    "Chest": ("Chest", "Spine"),
    "Head": ("Head",),
    "Overhead": ("Head",),
    "Weapon": ("WristR", "HandR", "LowerArmR"),
    "Hand Left": ("HandL", "WristL", "LowerArmL"),
    "Hand Right": ("HandR", "WristR", "LowerArmR"),
}


def inject_standard_parts(spec, *, sockets=None, collision=None):
    """Inject in stable object-ID order. Socket overrides are (parent ID, world pivot)."""
    bones = spec["bones"]
    ids = {bone["name"]: i for i, bone in enumerate(bones)}
    sockets = sockets or {}
    if set(sockets) - SOCKETS.keys():
        raise ValueError("Unknown attachment override")
    attachments = []
    for label, candidates in SOCKETS.items():
        if label in sockets:
            parent, pivot = sockets[label]
        else:
            parent = next((ids[n] for n in candidates if n in ids), None)
            if parent is None:
                raise ValueError(f"Missing anchor for {label} Ref")
            pivot = bones[parent]["pivot"]
            if label == "Origin":
                pivot = (0, 0, 0)
            elif label == "Overhead":
                pivot = (0, 0, pivot[2] * 1.25)
        if (
            not 0 <= parent < len(bones)
            or np.shape(pivot) != (3,)
            or not np.isfinite(pivot).all()
        ):
            raise ValueError(f"Invalid anchor for {label} Ref")
        attachments.append(
            {"name": label + " Ref", "parent": parent, "pivot": tuple(pivot)}
        )
    if collision is None:
        # Fit the central body from ground to head, excluding wings, props and hair.
        height = attachments[2]["pivot"][2]
        collision = ((0, 0, height / 2), height / 2)
    center, radius = collision
    if (
        np.shape(center) != (3,)
        or not np.isfinite(center).all()
        or not 0 < radius < np.inf
    ):
        raise ValueError("Invalid selection sphere")
    spec["attachments"] = attachments
    spec["collisions"] = [
        {
            "name": "CollisionSphere",
            "parent": attachments[0]["parent"],
            "pivot": center,
            "shape_type": 2,
            "verts": (center,),
            "radius": radius,
        }
    ]


def portrait_camera(position, target, fov=0.56, near=4, far=500):
    if (
        np.shape([position, target]) != (2, 3)
        or not np.isfinite([position, target]).all()
        or np.array_equal(position, target)
        or not 0 < fov < np.pi
        or not 0 < near < far < np.inf
    ):
        raise ValueError("Invalid CAMS framing or clipping planes")
    return {
        "name": "PortraitCam",
        "position": position,
        "target": target,
        "fov": fov,
        "near_clip": near,
        "far_clip": far,
    }


def portrait_motion(hero_bones):
    """Separate the two close-up loops from every unit and Alternate track."""
    bones = deepcopy(hero_bones)
    for b in bones:
        for key in ("rot", "trn", "scl"):
            b.pop(key, None)
    head = next(b for b in bones if b["name"] == "Head")
    head["rot"] = [
        (0, 0, 0, 0),
        (1200, 0, -2, 3),
        (2400, 0, 0, 0),
        (2600, 0, 0, 0),
        (3200, 0, 3, -3),
        (3800, 0, 0, 0),
    ]
    seqs = [("Portrait", 0, 2400, False), ("Portrait Talk", 2600, 3800, False)]
    return bones, seqs


def finalize_mdx(spec, *, max_triangles=None, max_kib=None):
    """Compile once, resample all skinned extents and check the exact bytes to be exported."""
    data = animated_bounds(compile_model(spec)[1])
    model = parse_mdx_bytes(data, spec["name"] + ".mdx")
    stats = model["stats"]
    if (
        model["version"] != 800
        or model["boundsErrors"]
        or len(model["nodesById"]) > 64
        or b"war3mapimported" in data.lower()
    ):
        raise ValueError(
            f"Invalid or non-local MDX800 {spec['name']}: {model['boundsErrors']}"
        )
    if max_triangles is not None and stats["triangles"] > max_triangles:
        raise ValueError(f"{spec['name']} exceeds {max_triangles} triangles")
    if max_kib is not None and len(data) >= max_kib * 1024:
        raise ValueError(f"{spec['name']} must be below {max_kib} KiB")
    return data, stats


def portrait_icons(resource_root, folder, name):
    """Render the independent CAMS close-up at the same resolution as the H012 sheet."""
    from build_astral_maiden import draw_icon_frame
    from render_preview import BlpCache, parse_mdx_file, render_model_frame
    from war3_art_lib import encode_blp1_jpeg, make_disabled_icon

    portrait = parse_mdx_file(
        resource_root / folder / "models" / f"{name}_Portrait.mdx", resource_root
    )
    seq = next(s for s in portrait["seqs"] if s["name"] == "Portrait")
    frame = render_model_frame(
        portrait,
        BlpCache(resource_root),
        seq["start"],
        seq_range=(seq["start"], seq["end"]),
        width=960,
        height=960,
        ground="slate",
        camera_preset="cams",
    )
    card = draw_icon_frame(
        frame.resize((360, 360), Image.Resampling.LANCZOS).convert("RGB")
    )
    icons = {
        Path(folder) / "icons" / f"BTN{name}.blp": card,
        Path("ReplaceableTextures/CommandButtonsDisabled")
        / f"DISBTN{name}.blp": make_disabled_icon(card),
    }
    return {
        path: encode_blp1_jpeg(im.convert("RGB"), quality=94, has_alpha=False)
        for path, im in icons.items()
    }


def sync_imports(resource_root):
    """Keep isolated builds separate from the map's real import table."""
    import build_map

    root = Path(resource_root).resolve()
    return build_map.sync_imp_ini(
        resource_dir=root, imp_path=root.parent / "table/imp.ini"
    )
