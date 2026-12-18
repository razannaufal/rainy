<#
.SYNOPSIS
    Create Rainy Desktop & Start Menu shortcuts (windowless) and optionally enable Windows login auto-start.
#>

param(
    [switch]$EnableAutoStart,
    [switch]$DisableAutoStart
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $Root "venv\Scripts\python.exe"

Push-Location $Root
try {
    & $Python -c "from backend.startup import create_windows_shortcut; print('Desktop:', create_windows_shortcut('desktop')); print('StartMenu:', create_windows_shortcut('start_menu'))"
    if ($EnableAutoStart) {
        & $Python -c "from backend.startup import set_autostart; print('AutoStart ON:', set_autostart(True))"
    } elseif ($DisableAutoStart) {
        & $Python -c "from backend.startup import set_autostart; print('AutoStart OFF:', set_autostart(False))"
    }
} finally {
    Pop-Location
}
