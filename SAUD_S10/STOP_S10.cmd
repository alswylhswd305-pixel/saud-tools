@echo off
cd /d "%~dp0"
python -c "import sys,json,os; p=r'logs\s10_state.json'; s=json.load(open(p)) if os.path.exists(p) else {}; s['command']='STOP'; json.dump(s,open(p,'w'))"
echo S10 stop signal sent.
