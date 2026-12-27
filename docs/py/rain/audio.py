"""Edit the three original Foley banks into independent 3D action cues.

Native contact callbacks own playback, including when a spell is cancelled.
No cutscene audio or fixed delay is baked over later interactive strikes.
"""
from pathlib import Path
import wave
import sys
import numpy as np
from scipy.signal import butter, sosfilt, resample_poly

ROOT=Path(__file__).resolve().parents[3]
RAW=Path(__file__).resolve().parent/"foley"
RATE=22050

def read(file):
    with wave.open(str(file),"rb")as f:
        assert f.getsampwidth()==2
        data=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,f.getnchannels())
        return resample_poly(data.mean(1)/32768.,RATE,f.getframerate())

def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(path),'wb')as f:
        f.setparams((1,2,RATE,0,"NONE",""))
        f.writeframes(np.rint(32767*np.clip(data,-.999,.999)).astype('<i2').tobytes())

def bank(folder):
    for source in ["guard","gate","pond"]:
        save(RAW/(source+'.wav'),read(next((folder/source).glob("*.wav"))))

# Timing verified on the saved masters; the cloth cut and the wooden
# latch have intentionally different impacts and matched short tails.
pieces={
 "open":("guard",.0,.62), "silk":("guard",1.97,2.73),
 "rattle":("guard",5.99,6.5), "bell":("guard",7.995,9.27), "shut":("guard",9.988,10.45),
 "lintel":("gate",.017,2.094),"rise":("gate",3.16,5.22),"impact":("gate",6.11,7.77),
 "glass":("gate",9.574,11.59),"small":("pond",.24,1.08),"plink":("pond",2.21,2.82),
 "pool":("pond",4.692,6.95)
}

# start, relative strength, playback rate and optional maximum duration
layers={
 "Q":[("silk",0,.83,1.48),("shut",.058,.47,1.51),("rise",.016,.39,2.97,.54)],
 "Cross":[("silk",0,.66,1.05),("bell",.064,.32,1.42,.42)],
 "Contact":[("small",0,.75,1.65,.34),("shut",0,.46,1.34)],
 "Twin":[("glass",0,.81,1.43,.56),("small",.023,.77,1.37,.37)],
 "W":[("open",0,.89,1.12),("shut",.024,.65,1),("rattle",.052,.31,.96)],
 "Turn":[("small",0,.70,1.04),("silk",0,.55,1.31)],
 "Parry":[("glass",0,1,1.19,1.12),("impact",.016,.63,1.35,.64),("shut",.025,.63,.8)],
 "E":[("plink",0,.74,1.07),("small",0,.68,1.51),("silk",.018,.62,1.51)],
 "R":[("lintel",0,.92,1.03,1.01),("pool",.04,.4,1.32,.73)],
 "Spring":[("small",0,.76,.83),("rattle",.037,.25,.68)],
 "Signal":[("bell",0,1,.83),("bell",.024,.28,1.53),("open",.01,.14,1.66)],
 "Pearl":[("rise",0,.72,1.89),("plink",0,.46,.99)],
 "Breach":[("glass",0,.45,1.56,.54),("rise",0,.81,1.99),("small",.022,.43,.78)],
 "Fall":[("pool",0,.86,1.1,1.25),("impact",.004,.81,1.44,.88)],
 "Gold":[("impact",0,1,.89,1.47),("pool",.031,.85,.96,1.26),("bell",.112,.36,.65,1.6)],
}

def mix(parts,sources):
    out=np.zeros(round(3.3*RATE));stop=0
    for key,time,weight,pitch,*limit in parts:
        f,a,b=pieces[key]
        s=sources[f][round(a*RATE):round(b*RATE)]
        s=resample_poly(s,1000,round(pitch*1000))
        if limit:s=s[:round(limit[0]*RATE)]
        assert len(s)>300 and np.max(np.abs(s))>.002
        s=s/max(np.percentile(np.abs(s),99.6),.002)
        fade=min(round(RATE*.081),len(s)//5)
        s[-fade:]*=np.linspace(1,0,fade)**2
        s[:35]*=np.linspace(0,1,35)
        t=round(time*RATE)
        out[t:t+len(s)]+=weight*s
        stop=max(stop,t+len(s))
    # Nearly dry for stacked casts. Short, quiet reflection keeps the
    # impact distinct from the halo even on single-channel clients.
    data=out.copy()
    for lag,gain in [(.032,.094),(.067,.068),(.106,.041)]:
        frame=round(lag*RATE);data[frame:]+=out[:-frame]*gain
    data=sosfilt(butter(2,55,fs=RATE,btype="highpass",output="sos"),data[:stop+round(.13*RATE)])
    window=RATE//20
    crest=max(np.sqrt(np.mean(data[i:i+window]**2)) for i in range(0,len(data)-window,window//3))
    result=.74*np.tanh(.284*data/max(crest,.01))
    result[-850:]*=np.linspace(1,0,850)
    return result

def build(out):
    sources={s:read(RAW/(s+".wav")) for s in ("guard","gate","pond")}
    for key,p in layers.items():
        data=mix(p,sources)
        assert np.isfinite(data).all() and max(abs(data))<.76
        save(out/"SkillAudio"/("H020_"+key+".wav"),data)
    print("Tinglan",len(layers),"mono action cues")

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=='--masters':bank(Path(sys.argv[2]))
    build(ROOT/'map/resource')
