"""Claude 2026-12-05: turn our own SW3Z run logs into Frame Pacing Doctor input. Read-only on the run folders.

Inputs per run folder (Salem's fps_pacing_20261205 layout):
  frametime.csv          FRAMELOG=1 from our exe: one row per real Present (dt_ms = present-to-present).
  dd_NN_tSSSS.csv(.json) optional, sf_dd_count2 desktop-duplication windows (30 s each): one row per desktop
                         update, "t_s,accumulated,isdistinct,hash" for the WHOLE primary screen.

Output (new folder, never overwritten):
  <name>.csv   PresentMon-shaped CSV the doctor reads:
               - present rows: TimeInMs + MsBetweenPresents (from frametime.csv);
               - display rows: TimeInMs + MsBetweenDisplayChange = time between two DISTINCT screen images
                 (a screen-content proxy, NOT PresentMon display timing; other windows on screen also count).
               With dd windows, only presents inside those windows are kept, so both streams cover the same time.
  <name>_engine.csv  engine CSV (doctor INTEGRATION.md columns). Only fields our log really measures are filled:
               frame_id = n, gpu_frame_ms = gpu_ms, present_wait_ms = present_ms (the Present call itself).
               simulation_id / cpu / spu fields are left BLANK (not measured; blank is not zero).
  manifest.json

Usage: python -I sw3z_to_doctor.py [--min-draws=N] OUT_DIR NAME=RUN_DIR[@target_fps[@key=val,key=val[@LO-HI]]] [...]
  LO-HI = dd window numbers to keep (pick them from the run's scene_sheet.jpg, e.g. battle gameplay only).
"""
import csv, glob, json, os, re, sys, time

KUWAIT_UTC_OFFSET_S = 3 * 3600


