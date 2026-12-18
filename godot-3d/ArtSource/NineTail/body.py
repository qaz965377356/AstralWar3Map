"""Torso with sakura chest mark, lotus-petal bodice, sweeping wide sakura-print furisode
sleeves, high crimson obi & 3-layer skirt, graceful S-curved crimson-gold floral streamers,
and lush snow-white giant fox tail for NineTail (九尾狐仙) — Refined V2.
Millimetres, Z up, front -Y.
"""
from studio_nt import *


def _draw_sakura_motif(rgb, u, v, cx, cy, rad, petal_col, core_col):
    du = u - cx
    dv = v - cy
    r = np.hypot(du, dv)
    ang = np.arctan2(dv, du)
    petal_r = rad * (0.42 + 0.58 * (np.abs(np.cos(2.5 * ang)) ** 0.55)) * (
        1.0 - 0.16 * np.exp(-((np.sin(5.0 * ang) / 0.28) ** 2))
    )
    mask = np.clip((petal_r - r) / (rad * 0.085), 0.0, 1.0)
    core = np.clip((rad * 0.24 - r) / (rad * 0.075), 0.0, 1.0)
    rgb[:] = rgb * (1.0 - mask[..., None]) + np.array(petal_col, dtype=np.float32) * mask[..., None]
    rgb[:] = rgb * (1.0 - core[..., None]) + np.array(core_col, dtype=np.float32) * core[..., None]


