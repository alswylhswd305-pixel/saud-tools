"""sf_controls_lab.py -- [2026-11-30] a live test bench for the controls audit: start the test game on a SANDBOX save,
replay to the village, then (--battle) walk to the Noticeboard and start "Bandit Trap" (route of sf_crowd_ab), and HOLD the
game open until <run dir>/stop exists (or --minutes run out). While it is held, other commands drive it:
    python sf_devwalk.py shot X.png              screenshot
    sf_devwalk.pad_write(mask, polls[, lx, ly])  PS3-level input (PAD_FILE)
    SF_VPAD_FILE (dev builds [sf-vpad])          host-level virtual controller (goes through the Modern layout like a real pad)
  python sf_controls_lab.py --bat PLAY_Strikeforce_RC13.bat [--battle] [--minutes 40] [--env K=V ...]
Writes battle_bench/<ts>_ctrllab/lab.json {state, pid, pos} for the driving commands.
"""
import argparse, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_crowd_ab as CA
import sf_devwalk as DW
SF, PY, REC, BOARD = CA.SF, CA.PY, CA.REC, CA.BOARD

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--bat", required=True); ap.add_argument("--battle", action="store_true")
    ap.add_argument("--minutes", type=float, default=40); ap.add_argument("--kbm", action="store_true"); ap.add_argument("--env", action="append", default=[])
    a = ap.parse_args()
    rd = os.path.join(SF, "battle_bench", time.strftime("%Y%m%d-%H%M%S") + "_ctrllab"); os.makedirs(rd)
    lf = open(os.path.join(rd, "run_log.txt"), "a", encoding="utf-8")
    def say(s): s = time.strftime("%H:%M:%S ") + s; print(s, flush=True); lf.write(s + "\n"); lf.flush()
    def state(**k): json.dump(k, open(os.path.join(rd, "lab.json"), "w"))
    state(state="starting", dir=rd)
    before = set(os.listdir(os.path.join(SF, "battle_bench")))
    bench = subprocess.Popen(PY + [os.path.join(HERE, "sf_battle_bench.py"), "--bat", a.bat, "--rec", REC, "--label", "ctrllab_b",
                                   "--until-anchor", "1508:10", "--extra", str(int(a.minutes * 60 + 600)), "--anchor-timeout", "60"] + (["--kbm"] if a.kbm else [])
                             + sum((["--env", e] for e in a.env), []), stdout=open(os.path.join(rd, "bench.txt"), "w"), stderr=subprocess.STDOUT)
    try:
        brd = CA.wait_for(lambda: next((os.path.join(SF, "battle_bench", n) for n in os.listdir(os.path.join(SF, "battle_bench"))
                                        if n not in before and n.endswith("ctrllab_b")), None), 60)
        ev = CA.wait_for(lambda: CA.until_event(brd) if brd else None, 300, 1.0)
        if ev != "until": raise RuntimeError(f"replay did not reach the village ({ev})")
        g = DW.Game(); time.sleep(2); say(f"village reached, pos {g.pos()}")
        if a.battle:
            if not DW.walk(g, 9950, 14700, 60, 30, log=say) or not DW.walk_to_board(g, BOARD, log=say): raise RuntimeError("walk to the board failed")
            at_start = lambda: (lambda q: q if q and abs(q[0] - 6500) < 50 and abs(q[2] - 6500) < 50 else None)(g.pos())
            p = None
            for attempt in range(3):
                if attempt:
                    for _ in range(3): DW.pad_write(DW.SR.PS3["CIRCLE"], 3); time.sleep(0.6); DW.pad_write(0x10000, 2, 128, 128); time.sleep(0.4)
                    DW.walk_to_board(g, BOARD, log=say, tries=1)
                for i in range(6):
                    if at_start(): break
                    DW.pad_write(DW.SR.PS3["CROSS"], 3); time.sleep(0.15); DW.pad_write(0x10000, 2, 128, 128)
                    if CA.wait_for(at_start, 2.5 if i < 3 else 20): break
                p = CA.wait_for(at_start, 30 if attempt < 2 else 60)
                if p: break
            if not p: raise RuntimeError(f"battle start not reached ({g.pos()})")
            say(f"battle started at {p}")
        state(state="ready", dir=rd, pid=g.pid, battle=a.battle, pos=g.pos())
        say("READY: game held open; create 'stop' in the run dir to end")
        t0 = time.time()
        while time.time() - t0 < a.minutes * 60 and not os.path.exists(os.path.join(rd, "stop")):
            if bench.poll() is not None: say("bench ended (game closed?)"); break
            time.sleep(1)
    except Exception as ex:
        say(f"ERROR {type(ex).__name__}: {ex}"); state(state="error", dir=rd, error=str(ex))
    finally:
        try:
            pid = DW.our_game(); subprocess.run(["powershell", "-NoProfile", "-Command", f"Stop-Process -Id {pid} -Force"], capture_output=True)
        except SystemExit: pass
        try: bench.wait(timeout=120)
        except subprocess.TimeoutExpired: bench.kill()
        say("closed")

if __name__ == "__main__":
    main()
