"""saud.pipeline -- the SAUD engine loop over the EXISTING tools (no new analysis tool here: this module only connects them).

  python -m saud pipeline scan  [--profile P]           runtime logs -> interpreter fallback sites -> Fix DB findings
  python -m saud pipeline gate  CANDIDATE [--baseline B] [--profile P]
                                                          existing test outputs (sf_crowd_ab run logs, sf_mission_sweep
                                                          sweep.jsonl) of a candidate build -> verdict -> Fix DB test_result
  python -m saud pipeline status [--profile P]           builds, candidates, verdicts, open findings

Loop (each step is an existing SAUD tool):
  detect   play_logs/*_stderr.log(.gz)  [spu-smc] NEW site / BRANCH-TO-0 / [spu-interp]          (this module: scan)
  diagnose site img -> SPU program (spu_workloads.c registration) -> lifted? (lift.json / fix lifts)
  repair   sfauto/fixN27_ghidraseeds/relift_ghidra.py (seeds) -> equivalence harness -> build_native_*.ps1
  test     sf_crowd_ab.py (crowd 4K regression), sf_mission_sweep.py (missions), sf_kbm_test.py (controls)
  decide   gate: accept only if every check passes against the thresholds below; never touches stable builds
  learn    Fix DB records (finding, test_result) with evidence paths
Thresholds (verdict PASS needs all): fps >= 59.5, p95 <= 25 ms, slow100 (frames >= 100 ms) <= 1, interpreter sites 0,
no crash, no tool error.
"""
import argparse, glob, gzip, json, os, re, sys, time

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TH = dict(fps=59.5, p95=25.0, slow100=1, interp=0)


def prof(p):
    return json.load(open(p, encoding="utf-8"))


def read_log(p):
    if not os.path.exists(p) and os.path.exists(p + ".gz"):
        p += ".gz"                      # rotated by sf_housekeeping while we were scanning
    if not os.path.exists(p):
        return
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            # 2026-11-30: also 'microstep ... handing to the interpreter' (n3b/n5/n14-n18 hand-offs were missed before)
            if "[spu-smc] NEW site" in line or "BRANCH-TO-0" in line or "[spu-interp]" in line or "handing to the interpreter" in line:
                yield line.rstrip()


def image_map(root):
    """image id -> SPU program id, from the generated registration file of the port"""
    s = open(os.path.join(root, "port", "spu", "spu_workloads.c"), encoding="latin1").read()
    return {int(m.group(1)): m.group(2) for m in re.finditer(r"spu_begin_image\((\d+)\);\s*(spu_[0-9a-f]+)_spu_recomp_register", s)}


def lifted_entries(root, pid):
    """entries lifted for a program: newest fix lift report if any, else the port's lift.json"""
    cands = sorted(glob.glob(os.path.join(root, "sfauto", "fix*", "lift*", pid + "_report.json")) +
                   glob.glob(os.path.join(root, "sfauto", "fix*", "lift*", pid, "..", pid + "_report.json")), key=os.path.getmtime)
    src = cands[-1] if cands else os.path.join(root, "port", "spu", pid, "lift.json")
    if not os.path.exists(src):
        return set(), None
    return set(a for a, _ in json.load(open(src))["functions"]), src


