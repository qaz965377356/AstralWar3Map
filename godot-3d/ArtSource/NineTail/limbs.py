"""Arms, relaxed gracefully open anime hands, asymmetric legs (character's right leg:
white thigh-high stocking with crisp gold cloud cuff + ankle bell; character's left leg:
bare porcelain skin + braided crimson thigh band), and sleek black d'Orsay stiletto heels
with slender ankle straps and golden heart-clasp heel ornaments for NineTail (九尾狐仙) — Refined V2.
Millimetres, Z up, front -Y.
"""
from studio_nt import *


def make_leg_textures():
    u = np.linspace(0.0, 1.0, 1024, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, 2048, dtype=np.float32)[:, None]
    z = 42.0 + 1068.0 * v
    a = tau * (u - 0.5)
    cs = np.cos(a)
    front = np.maximum(cs, 0.0)

    def g(h, b):
        return np.exp(-((z - h) / b) ** 2)

    skin_base = np.array([248, 224, 218], dtype=np.float32)
    stock_lit = np.array([247, 244, 250], dtype=np.float32)
    stock_edge = np.array([202, 196, 218], dtype=np.float32)

    tension = 0.45 * g(558, 44) * (front ** 3) + 0.28 * g(368, 115) * front + 0.34 * g(755, 110) * front
    edge_factor = np.clip(1.0 - np.sqrt(0.18 + 0.82 * (cs ** 2)), 0.0, 1.0)
    stock_rgb = stock_lit + edge_factor[..., None] * (stock_edge - stock_lit)
    stock_rgb = stock_rgb * (1.0 - 0.16 * tension[..., None]) + np.array([250, 226, 224]) * (0.16 * tension[..., None])

    phase = tau * (164.0 * u + 0.45 * np.sin(z * 0.014))
    rows_w = tau * 392.0 * v
    tricot = np.cos(phase + 0.82 * np.sin(rows_w)) * np.sin(rows_w) + 0.30 * np.cos(phase * 2.0)
    fibre = np.sin(phase - 0.54 * np.cos(rows_w * 2.0))
    fleck = np.random.default_rng(6041).normal(0.0, 0.85, tricot.shape).astype(np.float32)
    stock_rgb = stock_rgb + (tricot * 3.8 + fibre * 1.6 + fleck * 1.4)[..., None]

    shoe_ao = 0.15 * np.exp(-((z - 84.0) / 14.0) ** 2)
    stock_rgb = stock_rgb * (1.0 - shoe_ao[..., None])

    is_skin = np.clip((z - 836.0) / 4.2, 0.0, 1.0)
    skin_rgb = skin_base * (1.0 - 0.10 * edge_factor[..., None])
    skin_rgb = skin_rgb * (1.0 - 0.14 * np.exp(-((z - 842.0) / 8.0) ** 2))[..., None]
    skin_rgb = skin_rgb * (1.0 - 0.36 * np.clip((z - 920.0) / 120.0, 0.0, 1.0) ** 1.4)[..., None]

    rgb_r = stock_rgb * (1.0 - is_skin[..., None]) + skin_rgb * is_skin[..., None]

    # Rich antique-gold Ruyi cloud embroidery band right inside stocking cuff (Z=788..835)
    cuff_band = np.exp(-((z - 833.0) / 3.6) ** 2)
    cloud_wave = 813.0 + 12.0 * np.sin(tau * 3.0 * u + 0.65 * np.cos(tau * 6.0 * u))
    cloud_scroll = np.exp(-((z - cloud_wave) / 4.6) ** 2) * np.clip((835.0 - z) / 4.0, 0, 1) * np.clip((z - 784.0) / 6.0, 0, 1)
    gold_mask = np.clip(cuff_band + 0.92 * cloud_scroll, 0.0, 1.0)
    rgb_r = rgb_r * (1.0 - gold_mask[..., None]) + np.array([218, 176, 102], dtype=np.float32) * gold_mask[..., None]

    m_r = paint('white_stocking', np.clip(rgb_r, 0, 255), roughness=0.48, emit=0.06, spec=0.26)
    nt = m_r.node_tree
    bs = nt.nodes['Principled BSDF']

    sock_mask = 1.0 - is_skin
    nx = (0.036 * fibre + 0.009 * fleck) * sock_mask
    ny = (0.028 * tricot) * sock_mask
    normals = np.stack((nx, ny, np.sqrt(np.maximum(0.01, 1.0 - nx * nx - ny * ny))), axis=2) * 0.5 + 0.5
    tex_n = embedded_noncolor(m_r, 'stocking_normal', normals, (-820, -240))
    nmap = nt.nodes.new('ShaderNodeNormalMap')
    nmap.location = (-380, -240)
    nt.links.new(tex_n, nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bs.inputs['Normal'])

    rough = np.clip(
        (0.46 - 0.09 * tension + 0.03 * tricot + 0.012 * fleck) * sock_mask
        + 0.62 * is_skin - 0.18 * gold_mask,
        0.24, 0.70
    )
    mr_data = np.stack((np.ones_like(rough), rough, np.zeros_like(rough)), axis=2)
    tex_r = embedded_noncolor(m_r, 'stocking_roughness', mr_data, (-820, 20))
    sep = nt.nodes.new('ShaderNodeSeparateRGB')
    sep.location = (-380, 20)
    nt.links.new(tex_r, sep.inputs[0])
    nt.links.new(sep.outputs[1], bs.inputs['Roughness'])

    # Character's LEFT bare leg
    rgb_l = np.zeros((2048, 1024, 3), dtype=np.float32) + skin_base
    rgb_l = rgb_l * (1.0 - 0.11 * edge_factor[..., None])
    knee_tint = 0.22 * g(558, 34) * (front ** 2) + 0.14 * g(150, 26)
    rgb_l = rgb_l + knee_tint[..., None] * (np.array([246, 174, 182]) - rgb_l)
    cord_ao = 0.16 * np.exp(-((z - 822.0) / 8.5) ** 2)
    skirt_ao = 0.38 * np.clip((z - 915.0) / 115.0, 0.0, 1.0) ** 1.4
    rgb_l = rgb_l * (1.0 - np.clip(cord_ao + skirt_ao, 0.0, 0.55))[..., None]
    paint('bare_leg_skin', np.clip(rgb_l, 0, 255), roughness=0.62, emit=0.12, spec=0.14)


