"""Head, gentle anime facial features, violet eyes, sculpted sakura-black fox ears
and twin-bell sakura hair for NineTail (九尾狐仙) — Refined V2.
Lengths in millimetres, Blender Z up, front -Y.
"""
from studio_nt import *

CHIN = 1624.0

# Cranium & gentle oval-tapered jaw sections: (z, lateral_rx, sagittal_ry, center_y)
skull = curve([
    (1624.0, 0.45, 0.55, -70.0),
    (1626.2, 6.2,  7.2,  -64.5),
    (1632.0, 17.5, 22.0, -52.5),
    (1640.5, 32.0, 41.0, -36.5),
    (1652.0, 48.0, 58.5, -21.5),
    (1664.0, 59.0, 70.5, -11.5),
    (1678.0, 67.0, 81.0, -4.0),
    (1694.0, 72.5, 88.0,  0.5),
    (1712.0, 76.0, 92.5,  3.5),
    (1734.0, 79.0, 94.5,  5.0),
    (1762.0, 81.5, 95.5,  7.5),
    (1784.0, 80.5, 96.0,  9.5),
    (1808.0, 71.0, 85.5, 11.5),
    (1828.0, 53.0, 67.0, 12.5),
    (1842.0, 30.5, 38.5, 14.5),
    (1847.5, 0.4,  0.4,  15.5),
], 10)


def face_surface(x, z):
    """Continuous anime face surface with soft cheeks, dainty nose and gentle smile."""
    _, w, b, cy = interp(skull, z)
    a = abs(x)
    f = sqrt(max(0.0, 1.0 - (x / max(0.2, w)) ** 2))
    y = cy - b * f
    y -= 4.4 * gauss(a - 46.0, 23.0) * gauss(z - 1684.0, 24.0)
    y += 1.6 * gauss(a - 39.0, 24.0) * gauss(z - 1707.0, 12.0)
    y -= 5.2 * gauss(a - 39.0, 25.0) * gauss(z - 1706.0, 11.0)
    y -= 3.4 * gauss(a - 38.0, 26.0) * gauss(z - 1726.0, 13.0)
    y -= 5.0 * gauss(a, 8.0) * gauss(z - 1696.0, 23.0) + 8.6 * gauss(a, 7.5) * gauss(z - 1680.5, 6.4)
    y -= 1.5 * gauss(a - 6.0, 5.4) * gauss(z - 1678.0, 4.6)
    y -= 4.0 * gauss(a, 16.5) * gauss(z - 1656.5, 8.5) + 2.2 * gauss(a - 4.0, 7.5) * gauss(z - 1657.0, 2.7)
    y -= 2.5 * gauss(a, 9.5) * gauss(z - 1651.5, 3.0) + 2.1 * gauss(a, 10.5) * gauss(z - 1636.0, 7.5)
    return y


def make_face_texture():
    """Bake 1536x1536 warm porcelain face complexion with sakura blush and soft smile."""
    v, u = np.mgrid[0:1:1536j, -1:1:1536j]
    z = CHIN + v * 224.0
    w = np.interp(z, [p.x for p in skull], [p.y for p in skull])
    x = np.abs(u) * w

    def spot(ax, az, sx, sz):
        return np.exp(-((x - ax) / sx) ** 2 - ((z - az) / sz) ** 2)

    rgb = np.zeros((*z.shape, 3), dtype=np.float32) + np.array([248, 225, 220], dtype=np.float32)

    def wash(mask, col):
        rgb[:] += np.clip(mask, 0.0, 1.0)[..., None] * (np.array(col, dtype=np.float32) - rgb)

    wash(0.28 * spot(0, 1688, 46, 52), [254, 244, 241])
    wash(0.38 * spot(48, 1683, 22, 14) + 0.16 * spot(54, 1696, 15, 8), [247, 150, 174])
    wash(0.26 * spot(47, 1718, 26, 8) + 0.18 * spot(33, 1700, 20, 6), [212, 134, 166])
    wash(0.15 * spot(0, 1678, 6.4, 7.2) + 0.10 * spot(0, 1690, 2.6, 15), [232, 150, 162])
    wash(0.52 * spot(0, 1677.5, 0.58, 1.7), [160, 96, 112])
    wash(0.88 * spot(0.5, 1680.5, 0.65, 1.4), [255, 255, 255])
    smile_z = 1655.0 + 0.016 * np.minimum(x, 12.0) ** 2
    lip_mask = np.exp(-((x / 10.6) ** 2) - ((z - smile_z) / 2.7) ** 2)
    wash(0.44 * lip_mask + 0.18 * spot(0, 1652.8, 6.8, 2.1), [232, 124, 148])
    wash(0.76 * spot(0, 1653.4, 2.0, 0.55), [255, 248, 250])
    wash(0.42 * spot(50, 1687, 1.2, 1.5), [255, 250, 252])
    wash(0.20 * spot(37, 1720, 24, 4.2), [196, 126, 150])
    wash(0.16 * np.clip((z - 1724) / 24.0, 0, 1) * np.clip((1808 - z) / 48.0, 0, 1), [220, 174, 194])
    wash(0.30 * np.abs(u) ** 8, [228, 172, 182])

    paint('face_porcelain', rgb, roughness=0.68, emit=0.18, spec=0.11)


