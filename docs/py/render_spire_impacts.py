"""Animate the first second of eight live Lua skill recordings with a wider camera."""
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw
from render_spire_motion import RES, OUT, studio
from skill_replay import SkillReplayClient

CELL=244
CLIPS=[
    ("H001","q",370,140,1140),("H004","w",0,0,1000),
    ("H005","r",390,100,1270),("H007","q",390,160,1190),
    ("H008","q",380,150,1050),("H009","q",330,140,1000),
    ("H010","w",420,180,1170),("H011","e",360,140,1090),
]

def render(desc):
    hero,key,x,y,span=desc
    client=SkillReplayClient(RES)
    try:
        rec=client.record_skill(hero,key,target_x=480,target_y=220,terrain_mode="slope",dummy_mode="pack")
        assert rec["castOk"] and not rec["audit"]["issues"],rec["audit"]
        board=studio.render_skill_storyboard(rec,RES,studio.BlpCache(RES),cell=CELL,
            frame_indices=list(range(22)),framing=(x,y,span))
        return key.upper()+"  "+rec["skillName"],board
    finally:
        client.close()

if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(4) as pool:
        sheets=list(pool.map(render,CLIPS))
    frames=[]
    for i in range(22):
        page=Image.new("RGB",(4*(CELL+4),2*(CELL+34)),(13,18,29))
        d=ImageDraw.Draw(page)
        for j,(title,sheet) in enumerate(sheets):
            x,y=(j%4)*(CELL+4),(j//4)*(CELL+34)
            left=8+i*(CELL+8)
            page.paste(sheet.crop((left,54,left+CELL,54+CELL)),(x,y+28))
            d.text((x+8,y+2),title,font=studio._load_font(15),fill="#ffdf9c")
        frames.append(page)
    frames[5].save(OUT/"skills.png")
    frames[0].save(OUT/"skills.gif",save_all=True,append_images=frames[1:],loop=0,duration=90)

