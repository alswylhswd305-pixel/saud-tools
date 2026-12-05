"""fps_pacing_run.py -- SW3Z frame-pacing measurement run (Salem 2026-12-05). MEASURE ONLY.
  python fps_pacing_run.py pc|pc30|rpcs3
Takes GAME_LOCK.txt (refuses if not free), starts the same bot as map2_run.sh (ref_record.py --pick, Okehazama), and after the
character pick runs back-to-back 30 s desktop-duplication windows (sf_dd_count2.exe: distinct images/s, per-update times)
until the game ends. pc/pc30 also write FRAMELOG=1 (per-present csv from the exe). pc30 = FPS_CAP=30 (env var only).
Nothing is deleted; originals and saud_settings.ini untouched (ref_record sets SAUD_SETTINGS_OFF=1)."""
import ctypes, ctypes.wintypes as wt, json, os, subprocess, sys, time
mode = sys.argv[1]
REF = r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\rpcs3_ref"
U = r"C:\Users\souds\Documents\Codex\ps3recomp-v020-test\SAUD_Universal_Recomp"
LOCK = os.path.join(U, "GAME_LOCK.txt")
B = r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\red12_SW3Z\BLJM60313"
EXE = r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\BLJM60313\build\SAUD_PS3_BLJM60313.exe"
DD = os.path.join(REF, "fps_pacing_20261205", "sf_dd_count2.exe")
user32 = ctypes.windll.user32
def tasks():
    return subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower()
