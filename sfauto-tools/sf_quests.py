"""sf_quests.py -- SAUD automated quest access from the village Noticeboard (no human input; sandbox save).

  python sf_quests.py list  --bat PLAY_Strikeforce_NATIVE_N16.bat [--downs 14]
      replay to the village, walk to the Noticeboard, open the request list and screenshot it after every DOWN press
      (battle_bench/<ts>_questlist/list_dNN.png), then close the game. Use the shots to see which quests the save offers.
  python sf_quests.py run   --bat PLAY_Strikeforce_NATIVE_N16.bat --quest K [--quest K2 ...] [--fight 90]
      for each K (number of DOWN presses on the request list; 0 = first entry = "Bandit Trap"): fresh game, open the list,
      DOWN x K, accept (CROSS until the player leaves the village), then a generic fight (walk in a square + attack combo)
      for --fight s; per quest: entry position, fps / p95 / draws over the fight, stalls >= 100 ms, crash detection
      (game gone), screenshots every 15 s. Report battle_bench/<ts>_quests/quests.md.
Reuses sf_battle_bench (replay to the village, own game, sandbox save) and sf_devwalk (live position 0x8D3800).
"""
import argparse, csv, datetime, json, math, os, statistics as S, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_crowd_ab as CA
DW = CA.DW; SF = CA.SF; LOGS = CA.LOGS; PY = CA.PY; REC = CA.REC; BOARD = CA.BOARD
SAVE_DIR = ""   # set by --save-dir: generated sandbox savedata folder
GATEKEEPER = (10700, 12800)   # story quests ("Here, you can undertake quests related to the story"), sf_village_npcs 2026-11-29
NPC = BOARD     # --npc gate = the Gatekeeper

def press(btn, hold=3, after=0.15):
    DW.pad_write(DW.SR.PS3[btn], hold); time.sleep(after); DW.pad_write(0x10000, 2, 128, 128)

def down():
    """next list entry: the request list did not move on the D-pad DOWN bit (2026-11-29, 14 presses, same entry):
    push the left stick down and back, then also send the D-pad bit"""
    DW.pad_write(0x10000, 4, 128, 255); time.sleep(0.2); DW.pad_write(0x10000, 2, 128, 128); time.sleep(0.35)
    press("DOWN")

def shot(path):
    subprocess.run(PY + [os.path.join(HERE, "sf_devwalk.py"), "shot", path], capture_output=True, timeout=60)

def start_to_board(bat, rd_parent, label, say):
    """Launch via sf_battle_bench (replay to the village), walk to the Noticeboard. Returns (bench, rd, game) or raises."""
    bat, *envs = bat.split("@")
    before = set(os.listdir(os.path.join(SF, "battle_bench")))
    bench = subprocess.Popen(PY + [os.path.join(HERE, "sf_battle_bench.py"), "--bat", bat, "--rec", REC, "--label", "q_" + label,
                                   "--until-anchor", "1508:10", "--extra", "900", "--anchor-timeout", "60", "--prof-draws", "100000"]
                             + sum((["--env", e] for e in envs), []) + (["--save-dir", SAVE_DIR] if SAVE_DIR else []),
                             stdout=open(os.path.join(rd_parent, label + "_bench.txt"), "w"), stderr=subprocess.STDOUT)
    rd = CA.wait_for(lambda: next((os.path.join(SF, "battle_bench", n) for n in os.listdir(os.path.join(SF, "battle_bench"))
                                   if n not in before and n.endswith("q_" + label)), None), 60)
    ev = CA.wait_for(lambda: CA.until_event(rd) if rd else None, 300, 1.0)
    if ev != "until":
        close(bench)   # our own game and bench: never leave them running (2026-11-29 15:33 a failed run blocked the next one)
        raise RuntimeError(f"replay did not reach the village ({ev})")
    g = DW.Game(); time.sleep(2)
    lg = lambda s: say(f"[{label}] {s}")
    if not DW.walk(g, 9950, 14700, 60, 30, log=lg): close(bench); raise RuntimeError("walk to the plaza failed")
    if NPC == BOARD:
        if not DW.walk_to_board(g, BOARD, log=lg): close(bench); raise RuntimeError("walk to the Noticeboard failed")
    else:   # an NPC: the walk stops when the NPC blocks us; accept that if close enough
        DW.walk(g, NPC[0], NPC[1], 120, 30, log=lg); p = g.pos()
        if not p or ((p[0] - NPC[0]) ** 2 + (p[2] - NPC[1]) ** 2) ** 0.5 > 300: close(bench); raise RuntimeError(f"walk to NPC {NPC} failed at {p}")
    time.sleep(1.5)
    if LIVE_UNLOCK: say(f"[{label}] live unlock: {live_unlock(LIVE_UNLOCK)}")
    return bench, rd, g

