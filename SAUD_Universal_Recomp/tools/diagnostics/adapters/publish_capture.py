"""Atomic capture handoff for instrumented engines; does not extract game data."""
import json, sys, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from radar import validate,atomic

def publish(capture,inbox,key):
    validate(capture)
    if not re.fullmatch(r'[A-Za-z0-9_-]+',key):raise ValueError('Unsafe capture key')
    p=Path(inbox);p.mkdir(parents=True,exist_ok=True)
    atomic(p/f'{key}.{capture["source"]}.json',json.dumps(capture,allow_nan=False));return p
if __name__=='__main__':
    if len(sys.argv)!=4:raise SystemExit('Usage: publish_capture.py CAPTURE.json INBOX KEY')
    publish(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')),sys.argv[2],sys.argv[3])
