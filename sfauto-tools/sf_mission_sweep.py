"""sf_mission_sweep.py -- SAUD Developer Mode mission selector + automated mission sweep (sandbox; our test game only).

Direct mission selection through the game's own data path: the Noticeboard lists the AVAILABLE request steps of the live
progression table (BSS 0x0085F900 + set*0x708, 12-byte steps, quest id u16 at +4; Shu = set 2; step 3 = the first
request, "Bandit Trap" in a new game). Developer Mode rewrites step 3's quest id in memory to the quest under test, so
entry 0 of the board is that quest and the game loads it through its normal mission initialisation. The selected id
is read back at the prep screen from the scene block 0x00821F40 (49 for Bandit Trap, verified 2026-11-29) -- every
result row is identified by the game's own state, not by the menu position.

  python sf_mission_sweep.py --quest 0 --quest 1 ... [--range 0:145] [--fight 60] [--bat PLAY_Strikeforce_NATIVE_N19.bat]
Per quest: fresh game (replay -> village, sandbox save), patch, Noticeboard -> select -> read id -> Begin -> wait for the
stage (position jump) -> generic fight (walk square + attacks) for --fight s with screenshots every 20 s -> close.
Row: requested id, id the game selected, name, start position, fps/p95/worst/stalls, interpreter sites ([spu-smc] NEW site,
BRANCH-TO-0, [spu-interp]), crash. Report: battle_bench/<ts>_sweep/sweep.md (+ sweep.jsonl appended as it runs).
"""
import argparse, ctypes, datetime, json, math, os, re, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_quests as Q
import sf_devmem as DM
CA = Q.CA; DW = Q.DW
LIVE = 0x0085F900; SCENE_QUEST = 0x00821F40

def names():
    import sf_explorer as E
    e = E.Elf(E.ELF); out = []
    for i in range(400):
        p = e.u32(0x8327E8 + 4 * i); s = e.cstr(p) if p else None
        if s is None: break
        out.append(s)
    return out

def mem(pid):
    h = DM.k32.OpenProcess(0x0008 | 0x0010 | 0x0020 | 0x0400, False, pid); vb = DM.find_vm(h); return h, vb

def wr(h, vb, ga, data):
    DM.k32.WriteProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    b = ctypes.create_string_buffer(data, len(data)); n = ctypes.c_size_t(0)
    return DM.k32.WriteProcessMemory(h, ctypes.c_void_p(vb + ga), b, len(data), ctypes.byref(n)) and n.value == len(data)

def rd(h, vb, ga, n):
    b = ctypes.create_string_buffer(n); got = ctypes.c_size_t(0)
    DM.k32.ReadProcessMemory(h, ctypes.c_void_p(vb + ga), b, n, ctypes.byref(got)); return b.raw[:got.value]

def interp_sites(stderr):
    if not os.path.exists(stderr): return dict(log="missing")
    t = open(stderr, encoding="latin1", errors="replace").read()
    return dict(smc_new=len(re.findall(r"\[spu-smc\] NEW site", t)), smc_any=t.count("[spu-smc]"), bt0=t.count("BRANCH-TO-0"),
                interp_stats=t.count("[spu-interp]"), sites=re.findall(r"\[spu-smc\] NEW site #\d+ img=(\d+) entry=(0x[0-9A-F]+)", t)[:6])

def screen_changed(a_png, b_png, thr=12.0):
    """mean absolute difference (0-255, grey, 320x180) between two screenshots; a menu overlay changes it a lot,
    the idle village view (same camera) very little. Missing screenshot -> False (retry)."""
    try:
        from PIL import Image, ImageChops, ImageStat
        a = Image.open(a_png).convert("L").resize((320, 180)); b = Image.open(b_png).convert("L").resize((320, 180))
        return ImageStat.Stat(ImageChops.difference(a, b)).mean[0] > thr
    except Exception:
        return False


