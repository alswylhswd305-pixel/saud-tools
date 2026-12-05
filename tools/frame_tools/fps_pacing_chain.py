import subprocess, sys, time, os
D = os.path.dirname(os.path.abspath(__file__))
for mode in sys.argv[1:]:
    while True:
        r = subprocess.run([sys.executable, "-u", os.path.join(D, "fps_pacing_run.py"), mode], capture_output=True, text=True)
        open(os.path.join(D, "chain_log.txt"), "a").write(f"{time.strftime('%H:%M:%S')} {mode} rc={r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-300:]}\n")
        if r.returncode in (3, 4, 5): time.sleep(20); continue
        break
    time.sleep(25)   # gap so Claude can take the lock between my runs
open(os.path.join(D, "chain_log.txt"), "a").write(f"{time.strftime('%H:%M:%S')} CHAIN DONE\n")