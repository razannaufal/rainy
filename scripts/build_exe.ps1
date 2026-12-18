<#
.SYNOPSIS
    Package Rainy v0.1-beta into a self-contained Windows desktop app (dist\Rainy\Rainy.exe).
.DESCRIPTION
    1. Builds the Vue 3 + Tailwind CSS v4 frontend bundle (frontend\dist).
    2. Exports multi-resolution painterly assets\rainy.ico.
    3. Installs PyInstaller into venv if missing.
    4. Packages Rainy in fast-boot --onedir --windowed mode (no console window, zero Python/Node required).
    5. Runs post-build secret leak check ensuring zero .env or API keys exist in dist\Rainy.
#>

param(
    [switch]$SkipFrontendBuild
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $Root "venv\Scripts\python.exe"
$Pip = Join-Path $Root "venv\Scripts\pip.exe"

Write-Host "[Rainy v0.1-beta Build] Workspace: $Root" -ForegroundColor Cyan

if (-not $SkipFrontendBuild) {
    Write-Host "[Rainy Build] 1/5 Building frontend..." -ForegroundColor Cyan
    Push-Location (Join-Path $Root "frontend")
    try {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        npm run build
        $rc = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        if ($rc -ne 0) { throw "Frontend build failed (exit $rc)" }
    } finally {
        Pop-Location
    }
}

Write-Host "[Rainy Build] 2/5 Generating assets\rainy.ico..." -ForegroundColor Cyan
Push-Location $Root
try {
    & $Python -c "from backend.startup import ensure_app_icon; print('Icon:', ensure_app_icon(force=True))"
    if ($LASTEXITCODE -ne 0) { throw "Icon generation failed" }

    Write-Host "[Rainy Build] 3/5 Checking PyInstaller..." -ForegroundColor Cyan
    & $Python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('PyInstaller') else 1)"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Installing PyInstaller into venv..." -ForegroundColor Yellow
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        & $Pip install "pyinstaller>=6.10.0"
        $pipRc = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        if ($pipRc -ne 0) { throw "PyInstaller installation failed (exit $pipRc)" }
    }

    Write-Host "[Rainy Build] 4/5 Packaging dist\Rainy\Rainy.exe..." -ForegroundColor Cyan
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $Python -m PyInstaller `
        --noconfirm `
        --clean `
        --onedir `
        --windowed `
        --name Rainy `
        --icon "assets\rainy.ico" `
        --add-data "frontend\dist;frontend\dist" `
        --add-data "assets\rainy.ico;assets" `
        --hidden-import "uvicorn.logging" `
        --hidden-import "uvicorn.loops.auto" `
        --hidden-import "uvicorn.protocols.http.auto" `
        --hidden-import "uvicorn.protocols.websockets.auto" `
        --hidden-import "uvicorn.lifespan.on" `
        --hidden-import "pystray._win32" `
        --hidden-import "google.genai" `
        --hidden-import "feedparser" `
        --hidden-import "mutagen" `
        --hidden-import "PIL.ImageTk" `
        --hidden-import "PIL.ImageGrab" `
        --hidden-import "tkinter" `
        --hidden-import "backend.secrets" `
        --hidden-import "backend.http_client" `
        --hidden-import "backend.tools.launcher" `
        --hidden-import "backend.tools.care" `
        --hidden-import "backend.tools.clipboard" `
        --hidden-import "backend.tools.notes" `
        --hidden-import "backend.tools.vision" `
        --hidden-import "backend.tools.snip_overlay" `
        --hidden-import "winrt.windows.media.control" `
        --hidden-import "winrt.windows.storage.streams" `
        --hidden-import "winrt.windows.foundation" `
        --hidden-import "winrt.windows.foundation.collections" `
        "main.py"
    $pyiRc = $LASTEXITCODE
    $ErrorActionPreference = $prevEap

    if ($pyiRc -ne 0) { throw "PyInstaller build failed (exit $pyiRc)" }

    $OutDir = Join-Path $Root "dist\Rainy"
    # Guarantee no accidental .env or secrets file exists inside dist\Rainy
    foreach ($Sensitive in @(".env", ".env.local", "secrets.dat", "rainy.db")) {
        $Target = Join-Path $OutDir $Sensitive
        if (Test-Path $Target) {
            Remove-Item $Target -Force
        }
    }

    # Copy clean non-secret docs & template beside exe
    foreach ($DocFile in @("README_BETA.md", ".env.example")) {
        $Src = Join-Path $Root $DocFile
        if (Test-Path $Src) {
            Copy-Item $Src (Join-Path $OutDir $DocFile) -Force
        }
    }

    Write-Host "[Rainy Build] 5/5 Auditing dist\Rainy for leaked secrets..." -ForegroundColor Cyan
    $LeakHits = Get-ChildItem -Path $OutDir -Recurse -File -Include *.js,*.css,*.html,*.json,*.md,*.txt,*.env* |
        Select-String -Pattern "AIzaSy" -SimpleMatch -ErrorAction SilentlyContinue
    if ($LeakHits) {
        throw "SECURITY ABORT: Possible Gemini API Key found inside dist\Rainy!"
    }
    if (Test-Path (Join-Path $OutDir ".env")) {
        throw "SECURITY ABORT: .env file found inside dist\Rainy!"
    }

    Write-Host ""
    Write-Host "[Rainy v0.1-beta Build] Selesai & terverifikasi bersih! Aplikasi siap di: $OutDir\Rainy.exe" -ForegroundColor Green
} finally {
    Pop-Location
}
