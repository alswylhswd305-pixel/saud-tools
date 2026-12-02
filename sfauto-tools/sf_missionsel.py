"""sf_missionsel.py -- SAUD Developer Mode mission selector (memory layer; OUR running test game only; sandbox save).

  python sf_missionsel.py probe --bat PLAY_Strikeforce_NATIVE_N16.bat
      replay -> village -> Noticeboard; guest-memory snapshots S0 (board, nothing open), S1 (request list, cursor on
      "Bandit Trap" = quest 49), S2 (prep screen after selecting it). Candidates = big-endian u8/u16/u32 cells that hold
      49 in S1 and S2 but not in S0. Writes candidates.json; the game is then closed.
  python sf_missionsel.py try --bat ... --cand candidates.json --quest Q [--quest Q2 ...] [--fight 60]
      for each Q: fresh game, open the list, select Bandit Trap, WRITE Q into every candidate cell (test process memory
      only, never a save file), press Begin, and report what loaded: start position, screenshots, asset ids, fps.
Quest numbers = index into the EBOOT quest-name table 0x8327E8 (145 entries; 0-47 story, 48 training, 49-144 requests,
duels, specials). Writes go to the test game's memory only (WriteProcessMemory on a process from sfauto/exe_copies).
"""
import argparse, ctypes, ctypes.wintypes as W, datetime, json, math, os, struct, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_quests as Q
import sf_devmem as DM
CA = Q.CA; DW = Q.DW; SF = Q.SF; LOGS = Q.LOGS
DM.k32.WriteProcessMemory.argtypes = [W.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
BANDIT = 49
LO, HI = 0x00010000, 0x40000000     # main memory + heaps (skip RSX local memory / IO maps)

def quest_names():
    sys.path.insert(0, HERE); import sf_explorer as E
    e = E.Elf(E.ELF); out = []
    for i in range(400):
        p = e.u32(0x8327E8 + 4 * i); s = e.cstr(p) if p else None
        if s is None: break
        out.append(s)
    return out

def cells(regs, val):
    """set of (addr, width) where a BE u8/u16/u32 equals val"""
    res = set(); b1 = bytes([val]); b2 = struct.pack(">H", val); b4 = struct.pack(">I", val)
    for ga, d in regs:
        if ga + len(d) <= LO or ga >= HI: continue
        for pat, w in ((b4, 4), (b2, 2)):
            i = d.find(pat)
            while i >= 0:
                if (ga + i) % w == 0: res.add((ga + i, w))
                i = d.find(pat, i + 1)
    return res

def u_at(regs, ga, w):
    for base, d in regs:
        if base <= ga and ga + w <= base + len(d):
            return int.from_bytes(d[ga - base:ga - base + w], "big")
    return None

def poke(pid, ga, w, val):
    h = DM.k32.OpenProcess(0x0008 | 0x0020 | 0x0010 | 0x0400, False, pid)
    if not h: raise RuntimeError("OpenProcess for write failed")
    vb = DM.find_vm(h); buf = ctypes.create_string_buffer(val.to_bytes(w, "big"), w); n = ctypes.c_size_t(0)
    ok = DM.k32.WriteProcessMemory(h, ctypes.c_void_p(vb + ga), buf, w, ctypes.byref(n)); DM.k32.CloseHandle(h)
    return bool(ok) and n.value == w

def open_list_select(say, lg):
    Q.press("CROSS"); time.sleep(2.5); Q.press("CROSS"); time.sleep(2.0)     # intro text -> request list (cursor on Bandit Trap)

def cmd_probe(a, rd, say):
    bench = None
    try:
        bench, brd, g = Q.start_to_board(a.bat, rd, "probe", say)
        pid = DW.our_game(); snap = lambda n: (DM.snap(pid, os.path.join(rd, n + ".snap")), DM.load(os.path.join(rd, n + ".snap"))[1])[1]
        S0 = snap("S0")
        open_list_select(say, say); Q.shot(os.path.join(rd, "S1.png")); S1 = snap("S1")
        Q.press("CROSS"); time.sleep(2.5); Q.shot(os.path.join(rd, "S2.png")); S2 = snap("S2")
        c1, c2 = cells(S1, BANDIT), cells(S2, BANDIT)
        cand = sorted(x for x in (c1 & c2) if u_at(S0, x[0], x[1]) != BANDIT)
        only2 = sorted(x for x in c2 - c1 if u_at(S0, x[0], x[1]) != BANDIT)
        say(f"candidates (49 in S1 and S2, not S0): {len(cand)}; new only at prep screen: {len(only2)}")
        json.dump(dict(both=cand, prep_only=only2), open(os.path.join(rd, "candidates.json"), "w"))
        for ga, w in cand[:60]: say(f"  both 0x{ga:08X} u{8*w}  S0={u_at(S0, ga, w)}")
        for ga, w in only2[:60]: say(f"  prep 0x{ga:08X} u{8*w}  S0={u_at(S0, ga, w)} S1={u_at(S1, ga, w)}")
    finally:
        if bench: Q.close(bench)

def cmd_try(a, rd, say):
    names = quest_names(); C = json.load(open(a.cand)); cand = [tuple(x) for x in C["both"] + C["prep_only"]]
    if a.only: cand = [c for c in cand if f"0x{c[0]:08X}" in a.only]
    res = []
    for qn in a.quest:
        label = f"q{qn:03d}"; r = dict(quest=qn, name=names[qn] if qn < len(names) else "?"); bench = None
        try:
            bench, brd, g = Q.start_to_board(a.bat, rd, label, say)
            sess = open(os.path.join(brd, "run_log.txt"), encoding="utf-8").read().split("session ")[1].split()[0]; r["session"] = sess
            open_list_select(say, say); pid = DW.our_game()
            if a.at == "list":                                                # write while the request list is open, then select
                ok = sum(poke(pid, ga, w, qn) for ga, w in cand); time.sleep(0.3); Q.shot(os.path.join(rd, f"{label}_list.png"))
                Q.press("CROSS"); time.sleep(2.5)
            else:
                Q.press("CROSS"); time.sleep(2.5)                              # -> prep screen ("Begin"), then write
                ok = sum(poke(pid, ga, w, qn) for ga, w in cand)
            r["poked"] = f"{ok}/{len(cand)}@{a.at}"
            time.sleep(0.5); Q.shot(os.path.join(rd, f"{label}_prep.png"))
            home = g.pos()
            left = lambda: (lambda p: p if p and math.hypot(p[0] - home[0], p[2] - home[2]) > 1500 else None)(g.pos())
            for i in range(6):
                if left(): break
                Q.press("CROSS")
                if CA.wait_for(left, 2.5 if i < 3 else 15): break
            p = CA.wait_for(left, 90)
            if not p: r["error"] = f"no stage start (pos {g.pos()})"; Q.shot(os.path.join(rd, f"{label}_nostart.png")); continue
            time.sleep(4); p = g.pos(); r["start"] = [round(v) for v in p]
            w0 = CA.wall_ms(); t0 = time.time(); k = 0
            while time.time() - t0 < a.fight:
                if not g.pos(): r["error"] = "game gone (crash?)"; break
                if time.time() - t0 >= k * 15: Q.shot(os.path.join(rd, f"{label}_t{k*15:03d}.png")); k += 1
                sx, sy = DW.stick_for([0, 90, 180, 270][k % 4]); DW.pad_write(0x10000, 30, sx, sy); time.sleep(1.0)
                for _ in range(3): Q.press("SQUARE"); time.sleep(0.15)
            r.update(Q.frame_stats(os.path.join(LOGS, sess + "_frames.csv"), w0, CA.wall_ms()))
        except Exception as ex:
            r["error"] = f"{type(ex).__name__}: {ex}"
        finally:
            if bench: Q.close(bench)
        say(json.dumps(r)); res.append(r); time.sleep(5)
    keys = ["name", "poked", "start", "frames", "fps", "p95", "worst", "slow100", "draws", "max_draws"]
    md = [f"# Mission selector {os.path.basename(rd)}", "", f"launcher {a.bat}; cells {len(cand)} from {a.cand}", "",
          "| quest | " + " | ".join(keys) + " | note |", "|---" * (len(keys) + 2) + "|"]
    for r in res: md.append(f"| {r['quest']} | " + " | ".join(str(r.get(k, "-")) for k in keys) + f" | {r.get('error', r.get('session', ''))} |")
    open(os.path.join(rd, "missions.md"), "w", encoding="utf-8").write("\n".join(md)); print("\n".join(md))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["probe", "try", "names"]); ap.add_argument("--bat", default="PLAY_Strikeforce_NATIVE_N16.bat")
    ap.add_argument("--cand"); ap.add_argument("--quest", type=int, action="append", default=[]); ap.add_argument("--fight", type=float, default=60)
    ap.add_argument("--at", choices=["list", "prep"], default="list", help="write while the request list is open (default) or at the prep screen")
    ap.add_argument("--only", action="append", default=[], help="restrict to these candidate addresses (0x%08X)"); ap.add_argument("--label", default="")
    ap.add_argument("--save-dir", default="", help="sandbox savedata folder (generated save)")
    a = ap.parse_args(); Q.SAVE_DIR = a.save_dir
    if a.mode == "names":
        for i, n in enumerate(quest_names()): print(i, n)
        return
    rd = os.path.join(SF, "battle_bench", datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "_msel_" + a.mode + ("_" + a.label if a.label else ""))
    os.makedirs(rd); say = CA.log_to(open(os.path.join(rd, "run_log.txt"), "a", encoding="utf-8"))
    (cmd_probe if a.mode == "probe" else cmd_try)(a, rd, say)

if __name__ == "__main__":
    main()
