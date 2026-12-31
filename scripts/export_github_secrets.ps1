<#
.SYNOPSIS
Helps push your local .env and YouTube OAuth JSON files to GitHub Repository Secrets
without ever committing secrets to Git.

.USAGE
  # If you have GitHub CLI (`gh`) installed & logged in:
  .\scripts\export_github_secrets.ps1 -PushWithGh

  # Otherwise, interactively copy each secret value to your clipboard one by one:
  .\scripts\export_github_secrets.ps1
#>
param(
    [switch]$PushWithGh
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $ProjectRoot ".env"
$ClientSecretFile = Join-Path $ProjectRoot "credentials\client_secret.json"
$TokenFile = Join-Path $ProjectRoot "credentials\youtube_token.json"

if (-not (Test-Path $EnvFile)) {
    throw "Missing .env file at $EnvFile"
}

$EnvMap = @{}
foreach ($line in Get-Content $EnvFile) {
    $trimmed = $line.Trim()
    if (-not $trimmed -or $trimmed.StartsWith("#")) { continue }
    $idx = $trimmed.IndexOf("=")
    if ($idx -gt 0) {
        $k = $trimmed.Substring(0, $idx).Trim()
        $v = $trimmed.Substring($idx + 1).Trim()
        $EnvMap[$k] = $v
    }
}

$Secrets = [ordered]@{
    "GEMINI_API_KEY"             = $EnvMap["GEMINI_API_KEY"]
    "GEMINI_MODEL"               = $EnvMap["GEMINI_MODEL"]
    "ELEVENLABS_API_KEY"         = $EnvMap["ELEVENLABS_API_KEY"]
    "ELEVENLABS_VOICE_ID"        = $EnvMap["ELEVENLABS_VOICE_ID"]
    "UPLOAD_PRIVACY_MODE"        = $EnvMap["UPLOAD_PRIVACY_MODE"]
    "YOUTUBE_CLIENT_SECRET_JSON" = if (Test-Path $ClientSecretFile) { Get-Content $ClientSecretFile -Raw } else { "" }
    "YOUTUBE_TOKEN_JSON"         = if (Test-Path $TokenFile) { Get-Content $TokenFile -Raw } else { "" }
}

if ($PushWithGh) {
    if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
        throw "GitHub CLI (`gh`) is not installed. Run without -PushWithGh to copy secrets via clipboard instead."
    }
    foreach ($name in $Secrets.Keys) {
        $val = $Secrets[$name]
        if ([string]::IsNullOrWhiteSpace($val)) {
            Write-Host "Skipping empty secret: $name" -ForegroundColor DarkGray
            continue
        }
        $val | gh secret set $name
        Write-Host "Uploaded GitHub Secret: $name" -ForegroundColor Green
    }
    Write-Host "`nAll secrets uploaded to GitHub!" -ForegroundColor Cyan
    exit 0
}

Write-Host "Open your GitHub repo -> Settings -> Secrets and variables -> Actions -> New repository secret" -ForegroundColor Cyan
Write-Host "Press Enter for each secret to copy its value to your clipboard (values are NOT printed on screen).`n" -ForegroundColor Yellow

foreach ($name in $Secrets.Keys) {
    $val = $Secrets[$name]
    if ([string]::IsNullOrWhiteSpace($val)) {
        Write-Host "[SKIP] $name (empty locally)" -ForegroundColor DarkGray
        continue
    }
    Set-Clipboard -Value $val
    Write-Host "[COPIED TO CLIPBOARD] Secret Name: $name" -ForegroundColor Green
    Read-Host "Paste into GitHub as '$name', then press Enter for the next secret"
}

Set-Clipboard -Value ""
Write-Host "`nDone! Clipboard cleared." -ForegroundColor Cyan