def make_iris_texture():
    """Bake 1024x1024 luminous lavender-violet star iris matching Ref-Front."""
    v, u = np.mgrid[-1:1:1024j, -1:1:1024j]
    d = np.hypot(u, v)
    a = np.arctan2(v, u)
    fib = 0.94 + 0.07 * np.sin(42 * a + d * 10) + 0.09 * np.cos(68 * a - 5 * d) + 0.04 * np.sin(22 * a)
    lower_glow = np.clip(0.58 - 0.92 * v, 0.0, 1.0) * np.clip((1.0 - d) * 6.5, 0.0, 1.0) * fib
    rgb = np.zeros((*d.shape, 3), dtype=np.float32) + np.array([64, 36, 92], dtype=np.float32)
    rgb += lower_glow[..., None] * np.array([158, 118, 182], dtype=np.float32)

    def add(m, c):
        rgb[:] += m[..., None] * np.array(c, dtype=np.float32)

    add(np.exp(-((d - 0.64) / 0.14) ** 2) * np.maximum(0.0, -v + 0.06) * fib, [90, 68, 100])
    add(np.exp(-((u) / 0.44) ** 2 - ((v + 0.56) / 0.14) ** 2), [98, 76, 112])
    add(np.exp(-((d - 0.44) / 0.065) ** 2) * np.maximum(0.0, 0.45 - v), [70, 38, 86])
    limbal = np.clip((d - 0.80) / 0.18, 0.0, 1.0)
    rgb[:] = rgb * (1.0 - 0.56 * limbal[..., None]) + np.array([36, 20, 54]) * (0.56 * limbal[..., None])
    pupil = np.clip((0.265 - np.hypot(u * 1.06, v * 0.92)) * 22.0, 0.0, 1.0)
    rgb[:] = rgb * (1.0 - 0.78 * pupil[..., None]) + np.array([34, 18, 52]) * (0.78 * pupil[..., None])
    for _ in range(28):
        ang = -pi * (0.08 + 0.84 * rng.random())
        rad = rng.uniform(0.36, 0.76)
        add(np.exp(-((u - rad * cos(ang)) / 0.026) ** 2 - ((v - rad * sin(ang)) / 0.042) ** 2),
            [80, 64, 94])

    paint('violet_iris', np.clip(rgb, 26, 255), roughness=0.58, emit=0.31, spec=0.26)
    ramp('sclera', [
        (0.0, 'ead0de'), (0.16, 'fcf2f8'), (0.50, 'ffffff'),
        (0.80, 'eee6f4'), (0.95, 'c2acc8'), (1.0, '8e7296')
    ], gloss=0.68, glow=0.22)
    ramp('eyeliner_soft', [
        (0.0, '381e36'), (0.35, '2a1428'), (0.72, '522848'), (1.0, '6d385a')
    ], gloss=0.66, glow=0.09)


