"""Paint three koi materials in the UV coordinates of the swept body, BLP1."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/"docs/py"),str(ROOT/"tools/vfx_studio")]
from pigment import rgb,ramp
from war3_art_lib import write_and_verify_blp

def surface(style):
    # x follows the spine. The single wrap seam is under the belly.
    x,a=np.meshgrid(np.linspace(0,1,1024),np.linspace(-1,1,512))
    u=abs(a);pi=np.pi
    y=(.5+.5*np.cos(a*pi))
    light=np.clip(.07+.74*y+.16*np.cos((a+.19)*pi*2)+.05*np.sin(17*x+6*a),0,1)
    def paint(stops):return ramp(light,list(zip((0,.22,.51,.8,1.),stops.split())))
    def silk(k):return 1/(1+np.exp(np.clip(k,-50,50)))
    def mix(c,d,g):return c+(d-c)*np.clip(g,0.,1.)[:,:,None]
    white=paint("1c3657 527fa2 a3d3da fff3da fffae8")
    ink=paint("070d29 141f43 153a58 146368 147875")
    red=paint("540b37 8d1e2f d13421 f45525 feae5a")
    jade=paint("121532 003453 047080 39d6ae b6ffdd")
    gold=paint("6f1936 aa3925 e59429 fddf70 fffbac")
    base,pigment,other={"Shu":(white,red,ink),"Lan":(jade,white,ink),"Jin":(red,gold,white)}[style]
    high=style=="Jin"
    noise=.058*np.sin(x*66+a*19)+.12*np.sin(31*x-9*a)+.044*np.sin(39*a-x*85)
    border=np.cos(7*pi*x+1.05*np.sin(2*pi*a)+noise*3)-.46*u+.22
    if high:border+=1.-.68*u
    color=mix(base,pigment,silk(-border*29))
    mottles=np.sin(13*x+21*a)+np.sin(33*x-a*13)+.85*np.sin(14*x-6*a)
    color=mix(color,other,.88*silk(44*(1.95-mottles))*silk(80*(u-.73)))
    # Curved gill plate and hand-scale arcs. Keep the head free of scales.
    gill=x-.255+.07*np.power(abs(u-.36)*2,1.15)
    face=mix(pigment,base,silk(48*(u-.48-.045*np.cos(25*x))))
    face=mix(face,white,silk(66*(np.hypot((x-.109)*5.5,a*1.32)-.18)))
    color=mix(color,face,silk(84*gill))
    color=mix(color,ink,silk(480*(np.abs(gill)-.013))*silk(100*(u-.676)))
    color=mix(color,gold,silk(600*(np.abs(gill+.009)-.006))*silk(100*(u-.74)))
    # Stagger each scale row and ease the last rows into the tail root.
    s=x*13.5+np.sin(a*pi)*.45
    q=a*6.8
    row=np.floor(q);dx=s-(row%2)*.5;dy=(q%1)-.5
    fringe=np.abs(((dx+.49+.19*np.sqrt(1.-3.97*dy**2))%1)-.5)
    body=silk(-70*(gill-.02))*silk(60*(u-.68))*silk(62*(x-.91))
    color=mix(color,ink,body*.42*silk(67*(fringe-.11)))
    color=mix(color,rgb("ffffbd"),body*(.83 if high else .63)*silk(140*(fringe-.035))*(1-1.45*abs(dy)))
    color=mix(color,white,(.25+.6*high)*silk(305*(abs(u-.275-.032*np.sin(x*8))-.018)))
    color=mix(color,ink,.72*silk((x-.082)*90)*silk((u-.535)*110)*silk((.489-u)*90))
    color=mix(color,rgb("fde6a1"),silk((abs(u-.518)-.011)*490)*silk((x-.21)*125))
    return Image.fromarray(np.clip(color,0,255).astype('u1')).resize((512,256),Image.Resampling.LANCZOS)

def issue(out):
    folder=out/"rain/textures"
    folder.mkdir(exist_ok=True,parents=True)
    for name in ['Shu','Lan','Jin']:
        write_and_verify_blp(folder/(name+".blp"),surface(name).convert("RGBA"),fmt="jpeg",quality=93,has_alpha=False)

if __name__=="__main__":
    issue(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"map/resource")
