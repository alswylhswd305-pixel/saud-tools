"""rpcs3_rsxcap.py -- run the sandbox RPCS3 copy with the play-test bot and trigger RPCS3's own RSX frame capture
(game-window shortcut "RSX Capture" = Alt+C, file lands in rpcs3/captures/*_capture.rrc.gz) when the picture matches
a reference frame.  Diagnostic tool for the SW3Z missing-objects compare (2026-12-05).  Nothing is typed into any
other window: Alt+C is posted to RPCS3's game window; the Alt state is set only in the input state shared with that
window's thread (AttachThreadInput + SetKeyboardState), never system-wide, and is cleared right after.

  python rpcs3_rsxcap.py --exe rpcs3.exe --boot ISO --out DIR --secs 600 --ref REF.jpg [--thr 0.95] [--max 3]
  python rpcs3_rsxcap.py ... --test-at 45            (test: post Alt+C at t=45 s regardless of the picture)

Output: DIR/frames/*.jpg, DIR/presses.jsonl (bot presses, capture triggers with match scores), DIR/run.json.
Only the process this script starts is closed at the end.
"""
import argparse, ctypes, ctypes.wintypes as wt, glob, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ref_record import windows_of, grab, post_key, small_hash, user32      # same bot / grabber as the recorder
from frame_match import ncc
import numpy as np
from PIL import Image, ImageFilter

kernel32 = ctypes.windll.kernel32
WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0104, 0x0105


def thumb_im(im, size=(64, 36)):
    g = im.convert("L").resize(size, Image.BILINEAR)
    return np.asarray(g, dtype=np.float32), np.asarray(g.filter(ImageFilter.FIND_EDGES), dtype=np.float32)