def build_face():
    make_face_texture()
    rows, uv = [], []
    for z, w, b, cy in skull:
        rr, tx = [], []
        for j in range(241):
            a = (j / 240.0 - 0.5) * tau
            x = w * sin(a)
            y = face_surface(x, z) if cos(a) >= 0.0 else cy - b * cos(a)
            rr.append((x, y, z))
            tx.append((0.5 + 0.4995 * sin(a), 0.002 + 0.996 * (z - CHIN) / 224.0))
        rows.append(rr)
        uv.append(tx)
    sheet('face_porcelain', rows, uv, False)

    for s in (-1, 1):
        ball('skin_warm', (s * 78.0, 2.0, 1696.0), (10.5, 13.5, 21.0), 22, 16)
        ball('skin_blush', (s * 81.5, -4.5, 1696.0), (6.5, 9.0, 13.0), 16, 12)
        path('skin_warm', [
            (s * 79.0, -10.0, 1680.0), (s * 85.0, -12.0, 1694.0),
            (s * 86.0, -7.0, 1713.0), (s * 76.5, -8.5, 1710.0)
        ], [1.8, 3.2, 3.0, 1.5])

    obj = finish('01 Gentle anime face and porcelain complexion')
    mesh = obj.data
    mesh.use_auto_smooth = True
    normals = []
    for vert in mesh.vertices:
        x, y, z = vert.co * 1000.0
        blend = 0.88 * gauss(z - 1695.0, 78.0) * min(1.0, max(0.0, (-y - 8.0) / 34.0))
        guide = V((x * 0.44, y - 24.0, (z - 1724.0) * 0.36)).normalized()
        normals.append(vert.normal.lerp(guide, blend).normalized())
    mesh.normals_split_custom_set_from_vertices(normals)

    make_iris_texture()
    eye_contour = curve([
        (17.2, 1702.6, 1702.7),
        (21.5, 1700.6, 1707.4),
        (27.5, 1698.2, 1712.6),
        (34.5, 1697.0, 1716.4),
        (41.5, 1697.2, 1717.6),
        (48.5, 1698.6, 1717.2),
        (54.5, 1701.2, 1715.6),
        (59.0, 1705.2, 1713.6),
        (61.8, 1710.2, 1710.4),
    ], 9)

    for s in (-1, 1):
        def pt(x, z, d=0.0):
            return V((s * x, face_surface(x, z) - d, z))

        def ocular(x, z, d):
            _, lo, hi = interp(eye_contour, x)
            return pt(x, z, d + 0.026 * max(0.0, (hi - z) * (z - lo)))

        s_rows = [[ocular(x, lo + (hi - lo) * i / 18.0, 0.50) for i in range(19)] for x, lo, hi in eye_contour]
        strip('sclera', s_rows, flip=s > 0)

        i_rows, i_uv = [], []
        cx, cz, rx, rz = 39.2, 1706.8, 14.0, 14.0
        for i in range(81):
            u = -0.999 + 1.998 * i / 80.0
            x = cx + rx * u
            _, lo, hi = interp(eye_contour, x)
            r = rz * sqrt(max(0.0, 1.0 - u * u))
            lo_c = max(lo, cz - r)
            hi_c = min(hi, cz + r)
            if hi_c <= lo_c + 0.05:
                continue
            zs = [lo_c + (hi_c - lo_c) * j / 25.0 for j in range(26)]
            i_rows.append([ocular(x, z, 0.80) for z in zs])
            i_uv.append([(0.5 + 0.5 * u, 0.5 + (z - cz) / (2.0 * rz)) for z in zs])
        sheet('violet_iris', i_rows, i_uv, False, s > 0)

        for gx, gz, gw, gh in [
            (cx + 7.8, cz + 4.4, 2.85, 2.15),
            (cx + 4.2, cz + 6.6, 0.90, 0.85),
            (cx - 7.4, cz - 4.4, 1.70, 1.30),
            (cx - 2.6, cz - 6.2, 0.85, 0.68),
        ]:
            ball('eye_white_glint', ocular(gx, gz, 1.28), (gw, 0.65, gh), 18, 12)

        def lip_pt(x, z, d=0.52):
            return V((s * x, face_surface(x, z) - d, z))

        smile = curve([
            (0.0, 1654.6), (2.8, 1655.0), (6.2, 1655.8), (9.2, 1656.9), (11.2, 1658.0)
        ], 8)
        trace('lip_line', [lip_pt(p.x, p.y, 0.52) for p in smile],
              [0.14 + 0.42 * sin(pi * i / (len(smile) - 1)) for i in range(len(smile))], 8)
        trace('lip_rose', [lip_pt(p.x, p.y - 0.55, 0.42) for p in smile[:-3]],
              [0.10 + 0.34 * sin(pi * i / (len(smile) - 4)) for i in range(len(smile) - 3)], 6)

        ribbon = curve([
            (16.4, 1702.4, 1702.6),
            (22.0, 1706.6, 1709.6),
            (31.5, 1713.0, 1717.0),
            (42.0, 1716.6, 1720.8),
            (51.5, 1716.2, 1720.2),
            (59.0, 1713.6, 1717.0),
            (65.5, 1712.4, 1714.6),
            (70.5, 1713.4, 1713.6),
        ], 10)
        e_rows = []
        for x, lo, hi in ribbon:
            ax = min(59.0, x)
            e_rows.append([
                (s * x, face_surface(ax, z) - 1.32 - max(0.0, x - 53.0) * 0.24, z)
                for z in (lo + (hi - lo) * j / 8.0 for j in range(9))
            ])
        strip('eyeliner_soft', e_rows, flip=s > 0)
        trace('liner_plum', [r[0] for r in e_rows], 0.34)

        def draw_line(k, coords, widths, d=0.95):
            pts = curve(coords, 9)
            ws = curve([(w, 0) for w in widths], 9)
            trace(k, [pt(x, z, d) for x, z in pts], [w.x for w in ws], 8)

        draw_line('lip_rose', [(19, 1709.8), (32, 1719.0), (47, 1722.8), (59, 1720.0)], [0.06, 0.46, 0.48, 0.05])
        draw_line('liner_plum', [(23, 1700.0), (34, 1697.0), (45, 1697.4), (54, 1700.8), (61, 1709.6)],
                  [0.04, 0.30, 0.28, 0.34, 0.44])
        draw_line('brow_pink', [(16.5, 1730.2), (32.0, 1735.4), (48.5, 1735.2), (62.5, 1730.4)],
                  [0.18, 0.88, 0.92, 0.12], d=1.12)

        for lx, lz, dx, dz, rad in [
            (46, 1719.0, 8.5, 5.2, 1.05),
            (53, 1717.8, 9.2, 4.4, 0.82),
            (59, 1715.8, 9.5, 2.8, 0.72),
            (63, 1713.8, 8.0, 1.4, 0.56),
            (31, 1697.2, 0.8, -1.9, 0.36),
            (41, 1697.0, 0.9, -2.2, 0.38),
            (50, 1698.8, 1.6, -2.0, 0.36),
            (56, 1702.4, 2.2, -1.4, 0.32),
        ]:
            p0 = pt(lx, lz, 2.15)
            path('liner_plum',
                 [p0, p0 + V((s * dx * 0.55, -0.9, dz * 0.42)), p0 + V((s * dx, -1.8, dz))],
                 [rad, rad * 0.52, 0.015], 7)

    finish('02 Violet irises sclera lashes brows and gentle smile')