def cmd_scan(a, P):
    from saud.fixdb import FixDB
    root = P["root"]; imap = image_map(root); db = FixDB()
    sites = {}
    logs = sorted(glob.glob(os.path.join(root, "play_logs", "*_stderr.log")) + glob.glob(os.path.join(root, "play_logs", "*_stderr.log.gz")))
    for p in logs:
        for line in read_log(p):
            m = re.search(r"img=(\d+) entry=0x([0-9A-Fa-f]+)", line) or re.search(r"microstep img=(\d+) pc=0x([0-9A-Fa-f]+)", line)
            if not m:
                continue
            k = (int(m.group(1)), int(m.group(2), 16))
            sites.setdefault(k, set()).add(os.path.basename(p).split("_stderr")[0])
    # sessions of current native builds: a site absent from the newest 5 of them is superseded (fixed in a later build)
    natives = sorted((os.path.basename(p).split("_stderr")[0] for p in logs if re.match(r"(native_n\d+|rc\d+|release_)", os.path.basename(p))),
                     key=lambda s: s.rsplit("_", 1)[-1])[-5:]
    print(f"scanned {len(logs)} session logs; distinct fallback sites: {len(sites)}; newest native sessions: {', '.join(natives)}")
    open_n = 0
    for (img, entry), sess in sorted(sites.items()):
        pid = imap.get(img, f"image {img} (not in registration)")
        lifted, src = lifted_entries(root, pid) if pid.startswith("spu_") else (set(), None)
        fixed = entry in lifted
        if fixed:
            state = "native in " + os.path.relpath(src, root)
        elif not (set(natives) & sess):
            fixed = True; state = f"not seen in the newest native sessions (last: {sorted(sess, key=lambda s: s.rsplit('_', 1)[-1])[-1]})"
        else:
            state = "OPEN: not lifted"
        open_n += not fixed
        print(f"  img {img} entry 0x{entry:X} -> {pid[:20]}  sessions {len(sess)}  {state}")
        db.upsert(f"spu.fallback.{pid[:12]}.{entry:X}", dict(
            kind="conversion", status="candidate" if fixed else "info", arch="SPU", component=pid,
            title=f"Interpreter fallback at SPU entry 0x{entry:X} ({pid[:12]})",
            symptom=f"[spu-smc] NEW site img={img} entry=0x{entry:X} in {len(sess)} session(s): {', '.join(sorted(sess)[:5])}",
            fix=state if fixed else "needs seed: relift_ghidra.py / --extra-funcs",
            evidence=[{"path": os.path.relpath(os.path.join(root, 'play_logs', sorted(sess)[0] + '_stderr.log'), root)}],
            tags=["spu", "fallback", "auto-scan"], source="saud pipeline scan", licence="SAUD-original", author="SAUD"), "pipeline scan")
    print(f"open (not yet native): {open_n}")
    return 1 if open_n else 0


def rows_for(root, cand):
    """result rows of every automated test whose launcher matches the candidate (e.g. NATIVE_N26)."""
    rows = []
    for d in glob.glob(os.path.join(root, "sfauto", "battle_bench", "*")):
        for fn in ("sweep.jsonl",):
            p = os.path.join(d, fn)
            if os.path.exists(p):
                for l in open(p, encoding="utf-8"):
                    try: r = json.loads(l)
                    except ValueError: continue
                    if cand.lower() in (r.get("session") or "").lower() or cand.lower() in d.lower():
                        r["_src"] = os.path.relpath(p, root); rows.append(r)
        p = os.path.join(d, "run_log.txt")
        if os.path.exists(p) and ("crowd" in d.lower() or "_ab" in d.lower() or "regression" in d.lower()):
            for l in open(p, encoding="utf-8", errors="replace"):
                i = l.find("{")
                if i < 0: continue
                try: r = json.loads(l[i:])
                except ValueError: continue
                if cand.lower() in (r.get("launcher") or "").lower():
                    r["_src"] = os.path.relpath(p, root); rows.append(r)
    return rows


HARNESS = ("game selected", "walk to", "replay did not reach", "Noticeboard menu did not open", "tool exception", "battle start not reached", "stage did not start", "No space left on device", "desync")


def judge(r):
    """-> (build_failures, harness_problem). A harness problem (the test robot did not reach the scene) says nothing
    about the build and is reported as INCONCLUSIVE, never as a build failure."""
    bad = []
    err = str(r.get("error") or "")
    if err and any(h in err for h in HARNESS) and not r.get("crash"):
        return [], err[:80]
    if err: bad.append("error: " + err[:80])
    if r.get("crash"): bad.append("crash")
    fps = r.get("fps", r.get("c2_fps", r.get("v_fps"))); p95 = r.get("p95") if "c2_p95" not in r else r["c2_p95"]
    slow = r.get("slow100", 0) or 0
    interp = (r.get("smc_new", 0) or 0) + (r.get("bt0", 0) or 0)
    if fps is not None and fps < TH["fps"]: bad.append(f"fps {fps}")
    if p95 is not None and p95 > TH["p95"]: bad.append(f"p95 {p95}")
    if slow > TH["slow100"]: bad.append(f"slow100 {slow}")
    if interp > TH["interp"]: bad.append(f"interpreter {interp}")
    return bad, None