# Slender arched high-heel foot + continuous ankle/calf/thigh profile (Z=46 .. 1110 mm)
leg_contours = curve([
    (  46.0, 11.5, -120.0, -86.0),
    (  55.0, 18.0, -104.0, -52.0),
    (  68.0, 24.5,  -88.0, -20.0),
    (  80.0, 27.0,  -77.0,  10.0),
    (  94.0, 28.5,  -66.0,  29.0),
    ( 108.0, 27.5,  -52.0,  35.0),
    ( 126.0, 25.5,  -38.0,  34.0),
    ( 146.0, 24.0,  -29.5,  33.0),
    ( 172.0, 25.0,  -28.5,  33.5),
    ( 212.0, 29.0,  -31.5,  40.0),
    ( 285.0, 38.5,  -38.5,  55.0),
    ( 362.0, 46.5,  -43.5,  66.0),
    ( 415.0, 47.0,  -43.5,  64.0),
    ( 486.0, 42.5,  -45.5,  48.5),
    ( 535.0, 44.0,  -50.5,  44.5),
    ( 562.0, 46.5,  -55.5,  45.5),
    ( 592.0, 49.0,  -59.5,  50.5),
    ( 660.0, 58.5,  -66.5,  68.5),
    ( 732.0, 67.5,  -71.5,  79.5),
    ( 822.0, 77.0,  -80.5,  92.5),
    ( 915.0, 81.5,  -86.5,  96.5),
    (1015.0, 78.5,  -83.5,  89.5),
    (1110.0, 68.5,  -73.5,  74.5),
], 8)


def leg_pose(p, s):
    x, y, z = p
    yaw = s * (0.09 if s < 0 else 0.17) * min(1.0, max(0.0, (480.0 - z) / 280.0))
    t = min(1.0, z / 1060.0)
    offset_x = 92.0 - 4.0 * t - 8.0 * gauss(z - 560.0, 160.0) + (5.0 if s > 0 else 0.0) * (1.0 - t)
    shift_y = (1.0 - t) * (10.0 if s > 0 else -5.0)
    return V((s * offset_x + x * cos(yaw) - y * sin(yaw), x * sin(yaw) + y * cos(yaw) + shift_y, z))


