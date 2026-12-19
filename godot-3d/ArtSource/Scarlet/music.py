"""Original 3/4 miniature for the two spell cards. Both stems share the same clock.
python music.py [ffmpeg] (numpy, scipy). No samples or downloaded recordings.
"""
import math
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io.wavfile import write

root = Path(__file__).resolve().parents[2] / "Game/Audio"
root.mkdir(exist_ok=True)
ffmpeg = sys.argv[1] if len(sys.argv) > 1 else "ffmpeg"
rate = 44100
rng = np.random.default_rng(192409)
tau = math.tau
beat = 60 / 144
frames = round(beat * 3 * 32 * rate)
score = np.zeros((frames, 2))
storm = np.zeros_like(score)


def clock(duration):
    return np.arange(round(rate * duration)) / rate


def noise(t, lo, hi):
    z = rng.normal(size=len(t))
    v = sosfilt(butter(2, (lo, hi), fs=rate, btype="bandpass", output="sos"), z)
    return v / np.maximum(1e-9, np.std(v))


def place(bus, at, sample, pan, volume):
    start = round(at * rate) % frames
    sig = sample[:, None] * np.array([1-pan,1+pan]) * volume
    stop = min(len(sample), frames-start)
    bus[start:start+stop] += sig[:stop]
    if stop < len(sample):
        bus[:len(sample)-stop] += sig[stop:]


def note(bus, when, pitch, duration, style, gain, pan):
    t = clock(duration)
    f = 440 * 2 ** ((pitch-69) / 12)
    phase = tau * f * t
    fall = np.minimum(1., (duration-t) / min(duration*.38, .19))
    if style == "bell":
        v = (np.sin(phase) + .37*np.sin(phase*2.004)*np.exp(-t*4) +
             .18*np.sin(phase*3.013)*np.exp(-t*5) + .1*np.sin(phase*5.91)*np.exp(-t*12))
        v *= np.exp(-t*2.9)*(1-np.exp(-t*400))
    elif style == "pluck":
        v = np.sin(phase) + .4*np.sin(phase*2.002)+.19*np.sin(phase*3.005)*np.exp(-t*3)
        v += .075*noise(t, 1200, 5600)*np.exp(-t*65)
        v *= np.exp(-t*6.6)*(1-np.exp(-t*360))
    elif style == "bass":
        v = np.sin(phase) + .44*np.sin(phase*2)+.2*np.sin(phase*3)+.16*np.sin(phase*4)
        v *= np.exp(-t*2.25)*(1-np.exp(-t*68))
    else:
        vibrato = np.sin(t*31+pitch)*.105*(1-np.exp(-t*6))
        v = np.zeros_like(t)
        for detune in (.997, 1., 1.004):
            for k in range(1, 8):
                v += np.sin((phase * detune + vibrato + detune * 12) * k) * (.39 / k ** 1.28)
        v *= (1-np.exp(-t*14))*np.exp(-t*.62)
    place(bus, when, v*fall, pan, gain)


chords = [
    (38, 57, 62, 65), (34, 53, 58, 62), (31, 55, 58, 62), (33, 52, 57, 61),
    (38, 53, 57, 62), (36, 55, 60, 64), (34, 53, 58, 62), (33, 52, 57, 61),
    (41, 57, 60, 65), (36, 55, 60, 64), (38, 57, 62, 65), (33, 52, 57, 61),
    (34, 53, 58, 62), (31, 50, 55, 58), (33, 52, 57, 62), (33, 52, 57, 61)
]
tune = [
    (81,77,76,74,69,74), (77,0,74,72,70,0), (74,70,67,70,74,77), (76,0,73,0,69,0),
    (74,76,77,81,0,79), (76,72,67,72,76,79), (82,0,81,77,74,0), (76,0,73,0,69,73),
    (77,81,84,0,81,77), (79,76,72,76,79,84), (86,0,84,81,77,0), (76,0,73,69,73,76),
    (77,0,74,70,74,77), (79,0,77,74,70,67), (69,74,76,81,0,79), (76,0,73,0,0,69)
]
for bar in range(32):
    now = beat*3*bar
    bass, a,b,c = chords[bar%16]
    note(score, now, bass, .98, "bass", .17, -.02)
    note(score, now+beat*2.49, bass+12, .42, "pluck", .068, .21)
    for i, pitch in enumerate((a,b,c)):
        note(score, now, pitch, 1.58, "strings", .046, -.33+i*.33)
    for step, pitch in enumerate((a,b,c,b,a,c) if bar%2 else (a,c,b,c,a,b)):
        pos = now+beat*.5*step
        note(score, pos, pitch+12, .51, "pluck", .042 if step%2 else .069, -.34)
        mel = tune[bar%16][step]
        if mel and (bar%16>=2 or step%2==0 or bar>=16):
            note(score, pos, mel, 1.13, "bell", .087 if step%2 else .119, .22)
            if bar>=16:
                note(score,pos,mel-12,.47,"strings",.087,-.04)
            note(storm,pos,mel-12,.5,"pluck",.124,.29)
        note(storm, pos, (bass if step%2==0 else bass+12), .24, "bass", .13 if step%2==0 else .052, .04)
        if step%2:
            t=clock(.12)
            place(storm,pos,noise(t,6200,13500)*np.exp(-t*48),-.26,.025)
    for step in (0, 3, 5):
        t=clock(.49)
        drum=np.sin(tau*(49*t+2.05*(1-np.exp(-t*41))))*np.exp(-t*10)
        drum+=.14*noise(t,96,218)*np.exp(-t*22)+.26*noise(t,850,4900)*np.exp(-t*117)
        place(storm,now+beat*.5*step,drum,.01,.39 if step==0 else .18)
    t=clock(.31)
    snap=noise(t,950,7800)*np.exp(-t*20)+np.sin(186*tau*t)*np.exp(-t*19)
    place(storm,now+beat*2,snap,.05,.067)
    if bar%4==0:
        t=clock(1.76)
        place(storm,now,noise(t,4400,14200)*np.exp(-t*3.1),.13,.044)


