#!/usr/bin/env python3
"""SAUD Load Trace Doctor v0.1 - MEASURE ONLY.

Reads an existing SAUD PS3 runtime log (game_stdout.log / boot_*.log) plus the
optional harness result JSON, and reports what happened during a stage load:
file/streaming events, SPU interpreter vs lifted activity, guest memory
allocations, draw/present counters, faults, and a colour-coded timeline.

It never changes the game, settings, builds or files it reads.
Python 3.9+ standard library only (Pillow is used for the PNG if present).

Usage:
  py -3 load_trace_doctor.py parse <log> [--result result.json] [--out DIR] [--label NAME]
  py -3 load_trace_doctor.py ab <manifest.json> [--out DIR]
"""
import argparse, bisect, csv, html, json, math, os, re, statistics, sys, zlib, struct
from collections import Counter, defaultdict, OrderedDict

VERSION = "0.1"
NA = None  # unavailable value -> written as blank, never as 0

# ---------------------------------------------------------------- patterns
R = {
    "ab_press": re.compile(r"^\[ab\] press (0x[0-9A-Fa-f]+) at (\d+) s"),
    "gputime_on": re.compile(r"^\[sf-gputime\] on:"),
    "gputime": re.compile(r"^\[sf-gputime\] (\d+(?:\.\d+)?)s: batches=(\d+)"),
    "pace": re.compile(r"^\[sf-pace1801\] presents=(\d+) in (\d+(?:\.\d+)?)s = (\d+(?:\.\d+)?) game fps \| interval ms (.*?)\| over33=(\d+) avg=([\d.]+) max=([\d.]+)"),
    "sfframe": re.compile(r"^\[sf-frame\] flips=(\d+) rendered=(\d+) \S+ last_draws=(\d+) pending_draws=(\d+)"),
    "d3d_draw": re.compile(r"^\[D3D12\] draw_(?:arrays|indexed)\w* #(\d+)"),
    "wait_t": re.compile(r"^\[WAIT\] t=(\d+)us"),
    "fs_open": re.compile(r"^\[fs\] open '([^']*)' -> fd (\d+)"),
    "fs_open_fail": re.compile(r"^\[fs\] open FAIL\s*'?([^' ]*)'?(.*)"),
    "fs_stat": re.compile(r"^\[fs\] stat '([^']*)' -> (\w+)(?: \(size=(\d+)\))?"),
    "fs_read": re.compile(r"^\[fs\] read fd=(\d+) nbytes=(\d+) -> (-?\d+)"),
    "fs_other": re.compile(r"^\[fs\] (\w+)"),
    "fstat": re.compile(r"^\[FSDBG\] cellFsFstat\(fd=(\d+)\) -> size=0x([0-9A-Fa-f]+)"),
    "thr_create": re.compile(r'^\[SYS\] sys_ppu_thread_create tid=(\d+) name="([^"]*)"'),
    "thr_exit": re.compile(r"^\[SYS\] sys_ppu_thread_exit\(tid=(\d+)"),
    "smc_new": re.compile(r"^\[spu-smc\] NEW site #(\d+) img=(\d+) entry=(0x[0-9A-Fa-f]+) stop pc=(0x[0-9A-Fa-f]+)"),
    "smc_total": re.compile(r"^\[spu-smc\] total hand-offs (\d+) \(distinct sites so far: (\d+)\)"),
    "spu_unlifted": re.compile(r"interpreting unlifted|branched into unlifted|PM NOT LIFTED"),
    "img": re.compile(r"\bimg(?:age)?=(\d+)"),
    "lifted_verified": re.compile(r"^\[saud-spurecomp\] img=(\d+) resident code image (\d+) .*VERIFIED"),
    "lifted_region": re.compile(r"^\[saud-spurecomp\] lifted region ea=(0x[0-9A-Fa-f]+) .* image (\d+)"),
    "raw_lifted": re.compile(r"^\[spu-raw\] spu(\d+) START .*image=(\d+)"),
    "dispatch": re.compile(r"^\[spu_workload\] dispatch (HIT|MISS)\S* .*?image=(\d+)"),
    "mem_alloc": re.compile(r"^\[sys_memory\] (allocate|mmapper_allocate_memory)\(?\s*size=0x([0-9A-Fa-f]+)"),
    "mem_free": re.compile(r"^\[sys_memory\] (free|mmapper_free\w*)"),
    "io_map": re.compile(r"^\[cellGcmSys\] MapEaIoAddress\(ea=(0x[0-9A-Fa-f]+), io=\S+ size=0x([0-9A-Fa-f]+)\)"),
    "io_refused": re.compile(r"^\[cellGcmSys\] MapEaIoAddress REFUSED"),
    "null_read": re.compile(r"^\[null-read\] .*from (0x[0-9A-Fa-f]+).*guest-fn=(0x[0-9A-Fa-f]+)"),
    "null_call": re.compile(r"^\[null-call\] .*lr=(0x[0-9A-Fa-f]+)"),
    "bctr_null": re.compile(r"^\[ppu\] bctr to NULL from (\S+)"),
    "proc_exit": re.compile(r"sys_process_exit\(code=(-?\w+)\)"),
    "fatal": re.compile(r"FATAL|BRANCH-TO-0|unresolved indirect call|EXCEPTION_ACCESS_VIOLATION"),
    "gstack_chain": re.compile(r"^\[GSTACK:nc\] chain: (.*)"),
    "hle_nid": re.compile(r"^\[GSTACK:hle#(\d+) tid=(\d+) nid=(0x[0-9A-Fa-f]+)\]"),
    "env_flag": re.compile(r"\b([A-Z][A-Z0-9_]{3,})=(\S+)"),
}
FAULT_KINDS = ("null_read", "null_call", "bctr_null", "proc_exit", "fatal")
LOADISH = re.compile(r"level|stream|psarc|\.tp\b|\.tph\b|\.dat\b|sound|movie|anark|fios|load", re.I)
ENV_NOISE = {"PT_TLS"}


