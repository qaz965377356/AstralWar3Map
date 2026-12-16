"""Hawke's local straight-alpha brushes. Only the energy grain scrolls."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from war3_art_lib import encode_blp1_paletted

NAMES = ("SunInlay","SunGrain","SunDust","SunShard","SunScript","SunStone",
         "SunSmoke","SunPinion","SunWard","SunGlint","SunCompass")


def turbulence(shape,seed,periodic=False):
    rng=np.random.default_rng(seed)
    out=np.zeros(shape)
    for n,weight in [(6,.38),(12,.26),(24,.2),(48,.11),(96,.05)]:
        field=rng.standard_normal((n,n)).astype('f')
        if periodic:
            field=np.tile(field,(1,3))
        blurred=Image.fromarray(field).resize((shape[1]*(3 if periodic else 1),shape[0]),Image.Resampling.BICUBIC)
        out+=weight*np.asarray(blurred)[:,shape[1]:2*shape[1]] if periodic else weight*np.asarray(blurred)
    if periodic:
        out[:,-1]=out[:,0]
    return out


def rune():
    # Painted concentric script, compass points and broken outer inlay.
    n=512
    tile=Image.new('L',(n,n))
    pen=ImageDraw.Draw(tile)
    def point(a,r):
        return 256+r*np.cos(a),256+r*np.sin(a)
    for r,w in ((211,3),(178,5),(166,2),(113,2)):
        pen.ellipse((256-r,256-r,256+r,256+r),outline=220,width=w)
    for i in range(24):
        a=i*np.pi/12
        pen.arc((31,31,481,481),15*i+2,15*i+13,200,5)
        pen.line((point(a,207),point(a,232 if i%3 else 245)),255,4)
        pen.line([point(a+.04,185),point(a+.105,202),point(a+.145,188),point(a+.20,202)],230,4)
        pen.line((point(a+.105,182),point(a+.105,196)),255,3)
        if i%3==0:
            pen.polygon([point(a,174),point(a-.089,132),point(a,71),point(a+.089,132)],230)
            pen.polygon([point(a,157),point(a-.04,132),point(a,91),point(a+.04,132)],0)
            pen.line([point(a-.31,161),point(a,92),point(a+.31,161)],210,3)
    return np.asarray(tile.filter(ImageFilter.GaussianBlur(1.3)))/255


def brushes(folder):
    v,u=np.mgrid[-1:1:128j,0:1:256j]
    a=2*np.pi*u
    fine=turbulence(v.shape,11,True)
    f=v+.18*np.sin(a*2+v*5)+fine*.14
    grain=.38+.26*np.cos(11*f-3*a)+.24*np.sin(33*f+a)+.33*fine
    x=2*u-1
    r=np.hypot(x,v)
    masks=[(.42+.58*np.exp(-9*v*v))*(1-v*v)**1.6,
           np.clip((grain-.03)*1.42,0,1)*(1-v*v)**1.35,
           np.exp(-4*r*r)*np.maximum(0,1-r*r),
           np.clip(5*(1-abs(x)*1.3-abs(v)),0,1)*(.55+.45*(x>0)), rune()]
    y,x=np.mgrid[-1:1:256j,-1:1:256j]
    r=np.hypot(x,y)
    fog=turbulence(r.shape,44)
    stone=np.clip(1.5-r*1.9+fog*.85,0,1)*np.clip(6*(1-r),0,1)
    masks.append(stone)
    smoke=np.zeros_like(r)
    # 4x4 animated billows, with transparent gutters around every frame.
    for i in range(16):
        t=i/15
        xx,yy=x[::4,::4],y[::4,::4]
        layer=np.roll(fog[::4,::4],-i//2,axis=0)
        radius=np.hypot(xx,yy)
        alpha=np.clip(1.7-1.6*radius/(.52+.41*t)+layer-.58*t,0,1)
        a,b=64*(i//4),64*(i%4)
        smoke[a:a+64,b:b+64]=alpha*np.clip((.95-radius)*9,0,1)
    masks.append(smoke)
    # Curved vane, shaft, striations and torn tips. U follows the feather.
    s=(x+1)/2
    shaft=y-.21*np.sin(s*np.pi)
    barbs=.73+.20*np.sin(84*(s-abs(shaft)*.24)+2*fog)+.18*fog
    edge=(.82-.26*s)*np.maximum(0,np.sin(s*np.pi))**.63
    vane=np.clip((edge-abs(shaft)+.062*fog)*9,0,1)*barbs
    masks.append(np.maximum(vane,.95*np.exp(-350*shaft**2))*np.clip((1-abs(x))*13,0,1))
    # Kite with a hollow central sun and two chevrons.
    border=np.maximum(abs(x)+.56*np.maximum(0,y),abs(y)+.46*abs(x))
    ward=np.maximum.reduce([np.exp(-((border-.82)/.04)**2),
          np.exp(-((r-.285)/.037)**2),np.exp(-((y+.51-.65*abs(x))/.047)**2),
          np.exp(-((y-.27-.47*abs(x))/.045)**2),np.exp(-38*abs(x)-5*r*r)])
    masks.extend([ward*np.clip(18*(.93-border),0,1),
        np.clip(np.exp(-9*r)+np.exp(-37*abs(y)-4*abs(x))+np.exp(-44*abs(x)-6*abs(y)),0,1)])
    # R: an eight-point compass with long cardinal rays, an open centre and soft solar corona.
    angle=np.arctan2(y,x)
    tooth=np.cos(8*angle)
    tip=.53+.40*np.maximum(0,tooth)**6
    rim=np.exp(-((r-.83)/.013)**2)*(.24+.76*np.maximum(0,np.cos(32*angle)))
    corona=np.exp(-((r-.46)/.22)**2)*(.18+.11*fog)*np.clip(6*(1-r),0,1)
    masks.append(rim+corona+np.exp(-((r-tip)/.036)**2)+
                 np.exp(-((r-.395)/.019)**2)+np.exp(-((r-.72)/.013)**2)*np.maximum(0,-tooth))
    for name,alpha in zip(NAMES,masks,strict=True):
        tex=Image.new("RGBA",alpha.shape[::-1],"white")
        tex.putalpha(Image.fromarray((255*alpha.clip(0,1)).astype('uint8')))
        (folder/(name+".blp")).write_bytes(encode_blp1_paletted(tex))
