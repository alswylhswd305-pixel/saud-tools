@echo off
cd /d "%~dp0"
set PY=%~dp0.venv\Scripts\python.exe
if not exist "%PY%" set PY=python
set /p TASK=Task for S10: 
"%PY%" -c "import sys,json; sys.path.insert(0,'.'); from core.orchestrator import S10Core; r=S10Core('.').run(sys.argv[1]); print(json.dumps(r,ensure_ascii=False,indent=2,default=str))" "%TASK%"
pause