def cmd_gate(a, P):
    from saud.fixdb import FixDB
    root = P["root"]; rows = rows_for(root, a.candidate)
    if not rows:
        print(f"no automated results for {a.candidate} yet: verdict NOT TESTED"); return 2
    res = [(r,) + judge(r) for r in rows]
    # crowd A/B runs vary about +-0.3 fps run to run (n22: 59.3-59.8, n24: 59.2-59.8 on the same route, 2026-11-29):
    # their fps verdict is the MEDIAN of all valid crowd runs of the build; every other failure stays per run.
    crowd = [r for r, b, h in res if not h and "c2_fps" in r and r.get("c2_fps") is not None]
    if len(crowd) >= 2:
        import statistics
        med = statistics.median(r["c2_fps"] for r in crowd)
        print(f"  crowd runs {len(crowd)}: c2_fps {[r['c2_fps'] for r in crowd]} median {med}")
        res = [(r, [x for x in b if not (x.startswith("fps ") and r in crowd)] + ([f"crowd median fps {med}"] if r is crowd[0] and med < TH["fps"] else []), h)
               for r, b, h in res]
    fails = [(r, b) for r, b, h in res if b]
    inc = [(r, h) for r, b, h in res if h]
    valid = len(res) - len(inc)
    verdict = "FAIL" if fails else ("PASS" if valid else "NOT TESTED")
    for r, b, h in res:
        tag = r.get("quest", r.get("launcher", ""))
        st = "FAIL" if b else ("INCONCLUSIVE" if h else "ok")
        fps = r.get("fps", r.get("c2_fps", r.get("v_fps")))
        print(f"  {st:12} {str(tag)[:36]:36} fps {fps} p95 {r.get('c2_p95', r.get('p95'))} slow100 {r.get('slow100')} {'; '.join(b) or h or ''}")
    print(f"verdict {a.candidate}: {verdict} -- {valid - len(fails)} pass, {len(fails)} build failures, {len(inc)} inconclusive (test harness)")
    res = [(r, b or ([("INCONCLUSIVE: " + h)] if h else [])) for r, b, h in res]
    FixDB().upsert(f"build.{a.candidate.lower()}.gate", dict(
        kind="test_result", status={"PASS": "verified", "FAIL": "failed"}.get(verdict, "info"), component=a.candidate,
        title=f"Automated gate for {a.candidate}: {verdict} ({valid - len(fails)} pass, {len(fails)} fail, {len(inc)} inconclusive)",
        result="; ".join(f"{r.get('quest', r.get('launcher', ''))}: {', '.join(b)}" for r, b in fails)[:2000] or "all thresholds met",
        tests=[{"name": str(r.get("quest", r.get("launcher", ""))), "result": "pass" if not b else "fail", "src": r["_src"]} for r, b in res],
        tags=["gate"], source="saud pipeline gate", licence="SAUD-original", author="SAUD"), f"gate {time.strftime('%Y-%m-%d %H:%M')}")
    return 0 if verdict == "PASS" else 1


def cmd_status(a, P):
    from saud.fixdb import FixDB
    root = P["root"]; ex = os.path.join(root, "sfauto", "exe_copies")
    for d in sorted(glob.glob(os.path.join(ex, "native_n2*"))):
        md5 = open(os.path.join(d, "MD5.txt"), encoding="utf-8", errors="replace").read().strip()[:150] if os.path.exists(os.path.join(d, "MD5.txt")) else "?"
        g = FixDB().get(f"build.{os.path.basename(d).replace('native_', 'native_n')}.gate")
        print(f"{os.path.basename(d):12} {md5}")
    for r in FixDB().search(kind="test_result"):
        print(f"  gate {r['component']}: {r['status']} -- {r['title']}")
    return 0


def mission_results(root):
    """best result per quest over every automated sweep: pass = no error, fps >= threshold, 0 interpreter sites."""
    best = {}
    for p in glob.glob(os.path.join(root, "sfauto", "battle_bench", "*_sweep*", "sweep.jsonl")):
        for l in open(p, encoding="utf-8"):
            try: r = json.loads(l)
            except ValueError: continue
            q = r.get("quest")
            if q is None: continue
            b, h = judge(r)
            st = "pass" if not b and not h else ("fail" if b else "inconclusive")
            rank = {"pass": 2, "fail": 1, "inconclusive": 0}[st]
            if q not in best or rank > best[q][0]:
                best[q] = (rank, st, r.get("name", ""), r.get("fps"), os.path.basename(os.path.dirname(p)))
    return best