def make_body_textures():
    # 1) Torso porcelain skin with subtle cleavage & delicate sakura chest mark
    v, u = np.mgrid[0:1:1024j, 0:1:1024j]
    z = 1110.0 + v * 548.0
    ang = (u - 0.5) * tau
    rgb = np.zeros((*z.shape, 3), dtype=np.float32) + np.array([248, 224, 218], dtype=np.float32)

    def wash(m, c):
        rgb[:] += np.clip(m, 0.0, 1.0)[..., None] * (np.array(c, dtype=np.float32) - rgb)

    front = np.maximum(0.0, np.cos(ang))
    wash(0.24 * np.exp(-((z - 1515.0) / 48.0) ** 2) * (front ** 1.5), [254, 240, 236])
    wash(0.24 * np.exp(-((z - 1448.0) / 34.0) ** 2) * np.exp(-((ang / 0.46) ** 2)), [246, 178, 184])
    wash(0.32 * np.exp(-((z - 1418.0) / 36.0) ** 2) * np.exp(-((ang / 0.085) ** 2)), [210, 146, 156])
    wash(0.18 * np.exp(-((z - 1556.0) / 14.0) ** 2) * np.exp(-((np.abs(ang) - 0.36) / 0.25) ** 2), [226, 172, 178])
    # Dainty five-petal sakura chest mark (Z ~ 1492)
    du = (u - 0.5) * 2.4
    dv = (z - 1492.0) / 548.0 * 3.3
    r = np.hypot(du, dv)
    a = np.arctan2(dv, du)
    pr = 0.052 * (0.45 + 0.55 * (np.abs(np.cos(2.5 * a)) ** 0.52))
    mark = np.clip((pr - r) / 0.008, 0.0, 1.0)
    wash(0.76 * mark, [218, 96, 128])
    wash(0.85 * np.clip((0.014 - r) / 0.005, 0.0, 1.0), [250, 206, 156])
    paint('skin_torso', np.clip(rgb, 0, 255), roughness=0.64, emit=0.14, spec=0.13)

    # 2) Kimono sakura brocade (crisp ivory -> blush pink gradient + gold cloud scrolls + vivid sakura)
    v, u = np.mgrid[0:1:1024j, 0:1:1024j]
    top_col = np.array([250, 244, 247], dtype=np.float32)
    mid_col = np.array([242, 220, 232], dtype=np.float32)
    hem_col = np.array([224, 172, 200], dtype=np.float32)
    t1 = np.clip((1.0 - v) / 0.65, 0.0, 1.0)
    t2 = np.clip((0.48 - v) / 0.48, 0.0, 1.0) ** 1.2
    rgb = top_col + t1[..., None] * (mid_col - top_col) + t2[..., None] * (hem_col - mid_col)
    weave = (np.sin(240 * u + 180 * v) * np.cos(190 * u - 260 * v) * 2.4)
    rgb += weave[..., None]
    # Delicate gold-taupe cloud ribbons & blossoms across lower half
    wave1 = np.sin(tau * (2.2 * u + 0.32 * np.sin(tau * 2.0 * v)))
    cloud_band = np.exp(-((v - (0.36 + 0.08 * wave1)) / 0.020) ** 2)
    cloud_band += 0.90 * np.exp(-((v - (0.19 + 0.07 * np.cos(tau * 2.8 * u))) / 0.018) ** 2)
    gold_col = np.array([212, 176, 118], dtype=np.float32)
    rgb = rgb * (1.0 - 0.56 * np.clip(cloud_band, 0, 1)[..., None]) + gold_col * (0.56 * np.clip(cloud_band, 0, 1)[..., None])
    blossoms = [
        (0.20, 0.24, 0.072), (0.48, 0.36, 0.062), (0.78, 0.25, 0.074),
        (0.32, 0.54, 0.052), (0.68, 0.50, 0.056), (0.14, 0.44, 0.048),
        (0.86, 0.42, 0.050), (0.52, 0.15, 0.066), (0.14, 0.12, 0.054),
        (0.86, 0.13, 0.054), (0.36, 0.20, 0.046), (0.66, 0.18, 0.048),
    ]
    for cx, cy, rad in blossoms:
        _draw_sakura_motif(rgb, u, v, cx, cy, rad, [246, 184, 208], [236, 184, 108])
    hem_trim = np.clip((0.052 - v) / 0.014, 0.0, 1.0) * np.clip((v - 0.018) / 0.010, 0.0, 1.0)
    rgb = rgb * (1.0 - 0.68 * hem_trim[..., None]) + np.array([218, 176, 112]) * (0.68 * hem_trim[..., None])
    paint('kimono_sakura', np.clip(rgb, 0, 255), roughness=0.46, emit=0.12, spec=0.20)

    # 3) Crimson & antique gold Ruyi cloud brocade for long rear streamers (1024x2048)
    v, u = np.mgrid[0:1:2048j, 0:1:1024j]
    rgb = np.zeros((*u.shape, 3), dtype=np.float32) + np.array([144, 24, 38], dtype=np.float32)
    edge_d = np.abs(2.0 * u - 1.0)
    rgb *= (1.0 - 0.28 * (edge_d ** 2.6))[..., None]
    rgb *= (0.80 + 0.20 * np.sin(v * pi) ** 0.45)[..., None]
    # Crisp double gold brocade borders
    border = np.exp(-((edge_d - 0.87) / 0.028) ** 2) + 0.72 * np.exp(-((edge_d - 0.78) / 0.014) ** 2)
    gold_c = np.array([232, 194, 118], dtype=np.float32)
    rgb = rgb * (1.0 - 0.90 * np.clip(border, 0, 1)[..., None]) + gold_c * (0.90 * np.clip(border, 0, 1)[..., None])
    # Flowing classical Chinese S-cloud scrolls (replaces simple ovals!)
    s_wave = 0.50 + 0.22 * np.sin(tau * 3.5 * v)
    spine_ribbon = np.exp(-((u - s_wave) / 0.042) ** 2)
    scroll_mask = 0.55 * spine_ribbon
    for idx, cy_i in enumerate(np.linspace(0.12, 0.88, 6)):
        side = 1.0 if idx % 2 == 0 else -1.0
        # Three-lobe auspicious cloud head curling off the spine
        du = (u - (0.50 + 0.16 * side)) * 2.2
        dv = (v - cy_i) * 6.4
        lobe1 = np.exp(-((du) ** 2 + (dv) ** 2) / 0.055)
        lobe2 = np.exp(-((du - 0.22 * side) ** 2 + (dv - 0.12) ** 2) / 0.032)
        lobe3 = np.exp(-((du + 0.18 * side) ** 2 + (dv + 0.14) ** 2) / 0.028)
        cloud = np.clip(lobe1 + lobe2 + lobe3, 0.0, 1.0)
        scroll_mask = np.maximum(scroll_mask, 0.85 * np.clip((cloud - 0.32) * 2.4, 0, 1) * (1.0 - 0.45 * np.clip((cloud - 0.68) * 3.0, 0, 1)))
    rgb = rgb * (1.0 - np.clip(scroll_mask, 0, 0.88)[..., None]) + gold_c * (np.clip(scroll_mask, 0, 0.88)[..., None])
    paint('streamer_crimson_gold', np.clip(rgb, 0, 255), roughness=0.42, emit=0.10, spec=0.28)

    # 4) Soft pale sakura-lilac cloud veil ribbons (inner rear streamers)
    v, u = np.mgrid[0:1:2048j, 0:1:1024j]
    top_v = np.array([228, 202, 232], dtype=np.float32)
    bot_v = np.array([248, 224, 240], dtype=np.float32)
    rgb = top_v + (1.0 - v)[..., None] * (bot_v - top_v)
    sw = np.sin(tau * (2.0 * u + 4.8 * v) + 1.5 * np.sin(tau * 3.0 * v))
    ribbon_glow = np.exp(-((sw) / 0.20) ** 2)
    rgb += ribbon_glow[..., None] * np.array([22, 20, 24], dtype=np.float32)
    edge_v = np.clip((np.abs(2.0 * u - 1.0) - 0.85) / 0.11, 0.0, 1.0)
    rgb = rgb * (1.0 - 0.48 * edge_v[..., None]) + np.array([255, 246, 252]) * (0.48 * edge_v[..., None])
    paint('veil_sakura_cloud', np.clip(rgb, 0, 255), roughness=0.38, emit=0.18, spec=0.24)

    # 5) Lush snow-white fox tail fur with silky silver-lavender tip transition
    v, u = np.mgrid[0:1:1024j, 0:1:1024j]
    fur_lines = (
        0.96 + 0.032 * np.sin(190 * u + 10 * np.sin(14 * v))
        + 0.025 * np.cos(320 * u - 12 * v)
        + np.random.default_rng(5151).normal(0, 0.011, u.shape)
    )
    root_col = np.array([252, 250, 255], dtype=np.float32)
    mid_col = np.array([240, 238, 248], dtype=np.float32)
    tip_col = np.array([174, 174, 196], dtype=np.float32)
    t_mid = np.clip((0.72 - v) / 0.42, 0.0, 1.0)
    t_tip = np.clip((0.38 - v) / 0.38, 0.0, 1.0) ** 1.25
    rgb = root_col + t_mid[..., None] * (mid_col - root_col)
    rgb = rgb + t_tip[..., None] * (tip_col - rgb)
    rgb *= fur_lines[..., None]
    paint('fox_tail_fur', np.clip(rgb, 0, 255), roughness=0.64, emit=0.14, spec=0.11)