def leg_section_pt(a, q, s):
    z, w, ant, post = q
    sn, cs = sin(a), cos(a)
    outer = sn * s
    calf = 3.0 * gauss(z - 375.0 + 18.0 * outer, 66.0) + 3.2 * gauss(z - 705.0, 82.0)
    malleolus = 2.2 * gauss(z - 146.0 + 6.0 * outer, 11.0) * (outer ** 6)
    tendon = 1.4 * gauss(z - 156.0, 24.0) * (max(0.0, -cs) ** 9)
    knee_cap = (4.0 * gauss(z - 556.0, 20.0) - 1.1 * gauss(z - 526.0, 11.0)) * (max(cs, 0.0) ** 5)
    d = (post - ant) * 0.5
    return V(((w + calf + malleolus) * sn, (post + ant) * 0.5 - d * cs + tendon - knee_cap, z))


def build_legs_and_ornaments():
    make_leg_textures()

    for s in (-1, 1):
        n = 128
        rows, maps = [], []
        for q in leg_contours:
            rows.append([leg_section_pt(tau * (i / n - 0.5), q, s) for i in range(n + 1)])
            maps.append([(i / n, 0.002 + 0.996 * (q.x - 46.0) / 1064.0) for i in range(n + 1)])
        sheet('white_stocking' if s < 0 else 'bare_leg_skin', rows, maps, False)
        finish(
            '16 Right leg white thigh-high stocking' if s < 0 else '17 Left leg bare porcelain skin',
            lambda p, s=s: leg_pose(p, s)
        )

    # Right leg (s=-1): 3D gold cloud stocking cuff + crimson ankle ribbon & mini golden bell
    q_cuff = interp(leg_contours, 834.0)
    cuff_ring = [leg_section_pt(tau * (i / 128.0 - 0.5), q_cuff, -1) for i in range(129)]
    cuff_out = [p + V((p.x, p.y, 0)).normalized() * 1.6 for p in cuff_ring]
    trace('gold_bright', cuff_out, 2.3, 8)
    swirl_pts = []
    for i in range(55):
        t = i / 54.0
        ang = -0.95 + 1.95 * t
        zc = 815.0 + 13.5 * sin(t * 2.5 * pi)
        p = leg_section_pt(ang, interp(leg_contours, zc), -1)
        swirl_pts.append(p + V((p.x, p.y, 0)).normalized() * 2.4)
    trace('gold_bright', swirl_pts, [1.1 + 1.9 * sin(pi * i / 54.0) for i in range(55)], 8)

    # Right ankle crimson strap accent & tiny golden bell on outer-front ankle (matches Ref-Front & Turnaround!)
    q_ank = interp(leg_contours, 134.0)
    ank_ring = [leg_section_pt(tau * (i / 96.0 - 0.5), q_ank, -1) for i in range(97)]
    ank_out = [p + V((p.x, p.y, 0)).normalized() * 2.2 for p in ank_ring]
    trace('crimson_cord', ank_out, 2.2, 8)
    bell_p = leg_section_pt(-0.92, q_ank, -1) + V((-11.0, -4.0, -3.0))
    golden_bell(bell_p, radius=8.2, axis=(-0.6, -0.2, -0.78), mount_dir=(0.6, 0.2, 0.78))
    finish('18 Right stocking gold cuff and ankle bell', lambda p: leg_pose(p, -1))

    # Left leg (s=+1): braided crimson thigh cord + outer sakura
    q_band = interp(leg_contours, 822.0)
    for strand_i in range(2):
        braid = []
        for i in range(145):
            t = i / 144.0
            a = tau * (t - 0.5)
            z_b = 822.0 + 2.8 * sin(16.0 * tau * t + pi * strand_i)
            p = leg_section_pt(a, interp(leg_contours, z_b), 1)
            nrm = V((p.x, p.y, 0)).normalized()
            rad_off = 3.0 + 1.4 * cos(16.0 * tau * t + pi * strand_i)
            braid.append(p + nrm * rad_off)
        trace('crimson_cord' if strand_i == 0 else 'crimson_deep', braid, 3.1, 8)
    outer_p = leg_section_pt(1.38, q_band, 1)
    outer_n = V((outer_p.x, outer_p.y, 0)).normalized()
    sakura_flower(outer_p + outer_n * 4.8, normal=outer_n, up_hint=(0, 0, 1), radius=15.5,
                  layers=1, outer_k='sakura_mid', inner_k='sakura_light', core_k='gold_bright')
    finish('19 Left braided crimson thigh band and sakura', lambda p: leg_pose(p, 1))


