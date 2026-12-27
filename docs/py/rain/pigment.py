"""Native material baking and the original 'two fish over reeds' textile."""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from war3_art_lib import write_and_verify_blp
from blp_cache import BlpCache

ROOT=Path(__file__).resolve().parents[3]
PI=math.pi
TAU=math.tau

def rgb(h):
    return np.frombuffer(bytes.fromhex(h),np.uint8).astype(np.float32)

def ramp(v,stops):
    pos,hexes=zip(*stops)
    colors=np.stack(list(map(rgb,hexes)))
    return np.stack([np.interp(v,pos,k)for k in colors.T],axis=2)

def cloth(d,out):
    cache=BlpCache(ROOT/"assets")
    for i,name in enumerate(("Indigo","Jade","Silk")):
        # Materials on the vault rig have independent UV islands for the face
        # and fringe. Keep skin values separate from the woven brocade.
        tex=cache.mipmaps(d["textures"][i]["path"])[0]
        r,g,b,a=tex.transpose(2,0,1)
        light=.31*r+.47*g+.22*b
        if i==0:
            base=ramp(light,[(0,"050b19"),(.12,"0b182b"),(.21,"10354c"),(.345,"115a63"),
                             (.48,"1b887d"),(.62,"39b4ad"),(.71,"72d4c6"),(.9,"e5f5e7"),(1,"fff7df")])
            red=ramp(r,[(0,"37112c"),(.37,"82213b"),(.68,"df482c"),(.92,"ff8841"),(1,"ffe187")])
            copper=np.clip((r-g-.054)*7.8,0,1)
            base+=copper[:,:,None]*(red-base)
        elif i==1:
            base=tex[:,:,:3]*255
            # Only the iris swatch in this material should catch amber.
            y,x=np.mgrid[0:tex.shape[0],0:tex.shape[1]]
            pupil=(y>tex.shape[0]*.68)&(x<tex.shape[1]*.26)
            amber=ramp(r,[(0,"060f21"),(.17,"11223c"),(.32,"166165"),(.55,"389488"),(.8,"f09b3b"),(1,"ffe279")])
            base=np.where(pupil[:,:,None],amber,base)
        else:
            # Ink at the roots, turquoise highlights with warm pearl tips.
            base=ramp(light,[(0,"061423"),(.38,"09182d"),(.52,"0a2445"),(.62,"134565"),
                             (.705,"1b687f"),(.81,"50b9ba"),(.89,"a1e6d7"),(.952,"e1fff0"),(1,"ffffe8")])
        pixels=np.dstack((np.clip(base,0,255),255*a))
        write_and_verify_blp(out/(name+".blp"),Image.fromarray(np.rint(pixels).astype("u1")),
                             fmt="jpeg",quality=95,has_alpha=True)