# ---------------------------------------------------------------------------
# 08: Torso, neck, collarbones & generous upper bust
# ---------------------------------------------------------------------------
def build_torso():
    shape = curve([
        (1110.0, 146.0, 102.0),
        (1168.0, 132.0,  94.0),
        (1235.0, 100.0,  75.0),
        (1295.0,  97.0,  75.0),
        (1352.0, 108.0,  81.0),
        (1410.0, 126.0,  92.0),
        (1465.0, 131.0,  92.0),
        (1515.0, 134.0,  82.0),
        (1548.0, 126.0,  72.0),
        (1570.0,  90.0,  58.0),
        (1584.0,  46.0,  42.0),
        (1600.0,  32.5,  34.0),
        (1622.0,  29.5,  33.0),
        (1646.0,  31.0,  34.5),
        (1660.0,  37.0,  39.0),
    ], 8)

    def skin_pt(a, q):
        z, w, b = q
        sn, cs = sin(a), cos(a)
        x = w * sn
        front = max(0.0, cs)
        back = max(0.0, -cs)
        bust_lobe = (
            54.0 * gauss(abs(x) - 55.0, 41.0) * gauss(z - 1408.0, 44.0) * (front ** 1.38)
            - 11.0 * gauss(x, 14.0) * gauss(z - 1416.0, 36.0) * (front ** 2.0)
        )
        clavicle = 2.1 * gauss(z - 1554.0 + gauss(x, 22.0) * 4.5, 3.2) * gauss(abs(x) - 34.0, 28.0) * front
        spine = 3.2 * gauss(x, 16.0) * gauss(z - 1380.0, 120.0) * back
        hip_curve = 14.0 * gauss(z - 1126.0, 62.0) * (back ** 1.5)
        y = -(b + clavicle) * cs - bust_lobe + spine + hip_curve + 4.0 * gauss(z - 1612.0, 34.0)
        return V((x, y, z))

    rows, uv = [], []
    n_ang = 144
    for q in shape:
        z = q.x
        rows.append([skin_pt(tau * (i / n_ang - 0.5), q) for i in range(n_ang + 1)])
        uv.append([(i / n_ang, min(0.996, max(0.004, (z - 1110.0) / 548.0))) for i in range(n_ang + 1)])
    sheet('skin_torso', rows, uv, False)
    finish('08 Sculpted torso collarbones and sakura chest mark')


# ---------------------------------------------------------------------------
# 09: White mandarin choker collar
# ---------------------------------------------------------------------------
def build_choker():
    collar_rings = [
        (1574.0, 39.5, 41.0, 0.0, 2.5),
        (1578.0, 37.5, 39.0, 0.0, 3.0),
        (1592.0, 35.2, 37.2, 0.0, 3.4),
        (1607.0, 34.4, 36.4, 0.0, 3.6),
        (1611.0, 33.4, 35.4, 0.0, 3.6),
    ]
    loft('silk_white', collar_rings, 96)
    for z, rx, ry, cy, k, r in [
        (1576.0, 38.6, 40.2, 2.8, 'crimson_cord', 1.45),
        (1579.0, 37.6, 39.2, 3.0, 'gold_bright', 0.85),
        (1606.5, 34.9, 36.9, 3.6, 'gold_bright', 0.85),
        (1609.5, 34.6, 36.6, 3.6, 'crimson_cord', 1.45),
    ]:
        closed(k, [(rx * sin(tau * i / 96), cy - ry * cos(tau * i / 96), z) for i in range(96)], r, 8)
    bow_c = V((0.0, -35.8, 1592.0))
    for s in (-1, 1):
        loop = [
            bow_c,
            bow_c + V((s * 8.5, -2.5, 5.2)),
            bow_c + V((s * 14.5, -1.8, 1.0)),
            bow_c + V((s * 9.5, -2.2, -4.6)),
            bow_c,
        ]
        trace('crimson_cord', curve(loop, 6), 1.65, 8)
        path('crimson_cord', [
            bow_c + V((s * 1.5, -1.5, -2.0)),
            bow_c + V((s * 4.5, -2.2, -10.5)),
            bow_c + V((s * 7.0, -2.5, -18.5)),
        ], [1.4, 1.2, 0.7], 7)
    beads('gold_bright', bow_c + V((0, -2.6, 0)), 3.2)
    finish('09 White mandarin choker with crimson bow and gold trim')


# ---------------------------------------------------------------------------
# 10: Refined high-waisted lotus-petal bodice (no floating red wing patches!)
# ---------------------------------------------------------------------------
def build_bodice():
    def top_z(a):
        abs_a = abs(a)
        front_dip = -46.0 * gauss(abs_a, 0.14)
        petal_arch = 38.0 * gauss(abs_a - 0.50, 0.34)
        side_drop = -20.0 * gauss(abs_a - 1.55, 0.55)
        back_dip = -16.0 * max(0.0, -cos(a))
        return 1412.0 + front_dip + petal_arch + side_drop + back_dip

    shape = curve([
        (1285.0, 100.0,  77.0),
        (1328.0, 105.0,  81.0),
        (1372.0, 120.0,  90.0),
        (1412.0, 130.0,  96.0),
        (1455.0, 134.0,  94.0),
    ], 8)

    def cloth_pt(a, t, lift=0.0):
        z0 = 1285.0
        z1 = top_z(a)
        z = z0 + (z1 - z0) * t
        _, w, b = interp(shape, z)
        sn, cs = sin(a), cos(a)
        x = w * sn
        front = max(0.0, cs)
        bust = (
            57.0 * gauss(abs(x) - 55.0, 41.0) * gauss(z - 1408.0, 44.0) * (front ** 1.38)
            - 10.0 * gauss(x, 14.0) * gauss(z - 1416.0, 36.0) * (front ** 2.0)
        )
        # Subtle sculpting pleats beneath each bust cup & gentle petal lip flare
        under_cup = -4.0 * gauss(z - 1345.0, 18.0) * (front ** 1.5)
        flare = (3.4 + lift) + 3.0 * (t ** 3) * front + under_cup
        y = -(b + flare) * cs - bust
        return V(((w + flare) * sn, y, z))

    n_ang = 160
    rows = [[cloth_pt(tau * (j / n_ang - 0.5), i / 44.0) for j in range(n_ang + 1)] for i in range(45)]
    strip('silk_white', rows)

    # Crisp gold rim & delicate inner blush piping following the lotus-petal neckline
    rim_gold = [cloth_pt(tau * (j / n_ang - 0.5), 1.0, 1.3) for j in range(n_ang + 1)]
    rim_inner = [cloth_pt(tau * (j / n_ang - 0.5), 0.96, 0.8) for j in range(n_ang + 1)]
    trace('gold_bright', rim_gold, 2.0, 8)
    trace('sakura_deep', rim_inner, 0.85, 6)

    # Flush, graceful crimson peek strictly nestled inside the central V-cleavage notch (matches Ref-Front!)
    v_rows = []
    for i in range(14):
        t = i / 13.0
        rr = []
        for j in range(19):
            u = j / 9.0 - 1.0
            a = u * 0.24 * (0.4 + 0.6 * t)
            p = cloth_pt(a, 0.88 + 0.14 * t, -0.4)
            rr.append(p + V((0, -0.4, 8.0 * t)))
        v_rows.append(rr)
    strip('crimson_silk', v_rows)
    trace('gold_bright', v_rows[-1], 1.1, 6)

    # Dainty dark-bronze/crimson filigree clasp at center heart notch (Z~1358)
    clasp_p = cloth_pt(0.0, 0.88, 2.2)
    beads('crimson_deep', clasp_p, 6.2)
    closed('gold_bright', [clasp_p + V((6.8 * cos(tau * i / 28), -1.8, 6.8 * sin(tau * i / 28))) for i in range(28)], 1.2, 6)
    path('gold_dark', [clasp_p + V((0, -2.0, -5.0)), clasp_p + V((0, -2.2, -22.0))], [1.8, 0.9], 7)
    for s in (-1, 1):
        path('gold_bright', [
            clasp_p + V((s * 4, -1.5, -2)),
            clasp_p + V((s * 14, -1.2, -8)),
            clasp_p + V((s * 20, 0.5, -4)),
        ], [1.4, 1.1, 0.5], 6)

    # Back center white sakura ornament + radiant cyan-blue jade bead (matches Ref-Back)
    back_p = cloth_pt(pi, 0.72, 4.5)
    sakura_flower(back_p + V((0, 3, 24)), normal=(0, 1, 0.05), up_hint=(0, 0, 1), radius=25.0,
                  layers=2, outer_k='silk_white', inner_k='sakura_light', core_k='gold_bright')
    beads('jade_bead', back_p + V((0, 12, -2)), 9.8)
    closed('gold_bright', [
        back_p + V((10.8 * cos(tau * i / 32), 11.2, -2.0 + 10.8 * sin(tau * i / 32)))
        for i in range(32)
    ], 1.6, 8)

    finish('10 Lotus-petal white bodice gold trim and back jade jewel')


