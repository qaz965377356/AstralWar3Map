"""Build only H010 W. Local radius 190, geyser at 420 ms, one non-looping Birth."""
from math import cos, pi, sin, tau
from pathlib import Path

import numpy as np
from PIL import Image

import mdx800_codec as codec
from war3_art_lib import encode_blp1_paletted

ROOT = Path(__file__).resolve().parents[2] / "map/resource/dafeiyu"
END = 1320
INK, BLUE, JADE, FOAM = (.012, .045, .14), (.04, .27, .98), (.03, .91, .81), (.63, .97, 1.)


def textures():
    # Straight white RGB. Only alpha carries the soft falloff and foam detail.
    def save(name, alpha):
        im = Image.new("RGBA", alpha.shape[::-1], "white")
        im.putalpha(Image.fromarray((255 * np.clip(alpha, 0, 1)).astype(np.uint8)))
        (ROOT / "textures" / name).write_bytes(encode_blp1_paletted(im))

    y, x = np.mgrid[-1:1:128j, -1:1:128j]
    r = np.hypot(x, y)
    save("WhaleMist.blp", np.maximum(0, 1-r*r)**2 * (.64 + .36*np.exp(-22*r*r)))

    # Streaks follow the same inward winding as the ridges above them.
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r, a = np.hypot(x, y), np.arctan2(y, x)
    phase = a + 5*r + .14*np.sin(4*a+16*r) + .045*np.cos(7*a-13*r)
    eddies = .5 + .5*np.sin(8*phase + 1.9*np.cos(3*phase+7*r))
    wisps = .5 + .5*np.sin(31*phase + 3*np.sin(12*phase + 8*r))
    wash = .12 + .51*eddies**3 + .25*wisps**4 + .19*np.sin(3*phase)**8
    save("WhaleUndercurrent.blp", wash*np.clip((1-r)*6, 0, 1)*np.minimum(1, 12*r))

    # All frequencies along U are integral so the streaks can flow around a bend.
    v, u = np.mgrid[-1:1:128j, 0:tau:256j]
    warp = v + .11*np.sin(3*u+4*v) + .07*np.sin(5*u-7*v)
    veins = .5 + .5*np.cos(27*warp + 2*np.sin(2*u + 3*v))
    foam = .5 + .5*np.sin(11*u + 48*warp + np.cos(17*u-5*v))
    body = .33 + .44*veins**3 + .26*foam**5 + .33*np.exp(-32*warp**2)
    save("WhaleFoam.blp", body * (1-v*v)**2)


def strips(count, steps, point, repeats=1):
    """Sweep tapered streams. U runs in the direction of the current."""
    verts, faces, uvs = [], [], []
    for i in range(count):
        for j in range(steps+1):
            t = j/steps
            verts.extend(point(i, t, side) for side in (-1, 1))
            if j:
                n = len(verts)
                faces.append((n-4, n-3, n-1, n-2))
                a, b = repeats*(j-1)/steps, repeats*t
                uvs.append([(a, 0), (a, 1), (b, 1), (b, 0)])
    return verts, faces, uvs


def polar(a, r, z):
    return r*cos(a), r*sin(a), z


def disk(radius, z):
    # A shallow basin clears a 10% incline without lifting its centre off the target.
    verts = [(0, 0, z)] + [polar(i*tau/32, radius, z+.105*radius) for i in range(32)]
    faces = [(0, i+1, (i+1) % 32 + 1) for i in range(32)]
    uv = [(.5+x/(2*radius), .5+y/(2*radius)) for x, y, _ in verts]
    return verts, faces, [[uv[i] for i in face] for face in faces]


