# Idempotent Local Installation Script for Reflex Node Edge Runtime
[CmdletBinding()]
param (
    [switch]$InitReference
)

$ErrorActionPreference = "Stop"

Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "  REFLEX NODE — LOCAL EDGE RUNTIME INSTALLATION" -ForegroundColor Cyan
Write-Host "=======================================================" -ForegroundColor Cyan

# 1. Verify Python Version (>= 3.10)
$pyVersion = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
Write-Host "[1/4] Checking Python version: $pyVersion"
$major = [int]($pyVersion.Split('.')[0])
$minor = [int]($pyVersion.Split('.')[1])

if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 10)) {
    Write-Error "Python 3.10 or newer is required. Found Python $pyVersion"
    exit 1
}

# 2. Install dependencies and editable package
Write-Host "[2/4] Installing dependencies and editable package (reflex-node)..."
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
python -m pip install -q -e .

# 3. Initialize workspace if requested or missing
Write-Host "[3/4] Checking reflex.yaml configuration..."
if (-not (Test-Path "reflex.yaml") -or $InitReference) {
    python -m app.edge.cli init --reference
}

# 4. Check .env existence without modifying it
Write-Host "[4/4] Checking environment configuration..."
if (-not (Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Copy-Item ".env.example" ".env"
        Write-Host "  Created .env from .env.example template." -ForegroundColor Yellow
    }
} else {
    Write-Host "  Preserved existing .env configuration." -ForegroundColor Green
}

Write-Host "`n[SUCCESS] Reflex Node Edge Runtime installed successfully." -ForegroundColor Green
Write-Host "-------------------------------------------------------"
Write-Host "Available CLI commands:"
Write-Host "  reflex validate          - Validate reflex.yaml configuration"
Write-Host "  reflex profiles          - List registered job profiles"
Write-Host "  reflex run local-release - Execute release recovery workflow"
Write-Host "  reflex status            - Check daemon and runtime status"
Write-Host "  reflex open              - Open Assembly Bay in browser"
Write-Host "  reflexd                  - Start Edge Runtime daemon in foreground"
Write-Host "-------------------------------------------------------`n"
