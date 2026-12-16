"""Import the supplied Crimson-WE-V2.zip into the optional U0RM encounter."""
import argparse
import io
import json
from pathlib import Path
import shutil
import subprocess
import wave
from zipfile import ZipFile

from PIL import Image
from war3_art_lib import encode_blp1_paletted, quantize_rgb_keep_alpha, decode_blp1_to_rgba
from check_resource_imports import parse_mdx_textures
from build_map import RES_DIR, sync_imp_ini
import remi_impact
from remi_vfx import dial

# Original milliseconds -> combat milliseconds. Leave the contact and decay
# at natural speed wherever possible. Use the same edit for model and sound.
CLIPS = {
    "Eclipse": [(0, 0), (590, 350), (5820, 1400), (8340, 2580), (10190, 3880), (11300, 4990)],
    "Thorns": None,
    "Nightfall": [(0, 0), (2250, 1420), (2780, 1950), (7220, 6390)],
    "Crescent": None,
    "Rupture": None,
    "Judgment": [(0, 0), (2060, 1950), (5988, 4050), (7460, 5522)],
    "Vortex": None,
    "Crater": None,
    "Shift": None,
    "Comet": [(0, 0), (3420, 1400), (5720, 3700)],
}
PARTS = {"Nightfall": ("", "Charge", "Impact")}
BASE = "Crimson-WE-V2/Imports/Crimson/"


def sound(data, points):
    if not points:
        return data
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with wave.open(io.BytesIO(data)) as src:
        rate = src.getframerate()
        assert (src.getnchannels(), src.getsampwidth()) == (1, 2)
        pcm = src.readframes(src.getnframes())
    result = bytearray()
    for (a, x), (b, y) in zip(points, points[1:]):
        length = round(rate*y/1000) - len(result)//2
        segment = pcm[2*round(rate*a/1000):2*round(rate*b/1000)]
        ratio = (b-a)/(y-x)
        if ratio != 1:
            filters = []
            while ratio > 2:
                filters.append("atempo=2")
                ratio /= 2
            tempo = ",".join(filters + [f"atempo={ratio}"])
            segment = subprocess.run([ffmpeg, "-loglevel", "error", "-f", "s16le", "-ar", str(rate),
                                      "-ac", "1", "-i", "-", "-af", tempo, "-f", "s16le", "-"],
                                     input=segment, stdout=subprocess.PIPE, check=True).stdout
        result.extend(segment[:2*length].ljust(2*length, b"\0"))
    # Short fades suppress clicks at cuts, longer release on the trimmed tail.
    samples = memoryview(result).cast("h")
    for pos, width in [(x, 6) for _, x in points[:-1]] + [(points[-1][1], 110)]:
        center, span = round(pos*rate/1000), round(width*rate/1000)
        for i in range(max(0, center-span), min(len(samples), center+span)):
            samples[i] = round(samples[i]*abs(i-center)/span)
    dst = io.BytesIO()
    with wave.open(dst, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(result)
    return dst.getvalue()


def build(src):
    outputs = {}
    for name, cuts in CLIPS.items():
        textures = set()
        for part in PARTS.get(name, ("",)):
            model = subprocess.run(["node", str(Path(__file__).with_suffix(".cjs")),
                                    json.dumps([name, cuts, part])], input=src.read(BASE+"FX/"+name+".mdx"),
                                   check=True, stdout=subprocess.PIPE).stdout
            outputs["Crimson/FX/"+name+part+".mdx"] = model
            textures.update(parse_mdx_textures(model))
        outputs["Crimson/Audio/"+name+".wav"] = sound(src.read(BASE+"Audio/"+name+".wav"), cuts)
        for texture in sorted(textures):
            rel = texture.replace("\\", "/")
            if rel in outputs:
                continue
            image = Image.open(io.BytesIO(src.read(BASE+"TEX/"+Path(rel).stem+".tga"))).convert("RGBA")
            image.thumbnail((512, 512), Image.Resampling.LANCZOS)
            blob = encode_blp1_paletted(quantize_rgb_keep_alpha(image, zero_transparent_rgb=False))
            assert decode_blp1_to_rgba(blob).getchannel("A").tobytes() == image.getchannel("A").tobytes()
            outputs[rel] = blob
    for rel, blob in outputs.items():
        target = RES_DIR/rel
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(blob)
    remi_impact.build()
    dial(hostile=True)
    print("Crimson", len(CLIPS), "spells,", len(outputs), "files,", sync_imp_ini(), "total imports")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    with ZipFile(parser.parse_args().zip) as source:
        build(source)