def hx(s):
    return int(s, 16)


# ---------------------------------------------------------------- parsing
class Trace:
    def __init__(self):
        self.n_lines = 0
        self.events = []          # dict(line, cat, kind, detail, extra)
        self.anchor_abs = []      # (line, seconds since launch, source)
        self.gpu = []             # (line, dur_s, batches)
        self.gpu_on_line = None
        self.pace = []            # dict
        self.sfframe = []
        self.d3d_draw = []        # (line, cumulative draw id)
        self.wait_t = []          # (line, us)
        self.fd_path = {}
        self.spu_sites = []       # NEW sites
        self.smc_totals = []      # (line, total, distinct)
        self.spu_img = defaultdict(Counter)
        self.mem = []             # (line, kind, bytes)
        self.hle = []             # (line, seq, tid, nid) last N only
        self.hle_count = 0
        self.crash_chain = None
        self.env = OrderedDict()


def parse_log(path, keep_hle=400):
    tr = Trace()
    fd_path = tr.fd_path
    with open(path, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            tr.n_lines = i
            c0 = line[:1]
            if c0 != "[":
                if c0 == "=" or not line.strip():
                    continue
                if c0 in " \t":
                    continue
                if i < 6000:
                    for k, v in R["env_flag"].findall(line):
                        tr.env.setdefault(k, v)
                continue
            tag_end = line.find("]")
            tag = line[1:tag_end]
            if i < 6000 and "=" in line and tag.startswith(("saud", "sf-", "boot", "stdio", "cellPad", "D3D12")):
                for k, v in R["env_flag"].findall(line):
                    if k not in ENV_NOISE:
                        tr.env.setdefault(k, v.rstrip(":;,)"))
            if tag.startswith("GSTACK:hle"):
                m = R["hle_nid"].match(line)
                if m:
                    tr.hle_count += 1
                    tr.hle.append((i, int(m.group(1)), int(m.group(2)), m.group(3)))
                    if len(tr.hle) > keep_hle * 2:
                        del tr.hle[:keep_hle]
                continue
            if tag.startswith("GSTACK:nc"):
                m = R["gstack_chain"].match(line)
                if m and tr.crash_chain is None:
                    tr.crash_chain = m.group(1)[:600]
                continue
            ev = None
            if tag == "ab":
                m = R["ab_press"].match(line)
                if m:
                    tr.anchor_abs.append((i, float(m.group(2)), "harness press"))
                    ev = ("input", "pad_press", f"{m.group(1)} at {m.group(2)} s")
            elif tag == "sf-gputime":
                m = R["gputime"].match(line)
                if m:
                    tr.gpu.append((i, float(m.group(1)), int(m.group(2))))
                elif R["gputime_on"].match(line):
                    tr.gpu_on_line = i
            elif tag == "sf-pace1801":
                m = R["pace"].match(line)
                if m:
                    b = dict(re.findall(r"([<>=\d-]+):(\d+)", m.group(4)))
                    tr.pace.append(dict(line=i, presents=int(m.group(1)), window_s=float(m.group(2)),
                                        fps=float(m.group(3)), over33=int(m.group(5)), avg=float(m.group(6)),
                                        max=float(m.group(7)),
                                        n50_100=int(b.get("50-100", 0)), n100_250=int(b.get("100-250", 0)),
                                        n250=int(b.get(">=250", 0))))
            elif tag == "sf-frame":
                m = R["sfframe"].match(line)
                if m:
                    tr.sfframe.append(dict(line=i, flips=int(m.group(1)), rendered=int(m.group(2)),
                                           last_draws=int(m.group(3)), pending_draws=int(m.group(4))))
            elif tag == "D3D12":
                m = R["d3d_draw"].match(line)
                if m:
                    tr.d3d_draw.append((i, int(m.group(1))))
            elif tag == "WAIT":
                m = R["wait_t"].match(line)
                if m:
                    tr.wait_t.append((i, int(m.group(1))))
            elif tag == "fs":
                m = R["fs_open"].match(line)
                if m:
                    fd_path[m.group(2)] = m.group(1)
                    ev = ("load", "open", m.group(1))
                elif R["fs_open_fail"].match(line):
                    ev = ("load", "open_fail", line[5:200].strip())
                else:
                    m = R["fs_stat"].match(line)
                    if m:
                        ev = ("load", "stat_" + m.group(2).lower(), m.group(1))
                    else:
                        m = R["fs_read"].match(line)
                        if m:
                            p = fd_path.get(m.group(1), f"fd {m.group(1)}")
                            ev = ("load", "read", f"{p} ({int(m.group(3))} B)")
                        else:
                            m = R["fs_other"].match(line)
                            ev = ("load", "fs_" + (m.group(1) if m else "other"), line[5:200].strip())
            elif tag == "FSDBG":
                m = R["fstat"].match(line)
                if m:
                    ev = ("load", "fstat", f"{fd_path.get(m.group(1), 'fd ' + m.group(1))} size={hx(m.group(2))}")
            elif tag == "SYS":
                m = R["thr_create"].match(line)
                if m:
                    ev = ("thread", "create", f"tid={m.group(1)} {m.group(2)}")
                else:
                    m = R["thr_exit"].match(line)
                    if m:
                        ev = ("thread", "exit", f"tid={m.group(1)}")
            elif tag == "spu-smc":
                m = R["smc_new"].match(line)
                if m:
                    tr.spu_sites.append(dict(line=i, site=int(m.group(1)), img=m.group(2), entry=m.group(3), stop=m.group(4)))
                    tr.spu_img[m.group(2)]["interp_new_site"] += 1
                    ev = ("spu_interp", "new_site", f"site #{m.group(1)} img={m.group(2)} entry={m.group(3)} stop={m.group(4)}")
                else:
                    m = R["smc_total"].match(line)
                    if m:
                        tr.smc_totals.append((i, int(m.group(1)), int(m.group(2))))
                        ev = ("spu_interp", "handoff_total", f">= {m.group(1)} hand-offs, {m.group(2)} site(s)")
            elif tag == "saud-spurecomp":
                m = R["lifted_verified"].match(line)
                if m:
                    tr.spu_img[m.group(1)]["lifted_verified_lines"] += 1
                else:
                    m = R["lifted_region"].match(line)
                    if m:
                        tr.spu_img["(code image %s)" % m.group(2)]["lifted_region_registered"] += 1
            elif tag == "spu-raw":
                m = R["raw_lifted"].match(line)
                if m:
                    tr.spu_img[m.group(2)]["raw_spu_start_lifted"] += 1
                    ev = ("spu_lifted", "raw_start", f"raw spu{m.group(1)} img={m.group(2)}")
            elif tag == "spu_workload":
                m = R["dispatch"].match(line)
                if m:
                    tr.spu_img[m.group(2)]["dispatch_" + m.group(1).lower()] += 1
            elif tag == "sys_memory":
                m = R["mem_alloc"].match(line)
                if m:
                    tr.mem.append((i, m.group(1), hx(m.group(2))))
                    ev = ("memory", m.group(1), f"{hx(m.group(2)) / 1048576:.2f} MiB")
                elif R["mem_free"].match(line):
                    tr.mem.append((i, "free", NA))
                    ev = ("memory", "free", line[13:120].strip())
            elif tag == "cellGcmSys":
                m = R["io_map"].match(line)
                if m:
                    ev = ("memory", "io_map", f"ea={m.group(1)} {hx(m.group(2)) // 1024} KiB")
                elif R["io_refused"].match(line):
                    ev = ("memory", "io_map_refused", line[13:120].strip())
            elif tag == "null-read":
                m = R["null_read"].match(line)
                ev = ("fault", "null_read", f"read {m.group(1)} by {m.group(2)}" if m else line[:150])
            elif tag == "null-call":
                m = R["null_call"].match(line)
                ev = ("fault", "null_call", f"NULL function pointer call near lr={m.group(1)}" if m else line[:150])
            elif tag == "ppu" and line.startswith("[ppu] bctr to NULL"):
                ev = ("fault", "bctr_null", line[6:150].strip())
            elif tag == "cellSaveData":
                ev = ("load", "savedata", line[15:150].strip())
            if ev is None and tag != "sysPrxForUser" and R["spu_unlifted"].search(line):
                m = R["img"].search(line)
                img = m.group(1) if m else "?"
                tr.spu_img[img]["interp_unlifted_lines"] += 1
                ev = ("spu_interp", "unlifted", line[:160].strip())
            if ev is None:
                m = R["proc_exit"].search(line)
                if m:
                    ev = ("fault", "process_exit", f"sys_process_exit(code={m.group(1)})")
                elif tag in ("exit-chain",) and "code=" in line:
                    ev = ("fault", "exit_chain", line[:150].strip())
                elif R["fatal"].search(line):
                    ev = ("fault", "fatal", line[:150].strip())
            if ev:
                tr.events.append(dict(line=i, cat=ev[0], kind=ev[1], detail=ev[2]))
    return tr


# ---------------------------------------------------------------- time model
def build_clock(tr, result):
    """Return (line->seconds function, notes, end_bounds).
    Seconds are 'since launch', estimated by piecewise-linear interpolation
    between anchors. Anchors: harness press lines (exact second, +-0.5 s poll),
    launch (line 1 = 0 s), process end (result elapsed_s), and the renderer's
    1-second [sf-gputime] lines aligned to the press anchors."""
    notes = []
    anchors = [(1, 0.0, "launch")]
    anchors += tr.anchor_abs
    elapsed = (result or {}).get("elapsed_s")
    end_lo = end_hi = None
    if elapsed is not None:
        anchors.append((tr.n_lines, float(elapsed), "process end (result elapsed_s)"))
        end_lo = end_hi = float(elapsed)
        notes.append(f"Process end taken from result JSON elapsed_s = {elapsed} s.")
    else:
        lo = [t for _, t, _ in tr.anchor_abs]
        shots = [s.get("t") for s in (result or {}).get("shots", []) if s.get("t") is not None and "error" not in s]
        lo_b = max(lo + shots) if (lo or shots) else None
        his = []
        if len(lo) >= 2:
            step = statistics.median([b - a for a, b in zip(lo, lo[1:])])
            his.append(max(lo) + step)
        elif len(lo) == 1:
            his.append(max(lo) + 8.0)  # boot_ab.py presses every 8 s
            notes.append("Press step assumed 8 s (boot_ab.py schedule) because only one press is logged.")
        if len(shots) >= 2:
            sstep = statistics.median([b - a for a, b in zip(shots, shots[1:])])
            his.append(max(shots) + sstep)
        hi_b = min(his) if his else None
        if lo_b is not None and hi_b is not None and hi_b >= lo_b:
            end_lo, end_hi = lo_b, hi_b
            anchors.append((tr.n_lines, (lo_b + hi_b) / 2, "process end (midpoint of bounds)"))
            notes.append(f"No elapsed_s in result: process ended between {lo_b:g} s and {hi_b:g} s "
                         f"(last logged press/screenshot vs next scheduled one); midpoint used.")
        else:
            notes.append("Process end time unknown (no elapsed_s, no bounds).")
    anchors.sort()
    # renderer clock -> absolute
    if tr.gpu:
        rel_lines = [tr.gpu_on_line or tr.gpu[0][0]]
        rel_t = [0.0]
        acc = 0.0
        for ln, d, _ in tr.gpu:
            acc += d
            rel_lines.append(ln)
            rel_t.append(acc)
        pairs = []
        for ln, t, src in anchors:
            if rel_lines[0] <= ln <= rel_lines[-1] and src != "launch":
                pairs.append((interp(rel_lines, rel_t, ln), t))
        if len(pairs) >= 2:
            xs, ys = zip(*pairs)
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            den = sum((x - mx) ** 2 for x in xs)
            a = sum((x - mx) * (y - my) for x, y in pairs) / den if den else 1.0
            if not (0.5 < a < 2.0):
                a = 1.0
            b = my - a * mx
            notes.append(f"Renderer 1-s stat lines aligned to {len(pairs)} absolute anchors (scale {a:.3f}, offset {b:.2f} s).")
        elif len(pairs) == 1:
            a, b = 1.0, pairs[0][1] - pairs[0][0]
            notes.append("Renderer 1-s stat lines aligned to 1 absolute anchor (offset only).")
        else:
            a = b = None
            notes.append("Renderer 1-s stat lines could not be aligned; only coarse anchors used.")
        if a is not None:
            abs_lines = {ln for ln, _, _ in anchors}
            for ln, rt in zip(rel_lines[1:], rel_t[1:]):
                if ln not in abs_lines:
                    anchors.append((ln, a * rt + b, "renderer 1-s stat"))
            anchors.sort()
    # enforce monotonic time (drop anchors that go backwards; hard anchors win)
    hard = {"launch", "harness press", "process end (result elapsed_s)", "process end (midpoint of bounds)"}
    clean = []
    for ln, t, src in anchors:
        while clean and t < clean[-1][1] and clean[-1][2] not in hard:
            clean.pop()
        if clean and t < clean[-1][1]:
            continue
        clean.append((ln, t, src))
    L = [a[0] for a in clean]
    T = [a[1] for a in clean]
    notes.append(f"{len(clean)} time anchors; every event time is an ESTIMATE interpolated by log line number "
                 f"(game stdout is buffered up to ~50 ms; harness presses are polled every 0.5 s).")
    return (lambda ln: interp(L, T, ln)), notes, (end_lo, end_hi), clean


def interp(xs, ys, x):
    if not xs:
        return NA
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    j = bisect.bisect_right(xs, x)
    x0, x1, y0, y1 = xs[j - 1], xs[j], ys[j - 1], ys[j]
    return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)