# ---------------------------------------------------------------------------
# 11: Graceful off-shoulder ruffles & sweeping wide front-short/back-long furisode sleeves
# ---------------------------------------------------------------------------
def build_sleeves():
    for s in (-1, 1):
        shoulder = V((s * 144.0, 2.0, 1500.0))
        elbow = V((s * 204.0, 6.0, 1296.0))
        wrist = V((s * 270.0, -14.0, 1052.0))

        # 1) Delicate fitted off-shoulder ruffle band snug against bare upper arm (zero gap!)
        cap_profile = curve([
            (s * 138.0, 2.0, 1516.0, 34.5),
            (s * 150.0, 2.5, 1492.0, 38.5),
            (s * 161.0, 3.5, 1464.0, 41.0),
            (s * 170.0, 4.0, 1436.0, 39.5),
        ], 6)
        c_rows = []
        for i, q in enumerate(cap_profile):
            vec = (cap_profile[min(len(cap_profile) - 1, i + 1)].xyz - cap_profile[max(0, i - 1)].xyz).normalized()
            x_ax = vec.cross(V((0, -1, 0))).normalized()
            y_ax = vec.cross(x_ax).normalized()
            t = i / (len(cap_profile) - 1)
            rr = []
            for j in range(65):
                a = tau * j / 64.0
                ruffle = 4.2 * sin(8 * a) * ((1.0 - t) ** 1.3)
                r = q.w + ruffle
                rr.append(q.xyz + r * (cos(a) * x_ax + sin(a) * y_ax))
            c_rows.append(rr)
        strip('silk_white', c_rows)
        trace('sakura_mid', c_rows[0], 1.4, 7)
        trace('crimson_cord', c_rows[-2], 2.5, 8)
        trace('gold_bright', c_rows[-1], 1.2, 6)
        # Graceful side crimson bow ribbon on outer upper arm
        bow_pos = V((s * 194.0, -18.0, 1462.0))
        for side_b in (-1, 1):
            loop = [
                bow_pos,
                bow_pos + V((s * 3.0, side_b * 10.0, 6.0)),
                bow_pos + V((s * 5.0, side_b * 16.0, 0.0)),
                bow_pos + V((s * 3.0, side_b * 10.0, -5.0)),
                bow_pos,
            ]
            trace('crimson_cord', curve(loop, 5), 1.7, 7)
            path('crimson_cord', [
                bow_pos + V((s * 2, side_b * 2, -2)),
                bow_pos + V((s * 6, side_b * 6, -16)),
                bow_pos + V((s * 8, side_b * 9, -28)),
            ], [1.5, 1.3, 0.6], 6)
        beads('gold_bright', bow_pos + V((s * 4, 0, 0)), 3.2)

        # 2) Sweeping wide kimono furisode sleeve:
        #    Snug along upper outer arm, flaring dramatically downward & backward into a wide
        #    flowing sakura-printed wing hanging down to Z~820 while keeping the wrist & hand clear!
        n_len = 50
        n_ring = 96
        arm_curve = curve([
            shoulder.lerp(elbow, 0.22),
            shoulder.lerp(elbow, 0.62),
            elbow,
            elbow.lerp(wrist, 0.48),
            elbow.lerp(wrist, 0.88),
        ], 10)
        outer_rows, outer_uv, inner_rows = [], [], []
        for i in range(n_len + 1):
            t = i / n_len
            idx_f = t * (len(arm_curve) - 1)
            i0 = int(floor(idx_f))
            i1 = min(len(arm_curve) - 1, i0 + 1)
            center = arm_curve[i0].lerp(arm_curve[i1], idx_f - i0)
            tan = (arm_curve[min(len(arm_curve) - 1, i0 + 2)] - arm_curve[max(0, i0 - 1)]).normalized()
            fwd = V((0, -1, 0))
            fwd = (fwd - tan * tan.dot(fwd)).normalized()
            out_side = tan.cross(fwd).normalized()
            if out_side.x * s < 0:
                out_side = -out_side
            # Hanging furisode wing sweeps downward AND outward-back (iconic wide kimono silhouette!)
            drape_dir = V((s * 0.24, 0.30, -0.922)).normalized()

            r_top = 40.0 + 18.0 * (t ** 1.05)
            # Sweeping trapezoidal furisode pouch: rises gracefully to ~330mm hanging depth!
            pouch_drop = 30.0 + 328.0 * (sin(pi * (t ** 0.72)) ** 0.56) * (0.44 + 0.56 * t)
            flare_out = 30.0 * (t ** 1.65)
            width_fb = 46.0 + 52.0 * (t ** 0.80)

            rr_out, rr_in, tx = [], [], []
            for j in range(n_ring + 1):
                u = j / n_ring
                ang = tau * (u - 0.5)
                cs, sn = cos(ang), sin(ang)
                hang_w = max(0.0, -cs) ** 1.12
                # Flowing fabric ripples across the wide sleeve curtain
                fold = (5.5 * sin(6.0 * ang + 3.2 * t) + 2.8 * cos(10.0 * ang - 2.2 * t)) * (0.25 + 0.75 * hang_w) * sin(pi * t)
                p_ring = (
                    center
                    + out_side * ((r_top + flare_out) * max(0.0, cs) + 34.0 * hang_w + fold * 0.45)
                    + fwd * ((width_fb * (1.0 - 0.35 * hang_w) + fold) * sn)
                    + drape_dir * (pouch_drop * hang_w)
                )
                p_in = p_ring + (center - p_ring).normalized() * 3.8
                rr_out.append(p_ring)
                rr_in.append(p_in)
                v_tex = 1.0 - min(0.98, 0.22 * t + 0.76 * hang_w)
                tx.append((0.02 + 0.96 * t, max(0.01, min(0.99, v_tex))))
            outer_rows.append(rr_out)
            inner_rows.append(rr_in)
            outer_uv.append(tx)

        sheet('kimono_sakura', outer_rows, outer_uv, False, flip=s < 0)
        strip('silk_blush', inner_rows, flip=s > 0)
        linepair('silk_white', outer_rows[-1], inner_rows[-1], 6, bulge=0.0, flip=s > 0)
        trace('gold_bright', outer_rows[-1], 1.65, 7)
        trace('sakura_mid', outer_rows[-2], 1.25, 6)
        trace('gold_bright', [r[0] for r in outer_rows], 1.35, 6)

    finish('11 Off-shoulder cuffs and wide sakura-print furisode sleeves')


