$ErrorActionPreference = "Stop"
$root = if ($env:ASTRAL_TOOLS) { $env:ASTRAL_TOOLS } else { Join-Path $env:LOCALAPPDATA "Astral3D" }
if (![Environment]::Is64BitOperatingSystem) { throw "Windows x64 required" }
New-Item -ItemType Directory -Force -Path $root | Out-Null
function Install-AstralArchive($name,$uri,$algorithm,$digest) {
    $dest = Join-Path $root $name
    if (Test-Path $dest) { return }
    $tmp = Join-Path $root ([guid]::NewGuid().ToString())
    try {
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -Uri $uri -OutFile "$tmp.zip" -UseBasicParsing
        if ((Get-FileHash "$tmp.zip" -Algorithm $algorithm).Hash -ne $digest) { throw "Checksum mismatch: $name" }
        Expand-Archive -Path "$tmp.zip" -DestinationPath $tmp
        Move-Item -LiteralPath $tmp -Destination $dest
    } finally {
        if (Test-Path "$tmp.zip") { Remove-Item -LiteralPath "$tmp.zip" }
        if (Test-Path $tmp) { Remove-Item -LiteralPath $tmp -Recurse }
    }
}
Install-AstralArchive 'dotnet-10.0.405' 'https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.405/dotnet-sdk-10.0.405-win-x64.zip' 'SHA512' '0f6f74b00a3a610520f722ae54ef00fdd5039df797eae23f42ed705a0d7d156759ca4aedbf888f5039d60d75e9a547e330e03e3f73a567a06c519fb09237c282'
Install-AstralArchive 'godot-4.8' 'https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_mono_win64.zip' 'SHA256' 'b541d52f0da14d4e568d1bea2a60f3d3d35fd3598d9ccf18c831ba5b276dadf6'
Write-Host "Toolchain ready at $root"