# ---- SAUD Developer Mode: sandbox progression unlock in the LIVE tables of OUR test game (memory only, no file) ----
# Live progression = BSS copy of StorySet*.bin at 0x0085F900 + set*0x708 (TOC r2-0x1688; set 0 Wei, 1 Wu, 2 Shu,
# 3 Common, 4 Multi), 150 x 12 B steps, [7] AVAILABLE [8] CLEARED (sf_progress.py). The automated route plays a NEW GAME
# (slot 1), so the save file's own table copies are not used until the game saves.
LIVE_TABLE = 0x0085F900
LIVE_UNLOCK = ""   # e.g. "2:all" (Shu, every step available) or "2:ch3" (Shu, steps of chapters <= 3 available, earlier cleared)

def live_unlock(spec):
    import ctypes, sf_devmem as DM
    s, mode = spec.split(":"); s = int(s); pid = DW.our_game()
    h = DM.k32.OpenProcess(0x0008 | 0x0010 | 0x0020 | 0x0400, False, pid); vb = DM.find_vm(h); n = 0
    DM.k32.WriteProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    base = LIVE_TABLE + s * 0x708; buf = ctypes.create_string_buffer(1800); got = ctypes.c_size_t(0)
    DM.k32.ReadProcessMemory(h, ctypes.c_void_p(vb + base), buf, 1800, ctypes.byref(got)); t = bytearray(buf.raw)
    lim = int(mode[2:]) if mode.startswith("ch") else 99
    for k in range(150):
        r = t[12 * k:12 * k + 12]
        if r[0] == 255 or r[2] > lim: continue
        if not r[7]: t[12 * k + 7] = 1; n += 1
        if mode.startswith("ch") and r[2] < lim and not r[8]: t[12 * k + 8] = 1; n += 1
    w = ctypes.create_string_buffer(bytes(t), 1800); ok = DM.k32.WriteProcessMemory(h, ctypes.c_void_p(vb + base), w, 1800, ctypes.byref(got))
    DM.k32.CloseHandle(h)
    return f"set {s} {mode}: {n} flags, write {'ok' if ok else 'FAILED'}"

def close(bench):
    try:
        pid = DW.our_game(); subprocess.run(["powershell", "-NoProfile", "-Command", f"Stop-Process -Id {pid} -Force"], capture_output=True)
    except SystemExit: pass
    try: bench.wait(timeout=120)
    except subprocess.TimeoutExpired: bench.kill()

def cmd_list(a, rd, say):
    bench = None
    try:
        bench, brd, g = start_to_board(a.bat, rd, "list", say)
        shot(os.path.join(rd, "board0.png"))
        press("CROSS"); time.sleep(2.5); shot(os.path.join(rd, "board1.png"))
        press("CROSS"); time.sleep(2.5); shot(os.path.join(rd, "list_d00.png"))
        for k in range(1, a.downs + 1):
            down(); time.sleep(0.8); shot(os.path.join(rd, f"list_d{k:02d}.png"))
        say(f"list shots in {rd}")
    finally:
        if bench: close(bench)

def frame_stats(csvp, w0, w1):
    rows = [r for r in csv.DictReader(l for l in open(csvp, errors="replace") if not l.startswith("#"))]
    f = lambda r, k: float(r[k]) if r.get(k) not in (None, "") else 0.0
    W = [r for r in rows if w0 <= f(r, "wall_ms") <= w1]
    if len(W) < 10: return dict(frames=len(W))
    d = sorted(f(r, "dt_ms") for r in W); q = lambda p: d[min(len(d) - 1, int(p * len(d)))]
    return dict(frames=len(W), fps=round(1000 / S.mean(d), 1), p50=round(q(.5), 1), p95=round(q(.95), 1), p99=round(q(.99), 1),
                worst=round(d[-1], 1), draws=round(S.mean(f(r, "draws") for r in W)), max_draws=int(max(f(r, "draws") for r in W)),
                slow100=sum(1 for x in d if x >= 100), gpu_ms=round(S.mean(f(r, "gpu_ms") for r in W), 2))

