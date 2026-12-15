"""Editable knot surfaces for the original Spire roster. +X forward, +Y left.
All cross sections, silhouettes and UV artwork are authored here in model units.
"""

from dataclasses import dataclass
from math import cos, sin, pi, tau

import numpy as np
from PIL import Image, ImageDraw
from lumina_sculpt import Surface
from war3_art_lib import encode_blp1_jpeg, encode_blp1_paletted


@dataclass(frozen=True)
class Form:
    name: str
    folder: str
    hip: int
    shoulder: int
    chest: int
    waist: int
    stride: int
    speed: int
    palette: str  # ink, shell, lining, rim, specular, stone, light, cloth

    @property
    def head(self):
        return (
            (23, 0, 85) if self.name == "WyrmAscendant" else (2, 0, self.shoulder + 14)
        )


FORMS = {
    1: Form(
        "RiftMarshal",
        "warlord",
        54,
        83,
        18,
        10,
        13,
        300,
        "191629 ad1933 50152b f5a641 fff1b8 ff4537 ffa872 931637",
    ),
    4: Form(
        "SunBastion",
        "aegis",
        49,
        78,
        20,
        14,
        16,
        290,
        "102039 295289 182b52 edaf47 fff4d6 34bfff aafcff e7e6e3",
    ),
    5: Form(
        "EmberHeir",
        "dragonknight",
        57,
        85,
        15,
        10,
        11,
        305,
        "321528 ce4d1b 7b251b ffab37 fff0aa ff7620 ffe773 b02920",
    ),
    6: Form(
        "WyrmAscendant",
        "dragonknight",
        48,
        77,
        19,
        13,
        15,
        315,
        "241324 942339 570e23 f18c30 ffe398 ff4522 ffbd4a d92624",
    ),
    8: Form(
        "SwordImmortal",
        "swordimmortal",
        62,
        91,
        12,
        8,
        9,
        315,
        "152036 e9fff8 123853 f6c071 fff9dc 18c4ad 8cfff4 268b99",
    ),
}
SIDES = ((1, "L"), (-1, "R"))


