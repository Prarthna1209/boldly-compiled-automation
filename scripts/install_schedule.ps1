<#
.SYNOPSIS
Manages Windows Task Scheduler jobs for Boldly Compiled:
  - 3 Long-form videos / month (1st, 11th, 21st)
  - 2 Shorts / week (Tuesday & Friday)

.EXAMPLES
  # Install both schedules (3 long/month + 2 shorts/week):
  .\scripts\install_schedule.ps1

  # Install ONLY Shorts schedule (run long videos manually):
  .\scripts\install_schedule.ps1 -OnlyShorts

  # Remove all automatic schedules (run 100% manually):
  .\scripts\install_schedule.ps1 -Uninstall
#>
param(
    [string]$RunTime = "16:00",
    [string]$LongDaysOfMonth = "1,11,21",
    [switch]$OnlyShorts,
    [switch]$OnlyLong,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$RunnerScript = Join-Path $ProjectRoot "scripts\run_scheduled.ps1"

$LegacyTask = "BoldlyCompiled_YouTube_Automation"
$ShortTask = "BoldlyCompiled_Shorts_2xWeek"
$LongTask = "BoldlyCompiled_Long_3xMonth"

# Clean up legacy twice-a-week task if present
if (Get-ScheduledTask -TaskName $LegacyTask -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $LegacyTask -Confirm:$false
    Write-Host "Removed legacy task: $LegacyTask" -ForegroundColor Yellow
}

if ($Uninstall) {
    foreach ($t in @($ShortTask, $LongTask)) {
        if (Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $t -Confirm:$false
            Write-Host "Removed scheduled task: $t" -ForegroundColor Yellow
        }
    }
    Write-Host "All automatic tasks removed. You can run videos manually anytime." -ForegroundColor Green
    exit 0
}

if (-not $OnlyLong) {
    $ShortCmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$RunnerScript`" -Format short"
    schtasks.exe /Create /TN $ShortTask /TR $ShortCmd /SC WEEKLY /D TUE,FRI /ST $RunTime /F | Out-Null
    Write-Host "Registered '$ShortTask': Every Tuesday & Friday at $RunTime (2 Shorts/week)" -ForegroundColor Green
}

if (-not $OnlyShorts) {
    $LongCmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$RunnerScript`" -Format long"
    schtasks.exe /Create /TN $LongTask /TR $LongCmd /SC MONTHLY /D $LongDaysOfMonth /ST $RunTime /F | Out-Null
    Write-Host "Registered '$LongTask': Monthly on days $LongDaysOfMonth at $RunTime (3 Long videos/month)" -ForegroundColor Green
}

Write-Host "`nTo remove all automatic schedules later, run: .\scripts\install_schedule.ps1 -Uninstall" -ForegroundColor Cyan
