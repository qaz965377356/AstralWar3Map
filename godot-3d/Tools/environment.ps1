$ErrorActionPreference = 'Stop'
$root = if ($env:ASTRAL_TOOLS) { $env:ASTRAL_TOOLS } else { Join-Path $env:LOCALAPPDATA 'Astral3D' }
$env:DOTNET_ROOT = Join-Path $root 'dotnet-10.0.405'
$env:PATH = "$env:DOTNET_ROOT;$env:PATH"
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$engine = Get-ChildItem (Join-Path $root 'godot-4.8') -Recurse -File -Filter '*mono_win64.exe' | Select-Object -First 1
$package = Get-ChildItem (Join-Path $root 'godot-4.8') -Recurse -File -Filter 'Godot.NET.Sdk.4.8.0.nupkg' | Select-Object -First 1
if (!$engine -or !$package -or !(Test-Path "$env:DOTNET_ROOT\dotnet.exe")) { throw 'Run setup-windows.ps1 first.' }
$env:ASTRAL_FEED = $package.DirectoryName