# ---------------------------------------------------------------- analysis
def analyse(tr, result, label):
    clock, notes, (end_lo, end_hi), anchors = build_clock(tr, result)
    for e in tr.events:
        e["t"] = clock(e["line"])
    t_end = clock(tr.n_lines)
    nb = max(1, int(math.ceil(t_end)) + 1)
    bins = [dict(i=k, gpu_batches=NA, load=0, load_fail=0, interp_new=0, faults=0, pace_flag=None,
                 alloc_bytes=0, notes=[]) for k in range(nb)]
    # GPU batches per bin (each stat line covers the preceding dur seconds)
    render_start = clock(tr.gpu_on_line) if tr.gpu_on_line else (clock(tr.gpu[0][0]) - tr.gpu[0][1] if tr.gpu else None)
    for ln, d, nbat in tr.gpu:
        t1 = clock(ln)
        t0 = t1 - d
        for k in range(max(0, int(t0)), min(nb, int(t1) + 1)):
            ov = max(0.0, min(t1, k + 1) - max(t0, k))
            if ov > 0:
                bins[k]["gpu_batches"] = (bins[k]["gpu_batches"] or 0) + nbat * ov / d
    for e in tr.events:
        k = min(nb - 1, max(0, int(e["t"])))
        if e["cat"] == "load":
            bins[k]["load"] += 1
            if e["kind"] in ("open_fail",) or e["kind"].endswith("enoent"):
                bins[k]["load_fail"] += 1
        elif e["cat"] == "spu_interp" and e["kind"] in ("new_site", "unlifted"):
            bins[k]["interp_new"] += 1
        elif e["cat"] == "fault":
            bins[k]["faults"] += 1
    for ln, kind, b in tr.mem:
        if b:
            bins[min(nb - 1, int(clock(ln)))]["alloc_bytes"] += b
    for p in tr.pace:
        t1 = clock(p["line"])
        t0 = t1 - p["window_s"]
        # a 5-s pacing window cannot locate its spike, so it only ever marks "slow" (yellow)
        sev = "big" if p["n250"] else ("yellow" if (p["n100_250"] or p["n50_100"] or p["fps"] < 50) else None)
        for k in range(max(0, int(t0)), min(nb, int(t1) + 1)):
            if sev and bins[k]["pace_flag"] != "big":
                bins[k]["pace_flag"] = sev
    # screenshot titles from the harness (cross-check only)
    shot_note = {}
    for sh in (result or {}).get("shots", []):
        t = sh.get("t"); ti = sh.get("title") or ""
        if t is None or not (0 <= int(t) < nb):
            continue
        m = re.search(r"batches: (\d+).*?draws: (\d+)", ti)
        lum = sh.get("luma")
        shot_note[int(t)] = ("screenshot: " + (f"title {m.group(1)} batches/s, draws {m.group(2)}" if m else "no title")
                             + ("" if lum is None else f", luma {lum}" + (" (black)" if lum < 10 else "")))
    # status per bin
    last_gpu_t = clock(tr.gpu[-1][0]) if tr.gpu else None
    for b in bins:
        k = b["i"]
        why = []
        if b["faults"]:
            st = "red"; why.append(f"{b['faults']} fault event(s)")
        elif render_start is not None and k >= render_start + 1 and b["gpu_batches"] is None:
            st = "red"; why.append("no [sf-gputime] renderer stat line for this second (render stalled, or the stat stopped printing)")
        elif b["pace_flag"] or b["interp_new"] or b["load_fail"] or (b["gpu_batches"] is not None and b["gpu_batches"] < 50):
            st = "yellow"
            if b["gpu_batches"] is not None and b["gpu_batches"] < 50: why.append(f"renderer {b['gpu_batches']:.0f} batches/s (< 50)")
            if b["pace_flag"] == "big": why.append("a present gap >= 250 ms happened somewhere in this pacing window (position unknown)")
            if b["pace_flag"] == "yellow": why.append("slow presents (50-250 ms gaps or < 50 fps) in pacing window")
            if b["interp_new"]: why.append(f"{b['interp_new']} new SPU interpreter site(s)")
            if b["load_fail"]: why.append(f"{b['load_fail']} missing file(s)")
        elif b["load"] or (b["gpu_batches"] or 0) > 0:
            st = "green"; why.append("load events / frames progressing")
        else:
            st = "grey"; why.append("no data (before renderer start)")
        if k in shot_note:
            why.append(shot_note[k])
        b["status"] = st
        b["why"] = "; ".join(why)
    # summary
    cats = Counter(e["cat"] for e in tr.events)
    kinds = Counter(f"{e['cat']}:{e['kind']}" for e in tr.events)
    loads = [e for e in tr.events if e["cat"] == "load"]
    faults = [e for e in tr.events if e["cat"] == "fault"]
    first_fault = faults[0] if faults else None
    crash_t = first_fault["t"] if first_fault else None
    win0 = (crash_t if crash_t is not None else t_end) - 10.0
    last10 = [e for e in tr.events if e["t"] >= win0]
    smc_max = max((t for _, t, _ in tr.smc_totals), default=NA)
    sites = max((s for _, _, s in tr.smc_totals), default=len(tr.spu_sites))
    smc_curve = [(round(clock(ln), 2), tot) for ln, tot, _ in tr.smc_totals]
    imgs = {k: dict(v) for k, v in tr.spu_img.items()}
    mem_total = sum(b for _, _, b in tr.mem if b)
    summary = OrderedDict(
        tool=f"SAUD Load Trace Doctor v{VERSION}", label=label, measure_only=True,
        log_lines=tr.n_lines, est_end_s=round(t_end, 2), end_bounds_s=[end_lo, end_hi],
        renderer_start_s=None if render_start is None else round(render_start, 2),
        last_renderer_stat_s=None if last_gpu_t is None else round(last_gpu_t, 2),
        first_fault=first_fault, crash_chain=tr.crash_chain,
        events_by_category=dict(cats), events_by_kind=dict(kinds),
        load=dict(opens=kinds.get("load:open", 0), open_fail=kinds.get("load:open_fail", 0),
                  stat_ok=kinds.get("load:stat_ok", 0), stat_enoent=kinds.get("load:stat_enoent", 0),
                  reads=kinds.get("load:read", 0),
                  last_events=[e for e in loads[-15:]]),
        spu=dict(interp_handoffs_logged_max=smc_max,
                 interp_handoffs_note="[spu-smc] prints its running total only at powers of two, so this is a LOWER BOUND",
                 interp_distinct_sites=sites, interp_sites=tr.spu_sites, handoff_curve=smc_curve,
                 per_image=imgs,
                 lifted_note="lifted counts are log lines (may be rate-limited by the runtime), not executions"),
        memory=dict(sys_alloc_events=sum(1 for m in tr.mem if m[1] != "free"),
                    sys_alloc_bytes=mem_total, free_events=sum(1 for m in tr.mem if m[1] == "free"),
                    per_frame="NOT AVAILABLE: runtime logs only lv2 sys_memory/mmapper calls, not game heap or per-frame"),
        draws=dict(sf_frame=tr.sfframe, pace=tr.pace,
                   d3d_draw_counter_last=tr.d3d_draw[-1][1] if tr.d3d_draw else NA,
                   screenshot_titles=[(s.get("t"), s.get("title")) for s in (result or {}).get("shots", [])],
                   per_frame="NOT AVAILABLE: [sf-frame] prints last_draws once per 300 flips; [sf-gputime] batches once per second"),
        hle=dict(trace_lines=tr.hle_count,
                 last_calls=_last_hle(tr, clock, 20)),
        env_flags_seen=dict(list(tr.env.items())[:60]),
        time_model=notes, anchors=[(l, round(t, 3), s) for l, t, s in anchors if s != "renderer 1-s stat"],
        last_10s=last10[-80:],
        not_measured=[
            "LOD / streaming-priority decisions: the runtime prints no LOD events; only file-level loads are visible.",
            "Per-frame memory allocation: not logged (only lv2 sys_memory/mmapper calls, with no timestamps).",
            "Per-frame draw calls: not logged (sampled every 300 flips / every second).",
            "Exact event timestamps: log lines carry no clock; all times are interpolated estimates.",
            "SPU job time spent in interpreter vs lifted code: no timing counters exist; only hand-off counts.",
        ])
    return summary, bins


