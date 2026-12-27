"""Material layers for the 16 spell kits. Original isolated Sound effects,
edited to dry, mono 22050 Hz one-shots in skill_foley. No soundtrack."""
from functools import lru_cache
from pathlib import Path
from zlib import crc32
import wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve, resample_poly

SR = 22050
# Q/W/E/R. Each event has its own material, playback rate and secondary accent.
# The first transient is aligned to the event, the second to the animation.
PAIRS = {
    "H001": ("cut .78 steel .74", "stone .77 thud 1.12", "thud 1.2 fire 1.4", "stone .68 storm .8"),
    "H004": ("steel .66 thud 1.3", "ice .82 steel .86", "cut .7 stone 1.32", "thud .76 steel .6"),
    "H005": ("fire 1.3 cut 1.23", "roar 1.63 fire 1.48", "fire .86 stone 1.4", "fire .84 roar .92"),
    "H007": ("bow 1.2 cut 1.33", "bow 1.5 ice 1.32", "air 1.4 bow .98", "bow .78 storm 1.34"),
    "H008": ("steel 1.17 cut .93", "cut 1.25 steel 1.4", "ice 1.4 wing 1.31", "steel .93 swell 1.16"),
    "H009": ("ice 1.53 cut 1.4", "swell 1.8 air .72", "wing 1.56 ice 1.2", "swell .83 storm 1.12"),
    "H010": ("wave 1.58 air 1.31", "wash 1.68 swell 1.44", "wave 1.13 thud 1.4", "wash .82 roar .6"),
    "H011": ("cut 1.3 wash 1.66", "roar 1.3 wing .9", "roar 1.58 ice .9", "roar .97 air .81"),
    "H012": ("cut 1.65 ice 1.54", "steel 1.52 cut 1.38", "air 1.52 steel 1.68", "ice .84 swell .9"),
    "H013": ("wing 1.21 cut 1.42", "air 1.35 wing 1.14", "wing .71 ice .79", "wing .84 air .68"),
    "H014": ("bow .65 ice 1.16", "bow .83 wing .91", "air 1.12 bow .71", "ice .64 bow .56"),
    "H015": ("cut 1.48 air 1.27", "bow 1.4 cut 1.71", "wing 1.14 cut 1.28", "cut .89 thud 1.07"),
    "H016": ("cut .76 fire 1.36", "fire 1.23 air 1.04", "bow .93 thud 1.64", "swell 1.19 fire 1.24"),
    "H017": ("fire 1.66 ice 1.53", "air 1.56 fire 1.47", "wing 1.53 ice 1.51", "swell 1.42 ice 1.11"),
    "H018": ("wing .98 steel 1.38", "cut .93 air .95", "steel .92 swell 1.71", "swell .92 air .62"),
    "H019": ("bow .95 steel 1.15", "wing 1.34 cut .82", "air .84 ice .8", "steel .62 swell 1.27"),
}
STAGES = {
    "H005_D": "roar .84 wing .61", "H005_Human": "wing 1.07 steel 1.26",
    "H005_Breath": "fire 1.16 roar 1.25",
    "H008_Verdict": "steel .69 stone .76", "H009_Nova": "storm .92 ice .8",
    "H009_Seal": "ice 1.36 thud 1.48", "H010_Surge": "wave .95 stone .94",
    "H011_Impact": "stone .82 wave 1.17", "H012_Verdict": "steel .78 thud .86",
    "H016_Land": "stone 1.14 fire 1.27", "H016_Sun": "storm 1.16 fire .86",
    "H017_Gather": "ice 1.4 wing .94", "H017_Finale": "fire .91 thud .94",
    "H018_Briar": "cut .89 stone 1.32", "H018_Crown": "thud .62 steel .68",
    "H019_Return": "wing 1.17 steel 1.57", "H019_Nova": "ice 1.23 thud .94",
    "H019_Judgement": "stone .66 steel .55",
}
EXTRA = {
    "H001_R": [("steel", .59, .012, .48)],
    "H004_R": [("ice", .74, .15, .38)],
    "H007_R": [("bow", 1.18, .17, .52), ("bow", 1.34, .37, .34)],
    "H008_Verdict": [("ice", 1.17, .22, .42)],
    "H009_Nova": [("thud", .74, 0, .86)],
    "H010_R": [("wave", .91, 1.31, .56)],
    "H011_Impact": [("storm", 1.19, .06, .48), ("ice", 1.24, .22, .29)],
    "H012_Verdict": [("ice", .94, .09, .58)],
    "H013_R": [("wing", .96, .29, .76), ("wing", 1.17, .67, .57)],
    "H017_Finale": [("ice", .76, .16, .38)],
    "H018_Crown": [("storm", .89, .056, .35)],
    "H019_Judgement": [("wing", .97, 0, .47), ("ice", .74, .235, .53)],
}

