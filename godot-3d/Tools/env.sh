# Source from a tool script. No launch side effects.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
home="${ASTRAL_TOOLS:-$HOME/.local/share/astral3d}"
export DOTNET_ROOT="$home/dotnet-10.0.405"
export PATH="$DOTNET_ROOT:$PATH"
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
engine="$home/godot-4.8/Godot_mono.app/Contents/MacOS/Godot"
feed="$home/godot-4.8/Godot_mono.app/Contents/Resources/GodotSharp/Tools/nupkgs"
export ASTRAL_FEED="$feed"
