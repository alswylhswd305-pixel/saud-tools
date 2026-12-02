$ErrorActionPreference='Stop'
$Root=(Resolve-Path $PSScriptRoot).Path
$stamp=Get-Date -Format 'yyyyMMdd_HHmmss'
$dest=Join-Path $env:USERPROFILE "S10_Backups\full_$stamp"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
& robocopy $Root $dest /E /XD .venv backups __pycache__ /NFL /NDL /NJH /NJS | Out-Null
Write-Host "Backup created: $dest" -ForegroundColor Green