# ---------------------------------------------------------------------------
# Silky sakura-pink hair textures (harmonised warm pastel palette, no dark purple clash)
# ---------------------------------------------------------------------------
def make_hair_textures():
    v, u = np.mgrid[0:1:1024j, 0:1:512j]
    a = tau * (u + 0.015 * np.sin(7 * v + 6 * u) + 0.008 * np.cos(14 * u - 5 * v))
    grain = 1.0 + 0.052 * np.cos(3 * a + 0.4) + 0.044 * np.sin(7 * a) + 0.032 * np.cos(15 * a) + 0.018 * np.sin(34 * a)
    edge = 0.80 + 0.20 * (np.sin(u * pi) ** 0.32)
    shade = 0.84 + 0.16 * (np.sin(v * pi) ** 0.58)
    glint = 0.68 + 0.24 * np.cos(8 * a) + 0.28 * np.sin(17 * a + 1.2) + 0.15 * np.sin(29 * a)
    var = 0.020 * np.cos(7 * a) + 0.014 * np.sin(16 * a) + 0.012 * np.cos(30 * a)
    spark = np.exp(-((v - 0.52 + var) / 0.052) ** 2)

    specs = [
        ('hair_bang',  [234, 198, 218], [34, 28, 36], [10, -4, 8]),
        ('hair_sweep', [226, 188, 212], [32, 26, 36], [8, -4, 10]),
        ('hair_light', [242, 212, 230], [28, 24, 30], [8, -2, 8]),
        ('hair_fall',  [224, 186, 210], [32, 26, 36], [-8, -14, 6]),
        ('hair_under', [206, 166, 194], [22, 18, 26], [-10, -14, 4]),
    ]
    for k, base, halo, tint in specs:
        field = (grain * edge * shade)[..., None] * np.array(base, dtype=np.float32)
        field += ((0.24 + 0.82 * glint) * spark * edge)[..., None] * np.array(halo, dtype=np.float32)
        field += (np.exp(-((u - 0.26) / 0.14) ** 2) * edge)[..., None] * np.array([10, 8, 12])
        field += (np.exp(-((u - 0.78) / 0.12) ** 2) * edge)[..., None] * np.array([-8, -10, -4])
        field += np.clip((0.24 - v) / 0.24, 0.0, 1.0)[..., None] * np.array(tint, dtype=np.float32)
        paint(k, np.clip(field, 60, 255), roughness=0.46, emit=0.12, spec=0.18)


def make_fox_ear_texture():
    """Bake graceful sakura-pink -> smoky-rose -> charcoal-black fox ear fur."""
    v, u = np.mgrid[0:1:512j, 0:1:512j]
    fur = (
        0.95 + 0.045 * np.sin(140 * u + 8 * np.sin(14 * v))
        + 0.032 * np.cos(250 * u - 10 * v)
        + np.random.default_rng(7711).normal(0, 0.014, u.shape)
    )
    # Soft gradient: sakura pink base -> warm rose mid -> rich charcoal top 26%
    t_mid = np.clip((v - 0.30) / 0.36, 0.0, 1.0)
    t_black = np.clip((v - 0.64) / 0.26, 0.0, 1.0) ** 1.25
    col_base = np.array([234, 196, 218], dtype=np.float32)
    col_mid = np.array([216, 166, 192], dtype=np.float32)
    col_tip = np.array([34, 24, 34], dtype=np.float32)
    rgb = col_base + t_mid[..., None] * (col_mid - col_base)
    rgb = rgb + t_black[..., None] * (col_tip - rgb)
    rim = 1.0 - 0.12 * np.abs(2 * u - 1) ** 3
    rgb = rgb * (fur * rim)[..., None]
    paint('fox_ear_coat', np.clip(rgb, 18, 255), roughness=0.66, emit=0.07, spec=0.10)


def build_scalp():
    """Subtle tucked-in cranium cap (stays strictly beneath hair dome — zero crown poke-through!)."""
    rows = []
    for j in range(44):
        row = []
        for i in range(128):
            a = i * tau / 128.0
            b = (1.10 + 0.52 * (1.0 - cos(a))) * (1.0 - j * 0.998 / 43.0)
            row.append((86.0 * sin(a) * sin(b), 10.0 - 94.0 * cos(a) * sin(b), 1746.0 + 96.0 * cos(b)))
        rows.append(row)
    grid('hair_shadow', rows, cap=True)
    finish('03 Scalp foundation cap')


