param(
    [ValidateSet("long", "short")]
    [string]$Format = "long"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }

$Stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$LogFile = Join-Path $LogDir "run_${Format}_${Stamp}.log"

$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$MainPy = Join-Path $ProjectRoot "main.py"

Set-Location $ProjectRoot
"=== Boldly Compiled Scheduled Run ($Format): $Stamp ===" | Out-File -FilePath $LogFile -Encoding utf8

& $PythonExe $MainPy run --format $Format *>&1 | Tee-Object -FilePath $LogFile -Append
exit $LASTEXITCODE