def build():
    bones = [dict(name="Root", pivot=(0, 0, 0))]
    geos, anims = [], []

    def bone(name, scales, angles):
        bones.append(dict(name=name, parent=0, pivot=(0, 0, 0),
                          scl=[(t, xy, xy, z) for t, xy, z in scales],
                          rot=[(t, 0, 0, a) for t, a in angles]))
        return len(bones)-1

    def layer(node, mesh, mat, color, keys):
        alpha = [(0, 0), *keys, (END, 0), (END+10, 0), (END+110, 0)]
        anims.append(dict(geoset_id=len(geos), color=color, alpha=alpha))
        geos.append(dict(geo=mesh, bone_id=node, material_id=mat))

    shade, glow, stream, edge, wash = range(5)
    materials = [dict(tex_id=tex, priority_plane=int(i != shade), two_sided=True,
                      filter_mode="Blend" if i == shade else "AddAlpha",
                      unshaded=True, no_depth_set=True)
                 for i, tex in enumerate((0, 0, 1, 1, 2))]
    materials[stream]["tex_anim_id"] = 0

    # The dark footprint stays put as the three currents wind into a narrow throat.
    layer(0, disk(222, 5), shade, INK, [(70, .97), (615, .96), (935, .52), (1230, 0)])
    pull = bone("Undertow", [(0, 1, 1), (145, 1, 1), (270, .76, 1), (395, .32, 1.8),
                            (500, .19, 2)], [(0, 0), (155, 68), (290, 160), (405, 277), (525, 366)])

    current = bone("Current", [(0, 1, 1), (235, .97, 1), (420, .51, 1), (645, .92, 1)],
                   [(0, 0), (255, 82), (490, 210), (835, 326)])
    layer(current, disk(210, 8), wash, (.045, .47, .84),
          [(49, .95), (205, .89), (390, .54), (645, .31), (898, 0)])

    def spiral(width, offset, phase=0):
        def point(i, t, k):
            a = i*tau/3 + .23*sin(4*i) + (3.8+.34*i)*t + .7*t*t + phase
            taper = sin(pi*t)**.64 * (.83 + .22*cos(13*t+4*i) + .09*sin(32*t+i))
            r = (190-9*i)*(1-t)**1.22 + 8*t + (offset+k*width)*taper*(1-.55*t)
            return polar(a, r, 9 + .105*r + (10+4*i)*taper + 16*t*t + k*4*taper)
        return strips(3, 42, point, 2)
    suction = [(40, .88), (170, 1), (365, .98), (420, .8), (530, 0)]
    layer(pull, spiral(52, -4), stream, BLUE, suction)
    layer(pull, spiral(23, 9, .18), stream, JADE, suction)
    layer(pull, spiral(9, 16, .27), edge, FOAM, suction)
    layer(pull, spiral(10, -18, -.44), stream, (.29, .67, 1), [(70, .9), (240, .8), (388, 0)])

    # The top opens later than the base. Tilt the streams tangentially so they
    # have a visible face even when the camera looks down the axis of the plume.
    crown = bone("Crown", [(200, .24, .04), (405, .5, .29), (420, .5, .32),
                           (520, .94, .9), (600, 1, 1), (750, 1.05, .77), (970, 1.13, .13)],
                 [(200, 0), (355, 100), (515, 230), (695, 332), (960, 410)])

    def jet(width, offset):
        def point(i, t, k):
            a = tau*i/4 + 3*t + .26*sin(i*8) + .2*sin(pi*t)
            spread = sin(pi*t)**.55
            r = 10 + 23*(1-t)**3 + (77+11*sin(i*4))*t**3
            z = (172+16*cos(i*5))*sin(1.92*t) + 5 - 19*t**7
            side = (offset + width*k)*spread*(.85+.45*t)
            return (r*cos(a) - side*sin(a), r*sin(a) + side*cos(a), z + side*.45)
        return strips(4, 32, point, 1.5)
    lift = [(200, 0), (355, .48), (418, .56), (493, 1), (625, .91), (795, .42), (945, 0)]
    layer(crown, jet(42, 0), stream, (.03, .17, .56), lift)
    layer(crown, jet(21, 0), stream, (.04, .55, .60), lift)
    layer(crown, jet(7, 12), edge, FOAM, lift)
    layer(0, disk(104, 16), glow, (.19, .82, 1),
          [(210, 0), (419, .35), (420, 1), (495, 1), (630, 0)])

    # Low broken lip, with a second, slower inner ripple. Keep the centre open.
    wake = bone("BreakingWave", [(420, .15, .2), (520, .54, .9), (650, .84, 1),
                                 (835, .98, .88), (1130, 1.03, .81)],
                [(420, 18), (725, 63), (1120, 83)])

    def breakers(radius, width, height):
        def point(i, t, k):
            a = tau*(i + (.96+.23*cos(4*i))*t)/9 + .07*sin(3*i) + .006*(radius-164)
            crest = sin(pi*t)**.65 * (.89+.21*cos(13*t+5*i))
            r = radius + 9*sin(5*i+4*t) + (k*width + 4*sin(11*t+i))*crest
            z = 9 + .105*r + (height + 6*cos(5*i) + k*7)*crest + 4*sin(15*t+i)*crest
            return polar(a, r, z)
        return strips(9, 24, point)
    break_keys = [(420, 0), (510, .7), (675, .97), (790, .78), (1010, .26), (1160, 0)]
    layer(wake, breakers(164, 37, 10), stream, BLUE, break_keys)
    layer(wake, breakers(173, 23, 16), stream, JADE, break_keys)
    layer(wake, breakers(176, 9, 22), edge, FOAM, break_keys)
    layer(wake, breakers(132, 12, 10), stream, (.13, .59, .79),
          [(525, 0), (750, .69), (960, .45), (1220, 0)])

    def spray(i, t, k):
        a = i*tau/13 + .18*sin(i*6.8) + (.48+.28*cos(6*i))*t
        r = 44 + (106+40*cos(7*i))*t
        h = (47+24*cos(5*i))*sin(pi*t)
        w = k*10*sin(pi*t)**.65
        return r*cos(a)-w*sin(a), r*sin(a)+w*cos(a), 10+.105*r+h+w
    layer(wake, strips(13, 16, spray), stream, (.37, .81, .98),
          [(425, 0), (503, .94), (607, .86), (738, 0)])

    def droplets(name, start, stop, rate, z, speed, gravity, life, size, burst=False):
        keys = ([(start-1, 0), (start, rate), (stop, 0)] if burst else
                [(start, 0), (start+30, rate), (stop-36, rate), (stop, 0)])
        return dict(name=name, parent=0, pivot=(0, 0, z), tex_id=0, l=35, w=35,
                    speed=speed, variation=.33, lat=57, grav=gravity, life=life,
                    head_or_tail="Head", filter_mode="Additive", squirt=burst,
                    rate=[(0, 0), *keys, (END, 0), (END+10, 0), (END+110, 0)],
                    c1=FOAM, c2=(.31, 1, .89), c3=(.14, .45, 1), alpha=(255, 225, 0),
                    scale=(size, size*.71, 0))

    return dict(name="WhaleMaelstrom", bounds_radius=275,
                sequences=[("Birth", 0, END, True), ("Death", END+10, END+110, True)],
                textures=[r"dafeiyu\textures\WhaleMist.blp", r"dafeiyu\textures\WhaleFoam.blp",
                          r"dafeiyu\textures\WhaleUndercurrent.blp"],
                tex_anims=[[(0, 0., 0., 0.), (END, -2.7, 0., 0.)]],
                bones=bones, materials=materials, geosets=geos, geoset_anims=anims,
                emitters=[droplets("Bubbles", 125, 390, 54, 12, 174, 120, .35, 12),
                          droplets("Spray", 455, 456, 37, 56, 370, 940, .61, 15, True),
                          droplets("Mist", 540, 780, 70, 143, 182, 1050, .48, 11)])


if __name__ == "__main__":
    textures()
    raw = codec.compile_model(build())[1]
    (ROOT / "models/WhaleMaelstrom.mdx").write_bytes(raw)
    print("WhaleMaelstrom.mdx", len(raw), "bytes")
