"""Authoritative Warcraft III MDX800 binary parser shared by audit, offscreen renderer, and WebGL2 studio."""
from __future__ import annotations

import base64
import math
from pathlib import Path
import struct
from typing import Any, Dict, List, Optional, Tuple

FILTER_MODE_NAMES: Dict[int, str] = {
    0: "None",
    1: "Transparent",
    2: "Blend",
    3: "Additive",
    4: "AddAlpha",
    5: "Modulate",
    6: "Modulate2x",
}

PRE2_FILTER_MODE_NAMES: Dict[int, str] = {
    0: "Blend",
    1: "Additive",
    2: "Modulate",
    3: "Modulate2x",
    4: "AlphaKey",
}

SHADING_FLAG_BITS: List[Tuple[int, str]] = [
    (0x01, "Unshaded"),
    (0x02, "SphereEnvMap"),
    (0x10, "TwoSided"),
    (0x20, "Unfogged"),
    (0x40, "NoDepthTest"),
    (0x80, "NoDepthSet"),
]

COLLISION_SHAPE_NAMES: Dict[int, str] = {
    0: "Box",
    1: "Plane",
    2: "Sphere",
    3: "Cylinder",
}


class MdxParseError(ValueError):
    """Raised when an MDX binary cannot be structurally decoded."""


def _read_cstr(buf: bytes, start: int, length: int) -> str:
    raw = buf[start : start + length].split(b"\x00", 1)[0]
    return raw.decode("utf-8", errors="replace").strip()


def _parse_track(
    buf: bytes,
    pos: int,
    end: int,
    val_fmt: str,
    val_count: int,
    reverse_rgb: bool = False,
) -> Tuple[Dict[str, Any], int]:
    """Parse a standard MDX800 animation track starting right after its 4-byte tag."""
    if pos + 12 > end:
        raise MdxParseError(f"Track header truncated at {pos}")
    count, line_type, global_seq_id = struct.unpack_from("<iii", buf, pos)
    pos += 12
    val_size = struct.calcsize(val_fmt)
    keys: List[Dict[str, Any]] = []
    for _ in range(max(0, count)):
        if pos + 4 + val_size > end:
            raise MdxParseError(f"Track key truncated at {pos}")
        t_ms = struct.unpack_from("<i", buf, pos)[0]
        pos += 4
        vals = list(struct.unpack_from(val_fmt, buf, pos))
        pos += val_size
        if reverse_rgb and len(vals) == 3:
            vals = [vals[2], vals[1], vals[0]]
        entry: Dict[str, Any] = {"t": t_ms, "v": vals[0] if val_count == 1 else vals}
        if line_type >= 2:
            # Hermite (2) or Bezier (3): inTan + outTan
            if pos + 2 * val_size > end:
                raise MdxParseError(f"Track tangent truncated at {pos}")
            in_tan = list(struct.unpack_from(val_fmt, buf, pos))
            pos += val_size
            out_tan = list(struct.unpack_from(val_fmt, buf, pos))
            pos += val_size
            if reverse_rgb and len(in_tan) == 3:
                in_tan = [in_tan[2], in_tan[1], in_tan[0]]
                out_tan = [out_tan[2], out_tan[1], out_tan[0]]
            entry["in"] = in_tan[0] if val_count == 1 else in_tan
            entry["out"] = out_tan[0] if val_count == 1 else out_tan
        keys.append(entry)
    return {"lineType": line_type, "globalSeqId": global_seq_id, "keys": keys}, pos


def _parse_node(buf: bytes, pos: int, limit: int) -> Tuple[Dict[str, Any], int]:
    if pos + 96 > limit:
        raise MdxParseError(f"Node header truncated at {pos}")
    inclusive_size = struct.unpack_from("<I", buf, pos)[0]
    node_end = pos + inclusive_size
    if inclusive_size < 96 or node_end > limit:
        raise MdxParseError(f"Node size invalid: {inclusive_size} at {pos}")
    name = _read_cstr(buf, pos + 4, 80)
    obj_id, parent_id, flags = struct.unpack_from("<iiI", buf, pos + 84)
    p = pos + 96
    trn = None
    rot = None
    scl = None
    while p + 4 <= node_end:
        tag = buf[p : p + 4]
        p += 4
        if tag == b"KGTR":
            trn, p = _parse_track(buf, p, node_end, "<3f", 3)
        elif tag == b"KGRT":
            rot, p = _parse_track(buf, p, node_end, "<4f", 4)
        elif tag == b"KGSC":
            scl, p = _parse_track(buf, p, node_end, "<3f", 3)
        else:
            break
    node = {
        "name": name,
        "objectId": obj_id,
        "parentId": parent_id,
        "flags": flags,
        "trn": trn,
        "rot": rot,
        "scl": scl,
    }
    return node, node_end


def _decode_shading_names(flags: int) -> List[str]:
    return [label for bit, label in SHADING_FLAG_BITS if flags & bit]


