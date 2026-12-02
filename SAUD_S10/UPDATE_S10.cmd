@echo off
cd /d "%~dp0"
echo S10 does not auto-download arbitrary updates.
echo Make a backup, replace program files with an audited package, then run VERIFY_S10.cmd.
call BACKUP_S10.cmd
