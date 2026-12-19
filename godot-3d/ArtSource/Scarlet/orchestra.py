"""Small offline score renderer for the local Windows GM bank. No game dependency."""
import functools
import math
import os
from pathlib import Path
import struct
import subprocess
import numpy as np
from scipy.signal import butter, sosfilt

RATE = 44100
BANK = (Path(os.environ['SystemRoot'])/'System32/drivers/gm.dls').read_bytes()


def chunks(data):
    k = 0
    while k+8 <= len(data):
        key,n = struct.unpack_from('<4sI',data,k)
        v = memoryview(data)[k+8:k+8+n]
        if key in (b'LIST',b'RIFF'):
            key, v = bytes(v[:4]), v[4:]
        yield key,v
        k += 8+n+n%2


def get(data, tag):
    return next(v for k,v in chunks(data) if k == tag)


DLS = get(BANK,b'DLS ')
INST = {struct.unpack('<III',get(i,b'insh'))[1:]:i for k,i in chunks(get(DLS,b'lins')) if k==b'ins '}
WAVES = [w for k,w in chunks(get(DLS,b'wvpl')) if k==b'wave']


@functools.lru_cache(None)
def patch(inst, pitch):
    src = INST[(0x80000000,0) if inst == -1 else (0,inst)]
    for _,r in chunks(get(src,b'lrgn')):
        a,z = struct.unpack_from('<HH',get(r,b'rgnh'))
        if not a <= pitch <= z:
            continue
        w = WAVES[struct.unpack_from('<HHII',get(r,b'wlnk'))[3]]
        freq = struct.unpack_from('<HHIIHH',get(w,b'fmt '))[2]
        ws = get(r,b'wsmp')
        _,root,cents,atten,_,loop = struct.unpack_from('<IHhiII',ws)
        pcm = np.frombuffer(get(w,b'data'),'<i2').astype(float)
        pcm /= max(1,np.max(abs(pcm)))
        if loop:
            _,_,head,size = struct.unpack_from('<IIII',ws,20)
        else:
            head,size = 0,0
        step = freq/RATE*2**((pitch-root+cents*.01)/12)
        return pcm,step,head,size
    raise ValueError((inst,pitch))


@functools.lru_cache(512)
def play(inst,key,samples,tune=0):
    pcm,step,head,size = patch(inst,key)
    x = np.arange(samples)
    t = x/RATE
    v = x*step*2**(tune/1200)
    if inst in (56,60,61,40,48,73):
        sigma = np.clip((t-.067)*5,0,1)
        v += np.sin(t*36+tune*.24)*step*(13.8 if inst==56 else 8.2)*sigma
        v -= np.exp(-t*49)*step*18
    if size:
        v = np.where(v>=head,head+np.mod(v-head,size),v)
    sig = np.interp(v,np.arange(len(pcm)),pcm,right=0.)
    if inst in (0,1,6,11,46):
        sig *= np.exp(-t*(3.35 if inst!=6 else 5.45))
    if inst in (48,49):
        sig *= np.minimum(1.,t*19)
    if inst==56:
        # Round off the grain of tiny sample loops, retain the brass attack and add
        # an independently detuned, vibrato-bearing reed-like sustained partial.
        phase = (v/step)*2*np.pi*440*2**((key-69)/12)/RATE
        edge = (np.sin(phase)+.61*np.sin(2*phase+.17)+.32*np.sin(3*phase)+
                .18*np.sin(4*phase)+.16*np.sin(5*phase+.18)+.091*np.sin(6*phase))
        sig = .98*sig+.125*edge*np.minimum(t*95,1.)
        sig = np.tanh(1.22*sig)*(.93+.07*np.sin(35*t+.5)*sigma)
    fade = .012 if inst==-1 else min(.083,samples/RATE*.24)
    sig *= np.minimum(1,t*640)*np.minimum(1,(len(t)/RATE-t)/fade)
    return sig.astype(np.float32)


class Score:
    """Each phrase contributes its own metre and tempo. Tails wrap over the loop."""
    def __init__(self, bars):
        self.bars = bars
        self.offsets = np.cumsum([0]+[length*60/bpm for bpm,length in bars])
        self.n = round(self.offsets[-1]*RATE)
        self.dry = np.zeros((self.n,2),dtype=np.float32)
        self.room = np.zeros_like(self.dry)
        self.peak = 0

    def note(self,bar,inst,n,at,dur,gain,pan=0,tune=0,send=.18):
        if not n or not gain:
            return
        bpm,length = self.bars[bar]
        beat = 60/bpm
        start = round((self.offsets[bar]+at*beat)*RATE)%self.n
        samples = max(120,round(dur*RATE*beat))
        sig = play(inst,n,samples,tune)
        data = sig[:,None]*np.sqrt([1-pan,1+pan])*gain
        m = min(len(data),self.n-start)
        self.dry[start:start+m] += data[:m]
        self.room[start:start+m] += data[:m]*send
        if m!=len(data):
            self.dry[:len(data)-m] += data[m:]
            self.room[:len(data)-m] += data[m:]*send

    def render(self, ffmpeg, out):
        bus = self.dry
        for k,d in enumerate([.036,.052,.091,.137,.195,.267,.304,.399,.505,.665,.829]):
            mix = self.room[:,::-1] if k%2 else self.room
            bus += np.roll(mix,round(d*RATE),axis=0)*(.68*.826**k)
        bus = sosfilt(butter(2,44,btype='highpass',fs=RATE,output='sos'),bus,axis=0)
        bus = sosfilt(butter(1,15900,fs=RATE,output='sos'),bus,axis=0)
        # Gentle soft peak control. Never normalize individual chords or dropouts.
        bus = np.tanh(bus*.91/np.quantile(abs(bus),.9975))*.94
        print(out.name, 'duration',round(self.n/RATE,3),'dB RMS',round(20*math.log10(np.std(bus)),1),
              'peak',round(float(abs(bus).max()),3),'seam',round(float(abs(bus[-1]-bus[0]).max()),4))
        subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-y','-f','f32le','-ar',str(RATE),'-ac','2',
                        '-i','pipe:0','-c:a','libvorbis','-q:a','6',str(out)],input=bus.astype('<f4').tobytes(),check=True)
        play.cache_clear()
