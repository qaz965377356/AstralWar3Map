. "$PSScriptRoot/environment.ps1"
Push-Location "$PSScriptRoot/.."
try {
    dotnet run --project Tests -c Release
    if ($LASTEXITCODE) { throw 'Unit tests or GLB checks failed' }
    dotnet build Game/Astral.csproj -c Debug
    if ($LASTEXITCODE) { throw 'Build failed' }
} finally { Pop-Location }