def run(a, q, N, rd_, say):
    label = f"q{q:03d}"; r = dict(quest=q, name=N[q] if q < len(N) else "?"); bench = None
    try:
        bench, brd, g = Q.start_to_board(a.bat, rd_, label, say)
        sess = open(os.path.join(brd, "run_log.txt"), encoding="utf-8").read().split("session ")[1].split()[0]; r["session"] = sess
        h, vb = mem(DW.our_game())
        step = LIVE + a.set * 0x708 + 12 * a.step
        old = rd(h, vb, step, 12); r["step_before"] = old.hex()
        ok = wr(h, vb, step + 4, struct.pack(">H", q)) and wr(h, vb, step + 7, b"\x01")
        r["patched"] = bool(ok)
        # [2026-11-29] the board did not always open on the first press (17/29 story quests "selected 302" = nothing
        # selected: screenshots showed the player still in front of the board). Confirm the menu opened by comparing the
        # screen with the village view; if not, step toward the board and retry (max 4 tries).
        base = os.path.join(rd_, f"{label}_village.png"); Q.shot(base)
        for attempt in range(4):
            Q.press("CROSS"); time.sleep(2.5); Q.press("CROSS"); time.sleep(2.0)   # board intro -> list (entry 0 = patched step)
            Q.shot(os.path.join(rd_, f"{label}_list.png"))
            if screen_changed(base, os.path.join(rd_, f"{label}_list.png")): r["board_tries"] = attempt + 1; break
            say(f"[{label}] board did not open (try {attempt + 1}); stepping toward it")
            for _ in range(2): Q.press("CIRCLE"); time.sleep(0.5)   # close anything half-open
            DW.walk_to_board(g, Q.BOARD, log=lambda m: say(f"[{label}] {m}"), tries=1)   # [2026-11-30] re-approach (a blind step walked past the board)
            time.sleep(1.0); Q.shot(base)   # fresh baseline: camera movement alone must not count as "menu opened"
        else:
            r["error"] = "Noticeboard menu did not open after 4 tries"; return r
        Q.press("CROSS"); time.sleep(2.5)                                            # select -> prep screen
        sel = rd(h, vb, SCENE_QUEST, 4); r["selected"] = struct.unpack(">I", sel)[0] if len(sel) == 4 else None
        Q.shot(os.path.join(rd_, f"{label}_prep.png"))
        if r["selected"] != q: r["error"] = f"game selected {r['selected']} not {q}"
        home = g.pos()
        # left the village = far from the board, or (2026-11-29, quest 26 Lu Bu at the Great Wall) x = z = 0: that stage keeps
        # the player elsewhere, the village slot reads (0, y, 0) once the stage runs -- running, position unknown
        left = lambda: (lambda p: p if p and (math.hypot(p[0] - home[0], p[2] - home[2]) > 1500 or (p[0] == 0.0 and p[2] == 0.0)) else None)(g.pos())
        for i in range(6):
            if left(): break
            Q.press("CROSS")
            if CA.wait_for(left, 2.5 if i < 3 else 20): break
        p = CA.wait_for(left, 120)
        if not p:
            r["error"] = (r.get("error", "") + f"; stage did not start (pos {g.pos()})").strip("; "); Q.shot(os.path.join(rd_, f"{label}_nostart.png")); return r
        time.sleep(4); p = g.pos(); r["start"] = [round(v) for v in p]
        w0 = CA.wall_ms(); t0 = time.time(); k = 0; leg = 0
        while time.time() - t0 < a.fight:
            if not g.pos(): r["crash"] = True; r["error"] = "game gone during the fight"; break
            if time.time() - t0 >= k * 20: Q.shot(os.path.join(rd_, f"{label}_t{k * 20:03d}.png")); k += 1
            sx, sy = DW.stick_for([0, 90, 180, 270][leg % 4]); leg += 1; DW.pad_write(0x10000, 36, sx, sy); time.sleep(1.3)
            for _ in range(4): Q.press("SQUARE"); time.sleep(0.12)
            Q.press("TRIANGLE"); time.sleep(0.25)
        r.update(Q.frame_stats(os.path.join(Q.LOGS, sess + "_frames.csv"), w0, CA.wall_ms()))
        return r
    except Exception as ex:
        r["error"] = f"{type(ex).__name__}: {ex}"; return r
    finally:
        if bench: Q.close(bench)
        if r.get("session"): r.update(interp_sites(os.path.join(Q.LOGS, r["session"] + "_stderr.log")))

