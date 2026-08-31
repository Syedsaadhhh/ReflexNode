# Local Uninstallation Script for Reflex Node Edge Runtime
[CmdletBinding()]
param (
    [switch]$Force
)

Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "  REFLEX NODE — LOCAL UNINSTALLATION" -ForegroundColor Cyan
Write-Host "=======================================================" -ForegroundColor Cyan

if (-not $Force) {
    $confirm = Read-Host "Are you sure you want to remove the editable reflex-node package? [y/N]"
    if ($confirm -ne 'y' -and $confirm -ne 'Y') {
        Write-Host "Uninstallation canceled."
        exit 0
    }
}

Write-Host "[1/2] Removing editable package reflex-node..."
python -m pip uninstall -y reflex-node

Write-Host "[2/2] Cleaning runtime locks and temporary files..."
if (Test-Path "reflexd.lock") {
    Remove-Item "reflexd.lock" -Force
}

Write-Host "`n[SUCCESS] Editable package reflex-node uninstalled." -ForegroundColor Green
Write-Host "Preserved repository files, .env, and workspace data.`n"
