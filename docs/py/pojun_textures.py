"""Procedural, straight-alpha BLP1 textures for the warlord's particle and mesh layers."""
from math import tau

import numpy as np
from PIL import Image

from war3_art_lib import encode_blp1_paletted


def saturate(x):
    return np.clip(x, 0, 1)


def noise(x, y, seed, octaves=5):
    """Smooth turbulence with period 1 along U, including after coordinate warping."""
    grid = np.random.default_rng(seed).uniform(-1, 1, (256, 256))
    total = 0
    for level in range(octaves):
        n = 4 << level
        u, v = x*n, y*n
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        u, v = u-i, v-j
        u, v = u*u*(3-2*u), v*v*(3-2*v)
        a = grid[j % 256, i % n]*(1-u) + grid[j % 256, (i+1) % n]*u
        b = grid[(j+1) % 256, i % n]*(1-u) + grid[(j+1) % 256, (i+1) % n]*u
        total += (a*(1-v)+b*v)*.55**level
    return total


def bake(directory):
    def save(name, alpha, heat=None, stops=None):
        a = np.uint8(saturate(alpha)*255)
        rgb = np.full((*a.shape, 3), 255, dtype=np.uint8)
        if heat is not None:
            # Keep distinct RGB even at the transparent edge, quantize the ramp before mips.
            palette = np.array(stops)
            f = np.round(saturate(heat)*63)/63
            for c in range(3):
                rgb[..., c] = np.interp(f, np.linspace(0, 1, len(stops)), palette[:, c])
        image = Image.fromarray(np.dstack((rgb, a)))
        (directory / (name+".blp")).write_bytes(encode_blp1_paletted(image))

    # Hot core, oxidised fringe and streaks travelling at different frequencies.
    y, u = np.mgrid[-1:1:128j, 0:1:256j]
    bend = noise(u, y*.56, 14)
    v = y + .22*bend + .085*noise(u, y, 24)
    filaments = noise(u, v*2.4, 9) + .45*noise(u*2, y*4, 21)
    hot = saturate(.92-abs(v)*1.15+.48*filaments)
    save("Flare", (hot**1.8+.12)*saturate(5*(1-abs(y))), hot,
         [(255,63,29),(255,145,41),(255,222,103),(255,255,243)])
    save("Silk", np.exp(-5.8*v**2)*saturate(.71+filaments*.34)*saturate(5*(1-abs(y))))
    save("Edge", saturate((.74-abs(v)+filaments*.22)*3.1)*saturate(6*(1-abs(y))))
    # Broken, twisted flame filaments on the outer edge of the blade and wings.
    tongues = noise(u+.035*filaments, v*1.2+.19*np.sin(tau*u), 48)
    burn = saturate(.73-abs(v)+.29*filaments+.42*tongues)
    save("Corona", saturate(burn*1.7)*saturate((1-abs(y))*7), burn,
         [(235,38,15),(255,79,9),(255,159,32),(255,224,140)])
    # One side of the wave is a compressed bright lip, the other rolls into eddies.
    # Advect U along the ridge, then warp the transverse coordinate back into it.
    y, u = np.mgrid[-1:1:128j, 0:1:512j]
    b = noise(u, .58*y, 117)
    q = u + .079*b + .052*np.sin(3*tau*u+3.7*y)
    v = y + .25*b + .11*noise(q, y*.85, 150)
    vort = noise(q, v*1.42, 53)
    wisps = noise(u*2+vort*.09, v*3+b*.18, 64)
    lip = v - .31 - .21*vort
    crest = np.exp(-48*lip**2)*(.89+.25*wisps)
    foam = saturate(.35 + .82*vort + .26*wisps - .78*abs(v+.2))
    cut = saturate(1.04-abs(y)**2)*saturate((1-abs(y))*8)
    save("Surge", cut*(crest+foam+.13*np.exp(-3*v*v)), crest+.53*foam,
         [(145,18,12),(255,60,13),(255,157,42),(255,242,192)])
    # Eroded hot stream, pinched into filaments only at its leading folds.
    folded = abs(v+.31*vort-.16*wisps)
    heat = saturate(.55-1.1*folded+.45*vort+.22*wisps)
    save("Crest", cut*(.19*np.exp(-3*folded)+heat*1.55), heat,
         [(176,14,29),(246,44,10),(255,132,21),(255,224,102)])
    # A charred surface, with a separate incandescent layer in the seams.
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r, angle = np.hypot(x,y), np.arctan2(y,x)
    warp = noise(x, y, 70)
    grain = noise(x*2, y*2, 37, 6)
    scatter = noise(x*.8+warp*.13, y*.8+grain*.07, 51)
    d = r + .102*warp + .058*grain
    border = saturate((1-r)*10)
    soil = saturate(.54+.28*scatter+.35*grain)
    save("Ash", saturate((.9-d)*2.4) * (.43+.6*soil)*border, soil,
         [(31,22,32),(67,47,47),(114,65,45),(171,99,58)])
    # Tangled fracture network with islands of unbroken stone between hot seams.
    p, q = x+.046*warp+.018*grain, y+.058*scatter-.021*grain
    first, second = np.full_like(r, 10), np.full_like(r, 10)
    for cx,cy in np.random.default_rng(82).uniform(-1,1,(81,2)):
        d2 = (p-cx)**2 + (q-cy)**2
        second = np.minimum(second, np.maximum(first, d2))
        first = np.minimum(first, d2)
    fissure = np.sqrt(second)-np.sqrt(first)
    veins = (.68*np.exp(-87*fissure)+.34*np.exp(-21*fissure))*saturate(1.25-d+.48*grain)
    specks = saturate((grain+.3*scatter-.61)*4)*saturate((.87-d)*5)
    save("Lava", (veins+specks+.26*np.exp(-3*r*r))*border, soil,
         [(194,34,11),(255,63,5),(255,135,12),(255,221,95)])

    # PRE2 head and tail sprites. Tails point along V with the bright end at v=0.
    y, x = np.mgrid[-1:1:64j, -1:1:64j]
    r = np.hypot(x,y)
    save("Coal", np.exp(-6*r*r)*.62+saturate(1-r*3.4))
    save("Streak", np.exp(-8*x*x)*saturate(1-y)*saturate((1+y)*5)*(1-y)*.6)
    save("Glow", (np.exp(-4*r*r)+.4*np.exp(-17*r*r))*saturate((1-r)*5))
    # Fragments separate and tumble independently as the parent sprite moves.
    rng = np.random.default_rng(29)
    motes = rng.uniform(-1,1,(6,5))
    frames = []
    for t in np.linspace(0,1,16):
        flecks = np.zeros_like(x)
        for dx, dy, angular, size, spin in motes:
            a = tau*(angular+t*spin*.48)
            u, v = x-(.42+.56*t)*dx, y-(.46+.50*t)*dy+.16*t*t
            d = ((u*np.cos(a)+v*np.sin(a))/.038)**2 + ((v*np.cos(a)-u*np.sin(a))/(.078+.039*size))**2
            flecks += (1+.32*size)*(.98*np.exp(-d)+.19*np.exp(-d*.15))
        frames.append(flecks*saturate((1-np.maximum(abs(x),abs(y)))*9))
    save("Flecks", np.block([frames[j:j+4] for j in range(0,16,4)]))
    # Sixteen related frames, evolving by advection rather than sixteen unrelated noise seeds.
    y, x = np.mgrid[-1:1:96j, -1:1:96j]
    clouds, fire, rock, light = [], [], [], []
    for frame in range(16):
        t = frame/15
        envelope = saturate((.96-np.hypot(x,y))*6)
        a = noise(x*.52+t*.12, y*.57+t*.30, 82)
        b = noise(x*.78+.2*a, y*.85+t*.46, 61)
        density = saturate(1.18-1.32*np.hypot(x,y)+.46*a+.32*b)
        clouds.append(envelope*density**1.2)
        # Curl the upper half around a rising vortex. The core tears into thin folds
        # and cools while its base dwindles, instead of inflating a round sprite.
        h = y-.19+.65*t
        spin = (1.1+4*t)*np.exp(-3.8*((x+.13)**2+(h+.16)**2))
        q = x*np.cos(spin)-h*np.sin(spin)
        v = x*np.sin(spin)+h*np.cos(spin)
        f = noise(q*.68+.14*b, v*.42+t*.66, 13)
        tongue = abs(x+.16*a+.16*f+.09*np.sin(7*y+10*t))
        core = saturate(1.09-1.39*tongue-.83*abs(h)+.57*f+.27*b-.45*t)
        fire.append(core*envelope)
        # A tumbling piece of slag with a glowing fracture along one facet.
        theta = 3.9*t
        px = (x*np.cos(theta)+y*np.sin(theta))*(1.1+.40*np.sin(8*t))
        py = (y*np.cos(theta)-x*np.sin(theta))*1.31
        edge = np.maximum.reduce((px-.58, -.83*px+.55*py-.64, -py-.72,
                                  py+.4*px-.62, -.56*px-.85*py-.67))
        rock.append(saturate(-24*edge)*envelope)
        light.append(.10+.12*f+.23*(px+py>.2)+.38*(py<-.27)+.7*np.exp(-380*(edge+.073)**2))
    def atlas(frames):
        grid = np.block([frames[j:j+4] for j in range(0,16,4)])
        return np.asarray(Image.fromarray(np.float32(grid)).resize((256,256), Image.Resampling.BILINEAR))
    smoke = atlas(clouds)
    save("Smoke", smoke, smoke, [(88,64,57),(167,127,111),(237,202,152)])
    flame = atlas(fire)
    save("Combust", flame, flame, [(245,32,3),(255,95,12),(255,176,20),(255,249,151)])
    save("Slag", atlas(rock), atlas(light),
         [(30,15,23),(67,36,38),(142,57,24),(240,106,22),(255,191,88)])
