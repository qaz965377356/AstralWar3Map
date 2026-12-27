"""Build short, original mono cues for the QWER events in spire_vfx_director.lua.

Original dry effects live in skill_foley, with processing in skill_resonance. Each tuple is a layer, with its
offset in seconds, relative gain, and optional frequency multiplier.
"""
from pathlib import Path
from zlib import crc32
import wave

import numpy as np
import skill_resonance
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "map/resource/SkillAudio"
RATE = 22050


class Mix:
    def __init__(self, name):
        self.rng = np.random.default_rng(crc32(name.encode()))
        self.audio = np.zeros(RATE * 3)
        self.end = 0

    def layer(self, at, length, gain, attack, decay, source):
        start, size = round(at * RATE), round(length * RATE)
        t = np.arange(size) / RATE
        envelope = np.minimum(1, t / attack) ** 1.5 * np.exp(-np.maximum(t-attack, 0) / decay)
        envelope *= np.minimum(1, (length - t) / min(.035, length / 4))
        self.audio[start:start+size] += gain * envelope * source(t)
        self.end = max(self.end, start + size)

    def tone(self, at, length, amp, lo, hi, attack=.003, decay=.14, bend=.055):
        def osc(t):
            phase = hi*t + (lo-hi)*bend*(1-np.exp(-t/bend))
            return np.sin(2*np.pi*phase)
        self.layer(at, length, amp, attack, decay, osc)

    def noise(self, at, length, amp, low, high, attack=.005, decay=.07):
        filt = butter(2, [low, high], fs=RATE, btype="bandpass", output="sos")
        def band(t):
            signal = sosfilt(filt, self.rng.normal(size=len(t)))
            return signal / (3*signal.std())
        self.layer(at, length, amp, attack, decay, band)

    def voice(self, kind, at=0, gain=1, pitch=1):
        a, g, p = at, gain, pitch
        if kind == "crush":
            self.tone(a, .5, g, 212*p, 49*p, decay=.115, bend=.032)
            self.tone(a, .33, .4*g, 350*p, 97*p, decay=.085, bend=.018)
            self.noise(a, .46, 1.6*g, 75, 680, decay=.112)
            for i in range(12):
                self.noise(a+self.rng.uniform(0, .23), .066, g*.48, 900, 4900, .001, .016)
        elif kind == "air":
            self.noise(a, .29, g, 360*p, 2400*p, .065, .052)
            self.noise(a+.038, .32, g*.87, 100*p, 630*p, .054, .081)
            self.tone(a, .22, g*.14, 1350*p, 130*p, .062, .037, .069)
        elif kind == "steel":
            self.noise(a, .14, g, 1700, 6900, .001, .027)
            self.noise(a, .16, g, 240, 1300, .002, .031)
            for ratio, amp in [(1,.37),(1.61,.2),(2.62,.16),(3.74,.11),(5.4,.07)]:
                f = 760*p*ratio
                self.tone(a, .42, amp*g, f*1.1, f, decay=.103/ratio**.4, bend=.007)
        elif kind == "plate":
            # A struck shield rings with several closely spaced inharmonic modes.
            self.noise(a,.16,g,420,5500,.001,.033)
            for ratio,amp in [(1,.44),(1.04,.3),(1.53,.23),(2.34,.17),(3.76,.13),(5.32,.1)]:
                f = 292*p*ratio
                self.tone(a,.71,g*amp,f*1.04,f,decay=.19/ratio**.43,bend=.009)
        elif kind in ("bell", "wood"):
            wood = kind == "wood"
            self.noise(a, .071, g*.65, 650, 5200, .001, .012)
            for ratio, amp in [(1,.48),(2.01,.22),(2.77,.16),(4.17,.08)]:
                f = (440 if wood else 880)*p*ratio
                self.tone(a, .17 if wood else .76, amp*g, f*1.035, f,
                          decay=(.033 if wood else .21)/ratio**.44, bend=.006)
        elif kind == "fire":
            self.noise(a, .65, g*1.2, 90, 530, .036, .16)
            self.noise(a, .57, g*.74, 580, 3700, .06, .12)
            for _ in range(36):
                dt = self.rng.uniform(0, .45)
                self.noise(a+dt, .036, g*.62*(1-dt*1.7), 1100, 6200, .001, .006)
        elif kind == "water":
            self.noise(a, .68, g*.92, 215, 1250, .064, .17)
            self.noise(a+.043, .62, g*.54, 2100, 6200, .032, .16)
            for _ in range(57):
                dt, f = self.rng.uniform(0, .61), self.rng.uniform(240, 1300)*p
                self.tone(a+dt, .123, .27*g*(1-dt), f, f*1.69, .003, .027, .056)
        elif kind == "wings":
            for i, offset in enumerate([0,.112,.248,.343,.503]):
                dt = offset/p
                self.noise(a+dt, .185, g*(1-.13*i), 123, 645, .039, .046)
                self.noise(a+dt+.021, .153, g*.43, 900, 3900, .027, .039)
                self.noise(a+dt+.043, .137, g*.26, 2300, 7400, .015, .033)
        elif kind == "choir":
            for ratio in (1,1.006,1.498,2.008,2.391):
                f = 184*p*ratio
                self.tone(a,1.17,g*.17,f*.93,f,.163,.31,.075)
                self.tone(a,1.04,g*.05,f*2.96,f*3,.14,.27,.08)
            self.noise(a,.98,g*.48,170,930,.147,.29)
        elif kind == "rise":
            self.noise(a, .47, g, 220, 1700, .32, .055)
            for ratio in (1, 1.012, 1.5):
                self.tone(a, .49, g*.18, 85*p*ratio, 490*p*ratio, .31, .045, .34)
        elif kind == "beam":
            for ratio in (1, 1.017, 2, 3.02, 4.01):
                self.tone(a, .96, g*.3/ratio**.65, 502*p*ratio, 183*p*ratio, .043, .28, .07)
            self.noise(a, .87, g*.84, 110, 1100, .04, .25)
        elif kind == "bow":
            self.noise(a, .083, g, 700, 4450, .001, .018)
            for ratio in (1, 2.03, 3.09, 4.1):
                self.tone(a, .31, g*.42/ratio**.5, 377*p*ratio, 178*p*ratio, decay=.057, bend=.034)
        else:
            raise ValueError(kind)

    def finish(self):
        x = self.audio[:self.end]
        # Short, diffuse early reflections without a long tail over the next cast.
        y = np.pad(x, (0, round(.105*RATE)))
        for delay, level in [(.033, .13), (.057, -.09), (.102, .056)]:
            i = round(delay*RATE)
            y[i:i+len(x)] += level*x
        y = sosfilt(butter(2, 47, fs=RATE, btype="highpass", output="sos"), y)
        # Match the loudest 100 ms, keeping headroom for allied casts.
        n = RATE//10
        energy = np.cumsum(np.r_[0., y*y])
        power = (energy[n:] - energy[:-n]) / n
        y = .82*np.tanh(y * (.203/np.sqrt(power.max())))
        y[-400:] *= np.linspace(1, 0, 400)
        return y


