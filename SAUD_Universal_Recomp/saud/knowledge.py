"""saud.knowledge -- SAUD Engineering Knowledge Recovery Engine (the project's memory; no conversation memory needed).

  python -m saud kb harvest   [--profile P] [--no-db]   recover every engineering discovery from the project into
                                                         knowledge/<P>/*.json + Fix DB records (read-only on sources)
  python -m saud kb diagnose  LOG|DIR ... [--generic]    match logs against the symptom library -> known cause, verified
                                                         fix, repair recipe (works on any game's logs with --generic)
  python -m saud kb repair    SIGNATURE [--run]          apply the repair recipe of a known symptom in a sandbox and
                                                         validate it (patch replay + tags + unit test / tool command)
  python -m saud kb patches   list|check [ID] | apply ID --input F --out F
                                                         registry of every fix script; check = replay on its documented
                                                         input and compare byte for byte with the source that was built
  python -m saud kb reproduce BUILD_DIR [--keep]         rebuild a manifest build from scratch in a scratch folder and
                                                         compare (timestamps normalised) with the shipped exe
  python -m saud kb handoff                              regenerate docs/AGENT_HANDOFF.md + AGENTS.md from the knowledge
  python -m saud kb report                               automation status: which discoveries are automated tools and
                                                         which still need manual engineering (docs/KNOWLEDGE_AUTOMATION.md)
  python -m saud kb selfcheck                            engine integrity: every command imports and runs, evidence paths
                                                         exist, patches replay, unit tests pass, launchers point to exes
Never writes into sfauto/fix*, exe_copies, saves or game files; outputs go to knowledge/, docs/, the Fix DB, scratch.
"""
import argparse, collections, difflib, glob, gzip, hashlib, json, os, re, shutil, struct, subprocess, sys, tempfile, time

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KB = os.path.join(WS, "knowledge")
SRC_EXT = (".c", ".cpp", ".h", ".hpp")
TAG_RE = re.compile(r"\[(sf-[A-Za-z0-9_\-]+)\]")
ENV_RE = re.compile(r'getenv\(\s*"([A-Z][A-Z0-9_]{2,})"\s*\)')
ADDR_RE = re.compile(r"\b0x0*([0-9A-Fa-f]{6,8})\b")
SKIP_DIRS = ("\\audits\\", "/audits/", "\\rc_cache\\", "\\exe_copies\\", "\\__pycache__\\", "\\CMakeFiles\\", "\\snap\\")


# ------------------------------------------------------------------------------------------------------------ helpers
def profile(name):
    p = json.load(open(os.path.join(WS, "profiles", name, "profile.json"), encoding="utf-8"))
    p["_name"] = name
    return p


def kbdir(name):
    d = os.path.join(KB, name); os.makedirs(d, exist_ok=True); return d


def rel(root, p):
    try: return os.path.relpath(p, root).replace("\\", "/")
    except ValueError: return p.replace("\\", "/")


def slug(s, n=48):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:n] or "x"


def read_text(p):
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rt", encoding="utf-8", errors="replace") as f:
        return f.read()


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False, sort_keys=True)


def fix_dirs(root):
    return sorted(d for d in glob.glob(os.path.join(root, "sfauto", "fix*")) if os.path.isdir(d))


def source_files(root):
    """patched sources of every fix folder + the shared upstream runtime/libs (current tree)"""
    out = []
    for d in fix_dirs(root) + [os.path.join(root, "ps3recomp", "runtime"), os.path.join(root, "ps3recomp", "libs")]:
        for p in glob.glob(os.path.join(d, "**", "*"), recursive=True):
            if p.endswith(SRC_EXT) and not any(s in p for s in SKIP_DIRS) and os.path.isfile(p) and "\\lift\\" not in p:
                out.append(p)
    return out


# ------------------------------------------------------------------------------------------------------------ harvest
KIND_RULES = [  # (path or tag regex, kind)
    (r"spu|ppu_loader|smc|n4\b|spuentry", "conversion"),
    (r"cellPad|kbm|sdl3|inswitch|bind|osk", "input"),
    (r"texrep|prompt", "ui"),
    (r"Atrac|atrac|cellAudio|audio|mix|voice|at3", "audio"),
    (r"SaveData|atomicsave|save", "system_library"),
    (r"maxdraws|gputime|pace|perf|mtvtx|wcfix|stripix|srvdedup|cbrange|pso|sc18|sw18|vslin|lfq|ft\b", "performance"),
    (r"rsx|d3d12|Gcm|gcm|vp_|fp_|shader|gamma|srgb|scissor|aniso|rscale|hidpi|shadow|attr|poly|tex", "graphics"),
]


def kind_for(tag, files):
    blob = tag + " " + " ".join(os.path.basename(f) for f in files)
    for rx, k in KIND_RULES:
        if re.search(rx, blob):
            return k
    return "fix"


def harvest_tags(root, files):
    tags = {}
    for p in files:
        try: lines = open(p, encoding="latin1").read().splitlines()
        except OSError: continue
        for i, line in enumerate(lines):
            for t in TAG_RE.findall(line):
                e = tags.setdefault(t, dict(files=set(), dirs=set(), lines=[], env=set(), first=None))
                e["files"].add(rel(root, p))
                m = re.match(r".*?[/\\]sfauto[/\\](fix[^/\\]+)", p)
                d = m.group(1) if m else "ps3recomp (shared)"
                e["dirs"].add(d)
                txt = line.strip()
                if len(e["lines"]) < 6 and txt not in e["lines"]: e["lines"].append(txt[:220])
                for j in range(max(0, i - 12), min(len(lines), i + 13)):
                    e["env"].update(ENV_RE.findall(lines[j]))
                mt = os.path.getmtime(p)
                if e["first"] is None or mt < e["first"][0]: e["first"] = (mt, d)
    out = {}
    for t, e in sorted(tags.items()):
        desc = max(e["lines"], key=lambda s: len(re.sub(r"[^A-Za-z ]", "", s))) if e["lines"] else ""
        out[t] = dict(first_fix_dir=e["first"][1], fix_dirs=sorted(e["dirs"]), files=sorted(e["files"])[:12],
                      n_files=len(e["files"]), env=sorted(e["env"]), description=desc, kind=kind_for(t, e["files"]))
    return out


def harvest_env(root, files):
    env = {}
    for p in files:
        try: s = open(p, encoding="latin1").read()
        except OSError: continue
        for n in set(ENV_RE.findall(s)):
            env.setdefault(n, dict(files=set(), launch_defaults={}, docs=[]))["files"].add(rel(root, p))
    for bat in glob.glob(os.path.join(root, "*.bat")) + glob.glob(os.path.join(root, "sfauto", "tools", "*.bat")):
        try: lines = open(bat, encoding="latin1").read().splitlines()
        except OSError: continue
        for line in lines:
            m = re.match(r'\s*(?:if not defined \S+ )?set "([A-Z][A-Z0-9_]+)=(.*)"', line, re.I)
            if m and m.group(1) in env:
                env[m.group(1)]["launch_defaults"][os.path.basename(bat)] = m.group(2)[:80]
            if line.lower().lstrip().startswith("rem"):
                for n in re.findall(r"\b([A-Z][A-Z0-9_]{3,})\b", line):
                    if n in env and len(env[n]["docs"]) < 3:
                        d = line.strip()[4:][:240]
                        if d not in env[n]["docs"]: env[n]["docs"].append(d)
    return {n: dict(files=sorted(e["files"])[:8], n_files=len(e["files"]), launch_defaults=dict(sorted(e["launch_defaults"].items())[-4:]),
                    in_launchers=len(e["launch_defaults"]), docs=e["docs"]) for n, e in sorted(env.items())}