def build_fox_ears():
    """Refined curved fox ears with natural charcoal-black furry tips and soft layered white inner fluff."""
    make_fox_ear_texture()

    for s in (-1, 1):
        base = V((s * 44.0, -2.0, 1820.0))
        up_ax = V((s * 0.25, -0.06, 0.966)).normalized()
        out_ax = V((s * 0.96, 0.14, -0.24)).normalized()
        fwd_ax = out_ax.cross(up_ax).normalized()
        if fwd_ax.y > 0:
            fwd_ax = -fwd_ax
        out_ax = up_ax.cross(fwd_ax).normalized() * s

        ear_h = 148.0
        outer_rows, outer_uv = [], []
        inner_rows = []
        nv, nu = 38, 34
        for i in range(nv + 1):
            t = i / nv
            # Graceful leaf-like fox-ear contour: plump lower cheek, S-curved taper to sleek tip
            half_w = 35.5 * (0.58 + 0.68 * sin(pi * (t ** 0.68))) * (1.0 - t ** 1.55) + 1.2
            depth_back = 25.0 * sin(pi * (t ** 0.72)) * (1.0 - 0.55 * t) + 2.5
            cup_front = 14.5 * sin(pi * (t ** 0.82)) * (1.0 - 0.68 * t)
            # Subtle graceful S-curve bend outward then slightly back at tip
            bend_x = s * (8.5 * sin(pi * (t ** 0.85)) - 4.0 * (t ** 2.2))
            bend_y = 7.5 * (t ** 1.7) - 3.0 * sin(pi * t)
            center_t = base + up_ax * (ear_h * t) + out_ax * bend_x + fwd_ax * (-bend_y)

            o_row, o_tx, i_row = [], [], []
            for j in range(nu + 1):
                u = j / nu
                ang = (u - 0.5) * pi
                lx = half_w * sin(ang)
                ly_back = -depth_back * cos(ang)
                ly_front = -cup_front * (cos(ang) ** 1.35) + 4.5 * (1.0 - cos(ang))
                o_row.append(center_t + out_ax * lx + fwd_ax * ly_back)
                o_tx.append((0.02 + 0.96 * u, 0.01 + 0.98 * t))
                i_row.append(center_t + out_ax * (lx * 0.86) + fwd_ax * (ly_front - 3.2))
            outer_rows.append(o_row)
            outer_uv.append(o_tx)
            inner_rows.append(i_row)

        sheet('fox_ear_coat', outer_rows, outer_uv, False, flip=s < 0)
        strip('ear_inner_pink', inner_rows, flip=s > 0)

        # Seamless soft rolled ear rims (no hard black wire outline!)
        for edge_idx, side_flip in [(0, s > 0), (nu, s < 0)]:
            rim_a = [r[edge_idx] for r in outer_rows]
            rim_b = [r[edge_idx] for r in inner_rows]
            linepair('fox_ear_coat', rim_a, rim_b, 8, bulge=0.0, flip=side_flip)

        # Fine silky layered white inner ear fur strands sweeping gracefully inward-upward
        tuft_specs = [
            # (start_t, side_u, len_mm, width_mm, lift_fwd, sweep_in, key)
            (0.05,  0.66, 54.0, 9.0,  7.5, -0.58, 'fur_white'),
            (0.08,  0.34, 62.0, 9.5,  9.0, -0.34, 'fur_white'),
            (0.07, -0.62, 54.0, 9.0,  7.5,  0.56, 'fur_white'),
            (0.11, -0.28, 64.0, 9.5,  9.5,  0.28, 'fur_white'),
            (0.15,  0.00, 62.0, 8.8,  9.5,  0.02, 'fur_white'),
            (0.18,  0.74, 48.0, 8.2,  6.5, -0.64, 'fur_silver'),
            (0.20, -0.70, 48.0, 8.2,  6.5,  0.62, 'fur_white'),
            (0.24,  0.46, 52.0, 8.0,  7.8, -0.44, 'fur_white'),
            (0.26, -0.44, 52.0, 8.0,  7.8,  0.42, 'fur_white'),
            (0.32,  0.18, 48.0, 7.5,  7.5, -0.18, 'fur_white'),
            (0.34, -0.18, 46.0, 7.5,  7.2,  0.18, 'fur_silver'),
            (0.40,  0.54, 40.0, 6.8,  6.0, -0.48, 'fur_white'),
            (0.42, -0.50, 38.0, 6.8,  5.8,  0.46, 'fur_white'),
            (0.48,  0.22, 36.0, 6.2,  5.5, -0.22, 'fur_white'),
            (0.50, -0.22, 34.0, 6.0,  5.2,  0.22, 'fur_white'),
            (0.58,  0.06, 28.0, 5.2,  4.4, -0.06, 'fur_white'),
            # Outer-base fluffy fur tufts blending ear base softly into sakura hair
            (0.08,  0.90, 42.0, 8.5,  2.5, -0.78, 'fur_white'),
            (0.22,  0.86, 36.0, 7.5,  2.0, -0.68, 'fur_white'),
            (0.12, -0.88, 38.0, 8.0,  2.8,  0.74, 'fur_white'),
        ]
        for t0, su, L, W, lf, sw_in, fk in tuft_specs:
            h_w = 32.0 * (0.58 + 0.68 * sin(pi * (t0 ** 0.68))) * (1.0 - t0 ** 1.55)
            p0 = base + up_ax * (ear_h * t0) + out_ax * (su * h_w) + fwd_ax * 3.0
            dir_v = (up_ax * 0.80 + out_ax * (sw_in * 0.56) + fwd_ax * 0.24).normalized()
            pts = [
                p0,
                p0 + dir_v * (L * 0.36) + fwd_ax * (lf * 0.52),
                p0 + dir_v * (L * 0.72) + fwd_ax * (lf * 0.75) + up_ax * (L * 0.10),
                p0 + dir_v * L + fwd_ax * (lf * 0.32) + up_ax * (L * 0.16),
            ]
            clump = curve(pts, 5)
            ws = [W * (0.24 + 0.76 * sin(pi * (k / (len(clump) - 1)) ** 0.70)) * (1.0 - (k / (len(clump) - 1)) ** 1.9) + 0.18
                  for k in range(len(clump))]
            sweep(fk, clump, ws, 10, flat=0.40, ref=fwd_ax)

        # Soft sakura hair collar blending ear roots into crown
        for k in range(4):
            ang = -0.9 + 1.8 * k / 3.0
            r0 = base + out_ax * (22.0 * sin(ang)) + fwd_ax * (-14.0 * cos(ang)) + up_ax * (-6.0)
            path('hair_light', [r0, r0 + up_ax * 14.0 + fwd_ax * (-6.0), r0 + up_ax * 26.0 + fwd_ax * (-2.0)],
                 [5.0, 4.2, 0.3], 8, flat=0.55)

    finish('04 Sakura-black fox ears with plush white inner fur')


