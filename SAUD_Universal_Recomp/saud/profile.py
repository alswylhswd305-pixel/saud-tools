"""SAUD Profile -- summary of the SPU/SPURS profile the SAUD runtime layer writes (2026-12-03).

The runtime (runtime_layer/src/saud_spu_channels.c, [saud-profile]) runs with SAUD_PROFILE=1 and writes a CSV
(SAUD_PROFILE_FILE, default saud_spu_profile.csv) every 2 s:

    # saud-profile v1 elapsed_ms=... lost=... deep=...
    kind,image_id,entry_pc,calls,exec_ns,wait_ns
    interp,803694320,0x00A2C,2097152,51234567890,1234567

kind: run (a lifted SPU entry run), interp (runtime-loaded code handed to the SPU interpreter), unlifted
(SPU_INTERP_UNLIFTED interpreter run), nowait (a wait with no open frame). exec_ns and wait_ns are each task's own
time: execution, and time blocked on channels, a full mailbox or an lv2 event receive.

Usage:
    python -m saud.profile PROFILE.csv [--top N] [--json]
    python -m saud profile PROFILE.csv [--top N] [--json]
"""
import argparse, json, sys

INTERPRETED = ("interp", "unlifted")


def parse(text):
    """Rows of a profile CSV as dicts; the header comment's numbers in 'meta'. Bad lines are skipped and counted."""
    rows, meta, bad = [], {}, 0
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        if ln.startswith("#"):
            for tok in ln[1:].split():
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    try:
                        meta[k] = float(v)
                    except ValueError:
                        meta[k] = v
            continue
        if ln.startswith("kind,"):
            continue
        p = ln.split(",")
        if len(p) != 6:
            bad += 1
            continue
        try:
            rows.append({"kind": p[0], "image_id": int(p[1]), "entry_pc": int(p[2], 16), "calls": int(p[3]),
                         "exec_ns": int(p[4]), "wait_ns": int(p[5])})
        except ValueError:
            bad += 1
    meta["bad_lines"] = bad
    return rows, meta


def merge(rows):
    """One row per (kind, image, entry): adds rows that repeat a key."""
    by = {}
    for r in rows:
        k = (r["kind"], r["image_id"], r["entry_pc"])
        if k in by:
            for f in ("calls", "exec_ns", "wait_ns"):
                by[k][f] += r[f]
        else:
            by[k] = dict(r)
    return list(by.values())


def top(rows, n=5):
    """The n tasks with the most total time (execution + wait); ties: more execution time first."""
    return sorted(merge(rows), key=lambda r: (-(r["exec_ns"] + r["wait_ns"]), -r["exec_ns"], r["image_id"],
                                             r["entry_pc"]))[:n]


def first_target(rows):
    """The task worth recompiling first: the interpreted task (interp / unlifted) with the most execution time.
    Wait time is left out on purpose: lifting code does not shorten a wait. None when nothing ran interpreted."""
    c = [r for r in merge(rows) if r["kind"] in INTERPRETED and r["exec_ns"] > 0]
    return max(c, key=lambda r: (r["exec_ns"], r["calls"])) if c else None


def label(r):
    return "%s img=%d entry=0x%05X" % (r["kind"], r["image_id"], r["entry_pc"])


def summary(rows, meta=None, n=5):
    meta = meta or {}
    lines = []
    tot_exec = sum(r["exec_ns"] for r in rows)
    tot_wait = sum(r["wait_ns"] for r in rows)
    if "elapsed_ms" in meta:
        lines.append("Profile time: %.1f s" % (float(meta["elapsed_ms"]) / 1000.0))
    lines.append("All SPU tasks: %d entries, exec %.1f ms, wait %.1f ms" % (len(merge(rows)), tot_exec / 1e6,
                                                                           tot_wait / 1e6))
    lines.append("Top %d SPU/SPURS tasks by total time (exec + wait):" % n)
    lines.append("  #  %-36s %12s %12s %12s %12s %10s" % ("task", "calls", "exec ms", "wait ms", "total ms",
                                                           "exec us/call"))
    for i, r in enumerate(top(rows, n), 1):
        per = (r["exec_ns"] / 1e3 / r["calls"]) if r["calls"] else 0.0
        lines.append("  %d  %-36s %12d %12.1f %12.1f %12.1f %10.2f" % (
            i, label(r), r["calls"], r["exec_ns"] / 1e6, r["wait_ns"] / 1e6, (r["exec_ns"] + r["wait_ns"]) / 1e6,
            per))
    t = first_target(rows)
    if t:
        share = 100.0 * t["exec_ns"] / tot_exec if tot_exec else 0.0
        lines.append("#1 to recompile first: %s (interpreted, exec %.1f ms = %.1f%% of all SPU exec time, %d calls)"
                     % (label(t), t["exec_ns"] / 1e6, share, t["calls"]))
    else:
        lines.append("#1 to recompile first: none (no interpreted SPU code ran)")
    for k in ("lost", "deep", "bad_lines"):
        if meta.get(k):
            lines.append("note: %s=%d" % (k, int(meta[k])))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud profile", description="Top SPU/SPURS tasks of a SAUD Profile CSV")
    ap.add_argument("file")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rows, meta = parse(open(a.file, encoding="utf-8", errors="replace").read())
    if a.json:
        t = first_target(rows)
        print(json.dumps({"meta": meta, "top": top(rows, a.top), "first_target": t}, indent=1))
    else:
        print(summary(rows, meta, a.top))
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
