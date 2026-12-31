<#
.SYNOPSIS
Installs 100% local offline Kokoro-82M ONNX neural TTS into .venv and downloads model weights (~340 MB).
#>
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PipExe = Join-Path $ProjectRoot ".venv\Scripts\pip.exe"
$ModelsDir = Join-Path $ProjectRoot "models"

if (-not (Test-Path $ModelsDir)) { New-Item -ItemType Directory -Path $ModelsDir | Out-Null }

Write-Host "[1/3] Installing kokoro-onnx and soundfile into .venv..." -ForegroundColor Cyan
& $PipExe install kokoro-onnx soundfile

$ModelPath = Join-Path $ModelsDir "kokoro-v1.0.onnx"
$VoicesPath = Join-Path $ModelsDir "voices-v1.0.bin"

if (-not (Test-Path $ModelPath)) {
    Write-Host "[2/3] Downloading kokoro-v1.0.onnx (~310 MB)..." -ForegroundColor Cyan
    Invoke-WebRequest `
        -Uri "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx" `
        -OutFile $ModelPath
} else {
    Write-Host "[2/3] kokoro-v1.0.onnx already exists." -ForegroundColor Green
}

if (-not (Test-Path $VoicesPath)) {
    Write-Host "[3/3] Downloading voices-v1.0.bin (~27 MB)..." -ForegroundColor Cyan
    Invoke-WebRequest `
        -Uri "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin" `
        -OutFile $VoicesPath
} else {
    Write-Host "[3/3] voices-v1.0.bin already exists." -ForegroundColor Green
}

Write-Host "`nLocal Kokoro TTS is ready!" -ForegroundColor Green
Write-Host "Set TTS_PROVIDER=kokoro in your .env file and test with:" -ForegroundColor Yellow
Write-Host "  .\.venv\Scripts\python.exe main.py test-tts"