def _classify_asset(
    source_path: str,
    seqs: List[Dict[str, Any]],
    attachments: List[Dict[str, Any]],
    collisions: List[Dict[str, Any]],
    cameras: List[Dict[str, Any]],
    triangles: int,
) -> str:
    norm = (source_path or "").replace("\\", "/")
    fname = Path(norm).name.lower()
    if "_portrait" in fname or fname.endswith("portrait.mdx"):
        return "portrait"
    seq_lower = {str(s["name"]).lower() for s in seqs}
    has_stand = any(n.startswith("stand") for n in seq_lower)
    has_walk = any(n.startswith("walk") for n in seq_lower)
    has_attack = any(n.startswith("attack") for n in seq_lower)
    # The imported combat cast includes animated non-heroes. Embedded CAMS
    # and absence of a hero selection sphere do not turn them into portraits.
    if norm.lower().startswith("wave/units/") and (has_walk or has_attack):
        return "boss_unit"
    if collisions and ((has_stand and has_walk and has_attack) or triangles >= 1000):
        return "hero"
    if collisions or (attachments and ("shop" in fname or "altar" in fname or "chest" in fname)):
        return "prop"
    if cameras and not collisions and triangles >= 500:
        return "portrait"
    return "vfx"


def _read_chunks(raw: bytes) -> Tuple[Dict[str, bytes], List[str]]:
    if len(raw) < 12 or raw[:4] != b"MDLX":
        raise MdxParseError("Missing MDLX header magic")

    off = 4
    chunks: Dict[str, bytes] = {}
    chunk_order: List[str] = []
    while off < len(raw):
        if off + 8 > len(raw):
            raise MdxParseError(f"Chunk header truncated at byte {off}")
        tag = raw[off : off + 4].decode("ascii", errors="replace")
        sz = struct.unpack_from("<I", raw, off + 4)[0]
        end = off + 8 + sz
        if end > len(raw):
            raise MdxParseError(f"Chunk {tag} exceeds file bounds ({end} > {len(raw)})")
        chunks[tag] = raw[off + 8 : end]
        chunk_order.append(tag)
        off = end

    if "VERS" not in chunks or len(chunks["VERS"]) != 4:
        raise MdxParseError("Missing or invalid VERS chunk")
    return chunks, chunk_order


def _records(data: bytes, tag: str):
    """Walk records whose inclusive size is stored in the first 4 bytes."""
    cursor = 0
    while cursor < len(data):
        size = int.from_bytes(data[cursor:cursor+4], "little")
        if size < 4 or cursor + size > len(data):
            raise MdxParseError(f"Bad {tag} record at {cursor}")
        yield data[cursor:cursor+size]
        cursor += size


def summarize_mdx(raw: bytes) -> Dict[str, Any]:
    """Read only the browser fields, without expanding geometry and animation tracks."""
    chunks, _ = _read_chunks(raw)
    seqs, textures = chunks.get("SEQS", b""), chunks.get("TEXS", b"")
    if len(seqs) % 132 or len(textures) % 268:
        raise MdxParseError("Incomplete SEQS or TEXS")
    modes = set()
    for mat in _records(chunks.get("MTLS", b""), "MTLS"):
        if mat[12:16] != b"LAYS" or len(mat) < 20:
            raise MdxParseError("Missing MTLS.LAYS")
        for layer in _records(mat[20:], "LAYS"):
            if len(layer) < 28:
                raise MdxParseError("Incomplete material layer")
            modes.add(struct.unpack_from("<I", layer, 4)[0])
    triangles = 0
    for geo in _records(chunks.get("GEOS", b""), "GEOS"):
        offset = 4
        for tag, stride in ((b"VRTX", 12), (b"NRMS", 12), (b"PTYP", 4), (b"PCNT", 4)):
            if geo[offset:offset+4] != tag or offset + 8 > len(geo):
                raise MdxParseError(f"Missing GEOS.{tag.decode()}")
            offset += 8 + struct.unpack_from("<I", geo, offset + 4)[0] * stride
        if geo[offset:offset+4] != b"PVTX" or offset + 8 > len(geo):
            raise MdxParseError("Missing GEOS.PVTX")
        triangles += struct.unpack_from("<I", geo, offset + 4)[0] // 3
    counts = {tag: sum(1 for _ in _records(chunks.get(tag, b""), tag)) for tag in ("PRE2", "PREM", "RIBB")}
    return {
        "triangles": triangles, "emitters": counts["PRE2"] + counts["PREM"], "ribbons": counts["RIBB"],
        "hasFilterMode3": 3 in modes, "materials": [FILTER_MODE_NAMES.get(i, str(i)) for i in sorted(modes)],
        "sequences": [_read_cstr(seqs, i, 80) for i in range(0, len(seqs), 132)],
        "dependencies": [p.replace("\\", "/") for i in range(0, len(textures), 268)
                         if (p := _read_cstr(textures, i + 4, 260))],
    }