def post_alt_c(h, shared_state):
    """Post Alt+C to window h.  shared_state=True also marks Alt as down in the input state shared with h's thread."""
    lp = 1 | (0x2E << 16) | (1 << 29)                     # repeat 1, scan code of C, context code (Alt held)
    tid_t = user32.GetWindowThreadProcessId(h, None); tid_s = kernel32.GetCurrentThreadId(); attached = False
    ks = (ctypes.c_ubyte * 256)()
    try:
        if shared_state:
            attached = bool(user32.AttachThreadInput(tid_s, tid_t, True))
            user32.GetKeyboardState(ks); ks[0x12] |= 0x80; ks[0xA4] |= 0x80; user32.SetKeyboardState(ks)
        user32.PostMessageW(h, WM_SYSKEYDOWN, 0x12, 1 | (0x38 << 16) | (1 << 29))
        user32.PostMessageW(h, WM_SYSKEYDOWN, 0x43, lp)
        time.sleep(0.35)                                   # let RPCS3's GUI thread handle it while Alt reads as down
        user32.PostMessageW(h, WM_SYSKEYUP, 0x43, lp | 0xC0000000)
        user32.PostMessageW(h, 0x0101, 0x12, 1 | (0x38 << 16) | 0xC0000000)
        time.sleep(0.1)
    finally:
        if shared_state:
            ks[0x12] &= 0x7F; ks[0xA4] &= 0x7F; user32.SetKeyboardState(ks)
            if attached:
                user32.AttachThreadInput(tid_s, tid_t, False)
    return attached


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True); ap.add_argument("--boot", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--secs", type=float, default=600); ap.add_argument("--fps", type=float, default=5)
    ap.add_argument("--ref"); ap.add_argument("--thr", type=float, default=0.95); ap.add_argument("--max", type=int, default=3)
    ap.add_argument("--gap", type=float, default=0.6); ap.add_argument("--after", type=float, default=15)
    ap.add_argument("--test-at", type=float); ap.add_argument("--confirm", default="CIRCLE")
    a = ap.parse_args()
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        user32.SetProcessDPIAware()
    os.makedirs(os.path.join(a.out, "frames"), exist_ok=True)
    capdir = os.path.join(os.path.dirname(a.exe), "captures"); before = set(os.listdir(capdir)) if os.path.isdir(capdir) else set()
    ref = None
    if a.ref:
        ref = thumb_im(Image.open(a.ref))
    logf = open(os.path.join(a.out, "game_stdout.log"), "w", encoding="utf-8", errors="replace")
    p = subprocess.Popen([a.exe, "--no-gui", a.boot], cwd=os.path.dirname(a.exe), stdout=logf, stderr=subprocess.STDOUT)
    t0 = time.time(); seq = [a.confirm, a.confirm, "START"]; k = 0
    last_hash, same, last_press, next_tick, nframes = None, 0, 0.0, 4.0, 0
    ncap, last_cap, end_at, best = 0, -99.0, None, (0.0, 0.0)
    presses = open(os.path.join(a.out, "presses.jsonl"), "w"); h = None
    def log(d):
        presses.write(json.dumps(d) + "\n"); presses.flush()
    try:
        while time.time() - t0 < a.secs and p.poll() is None:
            t = time.time() - t0
            if end_at and t >= end_at:
                break
            if not h:
                ws = windows_of(p.pid); h = ws[0] if ws else None
                if not h:
                    time.sleep(0.5); continue
            im = grab(h)
            if im is None and not user32.IsWindow(h):
                h = None
            if im is not None:
                small = im.resize((1280, round(im.size[1] * 1280 / im.size[0]))) if im.size[0] > 1280 else im
                small.save(os.path.join(a.out, "frames", f"f_{int(t * 1000):07d}.jpg"), quality=90); nframes += 1
                if ref is not None and ncap < a.max:
                    g, e = thumb_im(im); s = ncc(g, ref[0])
                    if s > best[0]:
                        best = (s, round(t, 2))
                    if s >= a.thr and t - last_cap >= a.gap:
                        att = post_alt_c(h, True); ncap += 1; last_cap = t
                        log({"t": round(t, 2), "event": "rsx_capture", "score": round(s, 4), "edge": round(ncc(e, ref[1]), 4),
                             "attached": att, "frame": f"f_{int(t * 1000):07d}.jpg"})
                        if ncap >= a.max:
                            end_at = t + a.after
            if a.test_at is not None and ncap == 0 and t >= a.test_at:
                log({"t": round(t, 2), "event": "test_capture_plain"}); post_alt_c(h, False); ncap = 1; last_cap = t
            elif a.test_at is not None and ncap == 1 and t >= a.test_at + 10:
                new = set(os.listdir(capdir)) - before if os.path.isdir(capdir) else set()
                log({"t": round(t, 2), "event": "test_check_plain", "new_files": sorted(new)})
                if not new:
                    att = post_alt_c(h, True); log({"t": round(t, 2), "event": "test_capture_shared_state", "attached": att})
                ncap = 2; end_at = t + a.after
            if t >= next_tick:
                next_tick = t + 4.0
                if im is not None:
                    hs = small_hash(im); same = same + 1 if hs == last_hash else 0; last_hash = hs
                else:
                    same = 0
                if t > 20 and (same >= 1 or t - last_press >= 12) and not end_at:
                    b = seq[k % len(seq)]; k += 1; last_press = t
                    if h:
                        post_key(h, b)
                    log({"t": round(t, 2), "button": b, "idle": same >= 1, "blind": im is None})
            dt = 1.0 / a.fps - ((time.time() - t0) - t)
            if dt > 0:
                time.sleep(dt)
    finally:
        alive = p.poll() is None
        if alive:
            for w in windows_of(p.pid):
                user32.PostMessageW(w, 0x0010, 0, 0)
            try:
                p.wait(timeout=60)                       # a capture may still be compressing: give it time
            except subprocess.TimeoutExpired:
                p.kill(); p.wait(timeout=20)
        presses.close(); logf.close()
    new = sorted(set(os.listdir(capdir)) - before) if os.path.isdir(capdir) else []
    run = {"secs": round(time.time() - t0, 1), "frames": nframes, "presses": k, "captures_triggered": ncap,
           "best_score": best, "new_capture_files": new, "exit": p.returncode, "ended_alive": alive}
    json.dump(run, open(os.path.join(a.out, "run.json"), "w"), indent=1)
    print(json.dumps(run))


if __name__ == "__main__":
    main()