def _last_hle(tr, clock, n):
    seen, out = set(), []
    for l, s_, t, nid in reversed(tr.hle):
        if (s_, t) in seen:
            continue
        seen.add((s_, t))
        out.append(dict(line=l, t=round(clock(l), 2), seq=s_, tid=t, nid=nid))
        if len(out) >= n:
            break
    return out[::-1]


# ---------------------------------------------------------------- outputs
COL = {"green": "#2e9e44", "yellow": "#e3b505", "red": "#d1342f", "grey": "#9a9a9a"}


def write_csv(tr, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t_est_s", "log_line", "category", "kind", "detail"])
        for e in tr.events:
            w.writerow([f"{e['t']:.3f}", e["line"], e["cat"], e["kind"], e["detail"]])


def write_bins(bins, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["second", "status", "gpu_batches", "load_events", "missing_files", "new_interp_sites",
                    "faults", "sys_alloc_bytes", "why"])
        for b in bins:
            w.writerow([b["i"], b["status"], "" if b["gpu_batches"] is None else f"{b['gpu_batches']:.1f}",
                        b["load"], b["load_fail"], b["interp_new"], b["faults"], b["alloc_bytes"], b["why"]])


def svg_timeline(summary, bins, events, width=1200):
    n = len(bins)
    left, top, bw = 60, 30, (width - 80) / max(n, 1)
    rows = [("load", "File loads"), ("spu_interp", "SPU interp"), ("memory", "Memory"), ("fault", "Faults")]
    h = top + 40 + 22 * len(rows) + 50
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h}" font-family="Segoe UI,Arial" font-size="11">']
    o.append(f'<text x="{left}" y="18" font-size="13" font-weight="bold">Load timeline - {html.escape(summary["label"])} (seconds since launch, estimated)</text>')
    for b in bins:
        x = left + b["i"] * bw
        o.append(f'<rect x="{x:.1f}" y="{top}" width="{max(bw - 0.5, 0.5):.1f}" height="30" fill="{COL[b["status"]]}">'
                 f'<title>{b["i"]}-{b["i"] + 1} s: {b["status"]} - {html.escape(b["why"])}</title></rect>')
    o.append(f'<text x="4" y="{top + 19}">Status</text>')
    for r, (cat, name) in enumerate(rows):
        y = top + 40 + 22 * r
        o.append(f'<text x="4" y="{y + 12}">{name}</text>')
        o.append(f'<line x1="{left}" y1="{y + 8}" x2="{left + n * bw:.1f}" y2="{y + 8}" stroke="#ddd"/>')
        for e in events:
            if e["cat"] == cat and e["kind"] != "handoff_total":
                x = left + e["t"] * bw
                c = {"load": "#2b6cb0", "spu_interp": "#c05621", "memory": "#6b46c1", "fault": "#d1342f"}[cat]
                o.append(f'<rect x="{x:.1f}" y="{y + 2}" width="2" height="12" fill="{c}"><title>{e["t"]:.2f} s L{e["line"]}: '
                         f'{html.escape(e["kind"] + " " + e["detail"][:140])}</title></rect>')
    ya = top + 40 + 22 * len(rows) + 5
    step = 5 if n <= 120 else 10
    for s in range(0, n + 1, step):
        x = left + s * bw
        o.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{ya}" stroke="#0002"/>'
                 f'<text x="{x:.1f}" y="{ya + 12}" text-anchor="middle">{s}</text>')
    ff = summary.get("first_fault")
    if ff:
        x = left + ff["t"] * bw
        o.append(f'<line x1="{x:.1f}" y1="{top - 5}" x2="{x:.1f}" y2="{ya}" stroke="#000" stroke-width="2" stroke-dasharray="4 2"/>'
                 f'<text x="{x - 4:.1f}" y="{top - 8}" text-anchor="end" font-weight="bold">crash point ~{ff["t"]:.1f} s</text>')
    lx = left
    for k, lab in (("green", "load progressing"), ("yellow", "slow"), ("red", "stall / crash"), ("grey", "no data")):
        o.append(f'<rect x="{lx}" y="{ya + 22}" width="12" height="12" fill="{COL[k]}"/><text x="{lx + 16}" y="{ya + 32}">{lab}</text>')
        lx += 140
    o.append("</svg>")
    return "\n".join(o)


