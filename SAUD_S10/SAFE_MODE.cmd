@echo off
cd /d "%~dp0"
python -c "import json; p=r'config\s10_config.json'; c=json.load(open(p)); c['permissions_level']=0; c['autonomous_mode']=False; json.dump(c,open(p,'w'),indent=2)"
echo SAFE MODE: permission level 0, autonomy OFF.
