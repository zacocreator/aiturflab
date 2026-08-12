param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$phpWrapper = Join-Path $scriptDir 'php.ps1'

if (-not (Test-Path $Path)) {
    Write-Error "File not found: $Path"
    exit 1
}

& $phpWrapper -l $Path
exit $LASTEXITCODE
