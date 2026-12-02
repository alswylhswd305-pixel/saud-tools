"""saud.features -- feature registry with evidence-checked status (never a hand-written 'done').

  python -m saud features [--profile P]     -> docs/FEATURE_REGISTRY.md + knowledge/<P>/features_status.json
Status: VERIFIED (implemented + every 'verify' check passes) | IMPLEMENTED (code exists, evidence missing or none
defined) | IN PROGRESS | BLOCKED | NOT STARTED. A feature with no verify checks can never be VERIFIED.
"""
import argparse, collections, glob, json, os, re, sys, time

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(root, v):
    if "file" in v:
        return os.path.exists(os.path.join(root, v["file"])), v["file"]
    if "fixdb" in v:
        from saud.fixdb import FixDB
        r = FixDB().get(v["fixdb"])
        ok = bool(r) and r["status"] == "verified" or (bool(r) and r["status"] in ("candidate", "info") and r["key"].startswith("code."))
        return ok, f"Fix DB {v['fixdb']}: {r['status'] if r else 'missing'}"
    if "log" in v:
        rx = re.compile(v["log"])
        for p in sorted(glob.glob(os.path.join(root, "play_logs", v["glob"])), key=os.path.getmtime, reverse=True)[:60]:
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    for line in f:
                        if rx.search(line):
                            return True, f"{os.path.basename(p)}: {line.strip()[:90]}"
            except OSError:
                continue
        return False, f"no log line /{v['log']}/ in {v['glob']}"
    return False, "unknown check"


def evaluate(profile):
    prof = json.load(open(os.path.join(WS, "profiles", profile, "profile.json"), encoding="utf-8")); root = prof["root"]
    F = json.load(open(os.path.join(WS, "profiles", profile, "features.json"), encoding="utf-8"))["features"]
    out = []
    for f in F:
        res = [check(root, v) for v in f.get("verify", [])]
        st = {"implemented": "IMPLEMENTED", "in_progress": "IN PROGRESS", "blocked": "BLOCKED", "not_started": "NOT STARTED"}[f["state"]]
        if f["state"] == "implemented" and res and all(ok for ok, _ in res):
            st = "VERIFIED"
        out.append(dict(f, status=st, evidence=[e for _, e in res], failed=[e for ok, e in res if not ok]))
    return prof, out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud features"); ap.add_argument("--profile", default="strikeforce")
    a = ap.parse_args(argv)
    prof, rows = evaluate(a.profile); c = collections.Counter(r["status"] for r in rows)
    md = os.path.join(WS, "docs", "FEATURE_REGISTRY.md")
    with open(md, "w", encoding="utf-8") as f:
        f.write(f"# Feature registry: {prof['title']} Definitive PC Edition (generated {time.strftime('%Y-%m-%d %H:%M')} by `saud features`)\n\n")
        f.write("VERIFIED needs evidence found on disk (game log line, test, Fix DB record). IMPLEMENTED = built, not yet proven. "
                "Source: profiles/" + a.profile + "/features.json.\n\n")
        f.write("Totals: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())) + f" (of {len(rows)})\n\n")
        area = None
        for r in rows:
            if r["area"] != area:
                area = r["area"]; f.write(f"\n## {area}\n| feature | status | module | evidence / note |\n|---|---|---|---|\n")
            ev = "; ".join(r["evidence"][:2]) if r["status"] == "VERIFIED" else ("missing: " + "; ".join(r["failed"][:2]) if r["failed"] else "")
            note = " ".join(x for x in (ev, r.get("note", "")) if x).replace("|", "/")
            f.write(f"| {r['title']} | **{r['status']}** | {r['module']} | {note} |\n")
    json.dump(rows, open(os.path.join(WS, "knowledge", a.profile, "features_status.json"), "w", encoding="utf-8"), indent=1)
    print("[features] " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())) + f" -> {md}")
    for r in rows:
        if r["status"] == "IMPLEMENTED" and r["failed"]:
            print(f"  not proven: {r['id']}: {r['failed'][0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