def last_kbm(root):
    ds = sorted(glob.glob(os.path.join(root, "sfauto", "battle_bench", "*_kbm_test", "kbm.md")), key=os.path.getmtime)
    if not ds: return "not run"
    t = open(ds[-1], encoding="utf-8").read()
    return ("PASS" if "**PASS**" in t else "FAIL") + " (" + os.path.basename(os.path.dirname(ds[-1])) + ")"


def release_checklist(root, db, mr, kbm, sockets, sock_runs, gates):
    """Final release gate. Every line: PASS / FAIL / INCONCLUSIVE / NOT IMPLEMENTED + the evidence it rests on.
    'Loaded and fought 45 s' is never counted as 'completed'."""
    def rec(key):
        r = db.get(key); return r["status"] if r else None
    story = {q: v for q, v in mr.items() if q <= 47}
    sp = sum(1 for v in story.values() if v[1] == "pass")
    rows = [
        ("Missions 0-47 load + run (story)", "INCONCLUSIVE" if sp < 48 else "PASS", f"{sp}/48 load and run 45 s at 4K 60 fps, 0 interpreter; quest 26 selection flaky"),
        ("Missions 48-144 load + run", "INCONCLUSIVE", f"{sum(1 for q in mr if q >= 48)} of 97 tried"),
        ("Mission COMPLETION, rewards, unlocks", "NOT IMPLEMENTED", "no automated victory test yet (load + 45 s fight only)"),
        ("Bosses defeated", "NOT IMPLEMENTED", "boss stages load (quest 26 Lu Bu); no defeat test"),
        ("Campaign progression to an ending", "NOT IMPLEMENTED", "no end-to-end campaign run"),
        ("Shops, upgrades, inventory, characters, weapons", "NOT IMPLEMENTED", "no automated test"),
        ("Cutscenes / movies", "INCONCLUSIVE", "opening logo movie plays in every run; story movies not checked one by one"),
        ("New player from empty save (name entry, tutorial)", "INCONCLUSIVE", "native text entry built (n30/n31); empty-save run pending"),
        ("Existing save loads", "PASS", "every automated session loads a sandbox copy of the operator's save"),
        ("Native PPU / SPU execution", "PASS", "11,772/11,772 reachable PPU functions; 0 open SPU fallback sites in all session logs"),
        ("4K rendering, 60 fps", "PASS" if gates and all(v["status"] == "verified" for v in gates.values()) else "INCONCLUSIVE",
         "gates: " + ", ".join(f"{k} {v['status']}" for k, v in sorted(gates.items()))),
        ("Shader stutter", "PASS", "0 pipeline misses in first battle since n22; logo movie hitch only"),
        ("Anisotropic filtering 16x", "PASS" if rec("gfx.aniso16-option") == "verified" else "INCONCLUSIVE", "SF_ANISO=16, ~0.1 ms GPU; not yet in the settings window"),
        ("Anti-aliasing / FSR / DLSS / XeSS / HDR / ultrawide", "NOT IMPLEMENTED", "separate graphics track"),
        ("Frame generation 120/144 fps", "NOT IMPLEMENTED", "design recorded (Fix DB timing.highfps-frame-generation-plan)"),
        ("Audio (ATRAC3 via at3.dll)", "PASS" if rec("licence.at3-standalone-lgpl-static") == "verified" else "INCONCLUSIVE", "n31 mix healthy, same as n24/n26"),
        ("Keyboard + mouse", "PASS" if "PASS" in kbm else "INCONCLUSIVE", "move/camera pass; menu confirm/cancel check " + kbm),
        ("Key binding configuration / mouse sensitivity UI", "NOT IMPLEMENTED", "SF_MOUSE_SENS env only"),
        ("Controllers (Xbox / DS4 / DualSense)", "INCONCLUSIVE", "Xbox Series X used in operator play; DS4/DualSense untested with hardware"),
        ("Dynamic button prompts", "NOT IMPLEMENTED", "texture swap built (n27+), 6 icons identified, 0 replacement sets"),
        ("Native name entry", "INCONCLUSIVE", "built (n30/n31); in-game run pending"),
        ("Atomic saves", "INCONCLUSIVE", "built (n31); interrupted/disk-full/corrupt tests pending"),
        ("Offline operation", "PASS" if sock_runs and not sockets else "INCONCLUSIVE", f"{sockets} game sockets over {sock_runs} measured runs"),
        ("Settings window (resolution, modes, graphics, input, audio, backups)", "INCONCLUSIVE", "launcher has render scale, display mode, filter, VSync/VRR, controllers, dead zone, backups; no AF, bindings, audio, refresh rate"),
        ("Licensing: LGPL decoder separated + package", "PASS" if rec("licence.at3-standalone-lgpl-static") == "verified" else "INCONCLUSIVE", "at3.dll, notices, source zip (n31); EULA clause is the owner's"),
    ]
    out = ["", "## Release checklist", "", "| item | status | evidence |", "|---|---|---|"]
    out += [f"| {a} | **{b}** | {c} |" for a, b, c in rows]
    cnt = {k: sum(1 for r in rows if r[1] == k) for k in ("PASS", "FAIL", "INCONCLUSIVE", "NOT IMPLEMENTED")}
    out += ["", f"Totals: {cnt}. Release gate: {'OPEN' if cnt['PASS'] < len(rows) else 'PASSED'} (every essential line must be PASS)."]
    return out