# Each row follows Q, W, E, R. Delayed or interruptible strikes are separate
# events below. They must never be mixed into the start of a cast.
KITS = {
    "H001": [
        [("air",0,1,.7),("steel",.046,.9,.59),("crush",.06,.68)],
        [("crush",0,1,.85),("crush",.086,.48,1.4)],
        [("crush",0,.85,1.3),("fire",.014,.8),("crush",.183,.64)],
        [("steel",0,1,.52),("crush",.013,1),("fire",.047,.88),("crush",.17,.7,.77)]],
    "H004": [
        [("plate",0,1,.84),("crush",.01,.64,1.32)],
        [("plate",0,.8,1.12),("bell",.06,.46,.5),("bell",.14,.39,.75)],
        [("plate",0,1,.74),("steel",.07,.68,.42),("air",.016,.86,.62)],
        [("crush",0,.83),("beam",.01,.7,.7),("bell",.076,.56,.375)]],
    "H005": [
        [("air",0,.94),("fire",.045,.95),("steel",.048,.9,.8)],
        [("bow",0,.87,.63),("air",.014,1,1.4),("fire",.08,.7)],
        [("fire",0,1),("air",.11,.76,.63),("fire",.19,.5)],
        [("crush",0,.98,.8),("fire",0,1.5),("fire",.195,.84),("crush",.29,.58)]],
    "H007": [
        [("bow",0,1),("air",0,.85,1.63)],
        [("air",0,.95,1.3),("steel",.02,.42,1.5),("bow",.045,.9,1.34)],
        [("air",0,1,1.18),("air",.07,.5,1.88)],
        [("air",0,1),("bow",0,.94),("bow",.054,.64,1.3),("bell",.11,.5,1.5)]],
    "H008": [
        [("air",0,1),("steel",.039,.85,1.24),("bell",.065,.49,.75)],
        [("air",0,1,.76),("air",.087,.88,1.54),("steel",.116,.55,1.04)],
        [("bell",0,.75,.75),("air",0,1,1.55),("bell",.097,.56,1.125)],
        [("steel",0,1,1),("steel",.063,.65,1.25),("rise",.02,.96),("steel",.147,.57,1.5)]],
    "H009": [
        [("bell",0,.9,1),("air",0,.89,1.66),("bell",.073,.59,1.5)],
        [("rise",0,.96,1.55),("bell",.006,.72,.75)],
        [("air",0,1,1.58),("bell",.048,.6,1.12),("bell",.088,.46,1.68)],
        [("bell",0,.72,.75),("beam",0,.72,1.26),("choir",.02,.76,1.79),("bell",.12,.44,1.5)]],
    "H010": [
        [("air",0,.84,.89),("water",.004,1,1.12)],
        [("water",0,1,.61),("rise",.002,.41,.59)],
        [("water",0,.84,.8),("crush",.09,.61,1.21)],
        [("beam",0,1,.53),("water",0,1.07,.57),("water",.24,.68,.76)]],
    "H011": [
        [("air",0,.96,1.29),("steel",.029,.6,1.04),("bell",.036,.42,1.33)],
        [("air",0,.8,.79),("bell",0,.69,.665),("bell",.116,.48,1.33)],
        [("air",0,.81),("beam",.014,1,1.51),("bell",.05,.46,1.33)],
        [("beam",0,.82,.74),("crush",.05,.86),("bell",.068,.72,.665)]],
    "H012": [
        [("steel",.023,.93,1.32),("air",0,1,1.38)],
        [("air",0,1,1.46),("steel",.014,.62,1.23),("air",.079,.85,1.16)],
        [("steel",0,1,1.1),("rise",0,.87,1.17)],
        [("bell",0,.7,1.25),("steel",.027,.68,1),("rise",.04,1,.94)]],
    "H013": [
        [("air",0,.94,1.25),("steel",.04,.57,1.44),("wings",0,.77,1.54)],
        [("wings",0,1,1.4),("air",.013,.82,.65)],
        [("wings",0,.95,.85),("bell",.028,.49,.56)],
        [("wings",0,1.3,1.31),("rise",0,.6,.81),("wings",.12,.86,.9)]],
    "H014": [
        [("wood",0,1,1.37),("bell",.024,.46,.92)],
        [("wood",0,1),("wood",.08,.72,1.37),("bell",.126,.46,1.15)],
        [("air",0,.78),("wood",.036,1,1.63),("bell",.095,.38,1.37)],
        [("wood",0,1,.78),("rise",0,.61,1.2),("bell",.01,.57,.69)]],
    "H015": [
        [("air",0,.98,1.36),("air",.028,.75,1.92),("steel",.04,.62,1.15)],
        [("air",0,.91,1.9),("bow",.066,1,1.72),("steel",.073,.45,1.53)],
        [("steel",0,.64,.72),("air",0,1,.66),("air",.063,.73,.96),("air",.121,.57,1.3)],
        [("steel",0,1,.87),("crush",.029,.86,1.31),("beam",.032,.63,.87)]],
    "H016": [
        [("air",0,1,.85),("steel",.048,.96,.46),("fire",.05,.97)],
        [("fire",0,1),("rise",0,.94,.86)],
        [("bow",0,1,.65),("crush",.003,.76,1.68),("air",.006,.82,1.77)],
        [("rise",0,1.22),("fire",0,.89),("steel",0,.54,.48)]],
    "H017": [
        [("bell",0,.78,1.12),("fire",0,.78)],
        [("air",0,.84,1.42),("bell",0,.66,1.4),("bell",.061,.45,1.68)],
        [("bow",0,.7,1.62),("air",0,.93),("bell",.071,.58,.84)],
        [("fire",0,.88),("bell",0,.7,.84),("wood",.05,.63,1.68)]],
    "H018": [
        [("wings",0,1.3,1.06),("air",0,.42,.75),("bell",.085,.32,.63)],
        [("air",0,1,1.68),("wings",.008,1.04,1.85),("bow",.022,.32,.82)],
        [("bell",0,.67,.42),("rise",0,.71,.78)],
        [("wings",0,.95,.93),("bell",0,.62,.42),("choir",0,.96)]],
    "H019": [
        [("air",0,.95,1.45),("bell",.01,.6,1.35),("bow",.05,.8,1.3)],
        [("wings",0,1.1,1.5),("air",.02,.85,1.7),("steel",.05,.55,1.5)],
        [("bell",0,.7,.9),("rise",0,.75,1.05),("crush",.08,.55,1.6)],
        [("choir",0,.9,1.2),("rise",0,.8,.82),("bell",.03,.55,.75)]],
}

