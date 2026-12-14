"""Idempotent H012 native object data. Use the Lua kit as source for QWER."""
from copy import deepcopy

from add_jinhsi_obj import ulib, alib, W3U_PATH, W3A_PATH
from build_spire_regalia import kits


def clone(rows, template, cid):
    entry = deepcopy(next(r for r in rows if r["cust"] == template))
    entry["cust"] = cid
    for i, old in enumerate(rows):
        if old["cust"] == cid:
            rows[i] = entry
            break
    else:
        rows.append(entry)
    return entry["mods"]


def build():
    rows = [row for row in kits() if row[0] == "H012"]
    assert [r[3] for r in rows] == ["A070","A071","A072","A073"]
    uv, units = ulib.parse_w3u(W3U_PATH.read_bytes())
    av, abilities = alib.parse_w3a(W3A_PATH.read_bytes())
    mods = clone(units[1], "H008", "H012")
    for vt, fields in [
        (3,dict(unam="青溟剑主·叶瞬光",upro="叶瞬光",uico=rows[0][1],ussi=rows[0][1],
                umdl=r"shunguang\models\YeShunguang.mdx",uabi="AInv,A070,A071,A072,A073,A074",usnd="Warden")),
        (0,dict(uhpm=550,umpi=320,umpm=320,ustr=15,uagi=23,uint=19,umvs=320)),
        (2,dict(ua1c=1.4,ustp=2.1,uagp=4.6,uinp=3.6))]:
        for key,val in fields.items():
            ulib.set_u_mod(mods,key,val,vt=vt)
    for i,(_,_,slot,aid,art,name,tip,cd,mp,reach,_,radius,anim) in enumerate(rows):
        mods = clone(abilities[1], "A068", aid)
        order = ["shockwave","blink","blizzard","rainoffire"][i]
        values = dict(aani=anim.replace(" ",","),aart=art,anam=name,ahky=slot.upper(),abpx=i,
                      atp1=f"{name} [|cffffd880{slot.upper()}|r]",
                      aub1=tip+f"|n|n|cff8fcaff法力 {mp}    冷却 {float(cd):g} 秒|r",
                      acdn=float(cd),amcs=int(mp),aran=float(reach),aare=float(radius),
                      Ncl2=2,Ncl3=17,Ncl6=order,aord=order,Ncl1=.14 if slot=="r" else .20)
        for mod in mods:
            if mod[0] in values:
                mod[4] = values.pop(mod[0])
        assert not values, values
    mods = clone(abilities[1], "A069", "A074")
    for field,val in dict(anam="青溟剑势",atp1="青溟剑势（被动）",aart=r"shunguang\icons\PASBTNH012.blp",
                          aub1="Q 和 W 命中积攒剑势。6 点进入明心境，强化 Q。E 消耗剑势，R 直接充满。").items():
        alib.set_mod(mods,field,val,vt=3,lvl=int(field in ("atp1","aub1")),col=0)
    for path,raw,parse in [(W3U_PATH,ulib.encode_w3u(uv,units),ulib.parse_w3u),
                           (W3A_PATH,alib.encode_w3a(av,abilities),alib.parse_w3a)]:
        parse(raw)
        path.write_bytes(raw)
    print("H012 A070-A074 OK")


if __name__ == "__main__":
    build()