# ---------------------------------------------------------------------------
# Front hair: airy bangs above eyes, full soft curving sidelocks & outward wisps
# ---------------------------------------------------------------------------
def fringe_lock(s, control, key='hair_bang', cant=None, volume=2.6, stroke=0.22):
    line = curve(control, 10)
    rows, uv = [], []
    for j, (x, z, d, w) in enumerate(line):
        cross = min(1.0, abs(x) * 0.016)
        roll = min(1.0, abs(x) * 0.014) if cant is None else cant
        rr, tx = [], []
        for i in range(21):
            u = i / 10.0 - 1.0
            span = max(0.08, w) * u
            xx = x + span
            crown = volume * min(1.0, w * 0.12) * (1.0 - u * u)
            depth = d + span * roll * 0.55 * cross - crown
            rr.append(V((s * xx, depth, z)))
            vv = 0.50 + (z - 1775.0 - 0.004 * xx * xx) / 210.0
            tx.append((0.004 + 0.992 * i / 20.0, min(0.994, max(0.006, vv))))
        rows.append(rr)
        uv.append(tx)
    sheet(key, rows, uv, False, flip=s > 0)
    if stroke > 0:
        for idx in (0, 20):
            trace('hair_shadow', [r[idx] for r in rows],
                  [stroke * (0.16 + 0.84 * sin(pi * k / (len(rows) - 1)) ** 0.6) for k in range(len(rows))], 5)
    return rows


def sweep_lock(points, widths, key, side_vec, thickness=4.5, twist=0.0, edge_ink=True):
    axis = V(side_vec).normalized()
    line = curve(points, 8)
    ws = curve([(r, 0) for r in widths], 8)
    rows, uv = [], []
    for i, (p, w) in enumerate(zip(line, ws)):
        t = i / (len(line) - 1)
        tan = (line[min(len(line) - 1, i + 1)] - line[max(0, i - 1)]).normalized()
        a = axis - tan * tan.dot(axis)
        if a.length < 1e-4:
            a = tan.orthogonal()
        axis = a.normalized()
        x_ax = axis * cos(twist * t) + tan.cross(axis) * sin(twist * t)
        n_ax = tan.cross(x_ax).normalized()
        rr, tx = [], []
        for j in range(19):
            u = j / 9.0 - 1.0
            bow = thickness * (1.0 - u * u) * min(1.0, max(0.02, 0.14 * w.x))
            rr.append(p + x_ax * (max(0.06, w.x) * u) + n_ax * bow)
            tx.append((0.005 + 0.990 * j / 18.0, min(0.994, max(0.006, 0.52 + (p.z - 1520.0) / 680.0))))
        rows.append(rr)
        uv.append(tx)
    sheet(key, rows, uv, False, True)
    if edge_ink:
        for j in (0, 18):
            trace('hair_shadow', [r[j] for r in rows],
                  [0.04 + 0.22 * sin(pi * i / (len(rows) - 1)) ** 0.55 for i in range(len(rows))], 5)


def build_front_hair():
    # Airy feathered center bangs ending cleanly at brow/upper-lash level (never obstructing violet eyes!)
    center_specs = [
        (1,  [(0, 1852, -70, 1.8), (1.0, 1816, -96, 10.5), (1.8, 1776, -104, 10.0),
              (1.0, 1744, -104, 6.2), (0.0, 1716, -101, 0.5)], 'hair_bang'),
        (-1, [(1, 1852, -70, 1.5), (12.0, 1816, -94, 9.5), (16.5, 1776, -102, 9.0),
              (15.0, 1744, -102, 5.4), (11.5, 1720, -99, 0.45)], 'hair_light'),
        (1,  [(1, 1852, -70, 1.5), (13.5, 1814, -94, 9.5), (18.5, 1774, -102, 8.8),
              (17.0, 1744, -102, 5.2), (13.5, 1718, -99, 0.45)], 'hair_bang'),
    ]
    for s, ctrl, k in center_specs:
        fringe_lock(s, ctrl, k, cant=0.25, volume=2.6)

    for s in (-1, 1):
        # Mid-brow airy lock curving softly toward outer brow
        fringe_lock(s, [
            (2.0, 1852, -68, 2.2), (25.0, 1820, -88, 12.5), (36.5, 1778, -97, 12.2),
            (37.0, 1746, -98, 7.6), (33.5, 1722, -95, 0.55)
        ], 'hair_sweep', cant=0.40, volume=2.6)
        # Outer-brow lock framing eye outer corner (widened slightly to seal temple seam cleanly)
        fringe_lock(s, [
            (2.5, 1851, -66, 2.4), (40.0, 1822, -82, 16.5), (56.0, 1778, -89, 17.0),
            (62.0, 1740, -88, 13.0), (61.0, 1710, -84, 1.2)
        ], 'hair_bang', cant=0.58, volume=2.8)
        # Delicate wispy bangs softly grazing forehead
        for idx, (ox, oz, d0) in enumerate([(7.5, 1722, -103), (24.5, 1725, -100), (45.0, 1721, -93)]):
            path('hair_light' if idx % 2 else 'hair_bang', [
                (s * 2, -78, 1842), (s * ox * 0.72, d0 - 1.5, 1788),
                (s * ox, d0 - 2.0, 1752), (s * (ox - 2.0), d0 + 0.5, oz)
            ], [0.12, 0.95, 0.78, 0.08], 6, steps=8)

        # Lush curving face-framing sidelocks (broad ribbon face oriented toward front-oblique!)
        sweep_lock([
            (s * 10, -48, 1852), (s * 54, -56, 1822), (s * 76, -54, 1766),
            (s * 82, -62, 1704), (s * 78, -68, 1646), (s * 68, -72, 1594),
            (s * 56, -70, 1546), (s * 48, -64, 1510)
        ], [3.5, 14.0, 17.5, 16.5, 14.5, 11.5, 7.0, 0.4], 'hair_light', (1.0, 0.42 * s, 0.0), 4.6, -0.22 * s)

        # Secondary fuller framing lock layering cleanly behind cheek lock
        sweep_lock([
            (s * 12, -28, 1853), (s * 64, -34, 1820), (s * 94, -34, 1756),
            (s * 100, -38, 1688), (s * 100, -40, 1618), (s * 94, -34, 1554),
            (s * 82, -26, 1500)
        ], [4.0, 17.0, 20.5, 19.5, 17.0, 12.5, 0.5], 'hair_sweep', (1.0, 0.65 * s, 0.0), 5.0, -0.15 * s)

        # Signature fluffy outward-flaring sakura wing wisps at ear level (clear, iconic Ref-Front silhouette!)
        for wi, (z_end, x_end, y_end, rw) in enumerate([
            (1660, 148, -16, 14.0),
            (1686, 154,  -6, 12.0),
            (1628, 138, -20, 11.0),
        ]):
            sweep_lock([
                (s * 74, -22 + wi * 8, 1776),
                (s * 98, -22 + wi * 7, 1720),
                (s * (120 + wi * 4), -20 + wi * 5, 1688 - wi * 10),
                (s * x_end, y_end, z_end),
            ], [5.0, rw, rw * 0.78, 0.3], 'hair_light' if wi != 2 else 'hair_bang',
               (0, -s, 0), 4.0, 0.20 * s)

        # Full seamless combed crown dome wrapping cleanly over top & temples (zero scalp exposure!)
        for ci in range(7):
            tf = ci / 6.0
            sweep_lock([
                (s * 0.5, -52 + 104 * tf, 1856 - 2 * tf),
                (s * 44,  -48 + 104 * tf, 1844 - 3 * tf),
                (s * 84,  -34 + 98 * tf,  1800 - 3 * tf),
                (s * 98,  -16 + 90 * tf,  1732),
                (s * 106,  10 + 78 * tf,  1646),
                (s * 116,  44 + 60 * tf,  1546),
            ], [3.5, 16.0, 19.5, 19.5, 18.0, 5.0], 'hair_sweep' if ci % 2 else 'hair_light',
               (0, -s, 0), 5.0, 0.12 * s)

    finish('05 Airy sakura bangs soft curving sidelocks and temple wisps')


