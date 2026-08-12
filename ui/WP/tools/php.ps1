$phpExe = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages\PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe\php.exe'

if (-not (Test-Path $phpExe)) {
    Write-Error "php.exe was not found at: $phpExe"
    exit 1
}

& $phpExe @args
exit $LASTEXITCODE