# ---------------------------------------------------------------------------
# 20 & 21: Sleek low-vamp black stiletto heels with slender ankle straps & gold heart clasps
# ---------------------------------------------------------------------------
def build_high_heels():
    half_sole = curve([
        (-13.0, -180.0,  2.0),
        (  0.0, -189.0,  3.5),
        ( 13.0, -180.0,  2.0),
        ( 28.0, -158.0,  0.0),
        ( 35.0, -126.0,  0.0),
        ( 33.5,  -96.0,  0.0),
        ( 29.0,  -70.0, 12.0),
        ( 25.0,  -44.0, 32.0),
        ( 23.0,  -16.0, 54.0),
        ( 24.0,   14.0, 72.0),
        ( 22.0,   36.0, 76.0),
        ( 15.0,   49.0, 76.0),
        (  0.0,   54.0, 76.0),
        (-15.0,   49.0, 76.0),
    ], 9)[9:-9]
    half_n = len(half_sole) - 1
    n_tot = half_n * 2
    outline = list(reversed([V((-q.x, q.y, q.z)) for q in half_sole[1:]])) + half_sole
    angles = [tau * (j / n_tot - 0.5) for j in range(n_tot + 1)]

    def perim(offset, h):
        rr = []
        for j, (x, y, z) in enumerate(outline):
            d = outline[(j + 1) % n_tot] - outline[(j - 1) % n_tot]
            nrm = V((d.y, -d.x, 0)).normalized()
            rr.append(V((x, y, max(0.0, z) + h)) + offset * nrm)
        return rr

    for s in (-1, 1):
        # 1) Delicate thin outsole & high arched shank (forefoot pad at exact Z=0)
        sole_rows = [perim(o, h) for o, h in [(-0.4, 0.0), (0.4, 0.8), (0.8, 3.8), (0.4, 7.0), (-0.4, 7.8)]]
        grid('shoe_sole', sole_rows, False)
        # Watertight curved sole underside collapsing laterally to the arched centreline (never pokes instep!)
        grid('shoe_sole', [
            [V((p.x * k, p.y, p.z)) for p in sole_rows[0]]
            for k in (1.0, 0.60, 0.24, 0.002)
        ], False, True)

        # 2) Slender curved stiletto heel (Z=0.0 -> Z=78.0, cleanly landing on Z=0!)
        def heel_ring(rx, ry, cy, z):
            return [V((rx * sin(a), cy - ry * cos(a), z)) for a in angles]

        heel_profile = [
            ( 5.5,  5.8, 33.5,  0.0),
            ( 5.8,  6.2, 33.5,  4.0),
            ( 6.0,  6.6, 33.0, 18.0),
            ( 7.6,  8.5, 31.5, 38.0),
            (11.5, 13.0, 29.5, 58.0),
            (19.0, 20.5, 27.5, 75.0),
            (22.0, 23.0, 26.5, 80.0),
        ]
        grid('shoe_lacquer', [heel_ring(*hp) for hp in heel_profile], False)
        grid('shoe_sole', [heel_ring(5.5 * k, 5.8 * k, 33.5, 0.0) for k in (1.0, 0.4, 0.01)], False, True)
        trace('gold_bright', heel_ring(6.0, 6.4, 33.5, 4.5), 0.72, 6)

        # 3) Sleek low-cut glossy pump upper (low vamp exposing elegant instep, sculpted heel counter!)
        rim = []
        for a in angles:
            front_w = max(0.0, cos(a))
            back_w = max(0.0, -cos(a))
            side_w = sin(a) ** 2
            # Low graceful dip over forefoot & midfoot arch, tall sculpted counter at rear heel (Z~124)
            z_rim = 82.0 - 22.0 * (front_w ** 1.2) - 8.0 * side_w + 44.0 * (back_w ** 1.8)
            z_rim = max(50.0, z_rim)
            p_foot = leg_section_pt(a, interp(leg_contours, z_rim), s)
            rim.append(p_foot + V((2.6 * sin(a), -2.6 * cos(a), 0.0)))

        bands = [perim(-0.2, 7.0), perim(0.2, 11.5)]
        for fac, base_h, extra_h, trav in [
            (0.12, 16.0, 4.5, 0.06),
            (0.26, 22.0, 7.0, 0.16),
            (0.44, 28.0, 8.0, 0.32),
            (0.64, 34.0, 6.0, 0.54),
            (0.82, 40.0, 3.0, 0.76),
            (0.95, 44.0, 1.0, 0.92),
        ]:
            row = []
            for j, (p, q) in enumerate(zip(perim(-0.4, 0.0), rim)):
                a = angles[j]
                front_w = max(0.0, cos(a))
                x = p.x * (1.0 - fac) + q.x * fac
                y = p.y * (1.0 - trav) + q.y * trav
                z = p.z + base_h + extra_h * (front_w ** 2)
                z += (q.z - z) * (trav ** 1.32)
                z -= (front_w ** 1.8) * (10.0 * gauss(trav - 0.36, 0.25))
                row.append(V((x, y, z)))
            bands.append(row)
        bands.append(rim)
        upper_surf = list(zip(*(curve(col, 4) for col in zip(*bands))))
        grid('shoe_lacquer', upper_surf, False)

        def lining_ring(d, dz):
            return [p + V((d * sin(a), -d * cos(a), dz)) for p, a in zip(rim, angles)]

        grid('shoe_lining', [lining_ring(0.0, 0.0), lining_ring(-1.8, -0.6), lining_ring(-3.0, -4.5)], False)
        trace('shoe_lacquer', rim, 1.35, 8)
        trace('gold_bright', lining_ring(0.45, 0.55), 0.72, 6)

        # 4) Slender black lacquer ankle strap with tiny gold side buckle (matches Turnaround.png!)
        q_strap = interp(leg_contours, 132.0)
        strap_lo = []
        strap_hi = []
        for i in range(97):
            a = tau * (i / 96.0 - 0.5)
            z_off = -5.0 * cos(a)  # dips slightly gracefully across front ankle
            p_lo = leg_section_pt(a, interp(leg_contours, 128.0 + z_off), s)
            p_hi = leg_section_pt(a, interp(leg_contours, 136.0 + z_off), s)
            nrm = V((p_lo.x, p_lo.y, 0)).normalized()
            strap_lo.append(p_lo + nrm * 2.4)
            strap_hi.append(p_hi + nrm * 2.4)
        strip('shoe_lacquer', [strap_lo, strap_hi])
        trace('gold_bright', strap_hi, 0.55, 6)
        # Side gold mini buckle
        bk_p = leg_section_pt(s * 1.45, q_strap, s)
        bk_n = V((bk_p.x, bk_p.y, 0)).normalized()
        beads('gold_bright', bk_p + bk_n * 3.4, 2.8)

        # 5) Signature golden heart-shaped hollow filigree clasp on rear heel counter (Ref-Back!)
        hc = V((0.0, 42.5, 118.0))
        heart_pts = []
        for i in range(49):
            t = tau * i / 48.0
            hx = 12.2 * (sin(t) ** 3)
            hz = 9.2 * cos(t) - 3.6 * cos(2 * t) - 1.7 * cos(3 * t) - 0.8 * cos(4 * t)
            hy = 4.2 - 0.012 * hx * hx
            heart_pts.append(hc + V((hx, hy, hz)))
        trace('gold_bright', heart_pts, 1.65, 8)
        beads('gold_bright', hc + V((0, 5.0, -10.2)), 2.4)

        finish(
            '20 Right black stiletto heel with gold heart clasp' if s < 0 else '21 Left black stiletto heel with gold heart clasp',
            lambda p, s=s: leg_pose(p, s)
        )


