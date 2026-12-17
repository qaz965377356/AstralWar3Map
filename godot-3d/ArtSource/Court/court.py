"""Offline diffuse/light bake of the 20 m circular court. Python + NumPy + Pillow."""
from pathlib import Path
from math import pi
import numpy as np
from PIL import Image

size=2048
dest=Path(__file__).resolve().parents[2]/'Game/Assets/Court.png'
rng=np.random.default_rng(718)
y,x=np.mgrid[:size,:size].astype(np.float32)
x,y=((p+.5)*20/size-10 for p in (x,y))
r=np.hypot(x,y)
a=np.arctan2(x,y)

def noise(width):
    grid=Image.fromarray(rng.normal(size=(width,width)).astype(np.float32))
    return np.asarray(grid.resize((size,size),Image.Resampling.BICUBIC))

def line(d,half=.011):
    return np.clip((half+.005-abs(d))/.01,0,1)

def mix(c,m):
    col[:]+=(np.asarray(c,dtype=np.float32)-col)*m[:,:,None]

def ring(radius,width=.012):
    return line(r-radius,width)

def period(p):
    return (p+.5)%1-.5

# Staggered granite slabs. Bevels face the moon and pick up a narrow highlight.
u,v=(x+y)*.707107,(x-y)*.707107
row=v/1.04
column=u/2.08+.5*(np.floor(row)%2)
dx,dy=period(column+.5)*2.08,period(row+.5)*1.04
gap=np.where(abs(dx)<abs(dy),dx,dy)
turbulence=noise(12)*2+noise(36)*2+noise(100)*1.4+noise(440)*1.3+noise(size)*1.35
value=turbulence+np.sin(np.floor(row)*113+np.floor(column)*431)*3
value+=line(gap-.014,.005)*12-line(gap,.009)*27
value+=6*np.sin(x*.52+y*.37)+8*np.cos(.72*y)
col=np.zeros((size,size,3),np.float32)
col[:]=(68,96,113)
col+=value[:,:,None]
# Low-contrast engraved compass lotus. The outer gold band marks the walk limit.
gold=(201,166,103)
jade=(107,172,175)
mix((34,57,73),ring(1.48,.11)*.72+ring(6,.068)*.6+ring(9.42,.41)*.74)
for radius,width,opacity in [(1.365,.009,.7),(1.42,.018,.8),(1.54,.011,.65),
                               (5.93,.012,.5),(6.05,.02,.52),(9,.022,.96),
                               (9.10,.01,.74),(9.69,.015,.82),(9.82,.024,1)]:
    mix(gold,ring(radius,width)*opacity)
for angle,count,scale,shade in [(a,8,1.27,gold),(a+pi/8,8,.94,jade),(a+pi/8,8,5.47,jade)]:
    sector=period(angle*count/(2*pi))*2*pi/count
    side=abs(r*np.sin(sector))
    q=r*np.cos(sector)/scale
    petal=side-scale*(.148*np.sin(q*pi)**2+.038*np.sin(q*pi))
    ink=line(petal,.013 if scale<2 else .009)*((q>=0)&(q<=1))
    mix(shade,ink*(.78 if scale<2 else .23))
    if scale<2:mix(gold,.20*((petal<0)&(q>=0)&(q<=1)))
    else:mix(jade,.25*line(side,.009)*((q>.32)&(q<1)))
for n,rad,length in [(32,1.48,.045),(64,6,.032),(96,9.4,.19)]:
    diamond=abs(period(a*n/(2*pi)))*rad*2*pi/n+abs(r-rad)
    mix(gold,line(diamond-length,.012)*.85)
    mix(gold,(diamond<length*.28)*.75)
mix(gold,ring(.23,.024)+ring(.16,.008))
# Indirect warm light from the twelve lanterns, contact and rail shadows.
arc=period(a*6/pi)*pi/6
dist2=(r-9.65)**2+2*r*9.65*(1-np.cos(arc))
col+=np.exp(-dist2*.52)[:,:,None]*np.array([100,48,10],np.float32)
col*=(1-.38*np.exp(-dist2*4)-.28*np.clip((r-9.18)/.8,0,1))[:,:,None]
col+=turbulence[:,:,None]*.57
col[r>10.035]=0
Image.fromarray(np.clip(col,0,255).astype('uint8')).save(dest)
print(dest)
