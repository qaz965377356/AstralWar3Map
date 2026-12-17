$ErrorActionPreference = 'Stop'
$exe = if ($env:BLENDER) { $env:BLENDER } else { 'blender.exe' }
Push-Location "$PSScriptRoot/.."
try {
    foreach ($file in 'ArtSource/cenji.py', 'Tools/render.py', 'Tools/lineup.py') {
        if ($file -eq 'Tools/render.py') {
            & $exe --background --factory-startup --python-exit-code 1 -P $file -- --detail
            if ($LASTEXITCODE) { throw 'Offline detail render failed' }
        }
        & $exe --background --factory-startup --python-exit-code 1 -P $file
        if ($LASTEXITCODE) { throw "Failed: $file" }
    }
} finally { Pop-Location }
