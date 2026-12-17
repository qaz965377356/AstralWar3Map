#!/bin/bash
# Apple Silicon. Installs files only, never opens the editor.
set -euo pipefail
[[ $(uname -sm) == "Darwin arm64" ]] || { echo "Requires Apple Silicon"; exit 1; }
root="${ASTRAL_TOOLS:-$HOME/.local/share/astral3d}"
mkdir -p "$root"
work=$(mktemp -d "$root/.install.XXXXXX")
trap 'rm -rf "$work"' EXIT
download() {
  local file=$1 url=$2 bits=$3 digest=$4
  local opts=()
  if [[ -n "${ASTRAL_INTERFACE:-}" ]]; then opts+=(-4 --interface "$ASTRAL_INTERFACE"); fi
  if [[ -n "${ASTRAL_CACHE:-}" && -f "$ASTRAL_CACHE/$file" ]]; then
    cp "$ASTRAL_CACHE/$file" "$work/$file"
  else
    curl "${opts[@]+"${opts[@]}"}" -fLsS --retry 2 --connect-timeout 20 --max-time 600 -o "$work/$file" "$url"
  fi
  echo "$digest  $work/$file" | shasum -a "$bits" -c -
}
sdk=10.0.405
if [[ ! -x "$root/dotnet-$sdk/dotnet" ]]; then
  download sdk.tgz "https://builds.dotnet.microsoft.com/dotnet/Sdk/$sdk/dotnet-sdk-$sdk-osx-arm64.tar.gz" 512 4930fde3d05c805ea811953d18fdad639dc5b06d865a24a5cbfa19552ec136b5cd30795d73c9cac5df4ec7e3f8c9236df154d2edb3ee3adbee0156f674cf4543
  mkdir "$work/sdk"
  tar -xzf "$work/sdk.tgz" -C "$work/sdk"
  mv "$work/sdk" "$root/dotnet-$sdk"
fi
if [[ ! -d "$root/godot-4.8" ]]; then
  download engine.zip 'https://downloads.godotengine.org/?version=4.8&flavor=stable&slug=mono_macos.arm64.zip&platform=macos' 256 71418f020fb7e90fdf87c8ff5c2dc9c260b650bde52fada4ba55d191cb9e6f22
  ditto -x -k "$work/engine.zip" "$work/engine"
  mv "$work/engine" "$root/godot-4.8"
fi
echo "Toolchain ready at $root"
