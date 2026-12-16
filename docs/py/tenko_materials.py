"""天狐技能共用的 BLP1。亮度由直通 Alpha 控制，烟与花瓣按生命期逐格播放。"""
from math import cos, sin, tau

import numpy as np
from PIL import Image, ImageDraw

from fang_vfx import DEST
from war3_art_lib import encode_blp1_paletted


def save(name, alpha, color=255):
    data = np.empty((*alpha.shape, 4), np.uint8)
    data[..., :3] = color
    data[..., 3] = np.uint8(np.clip(alpha*255+.5, 0, 255))
    (DEST / "textures" / ("Tenko" + name + ".blp")).write_bytes(
        encode_blp1_paletted(Image.fromarray(data)))


def textures():
    rng = np.random.default_rng(17031)
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r, a = np.hypot(x, y), np.arctan2(y, x)
    edge = np.clip((.99-r)*11, 0, 1)
    # Stacked, domain-warped waves break up both the silhouette and the smoke density.
    noise = np.zeros_like(x)
    for freq in (7, 15, 31, 64, 130):
        for angle in rng.uniform(0, tau, 5):
            u = x*cos(angle) + y*sin(angle)
            noise += .23*(7/freq)**.56*np.sin(freq*u + rng.uniform(0, tau) + 1.7*noise)
    cloud = np.clip(1.18 - r*1.3 + .73*noise, 0, 1)
    save('Soot', edge*cloud*(.88+.16*np.sin(6*noise + 7*r)))

    # Separate fissures don't rotate with the shock front.
    mask = Image.new("L", (256, 256))
    pen = ImageDraw.Draw(mask)

    def split(px, py, angle, steps, branch=False):
        for j in range(steps):
            d = rng.uniform(5, 12)
            turn = angle + rng.uniform(-.79, .79)
            qx, qy = px + d*cos(turn), py + d*sin(turn)
            width = 1 if branch else 1 + int(3.6*(1-j/steps)**1.8)
            pen.line([(px, py), (qx, qy)], fill=int(255-84*j/steps), width=width)
            if not branch and j % 3 == 1:
                split(qx, qy, turn + rng.choice([-1, 1])*1.14, rng.integers(2, 6), True)
            px, py = qx, qy

    for i in range(13):
        split(128, 128, i*tau/13+rng.uniform(-.2, .2), rng.integers(9, 18))
    save('Rift', edge*(np.asarray(mask)/255 + .41*cloud**2))


    # Irregular edge of the shock front. Breaks in the foam expose the cracks beneath.
    d = r-.798-.018*np.sin(5*a+.82)-.062*noise
    curl = 6*a+3.2*r+noise
    foam = np.exp(-(d/.086)**2)*(.38+.39*np.sin(curl)+noise)
    torn = np.exp(-((d+.034*noise)/.023)**2)*(.74+.42*np.sin(3*a+r))
    splinters = np.maximum(0,np.sin(97*a+np.sin(19*a)+12*r))**9
    save("Seal", edge*(foam+torn+.74*splinters*np.exp(-(d/.17)**2)*(.7+noise)))
    # Diffuse lens bloom and compact, needle-sharp contact flash.
    y, x = np.mgrid[-1:1:128j, -1:1:128j]
    r = np.hypot(x, y)
    haze = np.exp(-r*r*5.8)*np.clip(6*(1-r),0,1)
    save("Halo", .5*haze+.57*np.exp(-r*r*18))
    flare = np.exp(-r**2*72)+.36*haze
    for v, u in [(x,y),(y,x),((x+y)*.72,(x-y)*.72)]:
        flare += 1.3*np.exp(-abs(v)*94-abs(u)*4)
    save("Glint", flare*np.clip((1-r)*10,0,1))
    currents(rng)
    sprites(rng)
    mask_paint()
    plume(rng)

    # One paper panel per facet. Dark ribs and narrow lacquered hems frame the wick.
    v, u = np.mgrid[-1:1:64j, -1:1:64j]
    silk = np.exp(-1.89*v*v-.46*u*u)*(.89+.11*np.cos(32*v))
    rgb = [154,12,23] + silk[...,None]*[101,175,56]
    rgb[(abs(u)>.89) | (abs(v)>.86)] = (66,14,24)
    rgb[(abs(abs(v)-.78)<.052) | (abs(abs(u)-.83)<.034)] = (255,199,74)
    rgb[abs(u)+3*abs(v)<.8] = (255,239,157)
    paper = Image.fromarray(np.uint8(rgb)).convert("RGBA")
    (DEST / "textures/TenkoPaper.blp").write_bytes(encode_blp1_paletted(paper))


