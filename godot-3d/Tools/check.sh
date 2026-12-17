#!/bin/bash
source "$(dirname "$0")/env.sh"
[[ -x "$DOTNET_ROOT/dotnet" && -d "$feed" ]] || { echo 'Run Tools/setup-mac.sh first'; exit 1; }
dotnet run --project Tests -c Release
dotnet build Game/Astral.csproj -c Debug
