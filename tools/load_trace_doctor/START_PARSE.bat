@echo off
rem SAUD Load Trace Doctor - measure only. Usage: START_PARSE.bat <game log> [result.json]
if "%~1"=="" ( echo Usage: START_PARSE.bat ^<game log^> [result.json] & pause & exit /b 1 )
if "%~2"=="" ( py -3 "%~dp0load_trace_doctor.py" parse "%~1" ) else ( py -3 "%~dp0load_trace_doctor.py" parse "%~1" --result "%~2" )
pause