# ---------------------------------------------------------------------------
# 12: Elevated crimson obi, 3D sakura waist brooch, lilac bow & gold tail crown
# ---------------------------------------------------------------------------
def build_obi():
    # Elevated high-waisted crimson obi (Z=1205..1298) giving long-legged Ref-Front proportion!
    obi_rings = [
        (1202.0, 128.0, 92.0),
        (1224.0, 117.0, 86.0),
        (1252.0, 108.0, 82.0),
        (1280.0, 108.0, 83.0),
        (1298.0, 111.0, 86.0),
    ]
    loft('crimson_silk', obi_rings, 128)
    for z, rx, ry, k, r in [
        (1204.0, 128.8, 92.8, 'gold_bright', 1.8),
        (1209.0, 125.0, 90.0, 'crimson_deep', 1.2),
        (1295.0, 111.5, 86.5, 'gold_bright', 1.8),
        (1289.0, 110.2, 85.4, 'crimson_deep', 1.2),
    ]:
        closed(k, [(rx * sin(tau * i / 128), -ry * cos(tau * i / 128), z) for i in range(128)], r, 8)

    belt_pts = [(113.5 * sin(tau * i / 96), -86.5 * cos(tau * i / 96), 1252.0) for i in range(96)]
    closed('silk_lilac', belt_pts, 4.6, 10)
    closed('gold_bright', [(116.0 * sin(tau * i / 96), -89.0 * cos(tau * i / 96), 1257.0) for i in range(96)], 1.2, 6)

    # Large layered 3D sakura waist centerpiece (Z=1254)
    center_flower = V((0.0, -95.0, 1254.0))
    sakura_flower(center_flower, normal=(0, -1, 0.05), up_hint=(0, 0, 1), radius=37.0,
                  layers=2, outer_k='sakura_mid', inner_k='sakura_light', core_k='gold_bright')
    for s in (-1, 1):
        sakura_flower(V((s * 34.0, -89.0, 1244.0)), normal=(s * 0.30, -0.95, 0.05), up_hint=(0, 0, 1),
                      radius=15.0, layers=1, outer_k='sakura_light', inner_k='silk_white', core_k='gold_bright')

    for s in (-1, 1):
        ear_a = curve([
            (s * 12, -95, 1250), (s * 42, -104, 1260), (s * 78, -98, 1250),
            (s * 70, -94, 1226), (s * 24, -95, 1240)
        ], 8)
        ear_b = curve([
            (s * 12, -93, 1242), (s * 40, -102, 1238), (s * 74, -95, 1228),
            (s * 64, -92, 1218), (s * 20, -93, 1234)
        ], 8)
        linepair('ribbon_lilac', ear_a, ear_b, 16, bulge=3.5, ink='silk_lilac', flip=s < 0)

        tail_prof = curve([
            (1240.0,  22.0, 14.0, -100.0),
            (1190.0,  38.0, 20.0, -112.0),
            (1126.0,  60.0, 24.0, -124.0),
            (1058.0,  82.0, 26.0, -134.0),
            ( 990.0, 100.0, 25.0, -144.0),
            ( 932.0, 116.0, 18.0, -150.0),
            ( 902.0, 124.0,  1.2, -152.0),
        ], 8)
        t_rows = []
        for i, (z, cx, hw, y) in enumerate(tail_prof):
            tf = i / (len(tail_prof) - 1)
            rr = []
            for j in range(25):
                u = j / 12.0 - 1.0
                wave = (4.5 + 3.0 * sin(2.5 * pi * u + tf * 2.0)) * (1.0 - u * u) * min(1.0, hw / 10.0)
                rr.append(V((s * (cx + u * hw), y - wave, z + u * 6.0 * sin(tf * pi))))
            t_rows.append(rr)
        strip('ribbon_lilac', t_rows, flip=s > 0, reverse=s < 0)
        trace('gold_bright', [r[0] for r in t_rows], 0.95, 6)
        trace('gold_bright', [r[-1] for r in t_rows], 0.95, 6)

        tassel_top = V((s * 24.0, -106.0, 1208.0))
        path('crimson_cord', [V((s * 10, -96, 1242)), tassel_top], [1.8, 1.6], 7)
        tassel(tassel_top, length=62.0, spread=10.5, axis=(s * 0.12, -0.10, -0.98), k='tassel_pink')

    # Rear crimson obi bow + golden cloud arch crowning the fox tail root
    for s in (-1, 1):
        b_top = curve([
            (s * 20, 92, 1272), (s * 82, 114, 1286), (s * 140, 100, 1272), (s * 154, 72, 1242)
        ], 8)
        b_bot = curve([
            (s * 20, 94, 1228), (s * 82, 118, 1220), (s * 136, 106, 1218), (s * 148, 76, 1220)
        ], 8)
        linepair('crimson_silk', b_top, b_bot, 18, bulge=-5.0, ink='gold_bright', flip=s > 0)

    arch_pts = [
        V((86.0 * sin(a), 98.0 + 26.0 * cos(a), 1224.0 + 30.0 * (cos(a) ** 1.4)))
        for a in [(-1.05 + 2.10 * i / 48.0) for i in range(49)]
    ]
    trace('gold_bright', arch_pts, [2.2 + 3.8 * sin(pi * i / 48.0) for i in range(49)], 10)
    trace('crimson_deep', [p + V((0, 2.5, -5.0)) for p in arch_pts],
          [1.6 + 2.6 * sin(pi * i / 48.0) for i in range(49)], 8)
    for s in (-1, 1):
        curl_pts = [
            (s * 16, 126, 1250), (s * 44, 124, 1242), (s * 68, 118, 1230),
            (s * 60, 120, 1218), (s * 44, 124, 1224)
        ]
        path('gold_bright', curl_pts, [3.2, 2.8, 2.4, 1.8, 1.2], 8, steps=6)

    finish('12 Crimson obi sakura brooch lilac bow and gold tail crown')