def png_timeline(summary, bins, events, path, width=1600):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return _png_stdlib(bins, path)
    n = len(bins)
    left, top = 120, 60
    bw = (width - left - 30) / max(n, 1)
    rows = [("load", "File loads", (43, 108, 176)), ("spu_interp", "SPU interpreter", (192, 86, 33)),
            ("memory", "Memory alloc", (107, 70, 193)), ("fault", "Faults", (209, 52, 47))]
    H = top + 60 + 34 * len(rows) + 80
    im = Image.new("RGB", (width, H), "white")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 15); fb = ImageFont.truetype("arialbd.ttf", 18)
    except Exception:
        font = fb = ImageFont.load_default()
    d.text((left, 15), f"SAUD Load Trace Doctor - {summary['label']}  (seconds since launch, estimated from log anchors)", fill="black", font=fb)
    for b in bins:
        x = left + b["i"] * bw
        d.rectangle([x, top, x + max(bw - 1, 1), top + 44], fill=COL[b["status"]])
    d.text((10, top + 14), "Status", fill="black", font=font)
    for r, (cat, name, c) in enumerate(rows):
        y = top + 60 + 34 * r
        d.text((10, y + 4), name, fill="black", font=font)
        d.line([left, y + 12, left + n * bw, y + 12], fill=(220, 220, 220))
        for e in events:
            if e["cat"] == cat and e["kind"] != "handoff_total":
                x = left + e["t"] * bw
                d.rectangle([x, y + 2, x + 2, y + 22], fill=c)
    ya = top + 60 + 34 * len(rows)
    step = 5 if n <= 120 else 10
    for s in range(0, n + 1, step):
        x = left + s * bw
        d.line([x, top, x, ya], fill=(200, 200, 200))
        d.text((x - 6, ya + 4), str(s), fill="black", font=font)
    ff = summary.get("first_fault")
    if ff:
        x = left + ff["t"] * bw
        for yy in range(top - 10, ya, 8):
            d.line([x, yy, x, yy + 4], fill="black", width=3)
        d.text((max(left, x - 230), top - 28), f"crash point ~{ff['t']:.1f} s", fill="black", font=fb)
    lx = left
    for k, lab in (("green", "load progressing"), ("yellow", "slow"), ("red", "stall / crash"), ("grey", "no data")):
        d.rectangle([lx, ya + 34, lx + 16, ya + 50], fill=COL[k]); d.text((lx + 22, ya + 34), lab, fill="black", font=font)
        lx += 200
    im.save(path)
    return True