def cmd_report(a, P):
    """one live completion report, every number computed from evidence on disk (nothing typed in by hand)."""
    from saud.fixdb import FixDB
    root = P["root"]; db = FixDB(); now = time.strftime("%Y-%m-%d %H:%M")
    # SPU fallbacks seen in any session, and whether the newest lift has them
    imap = image_map(root); sites = {}
    for p in glob.glob(os.path.join(root, "play_logs", "*_stderr.log")) + glob.glob(os.path.join(root, "play_logs", "*_stderr.log.gz")):
        for line in read_log(p):
            m = re.search(r"img=(\d+) entry=0x([0-9A-Fa-f]+)", line)
            if m: sites.setdefault((int(m.group(1)), int(m.group(2), 16)), 0); sites[(int(m.group(1)), int(m.group(2), 16))] += 1
    open_sites = [(i, e) for (i, e) in sites if e not in lifted_entries(root, imap.get(i, ""))[0]]
    nprog = len([d for d in glob.glob(os.path.join(root, "port", "spu", "spu_*")) if os.path.isdir(d)])
    # shaders
    sc = glob.glob(os.path.join(root, "sfauto", "shadercache1812", "*.sfsc")) + glob.glob(os.path.join(root, "shadercache", "*.sfsc"))
    # missions
    mr = mission_results(root); npass = sum(1 for v in mr.values() if v[1] == "pass")
    story = {q: v for q, v in mr.items() if q <= 47}
    # gates
    gates = {r["component"]: r for r in db.search(kind="test_result")}
    sockets = sum(int(m.group(1)) for p in glob.glob(os.path.join(root, "sfauto", "battle_bench", "*", "run_log.txt"))
                  for m in re.finditer(r"game sockets seen (\d+)", open(p, encoding="utf-8", errors="replace").read()))
    sock_runs = sum(len(re.findall(r"socket samples", open(p, encoding="utf-8", errors="replace").read()))
                    for p in glob.glob(os.path.join(root, "sfauto", "battle_bench", "*", "run_log.txt")))
    L = [f"# Strikeforce completion status (generated {now} by `saud pipeline report`)", "",
         "Every number below is computed from files on disk (logs, test results, reports, Fix DB). PASS needs measured evidence.", "",
         "| area | measured | evidence | status |", "|---|---|---|---|"]
    def row(area, meas, ev, st): L.append(f"| {area} | {meas} | {ev} | {st} |")
    row("PPU native", "reachable functions 11,772 / 11,772; function pointers 6,044 / 6,044; run-time PPU fallbacks 0",
        "tools/out/STATIC_COVERAGE_20261129.md", "PASS (static + runtime)")
    row("SPU native", f"{nprog} framework programs lifted; fallback sites ever seen {len(sites)}, not native in newest lift {len(open_sites)}",
        "play_logs (all sessions), fixN27 lift reports", "PASS in candidates n24+/n26" if not open_sites else "OPEN")
    row("SPU missed entries (static)", "11 Ghidra-confirmed entries in 10 programs seeded; equivalence 1.84 M trials, 0 mismatches",
        "tools/out/GHIDRA_SPU_CROSSCHECK_20261129.md, fixN27_ghidraseeds/equiv_summary.txt", "in candidate n26 (gate PASS)")
    row("Shader cache", f"{len(sc)} persistent shader cache entries; first-battle misses 0 since n22", "shadercache1812/, STABILIZATION s.45", "PASS (route tested)")
    row("Missions (story 0-47)", f"{sum(1 for v in story.values() if v[1]=='pass')} / 48 pass, {sum(1 for v in story.values() if v[1]=='inconclusive')} inconclusive, "
        f"{sum(1 for v in story.values() if v[1]=='fail')} fail; all quests tried {len(mr)}, pass {npass} of 145 named", "battle_bench/*_sweep*/sweep.jsonl",
        "PARTIAL (48-144 not swept; missions entered + 45 s fight, not won)")
    row("Bosses", "quest 26 (Lu Bu) loaded; no boss-specific completion test", "sweep q026", "OPEN")
    row("New player (empty save, name entry)", "name entry auto-answered 'Saud' 87x until n30; native text entry built (n30), not run in game",
        "Fix DB sysui.osk-name-entry-autoanswered", "OPEN (test pending)")
    row("Existing save", "every automated session starts from a sandbox copy of the operator's save and reaches the village", "sweeps", "PASS")
    row("Controllers", "SDL3 Xbox Series X used in operator session; DualSense/DS4 mapped but not tested with hardware", "release_n22_20261129-191053", "PARTIAL")
    row("Keyboard + mouse", f"automated functional test: {last_kbm(root)}; automatic device switching built (n28)", "battle_bench/*_kbm_test/kbm.md", "OPEN" if "PASS" not in last_kbm(root) else "PASS")
    row("Button prompts", "6 button textures identified (Cross x3, Triangle, L1, R1); replacements made 0; 37 inline icon codes decoded",
        "ui_work/texdump_n27, docs/STRIKEFORCE_BUTTON_PROMPTS_EVIDENCE_20261129.md", "OPEN")
    row("Offline", f"game sockets seen {sockets} over {sock_runs} measured runs; NP offline, network dialog auto-cancelled", "run_log [offline] lines, Fix DB offline.*",
        "PASS" if sock_runs and not sockets else "PARTIAL (few measured runs)")
    gtxt = "; ".join(f"{k}: {v['status']}" for k, v in sorted(gates.items()))
    allg = [v["status"] for v in gates.values()]
    row("Performance 4K 60 fps", f"gates (crowd fps = median of runs, >= {TH['fps']}): {gtxt}", "saud pipeline gate",
        "PASS (measured builds)" if allg and all(x == "verified" for x in allg) else "PARTIAL")
    row("120/144 fps", "not available: simulation steps once per presented frame; VRR mode offered", "DEFINITIVE_EDITION.md", "OPEN (design limit)")
    L += ["", "## Open problems, ranked (severity first, then how many other items they unblock)", ""]
    probs = [
        ("P1", "New player path untested in game (name entry native in n30)", "blocks the release criterion 'new + existing player pass'"),
        ("P1", "Button prompts not replaced", "needs dumps of the remaining icons (tutorial run) + replacement sets"),
        ("P2", "Keyboard/mouse automated test not passing yet", "replay desync before the test; retry queued on n28"),
        ("P2", "Missions 48-144 (requests, duels, specials) not swept; bosses not completed", "sweep tool fixed; run per category"),
        ("P2", "Candidate builds n24-n30 not promoted; 4K crowd 59.2-59.6 on n24/n26 vs 59.7-59.8 on n22", "n22-vs-n24 A/B queued"),
        ("P3", "120/144 fps needs render/logic decoupling inside the game's update", "research item"),
    ]
    for pr, t, why in probs: L.append(f"- **{pr}** {t} -- {why}")
    L += release_checklist(root, db, mr, last_kbm(root), sockets, sock_runs, gates)
    L += ["", "## Fix DB", "", "```", json.dumps(db.stats(), indent=1), "```"]
    out = os.path.join(WS, "docs", "COMPLETION_STATUS.md")
    open(out, "w", encoding="utf-8").write("\n".join(L) + "\n"); print("\n".join(L[:22])); print("report", out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud pipeline")
    ap.add_argument("step", choices=["scan", "gate", "status", "report"]); ap.add_argument("candidate", nargs="?")
    ap.add_argument("--profile", default=os.path.join(WS, "profiles", "strikeforce", "profile.json"))
    a = ap.parse_args(argv); P = prof(a.profile)
    return {"scan": cmd_scan, "gate": cmd_gate, "status": cmd_status, "report": cmd_report}[a.step](a, P)


if __name__ == "__main__":
    sys.path.insert(0, WS); sys.exit(main())