# ---------------------------------------------------------------------------
# 13: Three-layer short skirt (lace underskirt + crimson pleated + open sakura kimono)
# ---------------------------------------------------------------------------
def build_skirt():
    def petti_pt(a, t):
        ruffle = 5.2 * sin(28.0 * a) * (t ** 1.2)
        rx = 148.0 + 62.0 * (t ** 0.85) + ruffle
        ry = 112.0 + 48.0 * (t ** 0.88) + ruffle
        z = 1198.0 - 252.0 * t + 4.5 * cos(28.0 * a) * (t ** 2)
        return V((rx * sin(a), -ry * cos(a) + 6.0 * t, z))

    p_rows = [[petti_pt(tau * (j / 144.0 - 0.5), i / 28.0) for j in range(145)] for i in range(29)]
    strip('silk_white', p_rows)
    trace('silk_cream', p_rows[-1], 1.4, 6)

    n_pleats = 22
    def pleat_pt(a, t, d=0.0):
        q = (a * n_pleats / tau + 0.5) % 1.0
        pleat = (0.68 * sin((q - 0.45) * pi) - 1.35 * gauss(q - 0.04, 0.09) + 0.28 * gauss(q - 0.92, 0.08))
        pleat -= 0.28 * gauss(q + 0.08, 0.08)
        pleat *= sin(pi * q) ** 0.34
        amp = (2.2 + 8.5 * t) * pleat
        rx = 154.0 + 72.0 * (t ** 0.84) + amp + d
        ry = 118.0 + 54.0 * (t ** 0.88) + amp + d
        z = 1208.0 - 246.0 * t - 14.0 * (cos(a) ** 2) * t
        return V((rx * sin(a), -ry * cos(a) + 8.0 * t, z))

    samples = 24
    for p_idx in range(n_pleats):
        s_rows = [[pleat_pt((p_idx + u / samples - 0.5) * tau / n_pleats, i / 32.0) for u in range(samples + 1)] for i in range(33)]
        strip('pleat_crimson', s_rows, True)
    hem_ring = [pleat_pt(tau * i / (n_pleats * 12), 1.0, 0.8) for i in range(n_pleats * 12 + 1)]
    trace('crimson_deep', hem_ring, 1.5, 6)

    for s in (-1, 1):
        n_v, n_u = 42, 48
        out_rows, out_uv, in_rows = [], [], []
        for i in range(n_v + 1):
            t = i / n_v
            a_start = 0.14 + 0.42 * (t ** 1.05)
            a_end = 2.38 - 0.08 * t
            rr_o, rr_i, tx = [], [], []
            for j in range(n_u + 1):
                u = j / n_u
                a = s * (a_start + (a_end - a_start) * u)
                fold = (4.8 * sin(u * 4.0 * pi) + 2.4 * cos(u * 7.0 * pi + t * 2.0)) * (t ** 1.1)
                rx = 160.0 + 114.0 * (t ** 0.88) + fold
                ry = 126.0 + 86.0 * (t ** 0.90) + fold
                hem_drop = 282.0 + 48.0 * sin(pi * (u ** 0.82)) + 24.0 * (1.0 - u) * (1.0 - abs(2 * u - 0.35))
                z = 1212.0 - hem_drop * t
                rr_o.append(V((rx * sin(a), -ry * cos(a) + 10.0 * t, z)))
                rr_i.append(V(((rx - 4.0) * sin(a), -(ry - 4.0) * cos(a) + 10.0 * t, z + 1.0)))
                tx.append((0.02 + 0.96 * u, 0.98 - 0.96 * t))
            out_rows.append(rr_o)
            in_rows.append(rr_i)
            out_uv.append(tx)

        sheet('kimono_sakura', out_rows, out_uv, False, flip=s > 0)
        strip('crimson_silk', in_rows, flip=s < 0)
        front_edge = [r[0] for r in out_rows]
        back_edge = [r[-1] for r in out_rows]
        hem_edge = out_rows[-1]
        for edge in (front_edge, hem_edge, back_edge):
            trace('crimson_silk', edge, 3.2, 8)
            trace('gold_bright', [p + V((0, -1.6 if edge is front_edge else 0.0, 2.2 if edge is hem_edge else 0.0)) for p in edge], 1.5, 6)

    finish('13 Three-layer lace crimson pleated and sakura kimono skirt')


