"""sf_crowd_ab.py -- SAUD automated CROWD test: village -> Noticeboard -> "Bandit Trap" -> bandit mob, no human input.

  python sf_crowd_ab.py --bat PLAY_Strikeforce_NATIVE_N8.bat [--bat PLAY_..._N5.bat ...] [--fight 60] [--label x]

Per launcher (one game at a time, each started and closed by sf_battle_bench.py on a SANDBOX save):
  1. sf_battle_bench --until-anchor 1508:10 replays the operator recording 20261129-023453 only up to the village;
  2. ROUTE (closed loop, sf_devwalk): walk to the Noticeboard (10000, 13018) by live position, CROSS x3
     (text, select "Bandit Trap", Begin), wait for the battle start position (6500, ~4616, 6500), walk north into the
     mob (stops when blocked), then a fixed attack pattern (4x SQUARE + TRIANGLE) for --fight seconds;
  3. crowd stats from that run's frame log over the fight window (frames with >= 3000 draws): fps, dt p50/p95,
     draw path, render_frame and its parts; screenshots before/after the fight; the game is closed.
Writes battle_bench/<ts>_crowdab[_label]/crowd_ab.md. Verified route: 2026-11-29 08:05 (native_n8).
"""
import argparse, csv, datetime, json, os, statistics as S, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); T = os.path.abspath(os.path.join(HERE, "..", ".."))
SF = os.path.join(T, "sfauto"); LOGS = os.path.join(T, "play_logs"); PY = [sys.executable, "-I", "-B"]
REC = os.path.join(SF, "recordings", "20261129-023453"); BOARD = (10000, 13018)
sys.path.insert(0, HERE)
import sf_devwalk as DW

def log_to(fp):
    def say(s):
        line = time.strftime("%H:%M:%S ") + s; print(line, flush=True); fp.write(line + "\n"); fp.flush()
    return say

def wait_for(pred, timeout, step=0.5):
    t = time.time()
    while time.time() - t < timeout:
        v = pred()
        if v: return v
        time.sleep(step)
    return None

def until_event(rd):
    p = os.path.join(rd, "replay_events.jsonl")
    if not os.path.exists(p): return None
    for l in open(p, encoding="utf-8"):
        e = json.loads(l)
        if e["ev"] in ("until", "desync"): return e["ev"]
    return None

def crowd_stats(csvp, w0, w1):
    rows = [r for r in csv.DictReader(l for l in open(csvp, errors="replace") if not l.startswith("#"))]
    f = lambda r, k: float(r[k]) if r.get(k) not in (None, "") else 0.0
    W = [r for r in rows if w0 <= f(r, "wall_ms") <= w1]; C = [r for r in W if f(r, "draws") >= 3000]
    if len(C) < 10: return dict(frames=len(W), crowd=len(C))
    dts = sorted(f(r, "dt_ms") for r in C); q = lambda p: dts[min(len(dts) - 1, int(p * len(dts)))]
    out = dict(frames=len(W), crowd=len(C), crowd_fps=round(1000 / S.mean(dts), 1), p50=round(q(.5), 1), p95=round(q(.95), 1))
    for k in ("draws", "draw_ms", "rf_ms", "pre_ms", "srv_ms", "tex_ms", "pso_ms", "rec_ms", "fence_ms", "batches", "gpu_ms", "gpu_lag_ms"):
        out[k] = round(S.mean(f(r, k) for r in C), 2)   # gpu_* only in [sf-gputime] builds (0 otherwise)
    # the same over every frame with >= 2000 draws (flipcatch made true crowd frames ~2,700 draws: >= 3000 keeps few)
    C2 = [r for r in W if f(r, "draws") >= 2000]
    if len(C2) >= 10:
        d2 = sorted(f(r, "dt_ms") for r in C2); q2 = lambda p: d2[min(len(d2) - 1, int(p * len(d2)))]
        out.update(c2=len(C2), c2_fps=round(1000 / S.mean(d2), 1), c2_p95=round(q2(.95), 1),
                   c2_fence=round(S.mean(f(r, "fence_ms") for r in C2), 2), c2_gpu=round(S.mean(f(r, "gpu_ms") for r in C2), 2),
                   c2_batches=round(S.mean(f(r, "batches") for r in C2), 2))
    return out

