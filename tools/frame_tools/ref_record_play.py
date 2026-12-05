"""ref_record.py -- record a game window (PrintWindow, never steals focus) while a play-test style bot presses buttons.

Same bot as the AutoConverter play test: every 4 s, if the picture did not change (idle) or nothing was pressed for 12 s,
press the next of [confirm, confirm, START]. Two targets:
  pc     our recompiled exe: buttons go through PAD_FILE (cellPad closed-loop input)
  rpcs3  the sandbox RPCS3 copy: buttons are posted as key messages to its game window (keyboard pad: C = circle,
         Return = start); nothing is typed into any other window.

  python ref_record.py pc    --exe EXE --elf EBOOT.elf --game GAMEDIR --out DIR --secs 300 [--env K=V ...]
  python ref_record.py rpcs3 --exe rpcs3.exe --boot ISO --out DIR --secs 300

Output: DIR/frames/f_<ms>.jpg (fps --fps), DIR/presses.jsonl, DIR/record.mp4 (ffmpeg, if found), DIR/run.json.
Only the process this script starts is closed at the end.
"""
import argparse, ctypes, ctypes.wintypes as wt, glob, hashlib, json, os, shutil, subprocess, sys, time

user32 = ctypes.windll.user32; gdi32 = ctypes.windll.gdi32
PAD = {"CIRCLE": 0x2000, "CROSS": 0x4000, "START": 0x0008,
       "UP": 0x0010, "RIGHT": 0x0020, "DOWN": 0x0040, "LEFT": 0x0080}      # low byte = digital1, high byte = digital2
# 2026-12-05: Circle/Cross moved off the letter keys C/X to PgUp/Ins (sandbox rpcs3 Default.yml changed to match):
# with an Arabic keyboard layout active in the RPCS3 window, a posted C is not Qt Key_C, so the pad never saw Circle.
VK = {"CIRCLE": (0x21, 0x49), "CROSS": (0x2D, 0x52), "START": (0x0D, 0x1C),   # (virtual key, scan code)
      "UP": (0x26, 0x48), "RIGHT": (0x27, 0x4D), "DOWN": (0x28, 0x50), "LEFT": (0x25, 0x4B)}
