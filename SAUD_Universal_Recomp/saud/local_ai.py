"""saud.local_ai -- local-only AI fallback for RARE unknown stalls (Ollama on this PC, 100% offline, no cloud APIs).

Design rule: the deterministic engine handles the normal cases. This module is consulted ONLY after a stage stopped
(FAIL / NEEDS_USER) and the fix memory, the automatic fixes and the doubling-law explorer could not solve it. It never
runs when a stage passes, never applies anything by itself (advice + a whitelisted action NAME only), and never blocks
the converter: if Ollama is offline, slow or returns junk, it logs one clean line and returns.

  python -m saud diagnose GAME_WORK_DIR [--model TAG] [--timeout S] [--host URL] [--no-write]

Environment:
  SAUD_LOCAL_AI=0             turn the fallback off (default on)
  SAUD_OLLAMA_MODEL=TAG       preferred model (default: an installed Hermes model, then the fallback list below)
  SAUD_OLLAMA_HOST=URL        default http://127.0.0.1:11434 (only loopback hosts are accepted: offline by design)
  SAUD_LOCAL_AI_TIMEOUT=S     per-request timeout in seconds (default 45)
"""
import argparse, glob, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

DEFAULT_HOST = "http://127.0.0.1:11434"
DEFAULT_TIMEOUT = 45
MAX_MODELS_TRIED = 2                 # preferred model + one fallback, never more (bounded latency)
# preference after an explicit SAUD_OLLAMA_MODEL and any installed Hermes model (owner choice 2026-12-02: Hermes first)
FALLBACK_MODELS = ["qwen3:14b", "qwen3-14b-64k:latest", "qwen2.5-coder:14b", "qwen2.5-coder:7b", "llama3.1:8b",
                   "gemma4:12b", "llama3:latest"]
NOT_CHAT = ("embed", "-base", ":base")          # embedding / base (non-instruct) models cannot answer
SAFE_ACTIONS = {
    "lift_spu_dump": "lift the dumped run-time SPU program(s) in spu_dumps/ to native code, then spu -> build -> run_test",
    "rerun_spu_stage": "run the spu stage again, then build -> run_test",
    "add_hle_stub": "add a logged HLE stub for an unresolved firmware NID (review first), then project -> build",
    "rerun_stage": "run the failed stage again unchanged (flaky / timing)",
    "rebuild_clean": "clean rebuild in a NEW build folder (old folders kept)",
    "collect_more_logs": "run the boot test again with longer time / more logging",
    "ask_user": "a step from the owner is needed",
}
# messages the deterministic engine already explains with a known owner step: never sent to the AI
KNOWN_DETERMINISTIC = [r"DISK_LOW", r"toolkit not found", r"missing build tools", r"missing tools", r"no PARAM\.SFO",
                       r"no USRDIR/EBOOT\.BIN", r"another game is (already )?running", r"stopped by (the )?user"]
NOISE = re.compile(r"^\[(sf-gputime|sf-frame|sf-pace\d*|sf-ring\d*)\]")
KEY = re.compile(r"NOT LIFTED|dumped|AddWorkload|WorkloadAttribute|unimplemented|unresolved|no handler|missing|"
                 r"error|fail|fatal|exception|crash|assert|deadlock|stall|hang|timeout|access violation|abort", re.I)
STOPPED = ("STOPPED_FAILED", "STOPPED_NEEDS_USER")


def log_default(msg):
    print(msg, flush=True)


def enabled():
    return os.environ.get("SAUD_LOCAL_AI", "1").strip().lower() not in ("0", "off", "false", "no")


def _host(host=None):
    h = (host or os.environ.get("SAUD_OLLAMA_HOST") or DEFAULT_HOST).rstrip("/")
    if "://" not in h:
        h = "http://" + h
    if urllib.parse.urlparse(h).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"local AI is offline-only: refusing non-loopback Ollama host {h}")
    return h


def _timeout(t=None):
    try:
        return float(t or os.environ.get("SAUD_LOCAL_AI_TIMEOUT") or DEFAULT_TIMEOUT)
    except ValueError:
        return float(DEFAULT_TIMEOUT)