STEPS = {
    "H005_D": [("fire",0,.81),("crush",.04,.75,.79)],
    "H005_Human": [("plate",0,.74,.87),("air",.08,.73,1.25)],
    "H005_Breath": [("fire",0,1.05),("air",.05,.65,.67)],
    "H008_Verdict": [("crush",0,.87,.82),("steel",.017,1,.75)],
    "H009_Nova": [("crush",0,1,.65),("beam",.013,.75,.66),("bell",.06,.8,.54)],
    "H011_Impact": [("crush",0,1,.65),("water",.012,.66,.82)],
    "H012_Verdict": [("steel",0,.85,.71),("crush",.018,1,.77),("bell",.069,.44,.85)],
    "H009_Seal": [("bell",0,.73,1.5),("crush",0,.75,1.66)],
    "H010_Surge": [("water",0,1.35,1.22),("crush",0,.54)],
    "H016_Land": [("crush",0,1,.82),("fire",.012,.9)],
    "H016_Sun": [("beam",0,.93,.87),("fire",0,1.18),("crush",.014,.97)],
    "H017_Gather": [("bell",0,.73,1.12),("air",0,.9,.91)],
    "H017_Finale": [("crush",0,.84),("fire",0,1),("bell",0,.66,1.68)],
    "H018_Briar": [("steel",0,.93,1.01),("steel",.037,.63,.87),("crush",.018,.77,1.45)],
    "H018_Crown": [("crush",0,1,.76),("steel",.01,.74,.56),("choir",0,1.13,.75),("bell",.043,.71,.63)],
    "H019_Return": [("bell",0,.7,1.75),("air",0,.8,1.6),("bow",.03,.55,1.55)],
    "H019_Nova": [("crush",0,.95,1.12),("bell",0,.64,1.12),("air",.02,.8,1.4),("rise",.03,.45,1.25)],
    "H019_Judgement": [("crush",0,1.08,.78),("choir",0,1.05,.82),("steel",.012,.68,.62),("bell",.05,.6,.56),("rise",.03,.6,1.1)],
}


def wav(path, audio):
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(np.round(audio * 32767).astype("<i2").tobytes())


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    cues = {hero+"_"+key: layers for hero, kit in KITS.items()
            for key, layers in zip("QWER", kit, strict=True)}
    cues.update(STEPS)
    for name, layers in cues.items():
        mix = Mix(name)
        for layer in layers:
            mix.voice(*layer)
        wav(OUT/(name+".wav"), skill_resonance.finish(name, mix.finish()))
    print(len(cues), "skill cues")


if __name__ == "__main__":
    build()