EXTENDED = {"UP", "RIGHT", "DOWN", "LEFT", "CIRCLE", "CROSS"}   # arrows, PgUp, Ins carry the extended-key flag (lParam bit 24)
FFMPEG = shutil.which("ffmpeg") or next(iter(glob.glob(os.path.expandvars(
    r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\ffmpeg-*\bin\ffmpeg.exe"))), None)


def windows_of(pid):
    out = []
    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        p = wt.DWORD(); user32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(h):
            r = wt.RECT(); user32.GetClientRect(h, ctypes.byref(r))
            out.append((r.right * r.bottom, h))
        return True
    user32.EnumWindows(cb, 0)
    return [h for _, h in sorted(out, reverse=True)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


def grab(h):
    from PIL import Image
    r = wt.RECT(); user32.GetClientRect(h, ctypes.byref(r)); w, hh = r.right, r.bottom
    if w <= 0 or hh <= 0:
        return None
    wdc = user32.GetDC(h); mdc = gdi32.CreateCompatibleDC(wdc); bmp = gdi32.CreateCompatibleBitmap(wdc, w, hh)
    gdi32.SelectObject(mdc, bmp)
    user32.PrintWindow(h, mdc, 3)                       # PW_CLIENTONLY | PW_RENDERFULLCONTENT
    bi = BITMAPINFOHEADER(); bi.biSize = ctypes.sizeof(bi); bi.biWidth = w; bi.biHeight = -hh; bi.biPlanes = 1
    bi.biBitCount = 32; buf = ctypes.create_string_buffer(w * hh * 4)
    gdi32.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp); gdi32.DeleteDC(mdc); user32.ReleaseDC(h, wdc)
    return Image.frombuffer("RGB", (w, hh), buf, "raw", "BGRX", 0, 1)


def small_hash(im):
    g = im.convert("L").resize((32, 18)); px = list(g.getdata()); avg = sum(px) / len(px)
    return "".join("1" if p > avg else "0" for p in px)


def post_key(h, name):
    vk, sc = VK[name]; ext = (1 << 24) if name in EXTENDED else 0
    user32.PostMessageW(h, 0x0100, vk, 1 | (sc << 16) | ext); time.sleep(0.12)
    user32.PostMessageW(h, 0x0101, vk, 1 | (sc << 16) | ext | 0xC0000000)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("target", choices=["pc", "rpcs3"])
    ap.add_argument("--exe", required=True); ap.add_argument("--elf"); ap.add_argument("--game"); ap.add_argument("--boot")
    ap.add_argument("--out", required=True); ap.add_argument("--secs", type=float, default=300); ap.add_argument("--fps", type=float, default=5)
    ap.add_argument("--confirm", default="CIRCLE"); ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--maxw", type=int, default=1280)   # frames wider than this are stored scaled down to it
    # 2026-12-05 (second-map check): --pick REF.jpg:BUTTON:N[:THRESH] -- the first time a grabbed frame matches REF.jpg
    # (thumbnail NCC >= THRESH, default 0.93), press BUTTON N times before the bot goes on (e.g. RIGHT on the
    # character-select screen to start a different character's first battle). Done once per run; logged with "pick".
    ap.add_argument("--pick")
    a = ap.parse_args()
    pick = None
    if a.pick:
        sys.path.insert(0, r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\rpcs3_ref")
        from PIL import Image
        from frame_match import ncc
        from rpcs3_rsxcap import thumb_im
        pp = a.pick.split(":")                       # the path may hold a drive letter "C:", so parse from the right
        pthr = 0.93
        if len(pp) >= 4 and "." in pp[-1]:
            pthr = float(pp[-1]); pp = pp[:-1]
        ref_path, pbtn, pn = ":".join(pp[:-2]), pp[-2], int(pp[-1])
        # BUTTON may be a sequence "RIGHT/4,CIRCLE,CIRCLE": pressed in order, 2.5 s apart; "/n" = hold for n pad
        # reports (pc only; PAD_FILE's default hold is 40 reports, which menus auto-repeat -- a d-pad press wants ~4).
        pseq = []
        for item in pbtn.split(","):
            b, _, hold = item.partition("/")
            if b not in PAD and b != "WAIT":            # WAIT = press nothing for one 2.5 s step (15:38: a menu that
                # had just appeared ignored a RIGHT sent 2 s after the first match, so the default character ran)
                raise SystemExit(f"--pick: unknown button {b}")
            pseq.append((b, int(hold) if hold else 0))
        pick = {"ref": thumb_im(Image.open(ref_path))[0], "seq": pseq, "n": pn, "thr": pthr, "next": 0.0,
                "ncc": ncc, "thumb": thumb_im, "best": -1.0}
    if a.target == "rpcs3" or os.environ.get("PLAY_DPI") == "1":           # RPCS3 (Qt) is per-monitor DPI aware: capture at its physical size, not the scaled one
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            user32.SetProcessDPIAware()
    os.makedirs(os.path.join(a.out, "frames"), exist_ok=True)
    env = dict(os.environ); pad = os.path.join(a.out, "pad.txt")
    if a.target == "pc":
        g = a.game
        for d in ("saves", "pc_data/hdd0", "pc_data/hdd1", "pc_data/gamedata", "cwd"):
            os.makedirs(os.path.join(a.out, "sandbox", d), exist_ok=True)
        sb = os.path.join(a.out, "sandbox")
        env.update({"PS3_VFS_ROOT": g, "PS3_SAVEDATA_DIR": os.path.join(sb, "saves"), "PS3_HDD0_ROOT": os.path.join(sb, "pc_data", "hdd0"),
                    "PS3_HDD1_ROOT": os.path.join(sb, "pc_data", "hdd1"), "PS3_GAMEDATA_ROOT": os.path.join(sb, "pc_data", "gamedata"),
                    "PAD_FILE": pad, "SAUD_SETTINGS_OFF": "1"})
        open(pad, "w").close()
        cmd = [a.exe, a.elf]; cwd = os.path.join(sb, "cwd")
    else:
        cmd = [a.exe, "--no-gui", a.boot]; cwd = os.path.dirname(a.exe)
    for kv in a.env:
        k, v = kv.split("=", 1); env[k] = v
    logf = open(os.path.join(a.out, "game_stdout.log"), "w", encoding="utf-8", errors="replace")
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=logf, stderr=subprocess.STDOUT)
    t0 = time.time(); seq = [a.confirm, a.confirm, "START"]; k = 0
    last_hash, same, last_press, next_tick, nframes = None, 0, 0.0, 4.0, 0
    MASH_FROM = float(os.environ.get("PLAY_MASH_FROM", "0")); last_mash = 0.0
    NO_START_FROM = float(os.environ.get("PLAY_NO_START_FROM", "0"))
    MANUAL = os.environ.get("PLAY_MANUAL", "0") == "1"; fight = False; last_fight = 0.0
    presses = open(os.path.join(a.out, "presses.jsonl"), "w")
    h = None; grab_fail = None
    try:
        while time.time() - t0 < a.secs and p.poll() is None:
            t = time.time() - t0
            if not h:
                ws = windows_of(p.pid); h = ws[0] if ws else None
                if not h:
                    time.sleep(0.5); continue
            im = grab(h)
            if im is None:
                # 2026-12-05: a run lost every frame after 161 s (window minimised or replaced) and, because presses
                # only happened on grabbed frames, the bot stopped pressing and the game sat on one screen.
                # Log the state change once, look the window up again if it is gone, and keep pressing on the timer.
                iconic, alive_w = bool(user32.IsIconic(h)), bool(user32.IsWindow(h))
                if (iconic, alive_w) != grab_fail:
                    presses.write(json.dumps({"t": round(t, 2), "event": "grab_fail", "iconic": iconic,
                                              "is_window": alive_w}) + "\n"); presses.flush()
                    grab_fail = (iconic, alive_w)
                if not alive_w:
                    h = None
            else:
                if grab_fail:
                    presses.write(json.dumps({"t": round(t, 2), "event": "grab_ok"}) + "\n"); presses.flush()
                    grab_fail = None
                if im.size[0] > a.maxw:   # store at --maxw (default 1280; a 4K window would be 4x the disk)
                    im = im.resize((a.maxw, round(im.size[1] * a.maxw / im.size[0])))
                im.save(os.path.join(a.out, "frames", f"f_{int(t * 1000):07d}.jpg"), quality=90); nframes += 1
                if pick and t >= pick["next"]:
                    pick["next"] = t + 0.5
                    sc = pick["ncc"](pick["thumb"](im)[0], pick["ref"]); pick["best"] = max(pick["best"], sc)
                    if sc >= pick["thr"]:
                        step = 0
                        for i in range(pick["n"]):
                            for pb, hold in pick["seq"]:
                                step += 1
                                if pb == "WAIT":
                                    pass
                                elif a.target == "pc":
                                    for _ in range(60):            # PAD_FILE handshake: the game empties the file
                                        if os.path.getsize(pad) == 0:
                                            break
                                        time.sleep(0.05)
                                    open(pad, "w").write(f"0x{PAD[pb]:04X} {hold}\n" if hold else f"0x{PAD[pb]:04X}\n")
                                else:
                                    post_key(h, pb)
                                presses.write(json.dumps({"t": round(time.time() - t0, 2), "button": pb, "hold": hold,
                                                          "pick": step, "ncc": round(float(sc), 4)}) + "\n"); presses.flush()
                                time.sleep(2.5)
                                g2 = grab(h)                      # keep a frame of every pick step for the record
                                if g2 is not None:
                                    if g2.size[0] > a.maxw:
                                        g2 = g2.resize((a.maxw, round(g2.size[1] * a.maxw / g2.size[0])))
                                    g2.save(os.path.join(a.out, "frames", f"f_{int((time.time() - t0) * 1000):07d}.jpg"), quality=90)
                                    nframes += 1
                        last_press = time.time() - t0; same = 0; pick = None
            if t >= next_tick:
                next_tick = t + 4.0
                if im is not None:
                    hs = small_hash(im); same = same + 1 if hs == last_hash else 0; last_hash = hs
                else:
                    same = 0                                      # no picture: press on the 12 s timer only
                if t > 20 and not (MANUAL and pick is None) and not (MASH_FROM and t >= MASH_FROM) and (same >= 1 or t - last_press >= 12):
                    b = seq[k % len(seq)]; k += 1; last_press = t
                    if b == "START" and NO_START_FROM and t >= NO_START_FROM: b = "CIRCLE"   # [fps_pacing] START would pause the battle
                    if a.target == "pc":
                        open(pad, "w").write(f"0x{PAD[b]:04X}\n")
                    elif h:
                        post_key(h, b)
                    presses.write(json.dumps({"t": round(t, 2), "button": b, "idle": same >= 1,
                                              "blind": im is None}) + "\n"); presses.flush()
            if MASH_FROM and t >= MASH_FROM and t - last_mash >= 2.0:   # [fps_pacing] attack/confirm with CIRCLE only (no START = no pause)
                last_mash = t
                if a.target == "pc":
                    if os.path.getsize(pad) == 0: open(pad, "w").write(f"0x{PAD['CIRCLE']:04X}\n")
                elif h:
                    post_key(h, "CIRCLE")
                presses.write(json.dumps({"t": round(t, 2), "button": "CIRCLE", "mash": True}) + "\n"); presses.flush()
            if MANUAL and pick is None:    # [fps_pacing] hand-driven by the agent through <out>\\inject.txt (e.g. "START,CIRCLE", "FIGHT", "STOP")
                ij = os.path.join(a.out, "inject.txt")
                if os.path.exists(ij):
                    try: toks = [x.strip().upper() for x in open(ij).read().replace("\n", ",").split(",") if x.strip()]; os.remove(ij)
                    except Exception: toks = []
                    for tok in toks:
                        if tok == "STOP": a.secs = 0
                        elif tok == "FIGHT": fight = True
                        elif tok == "FIGHTOFF": fight = False
                        elif tok in PAD:
                            if a.target == "pc":
                                for _ in range(60):
                                    if os.path.getsize(pad) == 0: break
                                    time.sleep(0.05)
                                open(pad, "w").write(f"0x{PAD[tok]:04X}\n")
                            elif h: post_key(h, tok)
                            presses.write(json.dumps({"t": round(time.time() - t0, 2), "button": tok, "inject": True}) + "\n"); presses.flush(); time.sleep(1.5)
                if fight and t - last_fight >= 3.0:
                    last_fight = t
                    if a.target == "pc":
                        if os.path.getsize(pad) == 0: open(pad, "w").write(f"0x{PAD['CIRCLE']:04X}\n")
                    elif h: post_key(h, "CIRCLE")
                    presses.write(json.dumps({"t": round(t, 2), "button": "CIRCLE", "fight": True}) + "\n"); presses.flush()
            dt = 1.0 / a.fps - ((time.time() - t0) - t)
            if dt > 0:
                time.sleep(dt)
    finally:
        alive = p.poll() is None
        if alive:
            for w in windows_of(p.pid):
                user32.PostMessageW(w, 0x0010, 0, 0)          # WM_CLOSE: ask our own process to close
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill(); p.wait(timeout=20)
        presses.close(); logf.close()
    run = {"target": a.target, "cmd": cmd, "secs": round(time.time() - t0, 1), "frames": nframes, "presses": k,
           "exit": p.returncode, "ended_alive": alive}
    if a.pick:
        run["pick_done"] = pick is None
        if pick is not None:
            run["pick_best_ncc"] = round(float(pick["best"]), 4)
    if FFMPEG and nframes:
        fr = sorted(glob.glob(os.path.join(a.out, "frames", "f_*.jpg")))
        ts = [int(os.path.basename(f)[2:9]) / 1000.0 for f in fr]
        with open(os.path.join(a.out, "frames", "frames.ffconcat"), "w") as cf:      # real capture times: a frame lasts until the next
            cf.write("ffconcat version 1.0\n")
            for i, f in enumerate(fr):
                cf.write(f"file '{os.path.basename(f)}'\nduration {max(0.01, (ts[i + 1] - ts[i]) if i + 1 < len(fr) else 1.0 / a.fps):.3f}\n")
            cf.write(f"file '{os.path.basename(fr[-1])}'\n")
        r = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "frames.ffconcat",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "10", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
                            os.path.join(a.out, "record.mp4")], capture_output=True, text=True, cwd=os.path.join(a.out, "frames"))
        run["mp4"] = os.path.join(a.out, "record.mp4") if r.returncode == 0 else ("ffmpeg failed: " + r.stderr[-300:])
    json.dump(run, open(os.path.join(a.out, "run.json"), "w"), indent=1)
    print(json.dumps(run))


if __name__ == "__main__":
    main()