def wall_ms():
    t = time.localtime(); return ((t.tm_hour * 60 + t.tm_min) * 60 + t.tm_sec) * 1000 + int((time.time() % 1) * 1000)

def village_stats(csvp, w0, w1):
    rows = [r for r in csv.DictReader(l for l in open(csvp, errors="replace") if not l.startswith("#"))]
    f = lambda r, k: float(r[k]) if r.get(k) not in (None, "") else 0.0
    W = [r for r in rows if w0 <= f(r, "wall_ms") <= w1]
    if len(W) < 10: return dict(v_frames=len(W))
    dts = sorted(f(r, "dt_ms") for r in W); q = lambda p: dts[min(len(dts) - 1, int(p * len(dts)))]
    return dict(v_frames=len(W), v_fps=round(1000 / S.mean(dts), 1), v_p95=round(q(.95), 1), v_draws=round(S.mean(f(r, "draws") for r in W)),
                v_draw_ms=round(S.mean(f(r, "draw_ms") for r in W), 2), v_rf_ms=round(S.mean(f(r, "rf_ms") for r in W), 2))

PROBE = False
PROBE_BTNS = ["SQUARE", "TRIANGLE", "CROSS", "CIRCLE", "L1", "R1", "L2", "R2", "L3", "R3", "SELECT", "UP", "DOWN", "LEFT", "RIGHT"]


def probe_buttons(g, shot, lg):
    """each button: tap (3 polls), hold 1.5 s, double tap; plus combos. Records displacement (x,z), height change (y) and
    screenshots, so the action of every button in battle is identified from evidence, not assumed."""
    M = DW.SR.PS3; out = []
    def measure(tag, mask, frames, taps=1, gap=0.12):
        p0 = g.pos(); ymax = p0[1] if p0 else 0; shot(f"probe_{tag}_a")
        for k in range(taps):
            DW.pad_write(mask, frames); t = time.time()
            while time.time() - t < frames / 30.0 + gap:
                q = g.pos(); ymax = max(ymax, q[1]) if q else ymax; time.sleep(0.03)
        DW.pad_write(0x10000, 2, 128, 128)
        t = time.time()
        while time.time() - t < 1.2:
            q = g.pos(); ymax = max(ymax, q[1]) if q else ymax; time.sleep(0.05)
        p1 = g.pos(); shot(f"probe_{tag}_b")
        d = ((p1[0] - p0[0]) ** 2 + (p1[2] - p0[2]) ** 2) ** 0.5 if p0 and p1 else None
        r = dict(test=tag, move=round(d, 1) if d is not None else None, rise=round(ymax - p0[1], 1) if p0 else None)
        lg(f"probe {tag}: {r}"); out.append(r); time.sleep(1.5)
    for b in PROBE_BTNS:
        m = M[b] if b in M else M.get(b.lower())
        if m is None: continue
        measure(b.lower() + "_tap", m, 3); measure(b.lower() + "_hold", m, 45); measure(b.lower() + "_double", m, 3, taps=2)
    measure("l1hold_square", M["L1"] | M["SQUARE"], 20)
    measure("square3_triangle", M["SQUARE"], 3, taps=3); measure("then_triangle", M["TRIANGLE"], 3)
    measure("start_pause", M["START"], 3); shot("probe_paused"); DW.pad_write(M["START"], 3); time.sleep(1.5)
    return out