def _png_stdlib(bins, path):
    """Fallback: status strip only (no text) using zlib."""
    w, h = max(len(bins) * 8, 8), 40
    rgb = {k: bytes(int(v[i:i + 2], 16) for i in (1, 3, 5)) for k, v in COL.items()}
    raw = b"".join(b"\x00" + b"".join(rgb[bins[x // 8]["status"]] for x in range(w)) for _ in range(h))
    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    return False


def fmt(v, unit=""):
    return "<i>not available</i>" if v is None else f"{html.escape(str(v))}{unit}"


def write_html(summary, bins, events, path):
    s = summary
    E = html.escape
    def table(rows, head):
        return ("<table><tr>" + "".join(f"<th>{E(h)}</th>" for h in head) + "</tr>" +
                "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")
    last10 = table([(f"{e['t']:.2f}", e["line"], E(e["cat"]), E(e["kind"]), E(e["detail"][:160])) for e in s["last_10s"]],
                   ["t (s, est.)", "log line", "category", "kind", "detail"])
    loads = table([(f"{e['t']:.2f}", e["line"], E(e["kind"]), E(e["detail"][:160])) for e in s["load"]["last_events"]],
                  ["t (s, est.)", "log line", "kind", "path / detail"])
    imgs = table([(E(k), E(", ".join(f"{a}={b}" for a, b in sorted(v.items())))) for k, v in sorted(s["spu"]["per_image"].items())],
                 ["SPU image (img= id)", "counts"])
    sites = table([(x["site"], x["img"], x["entry"], x["stop"], x["line"]) for x in s["spu"]["interp_sites"]],
                  ["site", "img", "entry", "stop pc", "log line"])
    curve = ", ".join(f"{t}s:&ge;{n}" for t, n in s["spu"]["handoff_curve"])
    frames = table([(f["line"], f["flips"], f["rendered"], f["last_draws"], f["pending_draws"]) for f in s["draws"]["sf_frame"]],
                   ["log line", "flips", "rendered", "last_draws", "pending_draws"])
    pace = table([(p["line"], p["window_s"], p["fps"], p["avg"], p["max"], p["n50_100"], p["n100_250"], p["n250"]) for p in s["draws"]["pace"]],
                 ["log line", "window s", "fps", "avg ms", "max ms", "50-100 ms", "100-250 ms", ">=250 ms"])
    shots = table([(t, E(str(ti))) for t, ti in s["draws"]["screenshot_titles"]], ["shot t (s)", "window title (FPS / draws)"])
    hle = table([(h["t"], h["line"], h["seq"], h["tid"], h["nid"]) for h in s["hle"]["last_calls"]],
                ["t (s, est.)", "log line", "hle#", "tid", "NID"])
    ff = s["first_fault"]
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Load Trace Doctor - {E(s['label'])}</title>
<style>body{{font-family:Segoe UI,Arial;margin:20px;color:#222}} table{{border-collapse:collapse;margin:6px 0 18px;font-size:12px}}
td,th{{border:1px solid #ccc;padding:3px 6px;vertical-align:top}} th{{background:#f0f0f0}} .warn{{background:#fff6d6;padding:8px;border:1px solid #e3b505}}
code{{background:#f4f4f4}}</style></head><body>
<h1>SAUD Load Trace Doctor v{VERSION} &mdash; {E(s['label'])}</h1>
<p class="warn"><b>Measure only.</b> Nothing was changed. All times are <b>estimates</b> interpolated between log anchors (the log has no per-line clock). Missing data is shown as "not available", never as zero.</p>
{svg_timeline(s, bins, events)}
<h2>Key facts</h2><ul>
<li>Log lines: {s['log_lines']:,}; estimated end: {s['est_end_s']} s (bounds {s['end_bounds_s']})</li>
<li>Renderer start: {fmt(s['renderer_start_s'], ' s')}; last renderer 1-s stat line: {fmt(s['last_renderer_stat_s'], ' s')}</li>
<li>First fault: {E(f"{ff['t']:.2f} s, line {ff['line']}: {ff['kind']} - {ff['detail']}") if ff else 'none'}</li>
<li>Crash call chain: <code>{E(s['crash_chain'] or 'not in log')}</code></li>
<li>File loads: {s['load']['opens']} opens, {s['load']['reads']} reads, {s['load']['stat_ok']} stat OK, {s['load']['stat_enoent']} stat missing, {s['load']['open_fail']} open failures</li>
<li>SPU interpreter hand-offs: &ge; {fmt(s['spu']['interp_handoffs_logged_max'])} (lower bound; power-of-two logging), distinct sites: {s['spu']['interp_distinct_sites']}</li>
<li>Guest lv2 memory allocations: {s['memory']['sys_alloc_events']} calls, {s['memory']['sys_alloc_bytes'] / 1048576:.1f} MiB</li>
<li>HLE trace lines: {s['hle']['trace_lines']:,}</li></ul>
<h2>Last ~10 s before the crash</h2>{last10}
<h2>Last file / load events</h2>{loads}
<h2>SPU: interpreter vs lifted</h2><p>Hand-off total curve (time est.): {curve or 'none'}</p>{sites}{imgs}<p>{E(s['spu']['lifted_note'])}</p>
<h2>Draws / presents (sampled, not per frame)</h2>{frames}{pace}{shots}
<p>D3D12 cumulative draw counter (last logged): {fmt(s['draws']['d3d_draw_counter_last'])}</p>
<h2>Last HLE calls (if HLE trace was on)</h2>{hle}
<h2>Not measured / needs runtime telemetry</h2><ul>{''.join('<li>' + E(x) + '</li>' for x in s['not_measured'])}</ul>
<h2>Time model</h2><ul>{''.join('<li>' + E(x) + '</li>' for x in s['time_model'])}</ul>
<h2>Flags seen in log</h2><p><code>{E(', '.join(f'{k}={v}' for k, v in s['env_flags_seen'].items()))}</code></p>
</body></html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


def cmd_parse(a):
    result = None
    if a.result:
        with open(a.result, encoding="utf-8") as f:
            result = json.load(f)
    label = a.label or os.path.splitext(os.path.basename(a.log))[0]
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.log)), "load_trace_doctor_" + label)
    os.makedirs(out, exist_ok=True)
    tr = parse_log(a.log)
    summary, bins = analyse(tr, result, label)
    summary["source_log"] = os.path.abspath(a.log)
    summary["source_result"] = os.path.abspath(a.result) if a.result else None
    write_csv(tr, os.path.join(out, "events.csv"))
    write_bins(bins, os.path.join(out, "timeline_bins.csv"))
    with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1, default=str)
    write_html(summary, bins, tr.events, os.path.join(out, "report.html"))
    full = png_timeline(summary, bins, tr.events, os.path.join(out, "timeline.png"))
    print(f"[ltd] {label}: {tr.n_lines:,} lines, {len(tr.events):,} events -> {out}")
    if not full:
        print("[ltd] Pillow not found: timeline.png is a status strip without labels; see report.html")
    return summary, bins, out


# ---------------------------------------------------------------- A/B
METRICS = [("crashed", "Crashed (fault seen)"), ("crash_t", "First fault time (s, est.)"),
           ("est_end_s", "Process end (s, est.)"), ("opens", "File opens"), ("reads", "File reads"),
           ("handoffs", "SPU interp hand-offs (>=)"), ("sites", "Distinct interp sites"),
           ("red_s", "Red seconds"), ("yellow_s", "Yellow seconds"), ("last_load", "Last load event")]


def run_metrics(summary, bins):
    ff = summary["first_fault"]
    le = summary["load"]["last_events"]
    return dict(crashed=bool(ff), crash_t=None if not ff else round(ff["t"], 2), est_end_s=summary["est_end_s"],
                opens=summary["load"]["opens"], reads=summary["load"]["reads"],
                handoffs=summary["spu"]["interp_handoffs_logged_max"], sites=summary["spu"]["interp_distinct_sites"],
                red_s=sum(1 for b in bins if b["status"] == "red"), yellow_s=sum(1 for b in bins if b["status"] == "yellow"),
                last_load=le[-1]["detail"][:90] if le else None)


def cmd_ab(a):
    base = os.path.dirname(os.path.abspath(a.manifest))
    with open(a.manifest, encoding="utf-8") as f:
        man = json.load(f)
    out = a.out or os.path.join(base, "ltd_ab_report")
    os.makedirs(out, exist_ok=True)
    trials = man["trials"]
    baseline = next(t for t in trials if t["name"] == man.get("baseline", trials[0]["name"]))
    problems, rows = [], []
    changed_keys = set()
    for t in trials:
        diff = sorted(k for k in set(t.get("settings", {})) | set(baseline.get("settings", {}))
                      if t.get("settings", {}).get(k) != baseline.get("settings", {}).get(k))
        t["_diff"] = diff
        if len(diff) > 1:
            problems.append(f"{t['name']} changes {len(diff)} variables ({', '.join(diff)}): only ONE per trial is allowed.")
        changed_keys.update(diff)
    if len(changed_keys) > 1:
        problems.append(f"Trials change different variables ({', '.join(sorted(changed_keys))}); compare one variable per manifest.")
    seq = man.get("sequence") or [t["name"] for t in trials]
    pat = "".join("A" if not next(t for t in trials if t["name"] == n)["_diff"] else "B" for n in seq)
    if not re.fullmatch(r"(AB)+A", pat):
        problems.append(f"Sequence pattern is {pat}; expected A/B/A (e.g. ABA or ABABA).")
    res = {}
    for t in trials:
        ns = argparse.Namespace(log=os.path.join(base, t["log"]), result=os.path.join(base, t["result"]) if t.get("result") else None,
                                out=os.path.join(out, t["name"]), label=t["name"])
        s, b, _ = cmd_parse(ns)
        res[t["name"]] = run_metrics(s, b)
    A = [res[n] for n, p in zip(seq, pat) if p == "A"]
    B = [res[n] for n, p in zip(seq, pat) if p == "B"]
    verdict = []
    for key, name in METRICS:
        va, vb = [r[key] for r in A], [r[key] for r in B]
        stable_a = len(set(map(str, va))) == 1
        stable_b = len(set(map(str, vb))) == 1
        if stable_a and stable_b and str(va[0]) != str(vb[0]):
            verdict.append(f"{name}: A={va[0]} vs B={vb[0]} (consistent difference)")
    concl = ("Inconclusive (manifest problems)" if problems else
             ("Consistent A/B differences found (see list) - one comparison set is not proof of cause" if verdict
              else "No consistent difference between A and B"))
    rep = dict(tool=f"SAUD Load Trace Doctor v{VERSION} A/B", synthetic=man.get("synthetic", False), variable=sorted(changed_keys),
               sequence=seq, pattern=pat, problems=problems, results=res, differences=verdict, conclusion=concl)
    with open(os.path.join(out, "ab_report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1)
    E = html.escape
    hdr = "".join(f"<th>{E(n)} ({p})</th>" for n, p in zip(seq, pat))
    body = "".join("<tr><td>" + E(name) + "</td>" + "".join(f"<td>{E(str(res[n][k]))}</td>" for n in seq) + "</tr>" for k, name in METRICS)
    page = (f"<!doctype html><html lang='en'><meta charset='utf-8'><title>LTD A/B</title><body style='font-family:Segoe UI,Arial'>"
            f"<h1>Load Trace Doctor A/B</h1>{'<p><b>SYNTHETIC DATA</b></p>' if man.get('synthetic') else ''}"
            f"<p>Variable: {E(', '.join(sorted(changed_keys)) or 'none')} | pattern {pat}</p>"
            f"<p><b>{E(concl)}</b></p><ul>{''.join('<li>' + E(x) + '</li>' for x in problems + verdict)}</ul>"
            f"<table border=1 cellpadding=4 style='border-collapse:collapse'><tr><th>metric</th>{hdr}</tr>{body}</table>"
            + "".join(f"<p><a href='{E(n)}/report.html'>{E(n)} report</a></p>" for n in seq) + "</body></html>")
    with open(os.path.join(out, "ab_report.html"), "w", encoding="utf-8") as f:
        f.write(page)
    print(f"[ltd-ab] {concl}")
    for p in problems:
        print("  problem:", p)


def main(argv=None):
    ap = argparse.ArgumentParser(description="SAUD Load Trace Doctor (measure only)")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("parse"); p.add_argument("log"); p.add_argument("--result"); p.add_argument("--out"); p.add_argument("--label")
    q = sp.add_parser("ab"); q.add_argument("manifest"); q.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "parse":
        cmd_parse(a)
    else:
        cmd_ab(a)


if __name__ == "__main__":
    main()
