"""Reproduce the two frozen founder review MPQs on macOS.

Uses Git snapshots, not working tree edits. Never used by build_map.py.
Requires StormLib 9.30, a full Git checkout and a new output path.
"""
import argparse
import ctypes as c
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile

from add_astral_maiden_obj import encode_w3u, parse_w3u, w3a_lib

BASE = "ddc64661ccddf2609018c8c7bbe1fdb82afc55aa"
BEFORE = "1f551e1a9b7929c48f97f5055325f201b238f6ba"
AFTER = "f5a7971ca0e4dc33822a7ff794bbcc871615ce2d"
BASE_SHA = "890fa8fc420bfab0cf439548ac926a4e9394e181f729eec294e219838aa117f2"
ROOT = Path(__file__).resolve().parents[2]
MPQ_READ_ONLY, MPQ_COMPRESS, ZLIB = 0x100, 0x200, 2


class CreateInfo(c.Structure):
    """StormLib 9.30 SFILE_CREATE_MPQ."""
    _fields_ = [
        ("size", c.c_uint32), ("version", c.c_uint32), ("user", c.c_void_p),
        ("user_size", c.c_uint32), ("stream", c.c_uint32), ("listfile", c.c_uint32),
        ("attributes", c.c_uint32), ("signature", c.c_uint32), ("flags", c.c_uint32),
        ("sector", c.c_uint32), ("chunk", c.c_uint32), ("capacity", c.c_uint32),
    ]


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def read_archive(lib, path):
    archive = c.c_void_p()
    require(lib.SFileOpenArchive(os.fsencode(path), 0, MPQ_READ_ONLY, c.byref(archive)), path)

    def read(name):
        handle = c.c_void_p()
        require(lib.SFileOpenFileEx(archive, name.encode(), 0, c.byref(handle)), name)
        try:
            size = lib.SFileGetFileSize(handle, None)
            require(0 <= size < 64 * 1024 * 1024, name)
            data, count = c.create_string_buffer(size), c.c_uint32()
            require(lib.SFileReadFile(handle, data, size, c.byref(count), None)
                    and count.value == size, name)
            return data.raw
        finally:
            lib.SFileCloseFile(handle)

    try:
        names = read("(listfile)").decode().splitlines()
        require(len(set(n.lower() for n in names)) == len(names), "Duplicate entries")
        return {n: read(n) for n in names}
    finally:
        lib.SFileCloseArchive(archive)


def write_archive(lib, path, files):
    archive = c.c_void_p()
    # Match the base map's 64 KiB sectors and 1024 hash slots.
    info = CreateInfo(size=c.sizeof(CreateInfo), listfile=0xffffffff, sector=65536,
                      capacity=len(files))
    require(lib.SFileCreateArchive2(os.fsencode(path), c.byref(info), c.byref(archive)), path)
    try:
        for name, data in sorted(files.items()):
            handle = c.c_void_p()
            # MPQ v1, fixed timestamp, neutral locale, standard zlib sectors.
            require(lib.SFileCreateFile(archive, name.encode(), c.c_uint64(0), len(data),
                                        0, MPQ_COMPRESS, c.byref(handle)), name)
            try:
                require(lib.SFileWriteFile(handle, data, len(data), ZLIB), name)
            finally:
                require(lib.SFileFinishFile(handle), name)
    finally:
        require(lib.SFileCloseArchive(archive), path)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def update_objects(files, current, name, parse, encode, fields):
    # Preserve w3x2lni's default-field elimination. Prove these are the ONLY
    # source edits since the base by reconstructing today's input from Git.
    old = git("show", BASE + ":map/map/" + name)
    source = {row["cust"]: row["mods"] for row in parse(current)[1][1]}

    def apply(raw):
        version, tables = parse(raw)
        require(encode(version, tables) == raw, name)
        dest = {row["cust"]: row["mods"] for row in tables[1]}
        for key, field in fields:
            mod, = [m for m in source[key] if m[0] == field]
            matches = [i for i, m in enumerate(dest[key]) if m[0] == field]
            if matches:
                index, = matches
                dest[key][index][-2] = mod[-2]
            else:
                dest[key].append(mod)
        return encode(version, tables)

    require(apply(old) == current, "Unexpected object edits in " + name)
    files[name] = apply(files[name])


