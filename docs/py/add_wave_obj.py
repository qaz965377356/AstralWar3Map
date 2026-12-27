"""Idempotent native objects for H013–H020, the two gatekeepers and the web scout."""
import subprocess

from add_jinhsi_obj import alib, ulib, W3A_PATH, W3U_PATH, ROOT
from add_shunguang_obj import clone
from build_spire_regalia import kits

HEROES = {
    "H013": ("H008", "Nocturne", .88, "Warden", "A079"),
    "H014": ("H009", "Lamplighter", 1.38, "Sorceress", "A084"),
    "H018": ("H008", None, .74, "Warden", "A104"),
    "H019": ("H008", "Serea", .72, "Sorceress", "A109"),
    "H020": ("H008", "Tinglan", .89, "Warden", "A114"),
    "H017": ("H008", "Tenko", .73, "Warden", "A099"),
    "H016": ("H008", "Kotori", .82, "Sorceress", "A094"),
    "H015": ("H008", "Sesshomaru", 1.12, "HeroBladeMaster", "A089"),
}
ENEMIES = {
    "U0SW": ("Ucrl", "SilkQueen", "冰丝蛛后·织夜", "BTNHeroCryptLord"),
    "U0FR": ("Ulic", "Hoarfrost", "寒霜巫妖·凛烬", "BTNHeroLich"),
    "nWeb": ("nspb", "Webling", "暗影魔蛛", "BTNSpider"),
}


def properties():
    script = """
local c = dofile("scripts/config/spire_balance_cfg.lua")
for _, id in ipairs({"H013","H014","H015","H016","H017","H018","H019","H020"}) do
    local h = c.heroes[id]
    local b, p = h.base, h.perLevel
    print(id,h.name,h.primary:upper(),b.hp,b.mp,b.str,b.agi,b.int,b.spd,b.armor,b.atkInterval,
          p.str,p.agi,p.int,h.evoPassive.name,h.evoPassive.card.trigger,h.model or "-")
end
"""
    res = subprocess.run(["lua", "-"], cwd=ROOT, input=script, encoding="utf8", capture_output=True, check=True)
    return [line.split("\t") for line in res.stdout.splitlines()]


def unit_values(mods, vt, **fields):
    for key, val in fields.items():
        ulib.set_u_mod(mods, key, val, vt=vt)