def parasol():
    # The weave is authored in one polar UV disk. All hinges share it:
    # closing the real mesh gathers the same fish and gold seams into a bud.
    n=1024
    ax=np.linspace(-1,1,n,dtype=np.float32)
    x,y=np.meshgrid(ax,ax)
    r=np.sqrt(x*x+y*y)
    phi=np.arctan2(y,x)
    panel=np.cos(16*phi)
    value=r+.013*panel
    teal=ramp(value,[(0,"07243e"),(.15,"123957"),(.34,"17566a"),(.58,"087276"),
                     (.78,"159b97"),(.83,"4cbcab"),(.91,"93dbbd"),(.928,"fff5c2"),
                     (.934,"914b24"),(.96,"0b4257"),(.986,"ebbd70"),(1,"fff2b5")])
    paper=np.cos(32*phi)*.024+.06*panel+.025*np.sin(r*345)+.08*np.cos(phi+1.4)
    teal*=1+paper[:,:,None]
    color=np.clip(teal,0,255).astype("u1")
    img=Image.fromarray(color)
    draw=ImageDraw.Draw(img)
    def pt(a,b):
        return (int(n*(a+1)/2),int(n*(b+1)/2))
    def polar(a,q):
        return pt(math.cos(a)*q,math.sin(a)*q)
    def line(ps,c,w=2):
        draw.line(ps,fill="#"+c,width=w,joint="curve")
    def mark(a,q,t,c):
        i,j=polar(a,q)
        draw.ellipse((i-t,j-t,i+t,j+t),fill="#"+c)
    for k in range(16):
        a=k*TAU/16
        line([polar(a,.034),polar(a,.998)],"10445a",6)
        line([polar(a-.003,.06),polar(a-.003,.985)],"e1c477",2)
        for hue,q in [("dfb373",.98),("ffedb0",.9),("91e9cf",.755),("145065",.86),("269d98",.805)]:
            line([polar(a+t*TAU/16,q-.041*math.sin(PI*t))for t in np.linspace(0,1,29)],hue,4)
        for j in range(2):
            s=(-1)**j
            line([polar(a+s*.083*math.sin(t*PI),.9-.23*t)for t in np.linspace(0,1,23)],"fff1ae",3)
        mark(a,.883,9,"ffe7a5")
        mark(a,.883,5,"a44831")
        u=a+PI/16
        for j in range(4):
            q=.315+j*.06
            line([polar(u+.072*math.cos(t),q+.046*math.sin(t)) for t in np.linspace(.09,PI-.09,16)],"228784",3)
        draw.polygon([polar(u+da,q)for da,q in [(.0,.895),(.027,.844),(0,.807),(-.027,.844)]],fill="#fff0b7")
        mark(u,.783,4,"ffc469")
    for angle,hues in [(0.1,("682035","da362d","ff733b","ffe3a1")),
                       (PI+.1,("0b395c","53b2bd","b9ece0","fff8d9"))]:
        shadow,body,flash,white=hues
        def spine(t,w=0):
            q=.52-.05*math.cos(t*6)-.087*t
            return polar(angle+2*t,q+w)
        def flank(t):
            return .160*max(0,math.sin(PI*t**.66))**1.17+.018*min(1,t*20)
        def ribbon(start,end,c,f1,f2):
            v=np.linspace(start,end,62)
            draw.polygon([spine(t,f1(t))for t in v]+[spine(t,f2(t))for t in v[::-1]],fill="#"+c)
        for s in (-1,1):
            ribbon(.28,.61,white,lambda u:s*(.04+.16*math.sin((u-.28)*PI/.58)),lambda u:s*(.09+.2*math.sin((u-.28)*PI/.55)))
            ribbon(.83,1.34,white,lambda u:s*(.25*(u-.83)+.021*math.sin(10*u)),lambda u:s*(.25*(u-.83)+.111*math.sin((u-.83)*PI/.51)))
            ribbon(.87,1.32,flash,lambda u:s*(.25*(u-.83)+.01),lambda u:s*(.25*(u-.83)+.085*math.sin((u-.87)*PI/.45)))
        ribbon(0,1,shadow,lambda t:flank(t)+.014,lambda t:-flank(t)-.014)
        ribbon(.01,1,body,flank,lambda t:-flank(t))
        ribbon(.036,.94,flash,lambda t:flank(t)*.89,lambda t:flank(t)*(.14+.34*math.sin(26*t)))
        ribbon(.07,.82,white,lambda t:flank(t)*.83,lambda t:flank(t)*(.61+.16*math.sin(28*t)))
        for u in (.36,.54,.67,.74):
            ribbon(u,u+.09,white,lambda t:flank(t)*.41,lambda t:flank(t)*(.41-.91*math.sin((t-u)*PI/.09)))
        for s in (-1,1):
            cx,cy=spine(.135,s*.081)
            draw.ellipse((cx-9,cy-9,cx+9,cy+9),fill="#ffe59d")
            draw.ellipse((cx-5,cy-5,cx+5,cy+5),fill="#07172c")
            line([spine(-.16*t,s*(.013+.094*t)) for t in np.linspace(0,1,24)],"ffda87",4)
            for k in range(4):
                offset=.18+.028*k
                line([spine(t,s*(offset+.029*math.sin(t*9+k*.9)))for t in np.linspace(.19+.04*k,.77+.07*k,38)],"82dbbf",2)
    for k in range(8):
        a=k*PI/4
        draw.polygon([polar(a+u,q)for u,q in [(0,.23),(-.2,.118),(0,.048),(.2,.118)]],fill="#edb266")
        draw.polygon([polar(a+u,q)for u,q in [(0,.184),(-.108,.11),(0,.06),(.108,.11)]],fill="#faf8cd")
    return img.resize((512,512),Image.Resampling.LANCZOS).convert("RGBA")

def weave(d,out):
    folder=Path(out)/"rain/textures"
    folder.mkdir(exist_ok=True,parents=True)
    cloth(d,folder)
    leggings(folder)
    write_and_verify_blp(folder/"TwinCarp.blp",parasol(),fmt="jpeg",quality=95,has_alpha=False)


def leggings(folder):
    # Dedicated cylindrical cuff/boot swatch. Its seams stay on the inside of
    # the calves and the colour break follows the animated knee.
    u,z=np.meshgrid(np.linspace(-1,1,128),np.linspace(0,103,256))
    bands=z-3.3*np.cos(u*1.96)
    material=ramp(z,[(0,"261634"),(12,"113247"),(26,"17586a"),(34,"112443"),
                     (39,"23425e"),(43,"38566e"),(46,"f4ede0"),(56,"baaec3"),
                     (59,"f1dfd2"),(70,"fff1d9"),(79,"bda8ad"),(89,"422842"),(103,"101934")])
    material[bands<43]=rgb("12364c")
    for lo,hi,c in ((11,16,"252137"),(16,16.7,"fab977"),(19,20,"e1a046"),
                    (20,24,"0f2340"),(24,25.5,"db4e30"),(25.5,26,"efba57"),(36,39,"0a1c36"),
                    (39,40,"eb9a39"),(40,41.5,"ffef9a"),(41.5,43,"301630"),
                    (43,48,"ebe1d5"),(62,63,"d5cebb"),(71,73,"102642"),(73,74,"e3a052"),
                    (74,76,"b32332"),(76,77.2,"efc779"),(77.2,110,"1f3b47")):
        material[(bands>=lo)&(bands<hi)]=rgb(c)
    material*=((.84+.17*np.cos(u*2.85+.6))[:,:,None])
    write_and_verify_blp(folder/"Gaiter.blp",Image.fromarray(np.clip(material,0,255).astype("u1")).convert("RGBA"),fmt="jpeg",quality=94,has_alpha=False)