def inputs(files, revision):
    changes = git("diff", "--name-only", BASE, revision, "--", "map/map", "map/table/w3i.ini",
                  "map/.w3x", "map/w3x2lni").decode().splitlines()
    require(changes == ["map/map/war3map.w3a", "map/map/war3map.w3u"], changes)
    with tarfile.open(fileobj=io.BytesIO(git("archive", revision, "map", "scripts"))) as tar:
        src = {item.name: tar.extractfile(item).read() for item in tar if item.isfile()}
    update_objects(files, src["map/map/war3map.w3a"], "war3map.w3a",
                   w3a_lib.parse_w3a, w3a_lib.encode_w3a,
                   [(key, "aub1") for key in ("A043", "A044", "A045")])
    update_objects(files, src["map/map/war3map.w3u"], "war3map.w3u", parse_w3u, encode_w3u,
                   [("H007", "ua1m"), ("H007", "ulpz")])
    # Rebuild the entire imported set, including main.lua and all script mirrors.
    imp = files.pop("war3map.imp")
    entries = imp[8:-1].split(b"\0")
    require(struct.unpack("<II", imp[:8]) == (1, len(entries)), "Invalid baseline imp")
    for entry in entries:
        require(entry[0] == 13, entry)
        del files[entry[1:].decode()]
    require(len(files) == 19, "Unexpected baseline layout")
    imports = {}
    names = [json.loads(line.strip().rstrip(",")) for line in
             src["map/table/imp.ini"].decode().splitlines()[1:-1]]
    resources = {n.removeprefix("map/resource/").replace("/", "\\"): data
                 for n, data in src.items() if n.startswith("map/resource/")}
    files["war3mapMap.blp"] = resources.pop("war3mapMap.blp")
    require(set(names) == resources.keys(), "Incomplete imp.ini")
    for rel in names:
        target = rel if rel.lower().endswith((".mdx", ".blp")) else "resource\\" + rel
        imports[target] = resources[rel]
    count = 752 if revision == BEFORE else 800
    require(len(imports) == len(names) == count, "Unexpected resource count")
    for rel, data in src.items():
        if rel.startswith("scripts/") and rel.endswith(".lua"):
            require(data == src["map/" + rel], rel)
            imports[rel.replace("/", "\\")] = data
    imports["main.lua"] = src["map/map/main.lua"]
    require(imports["main.lua"] == imports["scripts\\main.lua"], "Stale main.lua")
    require(len(imports) == count + 73 and not files.keys() & imports.keys(), "Invalid imports")
    files["war3map.imp"] = struct.pack("<II", 1, len(imports)) + b"".join(
        b"\x0d" + name.encode() + b"\0" for name in sorted(imports))
    files.update(imports)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stormlib", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--before", action="store_true", help="Build 1f551e1 instead of f5a7971")
    args = parser.parse_args()
    lib = c.CDLL(str(args.stormlib.resolve()))
    for op in ("OpenArchive", "CloseArchive", "OpenFileEx", "ReadFile", "CloseFile",
               "CreateArchive2", "CreateFile", "WriteFile", "FinishFile"):
        getattr(lib, "SFile" + op).restype = c.c_bool
    base = git("show", BASE + ":AstralSpire.w3x")
    require(hashlib.sha256(base).hexdigest() == BASE_SHA, "Unexpected base")
    with tempfile.TemporaryDirectory() as folder:
        seed, mpq, candidate = [Path(folder) / n for n in ("base.w3x", "map.mpq", "new.w3x")]
        seed.write_bytes(base)
        files = read_archive(lib, seed)
        inputs(files, BEFORE if args.before else AFTER)
        write_archive(lib, mpq, files)
        result = base[:512] + mpq.read_bytes()
        require(result[:4] == b"HM3W" and result[512:516] == b"MPQ\x1a", "Bad header")
        candidate.write_bytes(result)
        require(read_archive(lib, candidate) == files, "MPQ round trip failed")
        with args.output.open("xb") as out:
            out.write(result)
        print(len(files), "verified files", len(result), "bytes", hashlib.sha256(result).hexdigest())


if __name__ == "__main__":
    main()
