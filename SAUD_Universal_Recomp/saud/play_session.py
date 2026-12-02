"""saud.play_session -- interactive, screen-guided play of a converted game (one sandboxed instance).

  python -m saud.play_session start  [--work DIR] [--title BLJM60313]     start the built exe in the engine's sandbox
  python -m saud.play_session press  BUTTONS [N] [LX LY]                  e.g. press CIRCLE | press DOWN 6 | press SQUARE+UP 4
  python -m saud.play_session stick  LX LY [N]                            left stick only (0..255, 128 = centre; LY 0 = up)
  python -m saud.play_session shot   [NAME]                               window capture (PrintWindow, no focus steal)
  python -m saud.play_session bot    fight|idle [LX LY]                   background fighter: walk LX,LY + □□□△ combos
  python -m saud.play_session status                                      pid, alive, last log lines, frame counter
  python -m saud.play_session stop                                        stop ONLY the instance this tool started

Input goes through the runtime's PAD_FILE ("mask n lx ly": hold the buttons for n pad reports, optionally with the left
stick), the same closed-loop channel the engine's play test uses. The game runs with the engine's verified environment
(Engine._boot_env: sandbox hdd0/hdd1/gamedata, clean save folder, proven run-time fixes, PS3_HLE_UNRESOLVED=fail), so a
session reproduces what the play test sees. Logs: work/logs/live_<ts>.log, screenshots: work/shots/live_*.png.
Rules kept: one game instance at a time (refuses when one runs), the source is never touched, nothing is deleted, and
`stop` ends only the process tree whose pid this tool recorded.
"""
import argparse, json, os, re, subprocess, sys, time

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Japanese dialog text in status lines
except Exception:
    pass
sys.path.insert(0, WS)
from saud.autoconv import DEFAULT_WORK, PROJECT_ROOT, running_games  # noqa: E402

BTN = {"SELECT": 0x0001, "L3": 0x0002, "R3": 0x0004, "START": 0x0008, "UP": 0x0010, "RIGHT": 0x0020, "DOWN": 0x0040,
       "LEFT": 0x0080, "L2": 0x0100, "R2": 0x0200, "L1": 0x0400, "R1": 0x0800, "TRIANGLE": 0x1000, "CIRCLE": 0x2000,
       "CROSS": 0x4000, "SQUARE": 0x8000, "STICK": 0x10000}


def paths(work, title):
    w = os.path.join(work, title)
    sb = os.path.join(w, "sandbox")
    return dict(w=w, sb=sb, pad=os.path.join(sb, "pad_live.txt"), pid=os.path.join(sb, "live.json"),
                bot=os.path.join(sb, "bot_mode.txt"), shots=os.path.join(w, "shots"), logs=os.path.join(w, "logs"))


def mask_of(spec):
    m = 0
    for part in spec.upper().split("+"):
        if part not in BTN:
            raise SystemExit(f"unknown button {part}; known: {', '.join(BTN)}")
        m |= BTN[part]
    return m


def write_pad(P, mask, n, lx=None, ly=None, wait=True):
    """write one PAD_FILE command; with wait, first wait until the previous one was taken (file emptied)"""
    t0 = time.time()
    while wait and os.path.isfile(P["pad"]) and os.path.getsize(P["pad"]) > 0 and time.time() - t0 < 5:
        time.sleep(0.02)
    line = f"0x{mask:X} {n}" + (f" {lx} {ly}" if lx is not None else "") + "\n"
    with open(P["pad"], "w") as f:
        f.write(line)


def live(P):
    if not os.path.isfile(P["pid"]):
        return None
    d = json.load(open(P["pid"]))
    r = subprocess.run(["tasklist", "/FI", f"PID eq {d['pid']}", "/NH"], capture_output=True, text=True)
    return d if str(d["pid"]) in r.stdout else None


def cmd_start(a, P):
    if live(P):
        raise SystemExit("a session started by this tool is already running (stop it first)")
    games = running_games()
    if games:
        raise SystemExit("another game instance is running: " + ", ".join(games))
    from saud.autoconv import Engine
    st = json.load(open(os.path.join(P["w"], "state.json"), encoding="utf-8"))
    e = Engine(st["source"]["path"], a.work)
    e.wdir, e.state, e.game_id = P["w"], st, a.title
    env = dict(os.environ); env.update(e._boot_env())
    open(P["pad"], "w").close()
    ts = time.strftime("%Y%m%d-%H%M%S")
    log = os.path.join(P["logs"], f"live_{ts}.log")
    env.update({"PAD_FILE": P["pad"], "AUDIO_PEAK": "1", "PS3_FSLOG": "1",
                "FRAMELOG": "1", "FRAMELOG_FILE": os.path.join(P["logs"], f"live_{ts}_frames.csv"), "FRAMELOG_THREADS": "0"})
    exe = st["stages"]["build"]["exe"]
    elf = os.path.join(P["w"], "game", "PS3_GAME", "USRDIR", "EBOOT.elf")
    lf = open(log, "w", encoding="utf-8", errors="replace")
    p = subprocess.Popen([exe, elf], cwd=os.path.join(P["sb"], "cwd"), env=env, stdout=lf, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, creationflags=0x00000200)   # CREATE_NEW_PROCESS_GROUP
    json.dump({"pid": p.pid, "log": log, "started": ts, "exe": exe}, open(P["pid"], "w"))
    print(f"started pid {p.pid}; log {log}")


