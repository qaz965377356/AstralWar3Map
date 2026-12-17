. "$PSScriptRoot/environment.ps1"
& "$PSScriptRoot/check.ps1"
Push-Location "$PSScriptRoot/.."
try {
    $p = Start-Process -FilePath $engine.FullName -ArgumentList '--headless --path Game --import' -PassThru -Wait
    if ($p.ExitCode) { throw 'Asset import failed' }
    Start-Process -FilePath $engine.FullName -ArgumentList '--path Game'
} finally { Pop-Location }
