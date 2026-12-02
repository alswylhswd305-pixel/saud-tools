$ErrorActionPreference='Stop'
$Root=(Resolve-Path $PSScriptRoot).Path
$Base=Join-Path $env:USERPROFILE 'S10_Backups'
if (-not (Test-Path $Base)) { Write-Host 'No S10_Backups folder found.' -ForegroundColor Yellow; exit 1 }
$items=Get-ChildItem $Base -Directory | Sort-Object LastWriteTime -Descending
$items | ForEach-Object { Write-Host $_.Name }
$name=Read-Host 'Type exact backup folder name to restore'
$src=Join-Path $Base $name
if (-not (Test-Path $src)) { throw 'Backup not found.' }
$confirm=Read-Host "Restore $src over $Root? Type YES"
if ($confirm -ne 'YES') { Write-Host 'Cancelled.'; exit 0 }
& robocopy $src $Root /E /XD backups .venv /R:1 /W:1 /NFL /NDL /NJH /NJS | Out-Null
Write-Host 'Restore complete. Run VERIFY_S10.cmd.' -ForegroundColor Green