def build(only=None):
    uv, units = ulib.parse_w3u(W3U_PATH.read_bytes())
    av, abilities = alib.parse_w3a(W3A_PATH.read_bytes())
    spells = kits()
    # Keep the legacy two kits' mechanics intact and refresh only the command-card text.
    by_id = {r["cust"]: r["mods"] for r in abilities[1]}
    for hero, _, slot, aid, _, name, text, cooldown, cost, *_ in spells:
        if only or hero != "H012":
            continue
        for key, value in dict(anam=name, atp1=f"{name} [|cffffd880{slot.upper()}|r]",
                               aub1=text + f"|n|n|cff8fcaff法力 {cost}    冷却 {float(cooldown):g} 秒|r").items():
            alib.set_mod(by_id[aid], key, value, vt=3, lvl=int(key != "anam"), col=0)
    if not only:
        alib.set_mod(by_id["A074"], "aub1", "Q、W 命中积攒剑势。满势接 Q 或常态 R 进入明心境。境内 E 贯穿，R 收招。", vt=3, lvl=1, col=0)
    for hid, title, primary, hp, mp, strength, agi, intel, speed, armor, cd, ps, pa, pi, passive, tip, override in properties():
        if only and only != hid:
            continue
        base, model, scale, voice, innate = HEROES[hid]
        if override != "-":
            model = override
        rows = [r for r in spells if r[0] == hid]
        assert "".join(r[2] for r in rows) == "qwer"
        ids = [r[3] for r in rows] + [innate]
        assert ids == [f"A{n:03d}" for n in range(int(innate[1:])-4, int(innate[1:])+1)]
        mods = clone(units[1], base, hid)
        family = "rain" if hid == "H020" else "wave"
        unit_values(mods, 3, unam=title, upro=title.split("·")[-1], upra=primary,
                    uico=rows[0][1], ussi=rows[0][1], umdl=rf"{family}\models\{model}.mdx",
                    uabi="AInv," + ",".join(ids), uhab="", usnd=voice)
        unit_values(mods, 0, uhpm=int(hp), umpi=int(mp), umpm=int(mp), ustr=int(strength),
                    uagi=int(agi), uint=int(intel), umvs=int(speed), udef=int(armor))
        unit_values(mods, 1, usca=scale, ucpt=.22, ucbs=.26)
        unit_values(mods, 2, ua1c=float(cd), ustp=float(ps), uagp=float(pa), uinp=float(pi))
        if hid == "H020":
            # The shutter is nearly instant. Only the basic strike has the
            # longer contact point and the cast timers own the detached wave.
            unit_values(mods, 1, ucpt=.035, ucbs=.10, udp1=.235, ubs1=.23)
            unit_values(mods, 0, ua1r=155)
        if hid == "H018":
            # The challenge unit shares the skin but has no hero command card.
            enemy = clone(units[1], hid, "U0RM")
            unit_values(enemy, 3, uabi="", uhab="")
        for i, (_, _, slot, aid, art, name, text, cooldown, cost, reach, _, radius, anim) in enumerate(rows):
            channel = clone(abilities[1], "A068", aid)
            targeted = float(reach) > 0
            order = (["shockwave", "blink", "blizzard", "rainoffire"] if targeted else
                     ["roar", "thunderclap", "divineshield", "fanofknives"])[i]
            # Keep the axe swing / landing / last round visible through contact.
            # R is a detached emplacement. Its animation is reasserted by the Lua timeline.
            follow = {"q": .36, "w": .90, "e": .76}.get(slot, .20) if hid == "H016" else .20
            if hid == "H020":
                order = ("shockwave","thunderclap","blink","rainoffire")[i]
                follow = (.12,.07,.06,.17)[i]
            fields = dict(aani=anim.replace(" ", ","), aart=art, anam=name, ahky=slot.upper(), abpx=i,
                          atp1=f"{name} [|cffffd880{slot.upper()}|r]",
                          aub1=text + f"|n|n|cff8fcaff法力 {cost}    冷却 {float(cooldown):g} 秒|r",
                          acdn=float(cooldown), amcs=int(cost), aran=float(reach), aare=float(radius),
                          Ncl6=order, aord=order, Ncl1=follow, Ncl2=2 if targeted else 0,
                          # 本地预瞄替代 Channel 的圆形光标，保留可见和独立施法标记。
                          Ncl3=17 if targeted else 1)
            for mod in channel:
                if mod[0] in fields:
                    mod[4] = fields.pop(mod[0])
            assert not fields, fields
        mods = clone(abilities[1], "A069", innate)
        for key, val in dict(anam=passive, atp1=passive+"（被动）", aub1=tip,
                             aart=rf"common\icons\PASBTN{hid}.blp").items():
            alib.set_mod(mods, key, val, vt=3, lvl=int(key in ("atp1", "aub1")), col=0)
    for uid, (original, model, name, icon) in ENEMIES.items():
        if only:
            continue
        row = next((r for r in units[1] if r["cust"] == uid), None)
        if row is None:
            row = dict(orig=original, cust=uid, mods=[])
            units[1].append(row)
        assert row["orig"] == original
        unit_values(row["mods"], 3, unam=name, umdl=rf"wave\units\{model}.mdx",
                    uico=rf"ReplaceableTextures\CommandButtons\{icon}.blp", uabi="", uhab="")
        if uid.startswith("U"):
            unit_values(row["mods"], 3, upro=name.split("·")[-1])
            unit_values(row["mods"], 1, usca=.79 if uid == "U0SW" else .74)
        else:
            unit_values(row["mods"], 1, usca=.42)
    raw_u, raw_a = ulib.encode_w3u(uv, units), alib.encode_w3a(av, abilities)
    ulib.parse_w3u(raw_u)
    alib.parse_w3a(raw_a)
    W3U_PATH.write_bytes(raw_u)
    W3A_PATH.write_bytes(raw_a)
    print(only or "H013-H020 A075-A114 U0SW U0FR nWeb", "OK")


if __name__ == "__main__":
    import sys
    build("H018" if "--remi" in sys.argv else "H017" if "--tenko" in sys.argv else "H016" if "--kotori" in sys.argv else None)