def paint(h, folder):
    """Four quadrant strips per row with padded UV boundaries and painted lighting."""
    colors = np.array([list(bytes.fromhex(c)) for c in FORMS[h].palette.split()], float)
    v, u = np.mgrid[0:1:128j, 0:1:128j]
    canvas = np.zeros((512, 512, 3))
    for i in range(16):
        base = colors[i % 8]
        ridge = np.cos(tau * (u - 0.5))
        shine = np.exp(-(((v - 0.21 - 0.15 * ridge) / 0.055) ** 2))
        light = 0.65 + 0.27 * ridge + 0.25 * (1 - v) + 0.09 * np.cos(4 * tau * u)
        tile = base * light[..., None] + shine[..., None] * (
            68 if i in (1, 3, 4, 5) else 16
        )
        if i in (5, 6):
            tile = (
                base * (0.83 + 0.3 * (1 - v))[..., None]
                + (80 * np.exp(-18 * ((u - 0.5) ** 2 + (v - 0.28) ** 2)))[..., None]
            )
        if i in (9, 15):
            # Scalloped gold piping and a shadow immediately below it.
            d = v - 0.74 - 0.11 * np.abs(np.sin(4 * pi * u))
            tile[d > 0.015] *= 0.64
            tile[abs(d) < 0.025] = colors[3]
            tile[abs(d + 0.03) < 0.009] = colors[4]
        if i == 8:
            tile += (
                (10 + 7 * np.sin(27 * tau * u + v * 5))
                * np.exp(-(((v - 0.36) / 0.14) ** 2))
            )[..., None]
        if i == 14:
            tile = (
                colors[0]
                + np.exp(-4 * ((u - 0.5) ** 2 + (v - 0.56) ** 2))[..., None]
                * colors[5]
                * 0.6
            )
            tile[(np.arange(128)[:, None] * 61 + np.arange(128) * 31) % 537 == 2] = (
                colors[4]
            )
        y, x = 128 * (i // 4), 128 * (i % 4)
        canvas[y : y + 128, x : x + 128] = tile
    atlas = Image.fromarray(canvas.clip(0, 255).astype("uint8"))
    glow = Image.new("RGBA", (128, 128), tuple(map(int, colors[6])))
    glow.putalpha(
        Image.fromarray(
            (215 * np.exp(-16 * ((u - 0.5) ** 2 + (v - 0.5) ** 2))).astype("uint8")
        )
    )
    images = {"Enamel": atlas, "Ember": glow}
    if h == 8:
        # Painted front hemisphere. Hairline and temples are separate curved locks.
        y, x = np.mgrid[-1:1:512j, -1:1:512j]
        skin = np.array([255, 226, 203]) - np.abs(x[..., None]) ** 3 * [55, 80, 75]
        skin -= np.exp(-35 * ((abs(x) - 0.57) ** 2 + (y - 0.23) ** 2))[..., None] * [
            0,
            33,
            18,
        ]
        face = Image.fromarray(skin.astype("uint8"))
        pen = ImageDraw.Draw(face)
        for s in (1, -1):

            def poly(points, color):
                pen.polygon([(256 + s * a, b) for a, b in points], color)

            def oval(a, b, w, r, color):
                cx = 256 + s * a
                pen.ellipse((cx - w, b - r, cx + w, b + r), color)

            poly([(34, 223), (131, 189), (180, 194), (129, 202), (43, 232)], "#32243a")
            poly([(37, 267), (83, 244), (155, 238), (134, 276), (77, 283)], "#fffdf0")
            oval(93, 260, 24, 24, "#122136")
            oval(93, 264, 18, 17, "#198e88")
            oval(93, 255, 11, 16, "#151831")
            oval(102, 273, 6, 4, "#98fff4")
            oval(82, 253, 6, 6, "white")
            poly(
                [(35, 269), (65, 245), (155, 233), (174, 225), (143, 252), (85, 251)],
                "#1c1830",
            )
            poly([(131, 279), (156, 257), (145, 273)], "#522036")
        pen.line([(246, 335), (258, 343), (268, 336)], "#cb8875", 4)
        pen.line([(214, 384), (254, 387), (292, 380)], "#9e564e", 5)
        images["JadeFace"] = face
    files = {}
    for k, im in images.items():
        files[k] = folder / (k + ".blp")
        files[k].write_bytes(
            encode_blp1_paletted(im)
            if im.mode == "RGBA"
            else encode_blp1_jpeg(im, quality=95, has_alpha=False)
        )
    return files


def uv(tile, u, v):
    return ((tile % 4 + 0.06 + 0.88 * u) / 4, (tile // 4 + 0.06 + 0.88 * v) / 4)


class Cage:
    def __init__(self, ids, detail):
        self.parts = {
            k: Surface(ids, t, detail)
            for k, t in (
                ("Suit", "Enamel"),
                ("Greaves", "Enamel"),
                ("Crown", "Enamel"),
                ("Mantle", "Enamel"),
                ("Arms", "Enamel"),
                ("Steel", "Enamel"),
                ("Fire", "Ember"),
                ("Sky", "Enamel"),
            )
        }

    def loft(self, part, tile, bone, rows, n=12):
        # Horizontal sections. Closed seam at the nape, equal weights at each joint.
        angles = [tau * i / n - pi for i in range(n + 1)]
        self.parts[part].patch(
            [
                [
                    (
                        (x + d * cos(a), y + w * sin(a), z),
                        b[0] if b else bone,
                        uv(tile, i / n, j / (len(rows) - 1)),
                    )
                    for i, a in enumerate(angles)
                ]
                for j, (x, y, z, d, w, *b) in enumerate(rows)
            ]
        )

    def sweep(self, part, tile, bone, rows, side=(0, 1, 0), n=8):
        # Use the authored lateral axis and local tangent to form a curved ribbon or tube.
        points = np.array([r[:3] for r in rows], float)
        grid = []
        for j, (x, y, z, w, d, *b) in enumerate(rows):
            axis = points[min(j + 1, len(rows) - 1)] - points[max(j - 1, 0)]
            normal = np.cross(axis, side)
            normal /= np.linalg.norm(normal)
            width = np.cross(normal, axis)
            width /= np.linalg.norm(width)
            grid.append(
                [
                    (
                        points[j]
                        + width * w * cos(tau * i / n)
                        + normal * d * sin(tau * i / n),
                        b[0] if b else bone,
                        uv(tile, i / n, j / (len(rows) - 1)),
                    )
                    for i in range(n + 1)
                ]
            )
        self.parts[part].patch(grid)

    def gem(self, part, bone, x, y, z, r):
        self.loft(
            part,
            3,
            bone,
            [
                (x, y, z + 1.7 * r, 0.1, 0.1),
                (x, y, z, 0.51 * r, r),
                (x, y, z - 1.6 * r, 0.1, 0.1),
            ],
            6,
        )
        self.loft(
            part,
            5,
            bone,
            [
                (x + 0.32 * r, y, z + 1.15 * r, 0.1, 0.1),
                (x + 0.44 * r, y, z, 0.46 * r, 0.7 * r),
                (x + 0.32 * r, y, z - 1.12 * r, 0.1, 0.1),
            ],
            6,
        )
        self.parts["Fire"].glow(x + r, y, z, 1.65 * r, bone)


def body(c, h, f):
    hip, a, w, r = f.hip, f.shoulder, f.chest, f.waist
    silk = h == 8
    x = 9 if h == 6 else 0
    d = w * 0.63
    c.loft(
        "Suit",
        0 if h in (1, 6) else 9,
        "Chest",
        [
            (x + 3, 0, a + 11, 4, 5),
            (x, 0, a + 6, 6, 7),
            (x, 0, a + 3, d * 0.8, w * 0.8),
            (x, 0, a, d, w),
            (x + 1, 0, a - 6, d * 1.08, w),
            (x, 0, a - 11, d, w * 0.9, "Spine Chest"),
            (x * 0.5, 0, hip + 10, 0.88 * r, r, "Spine"),
            (0, 0, hip + 5, 0.9 * r, r, "Spine Pelvis"),
            (0, 0, hip, r, r + 3, "Pelvis"),
            (0, 0, hip - 6, r * 0.81, r + 2, "Pelvis"),
            (0, 0, hip - 8, 2, 3, "Pelvis"),
        ],
        20,
    )
    for i in (0, 1, 2):
        z = hip + 7 - i * 2.3
        c.loft(
            "Suit",
            3 if i != 1 else 2,
            "Pelvis",
            [
                (0, 0, z + 1, r + 1, r + 2),
                (0, 0, z, r + 2, r + 3),
                (0, 0, z - 1.4, r + 1, r + 2),
            ],
            16,
        )
    c.gem("Suit", "Pelvis", r + 2, 0, hip + 5, 2.7)
    c.gem("Suit", "Chest", x + d + 1.6, 0, a - 4, 3.25)
    for s, k in SIDES:
        c.sweep(
            "Suit",
            3,
            "Chest",
            [
                (x - 3, s * (w - 2), a + 2, 1, 1),
                (x + 6, s * (w - 3), a + 1, 2, 1),
                (x + d, s * w * 0.5, a - 3, 1.9, 1),
                (x + d + 2, 0, a - 8, 0.55, 0.6),
            ],
            (0, 0, 1),
        )
        thigh, calf, foot = "Thigh" + k, "Calf" + k, "Foot" + k
        y = s * f.stride
        knee = (hip + 8) / 2
        leg = 4.4 if silk else 5.7 if h == 5 else 6.8
        c.loft(
            "Greaves",
            0,
            thigh,
            [
                (0, s * r * 0.59, hip + 3, leg, leg),
                (0, s * r * 0.7, hip - 5, leg * 1.17, leg),
                (0, y * 0.82, knee + 5, leg, leg * 0.8),
                (0, y * 0.86, knee, leg * 0.82, leg * 0.72, thigh + " " + calf),
                (0, y * 0.9, knee - 5, leg, leg * 0.82, calf),
                (0, y, 9, leg * 0.6, leg * 0.62, calf),
            ],
            16,
        )
        c.loft(
            "Greaves",
            0 if h == 1 else 9,
            calf,
            [
                (1, y * 0.86, knee + 4, 1, 1),
                (1, y * 0.86, knee, leg + 1, leg),
                (0, y * 0.92, knee - 7, leg + 1, leg),
                (0, y, 11, leg * 0.78, leg * 0.76),
                (0, y, 7, leg * 0.7, leg * 0.72, calf + " " + foot),
            ],
            12,
        )
        c.loft(
            "Greaves",
            2,
            foot,
            [
                (0, y, 11, leg * 0.78, leg * 0.78),
                (1, y, 7, leg, leg * 0.85),
                (4, y, 5, leg + 4, leg),
                (4, y, 1, leg + 4, leg),
                (4, y, 0, leg + 3, leg * 0.92),
                (4, y, 0, 0.1, 0.1),
            ],
            12,
        )
        c.sweep(
            "Greaves",
            3,
            foot,
            [(0, y, 9, 2, 1), (8, y, 6, leg * 0.72, 1.3), (leg + 8, y, 3, 1, 1)],
        )
        arm, lower, hand = "Arm" + k, "LowerArm" + k, "Hand" + k
        y = s * (w + 3)
        b = 4.3 if silk else 6
        c.loft(
            "Arms",
            2,
            arm,
            [
                (x, y, a + 4, 1, 1),
                (x, y, a, b, b),
                (x, y, a - 7, b, b),
                (x, y, a - 16, b * 0.73, b * 0.73, arm + " " + lower),
                (x, y, a - 21, b, b, lower),
                (x, y, a - 31, b * 0.67, b * 0.67, lower + " " + hand),
                (x + 1, y, a - 34, b * 0.8, b * 0.71, hand),
                (x + 1, y, a - 38, b * 0.65, b * 0.6, hand),
                (x + 1, y, a - 39, 0.2, 0.2, hand),
            ],
            16,
        )
        c.loft(
            "Arms",
            9,
            lower,
            [
                (x, y, a - 15, b * 0.7, b * 0.7),
                (x, y, a - 18, b + 1, b + 1),
                (x, y, a - 23, b + 1, b + 1),
                (x, y, a - 29, b * 0.81, b * 0.84),
                (x, y, a - 31, b * 0.71, b * 0.72),
            ],
        )
        # Floating lamellar shoulder shell or raised robe cuffs.
        if silk:
            c.loft(
                "Arms",
                15,
                lower,
                [
                    (x, y, a - 18, 5, 5),
                    (x - 2, y, a - 22, 8, 6),
                    (x - 4, y, a - 26, 10, 8),
                    (x - 6, y, a - 29, 11, 9),
                ],
            )
        else:
            for j in range(2):
                z = a + 8 - j * 6
                cap = 12 if h == 4 else 10 if h == 1 else 8
                c.loft(
                    "Arms",
                    9,
                    "Pad" + k,
                    [
                        (x, y, z + 1, 1, 1),
                        (x, y, z, 7, 6),
                        (x, y + s * 2, z - 4, cap + 1, cap),
                        (x, y + s * 3, z - 8, cap + 1, cap + 1),
                        (x, y + s * 3, z - 9, cap, cap),
                        (x, y + s * 2, z - 10, 4, 4),
                    ],
                )
            c.gem("Arms", "Pad" + k, x + cap + 1, y + s * 3, a - 1, 2.4)
            # Rolled gilt edges follow the independent shoulder plates.
            for z in (a + 0.5, a - 5.5):
                c.loft(
                    "Arms",
                    3,
                    "Pad" + k,
                    [
                        (x, y + s * 3, z + 1, cap + 1.3, cap + 1),
                        (x, y + s * 3, z - 0.6, cap + 1.4, cap + 1.6),
                    ],
                    12,
                )
            if h == 1:
                c.sweep(
                    "Arms",
                    1,
                    "Pad" + k,
                    [
                        (x, s * 20, a, 6, 5),
                        (-5, s * 29, a + 5, 5, 4),
                        (-13, s * 35, a + 14, 0.1, 0.1),
                    ],
                    (1, 0, 0),
                )
        if silk:
            # Diagonal lapels over the white robe.
            c.sweep(
                "Suit",
                2,
                "Chest",
                [
                    (0, s * 5, a + 6, 1.6, 1),
                    (6, s * 6, a + 2, 2, 1),
                    (9, s * 4, a - 5, 1.8, 0.7),
                    (8, -s * 4, a - 13, 0.5, 0.45),
                ],
                (0, 1, 0),
            )
            c.sweep(
                "Arms",
                3,
                lower,
                [
                    (x - 11, y, a - 29, 0.3, 0.3),
                    (x - 8, y, a - 32, 1.3, 1),
                    (x - 8, y, a - 37, 0.15, 0.15),
                ],
            )
        else:
            c.sweep(
                "Suit",
                3,
                "Chest",
                [
                    (x - 5, s * 11, a + 2, 1, 1),
                    (x - d, s * 8, a - 3, 1.6, 1),
                    (x - d, s * 4, a - 9, 1, 1),
                    (x - d, 0, a - 12, 0.25, 0.25),
                ],
            )
        # Split skirt, with a separate high ridge on the trailing edge.
        bottom = {1: 32, 4: 24, 5: 26, 6: 34, 8: 12}[h]
        for j in range(2):
            rear = j == 1
            panels = []
            for t in (0, 0.18, 0.44, 0.73, 0.94, 1):
                row = []
                for i in range(9):
                    u = i / 8
                    theta = 0.08 + 1.52 * u + 1.45 * j
                    radius = r + 3 + t * (10 if silk else 8)
                    xx = radius * cos(theta) - (13 if rear else 4) * t * t
                    yy = s * (radius * sin(theta) + 4 * t)
                    zz = (
                        hip
                        + 3
                        - (hip + 3 - bottom) * t
                        + (7 if not rear else -3) * t
                        + 4 * t * cos(u * tau)
                    )
                    bone = "Hem" + k
                    if not rear and silk:
                        bone = "Thigh" + k if t < 0.5 else "Calf" + k
                        if t == 0.44:
                            bone += " Calf" + k
                    row.append(
                        (
                            (xx, yy, zz),
                            "Pelvis" if t == 0 else bone,
                            uv(15 if rear else 9, u, t),
                        )
                    )
                panels.append(row)
            c.parts["Mantle"].patch(panels)


def crown(c, h, f):
    x, _, z = f.head

    def band(tile, rows, n=16, bone="Head"):
        c.loft(
            "Crown",
            tile,
            bone,
            [(x + dx, y, z + dz, d, w) for dx, y, dz, d, w in rows],
            n,
        )

    def plume(tile, bone, rows, axis=(0, 1, 0)):
        c.sweep(
            "Crown",
            tile,
            bone,
            [(x + i, y, z + j, w, d) for i, y, j, w, d in rows],
            axis,
        )

    if h == 8:
        cheek = Surface(c.parts["Suit"].ids, "JadeFace", c.parts["Suit"].detail)
        c.parts["Cheek"] = cheek
        cheek.patch(
            [
                [
                    (
                        (
                            x
                            + dx
                            + d * cos(a)
                            + (0.75 if i == 5 and abs(a) < 0.1 else 0),
                            w * sin(a),
                            z + dz,
                        ),
                        "Head",
                        (0.5 + 0.475 * sin(a), v),
                    )
                    for a in np.linspace(-pi / 2, pi / 2, 21)
                ]
                for i, (dz, dx, d, w, v) in enumerate(
                    [
                        (10, 0, 3, 3, 0.02),
                        (8, 0, 7, 7, 0.13),
                        (5, 0, 8.6, 8.4, 0.29),
                        (2, 0, 9, 8.5, 0.43),
                        (0, 0.4, 8.5, 8.4, 0.52),
                        (-3, 1, 8, 7.7, 0.65),
                        (-5, 1.7, 7.2, 6.7, 0.74),
                        (-7, 2.5, 6, 5, 0.82),
                        (-9, 3.6, 4.6, 3, 0.92),
                        (-10, 4.3, 2.7, 0.9, 0.97),
                    ]
                )
            ]
        )
        band(
            8,
            [
                (-2, 0, 13, 0.25, 0.25),
                (-2, 0, 12, 6, 6),
                (-2, 0, 9, 9, 9),
                (-3, 0, 5, 10, 10),
                (-4, 0, 0, 9, 9.5),
                (-4, 0, -6, 7, 8),
                (-5, 0, -11, 5, 5),
            ],
            20,
        )
        band(
            8,
            [
                (-7, 0, 23, 1, 1),
                (-7, 0, 21, 5, 5),
                (-7, 0, 17, 6, 5),
                (-6, 0, 11, 4, 4),
            ],
        )
        band(3, [(-6, 0, 16, 6, 5), (-6, 0, 14, 7, 6), (-5, 0, 12, 6, 5)])
        for s, k in SIDES:
            for i in range(3):
                y = s * (4 + i * 2)
                band(
                    8,
                    [
                        (-1, 0, 12, 3, 3),
                        (5, y * 0.68, 9, 2.7, 3.6),
                        (8 - i, y, 6, 2, 3),
                        (8 - i * 1.2, y + s * 1.5, 3, 1.5, 2),
                        (7 - i * 1.4, y + s * 2, -2 - i * 5, 0.2, 0.2),
                    ],
                    8,
                )
            plume(
                8,
                "Train" + k,
                [
                    (-5, s * 3, 12, 2, 1),
                    (-12, s * 6, 7, 4, 3),
                    (-15, s * 7, -12, 5, 4),
                    (-16, s * 8, -34, 4, 3),
                    (-23, s * 12, -53, 2, 2),
                    (-28, s * 16, -56, 0.08, 0.12),
                ],
            )
            plume(
                5,
                "Head",
                [(1, 0, 12, 1, 1), (-1, s * 9, 14, 1.5, 1), (-5, s * 16, 18, 0.1, 0.1)],
                (0, 0, 1),
            )
        c.gem("Crown", "Head", x + 8.5, 0, z + 6, 1.8)
        return
    band(
        0,
        [
            (0, 0, 13, 1, 1),
            (0, 0, 11, 8, 8),
            (0, 0, 6, 11, 10.5),
            (0, 0, 1, 11, 11),
            (1, 0, -4, 10, 10),
            (2, 0, -9, 8, 8),
            (4, 0, -12, 4, 4),
            (5, 0, -13, 0.2, 0.2),
        ],
    )
    band(
        1,
        [
            (-1, 0, 14, 0.1, 0.1),
            (-1, 0, 12, 7, 7),
            (0, 0, 8, 11, 11),
            (0, 0, 5, 11.6, 11.5),
        ],
    )
    if h == 6:
        for j in (0, 1):
            dz = -2 - 7 * j
            plume(
                1 if not j else 2,
                "Head" if not j else "Jaw",
                [
                    (4, 0, dz, 8, 5),
                    (12, 0, dz, 8, 3.6),
                    (20, 0, dz + 1, 6, 3),
                    (24, 0, dz + 2, 0.7, 0.5),
                ],
            )
            for s, k in SIDES:
                for i in range(3):
                    xx = 11 + i * 4
                    zz = dz + (2 if j else -2) + i * 0.35
                    band(
                        4,
                        [
                            (xx, s * (7 - i), zz, 1.5, 1.1),
                            (xx + 1, s * (7 - i), zz + (3 if j else -4), 0.08, 0.08),
                        ],
                        6,
                        "Jaw" if j else "Head",
                    )
    else:
        plume(
            3,
            "Head",
            [
                (-6, 0, 10, 1, 1),
                (1, 0, 14, 2, 1.7),
                (9, 0, 9, 2, 2),
                (12, 0, 4, 2, 1),
                (13, 0, -1, 1, 1),
                (12, 0, -7, 0.9, 0.8),
                (8, 0, -13, 0.1, 0.1),
            ],
        )
    if h == 4:
        band(
            2,
            [
                (3, 0, -2, 9, 10),
                (4, 0, -6, 9, 10),
                (5, 0, -11, 8, 9),
                (6, 0, -13, 6, 7),
            ],
        )
        band(3, [(5, 0, -11, 8.3, 9.2), (6, 0, -12.5, 7, 8)])
        for i in range(-2, 3):
            y = i * 2.7
            xx = 13 - 0.044 * y * y
            plume(
                3,
                "Head",
                [
                    (xx - 0.4, y, -3, 0.55, 0.6),
                    (xx + 0.3, y, -7, 0.68, 0.55),
                    (xx, y, -12, 0.33, 0.42),
                ],
            )
    if h in (5, 6):
        for s, k in SIDES:
            plume(
                3,
                "Head",
                [
                    (10, s * 2, -10, 1, 1),
                    (12, s * 5, -5, 1.2, 1.2),
                    (14, s * 7, 0, 0.1, 0.1),
                ],
            )
    for s, k in SIDES:
        axis = (0, 0, 1)
        plume(
            3,
            "Head",
            [
                (12, 0, 2, 1, 0.8),
                (11, s * 5, 4, 1.2, 1),
                (8, s * 10, 6, 1.4, 1),
                (-4, s * 12, 7, 0.1, 0.1),
            ],
            axis,
        )
        plume(
            6,
            "Head",
            [
                (12, s * 1, 0.1, 0.12, 0.15),
                (11.5, s * 4, 1, 1.1, 0.53),
                (9, s * 8, 2.5, 0.9, 0.48),
                (6, s * 10, 4, 0.1, 0.1),
            ],
            axis,
        )
        plume(
            1,
            "Head",
            [
                (12, s * 1, -3, 0.3, 0.3),
                (10, s * 6, -3, 2, 2),
                (6, s * 10, -1, 3, 2),
                (-4, s * 11, 1, 5, 2),
                (-10, s * 9, -8, 0.1, 0.1),
            ],
            axis,
        )
        plume(
            3,
            "Head",
            [
                (8, s * 2, -11, 0.3, 0.3),
                (9, s * 6, -6, 1, 1),
                (5, s * 11, -4, 1, 0.7),
                (-3, s * 12, 1, 0.1, 0.2),
            ],
            axis,
        )
        c.gem("Crown", "Head", x + 2, s * 11, z + 2, 1.6)
        if h == 1:
            for i in (0, 1):
                plume(
                    1 if not i else 7,
                    "Train" + k,
                    [
                        (0, s * 2, 10, 2, 2),
                        (-4, s * 4, 21, 3, 3),
                        (-14, s * 6, 26 - i * 5, 4, 3),
                        (-30, s * 10, 23 - i * 6, 4, 2),
                        (-43, s * 14, 12 - i * 5, 2, 1),
                        (-53 + i * 6, s * 18, -6 - i * 8, 0.1, 0.1),
                    ],
                )
        if h == 4:
            for i in range(3):
                plume(
                    3,
                    "Train" + k,
                    [
                        (0, s * 5, 5, 2, 1),
                        (-3, s * (7 + 3 * i), 12 - 2 * i, 3, 1.6),
                        (-6, s * (8 + 7 * i), 26 - 6 * i, 0.1, 0.1),
                    ],
                    (1, 0, 0),
                )
        if h in (5, 6):
            for i in (0, 1):
                plume(
                    3 if not i else 1,
                    "Train" + k,
                    [
                        (3, s * 8, 6, 3, 3),
                        (0, s * 13, 11 - i * 5, 4, 4),
                        (-9, s * 18, 16 - i * 7, 3, 3),
                        (-18, s * 19, 19 - i * 10, 2, 2),
                        (-31 if h == 6 else -24, s * 17, 28 - i * 14, 0.1, 0.1),
                    ],
                )
    c.gem("Crown", "Head", x + 12, 0, z + 6, 2.25)


def wings(c, h, f):
    full = h == 6
    scale = 1 if full else 0.49
    for s, k in SIDES:
        bone = "Wing" + k

        def p(a, b, d):
            return (
                -6 + (a + 0.34 * d) * scale,
                s * (10 + b * scale),
                f.shoulder + d * scale,
            )

        elbow = np.array(p(-16, 33, 42))
        base = p(0, 0, 0)
        if full:
            # Bridge the forward chest to the wing pivot during the full sweep.
            c.sweep(
                "Mantle",
                1,
                "Chest",
                [
                    (8, s * 7, f.shoulder - 4, 5, 5),
                    (-1, s * 9, f.shoulder - 2, 6, 6, "Chest " + bone),
                    (*base, 5, 5, bone),
                    (*p(-4, 4, 8), 3, 3, bone),
                ],
                (0, 1, 0),
            )
        c.sweep(
            "Mantle",
            3,
            bone,
            [
                (*base, 4, 4),
                (*p(-11, 16, 30), 4, 3),
                (*elbow, 4, 3),
                (*p(-15, 37, 54), 0.1, 0.1),
            ],
            (1, 0, 0),
        )
        tips = [
            (-29, 76, 39),
            (-44, 74, 12),
            (-55, 60, -14),
            (-58, 39, -30),
            (-48, 16, -35),
        ]
        for i, tip in enumerate(tips):
            end = p(*tip)
            mid = 0.5 * (np.array(end) + elbow) + [1, s * 4, 5]
            c.sweep(
                "Mantle",
                0,
                bone,
                [(*elbow, 3, 3), (*mid, 2, 2), (*end, 0.12, 0.12)],
                (1, 0, 0),
            )
            c.sweep(
                "Mantle",
                3 if i == 0 else 5,
                bone,
                [
                    (elbow[0] + 2, *elbow[1:], 1.3, 1.5),
                    (mid[0] + 1.6, *mid[1:], 1, 1),
                    (*end, 0.06, 0.06),
                ],
                (1, 0, 0),
                6,
            )
            if i:
                rows = []
                for t in (0, 0.25, 0.5, 0.75, 1):
                    row = []
                    for u in (0, 0.25, 0.5, 0.75, 1):
                        edge = np.array(end) * u + prev * (1 - u)
                        v = t * (1 - 0.21 * sin(pi * u))
                        point = (
                            elbow * (1 - v)
                            + edge * v
                            + np.array([0, 4 * s, 5]) * (1 - abs(2 * t - 1))
                        )
                        row.append((point, bone, uv(7, u, t)))
                    rows.append(row)
                c.parts["Mantle"].patch(rows)
            prev = np.array(end)
    if full:
        knots = [
            (-4, 0, 53, 10),
            (-22, 0, 44, 10),
            (-44, 0, 34, 8),
            (-64, 4, 26, 6),
            (-83, 10, 25, 4),
            (-96, 17, 31, 3),
            (-106, 21, 38, 0.12),
        ]
        c.sweep(
            "Mantle",
            1,
            "Tail",
            [
                (x, y, z, r, r, "Tail" if i < 3 else "Tip")
                for i, (x, y, z, r) in enumerate(knots)
            ],
            (0, 1, 0),
            12,
        )
        for i, (x, y, z, r) in enumerate(knots[1:-1]):
            c.loft(
                "Mantle",
                3,
                "Tail" if i < 2 else "Tip",
                [
                    (x - 7, y, z + r + 9, 0.1, 0.1),
                    (x, y, z + r - 1, 4, 2),
                    (x, y, z, 5, 3),
                ],
                8,
            )


def arms(c, h, f):
    a, y = f.shoulder, -f.chest - 3
    z = a - 34
    if h == 6:
        for s, k in SIDES:
            for i in (-1, 0, 1):
                c.sweep(
                    "Steel",
                    4,
                    "Hand" + k,
                    [
                        (10, -s * y + i * 2.5, z, 1.6, 2),
                        (15, -s * y + i * 3, z - 3, 1.5, 1.5),
                        (19, -s * y + i * 4, z - 9, 0.1, 0.1),
                    ],
                )
        return
    if h == 4:
        # Faceted kite shield with a turned face, raised boss and four inset fields.
        def shield(u, v, d):
            return (
                5 - 0.36 * u - 0.57 * v + 0.8 * d,
                -y + 0.92 * u + 0.32 * d,
                z + 0.81 * v + 0.57 * d,
            )

        c.sweep(
            "Steel",
            3,
            "HandL",
            [(-2, -y, z, 2, 2), (6, -y, z, 2, 2), (*shield(0, 0, 8), 4, 4)],
        )
        rim = [
            (0, 32),
            (15, 20),
            (19, 4),
            (14, -13),
            (0, -34),
            (-14, -13),
            (-19, 4),
            (-15, 20),
            (0, 32),
        ]
        for tile, levels in [
            (2, [(0.12, -3), (1, 0)]),
            (3, [(1, 0), (0.97, 3), (0.84, 4)]),
            (1, [(0.84, 4), (0.55, 6), (0.02, 10)]),
            (4, [(0.62, 6), (0.43, 9), (0.02, 12)]),
        ]:
            c.parts["Steel"].patch(
                [
                    [
                        (
                            shield(u * r, v * r, d),
                            "HandL",
                            uv(tile, i / 8, j / (len(levels) - 1)),
                        )
                        for i, (u, v) in enumerate(rim)
                    ]
                    for j, (r, d) in enumerate(levels)
                ]
            )
        c.gem("Steel", "HandL", *shield(0, 0, 11), 4.3)
    length = {1: 70, 4: 46, 5: 62, 8: 68}[h]
    width = {1: 7, 4: 4, 5: 5, 8: 2.1}[h]

    def blade(bone, L, w):
        c.sweep(
            "Steel",
            2,
            bone,
            [(-12, y, z, 0.2, 0.2), (-10, y, z, 2, 2), (9, y, z, 2, 2)],
        )
        c.sweep(
            "Steel",
            3,
            bone,
            [
                (10, y, z - 10, 0.1, 0.1),
                (7, y, z - 5, 2, 2),
                (8, y, z, 3, 3),
                (7, y, z + 5, 2, 2),
                (10, y, z + 10, 0.1, 0.1),
            ],
        )
        c.sweep(
            "Steel",
            4,
            bone,
            [
                (9, y, z, w, w * 0.36),
                (0.42 * L, y, z, w * 0.96, w * 0.35),
                (0.72 * L, y, z, w * 0.89, w * 0.32),
                (0.89 * L, y, z, w * 0.74, w * 0.28),
                (L, y, z, 0.04, 0.04),
            ],
            (0, 0, 1),
            4,
        )
        for s in (1, -1):
            c.sweep(
                "Steel",
                5,
                bone,
                [
                    (9, y + s * w * 0.35, z, w * 0.54, 0.4),
                    (0.57 * L, y + s * w * 0.34, z, w * 0.39, 0.4),
                    (0.93 * L, y + s * w * 0.18, z, 0.04, 0.04),
                ],
                (0, 0, 1),
                4,
            )

    blade("MainSword", length, width)
    if h == 8:
        # Five independently keyed swords, asymmetric negative space above the bun.
        for i in range(5):
            steel = c.parts["Steel"]
            start = len(steel.vertices)
            blade("FlySword" + str(i), 54, 1.68)
            x0, y0, z0, angle = FAN[i]
            a = angle * pi / 180
            for j in range(start, len(steel.vertices)):
                u, v, t = np.array(steel.vertices[j]) - [0, y, z]
                steel.vertices[j] = (
                    x0 - v,
                    y0 + u * sin(a) + t * cos(a),
                    z0 + u * cos(a) - t * sin(a),
                )


def sculpt(h, ids, detail=1):
    f = FORMS[h]
    c = Cage(ids, detail)
    body(c, h, f)
    crown(c, h, f)
    if h in (5, 6):
        wings(c, h, f)
    arms(c, h, f)
    # Contact glint anchored to the actual moving blade, shield boss or muzzle.
    if h != 8:
        flash = Surface(ids, "Ember", detail)
        c.parts["Flash"] = flash
        if h == 6:
            flash.glow(48, 0, 81, 14, "Head")
        elif h == 4:
            flash.glow(18, 30, 47, 16, "HandL")
        else:
            length = 70 if h == 1 else 62
            for axis in (0, 1):
                flash.patch(
                    [
                        [
                            (
                                (
                                    length * (0.18 + 0.85 * u),
                                    -f.chest - 3 + axis * v * 9,
                                    f.shoulder - 34 + (1 - axis) * v * 19,
                                ),
                                "MainSword",
                                (u, (v + 1) * 0.5),
                            )
                            for v in (-1, 1)
                        ]
                        for u in (0, 1)
                    ]
                )
    c.parts["Sky"].patch(
        [
            [
                (
                    (-65, 110 * (2 * u - 1), f.head[2] + 110 * (1 - 2 * v)),
                    "Root",
                    uv(14, u, v),
                )
                for u in (0, 1)
            ]
            for v in (0, 1)
        ]
    )
    return c.parts


# Back array in bind space. Local +X is the longitudinal sword axis.
FAN = [
    (-16, -14, 65, -62),
    (-19, -17, 61, -39),
    (-22, -18, 56, -16),
    (-16, 14, 63, 56),
    (-21, 17, 57, 25),
]