def export(name, bus):
    mix=bus.copy()
    for i, delay in enumerate((.094,.159,.241,.313,.497,.623)):
        mix += np.roll(bus[:,::-1] if i%2 else bus,round(delay*rate),axis=0)*.185*(.81**i)
    mix=np.tanh(mix*1.78)
    mix*=.88/np.max(np.abs(mix))
    print(name,len(mix)/rate,round(20*np.log10(np.std(mix)),1),"dB RMS")
    subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-y","-f","f32le","-ar",str(rate),"-ac","2",
        "-i","pipe:0","-c:a","libvorbis","-q:a","5",str(root/(name+".ogg"))],input=mix.astype("<f4").tobytes(),check=True)


export("Nocturne",score)
# The early accompaniment is retained for reproducibility but no longer
# written over the second boss movement, which now belongs to score.py.


def effect(name, v):
    v=np.tanh(v)
    v*=.89/max(abs(v))
    v*=np.minimum(1,np.arange(len(v))[::-1]/430)*np.minimum(1,np.arange(len(v))/48)
    write(str(root/(name+".wav")), rate, (v*32767).astype("<i2"))


t=clock(.27)
effect("Silk",(.55*noise(t,700,3780)+.31*noise(t,150,580))*np.exp(-((t-.082)/.05)**2)+
       .23*np.sin(tau*(1410*t-2100*t*t))*np.exp(-t*14))
t=clock(.32)
effect("Contact",.96*np.sin(tau*(104*t+2.4*(1-np.exp(-72*t))))*np.exp(-t*21)+
       .65*noise(t,490,5600)*np.exp(-54*t)+.31*np.sin(2240*tau*t)*np.exp(-17*t))
t=clock(.62)
effect("Gale",noise(t,100,1700)*np.exp(-((t-.146)/.1)**2)*.43+np.sin(tau*(216*t-132*t*t))*.57*np.exp(-t*6))
t=clock(.95)
effect("Omen",sum(np.sin(tau*(f*t+96*t*t)) for f in (185,190,371))*.24*np.exp(-t*.9) +
       noise(t,360,3910)*.14*np.sin(np.pi*t/.95)**2)
t=clock(.96)
effect("Impact",np.sin(tau*(39*t+2.67*(1-np.exp(-42*t))))*1.45*np.exp(-t*6.8)+
       noise(t,62,560)*.61*np.exp(-t*6.6)+.57*noise(t,1450,8900)*np.exp(-t*17))
t=clock(.88)
effect("Chime",sum(np.sin(tau*f*t)*np.exp(-t*i) for i,f in enumerate((880,1320,1762,2634),4))*.44)
t=clock(1.47)
effect("Mirror",sum(np.sin(tau*f*t)*np.exp(-t*i*.69) for i,f in enumerate((784,1174,1568,2349,3014),3))*.35+
       .59*noise(t,640,11800)*np.exp(-t*34))
t=clock(.4)
effect("Wisp",np.sin(tau*(520*t+400*t*t))*np.exp(-t*12)+.17*noise(t,3700,6300)*np.exp(-t*18))
for success in [False, True]:
    t=clock(2.05)
    v=np.zeros_like(t)
    for i,pitch in enumerate([62,69,74,77,81,86] if success else [62,60,57,53,50,45]):
        start=round(i*.105*rate)
        f=440*2**((pitch-69)/12)
        sample=t[:len(t)-start]
        v[start:]+=(np.sin(tau*f*sample)+.28*np.sin(tau*2.007*f*sample))*np.exp(-sample*2.75)*.31
    effect("Clear" if success else "Lost",v)