def run_quest(a, k, rd, say):
    label = f"quest{k:02d}"; res = dict(quest=k); bench = None
    try:
        bench, brd, g = start_to_board(a.bat, rd, label, say)
        lg = lambda s: say(f"[{label}] {s}")
        press("CROSS"); time.sleep(2.5); press("CROSS"); time.sleep(2.0)     # intro text -> request list
        for _ in range(k): down(); time.sleep(0.3)
        shot(os.path.join(rd, f"{label}_list.png"))
        home = g.pos()
        left = lambda: (lambda q: q if q and math.hypot(q[0] - home[0], q[2] - home[2]) > 1500 else None)(g.pos())
        for i in range(8):                                                     # select -> prep screen -> Begin
            if left(): break
            press("CROSS")
            if CA.wait_for(left, 2.5 if i < 4 else 15): break
        p = CA.wait_for(left, 60)
        if not p: res["error"] = f"quest did not start (pos {g.pos()})"; shot(os.path.join(rd, f"{label}_nostart.png")); return res
        time.sleep(3); p = g.pos(); res["start"] = [round(p[0]), round(p[1]), round(p[2])]; lg(f"quest started at {p}")
        sess = open(os.path.join(brd, "run_log.txt"), encoding="utf-8").read().split("session ")[1].split()[0]
        res["session"] = sess
        w0 = CA.wall_ms(); t0 = time.time(); leg = 0; nshot = 0
        while time.time() - t0 < a.fight:
            if not g.pos(): res["error"] = "game gone (crash?)"; break
            q = g.pos(); ang = [0, 90, 180, 270][leg % 4]; leg += 1          # walk a 4-leg square, attacking at each corner
            sx, sy = DW.stick_for(ang); DW.pad_write(0x10000, 45, sx, sy); time.sleep(1.6)
            for _ in range(4): press("SQUARE"); time.sleep(0.15)
            press("TRIANGLE"); time.sleep(0.3)
            if time.time() - t0 >= nshot * 15: shot(os.path.join(rd, f"{label}_t{nshot * 15:03d}.png")); nshot += 1
        w1 = CA.wall_ms()
        res.update(frame_stats(os.path.join(LOGS, sess + "_frames.csv"), w0, w1))
        return res
    except Exception as ex:
        res["error"] = f"{type(ex).__name__}: {ex}"; return res
    finally:
        if bench: close(bench)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["list", "run"]); ap.add_argument("--bat", required=True)
    ap.add_argument("--downs", type=int, default=14); ap.add_argument("--quest", type=int, action="append", default=[])
    ap.add_argument("--fight", type=float, default=90.0); ap.add_argument("--label", default="")
    ap.add_argument("--save-dir", default="", help="sandbox savedata folder (generated save) instead of the recording's own")
    ap.add_argument("--live-unlock", default="", help="Developer Mode: SET:all or SET:chN written into the live progression table (2 = Shu)")
    ap.add_argument("--npc", choices=["board", "gate"], default="board", help="board = Noticeboard requests, gate = Gatekeeper story quests")
    a = ap.parse_args()
    global SAVE_DIR, NPC, LIVE_UNLOCK; SAVE_DIR = a.save_dir; LIVE_UNLOCK = a.live_unlock; NPC = GATEKEEPER if a.npc == "gate" else BOARD
    rd = os.path.join(SF, "battle_bench", datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + ("_questlist" if a.mode == "list" else "_quests")
                      + ("_" + a.label if a.label else ""))
    os.makedirs(rd); say = CA.log_to(open(os.path.join(rd, "run_log.txt"), "a", encoding="utf-8"))
    if a.mode == "list": cmd_list(a, rd, say); return
    res = []
    for k in a.quest:
        say(f"quest {k}"); r = run_quest(a, k, rd, say); say(json.dumps(r)); res.append(r); time.sleep(5)
    keys = ["start", "frames", "fps", "p50", "p95", "p99", "worst", "slow100", "draws", "max_draws", "gpu_ms"]
    md = [f"# Automated quests {os.path.basename(rd)}", "", f"launcher {a.bat}; generic fight {a.fight:.0f} s (square walk + attacks); "
          "quest K = K DOWN presses on the Noticeboard request list; shots: <quest>_list.png, <quest>_tNNN.png", "",
          "| quest | " + " | ".join(keys) + " | note |", "|---" * (len(keys) + 2) + "|"]
    for r in res: md.append(f"| {r['quest']} | " + " | ".join(str(r.get(k, "-")) for k in keys) + f" | {r.get('error', r.get('session', ''))} |")
    open(os.path.join(rd, "quests.md"), "w", encoding="utf-8").write("\n".join(md)); print("\n".join(md))

if __name__ == "__main__":
    main()
