"""《落星回廊》原创 6/8 拍器乐循环。依赖 numpy、scipy、imageio-ffmpeg，无外部采样。"""
from pathlib import Path
import subprocess

import imageio_ffmpeg
import numpy as np
from scipy import signal

RATE = 44100
BAR = 2.0
N = int(64 * BAR * RATE)
rng = np.random.default_rng(705)
mix = np.zeros((2, N), dtype=np.float32)


def add(at, wave, gain, pan):
    start = round(at * RATE) % N
    split = min(N-start, len(wave))
    for channel, level in zip(mix, (1-pan, 1+pan)):
        audio = wave * gain * np.sqrt(level)
        channel[start:start+split] += audio[:split]
        channel[:len(wave)-split] += audio[split:]


def note(bar, beat, key, voice, gain, pan=0, length=1):
    f = 440 * 2 ** ((key-69)/12)
    at = (bar + beat/6) * BAR + rng.uniform(-.009,.009)
    duration = length + 1.25 if voice == 'bow' else 3.5
    t = np.arange(int(duration*RATE), dtype=np.float32)/RATE
    phase = 2*np.pi*f*t
    if voice == 'bow':
        # 声部各自起弓，微小的音高差和迟到的揉弦形成宽度。
        for side in (-1, 1):
            p = phase*(1+side*.002) + .12*np.sin(31*t+rng.random()*6)
            wave = sum(np.sin(h*p+rng.uniform(0,6))/h**1.35 for h in range(1,8))
            env = (1-np.exp(-5*t))*np.exp(-3.7*np.maximum(0,t-length))
            add(at, wave*env, gain*.62, pan+.38*side)
        return
    if voice == 'bell':
        partials = [(1,1,.99),(2.007,.26,1.9),(3.99,.09,3),(5.42,.06,6)]
    elif voice == 'harp':
        partials = [(1,1,2.4),(2,.44,4),(3,.25,7),(4.006,.15,10),(6,.07,16)]
    else:
        partials = [(1,1,1.28),(1.002,.41,1.5),(2,.36,2.3),(3.003,.21,3.8),
                    (4.01,.08,4.5),(5.027,.05,7),(7,.04,9)]
    sound = sum(a*np.sin(phase*h)*np.exp(-k*t) for h,a,k in partials)
    add(at, sound*(1-np.exp(-145*t))*np.minimum(1,(duration-t)*8), gain, pan)


# 根音、开放排列和弦。两个乐段在降 B 和弦上相遇，经挂留属和弦回到 d 小调。
chords = {
    'd': (38,50,57,62,65,69), 'b': (34,53,58,62,65,69),
    'f': (41,48,57,60,65,69), 'c': (36,48,55,62,64,67),
    'g': (31,50,55,58,62,65), 'a': (33,52,57,60,64,67),
    's': (33,52,57,62,64,69), 'm': (33,52,57,61,64,69),
}
theme = [
    [(0,69),(2,72),(3,74)], [(1,77),(3,76),(4,74)],
    [(0,72),(3,69),(5,65)], [(0,67),(4,64)],
    [(0,65),(2,69),(3,72),(5,74)], [(0,70),(3,69),(5,65)],
    [(0,67),(2,65),(3,64)], [(0,62)],
]
answer = [
    [(0,74),(1,77),(3,81)], [(0,79),(3,76),(5,72)],
    [(0,77),(3,76),(4,74)], [(0,72),(4,69)],
    [(0,70),(2,74),(3,77)], [(0,76),(3,72),(5,69)],
    [(0,74),(2,76),(3,77),(5,74)], [(0,76),(3,73)],
]
sections = [
    ('ddbbffcc', None, .48), ('dbfcdbcd',theme,.78),
    ('bcfagbsm',answer,.83), ('dbfcdbcd',theme,.97),
    ('gdbcfabs',None,.60), ('bcfagbsm',answer,1.0),
    ('dbfcdbcd',theme,.95), ('gbfcbgsm',None,.47),
]


def drum(at, power):
    t = np.arange(RATE,dtype=np.float32)/RATE
    strike = np.sin(2*np.pi*(54*t-1.3*np.exp(-40*t))) + .31*np.sin(545*t)
    add(at, strike*np.exp(-6*t)*(1-np.exp(-390*t)), power, 0)


def score():
    for section,(changes,melody,power) in enumerate(sections):
        for i,ch in enumerate(changes):
            b = section*8+i
            root,*tones = chords[ch]
            note(b,0,root,'bow',.21*power,0,1.72)
            for k,pitch in enumerate(tones[1:4]):
                note(b,k*.12,pitch,'bow',.095*power,(k-1)*.18,1.59)
            pattern = (0,1,2,4,3,2) if i%2 == 0 else (0,2,3,1,2,4)
            for beat,k in enumerate(pattern):
                if power < .7 and beat in (1,4): continue
                note(b,beat,tones[k],'harp',(.24 if not beat else .137)*power,-.33)
            if melody:
                for beat,pitch in melody[i]:
                    note(b,beat,pitch,'piano',.35*power,.09)
                    if section in (3,5,6) and beat in (0,3):
                        note(b,beat,pitch-12,'bow',.13,.2,.73)
            if i%2 == 0 or section == 4:
                note(b,3 if melody else 0,tones[2]+12,'bell',.074,.45)
                note(b,5,tones[1]+12,'bell',.046,-.43)
            if section in (2,3,5,6):
                drum(b*BAR,.26)
                drum(b*BAR+1,.14)
                if i%2: drum(b*BAR+5/3,.1)
                for beat in (0,2,3,4.5):
                    note(b,beat,root+12,'harp',.15,.28)
            if section in (0,4,7) and i%2 == 1:
                note(b,2,tones[3],'piano',.21,.13)
                note(b,4,tones[2],'piano',.155,.13)


def render():
    score()
    for ch in mix:
        # 将厅堂尾音绕回曲首，短淡变消除旧版播放器跳回时的瞬态。
        t = np.arange(3*RATE)/RATE
        ir = rng.normal(size=t.shape)*np.exp(-2.2*t)*(t>.034)
        ir = signal.sosfilt(signal.butter(2,4200,fs=RATE,output='sos'),ir)
        wet = signal.oaconvolve(ch,ir/np.linalg.norm(ir))
        wet[:len(ir)-1] += wet[N:]
        ch += .29*wet[:N]
        ch[:] = signal.sosfilt(signal.butter(2,36,'highpass',fs=RATE,output='sos'),ch)
    mix[:] = np.tanh(mix*1.35)
    mix[:] *= .46/np.abs(mix).max()
    mix[:,:1323] *= np.linspace(0,1,1323)
    mix[:,-2205:] *= np.linspace(1,0,2205)
    path = Path(__file__).resolve().parents[2]/'map/resource/music/Starfall.mp3'
    path.parent.mkdir(exist_ok=True)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','f32le',
                    '-ar',str(RATE),'-ac','2','-i','pipe:0','-c:a','libmp3lame',
                    '-b:a','128k','-id3v2_version','0',str(path)],input=mix.T.tobytes(),check=True)
    print(path, path.stat().st_size, 'bytes')


if __name__ == '__main__':
    render()