def level(x):
    n = min(len(x), SR // 12)
    a = np.cumsum(np.r_[0., x*x])
    return max(1.e-6, np.sqrt(np.max(a[n:]-a[:-n])/n))

@lru_cache(None)
def read(clip):
    with wave.open(str(Path(__file__).with_name("skill_foley")/(clip+".wav")), "rb") as f:
        assert f.getparams()[:3] == (1, 2, SR)
        x = np.frombuffer(f.readframes(f.getnframes()),dtype="<i2") / 32768.
    # Leave the attack of the swell intact. Trim slack before percussive sounds.
    start = np.argmax(abs(x) > .065)
    return x[0 if clip in ("swell", "wash") else max(0,start-124):]

def finish(name, synthetic):
    hero, slot = name.split("_")
    strong = slot in ("R","D","Verdict","Nova","Impact","Judgement","Sun","Crown","Finale")
    limit = 2.32 if strong else 1.22 if slot in ("W","E","Land","Surge") else .98
    short = name in ("H007_W","H016_E","H017_Gather","H014_Q")
    if short:
        limit = .66
    a,r,b,s = (STAGES[name] if name in STAGES else PAIRS[hero]["QWER".index(slot)]).split()
    mix = np.zeros(round(limit*SR))
    def layer(x, start, gain):
        i = round(start*SR)
        x = x[:len(mix)-i]
        mix[i:i+len(x)] += x*(gain/level(x))
    # Only the descending blade has a physical travel before its strike.
    hit = .153 if slot=="Judgement" else 0.
    layer(synthetic, hit, .52 if strong else .62)
    layers = [(a, float(r), hit, 1.), (b, float(s), hit+(.034 if strong else .012), .61)]
    for clip, rate, offset, gain in layers + EXTRA.get(name, []):
        layer(resample_poly(read(clip), 100, round(rate*100)), offset, gain)
    mix = sosfilt(butter(2, [52, 9270], btype="band",fs=SR,output="sos"),mix)
    # A short, damped room reflection helps the steel and shell tails decay together.
    rng = np.random.default_rng(crc32(name.encode()))
    t = np.arange(round(SR*(.72 if strong else .36)))/SR
    impulse = rng.standard_normal(len(t)) * np.exp(-t/(.134 if strong else .072))
    impulse[t < .024] = 0
    echo = fftconvolve(mix,impulse)[:len(mix)]
    echo = sosfilt(butter(2, 4350, fs=SR, output="sos"), echo)
    mix += echo * ((.23 if strong else .15)*level(mix)/level(echo))
    fade = round(SR*(.49 if strong else .22))
    mix[-fade:] *= np.cos(np.linspace(0,np.pi*.5,fade))**2
    mix[:52] *= np.linspace(0,1,52)
    # No hard limiting. Reserve headroom for simultaneous four-player casts.
    gain = .13 if short else .193 if strong else .162
    return .86*np.tanh(mix*gain/(.86*level(mix)))
