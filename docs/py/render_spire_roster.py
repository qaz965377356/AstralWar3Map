"""Render a player's combo reference from live Lua, unit object data, MDX and BLP."""
import subprocess
from PIL import Image, ImageDraw
from build_spire_regalia import ROOT, RES, COLORS, studio, parse_w3u, W3U_PATH

def main():
    lua = r'''
local cfg = dofile("scripts/config/spire_balance_cfg.lua")
for _,id in ipairs(cfg.heroOrder) do
    local h=cfg.heroes[id]
    local c=h.combo
    print(id,h.name,c.name,c.opener:upper(),c.finisher:upper(),c.tip,
          h.skills.q.icon,h.skills.w.icon,h.skills.e.icon,h.skills.r.icon)
end'''
    rows = subprocess.run(["lua", "-"], cwd=ROOT, input=lua, encoding="utf8",
                          capture_output=True, check=True).stdout.splitlines()
    units = {e["cust"]: {m[0]: m[2] for m in e["mods"]} for e in parse_w3u(W3U_PATH.read_bytes())[1][1]}
    cache = studio.BlpCache(RES)
    sheet = Image.new("RGB", (1360,1080), "#0e131c")
    draw = ImageDraw.Draw(sheet)
    def label(x,y,text,size,color):
        draw.text((x,y),text,font=studio._load_font(size),fill=color)
    label(24,18,"碎渊高塔   /   英雄连招",34,"#ffe3ab")
    label(510,32,"4 秒内用两招命中同一目标，触发一次连招。图标依次为 Q、W、E、R。",21,"#b9cada")
    for i,line in enumerate(rows):
        hero,name,skill,a,b,tip,*icons=line.split("\t")
        x,y=24+668*(i%2),92+244*(i//2)
        color="#"+COLORS[hero]
        draw.rectangle((x,y,x+645,y+226),fill="#171f2c")
        model=studio.parse_mdx_file(RES/units[hero]["umdl"],RES)
        seq=studio._pick_seq(model,("stand",))
        s,e=seq["start"],seq["end"]
        frame=studio.render_model_frame(model,cache,s+(e-s)*.25,seq_range=(s,e),width=212,height=226,
                                        ground="slate",camera_preset="front")
        sheet.paste(frame,(x,y))
        draw.line((x+212,y,x+212,y+225),fill=color,width=2)
        label(x+236,y+12,name,25,"#f7efe2")
        for j,icon in enumerate(icons):
            image,_,_,real,valid=cache.resolve(icon)
            assert real and valid,icon
            sheet.paste(image,(x+238+76*j,y+60))
        label(x+236,y+137,f"{a} → {b}    {skill}",22,color)
        label(x+236,y+175,tip,17,"#cbd7e4")
    sheet.save(ROOT/"docs/art/hero_update/roster.png")

if __name__ == "__main__":
    main()

