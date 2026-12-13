"""Regenerate the map's swords while preserving the existing assembly/animation passes."""
from pathlib import Path
import subprocess
import sys
import tempfile

import build_sword_immortal_vfx as immortal
import build_jinhsi_hero as jinhsi
import mdx800_codec as codec
import sword_wave

HERE = Path(__file__).resolve().parent


def main():
    subprocess.run([sys.executable,str(HERE/"build_shunguang.py")],check=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for _,spec,_ in immortal.build_sword_immortal_vfx_specs()+jinhsi.build_jinhsi_vfx_specs():
            name=spec["name"]
            if name == sword_wave.GIANT:
                sword_wave.write(spec)
            elif name.startswith("SwordImmortal") or name in ("JinhsiJuSpiritUlt","JinhsiSwordRain",
                                                            "JinhsiSwordBolt","JinhsiCrescentSlash"):
                (folder/(name+".mdx")).write_bytes(codec.compile_model(spec)[1])
        # The attached blade uses the current bind pivot, independent of the VRM cache.
        sys.path.insert(0,str(HERE.parents[1]/"tools/vfx_studio"))
        from mdx_parser import parse_mdx_file
        root=HERE.parents[1]/"map/resource"
        hero=parse_mdx_file(root/"jinhsi/models/Jinhsi.mdx",root)
        bx,by,bz=next(b["pivot"] for b in hero["bones"] if b["name"]=="Broadblade")
        parts=jinhsi.build_jinhsi_accessories(dict(Chest=(bx+14,by+16,bz-10),Head=(0,0,0)))
        spec=dict(name="Jinhsi",bones=[dict(name="Root",pivot=(0,0,0))],
                  sequences=[("Stand",0,1000,False)],textures=["placeholder.blp"],
                  materials=[dict(tex_id=0,filter_mode="None")],
                  geosets=[dict(geo=parts[key],bone_id=0,material_id=0) for key in ("blade_core","blade_aura")])
        (folder/"Jinhsi.mdx").write_bytes(codec.compile_model(spec)[1])
        subprocess.run(["node",str(HERE/"legacy_blades.cjs"),tmp],check=True)
    subprocess.run(["node",str(HERE/"spire_regalia.cjs"),"--blades"],check=True)


if __name__=="__main__":
    main()
