# Build a clean source distribution. Does not launch the editor or the game.
param([Parameter(Mandatory=$true)][string]$Destination)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path "$PSScriptRoot/..").Path
if (Test-Path -LiteralPath $Destination) { throw "Use a new destination: $Destination" }
$target = (New-Item -ItemType Directory -Path $Destination).FullName
function Copy-DemoFiles([string]$dir,[string[]]$patterns) {
    $from = Join-Path $source $dir
    $to = Join-Path $target $dir
    New-Item -ItemType Directory -Path $to -Force | Out-Null
    foreach ($pattern in $patterns) {
        $files = Get-ChildItem -LiteralPath $from -File -Filter $pattern
        if (!$files) { throw "No files matched $dir/$pattern" }
        foreach ($file in $files) {
            Copy-Item -LiteralPath $file.FullName -Destination $to
        }
    }
}
Copy-DemoFiles '.' @('global.json','NuGet.Config','play.cmd','setup-windows.cmd','check.cmd','DEMO.md')
Copy-DemoFiles 'Core' @('*.cs','*.csproj')
Copy-DemoFiles 'Game' @('*.cs','*.cs.uid','*.csproj','Arena.tscn','project.godot')
Copy-DemoFiles 'Game/Effects' @('*.cs','*.uid','*.gdshader')
Copy-DemoFiles 'Game/Audio' @('*.ogg','*.wav','*.import')
Copy-DemoFiles 'Game/Assets' @('*.glb','*.glb.import','*.png','*.png.import')
Copy-DemoFiles 'Tests' @('*.cs','*.csproj')
Copy-DemoFiles 'Tools' @('environment.ps1','setup-windows.ps1','check.ps1','play.ps1')
# The original high and prototype files are included for the offline regression suite.
Copy-DemoFiles 'ArtSource' @('CenJi.high.glb')
Write-Host "Demo ready at $target"
