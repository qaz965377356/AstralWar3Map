"""Prepare the player's supplied gameplay reference for this local boss demo.
Usage: cues.py path/to/ffmpeg path/to/the/upload.mp4. Do not extract the song.
"""
import subprocess
import sys
from pathlib import Path
import numpy as np
from scipy.io.wavfile import write
from scipy.signal import butter, sosfilt
ff, src=sys.argv[1:]
dest=Path(__file__).resolve().parents[2]/"Game"
base=[ff,"-loglevel","error","-y"]
for name,at,crop in [("ScarletCard",99.57,"928:218:198:62"),("MoonCard",34.03,"986:218:144:62")]:
    subprocess.run(base+["-ss",str(at),"-i",src,"-frames:v","1","-vf","crop="+crop,str(dest/"Assets"/(name+".png"))],check=True)
fs=44100
pcm=np.frombuffer(subprocess.check_output(base+["-i",src,"-vn","-ar",str(fs),"-ac","1","-f","f32le","pipe:1"]),'<f4')
def clip(name,start,end,fade=.16):
    audio=pcm[round(start*fs):round(end*fs)].copy()
    audio=sosfilt(butter(2,72,fs=fs,btype="highpass",output="sos"),audio)
    t=np.arange(len(audio))/fs
    audio*=np.minimum(1,t/.012)*np.minimum(1,(t[-1]-t)/fade)
    audio=np.tanh(audio*.7/max(.04,np.quantile(abs(audio),.965)))
    audio*=min(.93/max(abs(audio)),.21/np.std(audio))
    write(str(dest/"Audio"/(name+".wav")),fs,(audio*32767).astype("<i2"))

# Clean pre-song sections. Effects include the original cast vocal where present.
clip("RushCall",2.095,3.95)
clip("ThornCall",10.45,13.74,.36)
clip("BatCall",25.27,28.25,.45)
clip("MoonCall",32.43,35.80,.15)
clip("SpearCall",96.74,100.40,.2)
clip("Crack",90.86,92.20,.26)
clip("Crush",82.53,83.83,.27)
clip("DarkLaugh",84.75,88.97,.27)