def read_frametime(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = [l for l in f if not l.startswith("#")]
    for r in csv.DictReader(lines):
        try:
            rows.append(dict(n=int(r["n"]), wall_ms=float(r["wall_ms"]), dt=float(r["dt_ms"]),
                             gpu=r.get("gpu_ms", ""), present=r.get("present_ms", ""),
                             draws=int(r.get("draws") or 0)))
        except (KeyError, ValueError):
            pass
    return rows


def dd_windows(run_dir):
    out = []
    for c in sorted(glob.glob(os.path.join(run_dir, "dd_*_t*.csv"))):
        meta_p = c + ".json"
        if not os.path.exists(meta_p):
            continue
        meta = json.load(open(meta_p, encoding="utf-8"))
        eb = meta.get("epoch_begin")
        if eb is None:
            continue
        # local (Kuwait) ms since midnight, the clock frametime.csv wall_ms uses
        start_ms = ((eb + KUWAIT_UTC_OFFSET_S) % 86400) * 1000.0
        ts = []
        with open(c, encoding="utf-8", errors="replace") as f:
            for line in f:
                p = line.strip().split(",")
                if len(p) >= 3:
                    try:
                        ts.append((float(p[0]) * 1000.0, p[2] == "1"))
                    except ValueError:
                        pass
        if ts:
            out.append(dict(file=os.path.basename(c), start_ms=start_ms, end_ms=start_ms + ts[-1][0], rows=ts))
    return out


def window_stats(w, ft):
    pres = [r for r in ft if w["start_ms"] <= r["wall_ms"] <= w["end_ms"]]
    draws = sorted(r["draws"] for r in pres)
    dist = [t for t, d in w["rows"] if d]
    iv = sorted(b - a for a, b in zip(dist, dist[1:]))
    secs = max(1e-9, (w["end_ms"] - w["start_ms"]) / 1000.0)
    pct = lambda a, q: a[min(len(a) - 1, int(q * (len(a) - 1)))] if a else None
    return dict(file=w["file"], presents_per_s=round(len(pres) / secs, 2), median_draws=pct(draws, 0.5),
                distinct_per_s=round(len(dist) / secs, 2), distinct_p99_ms=pct(iv, 0.99) and round(pct(iv, 0.99), 1),
                distinct_gt50=sum(x > 50 for x in iv), present_gt25=sum(r["dt"] > 25 for r in pres))


def convert(out_dir, name, run_dir, min_draws=0, win_range=None):
    ft = read_frametime(os.path.join(run_dir, "frametime.csv"))
    wins = dd_windows(run_dir)
    stats = [window_stats(w, ft) for w in wins]
    if win_range:
        # dd window indices picked by looking at the run's scene_sheet.jpg (e.g. battle gameplay only)
        lo, hi = win_range
        pick = [i for i, w in enumerate(wins) if lo <= int(re.match(r"dd_(\d+)_", w["file"]).group(1)) <= hi]
        wins = [wins[i] for i in pick]
        stats = [stats[i] for i in pick]
    if min_draws:
        keep = [w for w, st in zip(wins, stats) if (st["median_draws"] or 0) >= min_draws]
        if wins and not keep:
            raise SystemExit(f"{name}: no dd window has median draws >= {min_draws}")
        wins = keep
    pm_rows, eng_rows = [], []
    t_base = None
    if wins:
        t_base = wins[0]["start_ms"]
        for w in wins:
            last = None
            for t, distinct in w["rows"]:
                if distinct:
                    if last is not None:
                        pm_rows.append((w["start_ms"] + t - t_base, "", round(t - last, 4)))
                    last = t
        def inside(ms):
            return any(w["start_ms"] <= ms <= w["end_ms"] for w in wins)
    else:
        def inside(ms):
            return True
    for r in ft:
        if r["n"] <= 1 or not inside(r["wall_ms"]):
            continue
        if t_base is None:
            t_base = r["wall_ms"]
        pm_rows.append((r["wall_ms"] - t_base, round(r["dt"], 4), ""))
        eng_rows.append((r["n"], r["gpu"], r["present"]))
    pm_rows.sort(key=lambda x: x[0])
    with open(os.path.join(out_dir, name + ".csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["TimeInMs", "MsBetweenPresents", "MsBetweenDisplayChange"])
        for t, p, d in pm_rows:
            w.writerow([round(t, 3), p, d])
    with open(os.path.join(out_dir, name + "_engine.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame_id", "simulation_id", "simulation_dt_ms", "cpu_frame_ms", "gpu_frame_ms",
                    "spu_critical_wait_ms", "spu_interpreter_ms", "spu_native_ms", "present_wait_ms"])
        for n, gpu, pres in eng_rows:
            w.writerow([n, "", "", "", gpu, "", "", "", pres])
    return dict(presents=len(eng_rows), display_rows=len(pm_rows) - len(eng_rows), dd_windows=len(wins),
                dd_files=[w["file"] for w in wins], min_draws=min_draws, window_stats=stats)


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    args = sys.argv[1:]
    min_draws = 0
    if args and args[0].startswith("--min-draws="):
        min_draws = int(args.pop(0).split("=", 1)[1])
    out_dir = args[0]
    os.makedirs(out_dir, exist_ok=False)
    runs, info = [], {}
    for spec in args[1:]:
        name, rest = spec.split("=", 1)
        parts = rest.split("@")
        run_dir = parts[0]
        target = float(parts[1]) if len(parts) > 1 and parts[1] else 60.0
        kv = parts[2] if len(parts) > 2 else ""
        settings = dict(x.split("=", 1) for x in kv.split(",") if "=" in x)
        win_range = tuple(int(x) for x in parts[3].split("-")) if len(parts) > 3 and parts[3] else None
        info[name] = convert(out_dir, name, run_dir, min_draws, win_range)
        info[name]["dd_window_range"] = win_range
        # source run / display stream are NOT settings: the doctor counts every differing settings key as a change
        runs.append(dict(name=name, presentmon=name + ".csv", engine=name + "_engine.csv", target_fps=target,
                         settings=settings, source_run=os.path.basename(run_dir.rstrip("/\\")),
                         display_stream="screen-distinct proxy (desktop duplication)" if info[name]["dd_windows"]
                         else "none"))
    json.dump(dict(synthetic=False, note="Real SW3Z runs (Salem T-148). Display = screen-distinct proxy, not "
                   "PresentMon; present = our FRAMELOG.", runs=runs), open(os.path.join(out_dir, "manifest.json"), "w"),
              indent=2)
    json.dump(info, open(os.path.join(out_dir, "convert_info.json"), "w"), indent=2)
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    sys.exit(main())
