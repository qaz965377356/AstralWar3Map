"""Synchronise only the H007 missile and native descriptions, retaining the registered ability IDs."""
from add_astral_maiden_obj import W3A_PATH, W3U_PATH, parse_w3u, encode_w3u, set_u_mod, w3a_lib
from build_spire_regalia import kits


def sync():
    version,units = parse_w3u(W3U_PATH.read_bytes())
    mods = next(u['mods'] for u in units[1] if u['cust']=='H007')
    set_u_mod(mods,'ua1m',r'ranger\models\KestrelFlight.mdx',vt=3)
    set_u_mod(mods,'ulpz',105.,vt=2)
    av,tables = w3a_lib.parse_w3a(W3A_PATH.read_bytes())
    abilities = {e['cust']:e['mods'] for e in tables[1]}
    tips = {row[3]:row[6]+f'|n|n|cff8fcaff法力 {row[8]}    冷却 {float(row[7]):g} 秒|r'
            for row in kits() if row[0]=='H007'}
    tips['A045'] = '每第 3 次普攻触发范围伤害、回复法力并齐射 3 支风矢。开启逐风步可强化后续普攻，贯穿和分裂不会重复计数。'
    for key,tip in tips.items():
        next(m for m in abilities[key] if m[0]=='aub1')[4] = tip
    W3U_PATH.write_bytes(encode_w3u(version,units))
    W3A_PATH.write_bytes(w3a_lib.encode_w3a(av,tables))


if __name__=='__main__':
    sync()