# ------------------------------------------------------------------ gating (rare stalls only)
def should_consult(verdict, stage, status, message, tried=None):
    """True only for an UNKNOWN stop that the deterministic engine could not solve. Returns (bool, reason)."""
    if not enabled():
        return False, "disabled (SAUD_LOCAL_AI=0)"
    if verdict not in STOPPED:
        return False, f"verdict {verdict}: nothing to diagnose"
    if status not in ("FAIL", "NEEDS_USER"):
        return False, f"stage status {status}: nothing to diagnose"
    if stage in ("features", "system_ui"):
        return False, "the base game already runs (optional layer only)"
    for p in KNOWN_DETERMINISTIC:
        if re.search(p, message or "", re.I):
            return False, f"known deterministic stop ({p}): the report already names the step"
    if any(t.get("result") in ("pending", "proven") for t in (tried or []) if t.get("stage") == stage):
        return False, "an automatic fix is still being proven for this stage"
    return True, "unknown stop after rules, fix memory and explorer"


# ------------------------------------------------------------------ evidence (only real facts, no guessing)
def _read_tail(path, max_bytes=400_000):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); n = f.tell(); f.seek(max(0, n - max_bytes))
            head = b""
            if n > max_bytes:          # keep the start of the log too: setup lines (workloads, dumps) are there
                f.seek(0); head = f.read(max_bytes // 2); f.seek(max(0, n - max_bytes // 2))
            data = head + f.read()
        return data.decode("utf-8", "replace").splitlines()
    except OSError:
        return []


def _latest_report(work_dir):
    reps = sorted(glob.glob(os.path.join(work_dir, "reports", "*", "report.json")))
    for p in reversed(reps):
        try:
            with open(p, encoding="utf-8") as f:
                return p, json.load(f)
        except (OSError, ValueError):
            continue
    return None, None


def _red_items(work_dir, limit=40):
    for name in ("link_verify_post_build.json", "link_verify_pre_build.json"):
        p = os.path.join(work_dir, "reports", name)
        if os.path.isfile(p):
            try:
                with open(p, encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                continue
            red = [i for i in d.get("items", []) if i.get("status") == "RED"]
            return name, len(red), [f"{i.get('item')}: {str(i.get('detail', ''))[:110]}" for i in red[:limit]]
    return None, 0, []


def collect_evidence(work_dir, stage=None, message=None, logs=None, milestones=None):
    """Facts for the prompt, read-only. Arguments override the latest report.json of the work folder."""
    work_dir = os.path.abspath(work_dir)
    rp, rep = _latest_report(work_dir)
    stop = (rep or {}).get("stop") or {}
    stage = stage or stop.get("stage")
    message = message or stop.get("message")
    logs = [l for l in (logs or stop.get("evidence") or []) if l]
    if milestones is None:
        milestones = (stop.get("data") or {}).get("milestones")
    E = {"work_dir": work_dir, "game": (rep or {}).get("game") or {}, "report": rp, "verdict": (rep or {}).get("verdict"),
         "stage": stage, "status": stop.get("status"), "message": message, "milestones": milestones, "logs": logs,
         "key_lines": [], "log_tail": [], "pm_not_lifted": [], "spu_dumps": [], "engine_lines": [],
         "red_source": None, "red_count": 0, "red_items": [],
         "fixes_tried": [f"{t.get('entry')}: {t.get('result')}" for t in (rep or {}).get("fixes_tried_this_run", [])][:10],
         "notes": [str(n)[:220] for n in (rep or {}).get("notes", [])][:6]}
    seen = set()
    for lg in logs[:2]:
        lines = [l.rstrip() for l in _read_tail(lg) if l.strip() and not NOISE.match(l)]
        for l in lines:
            if KEY.search(l) and l not in seen and len(E["key_lines"]) < 40:
                seen.add(l); E["key_lines"].append(l[:240])
            if "NOT LIFTED" in l:
                m = re.search(r"fp=0x([0-9A-Fa-f]+)\s+size=(\d+)", l)
                E["pm_not_lifted"].append({"line": l[:240], "fp": m.group(1).upper() if m else None,
                                           "size": int(m.group(2)) if m else None})
        E["log_tail"] += [l[:240] for l in lines[-25:]]
        # tie each unlifted SPU program to its SPURS workload name (same pm size) as printed by the runtime
        wl = {}
        for l in lines:
            m = re.search(r"AddWorkload\w*:.*?size=(\d+).*?name=(\S+)", l)
            if m:
                wl.setdefault(int(m.group(1)), m.group(2))
        for x in E["pm_not_lifted"]:
            x["workload"] = wl.get(x.get("size"))
    for p in sorted(glob.glob(os.path.join(work_dir, "spu_dumps", "*.bin"))):
        E["spu_dumps"].append({"file": os.path.basename(p), "bytes": os.path.getsize(p)})
    for x in E["pm_not_lifted"]:
        fp = (x.get("fp") or "").upper()
        x["dump"] = next((d["file"] for d in E["spu_dumps"] if fp and fp in d["file"].upper()), None)
    eng = sorted(glob.glob(os.path.join(work_dir, "logs", "engine_*.log")))
    if eng:
        E["engine_lines"] = [l[:240] for l in _read_tail(eng[-1], 60_000)
                             if re.search(r"watchdog|explore r|FAIL|memory:", l)][-12:]
    E["red_source"], E["red_count"], E["red_items"] = _red_items(work_dir)
    return E


def build_prompt(E):
    g = E.get("game") or {}
    def block(title, rows):
        return f"## {title}\n" + ("\n".join(f"- {r}" for r in rows) if rows else "- (none)") + "\n"
    pm = [f"workload {x.get('workload') or '?'}: SPU program fp=0x{x.get('fp')} size={x.get('size')} NOT lifted to native "
          f"code, so this workload never runs; dumped as {x.get('dump') or '(no dump file)'}" for x in E["pm_not_lifted"]]
    dumps = [f"{d['file']} ({d['bytes']} bytes)" for d in E["spu_dumps"]]
    return (
        "You are a PS3 static-recompilation debugging assistant inside SAUD Universal Recomp. Use ONLY the evidence below. "
        "Do not invent function names, NIDs, files or numbers that are not in the evidence. Name the exact workload, "
        "fingerprint and file from the evidence. If the evidence is not enough, say so and lower the confidence.\n\n"
        f"Game: {g.get('title', '?')} [{g.get('title_id', '?')}]\n"
        f"Stopped stage: {E.get('stage')} (status {E.get('status')})\n"
        f"Error: {E.get('message')}\n"
        f"Boot milestones reached: {E.get('milestones')}\n"
        "Milestone order of a good boot: elf_loaded, guest_running, hle_calls, gcm_init, window, frames, draws.\n\n"
        + block("SPU programs the runtime could NOT run (PM NOT LIFTED)", pm)
        + block("Dumped SPU program files in spu_dumps/", dumps)
        + block(f"Unresolved firmware imports (RED, {E['red_count']} total, from {E.get('red_source')})", E["red_items"][:20])
        + block("Key log lines", E["key_lines"])
        + block("Last log lines (frame/GPU counters removed)", E["log_tail"][-15:])
        + block("Engine watchdog / explorer lines", E["engine_lines"])
        + block("Automatic fixes already tried", E["fixes_tried"])
        + "\nThe engine has these safe actions (pick zero or more by NAME only): "
        + ", ".join(f"{k} = {v}" for k, v in SAFE_ACTIONS.items()) + ".\n\n"
        "Answer with ONE JSON object and nothing else, keys: diagnosis (string, 1-3 sentences), root_cause (string), "
        "recommended_action (string), safe_auto_actions (array of action names from the list), "
        "evidence_used (array of exact strings copied from the evidence), confidence (number 0..1)."
    )


SCHEMA = {"type": "object", "required": ["diagnosis", "root_cause", "recommended_action", "safe_auto_actions", "confidence"],
          "properties": {"diagnosis": {"type": "string"}, "root_cause": {"type": "string"},
                         "recommended_action": {"type": "string"},
                         "safe_auto_actions": {"type": "array", "items": {"type": "string"}},
                         "evidence_used": {"type": "array", "items": {"type": "string"}},
                         "confidence": {"type": "number"}}}


# ------------------------------------------------------------------ Ollama (loopback HTTP only)
def _http(url, payload=None, timeout=DEFAULT_TIMEOUT):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"},
                                 method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def list_models(host=None, timeout=5):
    d = _http(_host(host) + "/api/tags", timeout=timeout)
    return [m.get("name") or m.get("model") for m in d.get("models", []) if (m.get("name") or m.get("model"))]


def _norm(t):
    return t if ":" in t else t + ":latest"


def candidates(installed, preferred=None):
    """Ordered models to try: SAUD_OLLAMA_MODEL, any installed Hermes model, then FALLBACK_MODELS, then other chat models."""
    inst = [m for m in installed if not any(x in m.lower() for x in NOT_CHAT)]
    by = {_norm(m): m for m in inst}
    out = []
    def add(m):
        if m and m not in out:
            out.append(m)
    pref = preferred if preferred is not None else os.environ.get("SAUD_OLLAMA_MODEL", "").strip()
    if pref and _norm(pref) in by:
        add(by[_norm(pref)])
    for m in inst:
        if "hermes" in m.lower():
            add(m)
    for m in FALLBACK_MODELS:
        if _norm(m) in by:
            add(by[_norm(m)])
    return out


def parse_json(text):
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def ask_ollama(model, prompt, host=None, timeout=None):
    payload = {"model": model, "stream": False, "format": SCHEMA, "keep_alive": "30s", "think": False,
               "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 700},
               "messages": [{"role": "user", "content": prompt}]}
    url = _host(host) + "/api/chat"
    try:
        r = _http(url, payload, timeout=_timeout(timeout))
    except urllib.error.HTTPError as e:     # older Ollama / a model without the 'think' switch: plain JSON mode
        if e.code != 400:
            raise
        payload.pop("think", None); payload["format"] = "json"
        r = _http(url, payload, timeout=_timeout(timeout))
    return (r.get("message") or {}).get("content", "")


def normalise(raw, E):
    conf = raw.get("confidence", 0)
    try:
        conf = max(0.0, min(1.0, float(conf)))
    except (TypeError, ValueError):
        conf = 0.0
    acts = raw.get("safe_auto_actions") or []
    acts = [a for a in (acts if isinstance(acts, list) else [acts]) if isinstance(a, str)]
    D = {"diagnosis": str(raw.get("diagnosis", "")).strip(), "root_cause": str(raw.get("root_cause", "")).strip(),
         "recommended_action": str(raw.get("recommended_action", "")).strip(),
         "safe_auto_actions": [a for a in acts if a in SAFE_ACTIONS],
         "rejected_actions": [a for a in acts if a not in SAFE_ACTIONS],
         "evidence_used": [str(x)[:240] for x in (raw.get("evidence_used") or []) if isinstance(x, (str, int, float))][:12],
         "confidence": round(conf, 2)}
    # grounding check: which REAL evidence tokens does the answer name (fingerprints, dump files, workload names)?
    tokens = set()
    for x in E.get("pm_not_lifted", []):
        if x.get("fp"):
            tokens.add(x["fp"])
    for d in E.get("spu_dumps", []):
        tokens.add(d["file"])
    for l in E.get("key_lines", []):
        tokens.update(re.findall(r"name=(\S+)", l))
    text = " ".join([D["diagnosis"], D["root_cause"], D["recommended_action"]] + D["evidence_used"]).upper()
    D["grounded_on"] = sorted(t for t in tokens if t.upper() in text or t.upper().replace("0X", "") in text)
    D["grounded"] = bool(D["grounded_on"]) or not tokens
    return D


def diagnose(work_dir, model=None, host=None, timeout=None, write=True, log=log_default, evidence=None):
    """Run the local model on the evidence of a stopped game folder. Never raises; returns a dict (status ok/offline/error)."""
    t0 = time.time()
    out = {"tool": "saud.local_ai", "time": time.strftime("%Y-%m-%d %H:%M:%S"), "status": "error", "model": None,
           "models_tried": [], "offline_only": True, "applied_automatically": False}
    try:
        E = evidence or collect_evidence(work_dir)
        out["evidence"] = {k: E[k] for k in ("stage", "status", "message", "milestones", "pm_not_lifted", "spu_dumps",
                                             "red_count")}
        prompt = build_prompt(E)
        out["prompt_chars"] = len(prompt)
        try:
            installed = list_models(host)
        except Exception as e:
            out.update(status="offline", error=f"Ollama not reachable on {_host(host)}: {e}")
            log(f"   local AI: skipped (Ollama offline: {e}); the converter continues normally")
            return _save(out, work_dir, write, t0)
        out["models_installed"] = installed
        cands = [model] if model else candidates(installed)
        if not cands:
            out.update(status="offline", error="no local chat model installed in Ollama")
            log("   local AI: skipped (no local chat model installed)")
            return _save(out, work_dir, write, t0)
        last = None
        for m in cands[:MAX_MODELS_TRIED]:
            t1 = time.time()
            try:
                log(f"   local AI: asking {m} (offline, timeout {_timeout(timeout):.0f} s)")
                raw = parse_json(ask_ollama(m, prompt, host, timeout))
                D = normalise(raw if isinstance(raw, dict) else {}, E)
                if not D["diagnosis"]:
                    raise ValueError("empty diagnosis")
                out["models_tried"].append({"model": m, "ok": True, "seconds": round(time.time() - t1, 1)})
                out.update(status="ok", model=m, model_seconds=round(time.time() - t1, 1), **D)
                out["summary"] = summary(out)
                log("   local AI: " + out["summary"])
                return _save(out, work_dir, write, t0)
            except Exception as e:
                last = f"{type(e).__name__}: {e}"
                out["models_tried"].append({"model": m, "ok": False, "seconds": round(time.time() - t1, 1), "error": last[:300]})
                log(f"   local AI: {m} failed ({last[:160]})")
        out.update(status="error", error=last)
    except Exception as e:
        out.update(status="error", error=f"{type(e).__name__}: {e}")
        log(f"   local AI: skipped ({e})")
    return _save(out, work_dir, write, t0)


def summary(D):
    if D.get("status") != "ok":
        return f"local AI not used ({D.get('status')}: {str(D.get('error', ''))[:160]})"
    acts = ", ".join(D["safe_auto_actions"]) or "none"
    return (f"[{D['model']}, {D.get('model_seconds')} s, confidence {D['confidence']}, "
            f"{'grounded on ' + ', '.join(D['grounded_on']) if D['grounded_on'] else 'NOT grounded in the evidence'}] "
            f"{D['root_cause'] or D['diagnosis']} -> {D['recommended_action']} (suggested safe actions: {acts}; "
            "advice only, nothing applied)")


def _save(out, work_dir, write, t0):
    out["seconds_total"] = round(time.time() - t0, 1)
    out.setdefault("summary", summary(out))
    if write and work_dir:
        try:
            rd = os.path.join(os.path.abspath(work_dir), "reports"); os.makedirs(rd, exist_ok=True)
            p = os.path.join(rd, "local_ai_diagnosis.json")
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump(out, f, indent=1, ensure_ascii=True, default=str)
            os.replace(p + ".tmp", p)
            out["path"] = p
        except OSError as e:
            out["write_error"] = str(e)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud diagnose",
                                 description="local-only AI diagnosis of a stalled game work folder (Ollama, offline)")
    ap.add_argument("work_dir"); ap.add_argument("--model", default=None, help="Ollama tag (default: Hermes, then fallbacks)")
    ap.add_argument("--timeout", type=float, default=None); ap.add_argument("--host", default=None)
    ap.add_argument("--no-write", action="store_true", help="do not write reports/local_ai_diagnosis.json")
    ap.add_argument("--show-prompt", action="store_true")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.work_dir):
        print(f"not a folder: {a.work_dir}"); return 2
    if a.show_prompt:
        print(build_prompt(collect_evidence(a.work_dir)))
    D = diagnose(a.work_dir, a.model, a.host, a.timeout, write=not a.no_write)
    print(json.dumps({k: D.get(k) for k in ("status", "model", "models_tried", "model_seconds", "seconds_total", "diagnosis",
                                            "root_cause", "recommended_action", "safe_auto_actions", "rejected_actions",
                                            "confidence", "grounded", "grounded_on", "error", "path")}, indent=1))
    return 0 if D.get("status") == "ok" else 1


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.exit(main())
