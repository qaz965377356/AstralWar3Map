"""Dry player-side Foley and combat design. All transients synthesized offline."""
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io.wavfile import write
from pathlib import Path

R = 44100
out = Path(__file__).resolve().parents[2]/'Game/Audio'
rng = np.random.default_rng(114206)
T = np.arange(round(R * 2.2))/R
pi = np.pi
TAU = 2*pi


def ramp(t, target=.005):
    return 1-np.exp(-np.maximum(t,0)/target)


def fizz(lo,hi):
    a = sosfilt(butter(2,(lo,hi),btype='bandpass',fs=R,output='sos'),rng.normal(size=len(T)))
    return a/np.std(a)


def smoke(freq,fall,speed=24):
    v = T*fall+(freq-fall)/speed*(1-np.exp(-speed*T))
    return np.sin(TAU*v)


def chime(f,decay,partials,vibe=0):
    y = 0
    for j,(ratio,amp) in enumerate(partials):
        wave = np.sin(TAU*f*ratio*T+vibe*np.sin(T*38+j*.61))
        y += wave*amp*np.exp(-T*(1+.43*j)/decay)
    return y*ramp(T,.0012)


def later(x, t):
    n=int(t*R)
    return np.concatenate((np.zeros(n),x[:len(x)-n]))


def swipe(total,peak,freq,air):
    g = ((T-peak)/total)**2
    env = np.exp(-g*3.24)*ramp(T,.008)
    return env*(fizz(freq*.26,freq*1.1)*.52+fizz(freq*1.27,8200)*air+
                smoke(freq*.41,92,11)*.28+fizz(84,300)*.49)


def thump(hz,wet=1):
    # Coherent low down-sweep and a second cavity, with a separate dry transient.
    m = (smoke(hz*4.1,hz,56)*.82+smoke(hz*2.4,hz*.76,30)*.48)*np.exp(-T*22)
    m += .64*fizz(118,460)*np.exp(-T*33)+.36*fizz(500,2500)*np.exp(-T*72)
    m += wet*.63*fizz(2800,11700)*np.exp(-T*152)
    return m*ramp(T,.00072)


def grit(n,tonal=False):
    result = np.zeros_like(T)
    for i in range(n):
        start = rng.uniform(.016,.256)
        freq = rng.uniform(550,4600)
        if tonal:
            shard = chime(freq,.053,[(1,.85),(1.4,.16),(2.22,.14)])
        else:
            shard = fizz(max(185,freq*.28),freq*1.28)*np.exp(-T*107)*ramp(T,.0002)
        result += later(shard,start)*np.exp(-5*start)
    return result


def export(name,sig,length,room=.04,ceiling=.91):
    x = sig
    for i,sec in enumerate((.031,.054,.088,.146,.234)):
        x=x+later(sig,sec)*room*.71**i
    x = sosfilt(butter(2,48,fs=R,btype='highpass',output='sos'),x)[:round(length*R)]
    x = np.tanh(x*.91/np.quantile(np.abs(x),.987))
    x *= np.minimum(1,np.arange(len(x))/26)*np.minimum(1,np.arange(len(x))[::-1]/612)
    x *= ceiling/np.max(abs(x))
    write(out/(name+'.wav'),R,(x*32767).astype('<i2'))
    print(name,len(x),round(20*np.log10(np.std(x)),2))


# Contact differs from weapon movement. The three contact sounds share a low
# register so blade, umbrella and wisp all have physical weight.
steel = [(1,.47),(1.514,.27),(2.79,.21),(3.362,.08),(4.31,.05)]
crystal = [(1,.72),(1.497,.31),(2.001,.21),(2.57,.18),(3.75,.12)]
reed = [(1,.78),(2,.38),(3.003,.17),(5.1,.08)]
export('DrawBlade',swipe(.071,.044,2680,.135)+.26*chime(1320,.131,steel)+
       .39*smoke(1348,252,15)*np.exp(-((T-.047)/.042)**2),.248)
