"""sf_autowin.py -- SAUD automated fighter: accept the Noticeboard request and try to WIN it (sandbox save only).

  python sf_autowin.py [--bat PLAY_Strikeforce_NATIVE_N16.bat] [--save-dir DIR] [--minutes 12] [--quest-downs 0]
Loop: push toward a waypoint list (default: north through the gate toward the commander area), and whenever the player
stops moving, fight in place (4x SQUARE + TRIANGLE, CIRCLE musou every 4th round, R1 now and then), then try a side step.
Ends when the battle ends (player position leaves the battlefield / jumps > 3000, i.e. results or the village), the time
cap, or the game is gone. After the end it presses CROSS through the result screens for 90 s with screenshots, and copies
the sandbox savedata (the game's own saves) to battle_bench/<ts>_autowin/sandbox_savedata_after (the operator's save is
never used: sf_battle_bench always runs on a sandbox copy). Screenshots every 30 s.
"""
import argparse, datetime, math, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_quests as Q
CA = Q.CA; DW = Q.DW
WAYPOINTS = [(6500, 7600), (6500, 9500), (6500, 12000), (7500, 14000), (6500, 16000), (5500, 14000)]

def fight(rounds=3, k=0):
    for r in range(rounds):
        for _ in range(4): Q.press("SQUARE"); time.sleep(0.12)
        Q.press("TRIANGLE"); time.sleep(0.25)
        if (k + r) % 4 == 3: Q.press("CIRCLE", hold=10); time.sleep(1.2)   # musou

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--bat", default="PLAY_Strikeforce_NATIVE_N16.bat"); ap.add_argument("--save-dir", default="")
    ap.add_argument("--minutes", type=float, default=12); ap.add_argument("--quest-downs", type=int, default=0); a = ap.parse_args()
    Q.SAVE_DIR = a.save_dir
    rd = os.path.join(Q.SF, "battle_bench", datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "_autowin"); os.makedirs(rd)
    say = CA.log_to(open(os.path.join(rd, "run_log.txt"), "a", encoding="utf-8")); bench = None
    try:
        bench, brd, g = Q.start_to_board(a.bat, rd, "autowin", say)
        home = g.pos()
        Q.press("CROSS"); time.sleep(2.5); Q.press("CROSS"); time.sleep(2.0)
        for _ in range(a.quest_downs): Q.press("DOWN"); time.sleep(0.6)
        left = lambda: (lambda p: p if p and math.hypot(p[0] - home[0], p[2] - home[2]) > 1500 else None)(g.pos())
        for i in range(6):
            if left(): break
            Q.press("CROSS")
            if CA.wait_for(left, 2.5 if i < 3 else 20): break
        start = CA.wait_for(left, 60)
        if not start: say("battle did not start"); return
        time.sleep(3); start = g.pos(); say(f"battle started at {start}")
        t0 = time.time(); wp = 0; k = 0; nshot = 0; ended = None; last_far = start
        while time.time() - t0 < a.minutes * 60:
            p = g.pos()
            if not p: ended = "game gone"; break
            if math.hypot(p[0] - last_far[0], p[2] - last_far[2]) > 3000: ended = f"position jump to {p}"; break
            last_far = p
            if time.time() - t0 >= nshot * 30: Q.shot(os.path.join(rd, f"t{nshot*30:04d}.png")); nshot += 1
            tx, tz = WAYPOINTS[wp % len(WAYPOINTS)]
            if math.hypot(tx - p[0], tz - p[2]) < 300: wp += 1; say(f"waypoint {wp} reached at {p}"); continue
            moved = DW.walk(g, tx, tz, 300, 3.0, log=lambda s: None)     # short push; returns on block/timeout
            q = g.pos()
            if q and math.hypot(q[0] - p[0], q[2] - p[2]) < 150:          # blocked: enemies (or the gate) in the way
                fight(3, k); k += 1
                if k % 6 == 5:                                            # side step to get unstuck
                    sx, sy = DW.stick_for([90, 270][k % 2]); DW.pad_write(0x10000, 30, sx, sy); time.sleep(1.0)
                if k % 10 == 9: Q.press("R1"); time.sleep(0.3)
        say(f"fight loop ended: {ended or 'time cap'} after {time.time() - t0:.0f} s")
        for i in range(45):                                               # results / save prompts
            if not g.pos(): break
            Q.press("CROSS"); time.sleep(2.0)
            if i % 5 == 0: Q.shot(os.path.join(rd, f"after_{i:02d}.png"))
        say(f"final position {g.pos()}")
    finally:
        if bench: Q.close(bench)
        try:
            sbx = next(os.path.join(Q.SF, "battle_bench", n, "sandbox_gamedata") for n in sorted(os.listdir(os.path.join(Q.SF, "battle_bench")))[::-1]
                       if n.endswith("q_autowin"))
            shutil.copytree(os.path.join(sbx, "dev_hdd0", "home", "00000001", "savedata"), os.path.join(rd, "sandbox_savedata_after"))
            say(f"sandbox save copied from {sbx}")
        except Exception as ex:
            say(f"no sandbox copy: {ex}")

if __name__ == "__main__":
    main()
