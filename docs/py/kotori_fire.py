"""Bake H016 fire into BLP1. No external art inputs. SciPy is only used offline."""
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.fft import dctn, idctn
from scipy.ndimage import gaussian_filter, map_coordinates

from pojun_textures import noise, saturate
from war3_art_lib import encode_blp1_paletted


DEST = Path(__file__).resolve().parents[2] / "map/resource/wave/textures"


def save(name, opacity, heat=None):
    data = np.full((*opacity.shape, 4), 255, dtype=np.uint8)
    if heat is not None:
        # Straight alpha. Keep colour values on a short ramp before generating the mips.
        ramp = np.array([[47, 3, 10], [129, 9, 10], [218, 22, 6], [255, 58, 5],
                         [255, 115, 10], [255, 170, 29], [255, 221, 101], [255, 251, 205]])
        v = np.round(saturate(heat)*63)/9
        for i in range(3):
            data[:, :, i] = np.interp(v, np.arange(len(ramp)), ramp[:, i])
    data[:, :, 3] = np.round(255*saturate(opacity))
    (DEST / ("Kotori"+name+".blp")).write_bytes(encode_blp1_paletted(Image.fromarray(data)))


def combustion():
    """Advect heat and soot with a buoyant velocity field, then bake 16 time samples.
    The projected velocity is divergence-free. A source on the lower boundary feeds
    fresh fuel only during ignition, so the final puff rolls over and cools in place.
    """
    n = 128
    y, x = np.mgrid[:n, :n].astype(np.float32)
    u, v, heat, soot = np.zeros((4, n, n), dtype=np.float32)
    eigen = 2*np.cos(math.pi*x/n)+2*np.cos(math.pi*y/n)-4
    eigen[0, 0] = 1
    rng = np.random.default_rng(1609)
    def turbulence():
        return gaussian_filter(rng.standard_normal(x.shape).astype('f'), 2)
    # Three staggered jets make a single rolling billow instead of an expanding disk.
    sources = [(53, 90, -.28), (71, 94, .34), (64, 88, .11)]
    shade = saturate((1-np.hypot((x-64)/62, (y-64)/62))*5)
    ash, flame, temp = np.zeros((3, 512, 512), dtype=np.float32)
    for i in range(80):
        for j, (cx, cy, lateral) in enumerate(sources):
            force = saturate((33-i-6*j)/10)
            # A diffuse ignition front breaks up into vortices as it rises.
            fuel = np.exp(-((x-cx)**2+(y-cy)**2)/226)*force
            heat = np.maximum(heat, fuel*(1.26+.94*turbulence()))
            soot = np.maximum(soot, fuel*1.4)
            u += fuel*lateral
            v -= fuel*(.36+j*.13)
        v -= .126*heat+.019*soot
        omega = np.gradient(v, axis=1)-np.gradient(u, axis=0)
        gy, gx = np.gradient(abs(omega))
        spin = .25*omega/(np.hypot(gx, gy)+.001)
        u += spin*gy + .46*turbulence()
        v -= spin*gx + .46*turbulence()
        div = np.diff(u, axis=1, prepend=0.) + np.diff(v, axis=0, prepend=0.)
        pressure = idctn(dctn(div.astype('f'))/eigen)
        u[:, :-1] -= np.diff(pressure, axis=1)
        v[:-1, :] -= np.diff(pressure, axis=0)
        u[:, -1] = 0
        v[-1, :] = 0
        back = (y-v, x-u)
        def advect(field):
            return map_coordinates(field, back, order=1, mode='constant')
        heat, soot = advect(heat)*.957, advect(soot)*.984
        u, v = advect(u)*.983, advect(v)*.983
        if i % 5 == 4:
            row, col = divmod(i//5, 4)
            area = np.s_[row*n:(row+1)*n, col*n:(col+1)*n]
            density = soot + .95*(soot-gaussian_filter(soot, 2))
            ash[area] = saturate(1.5*density)*shade
            temp[area] = np.sqrt(heat)*.86 + .23*(heat-gaussian_filter(heat, 3))
            flame[area] = saturate(heat*3.8)*shade
    save("Fume", ash)
    save("Combust", flame, temp)


def eclipse_maps():
    """R: ragged charcoal silhouette, luminous sheared crust, muzzle diffraction."""
    # The three longitudinal maps share exactly the same eroded boundary.
    v, u = np.mgrid[-1:1:128j, 0:1:512j]
    long = noise(u, v*1.08, 162)
    grit = noise(3*u + .047*long, v*2.6+.19*long, 313)
    ripple = .065*long + .048*grit + .033*noise(7*u, v, 16)
    d = abs(v) - .709 + ripple
    mask = saturate((1-abs(v))*12)
    save("Coal", saturate(.7 - d*21)*mask)
    marble = noise(2*u+.038*grit, 1.7*v+.21*long+.048*grit, 83)
    chips = saturate((abs(marble+.31*long)-.84)*5)
    seams = np.exp(-((marble+grit*.31)/.068)**2)*saturate(2*long-.18)
    rim = np.exp(-((d+.014)/.041)**2)
    save("Vein", mask*(rim + (chips+.44*seams)*saturate(-d*15)))
    save("Penumbra", mask*np.exp(-((d-.035)/.19)**2)*saturate(.72+.7*grit+.42*long))
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r = np.hypot(x, y)
    flare = np.exp(-abs(y)*105-abs(x)*2) + .38*np.exp(-abs(y)*24-abs(x)*4.5)
    beams = np.zeros_like(x)
    for a, width in [(1.15, 7), (-.29, 6), (-1.02, 11)]:
        beams += .24*np.exp(-width*abs(y*np.cos(a)+x*np.sin(a))*1.7-4*r)
    save("Glint", saturate((1-r)*4)*(flare+beams+np.exp(-125*r*r)+.18*np.exp(-r*r*16)))

    # After the lance passes, a sheet of hot ground dust shears out on both sides.
    # Use the same noise field at successive ages and shear it faster towards the top.
    y, x = np.mgrid[-1:1:64j, -1:1:64j]
    dust = np.zeros((256,256))
    for i in range(16):
        t = i/15
        u = x-.47*t*(.84-y)
        v = y+.65*t
        w = noise(.79*u+.43,.63*v-.72,381)
        g = noise(1.36*u+.13*w, 1.17*v+.15*w,47)
        foam = noise(2.1*u+.18*g, 2.5*v+.17*w,511)
        d = np.hypot(x*.88,(y-.19+.37*t)*1.34)
        strength = (.53+.21*t-d+.31*w+.19*g+.125*foam)*2.15
        feather = saturate((.97-np.hypot(x,y))*3.65)
        iy,ix = divmod(i,4)
        dust[64*iy:64*iy+64,64*ix:64*ix+64] = saturate(strength)*feather**1.25
    save("Drift", dust)


def bake():
    eclipse_maps()
    # All U-scrolling materials are periodic in X. Their geometry supplies the tip taper.
    y, x = np.mgrid[-1:1:256j, 0:1:512j]
    w = noise(x, y*.48, 875)
    r = noise(x+.073*w, y*.58+.16*w, 864)
    s = noise(x+.082*r, y*.46+.25*r, 101)
    t = noise(x+.08*s, y*1.15+.4*r, 261)
    v = y + .17*r + .084*s
    mask = saturate((1-np.abs(y))*9)
    # A ragged, open combustion front, hottest along the inner lip.
    front = 1.04 - 1.31*np.abs(v) + .32*s + .23*t + .1*w
    ridge = .15*np.exp(-((front-.21)/.071)**2)
    save("Flare", saturate((front-.035)*4)*mask, front*.88+ridge-.09)
    save("Heat", saturate(1.3-1.29*abs(v)+.46*r+.31*t)*mask)
    hot = 1.05-abs(y+.042*t)*2.0
    save("Blade", mask*saturate(hot*1.8+.47*r+.34*t), .87*hot+.31*s+.23*t)
    # Break up reflected light on the surface. No texture scrolling on radial masks.
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    radius, a = np.hypot(x, y), np.arctan2(y, x)/math.tau
    w = noise(x*.68, y*.65, 62)
    r = noise(a+.018*w, radius*.33+.05*w, 644)
    s = noise(3*a+.035*r, radius*.44+.11*r, 383)
    v = radius-.69+.063*r+.043*s
    edge = saturate((1-radius)*8)*saturate(radius*7)
    fire = np.exp(-((v+.055)/.14)**2) + .36*s + .24*w + .2*r
    bands = np.exp(-(v/.032)**2)*(.63+.32*r)+np.exp(-((v+.1)/.21)**2)*saturate(fire*1.6-.57)
    layer_noise = noise(x*1.3+.13*w, y*1.3-.18*w, 421)
    save("Surge", bands*edge*saturate(.81+.62*layer_noise), .68*fire+.17*np.exp(-(v/.038)**2))
    save("Scorch", saturate(1.85-radius*1.96+.36*layer_noise+.16*w)*saturate((1-radius)*9))
    y, x = np.mgrid[-1:1:128j, -1:1:128j]
    r = x*x+y*y
    save("Glow", (.72*np.exp(-r*5)+.39*np.exp(-r*25))*saturate(5*(1-r)))
    # Small, clustered shards retain contrast after mip filtering at game distance.
    rng = np.random.default_rng(14013)
    cluster = np.zeros_like(r)
    for _ in range(9):
        cx, cy = np.clip(rng.normal(0, .36, 2), -.86, .86)
        d = rng.uniform(.015, .035)
        cluster += np.exp(-((x-cx)**2+((y-cy)*.46)**2)/d**2)
    save("Cinder", cluster*saturate((1-r)*9))
    combustion()


if __name__ == "__main__":
    bake()