# ---------------------------------------------------------------------------
# Back hair: seamless crown cascade + higher lush twin puffs + large twin bells & knots
# + clear temple red knots, bells & crimson cords
# ---------------------------------------------------------------------------
def build_back_hair_and_ornaments():
    for s in (-1, 1):
        # Seamless rear crown & voluminous cascade converging cleanly into twin puffs (Z=1460) & bell-ties (Z=1335)
        for i in range(13):
            t = i / 12.0  # 0 = center parting, 1 = outer side
            x_top = s * (2.0 + 78.0 * t)
            y_top = 18.0 + 52.0 * (1.0 - 0.62 * t)
            # Lush voluminous twin puffy bundles centred around Z=1455 (clearly above waist!)
            x_bulge = s * (68.0 + 114.0 * t)
            y_bulge = 138.0 + 36.0 * sin(pi * t) - 18.0 * t
            # Tightened neck of each twin hair tie at Z=1336, X=+-134, Y=+140
            x_tie = s * (132.0 + 18.0 * (t - 0.5))
            y_tie = 138.0 + 10.0 * sin(pi * t)

            pts = [
                (s * 0.6,  8.0 - 16.0 * t, 1856.0),
                (x_top * 0.58, y_top * 0.78 + 8.0, 1834.0),
                (x_top * 1.02, y_top + 40.0, 1768.0),
                (x_top * 1.16 + s * 14, y_top + 66.0, 1668.0),
                (x_bulge * 0.94, y_bulge - 4.0, 1564.0),
                (x_bulge * 1.08, y_bulge + 14.0, 1468.0),
                (x_bulge * 1.00, y_bulge + 8.0, 1396.0),
                (x_tie, y_tie, 1334.0),
            ]
            key = 'hair_light' if i in (2, 6, 10) else ('hair_fall' if i % 2 else 'hair_sweep')
            sweep_lock(pts, [4.0, 15.0, 18.0, 20.0, 24.0, 27.0, 22.0, 12.0],
                       key, (-1.0, s * 0.45 * t, 0.0), thickness=6.6, twist=0.20 * s * t)

        # Harmonised inner sakura backing (no dark contrast!)
        for i in range(6):
            t = i / 5.0
            pts = [
                (s * (6 + 52 * t), 44.0, 1832.0),
                (s * (32 + 76 * t), 94.0, 1700.0),
                (s * (64 + 86 * t), 120.0, 1545.0),
                (s * (92 + 52 * t), 126.0, 1425.0),
                (s * (124 + 14 * t), 130.0, 1336.0),
            ]
            sweep_lock(pts, [5.0, 17.0, 22.0, 21.0, 11.0], 'hair_under', (-1.0, 0.22 * s, 0.0), 5.6, 0.0, False)

        # Delicate central parting strands hanging gracefully above the back jade jewel
        for ci in range(3):
            cx = s * (6.0 + ci * 12.0)
            pts = [
                (s * 0.8, 20.0, 1855.0),
                (cx * 0.85, 86.0, 1785.0),
                (cx * 1.05, 118.0, 1660.0),
                (cx * 1.12, 124.0, 1530.0),
                (cx * 1.18, 120.0, 1445.0 - ci * 16.0),
                (cx * 0.96, 114.0, 1392.0 - ci * 18.0),
            ]
            sweep_lock(pts, [3.0, 9.5, 11.0, 10.5, 6.8, 0.4], 'hair_light' if ci == 0 else 'hair_fall',
                       (-1.0, 0.0, 0.0), 4.2)

        # Volumetric puff core inside each twin loop
        ball('hair_under', V((s * 130.0, 138.0, 1456.0)), (56.0, 42.0, 74.0), 28, 18)

        # Flared twin wide tassel-hair tails cascading cleanly below the giant golden bells (Z=1334 -> Z=1158)
        tie_c = V((s * 134.0, 138.0, 1334.0))
        tail_dir = V((s * 0.40, 0.14, -0.905)).normalized()
        t1 = tail_dir.orthogonal().normalized()
        t2 = tail_dir.cross(t1).normalized()
        loft('hair_under', [
            (1332.0, 20.0, 18.0, s * 134.0, 138.0),
            (1276.0, 32.0, 26.0, s * 158.0, 146.0),
            (1206.0, 40.0, 32.0, s * 188.0, 156.0),
            (1168.0, 36.0, 28.0, s * 204.0, 162.0),
        ], 32)
        for k in range(16):
            ang = tau * k / 16.0
            rad_dir = t1 * cos(ang) + t2 * sin(ang)
            pts = []
            for st in range(6):
                ft = st / 5.0
                r_out = 16.0 + 27.0 * (ft ** 0.78) + 3.5 * sin(ft * pi)
                curl_in = -5.0 * (ft ** 3)
                pts.append(tie_c + tail_dir * (182.0 * ft) + rad_dir * (r_out + curl_in))
            sw_key = 'hair_light' if k % 3 == 0 else ('hair_bang' if k % 3 == 1 else 'hair_fall')
            sweep_lock(pts, [6.0, 9.5, 11.2, 12.0, 10.0, 2.0], sw_key,
                       rad_dir.cross(tail_dir), thickness=3.8, edge_ink=(k % 2 == 0))

    finish('06 Back sakura cascade and elevated twin-gathered hair tails')

    # Ornaments: prominent back twin large golden bells + bold red auspicious knots + clear temple bells & cords
    for s in (-1, 1):
        # Back twin large antique gold bell (radius=32mm!) at Z=1336, clearly visible in rear & side!
        bell_pos = V((s * 138.0, 164.0, 1336.0))
        golden_bell(bell_pos, radius=32.0, axis=(s * 0.28, 0.26, -0.92), mount_dir=(-s * 0.24, -0.22, 0.94))
        tie_ring = [
            V((s * 134.0 + 28.0 * cos(tau * i / 36), 138.0 + 26.0 * sin(tau * i / 36), 1336.0))
            for i in range(36)
        ]
        closed('crimson_cord', tie_ring, 4.6, 10)
        chinese_knot(bell_pos + V((s * 10.0, 30.0, -4.0)),
                     normal=(s * 0.26, 0.96, -0.06), up_hint=(0, 0, 1),
                     scale=34.0, cord_r=3.8, k='crimson_cord')

        # Temple crimson bow & golden bell pushed clear of cheek hair so clearly visible in Ref-Front & Ref-Back!
        temple_c = V((s * 106.0, -18.0, 1718.0))
        chinese_knot(temple_c, normal=(s * 0.72, -0.66, 0.20), up_hint=(0, 0, 1),
                     scale=24.0, cord_r=2.8, k='crimson_cord')
        ebell_c = V((s * 124.0, -32.0, 1636.0))
        path('crimson_cord', [temple_c, temple_c.lerp(ebell_c, 0.5) + V((s * 4, -5, 0)), ebell_c + V((0, 0, 18))],
             [2.4, 2.2, 2.2], 8)
        golden_bell(ebell_c, radius=16.5, axis=(s * 0.14, -0.1, -0.98), mount_dir=(-s * 0.14, 0.1, 0.98))

        # Two flowing crimson temple cords sweeping cleanly outward over shoulders
        c1_pts = [
            ebell_c + V((0, 0, -16)),
            V((s * 144.0, -26.0, 1582.0)),
            V((s * 176.0, -16.0, 1528.0)),
            V((s * 212.0, -6.0, 1474.0)),
        ]
        path('crimson_cord', c1_pts, [2.2, 2.0, 1.9, 1.7], 8)
        beads('gold_bright', c1_pts[1], 4.8)
        tassel(c1_pts[-1], length=32.0, spread=6.8, axis=(s * 0.36, 0.08, -0.93), k='crimson_tassel')

        c2_pts = [
            temple_c + V((s * 8, -8, -8)),
            V((s * 130.0, -48.0, 1656.0)),
            V((s * 148.0, -48.0, 1588.0)),
            V((s * 164.0, -42.0, 1524.0)),
        ]
        path('crimson_cord', c2_pts, [2.0, 1.9, 1.8, 1.6], 8)
        beads('gold_bright', c2_pts[2], 4.2)
        tassel(c2_pts[-1], length=26.0, spread=5.8, axis=(s * 0.22, -0.06, -0.97), k='crimson_tassel')

    finish('07 Hair bells crimson auspicious knots and temple cords')


def build_head():
    make_hair_textures()
    build_face()
    build_scalp()
    build_fox_ears()
    build_front_hair()
    build_back_hair_and_ornaments()