export('DrawSilk',swipe(.089,.059,894,.11)+.21*swipe(.052,.109,1830,.13),.243)
export('DrawFox',swipe(.096,.073,1331,.17)+.33*chime(735,.136,crystal,.28),.32)
export('BladeBite',.52*thump(145,.46)+.19*swipe(.055,.042,3260,.25)+.83*chime(968,.112,steel,.14)+
       .10*later(fizz(1130,4200)*np.exp(-T*73),.016)+.069*grit(5),.31,.067)
export('EdgeBite',.49*thump(121,.42)+.20*swipe(.054,.048,2150,.27)+.64*chime(683,.135,steel,.23)+
       .18*later(chime(1781,.064,steel),.013)+.039*grit(4),.32,.06)
export('CaneBite',1.14*thump(99)+.28*chime(342,.083,reed)+.22*later(thump(218),.016)+
       .29*swipe(.05,.019,790,.41)+.185*grit(6),.29)
export('OrbBite',.83*thump(146,.62)+.38*chime(610,.112,crystal)+
       .17*smoke(1128,353,18)*np.exp(-T*17)+.061*grit(6,True),.36,.091)
export('FinishHit',.92*thump(76,.43)+later(.21*thump(132,.39)+.26*swipe(.083,.04,1835,.29),.019)+
       .19*fizz(94,688)*np.exp(-T*17)+.51*chime(480,.21,steel)+.13*grit(11,True),.55,.088)
export('FocusParry',.71*thump(144)+.68*chime(1047,.24,steel)+.53*later(chime(1567,.29,steel),.031)+
       .37*later(swipe(.154,.041,2884,.42),.018)+.135*grit(11,True),.81,.22)
export('CrackGuard',1.15*thump(64)+.39*grit(29,True)+.45*later(thump(92),.06)+
       .63*fizz(170,1200)*np.exp(-T*11)+.24*chime(698,.33,crystal),.91,.2)
export('BodyHit',1.24*thump(87,.42)+.33*later(thump(144,.39),.039)+.53*fizz(66,345)*np.exp(-T*10),.49,.14)
export('Glide',.78*swipe(.136,.079,648,.14)+.33*swipe(.103,.114,2097,.14)+
       .36*smoke(412,67,11)*ramp(T,.028)*np.exp(-T*8.2),.391)
export('CutThrough',swipe(.137,.074,1445,.22)+.6*later(thump(92),.072)+
       .31*chime(457,.166,steel)+.23*later(swipe(.172,.121,2848,.17),.062),.49,.085)
export('BreakFrost',thump(86)+.47*grit(28,True)+.63*swipe(.173,.078,1810,.59)+
       .13*chime(1320,.42,crystal)+.27*later(fizz(1200,6400)*np.exp(-T*12),.081),.95,.15)
export('Butterfly',.62*thump(108,.4)+.33*chime(717,.237,steel)+sum(later(swipe(.059,.04,1903+i*420,.21)*.38+
       .42*chime(778+i*197,.092,steel,.09),i*.058) for i in range(5))+.11*grit(14,True),.67,.11)
export('Lotus',.52*swipe(.18,.12,1248,.31)+.49*thump(127,.31)+
       sum(later(chime(f,.281,crystal,.17)*.53,i*.052) for i,f in enumerate((466,698,932,1397))),1.06,.149)
export('Oath',.92*thump(62)+.47*later(swipe(.38,.15,1630,.29),.046)+
       .46*chime(233,.8,steel)+.26*chime(466,.42,crystal)+.44*fizz(74,268)*np.exp(-T*4.44),1.32,.19)
export('Release',.77*thump(126,.34)+.33*grit(10,True)+.42*swipe(.12,.084,1244,.29),.43,.134)
export('RushWind',.48*smoke(115,526,2.1)*np.exp(-((T-.21)/.15)**2)+.53*swipe(.23,.22,1643,.17),.52)
export('GateOpen',sum(later(chime(f,.58,crystal)*.63,i*.103) for i,f in enumerate((392,587,784,1175)))+
       .36*later(swipe(.32,.2,455,.105),.2),1.71,.21)
export('BossGate',1.08*thump(51)+.63*chime(155,.92,steel)+.29*chime(233,.77,crystal)+
       .24*swipe(.51,.26,477,.23)+.14*grit(19,True),1.93,.177)
