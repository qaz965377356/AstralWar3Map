# Assemble a local, pre-imported Windows preview. Does not start the engine.
param([Parameter(Mandatory=$true)][string]$Destination)
. "$PSScriptRoot\environment.ps1"
if (Test-Path -LiteralPath $Destination) { throw "Use a new destination: $Destination" }
$rootPath = (Resolve-Path "$PSScriptRoot\..").Path
$target = (New-Item -ItemType Directory -Path $Destination).FullName
$game = Join-Path $target 'Game'
$rt = Join-Path $target 'Runtime'
$net = Join-Path $rt 'dotnet'
foreach ($d in @($game,$rt,$net,"$net\shared","$game\.godot\imported","$game\.godot\mono\temp\bin\Debug")) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}
Copy-Item -LiteralPath $engine.FullName -Destination "$rt\Godot.exe"
Copy-Item -LiteralPath (Join-Path $engine.Directory.FullName 'GodotSharp') -Recurse -Destination $rt
foreach ($item in @('dotnet.exe','LICENSE.txt','ThirdPartyNotices.txt','host','shared\Microsoft.NETCore.App')) {
    Copy-Item -LiteralPath (Join-Path $env:DOTNET_ROOT $item) -Recurse -Destination (Join-Path $net $item)
}
foreach ($dir in @('','Effects','Audio','Assets')) {
    $src=Join-Path "$rootPath\Game" $dir
    $dst=Join-Path $game $dir
    New-Item -ItemType Directory -Force -Path $dst | Out-Null
    foreach ($file in (Get-ChildItem -File -LiteralPath $src)) {
        if ($file.Extension -in @('.cs','.uid','.tscn','.godot','.gdshader','.import')) {
            Copy-Item -LiteralPath $file.FullName -Destination $dst
        }
        if ($file.Extension -eq '.import') {
            $lines=Get-Content -LiteralPath $file.FullName -Encoding UTF8
            foreach ($line in $lines) {
                if ($line -match '^path(?:\.[^=]+)?="res://\.godot/imported/([^/"]+)"') {
                    Copy-Item -LiteralPath (Join-Path "$rootPath\Game\.godot\imported" $Matches[1]) -Destination "$game\.godot\imported"
                }
            }
        }
    }
}
foreach ($file in @('.gdignore','global_script_class_cache.cfg','uid_cache.bin')) {
    Copy-Item -LiteralPath (Join-Path "$rootPath\Game\.godot" $file) -Destination "$game\.godot"
}
foreach ($file in (Get-ChildItem "$rootPath\Game\.godot\mono\temp\bin\Debug" -File)) {
    if ($file.Extension -in @('.dll','.json')) {
        Copy-Item -LiteralPath $file.FullName -Destination "$game\.godot\mono\temp\bin\Debug"
    }
}
Copy-Item -LiteralPath "$rootPath\DEMO.md" -Destination $target
$compiler = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $compiler /nologo /target:winexe /platform:x64 /codepage:65001 /optimize+ /reference:System.Windows.Forms.dll "/out:$target\ScarletNight.exe" "$PSScriptRoot\Player.cs"
if ($LASTEXITCODE) { throw 'Could not compile the Windows launcher' }
Write-Host "Local player ready at $target"
