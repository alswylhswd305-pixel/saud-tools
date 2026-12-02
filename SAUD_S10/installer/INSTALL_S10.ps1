$ErrorActionPreference = "Stop"
$SourceRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Target = "C:\SAUD_S10"
Write-Host "=== SAUD S10 NEXT v2 Installer ===" -ForegroundColor Cyan

function Test-WriteFolder($Path) {
  try { New-Item -ItemType Directory -Force -Path $Path | Out-Null; $t=Join-Path $Path ".s10_write_test"; "ok" | Set-Content $t; Remove-Item $t -Force; return $true } catch { return $false }
}
if (-not (Test-WriteFolder $Target)) {
  $Target = Join-Path $env:USERPROFILE "SAUD_S10"
  New-Item -ItemType Directory -Force -Path $Target | Out-Null
  Write-Host "C:\ was not writable; using $Target" -ForegroundColor Yellow
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
if ((Test-Path (Join-Path $Target "core")) -and ($SourceRoot -ne $Target)) {
  $bk = Join-Path $env:USERPROFILE "S10_Backups\preinstall_$stamp"
  New-Item -ItemType Directory -Force -Path $bk | Out-Null
  Write-Host "Backing up existing S10 to $bk"
  & robocopy $Target $bk /E /XD .venv backups __pycache__ /NFL /NDL /NJH /NJS | Out-Null
}

if ($SourceRoot -ne $Target) {
  Write-Host "Copying program files to $Target"
  & robocopy $SourceRoot $Target /E /XD .venv backups __pycache__ logs tasks /XF s10_config.json /R:1 /W:1 /NFL /NDL /NJH /NJS | Out-Null
}
if (-not (Test-Path (Join-Path $Target "config\s10_config.json"))) {
  Copy-Item (Join-Path $Target "config\s10_config.default.json") (Join-Path $Target "config\s10_config.json")
}
Set-Location $Target

$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) { & py -3 -m venv .venv } else {
  $python = Get-Command python -ErrorAction SilentlyContinue
  if (-not $python) { throw "Python 3.11+ not found. Install Python, then rerun INSTALL_S10.cmd." }
  & python -m venv .venv
}
$VPython = Join-Path $Target ".venv\Scripts\python.exe"
& $VPython -m pip install --upgrade pip
& $VPython -m pip install -r requirements.txt

Write-Host "Running S10 verification tests..." -ForegroundColor Cyan
& $VPython -m unittest discover -s tests -p "test_*.py" -v
if ($LASTEXITCODE -ne 0) { throw "Tests failed. S10 was not marked ready." }
New-Item -ItemType Directory -Force -Path logs | Out-Null
"installed $((Get-Date).ToString('s')) target=$Target" | Add-Content logs\install_log.txt

try {
  $W = New-Object -ComObject WScript.Shell
  $L = $W.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'SAUD S10 NEXT.lnk'))
  $L.TargetPath = (Join-Path $Target 'START_S10.cmd'); $L.WorkingDirectory=$Target; $L.Save()
  Write-Host "Desktop shortcut created." -ForegroundColor Green
} catch { Write-Host "Could not create desktop shortcut; START_S10.cmd is ready." -ForegroundColor Yellow }

Write-Host "S10 READY at $Target" -ForegroundColor Green
Write-Host "Start with: $Target\START_S10.cmd"
Read-Host "Press Enter to close"