def harvest_patches(root):
    """every patch_*.py; documented input from the build scripts ('python patch IN OUT' or 'Source = patch over DIR')"""
    calls = {}
    for b in glob.glob(os.path.join(root, "sfauto", "fix*", "*.ps1")):
        s = open(b, encoding="utf-8", errors="replace").read()
        var = dict(re.findall(r'^\$(\w+)\s*=\s*"([^"]+)"', s, re.M))
        def expand(x):
            for k, v in var.items(): x = x.replace("$" + k, v)
            return x.replace("$R", os.path.dirname(b)).replace("$S", os.path.join(root, "sfauto"))
        for m in re.finditer(r'patch_(\w+)\.py"\s+"([^"]+)"\s+"([^"]+)"', s):
            calls.setdefault(m.group(1), dict(input=expand(m.group(2)), output=expand(m.group(3)), script=rel(root, b)))
        for m in re.finditer(r"Source = patch_(\w+)\.py over (fix\w+)\\src(?:\\([\w.]+))?", s):
            calls.setdefault(m.group(1), dict(input_dir=os.path.join(root, "sfauto", m.group(2), "src"), file=m.group(3), script=rel(root, b)))
    out = {}
    for p in sorted(glob.glob(os.path.join(root, "sfauto", "fix*", "**", "patch_*.py"), recursive=True)):
        if any(s in p for s in SKIP_DIRS): continue
        s = open(p, encoding="utf-8", errors="replace").read()
        name = os.path.basename(p)[6:-3]; fixdir = rel(root, p).split("/")[1]
        argv = "sys.argv[2]" in s
        tags = sorted(set(TAG_RE.findall(s)))
        doc = (re.search(r'"""(.*?)(?:\n|""")', s, re.S) or [None, ""])[1].strip()[:200]
        targets = sorted(set(t for t in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*\.(?:c|cpp))\b", s) if t not in ("IN.c", "OUT.c")))
        c = calls.get(name, {})
        inp = c.get("input")
        if not inp and c.get("input_dir"):
            f = c.get("file") or next((t for t in targets if os.path.isfile(os.path.join(c["input_dir"], t))), None)
            inp = os.path.join(c["input_dir"], f) if f else None
        built = None
        if inp:
            cand = os.path.join(root, "sfauto", fixdir, "src", os.path.basename(inp))
            built = cand if os.path.isfile(cand) else None
        out[f"{fixdir}:{name}"] = dict(script=rel(root, p), fix_dir=fixdir, convention="argv IN OUT" if argv else "in-place (hard-coded path)",
                                       tags=tags, targets=targets[:4], doc=doc,
                                       input=rel(root, inp) if inp else None, built_source=rel(root, built) if built else None,
                                       documented_by=c.get("script"))
    return out


def merge_inferred(prof, patches):
    cp = os.path.join(KB, prof["_name"], "patch_inputs.json")
    if os.path.isfile(cp):
        for pid, v in json.load(open(cp)).items():
            if pid in patches and not (patches[pid].get("input") and os.path.isfile(os.path.join(prof["root"], patches[pid]["input"]))):
                patches[pid].update(v, input_inferred=True)
    return patches


def harvest_builds(root, journal):
    rows = {}
    for line in journal.splitlines():
        m = re.match(r"\|\s*\**([A-Za-z0-9_]+)\**[^|]*\|(.*?)\|(.*?)\|\s*$", line)
        if m and m.group(1) not in ("build",): rows.setdefault(m.group(1), (m.group(2).strip()[:300], m.group(3).strip()[:300]))
    out = {}
    for d in sorted(glob.glob(os.path.join(root, "sfauto", "exe_copies", "*"))):
        exe = os.path.join(d, "MyGameRecomp.exe")
        if not os.path.isfile(exe): continue
        n = os.path.basename(d); md5 = None; note = ""
        mp = os.path.join(d, "MD5.txt")
        if os.path.isfile(mp):
            t = open(mp, encoding="utf-8", errors="replace").read(); m = re.search(r"\b([0-9A-Fa-f]{32})\b", t)
            md5 = m.group(1).upper() if m else None; note = t.strip()[:200]
        what, status = rows.get(n, ("", ""))
        out[n] = dict(md5=md5, size=os.path.getsize(exe), manifest=os.path.isfile(os.path.join(d, "BUILD_MANIFEST.json")),
                      journal_what=what, journal_status=status, note=note,
                      launchers=sorted(os.path.basename(b) for b in glob.glob(os.path.join(root, "*.bat"))
                                       if ("exe_copies\\" + n + "\\") in open(b, encoding="latin1", errors="replace").read()))
    return out


def journal_sections(text):
    secs, cur = collections.OrderedDict(), None
    for line in text.splitlines():
        m = re.match(r"^#{2,3}\s+(.*)", line)
        if m: cur = m.group(1).strip(); secs[cur] = []; continue
        if cur is not None: secs[cur].append(line)
    return secs


def bullets(lines):
    out, cur = [], None
    for l in lines:
        if l.startswith("- "):
            cur = l[2:].strip(); out.append(cur)
        elif cur is not None and l.startswith("  ") and l.strip():
            out[-1] += " " + l.strip()
        else:
            cur = None
    return out


def harvest_lessons(root, prof):
    jp = os.path.join(root, "sfauto", "ENGINEERING_JOURNAL.md")
    secs = journal_sections(open(jp, encoding="utf-8", errors="replace").read()) if os.path.isfile(jp) else {}
    pick = lambda word: next((v for k, v in secs.items() if word in k.lower()), [])
    lessons = dict(facts=bullets(pick("verified facts")), failed=bullets(pick("failed approaches")),
                   pitfalls=bullets(pick("pitfalls")), open=[l.strip() for l in pick("open problems") if re.match(r"\s*\d+\.", l)])
    index = {}
    for j in prof.get("journals", []):
        p = os.path.join(root, j)
        if not os.path.isfile(p): continue
        for i, line in enumerate(open(p, encoding="utf-8", errors="replace").read().splitlines(), 1):
            if re.match(r"^#{2,3}\s", line): index.setdefault(j, []).append([i, line.lstrip("# ").strip()[:140]])
    return lessons, index


def harvest_addresses(root, prof):
    out = {}
    keys = re.compile(r"guest|function|table|buffer|TOC|module|position|struct|save|quest|entry", re.I)
    for j in prof.get("journals", []) + ["sfauto/tools/out/STATIC_COVERAGE_20261129.md"]:
        p = os.path.join(root, j)
        if not os.path.isfile(p): continue
        for i, line in enumerate(open(p, encoding="utf-8", errors="replace").read().splitlines(), 1):
            if not keys.search(line): continue
            for a in ADDR_RE.findall(line):
                v = int(a, 16)
                if v < 0x10000 or v > 0x40000000: continue
                e = out.setdefault(f"0x{v:08X}", [])
                ctx = f"{j}:{i}: " + re.sub(r"\s+", " ", line.strip())[:220]
                if len(e) < 4 and ctx not in e: e.append(ctx)
    return dict(sorted(out.items()))


def harvest_spu(root):
    out = {}
    sp = os.path.join(root, "sfauto", "tools", "out", "ghidra_spu", "SEEDS_20261129.json")
    if os.path.isfile(sp):
        for pid, v in json.load(open(sp)).items():
            out[pid] = dict(ghidra_seeds=v.get("seeds", []), resume_after_stop=v.get("after_stop_bi"), relifts=[])
    for rp in glob.glob(os.path.join(root, "sfauto", "fix*", "relift_report.json")):
        try: rep = json.load(open(rp))
        except ValueError: continue
        for pid, v in rep.items():
            e = out.setdefault(pid, dict(ghidra_seeds=[], resume_after_stop=None, relifts=[]))
            e["relifts"].append(dict(report=rel(root, rp), seeds=v.get("seeds"), lifter_rc=v.get("lifter_rc"),
                                     mismatches=v.get("mismatches", v.get("equiv", {}).get("mismatches") if isinstance(v.get("equiv"), dict) else None)))
    return dict(sorted(out.items()))


def doc_status(tag, docs):
    """verified / candidate / info from what the journals say on lines that name the tag (with the line as evidence)"""
    best = ("info", None)
    for j, lines in docs.items():
        for i, l in enumerate(lines, 1):
            if f"[{tag}]" in l:
                if re.search(r"VERIFIED|verified|\bPASS\b|accepted", l) and not re.search(r"not verified|unverified", l):
                    return "verified", f"{j}:{i}"
                if best[0] == "info" and re.search(r"CANDIDATE|candidate", l): best = ("candidate", f"{j}:{i}")
                if best[1] is None: best = (best[0], f"{j}:{i}")
    return best


def harvest(prof, write_db=True, quiet=False):
    root = prof["root"]; t0 = time.time(); D = kbdir(prof["_name"])
    files = source_files(root)
    jtxt = open(os.path.join(root, "sfauto", "ENGINEERING_JOURNAL.md"), encoding="utf-8", errors="replace").read()
    docs = {j: open(os.path.join(root, j), encoding="utf-8", errors="replace").read().splitlines()
            for j in prof.get("journals", []) if os.path.isfile(os.path.join(root, j))}
    K = dict(tags=harvest_tags(root, files), env=harvest_env(root, files), patches=merge_inferred(prof, harvest_patches(root)),
             builds=harvest_builds(root, jtxt), addresses=harvest_addresses(root, prof), spu=harvest_spu(root))
    K["lessons"], K["doc_index"] = harvest_lessons(root, prof)
    for t, e in K["tags"].items():
        e["status"], e["evidence_line"] = doc_status(t, docs)
    for name, obj in K.items():
        dump(os.path.join(D, name + ".json"), obj)
    summary = dict(source_files=len(files), tags=len(K["tags"]), env_switches=len(K["env"]), patches=len(K["patches"]),
                   builds=len(K["builds"]), addresses=len(K["addresses"]), spu_programs=len(K["spu"]),
                   facts=len(K["lessons"]["facts"]), failed=len(K["lessons"]["failed"]), pitfalls=len(K["lessons"]["pitfalls"]))
    dump(os.path.join(D, "summary.json"), summary)
    n_db = 0
    if write_db:
        from saud.fixdb import FixDB
        db = FixDB(); prov = dict(source="saud kb harvest", licence="SAUD-original", author="SAUD", game=prof.get("title_id"))
        for t, e in K["tags"].items():
            ev = [{"path": e["files"][0]}] + ([{"path": e["evidence_line"].rsplit(":", 1)[0], "line": e["evidence_line"].rsplit(":", 1)[1]}] if e["evidence_line"] else [])
            v0 = (db.get("code." + t) or {}).get("version")
            v = db.upsert("code." + t, dict(prov, kind=e["kind"], status=e["status"], title=f"[{t}] " + re.sub(r"^[/*#\s]+", "", e["description"])[:150],
                          component=", ".join(sorted(set(os.path.basename(f) for f in e["files"])))[:200], fix=e["description"],
                          evidence=ev, tags=[t, "harvested", e["first_fix_dir"]], requires={"arch": ["PPU", "SPU", "RSX", "HLE"]} if e["first_fix_dir"] else {},
                          note=f"env: {', '.join(e['env'][:8])}" if e["env"] else None), "harvest")
            n_db += v != v0
        for sect, kind in (("failed", "failed_experiment"), ("pitfalls", "tool"), ("facts", "fact")):
            for b in K["lessons"][sect]:
                key = f"lesson.{sect}.{slug(b, 40)}"
                v0 = (db.get(key) or {}).get("version")
                v = db.upsert(key, dict(prov, kind=kind, status="verified" if sect == "facts" else "info", title=b[:160], result=b,
                                        evidence=[{"path": "sfauto/ENGINEERING_JOURNAL.md"}], tags=["lesson", sect, "harvested"]), "harvest")
                n_db += v != v0
    if not quiet:
        print("[kb] harvest " + ", ".join(f"{k} {v}" for k, v in summary.items()) + f"; Fix DB records added/changed {n_db} ({time.time() - t0:.1f} s)")
        print(f"[kb] knowledge -> {rel(root, D) if D.startswith(root) else D}")
    return K, summary


def load_kb(prof, name):
    p = os.path.join(KB, prof["_name"], name + ".json")
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else {}


# ------------------------------------------------------------------------------------------------------------ diagnose
def signatures(prof=None, generic_only=False):
    sigs = json.load(open(os.path.join(KB, "signatures.json"), encoding="utf-8"))["signatures"]
    if prof and not generic_only:
        p = os.path.join(WS, "profiles", prof["_name"], "signatures.json")
        if os.path.isfile(p): sigs += json.load(open(p, encoding="utf-8"))["signatures"]
    for s in sigs: s["_rx"] = re.compile(s["regex"])
    return [s for s in sigs if s.get("generic") or not generic_only]


def log_files(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += sorted(glob.glob(os.path.join(p, "*.log")) + glob.glob(os.path.join(p, "*.log.gz")) + glob.glob(os.path.join(p, "*.txt")))
        elif os.path.isfile(p): out.append(p)
    return out


def diagnose(paths, prof=None, generic_only=False, newest=0):
    sigs = signatures(prof, generic_only); files = log_files(paths)
    if newest: files = sorted(files, key=os.path.getmtime)[-newest:]
    hits = {}
    for f in files:
        try:
            op = gzip.open if f.endswith(".gz") else open
            with op(f, "rt", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    for s in sigs:
                        m = s["_rx"].search(line)
                        if not m: continue
                        h = hits.setdefault(s["id"], dict(sig=s, count=0, sessions=set(), example=None, groups=collections.Counter()))
                        h["count"] += 1; h["sessions"].add(os.path.basename(f))
                        if h["example"] is None: h["example"] = (os.path.basename(f), line.strip()[:240])
                        if m.groups(): h["groups"][" ".join(g or "" for g in m.groups())] += 1
        except OSError:
            continue
    return files, hits


def fix_status(key):
    if not key: return None
    try:
        from saud.fixdb import FixDB
        r = FixDB().get(key)
        return (r["status"], r["title"][:90]) if r else ("missing", "")
    except Exception:
        return None


def print_diagnosis(files, hits):
    print(f"[kb] scanned {len(files)} log file(s); known symptoms found: {len(hits)}")
    for sid, h in sorted(hits.items(), key=lambda kv: ({"high": 0, "medium": 1, "low": 2, "info": 3}.get(kv[1]["sig"]["severity"], 4), kv[0])):
        s = h["sig"]; fs = fix_status(s.get("fix"))
        print(f"\n[{s['severity'].upper()}] {sid}: {s['title']}  ({h['count']} line(s) in {len(h['sessions'])} session(s))")
        print(f"  example  {h['example'][0]}: {h['example'][1]}")
        if h["groups"]: print("  sites    " + ", ".join(f"{k} x{v}" for k, v in h["groups"].most_common(5)))
        print(f"  cause    {s['cause']}")
        print(f"  fix      {s['solution']}" + (f"  [Fix DB {s['fix']}: {fs[0]}]" if fs else ""))
        r = s.get("recipe", {})
        print(f"  repair   {r.get('type', 'manual')}: {r.get('command') or r.get('patch') or r.get('steps') or r.get('env') or ''}")


# ------------------------------------------------------------------------------------------------------------ patches
def _run_patch(root, entry, inp, out):
    script = os.path.join(root, entry["script"])
    if entry["convention"].startswith("argv"):
        r = subprocess.run([sys.executable, "-I", "-B", script, inp, out], capture_output=True, text=True, timeout=300)
        return r.returncode, (r.stdout + r.stderr)[-600:]
    # legacy in-place script: run a sandbox copy whose hard-coded path P points at a copy of the input
    with open(script, encoding="utf-8", errors="replace") as f: s = f.read()
    shutil.copy2(inp, out)
    s2, n = re.subn(r"^P\s*=.*$", lambda m: "P = " + repr(out), s, count=1, flags=re.M)   # lambda: no escape processing
    if not n: return 2, "no 'P = ...' line to redirect"
    tmp = out + ".patcher.py"
    with open(tmp, "w", encoding="utf-8") as f: f.write(s2)
    r = subprocess.run([sys.executable, "-I", "-B", tmp], capture_output=True, text=True, timeout=300, cwd=os.path.dirname(script))
    os.remove(tmp)
    return r.returncode, (r.stdout + r.stderr)[-600:]


def _norm(b):
    return b.replace(b"\r\n", b"\n")


def patch_infer(prof, only=None):
    """recover the lost input of a patch: try every copy of its target file from the other fix folders / upstream and
    keep the one whose replay gives the built source byte for byte. Result cached in knowledge/<P>/patch_inputs.json
    (merged by harvest), so the provenance is recovered once and kept."""
    root = prof["root"]; P = load_kb(prof, "patches"); cache_p = os.path.join(kbdir(prof["_name"]), "patch_inputs.json")
    cache = json.load(open(cache_p)) if os.path.isfile(cache_p) else {}
    tmp = tempfile.mkdtemp(prefix="saud_infer_"); found = 0
    try:
        for pid, e in sorted(P.items()):
            if (only and only not in pid) or (e.get("input") and os.path.isfile(os.path.join(root, e["input"]))): continue
            fixdir = os.path.join(root, "sfauto", e["fix_dir"])
            built = [p for p in glob.glob(os.path.join(fixdir, "src", "*")) + glob.glob(os.path.join(fixdir, "build", "*.c"))
                     if p.endswith(SRC_EXT) and any(("[" + t + "]").encode() in open(p, "rb").read() for t in e["tags"])]
            hit = None
            for b in built:
                n = os.path.basename(b); bb = _norm(open(b, "rb").read())
                cands = [c for c in glob.glob(os.path.join(root, "sfauto", "fix*", "src", n)) + glob.glob(os.path.join(root, "sfauto", "fix*", "build", n))
                         + glob.glob(os.path.join(root, "ps3recomp", "**", n), recursive=True)
                         if os.path.abspath(c) != os.path.abspath(b) and not any(s in c for s in SKIP_DIRS) and os.path.getmtime(c) <= os.path.getmtime(b) + 1]
                for c in sorted(cands, key=os.path.getmtime, reverse=True)[:40]:
                    out = os.path.join(tmp, "o" + os.path.splitext(n)[1])
                    try: rc, _ = _run_patch(root, e, c, out)
                    except subprocess.TimeoutExpired: continue
                    if rc == 0 and os.path.isfile(out) and _norm(open(out, "rb").read()) == bb:
                        hit = (c, b); break
                    if os.path.isfile(out): os.remove(out)
                if hit: break
            if hit:
                found += 1; cache[pid] = dict(input=rel(root, hit[0]), built_source=rel(root, hit[1]))
                print(f"FOUND    {pid:42} input {rel(root, hit[0])} -> {rel(root, hit[1])}")
            else:
                print(f"NOTFOUND {pid:42} ({len(built)} built file(s) with its tags; no candidate reproduces them)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    dump(cache_p, cache)
    for pid, v in cache.items():
        if pid in P: P[pid].update(v, input_inferred=True)
    dump(os.path.join(kbdir(prof["_name"]), "patches.json"), P)
    print(f"[kb] inferred inputs: {found} new, {len(cache)} cached")
    return cache


def patch_check(prof, only=None, verbose=True):
    """replay each registered patch on its documented input; PASS = same bytes as the source that was built + tags present.
    Then replay on its own output: a correct patch refuses or changes nothing (idempotent)."""
    root = prof["root"]; P = load_kb(prof, "patches"); res = {}
    tmp = tempfile.mkdtemp(prefix="saud_patch_")
    try:
        for pid, e in sorted(P.items()):
            if only and only not in pid: continue
            if not e.get("input") or not os.path.isfile(os.path.join(root, e["input"])):
                res[pid] = dict(result="NO-INPUT", detail="input of the original run is unknown or gone (legacy in-place edit)"); continue
            inp = os.path.join(root, e["input"]); out = os.path.join(tmp, slug(pid) + os.path.splitext(inp)[1])
            rc, log = _run_patch(root, e, inp, out)
            if rc or not os.path.isfile(out):
                res[pid] = dict(result="FAIL", detail=f"rc {rc}: {log.strip()[-200:]}"); continue
            o = open(out, "rb").read(); i = open(inp, "rb").read()
            missing = [t for t in e["tags"] if ("[" + t + "]").encode() not in o and ("[" + t + "]").encode() not in i]
            same = None
            if e.get("built_source") and os.path.isfile(os.path.join(root, e["built_source"])):
                b = open(os.path.join(root, e["built_source"]), "rb").read()
                same = o == b or o.replace(b"\r\n", b"\n") == b.replace(b"\r\n", b"\n")
            out2 = out + ".2"; rc2, _ = _run_patch(root, e, out, out2)
            idem = rc2 != 0 or (os.path.isfile(out2) and open(out2, "rb").read() == o)
            ok = same is True or (same is None and not missing)   # the built source is the truth; tag list only when no reference
            if same is True: missing = []
            res[pid] = dict(result="PASS" if ok and same else ("PASS-NOREF" if ok else "FAIL"),
                            detail=("reproduces the built source byte for byte" if same else "no built source to compare" if same is None else "output differs from the built source")
                                   + ("" if not missing else f"; tags missing {missing}") + ("" if idem else "; NOT idempotent (second run changes the file again)"),
                            idempotent=idem)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if verbose:
        for pid, r in res.items(): print(f"{r['result']:10} {pid:42} {r['detail']}")
        c = collections.Counter(r["result"] for r in res.values())
        print("[kb] patches: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    dump(os.path.join(kbdir(prof["_name"]), "patch_check.json"), res)
    return res


# ------------------------------------------------------------------------------------------------------------ diffs
def _udiff(a_lines, b_lines, name):
    return "".join(difflib.unified_diff(a_lines, b_lines, "a/" + name, "b/" + name, n=3))


def apply_udiff(text, diff):
    """apply a unified diff with exact context; a hunk may move (unique match of its old lines). Returns new text or
    raises ValueError naming the hunk that does not fit (= the fix needs manual porting to this source)."""
    lines = text.splitlines(keepends=True); out, pos = [], 0
    hunks = re.split(r"(?m)^@@ ", diff)[1:]
    for h in hunks:
        body = h.split("\n", 1)[1] if "\n" in h else ""
        old, new = [], []
        for l in body.splitlines(keepends=True):
            if l.startswith("\\"): continue
            tag, s = l[:1], l[1:]
            if tag in (" ", "-"): old.append(s)
            if tag in (" ", "+"): new.append(s)
        want = int(re.match(r"-(\d+)", h).group(1)) - 1
        def fits(i): return lines[i:i + len(old)] == old
        at = want if want >= pos and fits(want) else None
        if at is None:
            hits = [i for i in range(pos, len(lines) - len(old) + 1) if fits(i)] if old else [want]
            if len(hits) != 1: raise ValueError(f"hunk @@ {h.splitlines()[0][:40]} does not fit ({len(hits)} matches)")
            at = hits[0]
        out += lines[pos:at] + new; pos = at + len(old)
    return "".join(out + lines[pos:])


def diffs_export(prof):
    """(1) shared runtime: every locally modified ps3recomp file -> diff against the upstream base commit;
    (2) tags that only exist as direct source edits in a fix folder -> diff against the nearest earlier copy of the file
    that lacks the tag. Each diff is verified by re-applying it with apply_udiff (pure Python)."""
    root = prof["root"]; up = os.path.join(root, prof.get("upstream_src", "ps3recomp")); D = os.path.join(kbdir(prof["_name"]), "diffs")
    os.makedirs(D, exist_ok=True); T = load_kb(prof, "tags"); PC = load_kb(prof, "patch_check"); P = load_kb(prof, "patches")
    base = subprocess.run(["git", "-C", up, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    files = [l[3:].strip() for l in subprocess.run(["git", "-C", up, "status", "--porcelain"], capture_output=True, text=True).stdout.splitlines()
             if l[:2].strip() in ("M",) and l[3:].strip().endswith(SRC_EXT)]
    index = dict(upstream_base=base, upstream=[], fixdir=[])
    for f in files:
        a = subprocess.run(["git", "-C", up, "show", f"{base}:{f}"], capture_output=True).stdout.decode("latin1")
        b = open(os.path.join(up, f), encoding="latin1", newline="").read()
        d = _udiff(a.splitlines(keepends=True), b.splitlines(keepends=True), f)
        name = "upstream__" + f.replace("/", "__") + ".diff"; open(os.path.join(D, name), "w", encoding="latin1", newline="").write(d)
        ok = apply_udiff(a, d) == b
        index["upstream"].append(dict(file=f, diff=name, tags=sorted(set(TAG_RE.findall("".join(l for l in d.splitlines() if l.startswith("+"))))),
                                      lines=d.count("\n"), replays=ok))
    replayed = {t for pid, r in PC.items() if r["result"].startswith("PASS") for t in P.get(pid, {}).get("tags", [])}
    in_up = {t for e in index["upstream"] for t in e["tags"]}
    for t, e in sorted(T.items()):
        if t in replayed or t in in_up or e["first_fix_dir"].startswith("ps3recomp"): continue
        fd = os.path.join(root, "sfauto", e["first_fix_dir"], "src")
        for F in sorted(glob.glob(os.path.join(fd, "*"))):
            if not F.endswith(SRC_EXT): continue
            fb = open(F, encoding="latin1", newline="").read()
            if f"[{t}]" not in fb: continue
            n = os.path.basename(F)
            cands = [c for c in glob.glob(os.path.join(root, "sfauto", "fix*", "src", n)) if os.path.getmtime(c) < os.path.getmtime(F)
                     and f"[{t}]" not in open(c, encoding="latin1").read()]
            cands += [os.path.join(dp, n) for dp, _, fs in os.walk(up) if n in fs and ".git" not in dp][:1]
            if not cands: continue
            fl = fb.splitlines(keepends=True); fs_ = set(fl)
            best = min(cands, key=lambda c: len(fs_.symmetric_difference(open(c, encoding="latin1", newline="").read().splitlines(keepends=True))))
            cb = open(best, encoding="latin1", newline="").read()
            d = _udiff(cb.splitlines(keepends=True), fl, n)
            bundled = sorted(set(TAG_RE.findall("".join(l for l in d.splitlines() if l.startswith("+")))))
            name = f"fix__{t}__{n}.diff"; open(os.path.join(D, name), "w", encoding="latin1", newline="").write(d)
            index["fixdir"].append(dict(tag=t, file=rel(root, F), base=rel(root, best), diff=name, bundles=bundled,
                                        lines=d.count("\n"), replays=apply_udiff(cb, d) == fb))
    dump(os.path.join(D, "index.json"), index)
    u = index["upstream"]; x = index["fixdir"]
    print(f"[kb] diffs: shared runtime {len(u)} files vs upstream {base[:8]} ({sum(e['replays'] for e in u)} replay); "
          f"fix-folder source edits {len(x)} ({sum(e['replays'] for e in x)} replay, {len({e['tag'] for e in x})} tags) -> {D}")
    return index


def diffs_check(prof):
    """the shared-runtime patch set applied to a CLEAN export of the upstream base commit must give today's files"""
    root = prof["root"]; up = os.path.join(root, prof.get("upstream_src", "ps3recomp")); D = os.path.join(kbdir(prof["_name"]), "diffs")
    idx = json.load(open(os.path.join(D, "index.json"))); ok = bad = 0
    for e in idx["upstream"]:
        a = subprocess.run(["git", "-C", up, "show", f"{idx['upstream_base']}:{e['file']}"], capture_output=True).stdout.decode("latin1")
        try:
            got = apply_udiff(a, open(os.path.join(D, e["diff"]), encoding="latin1", newline="").read())
            same = got == open(os.path.join(up, e["file"]), encoding="latin1", newline="").read()
        except ValueError as ex:
            same = False; print("  ", e["file"], ex)
        ok += same; bad += not same
    print(f"[kb] upstream patch set on clean {idx['upstream_base'][:8]}: {ok} reproduce today's file, {bad} differ")
    return bad


# ------------------------------------------------------------------------------------------------------------ repair
def repair(prof, sid, run=False):
    s = next((x for x in signatures(prof) if x["id"] == sid), None)
    if not s: print("unknown signature", sid); return 2
    r = s.get("recipe", {"type": "manual"}); root = prof["root"]
    print(f"[kb] repair {sid}: {s['title']}\n  recipe {r['type']}")
    if r["type"] == "patch":
        res = patch_check(prof, r["patch"])
        ok = res and all(v["result"].startswith("PASS") for v in res.values())
        if ok and r.get("test"):
            print("  test:", r["test"])
            if run:
                rc = subprocess.call(r["test"], shell=True, cwd=root); ok = rc == 0
                print("  test", "PASS" if ok else f"FAIL rc {rc}")
        print("  validated" if ok else "  NOT validated"); return 0 if ok else 1
    if r["type"] in ("command", "spu-relift"):
        print("  command:", r["command"])
        if not run: print("  (dry run: add --run to execute; offline only, never touches stable builds)"); return 0
        rc = subprocess.call(r["command"], shell=True, cwd=WS if r["command"].startswith("python -m saud") else root)
        print("  done rc", rc); return rc
    if r["type"] == "env":
        bats = glob.glob(os.path.join(root, "PLAY_*.bat"))
        for k, v in r["env"].items():
            lacking = [os.path.basename(b) for b in bats if not re.search(rf'set "{k}=', open(b, encoding="latin1", errors="replace").read())]
            print(f"  set {k}={v}   launchers without it: {len(lacking)} {lacking[:6]}")
        print("  (launchers are not edited automatically: stable launchers stay as they are)"); return 0
    print("  manual steps:", r.get("steps", s["solution"])); return 0


# ------------------------------------------------------------------------------------------------------------ reproduce
def _normalise_pe(b):
    """zero the COFF TimeDateStamp and the optional-header CheckSum (the only bytes a re-link changes)"""
    b = bytearray(b)
    if b[:2] == b"MZ":
        pe = struct.unpack_from("<I", b, 0x3C)[0]
        if b[pe:pe + 4] == b"PE\0\0":
            struct.pack_into("<I", b, pe + 8, 0); struct.pack_into("<I", b, pe + 24 + 64, 0)
    elif len(b) > 8:      # COFF object
        struct.pack_into("<I", b, 4, 0)
    return hashlib.sha256(bytes(b)).hexdigest()


def reproduce(prof, build_dir, keep=False):
    root = prof["root"]; X = os.path.join(root, build_dir) if not os.path.isabs(build_dir) else build_dir
    bm = json.load(open(os.path.join(X, "BUILD_MANIFEST.json")))
    problems = []
    for c in bm["components"]:
        if c.get("kind") in ("swap", "add") and "cache_key" not in c and c.get("sha256") and os.path.isfile(c["path"]):
            if hashlib.sha256(open(c["path"], "rb").read()).hexdigest() != c["sha256"]:
                problems.append(f"prebuilt object changed since the build: {c['name']}")
    scratch = tempfile.mkdtemp(prefix="saud_repro_")
    sys.path.insert(0, WS); from saud import builder
    t0 = time.time()
    try:
        exe = builder.build(os.path.join(root, bm["manifest"]), out_name="repro", scratch=scratch)
        ship = os.path.join(X, "MyGameRecomp.exe")
        a, b = _normalise_pe(open(exe, "rb").read()), _normalise_pe(open(ship, "rb").read())
        same = a == b
        print(f"[kb] reproduce {os.path.basename(X)}: rebuilt from source in {time.time() - t0:.0f} s; exe "
              f"{'IDENTICAL (timestamp/checksum normalised)' if same else 'DIFFERENT'}; prebuilt object drift {len(problems)}")
        for p in problems: print("  ", p)
        dump(os.path.join(kbdir(prof["_name"]), "reproduce_" + os.path.basename(X) + ".json"),
             dict(build=os.path.basename(X), identical=same, drift=problems, seconds=round(time.time() - t0), when=time.strftime("%Y-%m-%d %H:%M")))
        return 0 if same and not problems else 1
    finally:
        if not keep: shutil.rmtree(scratch, ignore_errors=True)


# ------------------------------------------------------------------------------------------------------------ selfcheck
SUBCOMMANDS = ["fixdb stats", "tools --json", "find-spu --help", "formal --help", "pipeline --help", "prompts --help",
               "build --help", "kb --help"]


def selfcheck(prof, quick=False):
    root = prof["root"]; rows = []
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    for c in SUBCOMMANDS:
        r = subprocess.run([sys.executable, "-m", "saud"] + c.split(), capture_output=True, text=True, cwd=WS, timeout=300, env=env)
        rows.append(("command", f"saud {c}", r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()[-1][:120] if (r.stdout + r.stderr).strip() else ""))
    from saud.fixdb import FixDB
    miss = [(x["key"], e["path"]) for x in FixDB().search() for e in (x.get("evidence") or []) if not os.path.exists(os.path.join(root, e["path"]))]
    rows.append(("evidence", "Fix DB evidence paths exist", not miss, f"{len(miss)} missing " + str(miss[:3])))
    for b in sorted(glob.glob(os.path.join(root, "PLAY_*.bat"))):
        m = re.search(r'"%SF%\\(sfauto\\exe_copies\\[^"]+?\\MyGameRecomp\.exe)"', open(b, encoding="latin1", errors="replace").read())
        if m: rows.append(("launcher", os.path.basename(b), os.path.isfile(os.path.join(root, m.group(1))), m.group(1)))
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], capture_output=True, text=True, cwd=WS, timeout=900)
    rows.append(("tests", "unit tests (tests/)", r.returncode == 0, (r.stderr.strip().splitlines() or [""])[-1][:120]))
    if not quick:
        res = patch_check(prof, verbose=False)
        bad = [k for k, v in res.items() if v["result"] == "FAIL"]
        rows.append(("patches", "registered patches replay", not bad, f"{sum(v['result'].startswith('PASS') for v in res.values())} pass, "
                     f"{len(bad)} fail {bad[:3]}, {sum(v['result'] == 'NO-INPUT' for v in res.values())} legacy without input"))
        old = load_kb(prof, "summary"); _, new = harvest(prof, write_db=False, quiet=True)
        rows.append(("knowledge", "knowledge files up to date", old == new, "" if old == new else f"stale: run 'saud kb harvest' ({old} -> {new})"))
    for kind, name, ok, info in rows:
        print(f"{'OK  ' if ok else 'FAIL'} {kind:9} {name:44} {info}")
    bad = sum(not r[2] for r in rows); print(f"[kb] selfcheck: {len(rows) - bad} ok, {bad} failing")
    dump(os.path.join(kbdir(prof["_name"]), "selfcheck.json"), [dict(kind=a, name=b, ok=c, info=d) for a, b, c, d in rows])
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------------------ report
def automation_rows(prof):
    """every discovery -> AUTOMATED | DETECT+GUIDE | TOOL-ASSISTED | MANUAL, with the tool that carries it"""
    root = prof["root"]; T = load_kb(prof, "tags"); P = load_kb(prof, "patches"); PC = load_kb(prof, "patch_check")
    sigs = signatures(prof)
    sig_by_tag = collections.defaultdict(list)
    for s in sigs:
        for t in s.get("tags", []): sig_by_tag[t].append(s)
    patch_by_tag = collections.defaultdict(list)
    for pid, e in P.items():
        for t in e["tags"]:
            if e["fix_dir"] in T.get(t, {}).get("fix_dirs", []) or True: patch_by_tag[t].append(pid)
    DX = {}
    dp = os.path.join(KB, prof["_name"], "diffs", "index.json")
    if os.path.isfile(dp):
        idx = json.load(open(dp))
        for e in idx.get("fixdir", []):
            if e["replays"]: DX.setdefault(e["tag"], []).append(("fix", e))
        for e in idx.get("upstream", []):
            if e["replays"]:
                for t in e["tags"]: DX.setdefault(t, []).append(("upstream", e))
    rows = []
    for t, e in sorted(T.items()):
        pids = [p for p in patch_by_tag.get(t, []) if P[p]["fix_dir"] == e["first_fix_dir"]] or patch_by_tag.get(t, [])
        if not [p for p in pids if PC.get(p, {}).get("result", "").startswith("PASS")] and t in DX:
            kind_, d = DX[t][0]
            others = [x for x in (d.get("bundles") or d.get("tags") or []) if x != t]
            if kind_ == "upstream":
                lvl, how = "AUTOMATED", f"shared-runtime patch {d['diff']} replays on clean upstream" + (f" (with {len(others)} other tags)" if others else "")
            elif not others:
                lvl, how = "AUTOMATED", f"extracted diff {d['diff']} replays byte-exact"
            else:
                lvl, how = "TOOL-ASSISTED", f"extracted diff {d['diff']} replays, but bundles {len(others)} other tag(s): split by hand to reuse alone"
            rows.append(dict(discovery=f"[{t}]", kind=e["kind"], status=e["status"], level=lvl, carried_by=how, first=e["first_fix_dir"]))
            continue
        replay = [p for p in pids if PC.get(p, {}).get("result", "").startswith("PASS")]
        auto_sig = [s for s in sig_by_tag.get(t, []) if s.get("recipe", {}).get("type") in ("patch", "command", "spu-relift")]
        if replay and (auto_sig or e["kind"] != "fix"):
            lvl, how = "AUTOMATED", f"patch {replay[0]} replays byte-exact" + (f"; detected by {auto_sig[0]['id']}" if auto_sig else "")
        elif replay:
            lvl, how = "AUTOMATED", f"patch {replay[0]} replays byte-exact"
        elif sig_by_tag.get(t):
            lvl, how = "DETECT+GUIDE", f"signature {sig_by_tag[t][0]['id']} (repair {sig_by_tag[t][0].get('recipe', {}).get('type', 'manual')})"
        elif pids:
            lvl, how = "TOOL-ASSISTED", f"patch script {pids[0]} ({PC.get(pids[0], {}).get('result', 'not checked')})"
        else:
            lvl, how = "MANUAL", "source edit only (no patch script): " + ", ".join(e["fix_dirs"][:2])
        rows.append(dict(discovery=f"[{t}]", kind=e["kind"], status=e["status"], level=lvl, carried_by=how, first=e["first_fix_dir"]))
    for s in sigs:
        if not s.get("tags"):
            r = s.get("recipe", {}).get("type", "manual")
            rows.append(dict(discovery=s["title"], kind="diagnosis", status="verified" if s.get("fix") else "info",
                             level="AUTOMATED" if r in ("command", "spu-relift", "patch") else "DETECT+GUIDE",
                             carried_by=f"signature {s['id']} -> {r}", first=s.get("fix") or ""))
    extra = [  # engine-level discoveries carried by commands (each verified by its own unit test or run)
        ("SPU missed entries: resume word after stop", "conversion", "AUTOMATED", "saud find-spu --resume (reproduces the 36 fixN35/fixN27 seeds) -> relift_ghidra.py --equiv"),
        ("SPU missed entries: Ghidra cross-check", "conversion", "AUTOMATED", "saud find-spu (sf_ghidra_spu.py)"),
        ("Interpreter fallback sites in play logs", "conversion", "AUTOMATED", "saud pipeline scan (now also 'microstep' hand-offs)"),
        ("Release candidate from one manifest", "tool", "AUTOMATED", "saud build + saud kb reproduce"),
        ("Toolchain / environment drift", "tool", "AUTOMATED", "saud tools snapshot|verify|plan"),
        ("Button prompt art from the game's own textures", "ui", "AUTOMATED", "saud prompts build|keys"),
        ("Build gate (harness noise = INCONCLUSIVE, crowd median)", "test_result", "AUTOMATED", "saud pipeline gate"),
        ("Atomic save writes", "system_library", "AUTOMATED", "fixN32 patch + test_atomicsave.c (11 checks)"),
    ]
    for d, k, lvl, how in extra:
        rows.append(dict(discovery=d, kind=k, status="verified", level=lvl, carried_by=how, first=""))
    L = load_kb(prof, "lessons")
    for b in L.get("failed", []):
        rows.append(dict(discovery=b[:110], kind="failed_experiment", status="info", level="MANUAL", carried_by="Fix DB lesson (do not repeat)", first=""))
    return rows


def report(prof):
    rows = automation_rows(prof); c = collections.Counter(r["level"] for r in rows)
    S = load_kb(prof, "summary")
    out = os.path.join(WS, "docs", "KNOWLEDGE_AUTOMATION.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"# Knowledge automation status (generated {time.strftime('%Y-%m-%d %H:%M')} by `saud kb report`)\n\n")
        f.write("Levels: **AUTOMATED** = a tool detects/applies/replays it and checks the result; **DETECT+GUIDE** = logs are "
                "recognised automatically, the repair is guided; **TOOL-ASSISTED** = a script exists but needs a person to run "
                "or check it; **MANUAL** = knowledge only (source edits without a patch script, lessons).\n\n")
        f.write(f"Recovered: {S}\n\nTotals: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())) + "\n\n")
        f.write("| discovery | kind | status | level | carried by |\n|---|---|---|---|---|\n")
        order = {"AUTOMATED": 0, "DETECT+GUIDE": 1, "TOOL-ASSISTED": 2, "MANUAL": 3}
        for r in sorted(rows, key=lambda r: (order[r["level"]], r["kind"], r["discovery"])):
            f.write(f"| {r['discovery'].replace('|', '/')} | {r['kind']} | {r['status']} | {r['level']} | {r['carried_by'].replace('|', '/')} |\n")
    print(f"[kb] report: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())) + f" -> {out}")
    return rows


# ------------------------------------------------------------------------------------------------------------ handoff
def handoff(prof):
    root = prof["root"]; S = load_kb(prof, "summary"); B = load_kb(prof, "builds"); L = load_kb(prof, "lessons")
    E = load_kb(prof, "env"); A = load_kb(prof, "addresses"); SC = load_kb(prof, "selfcheck")
    from saud.fixdb import FixDB
    db = FixDB(); st = db.stats()
    out = os.path.join(WS, "docs", "AGENT_HANDOFF.md")
    cs = os.path.join(WS, "docs", "COMPLETION_STATUS.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"# Agent handoff: {prof['title']} ({prof['title_id']}) — generated {time.strftime('%Y-%m-%d %H:%M')} by `saud kb handoff`\n\n")
        f.write("Everything here is regenerated from the project's own files; rerun `python -m saud kb harvest && python -m saud kb handoff` "
                "after any change. Do not rely on chat history.\n\n## Rules (owner)\n")
        for r in ["Never modify original game files, personal saves or stable builds (stable = " + prof.get("stable_build", "?") + "). Automated tests use sandbox save copies (PS3_GAMEDATA_ROOT).",
                  "One game instance at a time; never close a process you did not start; no GPU tests while the owner plays.",
                  "Only commercially usable licences (MIT/BSD/Apache/Zlib preferred); LGPL only as the separate at3.dll; no GPL/AGPL in the product.",
                  "Ask before installing software, admin rights, purchases, licensing decisions. Never publish to GitHub.",
                  "Never fake results; harness errors are INCONCLUSIVE, not PASS or FAIL. Do not claim 100% without measured evidence.",
                  "Extend existing tools (saud package) instead of adding standalone scripts."]:
            f.write(f"- {r}\n")
        f.write("\n## Start here\n```\ncd SAUD_Universal_Recomp\npython -m saud kb selfcheck          # engine integrity\n"
                "python -m saud pipeline report       # release checklist -> docs/COMPLETION_STATUS.md\n"
                "python -m saud kb diagnose ..\\play_logs --newest 5\npython -m saud build profiles/strikeforce/rc.json --out rcN\n"
                "python -m saud kb reproduce sfauto/exe_copies/rc1\npython -m saud tools verify\n```\n")
        f.write(f"\n## Knowledge recovered\n{json.dumps(S)}\n\nFix DB: {json.dumps(st)}\n")
        f.write("\nFiles: `SAUD_Universal_Recomp/knowledge/" + prof["_name"] + "/` tags.json (every [sf-*] code fix: where, env switches, status), "
                "env.json (every getenv switch + launcher defaults + docs), patches.json + patch_check.json (replayable fixes), builds.json, "
                "addresses.json (guest address map), spu.json, lessons.json (facts, failed approaches, pitfalls), doc_index.json.\n")
        f.write("\n## Builds\n| build | md5 | launcher | journal status |\n|---|---|---|---|\n")
        for n, b in sorted(B.items(), key=lambda kv: kv[0]):
            if n.startswith(("native_n2", "native_n3", "rc", "release", "golden_g7")):
                f.write(f"| {n} | {b['md5']} | {', '.join(b['launchers'][:2])} | {b['journal_status'][:120].replace('|', '/')} |\n")
        if os.path.isfile(cs):
            t = open(cs, encoding="utf-8").read(); i = t.find("## Open problems")
            if i >= 0: f.write("\n" + t[i:t.find("## Release checklist")].strip() + "\n")
        f.write("\n## Failed approaches (do not repeat)\n" + "".join(f"- {b}\n" for b in L.get("failed", [])))
        f.write("\n## Tooling pitfalls\n" + "".join(f"- {b}\n" for b in L.get("pitfalls", [])))
        key = [n for n in ("0x00D69038", "0x008D3800", "0x004A21D0", "0x00817E20") if n in A]
        f.write("\n## Key guest addresses\n" + "".join(f"- {n}: {A[n][0]}\n" for n in key))
        f.write(f"\n## Env switches\n{len(E)} switches; most used in launchers: " +
                ", ".join(n for n, e in sorted(E.items(), key=lambda kv: -kv[1]["in_launchers"])[:25]) + "\n")
        if SC:
            f.write("\n## Last selfcheck\n" + "".join(f"- {'OK' if r['ok'] else 'FAIL'} {r['kind']} {r['name']} {r['info']}\n" for r in SC))
    agents = os.path.join(root, "AGENTS.md")
    with open(agents, "w", encoding="utf-8") as f:
        f.write("# AGENTS.md — read before working on this project\n\n"
                "Project: native Windows PC edition of Dynasty Warriors: Strikeforce (BLUS30471) on the SAUD Universal Recomp Engine.\n\n"
                "1. Read `SAUD_Universal_Recomp/docs/AGENT_HANDOFF.md` (generated: rules, builds, open problems, pitfalls).\n"
                "2. Run `cd SAUD_Universal_Recomp && python -m saud kb selfcheck` before changing anything.\n"
                "3. The project memory is `SAUD_Universal_Recomp/knowledge/` + the Fix DB (`python -m saud fixdb search TEXT`) + "
                "`sfauto/ENGINEERING_JOURNAL.md`. After work: `python -m saud kb harvest && python -m saud kb handoff`.\n"
                "4. Stable build and personal saves are untouchable; tests run on sandbox copies.\n")
    cl = os.path.join(root, "CLAUDE.md")
    if not os.path.exists(cl):
        open(cl, "w", encoding="utf-8").write("@AGENTS.md\n")
    print(f"[kb] handoff -> {out}; {agents}")
    return out


# ------------------------------------------------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud kb")
    ap.add_argument("sub", choices=["harvest", "diagnose", "repair", "patches", "diffs", "reproduce", "handoff", "report", "selfcheck"])
    ap.add_argument("args", nargs="*"); ap.add_argument("--profile", default="strikeforce")
    ap.add_argument("--no-db", action="store_true"); ap.add_argument("--generic", action="store_true")
    ap.add_argument("--newest", type=int, default=0); ap.add_argument("--run", action="store_true")
    ap.add_argument("--input"); ap.add_argument("--out"); ap.add_argument("--keep", action="store_true"); ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv); P = profile(a.profile)
    if a.sub == "harvest":
        harvest(P, write_db=not a.no_db); return 0
    if a.sub == "diagnose":
        paths = a.args or [os.path.join(P["root"], P.get("play_logs", "play_logs"))]
        files, hits = diagnose(paths, P, a.generic, a.newest); print_diagnosis(files, hits)
        return 1 if any(h["sig"]["severity"] == "high" for h in hits.values()) else 0
    if a.sub == "repair":
        return repair(P, a.args[0], a.run) if a.args else 2
    if a.sub == "patches":
        sub = a.args[0] if a.args else "list"
        if sub == "list":
            for pid, e in sorted(load_kb(P, "patches").items()):
                print(f"{pid:42} {e['convention']:28} tags={','.join(e['tags'][:3]):34} input={e['input'] or '-'}")
            return 0
        if sub == "infer":
            patch_infer(P, a.args[1] if len(a.args) > 1 else None); return 0
        if sub == "check":
            res = patch_check(P, a.args[1] if len(a.args) > 1 else None)
            return 1 if any(v["result"] == "FAIL" for v in res.values()) else 0
        if sub == "apply":
            e = load_kb(P, "patches")[a.args[1]]
            rc, log = _run_patch(P["root"], e, a.input, a.out); print(log.strip()); return rc
    if a.sub == "diffs":
        sub = a.args[0] if a.args else "export"
        if sub == "export": diffs_export(P); return 0
        if sub == "check": return 1 if diffs_check(P) else 0
        if sub == "apply":
            d = open(a.args[1], encoding="latin1", newline="").read()
            open(a.out, "w", encoding="latin1", newline="").write(apply_udiff(open(a.input, encoding="latin1", newline="").read(), d)); return 0
    if a.sub == "reproduce":
        return reproduce(P, a.args[0], a.keep)
    if a.sub == "handoff":
        handoff(P); return 0
    if a.sub == "report":
        report(P); return 0
    if a.sub == "selfcheck":
        return selfcheck(P, a.quick)


if __name__ == "__main__":
    sys.exit(main())
