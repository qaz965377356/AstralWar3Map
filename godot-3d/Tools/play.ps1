param([switch]$Verify, [switch]$VerifyScarlet, [switch]$Record, [ValidateSet("Redwing","CenJi","NineTail")][string]$Hero = "Redwing")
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
    if ($Verify -or $VerifyScarlet -or $Record) {
        $mode = if ($VerifyScarlet -or $Record) { 'scarlet' } else { 'court' }
        $name = if ($mode -eq 'scarlet') { 'scarlet' } else { 'verify' }
        if ($Hero -ne "Redwing") { $name += "-$Hero" }
        $log = Join-Path $PWD "Dist\$name.log"
        # MovieWriter opens its destination before resolving --path. Give it an
        # existing, absolute parent even if the project path contains spaces.
        $movie = Join-Path $env:TEMP ("astral-night-" + [guid]::NewGuid().ToString('N') + ".avi")
        $timing = if ($Record) { "--fixed-fps 60 --write-movie `"$movie`"" } else { '--max-fps 120' }
        $opts = if ($Hero -eq 'CenJi') { '--cen' } elseif ($Hero -eq 'NineTail') { '--fox' } else { '' }
        if ($Record) { $opts += ' --reel' }
        $p = Start-Process -FilePath $engine.FullName -ArgumentList "--path Game --log-file `"$log`" $timing --quit-after 22000 -- --verify-$mode $opts" -PassThru -Wait
        if ($p.ExitCode -or !(Select-String -LiteralPath $log -SimpleMatch "$mode VERIFIED" -Quiet) -or
            (Select-String -LiteralPath $log -Pattern '^(ERROR|SCRIPT ERROR|SHADER ERROR):' -Quiet)) {
            throw "Game verification failed. See $log"
        }
        if ($Record) {
            $output = Join-Path $PWD ("Dist\" + $name + "-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".avi")
            Move-Item -LiteralPath $movie -Destination $output
            Write-Host "Movie saved to $output"
        }
    } else {
        Start-Process -FilePath $engine.FullName -ArgumentList '--path Game'
    }
} finally { Pop-Location }
