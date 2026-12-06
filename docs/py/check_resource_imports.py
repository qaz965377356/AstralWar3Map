#!/usr/bin/env python3
"""只读检查 MDX800、模型自定义贴图与 imp.ini 的引用闭合。"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
RESOURCE_SUFFIXES = {".blp", ".mdx", ".tga", ".wav", ".mp3", ".ttf"}


def normalise_game_path(path):
    path = path.replace("/", "\\")
    while "\\\\" in path:
        path = path.replace("\\\\", "\\")
    return path


def path_error(path):
    if not path or path.startswith(("\\", "/")) or re.match(r"^[A-Za-z]:", path):
        return "绝对或空路径"
    if any(part in ("", ".", "..") for part in normalise_game_path(path).split("\\")):
        return "路径穿越"
    return None


def parse_mdx_textures(raw):
    if len(raw) < 12 or raw[:4] != b"MDLX":
        raise ValueError("文件头不是 MDLX")
    offset, version, textures = 4, None, []
    while offset < len(raw):
        if offset + 8 > len(raw):
            raise ValueError("MDX chunk 头不完整")
        tag = raw[offset:offset + 4]
        size = int.from_bytes(raw[offset + 4:offset + 8], "little")
        start, end = offset + 8, offset + 8 + size
        if end > len(raw):
            raise ValueError("MDX chunk 越界")
        if tag == b"VERS":
            if size != 4:
                raise ValueError("VERS 长度异常")
            version = int.from_bytes(raw[start:end], "little")
        elif tag == b"TEXS":
            if size % 268 != 0:
                raise ValueError("TEXS 记录长度不是 268 的整数倍")
            for pos in range(start, end, 268):
                field = raw[pos + 4:pos + 264]
                textures.append(field.split(b"\0", 1)[0].decode("utf-8"))
        offset = end
    if version != 800:
        raise ValueError("MDX 版本不是 800")
    return textures


def parse_imp_entries(text):
    return [normalise_game_path(value.replace("\\\\", "\\")) for value in re.findall(r'"([^"\r\n]+)"', text)]


def audit_resources(resource_root, imp_path):
    issues = []
    entries = parse_imp_entries(imp_path.read_text(encoding="utf-8"))
    imports = {}
    for entry in entries:
        key = entry.casefold()
        if key in imports:
            issues.append(f"重复导入: {entry}")
        else:
            imports[key] = entry
    for entry in entries:
        if Path(entry).suffix.lower() not in RESOURCE_SUFFIXES:
            continue
        error = path_error(entry)
        if error:
            issues.append(f"导入{error}: {entry}")
        elif not resource_root.joinpath(*normalise_game_path(entry).split("\\")).is_file():
            issues.append(f"导入文件不存在: {entry}")
    models = sorted(resource_root.rglob("*.mdx")) if resource_root.is_dir() else []
    for model in models:
        relative = normalise_game_path(model.relative_to(resource_root).as_posix())
        if relative.casefold() not in imports:
            issues.append(f"模型未登记: {relative}")
        try:
            textures = parse_mdx_textures(model.read_bytes())
        except (OSError, UnicodeError, ValueError) as exc:
            issues.append(f"模型无效 {relative}: {exc}")
            continue
        for texture in textures:
            if not texture:
                continue
            texture = normalise_game_path(texture)
            error = path_error(texture)
            if error:
                issues.append(f"模型 {relative} 的贴图{error}: {texture}")
                continue
            if not resource_root.joinpath(*texture.split("\\")).is_file():
                issues.append(f"贴图不存在: {relative} -> {texture}")
            if texture.casefold() not in imports:
                issues.append(f"贴图未登记: {relative} -> {texture}")
    return issues


def main():
    root = ROOT / "map" / "resource"
    issues = audit_resources(root, ROOT / "map" / "table" / "imp.ini")
    if issues:
        print("[FAIL] 资源引用检查：\n" + "\n".join(issues), file=sys.stderr)
        return 1
    count = len(list(root.rglob("*.mdx"))) if root.is_dir() else 0
    print(f"[OK] 资源引用检查：{count} 个 MDX800、模型/贴图文件及 imp.ini 路径闭合。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
