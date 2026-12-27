"""Render the combat cues from the project's original Foley. No music loop.
Each onset is timed relative to the corresponding Lua signal, in seconds.
Run from any working directory with Python 3 and numpy.
"""
from pathlib import Path
import math
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "map/resource/CourtAudio"
RATE = 22050


def source(name):
    p = HERE / "foley" / (name+".wav")
    if not p.is_file():
        p = HERE.parent / "skill_foley" / (name+".wav")
    with wave.open(str(p), "rb") as f:
        assert (f.getnchannels(), f.getsampwidth(), f.getframerate()) == (1, 2, RATE)
        y = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float)
    return y / np.max(np.abs(y))


def render(name, seconds, layers, body=None):
    n = round(RATE*seconds)
    t = np.arange(n, dtype=float) / RATE
    z = np.zeros(n)
    for clip, when, gain, speed, start, decay in layers:
        data = source(clip)
        time = t-when
        sample = (start+time*speed)*RATE
        env = np.where(time >= 0, np.exp(-np.maximum(0, time)/decay), 0.)
        z += gain*np.interp(sample, np.arange(len(data)), data, left=0., right=0.)*env
    if name == "Firmament":
        # Synchronize density and pressure with the visual charge. Move the
        # heaviest transient to the last quarter-second before release.
        src = source("cannon")
        u = np.clip(t/4.5,0,1)
        shot = np.interp(t*.827*RATE,np.arange(len(src)),src,left=0.,right=0.)
        z = .46*z + (.81+1.46*u**1.76)*shot
        z += .12*(1+u)*np.sin(math.tau*(66*t+3.72*t*t))*np.minimum(1,t/.035)
    if body:
        # Short, downward pressure transient, no sequence of musical notes.
        base, spread, tau, gain = body
        z += gain*np.sin(2*math.pi*(base*t+spread*tau*(1-np.exp(-t/tau))))*np.exp(-t/(2.9*tau))
    z -= np.mean(z)
    z = np.tanh(z*1.25)
    end = min(round(RATE*.095), n//3)
    z[-end:] *= np.linspace(1,0,end)**1.9
    z[:42] *= np.linspace(0,1,42)
    z *= min(.827/np.max(np.abs(z)), .113/np.mean(z*z)**.5)
    pcm = np.round(z*32767).astype("<i2")
    with wave.open(str(OUT/(name+".wav")), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(pcm.tobytes())
    return name, seconds, round(np.argmax(abs(pcm))/RATE, 3)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    # Short attacks alternate in timbre. The first and final ground breaks have
    # a lower body so a 4 Hz train does not become a continuous wall of noise.
    jobs = [
        ("Firmament", 4.54, [
            ("clasp",0,.52,.72,.056,.58),("wing",0,.68,.75,.01,.64),
            ("veil",.015,.64,1.14,.2,6.),("wash",.066,.52,.7,.0,2.4),
            ("drawlight",.347,.57,.91,.1,4.9),("air",.735,.54,.78,.024,2.1),
            ("flight",1.195,.37,.83,.017,.54),("veil",1.509,.42,1.06,.29,4.3),
            ("drawlight",1.892,.56,1.02,.15,4.2),("wing",2.11,.54,.83,.0,1.2),
            ("veil",2.83,.47,.83,.06,4.),("flight",2.847,.34,.97,.038,.79),
            ("drawlight",3.27,.45,.81,.224,4.2),("swell",3.99,.5,.93,.08,2.5),
            ("veil",4.16,.57,1.,.32,4.),("air",4.3,.39,.87,.21,2.)]),
        ("Eclipse", .78, [("drawlight",0,.85,1.08,1.04,1.2),("veil",.02,.51,.95,.91,.68),
                           ("wing",.053,.38,.65,.0,.73)]),
        ("Daybreak", 1.46, [("vortex",0,1.12,.97,.305,1.54),("strike",.011,.65,.78,.096,.62),
                            ("glass",.04,.43,1.14,.06,.93),("ice",.17,.52,.76,.017,.61),
                            ("veil",.21,.36,1.42,.61,.86)],(46,133,.047,.53)),
        ("Guard", .69, [("strike",0,1.01,.74,.041,.67),("clasp",.071,.51,.68,.06,.28),
                        ("steel",.029,.55,.81,.014,.4)],(85,203,.034,.37)),
        ("Quake", 1.14, [("rupture",0,.84,.78,.151,.81),("slag",.039,.82,.69,.074,.78),
                          ("stone",.14,.73,.88,.012,.36),("vortex",0,.39,1.43,.315,.37)],(52,211,.049,.63)),
        ("Volley", .68, [("flight",0,.84,1.45,.031,.51),("fletch",.047,.51,1.7,.03,.51),
                          ("bow",.105,.41,1.13,.031,.21),("notch",.163,.5,.84,.026,.41)]),
        ("Sever", .59, [("notch",0,.87,.97,.06,.29),("cut",0,.91,.86,.0,.38),("wing",.019,.77,1.13,.047,.38)]),
        ("StoneA", .33, [("slag",0,.95,1.37,.087,.16),("glass",.02,.44,1.61,.11,.13),
                          ("fire",.015,.5,1.52,.047,.1)], (108,175,.021,.32)),
        ("StoneB", .36, [("thread",0,.76,.9,.027,.15),("stone",.008,.68,1.52,.07,.12),
                          ("slag",.042,.57,.97,.073,.17)], (94,188,.025,.34)),
        ("Caldera", 1.04, [("slag",0,1.06,.79,.084,.48),("fire",.02,.83,.85,.18,.37),
                            ("glass",.048,.45,.67,.03,.47),("thud",.0,.82,.82,.01,.24)],
         (57,186,.052,.42)),
        ("Latch", .28, [("jade",0,.94,1.1,.0,.25),("bow",.052,.44,1.75,.041,.10)]),
        ("Tilebreak", .72, [("glass",.0,.85,1.14,.02,.52),("catch",.032,.38,.8,.0,.52),
                              ("wing",.0,.47,1.2,.041,.24)]),
        ("Recall", .66, [("fold",0,.91,1.19,.485,.34),("cut",.014,.92,1.19,0,.28),
                          ("wing",.038,.62,.96,.115,.29)]),
        ("Draw", .23, [("fold",0,.78,2.03,.08,.51),("bow",.0,.4,.93,0,.19)]),
        ("Thread", .42, [("thread",0,.85,1.21,.027,.15),("bow",.014,.69,.69,.06,.33),
                          ("jade",.045,.19,.51,.16,.19)]),
        ("Glacier", .79, [("glass",0,.86,.73,.028,.64),("ice",.028,.76,.86,.099,.30),
                           ("stone",.0,.64,1.15,.0,.31)], (76,161,.034,.28)),
        ("Catch", .63, [("catch",0,.84,1.05,0,.53),("jade",.0,.23,1.32,0,.10),
                         ("ice",.048,.33,1.35,.23,.19)]),
        ("Retort", .48, [("cut",0,.65,1.63,.018,.18),("catch",.043,.52,.76,.0,.26),
                          ("thread",.0,.81,1.58,.03,.2)]),
        ("Dwell", .54, [("jade",0,.79,.74,0,.34),("swell",.0,.48,.77,.34,.28)]),
        ("Offer", .86, [("wash",.0,.76,1.29,.4,.47),("jade",0,.66,.48,.0,.29),
                         ("catch",.017,.61,.64,.0,.41)]),
        ("Undertow", .55, [("wave",0,.94,.84,.041,.51),("thread",.034,.54,.87,.04,.21),
                            ("wash",.064,.6,1.28,.079,.39)],(89,161,.037,.31)),
        ("Breach", 1.24, [("wave",0,.9,.78,.0,.85),("wash",.04,.82,.71,.05,.81),
                           ("vortex",.015,.71,1.12,.31,.74),("ice",.19,.46,1.19,.067,.49)],(49,122,.056,.59)),
        ("Splinter", .29, [("notch",.0,.8,.93,.04,.24),("glass",.013,.66,1.6,.018,.13)]),
        ("Bisect", .91, [("steel",0,1.02,.81,.041,.37),("cut",.029,.81,1.13,.06,.4),
                          ("rupture",.044,.64,1.2,.08,.56),("glass",.062,.47,.91,.06,.39)],(66,217,.034,.59)),
        ("Throne", 1.03, [("slag",0,.54,.85,.09,.7),("drawlight",.062,.73,.66,.41,.67),
                          ("vortex",0,.82,.85,.26,.89),("catch",.13,.6,.74,.05,.42)],(41,246,.047,.59)),
        ("Rift", .34, [("glass",0,.82,1.53,.0,.22),("thread",.033,.42,1.22,.0,.23)]),
    ]
    stats = [render(*job) for job in jobs]
    print(len(stats), "cues", sum((OUT/(n+".wav")).stat().st_size for n, _, _ in stats), "bytes")
    print("peak times", " ".join(n+"="+str(pk) for n, _, pk in stats))


if __name__ == "__main__":
    main()