def cmd_press(a, P):
    m = mask_of(a.buttons)
    lx = ly = None
    if a.lx is not None:
        lx, ly = a.lx, a.ly
    write_pad(P, m, a.n, lx, ly)
    print(f"pressed {a.buttons} (0x{m:X}) for {a.n} reports" + (f", stick {lx},{ly}" if lx is not None else ""))


def cmd_stick(a, P):
    write_pad(P, BTN["STICK"], a.n, a.lx, a.ly)
    print(f"stick {a.lx},{a.ly} for {a.n} reports")


def cmd_shot(a, P):
    d = live(P)
    if not d:
        raise SystemExit("no live session")
    os.makedirs(P["shots"], exist_ok=True)
    out = os.path.join(P["shots"], f"live_{time.strftime('%H%M%S')}_{a.name or 'shot'}.png")
    ps1 = os.path.join(PROJECT_ROOT, "sfauto", "shot.ps1")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, "-ProcId", str(d["pid"]),
                        "-Out", out], capture_output=True, text=True, timeout=40)
    c = out.replace(".png", "_client.png")
    print(c if os.path.isfile(c) else (out if os.path.isfile(out) else "shot failed: " + r.stdout.strip()[:120]))


def cmd_status(a, P):
    d = live(P)
    if not d:
        print("no live session"); return
    txt = open(d["log"], encoding="utf-8", errors="replace").read()
    fl = re.findall(r"\[(?:sf-frame|D3D12 drops)\] flips=(\d+)", txt)
    print(f"pid {d['pid']} alive; log {d['log']} ({len(txt) // 1024} KB); flips {fl[-1] if fl else '?'}")
    for ln in [x for x in txt.splitlines() if x.startswith(("[cellSaveData]", "[saud-jq] queue", "[cellMsgDialog]"))][-6:]:
        print("  " + ln[:160])


def cmd_bot(a, P):
    """background fighter: reads bot_mode.txt every cycle ('fight LX LY' / 'idle'), writes PAD_FILE commands"""
    open(P["bot"], "w").write(f"{a.mode} {a.lx} {a.ly}\n")
    if a.mode == "idle":
        print("bot -> idle"); return
    if a.foreground:
        seq = ["SQUARE", "SQUARE", "SQUARE", "SQUARE", "TRIANGLE"]
        k = 0
        while live(P):
            mode = open(P["bot"]).read().split()
            if not mode or mode[0] != "fight":
                time.sleep(0.3); continue
            lx, ly = int(mode[1]), int(mode[2])
            write_pad(P, BTN[seq[k % len(seq)]], 5, lx, ly); k += 1
            if k % len(seq) == 0:
                write_pad(P, BTN["STICK"], 20, lx, ly)        # walk between combos
        print("session ended; bot stopped"); return
    print(f"bot mode written: {a.mode} {a.lx} {a.ly} (run 'bot fight LX LY --foreground' in the background to drive it)")


def cmd_stop(a, P):
    d = live(P)
    if not d:
        print("no live session started by this tool"); return
    open(P["bot"], "w").write("idle 128 128\n")
    subprocess.run(["taskkill", "/PID", str(d["pid"]), "/T", "/F"], capture_output=True)
    print(f"stopped pid {d['pid']} (started by this tool)")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud.play_session")
    ap.add_argument("--work", default=DEFAULT_WORK); ap.add_argument("--title", default="BLJM60313")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("start")
    p = sp.add_parser("press"); p.add_argument("buttons"); p.add_argument("n", type=int, nargs="?", default=6)
    p.add_argument("lx", type=int, nargs="?"); p.add_argument("ly", type=int, nargs="?")
    p = sp.add_parser("stick"); p.add_argument("lx", type=int); p.add_argument("ly", type=int); p.add_argument("n", type=int, nargs="?", default=60)
    p = sp.add_parser("shot"); p.add_argument("name", nargs="?")
    p = sp.add_parser("bot"); p.add_argument("mode", choices=["fight", "idle"]); p.add_argument("lx", type=int, nargs="?", default=128)
    p.add_argument("ly", type=int, nargs="?", default=0); p.add_argument("--foreground", action="store_true")
    sp.add_parser("status"); sp.add_parser("stop")
    a = ap.parse_args(argv)
    P = paths(a.work, a.title)
    {"start": cmd_start, "press": cmd_press, "stick": cmd_stick, "shot": cmd_shot, "bot": cmd_bot,
     "status": cmd_status, "stop": cmd_stop}[a.cmd](a, P)


if __name__ == "__main__":
    main()