# ---------------------------------------------------------------------------
# 22 & 23: Graceful arms and relaxed open five-finger anime hands
# ---------------------------------------------------------------------------
def _remesh_hand(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.data.remesh_voxel_size = 0.00095
    obj.data.use_remesh_preserve_volume = True
    bpy.ops.object.voxel_remesh()
    sm = obj.modifiers.new('SmoothHand', 'SMOOTH')
    sm.iterations = 6
    sm.factor = 0.72
    bpy.ops.object.modifier_apply(modifier=sm.name)
    m = obj.data
    m.materials.clear()
    m.materials.append(palette['skin_warm'])
    for poly in m.polygons:
        poly.use_smooth = True
    uv = m.uv_layers.new(name='HandUV')
    uv.data.foreach_set('uv', [
        q for l in m.loops for q in (m.vertices[l.vertex_index].co.x + 0.5, m.vertices[l.vertex_index].co.z - 0.5)
    ])
    obj.select_set(False)


def build_arms_and_hands():
    nails_list = []

    for s in (-1, 1):
        shoulder = V((s * 144.0, 2.0, 1500.0))
        elbow = V((s * 204.0, 6.0, 1296.0))
        wrist = V((s * 270.0, -14.0, 1052.0))

        down_ax = V((s * 0.20, -0.14, -0.969)).normalized()
        arm_pts = [
            V((s * 124.0, 4.0, 1522.0)),
            shoulder,
            shoulder.lerp(elbow, 0.50),
            elbow,
            elbow.lerp(wrist, 0.50),
            elbow.lerp(wrist, 0.88),
            wrist,
            wrist + down_ax * 10.0,
        ]
        arm_rs = [33.5, 34.5, 30.0, 26.5, 24.5, 19.8, 18.4, 17.5]
        path('skin_warm', arm_pts, arm_rs, 28, flat=0.88, steps=6, ref=(0, -1, 0))
        finish('22 Right arm' if s < 0 else '23 Left arm')

        palm_in = V((-s * 0.88, -0.44, -0.17)).normalized()
        palm_in = (palm_in - down_ax * palm_in.dot(down_ax)).normalized()
        lat_ax = down_ax.cross(palm_in).normalized()
        if lat_ax.y > 0:
            lat_ax = -lat_ax

        def H(d_down, d_lat, d_in=0.0):
            return wrist + down_ax * d_down + lat_ax * d_lat + palm_in * d_in

        palm_spine = [
            H(-6.0, 0.0, 0.0),
            H(14.0, 1.0, 1.5),
            H(36.0, 2.0, 2.5),
            H(56.0, 1.5, 2.0),
            H(68.0, 0.0, 1.0),
        ]
        path('skin_warm', palm_spine, [18.0, 20.0, 22.5, 22.0, 13.5], 22, flat=0.52, steps=5, ref=palm_in)
        ball('skin_warm', H(28.0, 14.0, 5.5), (11.5, 13.5, 17.5), 16, 12)

        finger_specs = [
            ( 18.5,  7.5, 64.0, 6.0, 13.5),
            (  6.0,  2.0, 70.0, 6.2, 17.0),
            ( -6.5, -3.5, 65.0, 5.8, 19.0),
            (-18.0, -9.5, 52.0, 5.0, 20.0),
        ]
        for lat0, spread, flen, r0, curl in finger_specs:
            f_pts = [
                H(56.0, lat0, 1.0),
                H(56.0 + flen * 0.34, lat0 + spread * 0.35, 3.0 + curl * 0.16),
                H(56.0 + flen * 0.68, lat0 + spread * 0.72, 4.0 + curl * 0.56),
                H(56.0 + flen * 0.94, lat0 + spread * 1.00, 3.5 + curl * 0.96),
                H(56.0 + flen * 1.00, lat0 + spread * 1.06, 2.5 + curl * 1.10),
            ]
            f_rs = [r0 * 1.12, r0 * 0.96, r0 * 0.82, r0 * 0.68, r0 * 0.50]
            path('skin_warm', f_pts, f_rs, 14, steps=5, ref=palm_in)
            ball('skin_warm', f_pts[-1], (r0 * 0.52, r0 * 0.52, r0 * 0.52), 12, 8)
            nails_list.append((f_pts[-2] - palm_in * (r0 * 0.55), f_pts[-1] - palm_in * (r0 * 0.40), r0 * 0.56, palm_in))

        thumb_pts = [
            H(18.0, 14.0, 3.0),
            H(34.0, 26.0, 7.5),
            H(54.0, 33.0, 11.5),
            H(72.0, 34.0, 15.0),
            H(82.0, 31.0, 17.5),
        ]
        path('skin_warm', thumb_pts, [10.0, 8.8, 7.4, 6.2, 5.0], 14, steps=5, ref=palm_in)
        ball('skin_warm', thumb_pts[-1], (5.2, 5.2, 5.2), 12, 8)
        nails_list.append((thumb_pts[-2] + lat_ax * 3.6, thumb_pts[-1] + lat_ax * 3.0, 3.8, lat_ax))

        hand_obj = finish('24 Right graceful hand' if s < 0 else '25 Left graceful hand')
        _remesh_hand(hand_obj)

    for p_a, p_b, nr, ref_n in nails_list:
        path('nail_pink', [p_a, p_b], [nr, nr * 0.80], 10, flat=0.45, ref=ref_n)
    finish('26 Soft pink fingernails')


def build_limbs():
    build_legs_and_ornaments()
    build_high_heels()
    build_arms_and_hands()