def parse_mdx_bytes(raw: bytes, source_path: str = "") -> Dict[str, Any]:
    """Parse a War3 MDX800 binary buffer into a structured dict with full geometry & animation data."""
    chunks, chunk_order = _read_chunks(raw)
    version = struct.unpack("<I", chunks["VERS"])[0]

    # MODL
    modl = chunks.get("MODL", b"")
    if len(modl) < 372:
        raise MdxParseError(f"MODL chunk truncated ({len(modl)} < 372)")
    model_name = _read_cstr(modl, 0, 80)
    anim_file = _read_cstr(modl, 80, 260)
    bounds_radius = float(struct.unpack_from("<f", modl, 340)[0])
    min_extent = list(struct.unpack_from("<3f", modl, 344))
    max_extent = list(struct.unpack_from("<3f", modl, 356))
    blend_time = int(struct.unpack_from("<I", modl, 368)[0])

    # SEQS
    seqs: List[Dict[str, Any]] = []
    sb = chunks.get("SEQS", b"")
    if len(sb) % 132 != 0:
        raise MdxParseError(f"SEQS length {len(sb)} is not a multiple of 132")
    for pos in range(0, len(sb), 132):
        sname = _read_cstr(sb, pos, 80)
        s0, s1 = struct.unpack_from("<2I", sb, pos + 80)
        move_speed = float(struct.unpack_from("<f", sb, pos + 88)[0])
        flags = int(struct.unpack_from("<I", sb, pos + 92)[0])
        rarity = float(struct.unpack_from("<f", sb, pos + 96)[0])
        sync_pt = int(struct.unpack_from("<I", sb, pos + 100)[0])
        s_rad = float(struct.unpack_from("<f", sb, pos + 104)[0])
        s_min = list(struct.unpack_from("<3f", sb, pos + 108))
        s_max = list(struct.unpack_from("<3f", sb, pos + 120))
        seqs.append(
            {
                "name": sname,
                "start": int(s0),
                "end": int(s1),
                "duration": max(0, int(s1) - int(s0)),
                "nonLooping": bool(flags & 1),
                "moveSpeed": move_speed,
                "rarity": rarity,
                "syncPoint": sync_pt,
                "boundsRadius": s_rad,
                "minExtent": s_min,
                "maxExtent": s_max,
            }
        )

    # GLBS
    global_seqs: List[int] = []
    gb_raw = chunks.get("GLBS", b"")
    if len(gb_raw) >= 4:
        global_seqs = list(struct.unpack_from(f"<{len(gb_raw) // 4}I", gb_raw, 0))

    # TEXS
    textures: List[Dict[str, Any]] = []
    tb = chunks.get("TEXS", b"")
    if len(tb) % 268 != 0:
        raise MdxParseError(f"TEXS length {len(tb)} is not a multiple of 268")
    for idx, pos in enumerate(range(0, len(tb), 268)):
        repl_id = int(struct.unpack_from("<I", tb, pos)[0])
        img_path = _read_cstr(tb, pos + 4, 260)
        tflags = int(struct.unpack_from("<I", tb, pos + 264)[0])
        textures.append(
            {
                "id": idx,
                "replaceableId": repl_id,
                "path": img_path,
                "flags": tflags,
                "wrapWidth": bool(tflags & 1),
                "wrapHeight": bool(tflags & 2),
            }
        )

    # MTLS
    materials: List[Dict[str, Any]] = []
    mb = chunks.get("MTLS", b"")
    mpos = 0
    while mpos < len(mb):
        if mpos + 4 > len(mb):
            raise MdxParseError(f"MTLS entry truncated at {mpos}")
        msz = struct.unpack_from("<I", mb, mpos)[0]
        mend = mpos + msz
        if msz < 16 or mend > len(mb):
            raise MdxParseError(f"MTLS entry size invalid: {msz}")
        prio_plane, mflags = struct.unpack_from("<ii", mb, mpos + 4)
        lays_idx = mpos + 12
        if mb[lays_idx : lays_idx + 4] != b"LAYS":
            lays_idx = mb.find(b"LAYS", mpos + 4, mend)
            if lays_idx < 0:
                raise MdxParseError("Material missing LAYS subchunk")
        lcnt = struct.unpack_from("<I", mb, lays_idx + 4)[0]
        lpos = lays_idx + 8
        layers: List[Dict[str, Any]] = []
        for l_idx in range(lcnt):
            lsz = struct.unpack_from("<I", mb, lpos)[0]
            lend = lpos + lsz
            if lsz < 28 or lend > mend:
                raise MdxParseError(f"MTLS layer truncated at {lpos}")
            fmode, sflags, tex_id, tvanim_id, coord_id, static_alpha = struct.unpack_from("<2I2iIf", mb, lpos + 4)
            tpos = lpos + 28
            kmta = None
            kmtf = None
            while tpos + 4 <= lend:
                ttag = mb[tpos : tpos + 4]
                tpos += 4
                if ttag == b"KMTA":
                    kmta, tpos = _parse_track(mb, tpos, lend, "<f", 1)
                elif ttag == b"KMTF":
                    kmtf, tpos = _parse_track(mb, tpos, lend, "<i", 1)
                else:
                    break
            layers.append(
                {
                    "index": l_idx,
                    "filterMode": int(fmode),
                    "filterModeName": FILTER_MODE_NAMES.get(int(fmode), f"Unknown({fmode})"),
                    "shadingFlags": int(sflags),
                    "shadingNames": _decode_shading_names(int(sflags)),
                    "textureId": int(tex_id),
                    "tvertexAnimId": int(tvanim_id),
                    "coordId": int(coord_id),
                    "alpha": float(static_alpha),
                    "kmta": kmta,
                    "kmtf": kmtf,
                }
            )
            lpos = lend
        materials.append(
            {
                "id": len(materials),
                "priorityPlane": int(prio_plane),
                "flags": int(mflags),
                "constantColor": bool(mflags & 1),
                "sortPrimsFarZ": bool(mflags & 16),
                "layers": layers,
            }
        )
        mpos = mend

    # TXAN
    tex_anims: List[Dict[str, Any]] = []
    tab = chunks.get("TXAN", b"")
    tpos = 0
    while tpos < len(tab):
        tasz = struct.unpack_from("<I", tab, tpos)[0]
        taend = tpos + tasz
        if tasz < 4 or taend > len(tab):
            raise MdxParseError(f"TXAN entry invalid at {tpos}")
        p = tpos + 4
        ktat = None
        ktar = None
        ktas = None
        while p + 4 <= taend:
            ttag = tab[p : p + 4]
            p += 4
            if ttag == b"KTAT":
                ktat, p = _parse_track(tab, p, taend, "<3f", 3)
            elif ttag == b"KTAR":
                ktar, p = _parse_track(tab, p, taend, "<4f", 4)
            elif ttag == b"KTAS":
                ktas, p = _parse_track(tab, p, taend, "<3f", 3)
            else:
                break
        tex_anims.append({"id": len(tex_anims), "ktat": ktat, "ktar": ktar, "ktas": ktas})
        tpos = taend

    # GEOS
    geosets: List[Dict[str, Any]] = []
    bounds_errors: List[str] = []
    gb = chunks.get("GEOS", b"")
    gpos = 0
    total_verts = 0
    total_tris = 0
    min_xyz = [float("inf"), float("inf"), float("inf")]
    max_xyz = [float("-inf"), float("-inf"), float("-inf")]

    while gpos < len(gb):
        gsz = struct.unpack_from("<I", gb, gpos)[0]
        gend = gpos + gsz
        if gsz < 16 or gend > len(gb):
            raise MdxParseError(f"GEOS entry invalid at {gpos}")
        p = gpos + 4
        if gb[p : p + 4] != b"VRTX":
            raise MdxParseError("GEOS missing VRTX")
        nv = struct.unpack_from("<I", gb, p + 4)[0]
        verts_bytes = gb[p + 8 : p + 8 + nv * 12]
        verts = list(struct.unpack_from(f"<{nv * 3}f", gb, p + 8)) if nv > 0 else []
        p += 8 + nv * 12

        if gb[p : p + 4] != b"NRMS":
            raise MdxParseError("GEOS missing NRMS")
        nn = struct.unpack_from("<I", gb, p + 4)[0]
        norms_bytes = gb[p + 8 : p + 8 + nn * 12]
        norms = list(struct.unpack_from(f"<{nn * 3}f", gb, p + 8)) if nn > 0 else []
        p += 8 + nn * 12

        if gb[p : p + 4] != b"PTYP":
            raise MdxParseError("GEOS missing PTYP")
        npt = struct.unpack_from("<I", gb, p + 4)[0]
        p += 8 + npt * 4

        if gb[p : p + 4] != b"PCNT":
            raise MdxParseError("GEOS missing PCNT")
        npc = struct.unpack_from("<I", gb, p + 4)[0]
        p += 8 + npc * 4

        if gb[p : p + 4] != b"PVTX":
            raise MdxParseError("GEOS missing PVTX")
        npv = struct.unpack_from("<I", gb, p + 4)[0]
        idx_bytes = gb[p + 8 : p + 8 + npv * 2]
        indices = list(struct.unpack_from(f"<{npv}H", gb, p + 8)) if npv > 0 else []
        p += 8 + npv * 2

        if gb[p : p + 4] != b"GNDX":
            raise MdxParseError("GEOS missing GNDX")
        ngn = struct.unpack_from("<I", gb, p + 4)[0]
        vgroups_bytes = gb[p + 8 : p + 8 + ngn]
        vgroups = list(vgroups_bytes)
        p += 8 + ngn

        if gb[p : p + 4] != b"MTGC":
            raise MdxParseError("GEOS missing MTGC")
        nmg = struct.unpack_from("<I", gb, p + 4)[0]
        mtgc = list(struct.unpack_from(f"<{nmg}I", gb, p + 8)) if nmg > 0 else []
        p += 8 + nmg * 4

        if gb[p : p + 4] != b"MATS":
            raise MdxParseError("GEOS missing MATS")
        nmt = struct.unpack_from("<I", gb, p + 4)[0]
        mats = list(struct.unpack_from(f"<{nmt}I", gb, p + 8)) if nmt > 0 else []
        p += 8 + nmt * 4

        # Unpack matrix groups [[boneId, ...], ...]
        matrix_groups: List[List[int]] = []
        m_cursor = 0
        for gcnt in mtgc:
            matrix_groups.append(mats[m_cursor : m_cursor + gcnt])
            m_cursor += gcnt

        mat_id, sel_group, sel_flags = struct.unpack_from("<3I", gb, p)
        p += 12
        g_rad = float(struct.unpack_from("<f", gb, p)[0])
        g_min = list(struct.unpack_from("<3f", gb, p + 4))
        g_max = list(struct.unpack_from("<3f", gb, p + 16))
        p += 28
        seq_ext_cnt = struct.unpack_from("<I", gb, p)[0]
        p += 4 + seq_ext_cnt * 28

        uv_sets: List[Tuple[bytes, List[float]]] = []
        if p + 8 <= gend and gb[p : p + 4] == b"UVAS":
            nuvas = struct.unpack_from("<I", gb, p + 4)[0]
            p += 8
            for _ in range(nuvas):
                if p + 8 <= gend and gb[p : p + 4] == b"UVBS":
                    nuv = struct.unpack_from("<I", gb, p + 4)[0]
                    ub = gb[p + 8 : p + 8 + nuv * 8]
                    uv = list(struct.unpack_from(f"<{nuv * 2}f", gb, p + 8)) if nuv > 0 else []
                    uv_sets.append((ub, uv))
                    p += 8 + nuv * 8

        # Bounds checks (collect without crashing so audit can report cleanly)
        gi = len(geosets)
        if indices and max(indices) >= nv:
            bounds_errors.append(f"Geoset {gi}: PVTX index {max(indices)} >= vertexCount {nv}")
        if vgroups and nmg > 0 and max(vgroups) >= nmg:
            bounds_errors.append(f"Geoset {gi}: GNDX group {max(vgroups)} >= matrixGroupCount {nmg}")
        if mat_id >= len(materials):
            bounds_errors.append(f"Geoset {gi}: materialId {mat_id} >= materialsCount {len(materials)}")

        for vi in range(0, len(verts), 3):
            vx, vy, vz = verts[vi], verts[vi + 1], verts[vi + 2]
            if vx < min_xyz[0]:
                min_xyz[0] = vx
            if vy < min_xyz[1]:
                min_xyz[1] = vy
            if vz < min_xyz[2]:
                min_xyz[2] = vz
            if vx > max_xyz[0]:
                max_xyz[0] = vx
            if vy > max_xyz[1]:
                max_xyz[1] = vy
            if vz > max_xyz[2]:
                max_xyz[2] = vz

        total_verts += nv
        total_tris += npv // 3
        primary_uv_bytes, primary_uvs = uv_sets[0] if uv_sets else (b"", [])

        geosets.append(
            {
                "id": gi,
                "vertexCount": int(nv),
                "triangleCount": int(npv // 3),
                "materialId": int(mat_id),
                "selectionGroup": int(sel_group),
                "selectionFlags": int(sel_flags),
                "boundsRadius": g_rad,
                "minExtent": g_min,
                "maxExtent": g_max,
                "matrixGroups": matrix_groups,
                "verts": verts,
                "norms": norms,
                "uvs": primary_uvs,
                "indices": indices,
                "vgroups": vgroups,
                "_vertsBytes": verts_bytes,
                "_normsBytes": norms_bytes,
                "_uvsBytes": primary_uv_bytes,
                "_indicesBytes": idx_bytes,
                "_vgroupsBytes": vgroups_bytes,
            }
        )
        gpos = gend

    if not math.isfinite(min_xyz[0]):
        min_xyz = [0.0, 0.0, 0.0]
        max_xyz = [0.0, 0.0, 0.0]

    # GEOA (MDX800 binary: static color is [R,G,B] verbatim; KGAC animated keyframes are [B,G,R] -> [R,G,B])
    geoset_anims: List[Dict[str, Any]] = []
    gab = chunks.get("GEOA", b"")
    gapos = 0
    while gapos < len(gab):
        gasz = struct.unpack_from("<I", gab, gapos)[0]
        gaend = gapos + gasz
        if gasz < 28 or gaend > len(gab):
            raise MdxParseError(f"GEOA entry invalid at {gapos}")
        alpha, gflags, cr, cg, cb, gid = struct.unpack_from("<fI3fI", gab, gapos + 4)
        p = gapos + 28
        kgao = None
        kgac = None
        while p + 4 <= gaend:
            ttag = gab[p : p + 4]
            p += 4
            if ttag == b"KGAO":
                kgao, p = _parse_track(gab, p, gaend, "<f", 1)
            elif ttag == b"KGAC":
                kgac, p = _parse_track(gab, p, gaend, "<3f", 3, reverse_rgb=True)
            else:
                break
        geoset_anims.append(
            {
                "id": len(geoset_anims),
                "geosetId": int(gid),
                "alpha": float(alpha),
                "flags": int(gflags),
                "useColor": bool(gflags & 2),
                "color": [float(cr), float(cg), float(cb)],
                "kgao": kgao,
                "kgac": kgac,
            }
        )
        gapos = gaend

    # Nodes registry indexed by objectId
    nodes_by_id: Dict[int, Dict[str, Any]] = {}

    # BONE
    bones: List[Dict[str, Any]] = []
    bb = chunks.get("BONE", b"")
    bpos = 0
    while bpos < len(bb):
        node, nend = _parse_node(bb, bpos, len(bb))
        if nend + 8 > len(bb):
            raise MdxParseError(f"BONE trailer truncated at {nend}")
        geoset_id, geoset_anim_id = struct.unpack_from("<ii", bb, nend)
        bone = dict(node)
        bone["nodeType"] = "bone"
        bone["geosetId"] = int(geoset_id)
        bone["geosetAnimId"] = int(geoset_anim_id)
        bones.append(bone)
        nodes_by_id[bone["objectId"]] = bone
        bpos = nend + 8

    # HELP (optional helpers)
    helpers: List[Dict[str, Any]] = []
    hb = chunks.get("HELP", b"")
    hpos = 0
    while hpos < len(hb):
        node, nend = _parse_node(hb, hpos, len(hb))
        helper = dict(node)
        helper["nodeType"] = "helper"
        helpers.append(helper)
        nodes_by_id[helper["objectId"]] = helper
        hpos = nend

    # ATCH
    attachments: List[Dict[str, Any]] = []
    ab = chunks.get("ATCH", b"")
    apos = 0
    while apos < len(ab):
        asz = struct.unpack_from("<I", ab, apos)[0]
        aend = apos + asz
        if asz < 100 or aend > len(ab):
            raise MdxParseError(f"ATCH entry invalid at {apos}")
        node, nend = _parse_node(ab, apos + 4, aend)
        apath = _read_cstr(ab, nend, 260) if nend + 260 <= aend else ""
        att_id = int(struct.unpack_from("<i", ab, nend + 260)[0]) if nend + 264 <= aend else len(attachments)
        p = nend + 264
        katv = None
        while p + 4 <= aend:
            ttag = ab[p : p + 4]
            p += 4
            if ttag == b"KATV":
                katv, p = _parse_track(ab, p, aend, "<f", 1)
            else:
                break
        att = dict(node)
        att["nodeType"] = "attachment"
        att["path"] = apath
        att["attachmentId"] = att_id
        att["katv"] = katv
        attachments.append(att)
        nodes_by_id[att["objectId"]] = att
        apos = aend

    # PIVT
    pivots: List[List[float]] = []
    pb_piv = chunks.get("PIVT", b"")
    if len(pb_piv) % 12 != 0:
        raise MdxParseError(f"PIVT length {len(pb_piv)} not a multiple of 12")
    for pos in range(0, len(pb_piv), 12):
        pivots.append(list(struct.unpack_from("<3f", pb_piv, pos)))

    # PRE2 (MDX800 binary: SegmentColor is [R, G, B] verbatim)
    emitters: List[Dict[str, Any]] = []
    peb = chunks.get("PRE2", b"")
    ppos = 0
    while ppos < len(peb):
        psz = struct.unpack_from("<I", peb, ppos)[0]
        pend = ppos + psz
        if psz < 180 or pend > len(peb):
            raise MdxParseError(f"PRE2 entry invalid at {ppos}")
        node, nend = _parse_node(peb, ppos + 4, pend)
        p = nend
        (speed, variation, latitude, gravity, lifespan, emission_rate, length, width) = struct.unpack_from("<8f", peb, p)
        p += 32
        (fmode, rows, cols, head_or_tail, tail_len, time_mid) = struct.unpack_from("<4I2f", peb, p)
        p += 24
        seg_flat = struct.unpack_from("<9f", peb, p)
        seg_colors = [
            [float(seg_flat[0]), float(seg_flat[1]), float(seg_flat[2])],
            [float(seg_flat[3]), float(seg_flat[4]), float(seg_flat[5])],
            [float(seg_flat[6]), float(seg_flat[7]), float(seg_flat[8])],
        ]
        p += 36
        seg_alphas = list(struct.unpack_from("<3B", peb, p))
        p += 3
        seg_scaling = list(struct.unpack_from("<3f", peb, p))
        p += 12
        uv_vals = struct.unpack_from("<12I", peb, p)
        p += 48
        tex_id, squirt, prio_plane, repl_id = struct.unpack_from("<i3I", peb, p)
        p += 16

        tracks: Dict[str, Any] = {}
        while p + 4 <= pend:
            ttag = peb[p : p + 4].decode("ascii", errors="replace")
            p += 4
            if ttag in ("KP2S", "KP2R", "KP2L", "KP2G", "KP2E", "KP2N", "KP2W", "KP2V"):
                tr, p = _parse_track(peb, p, pend, "<f", 1)
                tracks[ttag] = tr
            else:
                break

        em = dict(node)
        em["nodeType"] = "pre2"
        em.update(
            {
                "speed": float(speed),
                "variation": float(variation),
                "latitude": float(latitude),
                "gravity": float(gravity),
                "lifespan": float(lifespan),
                "emissionRate": float(emission_rate),
                "length": float(length),
                "width": float(width),
                "filterMode": int(fmode),
                "filterModeName": PRE2_FILTER_MODE_NAMES.get(int(fmode), f"Unknown({fmode})"),
                "rows": max(1, int(rows)),
                "cols": max(1, int(cols)),
                "headOrTail": int(head_or_tail),
                "tailLength": float(tail_len),
                "time": float(time_mid),
                "segmentColors": seg_colors,
                "segmentAlphas": seg_alphas,
                "segmentScaling": seg_scaling,
                "headUv": list(uv_vals[0:3]),
                "headDecayUv": list(uv_vals[3:6]),
                "tailUv": list(uv_vals[6:9]),
                "tailDecayUv": list(uv_vals[9:12]),
                "textureId": int(tex_id),
                "squirt": bool(squirt),
                "priorityPlane": int(prio_plane),
                "replaceableId": int(repl_id),
                "xyQuad": bool(node["flags"] & 0x100000),
                "modelSpace": bool(node["flags"] & 0x80000),
                "unfogged": bool(node["flags"] & 0x40000),
                "lineEmitter": bool(node["flags"] & 0x20000),
                "sortFarZ": bool(node["flags"] & 0x10000),
                "unshaded": bool(node["flags"] & 0x8000),
                "tracks": tracks,
            }
        )
        emitters.append(em)
        nodes_by_id[em["objectId"]] = em
        ppos = pend

    # RIBB (MDX800 binary: color & KRCO are [R, G, B] verbatim)
    ribbons: List[Dict[str, Any]] = []
    rb = chunks.get("RIBB", b"")
    rpos = 0
    while rpos < len(rb):
        rsz = struct.unpack_from("<I", rb, rpos)[0]
        rend = rpos + rsz
        if rsz < 120 or rend > len(rb):
            raise MdxParseError(f"RIBB entry invalid at {rpos}")
        node, nend = _parse_node(rb, rpos + 4, rend)
        p = nend
        (ha, hb_val, alpha, cr, cg, cb, life, tex_slot, rate, rows, cols, mat_id, grav) = struct.unpack_from(
            "<6ff5If", rb, p
        )
        p += 52
        rtracks: Dict[str, Any] = {}
        while p + 4 <= rend:
            ttag = rb[p : p + 4].decode("ascii", errors="replace")
            p += 4
            if ttag in ("KRHA", "KRHB", "KRAL", "KRVS"):
                tr, p = _parse_track(rb, p, rend, "<f", 1)
                rtracks[ttag] = tr
            elif ttag == "KRTX":
                tr, p = _parse_track(rb, p, rend, "<i", 1)
                rtracks[ttag] = tr
            elif ttag == "KRCO":
                tr, p = _parse_track(rb, p, rend, "<3f", 3)
                rtracks[ttag] = tr
            else:
                break
        rib = dict(node)
        rib["nodeType"] = "ribbon"
        rib.update(
            {
                "heightAbove": float(ha),
                "heightBelow": float(hb_val),
                "alpha": float(alpha),
                "color": [float(cr), float(cg), float(cb)],
                "lifespan": float(life),
                "textureSlot": int(tex_slot),
                "emissionRate": int(rate),
                "rows": max(1, int(rows)),
                "cols": max(1, int(cols)),
                "materialId": int(mat_id),
                "gravity": float(grav),
                "tracks": rtracks,
            }
        )
        ribbons.append(rib)
        nodes_by_id[rib["objectId"]] = rib
        rpos = rend

    # CAMS
    cameras: List[Dict[str, Any]] = []
    cb_raw = chunks.get("CAMS", b"")
    cpos = 0
    while cpos < len(cb_raw):
        csz = struct.unpack_from("<I", cb_raw, cpos)[0]
        cend = cpos + csz
        if csz < 120 or cend > len(cb_raw):
            raise MdxParseError(f"CAMS entry invalid at {cpos}")
        cname = _read_cstr(cb_raw, cpos + 4, 80)
        pos_xyz = list(struct.unpack_from("<3f", cb_raw, cpos + 84))
        fov, far_clip, near_clip = struct.unpack_from("<3f", cb_raw, cpos + 96)
        tgt_xyz = list(struct.unpack_from("<3f", cb_raw, cpos + 108))
        p = cpos + 120
        ctracks: Dict[str, Any] = {}
        while p + 4 <= cend:
            ttag = cb_raw[p : p + 4].decode("ascii", errors="replace")
            p += 4
            if ttag in ("KCTR", "KTTR"):
                tr, p = _parse_track(cb_raw, p, cend, "<3f", 3)
                ctracks[ttag] = tr
            elif ttag == "KCRL":
                tr, p = _parse_track(cb_raw, p, cend, "<f", 1)
                ctracks[ttag] = tr
            else:
                break
        cameras.append(
            {
                "name": cname,
                "position": pos_xyz,
                "target": tgt_xyz,
                "fov": float(fov),
                "fovDeg": float(math.degrees(fov)),
                "nearClip": float(near_clip),
                "farClip": float(far_clip),
                "tracks": ctracks,
            }
        )
        cpos = cend

    # CLID (no outer inclusiveSize per item!)
    collisions: List[Dict[str, Any]] = []
    clb = chunks.get("CLID", b"")
    clpos = 0
    while clpos < len(clb):
        node, nend = _parse_node(clb, clpos, len(clb))
        if nend + 4 > len(clb):
            raise MdxParseError(f"CLID shape truncated at {nend}")
        shape_type = int(struct.unpack_from("<I", clb, nend)[0])
        p = nend + 4
        vert_count = 1 if shape_type == 2 else 2
        if p + vert_count * 12 > len(clb):
            raise MdxParseError(f"CLID verts truncated at {p}")
        cverts: List[List[float]] = []
        for _ in range(vert_count):
            cverts.append(list(struct.unpack_from("<3f", clb, p)))
            p += 12
        radius = 0.0
        if shape_type in (2, 3):
            if p + 4 > len(clb):
                raise MdxParseError(f"CLID radius truncated at {p}")
            radius = float(struct.unpack_from("<f", clb, p)[0])
            p += 4
        col = dict(node)
        col["nodeType"] = "collision"
        col["shapeType"] = shape_type
        col["shapeName"] = COLLISION_SHAPE_NAMES.get(shape_type, f"Shape({shape_type})")
        col["verts"] = cverts
        col["radius"] = radius
        collisions.append(col)
        nodes_by_id[col["objectId"]] = col
        clpos = p

    # Attach pivot to every node & check bone refs in geosets
    max_obj_id = max(nodes_by_id.keys()) if nodes_by_id else -1
    for oid, node in nodes_by_id.items():
        node["pivot"] = pivots[oid] if 0 <= oid < len(pivots) else [0.0, 0.0, 0.0]

    for g in geosets:
        for grp in g["matrixGroups"]:
            for bid in grp:
                if bid not in nodes_by_id:
                    bounds_errors.append(f"Geoset {g['id']}: MATS bone objectId {bid} not found (max={max_obj_id})")

    # FilterMode histogram
    fm_hist: Dict[str, int] = {}
    for m in materials:
        for lyr in m["layers"]:
            k = str(lyr["filterMode"])
            fm_hist[k] = fm_hist.get(k, 0) + 1

    asset_type = _classify_asset(source_path, seqs, attachments, collisions, cameras, total_tris)

    return {
        "sourcePath": source_path.replace("\\", "/"),
        "version": int(version),
        "fileSize": len(raw),
        "chunks": chunk_order,
        "model": {
            "name": model_name,
            "animationFile": anim_file,
            "boundsRadius": bounds_radius,
            "minExtent": min_extent,
            "maxExtent": max_extent,
            "blendTime": blend_time,
        },
        "assetType": asset_type,
        "seqs": seqs,
        "globalSeqs": global_seqs,
        "textures": textures,
        "materials": materials,
        "texAnims": tex_anims,
        "geosets": geosets,
        "geosetAnims": geoset_anims,
        "bones": bones,
        "helpers": helpers,
        "attachments": attachments,
        "pivots": pivots,
        "emitters": emitters,
        "ribbons": ribbons,
        "cameras": cameras,
        "collisions": collisions,
        "nodesById": nodes_by_id,
        "boundsErrors": bounds_errors,
        "stats": {
            "vertices": total_verts,
            "triangles": total_tris,
            "geosets": len(geosets),
            "materials": len(materials),
            "textures": len(textures),
            "bones": len(bones),
            "helpers": len(helpers),
            "emitters": len(emitters),
            "ribbons": len(ribbons),
            "attachments": len(attachments),
            "collisions": len(collisions),
            "cameras": len(cameras),
            "fileSize": len(raw),
            "filterModes": fm_hist,
            "geomMin": min_xyz,
            "geomMax": max_xyz,
            "xSpan": round(max_xyz[0] - min_xyz[0], 2),
            "ySpan": round(max_xyz[1] - min_xyz[1], 2),
            "zSpan": round(max_xyz[2] - min_xyz[2], 2),
        },
    }


def parse_mdx_file(path: Path, resource_root: Optional[Path] = None) -> Dict[str, Any]:
    raw = Path(path).read_bytes()
    rel = str(path)
    if resource_root is not None:
        try:
            rel = Path(path).resolve().relative_to(Path(resource_root).resolve()).as_posix()
        except ValueError:
            rel = Path(path).name
    return parse_mdx_bytes(raw, source_path=rel)


def serialize_for_web(parsed: Dict[str, Any]) -> Dict[str, Any]:
    """Produce a compact JSON-serializable payload with base64 typed arrays for WebGL2."""
    web_geosets: List[Dict[str, Any]] = []
    for g in parsed["geosets"]:
        web_geosets.append(
            {
                "id": g["id"],
                "vertexCount": g["vertexCount"],
                "triangleCount": g["triangleCount"],
                "materialId": g["materialId"],
                "selectionGroup": g["selectionGroup"],
                "selectionFlags": g["selectionFlags"],
                "boundsRadius": g["boundsRadius"],
                "minExtent": g["minExtent"],
                "maxExtent": g["maxExtent"],
                "matrixGroups": g["matrixGroups"],
                "vertsB64": base64.b64encode(g["_vertsBytes"]).decode("ascii"),
                "normsB64": base64.b64encode(g["_normsBytes"]).decode("ascii"),
                "uvsB64": base64.b64encode(g["_uvsBytes"]).decode("ascii"),
                "indicesB64": base64.b64encode(g["_indicesBytes"]).decode("ascii"),
                "vgroupsB64": base64.b64encode(g["_vgroupsBytes"]).decode("ascii"),
            }
        )

    # Flatten nodes ordered by objectId so frontend builds hierarchy in O(N)
    all_nodes = [parsed["nodesById"][k] for k in sorted(parsed["nodesById"].keys())]

    return {
        "sourcePath": parsed["sourcePath"],
        "version": parsed["version"],
        "fileSize": parsed["fileSize"],
        "chunks": parsed["chunks"],
        "model": parsed["model"],
        "assetType": parsed["assetType"],
        "seqs": parsed["seqs"],
        "globalSeqs": parsed["globalSeqs"],
        "textures": parsed["textures"],
        "materials": parsed["materials"],
        "texAnims": parsed["texAnims"],
        "geosets": web_geosets,
        "geosetAnims": parsed["geosetAnims"],
        "bones": parsed["bones"],
        "helpers": parsed["helpers"],
        "attachments": parsed["attachments"],
        "pivots": parsed["pivots"],
        "emitters": parsed["emitters"],
        "ribbons": parsed["ribbons"],
        "cameras": parsed["cameras"],
        "collisions": parsed["collisions"],
        "nodes": all_nodes,
        "boundsErrors": parsed["boundsErrors"],
        "stats": parsed["stats"],
    }