# ---------------------------------------------------------------------------
# 14: Graceful S-flowing twin crimson-gold sakura streamers + soft inner cloud veils
# ---------------------------------------------------------------------------
def build_rear_streamers():
    for s in (-1, 1):
        # Natural billowing S-curve profile in Y so side view is airy and flowing (not a stiff vertical plank!)
        ctrl = curve([
            (1218.0,  78.0, 118.0, 32.0),
            (1090.0, 110.0, 158.0, 38.0),
            ( 940.0, 136.0, 186.0, 44.0),
            ( 775.0, 158.0, 200.0, 48.0),
            ( 600.0, 180.0, 212.0, 52.0),
            ( 430.0, 214.0, 228.0, 56.0),
            ( 295.0, 248.0, 246.0, 52.0),
            ( 210.0, 276.0, 260.0, 34.0),
            ( 172.0, 294.0, 268.0,  2.5),
        ], 9)
        front_rows, back_rows, uv = [], [], []
        for i, q in enumerate(ctrl):
            z, cx, cy, hw = q.x, q.y, q.z, q.w
            tilt = 0.24
            tf = i / (len(ctrl) - 1)
            rr_f, rr_b, tx = [], [], []
            for j in range(25):
                u = j / 12.0 - 1.0
                camber = 5.0 * (1.0 - u * u) + 4.0 * sin(tf * 3.0 * pi + u * 1.4)
                lx = s * (cx + u * hw * cos(tilt))
                ly = cy + u * hw * sin(tilt) * (-0.55) + camber
                rr_b.append(V((lx, ly, z)))
                rr_f.append(V((lx, ly - 3.2, z)))
                tx.append((0.02 + 0.96 * (j / 24.0), 0.98 - 0.96 * tf))
            back_rows.append(rr_b)
            front_rows.append(rr_f)
            uv.append(tx)

        sheet('streamer_crimson_gold', back_rows, uv, False, flip=s < 0)
        sheet('streamer_crimson_gold', front_rows, uv, False, flip=s > 0)
        for col_i in (0, 24):
            trace('gold_bright', [r[col_i] for r in back_rows], 2.0, 7)

        for f_idx, t_pos in enumerate([0.08, 0.18, 0.29, 0.41, 0.54]):
            row_i = int(t_pos * (len(back_rows) - 1))
            p_f = back_rows[row_i][16] + V((0, 4.0, 0))
            rad = 22.0 + 3.5 * sin(f_idx * 1.7)
            sakura_flower(p_f, normal=(s * 0.22, 0.96, 0.08), up_hint=(0, 0, 1), radius=rad,
                          layers=2, outer_k='sakura_mid', inner_k='sakura_light', core_k='gold_bright')

        big_i = int(0.84 * (len(back_rows) - 1))
        big_p = back_rows[big_i][12] + V((0, 5.0, 0))
        for ang in (-0.75, 0.0, 0.75):
            def leaf_at(t, u, h, ang=ang):
                dx = sin(ang) * t * 52.0 + cos(ang) * u
                dz = cos(ang) * t * 52.0 - sin(ang) * u
                return big_p + V((s * dx, -1.5 + h + 4.0 * sin(pi * t), dz))
            petal('gold_bell', leaf_at, 13.0, 2.8, 16)
        sakura_flower(big_p + V((0, 4.0, 0)), normal=(s * 0.18, 0.98, 0.05), up_hint=(0, 0, 1),
                      radius=36.0, layers=2, outer_k='sakura_mid', inner_k='sakura_light', core_k='gold_bright')

        tip_p = back_rows[-2][12]
        chinese_knot(tip_p + V((s * 8, 6, 8)), normal=(s * 0.20, 0.97, 0.05), up_hint=(0, 0, 1),
                     scale=24.0, cord_r=2.8, k='crimson_cord')
        tassel(tip_p + V((s * 12, 4, -8)), length=92.0, spread=16.5,
               axis=(s * 0.28, 0.16, -0.94), k='crimson_tassel')

        # Inner pale-pink cloud-veil ribbons curving gracefully in harmony with outer streamers
        v_ctrl = curve([
            (1190.0,  52.0, 128.0, 26.0),
            ( 995.0,  86.0, 158.0, 34.0),
            ( 775.0, 114.0, 174.0, 38.0),
            ( 540.0, 142.0, 190.0, 42.0),
            ( 315.0, 174.0, 212.0, 44.0),
            ( 155.0, 208.0, 234.0, 36.0),
            ( 122.0, 222.0, 242.0,  2.0),
        ], 9)
        v_back, v_front, v_uv = [], [], []
        for i, q in enumerate(v_ctrl):
            z, cx, cy, hw = q
            tf = i / (len(v_ctrl) - 1)
            rb, rf, tx = [], [], []
            for j in range(21):
                u = j / 10.0 - 1.0
                wave = 6.0 * sin(tf * 3.5 * pi + u * 1.6) * (0.3 + 0.7 * tf)
                lx = s * (cx + u * hw)
                ly = cy + wave - abs(u) * 4.0
                rb.append(V((lx, ly, z)))
                rf.append(V((lx, ly - 2.2, z)))
                tx.append((0.02 + 0.96 * (j / 20.0), 0.98 - 0.96 * tf))
            v_back.append(rb)
            v_front.append(rf)
            v_uv.append(tx)
        sheet('veil_sakura_cloud', v_back, v_uv, False, flip=s < 0)
        sheet('veil_sakura_cloud', v_front, v_uv, False, flip=s > 0)

    finish('14 Long crimson-gold sakura streamers and inner cloud veils')