if "saud_ps3_" in tasks() or "rpcs3" in tasks(): print("a game is running -- not starting"); sys.exit(5)
first = open(LOCK).readline().strip().lower() if os.path.exists(LOCK) else "free"
if "".join(c for c in first if c.isalpha()) != "free": print("lock not free:", first); sys.exit(3)
ts = time.strftime("%Y%m%d-%H%M%S"); OUT = os.path.join(REF, "fps_pacing_20261205", f"run_{mode}_{ts}"); os.makedirs(OUT)
mine = f"Salem {time.strftime('%Y-%m-%d %H:%M')} BLJM60313 fps-pacing {mode}"
open(LOCK, "w").write(mine + "\n"); time.sleep(5)
if open(LOCK).readline().strip() != mine: print("lock taken by another agent"); sys.exit(4)
try:
    if mode == "rpcs3":
        ini = os.path.join(REF, "rpcs3", "GuiConfigs", "CurrentSettings.ini"); t = open(ini, errors="replace").read()
        i = t.find("[GSFrame]"); 
        if "visibility=Windowed" not in t[i:i+200]: print("RPCS3 GSFrame not Windowed -- not starting"); open(LOCK, "w").write("free\n"); sys.exit(6)
        pick = r"C:/Users/souds/Documents/Codex/SAUD_PS3_AutoConverter_work/rpcs3_ref/rpcs3dbg_20261205-021824/frames/f_0104494.jpg:WAIT,CIRCLE,CIRCLE,CIRCLE:1:0.93"
        cmd = [sys.executable, "-u", os.path.join(REF, "fps_pacing_20261205", "ref_record_play.py"), "rpcs3", "--exe", os.path.join(REF, "rpcs3", "rpcs3.exe"),
               "--boot", r"C:\Users\souds\Downloads\Sengoku Musou 3 Z (Japan)\Sengoku Musou 3 Z (Japan).iso", "--out", OUT, "--secs", "1100", "--fps", "2", "--pick", pick]
        procname = "rpcs3.exe"
    else:
        pick = "C:/Users/souds/Documents/Codex/SAUD_PS3_AutoConverter_work/rpcs3_ref/liveverify_20261205-132722/frames/f_0080538.jpg:WAIT,WAIT,WAIT,CIRCLE,CIRCLE,CIRCLE:1:0.97"
        cmd = [sys.executable, "-u", os.path.join(REF, "fps_pacing_20261205", "ref_record_play.py"), "pc", "--exe", EXE, "--elf", B + r"\game\PS3_GAME\USRDIR\EBOOT.elf", "--game", B + r"\game",
               "--out", OUT, "--secs", "900", "--fps", "2", "--pick", pick] + [
               "--env", r"PS3_DEV_FLASH=C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash", "--env", "SPU_INTERP_UNLIFTED=1",
               "--env", "SAUD_JOB_BSS_OFF=0", "--env", "PS3_TITLE=SW3Z fps pacing " + mode,
               "--env", "FRAMELOG=1", "--env", "FRAMELOG_FILE=" + os.path.join(OUT, "frametime.csv"), "--env", "FRAMELOG_THREADS=0"]
        if mode == "pc30": cmd += ["--env", "FPS_CAP=30"]
        if mode == "pcfg": cmd += ["--env", "SAUD_FG_TARGET=60"]
        if mode in ("pc4k", "pc4kfg"):   # Saud's saud_settings.ini values as env (ini itself is never touched; SAUD_SETTINGS_OFF=1 stays), HDR off
            for kv in ("SF_HIDPI=1", "SF_RENDER_SCALE=3", "SAUD_DISPLAY_MODE=0", "SF_ANISO=16", "SF_AA=0", "D3D12_VSYNC=1", "FPS_CAP=60", "SAUD_HDR10=0"):
                cmd += ["--env", kv]
            cmd += ["--env", "SAUD_FG_TARGET=60" if mode == "pc4kfg" else "SAUD_FG=0"]
        procname = "SAUD_PS3_BLJM60313.exe"
    json.dump({"cmd": cmd, "mode": mode, "lock": mine}, open(os.path.join(OUT, "launch.json"), "w"), indent=1)
    os.environ["PLAY_MANUAL"] = "1"; os.environ["PLAY_MASH_FROM"] = "0"; os.environ["PLAY_NO_START_FROM"] = "330" if mode == "rpcs3" else "50"
    rp = subprocess.Popen(cmd, stdout=open(os.path.join(OUT, "ref_record_stdout.txt"), "w"), stderr=subprocess.STDOUT)
    sp = subprocess.Popen([sys.executable, "-u", os.path.join(REF, "fps_pacing_20261205", "thread_sampler.py"), procname, os.path.join(OUT, "threads_ext.csv")])
    print("started", OUT, flush=True)
    presses = os.path.join(OUT, "presses.jsonl"); t0 = time.time(); picked = False
    def topmost():   # raise the game window above others WITHOUT activating it (no focus steal)
        pids = [l.split()[1] for l in tasks().splitlines() if l.startswith(procname.lower())]
        res = []
        @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        def cb(h, _):
            p = wt.DWORD(); user32.GetWindowThreadProcessId(h, ctypes.byref(p))
            if str(p.value) in pids and user32.IsWindowVisible(h):
                r = wt.RECT(); user32.GetWindowRect(h, ctypes.byref(r)); res.append((h, r.left, r.top, r.right-r.left, r.bottom-r.top))
                user32.SetWindowPos(h, wt.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)   # NOSIZE|NOMOVE|NOACTIVATE
            return True
        user32.EnumWindows(cb, 0); return res
    n = 0
    while rp.poll() is None:
        if False: pass
        if not picked and os.path.exists(presses):
            if ('"pick": %d' % (4 if mode == 'rpcs3' else 6)) in open(presses, errors="replace").read(): picked = True; tp = time.time() - t0; print("pick done at", round(tp, 1), flush=True)
        if picked:
            w = topmost(); st = time.time() - t0; st_epoch = time.time()
            if n == 0:
                from PIL import ImageGrab
                try: ImageGrab.grab(all_screens=True).resize((1280, 720)).save(os.path.join(OUT, "screen_at_first_window.png"))
                except Exception as e: print("grab", e)
            f = os.path.join(OUT, f"dd_{n:02d}_t{int(st):04d}.csv")
            r = subprocess.run([DD, "30", f], capture_output=True, text=True)
            json.dump({"n": n, "epoch_start": time.time() - 30 if False else None, "epoch_begin": st_epoch, "t_start_s": round(st, 1), "windows": w, "dd": r.stdout.strip()}, open(f + ".json", "w")); print(n, int(st), r.stdout.strip()[:200], flush=True); n += 1
        else: time.sleep(1)
    print("ref_record exit", rp.returncode)
    try: sp.wait(timeout=15)
    except Exception: sp.terminate()
finally:
    open(LOCK, "w").write("free\n"); print("lock released")