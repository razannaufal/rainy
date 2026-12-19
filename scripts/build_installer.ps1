<#
.SYNOPSIS
    Build the single-file Windows installer Rainy-Setup-v0.1-beta.exe using Inno Setup 6.
.DESCRIPTION
    Packages dist\Rainy (built by scripts\build_exe.ps1) into dist\installer\Rainy-Setup-v0.1-beta.exe.
    Requires Inno Setup 6 (ISCC.exe). Installs per-user with zero Administrator/UAC prompt.
#>

param(
    [switch]$RebuildExe
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if ($RebuildExe -or -not (Test-Path (Join-Path $Root "dist\Rainy\Rainy.exe"))) {
    Write-Host "[Rainy Installer] Building dist\Rainy\Rainy.exe first..." -ForegroundColor Cyan
    & (Join-Path $PSScriptRoot "build_exe.ps1")
}

$IsccCandidates = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
)
$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { $Iscc = $cmd.Source }
}
if (-not $Iscc) {
    throw "Inno Setup 6 (ISCC.exe) tidak ditemukan. Pasang lewat: winget install JRSoftware.InnoSetup"
}

$IssPath = Join-Path $PSScriptRoot "rainy.iss"
Write-Host "[Rainy Installer] Compiling $IssPath via $Iscc..." -ForegroundColor Cyan
& $Iscc "/Q" $IssPath
if ($LASTEXITCODE -ne 0) {
    throw "ISCC.exe gagal mengompilasi installer (exit $LASTEXITCODE)"
}

$OutExe = Join-Path $Root "dist\installer\Rainy-Setup-v0.1-beta.exe"
if (-not (Test-Path $OutExe)) {
    throw "Output installer tidak ditemukan: $OutExe"
}

$mb = [math]::Round((Get-Item $OutExe).Length / 1MB, 2)
$hash = (Get-FileHash $OutExe -Algorithm SHA256).Hash.ToUpper()
Write-Host "[Rainy Installer] Selesai: $OutExe ($mb MB)" -ForegroundColor Green
Write-Host "[Rainy Installer] SHA-256: $hash" -ForegroundColor Gray
