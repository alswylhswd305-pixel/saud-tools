"""T-135 Empty-Tail Catcher play harness (side build only). Mirrors autoconv st_play_test's input/screenshot loop,
but runs the side exe with a side sandbox; it never touches autoconv state, build/ or the main exe.
usage: python tc_play.py <label> <secs> [K=V ...]"""
import os, sys, time, subprocess, threading, json, shutil, datetime
from PIL import Image
W = os.environ["SAUD_GAME_WORK"]          # the converter work folder of the game (contains build\, sandbox\)
D = W + "_tailcatcher"
EXE = os.path.join(D, "bin", "SAUD_PS3_BLJM60313_tailcatcher.exe")
SHOT = os.environ["SAUD_SHOT_PS1"]          # screenshot helper script (PowerShell) used by the bot
PAD = {"CROSS": 0x4000, "CIRCLE": 0x2000, "START": 0x0008}
label, secs = sys.argv[1], int(sys.argv[2])
extra = dict(a.split("=", 1) for a in sys.argv[3:])
stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
run = f"{label}_{stamp}"
sb = os.path.join(D, "sandbox")
for d in ("saves", "gamedata", "hdd0", "cwd"):
    if not os.path.isdir(os.path.join(sb, d)):
        src = os.path.join(W, "sandbox", d)
        if os.path.isdir(src): shutil.copytree(src, os.path.join(sb, d))
        else: os.makedirs(os.path.join(sb, d), exist_ok=True)
logs = os.path.join(D, "logs"); shots = os.path.join(D, "shots", run); os.makedirs(shots, exist_ok=True)
pad = os.path.join(sb, "pad.txt"); open(pad, "w").close()
frames_csv = os.path.join(logs, f"{run}_frames.csv")
env = dict(os.environ)
env.update({"PS3_VFS_ROOT": os.path.join(W, "game"), "PS3_HDD0_ROOT": os.path.join(sb, "hdd0"),
            "PS3_HDD1_ROOT": os.path.join(W, "sandbox", "hdd1"),      # shared read/write game cache (3.9 GB, no room to copy)
            "PS3_GAMEDATA_ROOT": os.path.join(sb, "gamedata"), "PS3_SAVEDATA_DIR": os.path.join(sb, "saves"),
            "PS3_TITLE": "SAUD Empty-Tail Catcher test - BLJM60313", "D3D12_DROP_STATS_EVERY": "120",
            "SPU_DUMP_MISS": os.path.join(D, "spu_dumps"), "SPU_DUMP_UNLIFTED": os.path.join(D, "spu_unlifted"),
            "SAUD_SPU_DUMP_DIR": os.path.join(D, "spu_ls_capture"),
            "PS3_HLE_UNRESOLVED": "fail", "MSGDIALOG_ANSWER": "yes", "SAUD_SETTINGS_OFF": "1",
            "SAUD_HANGDUMP_TRIGGER": os.path.join(sb, "hangdump_trigger.txt"), "SAUD_HANGDUMP_DIR": os.path.join(logs, "hangdump_" + run),
            "SPU_INTERP_UNLIFTED": "1", "PS3_DEV_FLASH": os.environ.get("SAUD_DEV_FLASH", ""),
            "PAD_FILE": pad, "AUDIO_PEAK": "1", "PS3_FSLOG": "1", "FRAMELOG": "1", "FRAMELOG_FILE": frames_csv,
            "FRAMELOG_THREADS": "0", "AUDIO_RATE": "1", "SAUD_TAILCATCH_LOG_DIR": logs})
env.update(extra)
for k in ("SPU_DUMP_MISS", "SPU_DUMP_UNLIFTED", "SAUD_SPU_DUMP_DIR"): os.makedirs(env[k], exist_ok=True)
open(env["SAUD_HANGDUMP_TRIGGER"], "w").write("0")
elf = os.path.join(W, "game", "PS3_GAME", "USRDIR", "EBOOT.elf")
logp = os.path.join(logs, f"{run}.log")
lf = open(logp, "w", encoding="utf-8", errors="replace")
lf.write(f"[tc] {stamp} exe {EXE} extra env {extra}\n"); lf.flush()
p = subprocess.Popen([EXE, elf], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                     cwd=os.path.join(sb, "cwd"), env=env, text=True, encoding="utf-8", errors="replace", bufsize=1)
def reader():
    for line in p.stdout: lf.write(line)
threading.Thread(target=reader, daemon=True).start()
def presents():
    try: data = open(frames_csv, "rb").read()
    except OSError: return 0
    rows = [l for l in data.split(b"\n") if l.strip() and not l.startswith(b"#")]
    return max(0, len(rows) - 1)
def small_hash(path):
    im = Image.open(path).convert("L").resize((32, 18)); px = list(im.getdata()); avg = sum(px) / len(px)
    return "".join("1" if q > avg else "0" for q in px)
t0 = time.time(); nxt = 4.0; seq = ["CIRCLE", "CIRCLE", "START"]; k = 0; last_h = None; same = 0; last_press = 0.0
timeline = []; seen = -1; seen_t = 0.0; dumps = 0; dump_t = -99
while p.poll() is None and time.time() - t0 < secs:
    time.sleep(0.5); t = time.time() - t0
    if t < nxt: continue
    nxt = t + 4.0
    f = presents(); timeline.append((round(t, 1), f))
    if f != seen: seen, seen_t = f, t
    elif f and t - seen_t >= 8 and dumps < 3 and t - dump_t >= 30:
        dumps += 1; dump_t = t; open(env["SAUD_HANGDUMP_TRIGGER"], "w").write(str(dumps))
        lf.write(f"[tc] hangdump trigger {dumps} at t={t:.0f} (no new frame {t - seen_t:.0f} s)\n")
    sp = os.path.join(shots, f"{int(t):03d}s.png")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", SHOT, "-ProcId", str(p.pid), "-Out", sp],
                       capture_output=True, text=True, timeout=40)
    cp = sp.replace(".png", "_client.png"); cp = cp if os.path.isfile(cp) else sp
    h = small_hash(cp) if os.path.isfile(cp) else None
    same = same + 1 if (h and h == last_h) else 0; last_h = h
    lf.write(f"[tc] t={t:.0f} presents={f} shot={os.path.basename(cp) if h else r.stdout.strip()[:60]} same={same}\n"); lf.flush()
    if t > 20 and (same >= 1 or t - last_press >= 12):
        b = seq[k % 3]; k += 1; open(pad, "w").write(f"0x{PAD[b]:04X}\n"); last_press = t
        lf.write(f"[tc] pressed {b} at {t:.0f} s\n")
alive = p.poll() is None
code = p.poll()
if alive:
    p.terminate()
    try: p.wait(15)
    except Exception: p.kill()
lf.write(f"[tc] end t={time.time() - t0:.0f} alive_at_end={alive} exit={code}\n"); lf.close()
tl = [x for x in timeline if x[1] > 0]; gap, gap_at = 0.0, None
for (t1, f1), (t2, f2) in zip(tl, tl[1:]):
    if f2 <= f1:
        j = next((q for q in tl if q[0] > t2 and q[1] > f1), None); g = (j[0] if j else tl[-1][0]) - t1
        if g > gap: gap, gap_at = g, t1
summ = {"run": run, "alive_at_end": alive, "exit": code, "presents_end": timeline[-1][1] if timeline else 0,
        "longest_no_frame_s": gap, "longest_gap_starts_t": gap_at, "timeline": timeline, "log": logp, "shots": shots}
json.dump(summ, open(os.path.join(logs, f"{run}_summary.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in summ.items() if k != "timeline"}))
print("timeline", timeline)