def passed_quests(bat):
    """quests with a PASS row (same thresholds as saud pipeline gate) in any earlier sweep of the same build."""
    import glob
    sys.path.insert(0, os.path.join(Q.SF, "..", "SAUD_Universal_Recomp"))
    from saud.pipeline import judge
    build = re.sub(r"^PLAY_Strikeforce_|\.bat$", "", os.path.basename(bat)).lower()   # NATIVE_N22 -> native_n22
    out = set()
    for p in glob.glob(os.path.join(Q.SF, "battle_bench", "*_sweep*", "sweep.jsonl")):
        for l in open(p, encoding="utf-8"):
            try: r = json.loads(l)
            except ValueError: continue
            if (r.get("session") or "").lower().startswith(build + "_") and judge(r) == ([], None): out.add(r["quest"])
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--bat", default="PLAY_Strikeforce_NATIVE_N19.bat"); ap.add_argument("--quest", type=int, action="append", default=[])
    ap.add_argument("--range", default=""); ap.add_argument("--fight", type=float, default=60); ap.add_argument("--set", type=int, default=2); ap.add_argument("--step", type=int, default=3)
    ap.add_argument("--label", default="")
    ap.add_argument("--skip-passed", action="store_true", help="skip quests that already PASSED on the same build (saud pipeline judge)")
    a = ap.parse_args()
    qs = list(a.quest) + (list(range(*[int(x) for x in a.range.split(":")])) if a.range else [])
    if a.skip_passed:
        done = passed_quests(a.bat.split("@")[0])
        skipped = [q for q in qs if q in done]; qs = [q for q in qs if q not in done]
        print(f"[skip-passed] {len(skipped)} quest(s) already passed on this build: {skipped}", flush=True)
    N = names(); rd_ = os.path.join(Q.SF, "battle_bench", datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "_sweep" + ("_" + a.label if a.label else "")); os.makedirs(rd_)
    say = CA.log_to(open(os.path.join(rd_, "run_log.txt"), "a", encoding="utf-8")); rows = []
    for q in qs:
        say(f"quest {q} {N[q] if q < len(N) else ''}"); r = run(a, q, N, rd_, say); rows.append(r); say(json.dumps(r))
        open(os.path.join(rd_, "sweep.jsonl"), "a").write(json.dumps(r) + "\n")
        for _ in range(3):   # one retry when the replay to the village desynced (open-loop part of the route)
            if "replay did not reach the village" not in r.get("error", ""): break
            say("retry"); r = run(a, q, N, rd_, say); rows[-1] = r; open(os.path.join(rd_, "sweep.jsonl"), "a").write(json.dumps(r) + "\n")
        time.sleep(4)
    keys = ["name", "selected", "start", "fps", "p95", "worst", "slow100", "draws", "max_draws", "smc_new", "bt0", "interp_stats"]
    md = [f"# Mission sweep {os.path.basename(rd_)}", "", f"launcher {a.bat}; Developer Mode: live step {a.set}:{a.step} quest id patched; "
          f"generic fight {a.fight:.0f} s. selected = quest id the game itself chose (scene block 0x821F40).", "",
          "| quest | " + " | ".join(keys) + " | note |", "|---" * (len(keys) + 2) + "|"]
    for r in rows: md.append(f"| {r['quest']} | " + " | ".join(str(r.get(k, "-")) for k in keys) + f" | {r.get('error', r.get('session', ''))} |")
    open(os.path.join(rd_, "sweep.md"), "w", encoding="utf-8").write("\n".join(md)); print("\n".join(md))

if __name__ == "__main__":
    main()
