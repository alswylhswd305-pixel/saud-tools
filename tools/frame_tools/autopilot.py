"""autopilot.py [RUNDIR] -- replays the hand-driven input sequence (found interactively in run_pc_20261205-164849) through inject.txt,
timed from the moment the character pick finished. Salem 2026-12-05."""
import glob, os, sys, time
D = os.path.dirname(os.path.abspath(__file__))
scale = float(os.environ.get("AP_SCALE", "1"))
run = sys.argv[1] if len(sys.argv) > 1 else max(glob.glob(os.path.join(D, "run_*")), key=os.path.getmtime)
need = os.environ.get("AP_PICKN", "6")
while True:
    p = os.path.join(run, "presses.jsonl")
    if os.path.exists(p) and ('"pick": %s' % need) in open(p, errors="replace").read(): break
    time.sleep(0.5)
P = time.time(); print("pick done; autopilot from", time.strftime("%H:%M:%S"), flush=True)
SEQ = [(28, "START"), (48, "CIRCLE,CIRCLE"), (68, "START,CIRCLE"), (90, "CIRCLE,CIRCLE,CIRCLE,CIRCLE"), (110, "CIRCLE,CIRCLE,CIRCLE"),
       (130, "CIRCLE,CIRCLE,CIRCLE,CIRCLE,CIRCLE,CIRCLE"), (155, "CIRCLE"), (163, "START"), (180, "CIRCLE"), (232, "CIRCLE,CIRCLE,CIRCLE"),
       (250, "RIGHT,CIRCLE"), (270, "CIRCLE,FIGHT"), (400, "STOP")]
for off, tok in SEQ:
    while time.time() - P < off * scale: time.sleep(0.2)
    ij = os.path.join(run, "inject.txt")
    for _ in range(100):
        if not os.path.exists(ij): break
        time.sleep(0.1)
    open(ij, "w").write(tok); print(time.strftime("%H:%M:%S"), off, tok, flush=True)
print("autopilot done", flush=True)