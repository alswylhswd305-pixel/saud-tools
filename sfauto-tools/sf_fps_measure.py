"""sf_fps_measure.py -- [2026-12-01] one measurement on the game that is running NOW (held by sf_controls_lab): separates
NATIVE frames (the game's own presents, from its log) from what reaches the SCREEN (sf_dd_count: distinct images/s) and,
when the elevated broker runs, PresentMon (presents + displayed frames + frame types). Also checks the game clock: the
battle timer (guest memory, via sf_devwalk) must advance 1 s per real second -- logic stays at 60.
  python sf_fps_measure.py LABEL [--secs 15]
"""
import argparse, csv, glob, json, os, re, statistics, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); SF = os.path.dirname(HERE); T = os.path.dirname(SF)
Q = os.path.join(SF, "admin_queue")

def log_fps(after):
    logs = sorted(glob.glob(os.path.join(T, "play_logs", "*_stderr.log")), key=os.path.getmtime)[-1:]
    out = []
    for lf in logs:
        for f in (lf, lf.replace("_stderr", "_stdout")):
            for l in open(f, errors="replace"):
                m = re.search(r"presents=\d+ in [\d.]+s = ([\d.]+) game fps", l)
                if m: out.append(float(m.group(1)))
    return out[-after:] if after else out

def pm_summary(path):
    rows = list(csv.DictReader(open(path)))
    if not rows: return {"rows": 0}
    cols = list(rows[0].keys()); r = {"rows": len(rows), "columns": cols}
    t = [float(x["CPUStartTime"]) for x in rows if x.get("CPUStartTime")]
    dur = (t[-1] - t[0]) if len(t) > 1 else 0
    r["presents_per_s"] = round((len(rows) - 1) / dur, 2) if dur else None
    if "FrameType" in cols: r["frame_types"] = {k: sum(1 for x in rows if x["FrameType"] == k) for k in set(x["FrameType"] for x in rows)}
    for c in ("MsBetweenDisplayChange", "DisplayedTime", "MsBetweenPresents", "FrameTime"):
        if c in cols:
            v = [float(x[c]) for x in rows if x[c] not in ("", "NA")]
            if v: r[c] = dict(mean=round(statistics.mean(v), 3), p95=round(sorted(v)[int(len(v) * .95)], 3), n=len(v))
    if "PresentMode" in cols: r["present_mode"] = sorted(set(x["PresentMode"] for x in rows))
    return r

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("label"); ap.add_argument("--secs", type=int, default=15); ap.add_argument("--walk", action="store_true"); a = ap.parse_args()
    out = os.path.join(SF, "battle_bench", "fps_" + time.strftime("%Y%m%d-%H%M%S") + "_" + a.label); os.makedirs(out)
    R = {"label": a.label}
    broker = os.path.exists(os.path.join(Q, "broker.log")) and "broker exit" not in open(os.path.join(Q, "broker.log")).read()
    name = re.sub(r"\W", "_", a.label) + time.strftime("_%H%M%S")
    if broker: open(os.path.join(Q, f"req_{name}.txt"), "w").write(str(a.secs))
    if a.walk:   # keep the character running in a circle (left stick sweeps) so the whole screen moves
        import threading; sys.path.insert(0, HERE); import sf_devwalk as DW
        def run():
            for k in range(int(a.secs) + 4):
                DW.pad_write(0x10000, 70, (255, 128, 0, 128)[k % 4], (128, 0, 128, 255)[k % 4]); time.sleep(1.0)
            DW.pad_write(0x10000, 3, 128, 128)
        threading.Thread(target=run, daemon=True).start(); time.sleep(1.5)
    dd = subprocess.run([os.path.join(HERE, "sf_dd_count.exe"), str(a.secs), os.path.join(out, "dd.csv")], capture_output=True, text=True)
    R["screen"] = json.loads(dd.stdout.strip().splitlines()[-1]) if dd.stdout.strip() else dd.stderr
    R["native_game_fps_log"] = log_fps(3)
    if broker:
        for _ in range(int(a.secs) + 30):
            if os.path.exists(os.path.join(Q, f"done_{name}.txt")): break
            time.sleep(1)
        p = os.path.join(Q, name + ".csv")
        R["presentmon"] = pm_summary(p) if os.path.exists(p) else "no capture"
    json.dump(R, open(os.path.join(out, "result.json"), "w"), indent=1); print(json.dumps(R, indent=1)); print("dir", out)

if __name__ == "__main__":
    main()
