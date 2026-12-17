param([switch]$Verify)
. "$PSScriptRoot/environment.ps1"
& "$PSScriptRoot/check.ps1"
Push-Location "$PSScriptRoot/.."
try {
    New-Item -ItemType Directory -Force -Path Dist | Out-Null
    # Import without editor plugins. Only the subsequent game process should
    # run project code. Keep the importer log separate from the window log.
    $importLog = Join-Path $PWD 'Dist\import.log'
    $p = Start-Process -FilePath $engine.FullName -ArgumentList "--headless --path Game --import --recovery-mode --log-file `"$importLog`"" -RedirectStandardOutput Dist/import.out -RedirectStandardError Dist/import.err -WindowStyle Hidden -PassThru -Wait
    if ($p.ExitCode) { throw "Asset import failed ($($p.ExitCode)). See Dist/import.log" }
    if ($Verify) {
        $log = Join-Path $PWD 'Dist\verify.log'
        $p = Start-Process -FilePath $engine.FullName -ArgumentList "--path Game --log-file `"$log`" --max-fps 120 --quit-after 7200 -- --verify-court" -PassThru -Wait
        if ($p.ExitCode -or !(Select-String -LiteralPath Dist/verify.log -SimpleMatch 'COURT VERIFIED' -Quiet)) {
            throw 'Game verification failed. See Dist/verify.log'
        }
    } else {
        Start-Process -FilePath $engine.FullName -ArgumentList '--path Game'
    }
} finally { Pop-Location }