# ---------------------------------------------------------------------------
# 15: Plush snow-white giant fox tail with clean continuous curve & sweeping forked tips
# ---------------------------------------------------------------------------
def build_fox_tail():
    """Smooth, ultra-lush snow-white fox tail sweeping gracefully backward toward a forked silver-grey tip."""
    # Spine curves smoothly out from rear waist below gold tail crown (Z=1222), billows cleanly
    # backward in side profile (matching Turnaround.png!) and curls softly upward-back at tip (Z=585).
    spine = curve([
        (0.0, 108.0, 1218.0,  46.0),
        (0.0, 154.0, 1170.0,  86.0),
        (0.0, 198.0, 1072.0, 116.0),
        (0.0, 224.0,  948.0, 126.0),
        (0.0, 236.0,  822.0, 112.0),
        (0.0, 248.0,  718.0,  82.0),
        (0.0, 272.0,  638.0,  44.0),
        (0.0, 304.0,  588.0,   3.0),
    ], 10)

    # 1) Main continuous volumetric tail core (zero detached spikes at root!)
    rows, uv = [], []
    n_ang = 104
    for i, q in enumerate(spine):
        cx, cy, z, rx = q.x, q.y, q.z, q.w
        ry = rx * 0.72
        tf = i / (len(spine) - 1)
        rr, tx = [], []
        for j in range(n_ang + 1):
            u = j / n_ang
            ang = tau * (u - 0.5)
            cs, sn = cos(ang), sin(ang)
            flute = (
                4.5 * sin(8.0 * ang + 1.4 * tf)
                + 2.8 * cos(14.0 * ang - 1.8 * tf)
                + 1.6 * sin(22.0 * ang)
            ) * (sin(pi * tf) ** 0.78)
            # Soft central fur parting groove along rear midline (matches Ref-Back!)
            cleft = -13.0 * gauss(ang, 0.34) * (sin(pi * (tf ** 0.85)) ** 1.1)
            front_flat = 0.70 if cs < 0 else 1.0
            px = cx + (rx + flute) * sn
            py = cy + (ry * front_flat + flute + cleft) * cs
            rr.append(V((px, py, z)))
            tx.append((0.02 + 0.96 * u, max(0.005, min(0.995, 1.0 - tf))))
        rows.append(rr)
        uv.append(tx)
    sheet('fox_tail_fur', rows, uv, False)

    # 2) Surface-hugging feathery tail plumes rooted smoothly INSIDE the tail envelope (no sticking-out top spikes!)
    def spine_at(t_norm):
        idx_f = max(0.0, min(1.0, t_norm)) * (len(spine) - 1)
        i0 = int(floor(idx_f))
        i1 = min(len(spine) - 1, i0 + 1)
        return spine[i0].lerp(spine[i1], idx_f - i0)

    # (t_start, t_end, ang_center, max_w, bow_thick, tail_flare_y, tail_flare_z)
    plume_specs = [
        (0.08, 0.78, -0.58, 46.0, 14.0,  8.0,  -8.0),
        (0.08, 0.78,  0.58, 46.0, 14.0,  8.0,  -8.0),
        (0.12, 0.88, -0.26, 44.0, 16.0, 18.0, -14.0),
        (0.12, 0.88,  0.26, 44.0, 16.0, 18.0, -14.0),
        (0.18, 0.74, -0.95, 34.0, 12.0,  6.0,  -4.0),
        (0.18, 0.74,  0.95, 34.0, 12.0,  6.0,  -4.0),
        # Sweeping silver-tipped lower forked fur tufts matching Ref-Back & Turnaround side sweep!
        (0.50, 1.00,  0.00, 42.0, 16.0, 42.0, -24.0),
        (0.46, 0.95, -0.44, 34.0, 14.0, 28.0, -16.0),
        (0.46, 0.95,  0.44, 34.0, 14.0, 28.0, -16.0),
        (0.58, 1.00, -0.20, 28.0, 12.0, 34.0, -20.0),
        (0.58, 1.00,  0.20, 28.0, 12.0, 34.0, -20.0),
    ]
    for t0, t1, ang_c, mw, th, fy, fz in plume_specs:
        pts, ws = [], []
        for k in range(9):
            f = k / 8.0
            ts = t0 + (t1 - t0) * f
            q = spine_at(ts)
            rx = q.w
            ry = rx * 0.72
            # Start deeply nested inside the tail at f=0, emerge smoothly along body, feather out at f=1
            emerge = sin(pi * (f ** 0.78))
            radial_scale = 0.82 + 0.24 * emerge
            px = q.x + rx * radial_scale * sin(ang_c) * (1.0 + 0.16 * (f ** 2))
            py = q.y + ry * radial_scale * cos(ang_c) + fy * (f ** 2.2)
            pz = q.z + fz * (f ** 2.2)
            pts.append(V((px, py, pz)))
            ws.append(mw * (0.12 + 0.88 * (sin(pi * (f ** 0.72)) ** 0.85)) * (1.0 - (f ** 2.4)) + 0.6)
        line = curve(pts, 5)
        w_line = curve([(w, 0) for w in ws], 5)
        p_rows, p_uv = [], []
        for idx, (p, wv) in enumerate(zip(line, w_line)):
            tan = (line[min(len(line) - 1, idx + 1)] - line[max(0, idx - 1)]).normalized()
            lat = tan.cross(V((0, 1, 0)))
            if lat.length < 1e-4:
                lat = V((1, 0, 0))
            lat.normalize()
            nrm = lat.cross(tan).normalized()
            if nrm.y < 0:
                nrm = -nrm
            rr, tx = [], []
            for j in range(17):
                u = j / 8.0 - 1.0
                bow = th * (1.0 - u * u) * min(1.0, wv.x / 20.0)
                rr.append(p + lat * (wv.x * u) + nrm * bow)
                v_g = max(0.01, min(0.99, (p.z - 555.0) / 665.0))
                tx.append((0.04 + 0.92 * (j / 16.0), v_g))
            p_rows.append(rr)
            p_uv.append(tx)
        sheet('fox_tail_fur', p_rows, p_uv, False)

    finish('15 Plush snow-white giant fox tail with silver-grey tips')


def build_body():
    make_body_textures()
    build_torso()
    build_choker()
    build_bodice()
    build_sleeves()
    build_obi()
    build_skirt()
    build_rear_streamers()
    build_fox_tail()
