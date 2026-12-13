"""Build only H012's two hit cues and its short, synthesized metal chime."""
import math
import random
import struct
import wave

from build_shunguang import Mesh, OUT, material, write_model


def polar(angle, distance, z, side=0):
    c, s = math.cos(angle), math.sin(angle)
    return (distance*c-side*s, distance*s+side*c, z)


def build_cue(seal):
    end = 600 if seal else 560
    spec = dict(
        name="SixfoldSeal" if seal else "EchoFlash", bounds_radius=420 if seal else 240,
        sequences=[("Birth", 0, end, True), ("Death", end+10, end+110, True)],
        textures=[r"shunguang\textures\Ripple.blp", r"shunguang\textures\Glint.blp"],
        materials=[material(0, "Blend"), material(0, "AddAlpha"), material(1, "AddAlpha")],
        bones=[dict(name="Focus", pivot=(0, 0, 0),
                    scl=([(0, .89), (90, 1), (400, 1), (505, .92), (end, .85)] if seal
                         else [(0, .32), (221, .55), (370, 1.08), (end, .85)]))],
        geosets=[], geoset_anims=[])

    def add(mesh, mat, color, gain):
        # Let the two orange W arcs separate before the blue-white cross peaks.
        keys = [(35, .94), (310, .72), (425, 1), (525, .18)] if seal else [(180, 0), (350, 1), (423, .9)]
        alpha = [(0, 0)] + [(t, gain*a) for t, a in keys] + [(end, 0), (end+10, 0), (end+110, 0)]
        spec["geoset_anims"].append(dict(geoset_id=len(spec["geosets"]), color=color, alpha=alpha))
        spec["geosets"].append(dict(geo=mesh.geo, material_id=mat, bone_id=0, unselectable=True))

    # One dark underlay, then a colored fringe and a fine gold edge. No full-screen wash.
    for layer, (width, color) in enumerate([(25, (.036, .055, .14)), (14, (.22, .75, 1)), (6, (1, .78, .34))]):
        mesh = Mesh()
        if seal:
            for k in range(6):
                a = k * math.tau/6
                z = 18 + 2*layer
                mesh.strip([tuple(polar(a+.082+(.88*i/28), 313+sign*width, z)
                                  for sign in (-1, 1)) for i in range(29)])
                for sign in (-1, 1):
                    mesh.strip([tuple(polar(a, r, z, b*width*.56+sign*d)
                                      for b in (-1, 1)) for r, d in [(264, 0), (307, 16), (330, 0)]])
        else:
            for sign in (-1, 1):
                angle = sign * .79
                mesh.strip([tuple(polar(angle, r, 155+.24*r+layer*2, b*width*weight*1.65)
                                  for b in (-1, 1)) for r, weight in
                            [(-164, .01), (-79, .68), (0, 1.45), (79, .68), (164, .01)]])
        add(mesh, min(1, layer), color, .94 if layer != 1 else .73)

    stars = Mesh()
    for k in range(6 if seal else 1):
        x, y, z = polar(k*math.tau/6, 306 if seal else 0, 26 if seal else 165)
        sz = 31 if seal else 88
        stars.face([(x+i*sz, y+j*sz, z) for i, j in [(-1,-1), (1,-1), (1,1), (-1,1)]])
    add(stars, 2, (1, .9, .58), .91)
    write_model(spec)


def chime():
    # A brushed transient followed by two short inharmonic resonances. No sampled audio.
    rate, duration = 44100, .32
    rng = random.Random(1212)
    samples = []
    prev = 0
    for i in range(int(rate * duration)):
        t = i / rate
        noise = rng.uniform(-1, 1)
        v = .13*(noise-prev)*math.exp(-110*t)
        prev = noise
        for onset, pitch, gain in [(0, 1440, .54), (.042, 2160, .46)]:
            dt = t-onset
            if dt < 0:
                continue
            for ratio, amp, decay in [(1, .76, 18), (1.47, .32, 32), (2.68, .23, 46), (3.92, .09, 65)]:
                v += (gain*amp*min(1, dt*700)*math.exp(-dt*decay)
                      * math.sin(math.tau*pitch*ratio*dt))
        samples.append(v * min(1, (duration-t)*70))
    scale = 19000 / max(map(abs, samples))
    path = OUT / "audio" / "EchoChime.wav"
    path.parent.mkdir(exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes(struct.pack("<%dh" % len(samples), *(round(v*scale) for v in samples)))


if __name__ == "__main__":
    build_cue(False)
    build_cue(True)
    chime()
