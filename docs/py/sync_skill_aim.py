"""Keep native ANcl targeting in sync with the local preview profiles."""
from check_gameplay import resolve_lua_tools
import argparse
import subprocess

from add_jinhsi_obj import ROOT, W3A_PATH, alib


def profiles():
    query = """
local b=dofile("scripts/config/spire_balance_cfg.lua")
for _,id in ipairs(b.skillHeroOrder) do
    local skills=b.heroes[id].skills
    for _,slot in ipairs({"q","w","e","r","d"}) do
        local skill=skills[slot]
        if skill then
            local function emit(aid, dragon)
                local shape = b.aimShape(skill,dragon)
                local reach = dragon and skill.dragonRange or skill.castRange
                assert(shape or reach == 0 or skill.aim == "unit", aid)
                if shape then
                    print(id,aid,shape,reach)
                end
            end
            emit(skill.id,false)
            if skill.dragonId then emit(skill.dragonId,true) end
        end
    end
end
"""
    result = subprocess.run([resolve_lua_tools()[0], "-"], input=query, cwd=ROOT, check=True,
                            encoding="utf-8", capture_output=True)
    return [line.split() for line in result.stdout.splitlines()]


def sync(check=False):
    version, tables = alib.parse_w3a(W3A_PATH.read_bytes())
    abilities = {e["cust"]: e for e in tables[1]}
    rows = profiles()
    assert len({r[1] for r in rows}) == len(rows), "duplicate point-target ability"
    for hero, aid, shape, reach in rows:
        assert shape in {"area", "leap", "dash", "wing", "breath", "lane", "pierce", "field", "fang"}, (aid, shape)
        entry = abilities[aid]
        fields = {m[0]: m for m in entry["mods"]}
        assert entry["orig"] == "ANcl" and fields["Ncl2"][4] == 2, aid
        assert fields["aran"][4] == float(reach), aid
        # Clear only "targeting image". Do not change aare, orders, timers or visibility.
        fields["Ncl3"][4] &= ~2
    data = alib.encode_w3a(version, tables)
    if check:
        assert W3A_PATH.read_bytes() == data, "run python docs/py/sync_skill_aim.py"
    else:
        W3A_PATH.write_bytes(data)
    print(f"AIM_OK heroes={len(set(r[0] for r in rows))} point_ids={len(rows)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    sync(parser.parse_args().check)
