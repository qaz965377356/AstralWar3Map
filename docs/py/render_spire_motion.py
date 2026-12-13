"""Inspect actual skinning at contact, recoil and recovery, using the combat camera."""
from concurrent.futures import ProcessPoolExecutor
from build_spire_regalia import RES, ROOT, studio
from PIL import Image, ImageDraw
OUT=ROOT/"docs/art/combat_update"
N=170

def render(stem):
    parsed=studio.parse_mdx_file(next(RES.glob("*/models/"+stem+".mdx")),RES)
    cache=studio.BlpCache(RES)
    def frame(clip,time):
        s=studio._pick_seq(parsed,(clip,))
        a,b=s["start"],s["end"]
        return studio.render_model_frame(parsed,cache,a+time,seq_range=(a,b),width=N,height=N)
    return [frame(clip,t) for clip in ("attack","spell") for t in range(0,960,60)]

if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True)
    heroes="RiftMarshal SunBastion EmberHeir WyrmAscendant WindKestrel SwordImmortal AstralMaiden DeepSeekWhale Jinhsi".split()
    with ProcessPoolExecutor(4) as pool:
        rows=list(pool.map(render,heroes))
    for i,name in enumerate(("attack","spell")):
        sheet=Image.new("RGB",(N*5,N*9+24),(13,18,29))
        d=ImageDraw.Draw(sheet)
        for x,t in enumerate((0,120,300,420,720)):
            d.text((x*N+6,6),f"{name.upper()}    {t} ms",fill="#fcd890")
        for y,row in enumerate(rows):
            for x in range(5):
                sheet.paste(row[16*i+[0,2,5,7,12][x]],(N*x,24+N*y))
            d.text((5,24+N*y+N-16),heroes[y],fill="#ffedcd")
        sheet.save(OUT/(name+".png"))
    animation=[]
    for i in range(32):
        slide=Image.new("RGB",(N*3,N*3+26),(13,18,29))
        d=ImageDraw.Draw(slide)
        d.text((9,6),"ASTRAL SPIRE      /      "+("ATTACK" if i<16 else "SPELL"),fill="#ffd684")
        for j,row in enumerate(rows):
            x,y=(j%3)*N,(j//3)*N+26
            slide.paste(row[i],(x,y))
            d.text((x+4,y+N-15),heroes[j],fill="#ffe9c8")
        animation.append(slide)
    animation[0].save(OUT/"motion.gif",save_all=True,append_images=animation[1:],loop=0,duration=80)

