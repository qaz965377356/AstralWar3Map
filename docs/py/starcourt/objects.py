"""Update the two destructible enemies, two original boss appearances and the three changed R descriptions."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from add_astral_maiden_obj import (ROOT, W3A_PATH, W3U_PATH, set_u_mod, w3a_lib, parse_w3u, encode_w3u)
from build_spire_regalia import kits

UNIT = 'nFSe'
PRISON = r'wave\units\RimePrison.mdx'


def target(units, code, model, title, tip):
    assert (ROOT / 'map/resource' / model.replace('\\', '/')).is_file()
    found = [u for u in units[1] if u['cust'] == code]
    assert len(found) <= 1
    if not found:
        found.append(dict(orig='uske', cust=code, mods=[]))
        units[1].append(found[0])
    u = found[0]
    assert u['orig'] == 'uske'
    assert all(m[2] == model for m in u['mods'] if m[0] == 'umdl')
    for vt, fields in [
        (3, dict(unam=title, umdl=model, uabi='', uhab='', usnd='',
                 uico=r'common\icons\BTNH010W.blp' if code==UNIT else r'common\icons\BTNH009W.blp', utip=title, utub=tip)),
        (0, dict(uaen=0, umvs=0, ufoo=0, ufle=0, udea=0)),
        (1, dict(usca=1., ussc=1.35)),
        (2, dict(ucol=14., udtm=.78)),
    ]:
        for field, value in fields.items():
            set_u_mod(u['mods'], field, value, vt=vt)
            next(m for m in u['mods'] if m[0] == field)[1] = vt


def build():
    old_u, old_a = W3U_PATH.read_bytes(), W3A_PATH.read_bytes()
    uv, units = parse_w3u(old_u)
    av, abilities = w3a_lib.parse_w3a(old_a)
    assert encode_w3u(uv, units) == old_u
    assert w3a_lib.encode_w3a(av, abilities) == old_a
    target(units, UNIT, PRISON, '寒晶囚笼', '击碎后解冻并治疗受困者，返还全队部分技能冷却。')
    target(units, 'nRes', r'wave\units\Dissonance.mdx', '共振核心', '击破两枚核心，解除主宰的减伤并令其短暂眩晕。')
    # Default table retains the engines' original attack data, ability list,
    # targeting and identities. Only the two display fields are overridden.
    for code, model, scale in (('Nplh', 'CinderMarshal', .95), ('Udre', 'MeridianRegent', .87)):
        assert (ROOT/'map/resource/wave/units'/(model+'.mdx')).is_file()
        entry = next((v for v in units[0] if v['orig'] == code), None)
        if entry is None:
            entry = dict(orig=code, cust='\0'*4, mods=[])
            units[0].append(entry)
        set_u_mod(entry['mods'], 'umdl', rf'wave\units\{model}.mdx', vt=3)
        set_u_mod(entry['mods'], 'usca', scale, vt=1)
    cards = {row[3]: row for row in kits()}
    by_id = {a['cust']: a['mods'] for a in abilities[1]}
    for cid, base in [('A032','A032'), ('A038','A032'), ('A058','A058')]:
        _, _, _, _, _, _, text, cd, mana, *_ = cards[base]
        tip = next(m for m in by_id[cid] if m[0] == 'aub1')
        assert tip[1] == 3
        tip[4] = text + f'|n|n|cff8fcaff法力 {mana}    冷却 {float(cd):g} 秒|r'
    raw_u, raw_a = encode_w3u(uv, units), w3a_lib.encode_w3a(av, abilities)
    assert encode_w3u(*parse_w3u(raw_u)) == raw_u
    assert w3a_lib.encode_w3a(*w3a_lib.parse_w3a(raw_a)) == raw_a
    for file, old, new in ((W3U_PATH, old_u, raw_u), (W3A_PATH, old_a, raw_a)):
        if old != new:
            file.write_bytes(new)
        print(file.name, len(old), '->', len(new))


if __name__ == '__main__':
    build()