def currents(rng):
    """Seamless U. Two independent scroll rates carry bright filaments through the mist."""
    v, u = np.mgrid[-1:1:128j, 0:1:256j]
    u *= 2*np.pi
    w = v+.075*np.sin(2*u+v*8)+.049*np.sin(3*u-v*6)+.018*np.sin(8*u+v*6)
    wet = .3*np.exp(-(w/.47)**2)
    silk = .43*np.exp(-((w-.09)/.165)**2)
    for i in range(34):
        phase = rng.uniform(0, 2*np.pi)
        freq = rng.integers(1,5)
        y = w - rng.uniform(-.86,.9) + .16*np.cos(freq*u+phase+v)
        lens = (.5+.5*np.sin(phase+u))**3
        wet += lens*.39*np.exp(-(y/rng.uniform(.04,.16))**2)
        silk += lens*.87*np.exp(-(y/rng.uniform(.009,.046))**2)
    fade = np.clip(1-np.abs(v)**2, 0,1)
    save("Wake", silk*fade)
    save("Mist", wet*fade**1.8)


def sprites(rng):
    """Advect the smoke's edge between frames instead of scaling a single puff."""
    y, x = np.mgrid[-1:1:64j,-1:1:64j]
    radius = np.hypot(x,y)
    smoke = np.zeros((256,256))
    leaves = np.zeros_like(smoke)
    modes = [(rng.uniform(0,6.28),rng.uniform(0,6.28),f)
             for f in (5,11,24,53,96) for _ in range(4)]
    for i in range(16):
        q = i/15
        row, col = divmod(i,4)
        tile = np.s_[row*64:(row+1)*64,col*64:(col+1)*64]
        a = np.arctan2(y,x) + 1.7*q*(1-radius)
        s, t = radius*np.sin(a), radius*np.cos(a)
        fume = np.zeros_like(x)
        for phase, theta, freq in modes:
            k = s*np.sin(theta)+t*np.cos(theta)
            fume += .29*(5/freq)**.56*np.sin(phase+k*freq+q*3+.92*fume)
        density = .99 - radius*1.11 + .53*fume - q*.34
        smoke[tile] = np.clip(density*1.6,0,1)*np.clip((.94-radius)*10,0,1)
        # A folded, pointed petal, with one lit side. It flips twice while falling.
        a = 6.55*q + .23
        u, v = x*np.cos(a)+y*np.sin(a), y*np.cos(a)-x*np.sin(a)
        u -= .29*(v*v-.18)
        hw = .42*(.19+.81*abs(np.cos(6.9*q)))*np.clip(1-(v/.8)**2,0,1)**.68
        leaves[tile] = np.clip((hw-abs(u))*26,0,1)*np.where(u<0,1,.57)
    save("Smoke", smoke)
    save("Petal", leaves)


def mask_paint():
    """Paint a convex fox mask in UV space. The mesh forms the muzzle and upright ears."""
    v, x = np.mgrid[0:1:128j,-1:1:128j]
    u = abs(x)
    shadow = np.clip(u**3*.57 + .39*v**3 + .07*np.sin(8*v+x*3),0,1)
    color = [255,251,219] - (np.floor(18*shadow)/18)[...,None]*[119,124,69]
    scarlet, ink, gold = (196,19,48), (35,14,42), (255,182,44)
    color[(v<.25)&(u>.39)&(u<.85)] = scarlet
    color[(v<.21)&(u>.62)&(u<.74)] = gold
    # Swept lids, gold pupils, cheek paint and a red jewel split by a gold slash.
    eye = .626 - .263*(u-.2) - .13*(u-.55)**2
    lid = np.clip(1-((u-.49)/.4)**2,0,1)
    color[(u>.14)&(abs(v-eye+.061)<.049*lid)] = scarlet
    color[abs(v-eye)<.057*lid] = ink
    color[abs(v-eye)+abs(u-.42)*.57<.036] = gold
    color[(u>.34)&(abs(v-.905+.34*u)<.052*lid)] = scarlet
    color[(u>.47)&(abs(v-1.015+.37*u)<.041*lid)] = scarlet
    color[(u+.83*abs(v-.384))<.144] = scarlet
    color[(u+.58*abs(v-.384))<.051] = gold
    color[(u+abs(v-.812)*1.7)<.11] = ink
    color[(v>.81)&(v<.90)&(u<.022)] = ink
    color[(v>.908)&(u<.21)] = scarlet
    save("Mask", np.ones_like(u), np.uint8(color))


def plume(rng):
    """Lacquer-red underside, amber spine and split ivory ends on the ghost tails."""
    v,u = np.mgrid[-1:1:128j,0:1:256j]
    axis = v+.105*np.sin(5*u+v*4)+.036*np.sin(14*u+v*8)
    f = np.zeros_like(v)
    for j in range(61):
        phase = rng.uniform(0,6.28)
        strand = axis-rng.uniform(-.99,.99)+.12*np.sin(7*u+phase)
        f += np.exp(-(strand/rng.uniform(.012,.045))**2)*(.5+.5*np.sin(8*u+phase))
    heat = .23*np.exp(-((axis-.26)/.53)**2)+.38*u+.11*f
    heat += .35*np.clip(6*(u-.67+.08*np.sin(v*17)+.08*axis),0,1)
    temp = np.clip(heat*35,0,35).astype(np.int32)/35
    rgb = np.stack([69+186*np.minimum(1,1.58*temp),13+203*temp**2.46,48+95*temp**2],axis=-1)
    alpha = np.clip((.8-abs(axis)+.11*f)*8,0,1)*np.clip(11*u*(1-u),0,1)
    save("Plume",alpha,np.uint8(rgb))