def run_one(bat, fight, rd_parent, say, audio=False):
    # "PLAY_x.bat@K=V@K2=V2": same launcher with env switches (A/B of one exe, e.g. SF_N4_OFF=1)
    bat, *envs = bat.split("@")
    import re as _re   # labels become file names: keep KEY + a short value, drop paths (2026-11-29 PAD_FILE=C:\... broke it)
    label = os.path.splitext(os.path.basename(bat))[0].replace("PLAY_Strikeforce_", "").lower() + "".join(
        "_" + _re.sub(r"[^A-Za-z0-9]", "", e.split("=")[0] + ("" if any(c in e for c in "\\/:") else e.split("=", 1)[-1]))[:24] for e in envs).lower()
    if audio:   # the final mix as raw f32le stereo 48 kHz (cellAudio AUDIO_WAV; PS3_MUTE only silences the device)
        envs = envs + ["AUDIO_WAV=" + os.path.join(rd_parent, label + "_mix.f32")]
    before = set(os.listdir(os.path.join(SF, "battle_bench")))
    bench = subprocess.Popen(PY + [os.path.join(HERE, "sf_battle_bench.py"), "--bat", bat, "--rec", REC, "--label", "crowd_" + label,
                                   "--until-anchor", "1508:10", "--extra", "600", "--anchor-timeout", "60", "--prof-draws", "2000"] + sum((["--env", e] for e in envs), []),
                             stdout=open(os.path.join(rd_parent, label + "_bench.txt"), "w"), stderr=subprocess.STDOUT)
    rd = wait_for(lambda: next((os.path.join(SF, "battle_bench", n) for n in os.listdir(os.path.join(SF, "battle_bench"))
                                if n not in before and n.endswith("crowd_" + label)), None), 60)
    res = dict(launcher=bat)
    try:
        ev = wait_for(lambda: until_event(rd) if rd else None, 300, 1.0)
        if ev != "until": res["error"] = f"replay did not reach the village ({ev})"; return res
        g = DW.Game(); time.sleep(2)
        lg = lambda s: say(f"[{label}] {s}")
        if not DW.walk(g, 9950, 14700, 60, 30, log=lg) or not DW.walk_to_board(g, BOARD, log=lg):
            res["error"] = "walk to the Noticeboard failed"; return res
        # fixed-position village measurement: standing at the Noticeboard, same camera every run (open-loop runs ended in
        # different places, which made village A/Bs compare different scenes: n4b 1,077 vs 620 draws, 2026-11-29 09:05)
        time.sleep(3); vw0 = wall_ms(); time.sleep(15); vw1 = wall_ms()
        # board intro text -> request list -> prep screen ("Begin" highlighted) -> Begin: FOUR presses (route verified by
        # hand 08:05); keep pressing until the battle start appears (an extra press in battle is only an attack)
        at_start = lambda: (lambda q: q if q and abs(q[0] - 6500) < 50 and abs(q[2] - 6500) < 50 else None)(g.pos())
        # [2026-11-29] the board did not always open (n25 A/B: both runs stopped in front of it). Up to 3 attempts: back out
        # with CIRCLE, step toward the board, press the route again.
        p = None
        for attempt in range(3):
            if attempt:
                lg(f"battle start not reached (attempt {attempt}); backing out and stepping toward the board")
                for _ in range(3):
                    DW.pad_write(DW.SR.PS3["CIRCLE"], 3); time.sleep(0.6); DW.pad_write(0x10000, 2, 128, 128); time.sleep(0.4)
                DW.walk_to_board(g, BOARD, log=lg, tries=1)
                DW.pad_write(0x10000, 6, 128, 0); time.sleep(0.6); DW.pad_write(0x10000, 2, 128, 128); time.sleep(0.5)
            for i in range(6):
                if at_start(): break
                DW.pad_write(DW.SR.PS3["CROSS"], 3); time.sleep(0.15); DW.pad_write(0x10000, 2, 128, 128)
                if wait_for(at_start, 2.5 if i < 3 else 20): break
            p = wait_for(at_start, 30 if attempt < 2 else 60)
            if p: res["board_attempts"] = attempt + 1; break
        if not p: res["error"] = f"battle start not reached (pos {g.pos()})"; return res
        lg(f"battle started at {p}"); time.sleep(1)
        DW.walk(g, 6500, 20000, 100, 25, log=lg)     # north into the mob; returns when blocked by it
        shot = lambda n: subprocess.run(PY + [os.path.join(HERE, "sf_devwalk.py"), "shot", os.path.join(rd_parent, f"{label}_{n}.png")],
                                        capture_output=True, timeout=60)
        if PROBE:   # [2026-11-30] action discovery: what each PS3 button does in battle (position/height + screenshots)
            res["probe"] = probe_buttons(g, shot, lg); return res
        shot("fight0"); w0 = wall_ms(); t0 = time.time()
        while time.time() - t0 < fight:
            for _ in range(4): DW.pad_write(DW.SR.PS3["SQUARE"], 3); time.sleep(0.15); DW.pad_write(0x10000, 2, 128, 128); time.sleep(0.15)
            DW.pad_write(DW.SR.PS3["TRIANGLE"], 3); time.sleep(0.3)
        w1 = wall_ms(); shot("fight1")
        sess = open(os.path.join(rd, "run_log.txt"), encoding="utf-8").read().split("session ")[1].split()[0]
        res.update(session=sess, **village_stats(os.path.join(LOGS, sess + "_frames.csv"), vw0, vw1),
                   **crowd_stats(os.path.join(LOGS, sess + "_frames.csv"), w0, w1))
        return res
    finally:
        try:
            pid = DW.our_game(); subprocess.run(["powershell", "-NoProfile", "-Command", f"Stop-Process -Id {pid} -Force"], capture_output=True)
        except SystemExit: pass
        try: bench.wait(timeout=120)
        except subprocess.TimeoutExpired: bench.kill()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--bat", action="append", required=True)
    ap.add_argument("--fight", type=float, default=60.0); ap.add_argument("--label", default="")
    ap.add_argument("--probe", action="store_true", help="action discovery in battle instead of the fixed attack pattern")
    ap.add_argument("--audio-wav", action="store_true", help="dump each run's final audio mix (<label>_mix.f32) for sf_audio_check.py")
    a = ap.parse_args(); globals()["PROBE"] = a.probe
    rd = os.path.join(SF, "battle_bench", datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "_crowdab" + ("_" + a.label if a.label else ""))
    os.makedirs(rd); say = log_to(open(os.path.join(rd, "run_log.txt"), "a", encoding="utf-8"))
    results = []
    for bat in a.bat:
        for attempt in range(2):   # the open-loop part (title -> village) desyncs now and then: one retry
            say(f"run {bat}" + (" (retry)" if attempt else ""))
            try: r = run_one(bat, a.fight, rd, say, a.audio_wav)
            except Exception as ex: r = dict(launcher=bat.split("@")[0], error=f"tool exception {type(ex).__name__}: {ex}")   # the game was closed in run_one's finally
            say(json.dumps(r)); time.sleep(5)
            if "error" not in r: break
        results.append(r)
    keys = ["v_fps", "v_p95", "v_draws", "v_draw_ms", "v_rf_ms", "crowd", "crowd_fps", "p50", "p95", "draws", "draw_ms", "rf_ms", "pre_ms", "srv_ms", "tex_ms", "rec_ms",
            "fence_ms", "gpu_ms", "c2", "c2_fps", "c2_p95", "c2_fence", "c2_gpu", "c2_batches"]
    md = [f"# Automated crowd A/B {os.path.basename(rd)}", "", f"route: village -> Noticeboard -> Bandit Trap -> mob; fight {a.fight:.0f} s; "
          "v_* = 15 s standing at the Noticeboard (fixed camera); crowd = frames with >= 3000 draws in the fight window", "", "| launcher | " + " | ".join(keys) + " | note |", "|---" * (len(keys) + 2) + "|"]
    for r in results:
        md.append(f"| {os.path.basename(r['launcher'])} | " + " | ".join(str(r.get(k, "-")) for k in keys) + f" | {r.get('error', r.get('session', ''))} |")
    open(os.path.join(rd, "crowd_ab.md"), "w", encoding="utf-8").write("\n".join(md)); say("report " + os.path.join(rd, "crowd_ab.md"))
    print("\n".join(md))

if __name__ == "__main__":
    main()
