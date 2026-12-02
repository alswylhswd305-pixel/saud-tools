"""sf_devwalk.py -- SAUD Developer Mode: closed-loop control of OUR running game (position read + PAD_FILE input).

  python sf_devwalk.py pos                         live player position (x, y, z) from guest memory
  python sf_devwalk.py walk X Z [--tol 80] [--timeout 40]   steer the player to world (X, Z) by reading the position
  python sf_devwalk.py press CROSS [--n 1] [--gap 0.5]       press a button n times
  python sf_devwalk.py stick SX SY --secs S                  raw stick hold (0..255, 128 = centre, SY 0 = up)
  python sf_devwalk.py shot OUT.png                          screenshot of the game window

Why: open-loop replay of recorded stick input drifts (the stick is camera-relative and the start state differs), so a
run that must reach a place (the Noticeboard, a gate) walks there by position instead. The stick-to-world rotation is
learned on line from each step's observed displacement, so camera turns are followed.
Player position (Strikeforce BLUS30471): big-endian float x,y,z at guest 0x008D3800 (found with sf_posfind.py from
battle_bench/20261129-075800_posfind2; spawn 9500,4950,16700; y = height). Reads only; the input goes through PAD_FILE.
Only acts on a game started from sfauto/exe_copies (our own test instance).
"""
import argparse, ctypes, importlib.util, math, os, struct, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); SF = os.path.abspath(os.path.join(HERE, ".."))
PAD = os.path.join(SF, "ringwatch_work", "pad.txt"); NOWIN = 0x08000000
POS_ADDR = 0x008D3800
_s = importlib.util.spec_from_file_location("sf_devmem", os.path.join(HERE, "sf_devmem.py"))
DM = importlib.util.module_from_spec(_s); _s.loader.exec_module(DM)
_r = importlib.util.spec_from_file_location("saud_replay", os.path.join(HERE, "saud_replay.py"))
SR = importlib.util.module_from_spec(_r); _r.loader.exec_module(SR)

def our_game():
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-Process MyGameRecomp -ErrorAction SilentlyContinue | % { \"$($_.Id)|$($_.Path)\" }"],
                         capture_output=True, text=True, creationflags=NOWIN).stdout.split()
    games = [l.split("|", 1) for l in out if "|" in l]
    ours = [int(p) for p, path in games if "\\sfauto\\exe_copies\\" in path]
    if len(games) != 1 or len(ours) != 1: sys.exit(f"need exactly one running test game from sfauto/exe_copies, found {games}")
    return ours[0]

class Game:
    def __init__(s):
        s.pid = our_game(); s.h = DM.k32.OpenProcess(0x0400 | 0x0010, False, s.pid)
        if not s.h: sys.exit("OpenProcess failed")
        s.vb = DM.find_vm(s.h)
        if s.vb is None: sys.exit("guest memory block not found")
    def read(s, ga, n):
        buf = ctypes.create_string_buffer(n); got = ctypes.c_size_t(0)
        if not DM.k32.ReadProcessMemory(s.h, ctypes.c_void_p(s.vb + ga), buf, n, ctypes.byref(got)): return None
        return buf.raw[:got.value]
    def pos(s):
        for _ in range(5):   # a single ReadProcessMemory can fail transiently (seen 2026-11-29 13:22): retry briefly
            b = s.read(POS_ADDR, 12)
            if b and len(b) == 12: return struct.unpack(">fff", b)
            time.sleep(0.05)
        return None

def pad_write(mask, polls, sx=None, sy=None, wait=True):
    cmd = "0x%05X %d" % (mask, polls) + (" %d %d" % (sx, sy) if sx is not None else "")
    t = time.time()
    while wait and os.path.exists(PAD) and os.path.getsize(PAD) > 0 and time.time() - t < 2: time.sleep(0.002)
    with open(PAD, "w") as f: f.write(cmd)

def stick_for(angle, mag=1.0):
    """stick angle (0 = up, +90 = right) -> (sx, sy) in 0..255"""
    r = math.radians(angle)
    return int(round(128 + 127 * mag * math.sin(r))), int(round(128 - 127 * mag * math.cos(r)))

def walk(g, tx, tz, tol=80.0, timeout=40.0, step=0.25, log=print):
    """Steer to (tx, tz). theta = world-move angle minus stick angle, learned from each step (camera follows)."""
    theta = None; t0 = time.time(); stuck = 0; last = g.pos()
    while time.time() - t0 < timeout:
        p = g.pos()
        if p is None: log("position unreadable"); return False
        dx, dz = tx - p[0], tz - p[2]; d = math.hypot(dx, dz)
        if d <= tol: pad_write(0x10000, 2, 128, 128); log(f"arrived ({p[0]:.0f},{p[2]:.0f}) d={d:.0f}"); return True
        want = math.degrees(math.atan2(dx, -dz))            # world angle with 0 = -z ("north"), +90 = +x
        sa = (want - theta) if theta is not None else 0.0
        mag = 1.0 if d > 4 * tol else 0.6
        sx, sy = stick_for(sa, mag)
        polls = max(2, int(step * 30))
        pad_write(0x10000, polls, sx, sy); time.sleep(step)
        q = g.pos()
        if q is None: log("position unreadable after a step"); continue
        mx, mz = q[0] - p[0], q[2] - p[2]; m = math.hypot(mx, mz)
        if m > 5:
            got = math.degrees(math.atan2(mx, -mz)); err = (got - sa)
            est = (err + 180) % 360 - 180
            theta = est if theta is None else theta + 0.6 * (((est - theta) + 180) % 360 - 180)
            stuck = 0
        else:
            stuck += 1
            if stuck >= 6: log(f"not moving at ({q[0]:.0f},{q[2]:.0f}) (menu/dialog open, or blocked)"); pad_write(0x10000, 2, 128, 128); return False
    pad_write(0x10000, 2, 128, 128); p = g.pos(); log(f"timeout at ({p[0]:.0f},{p[2]:.0f})"); return False

def walk_to_board(g, board, log=print, plaza=(9950, 14700), tries=3):
    """[2026-11-29] Reach the Noticeboard reliably (shared by sf_quests / sf_crowd_ab). Failures seen: stuck ~100 units to
    the RIGHT of the board at (10100, 13030) and one wrong-way run after a camera turn. Approach from a waypoint straight in
    front of it (board z + 260), then the board; on failure go back to the plaza (camera/theta reset) and try again."""
    bx, bz = board
    for k in range(tries):
        if k: log(f"board approach retry {k}: back to the plaza"); walk(g, plaza[0], plaza[1], 80, 30, log=log)
        if not walk(g, bx, bz + 260, 50, 25, log=log): continue
        if walk(g, bx, bz, 20 if k == 0 else 35, 20, log=log): return True
    return False

def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("pos")
    w = sp.add_parser("walk"); w.add_argument("x", type=float); w.add_argument("z", type=float)
    w.add_argument("--tol", type=float, default=80.0); w.add_argument("--timeout", type=float, default=40.0)
    b = sp.add_parser("press"); b.add_argument("button"); b.add_argument("--n", type=int, default=1); b.add_argument("--gap", type=float, default=0.5)
    st = sp.add_parser("stick"); st.add_argument("sx", type=int); st.add_argument("sy", type=int); st.add_argument("--secs", type=float, default=0.5)
    sh = sp.add_parser("shot"); sh.add_argument("out")
    a = ap.parse_args()
    if a.cmd == "shot":
        pid = our_game()
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(SF, "fix1803_scissor", "shot_full.ps1" if os.environ.get("SF_SHOT_FULL") else "shot_pw.ps1"),
                        "-ProcId", str(pid), "-Out", os.path.abspath(a.out)], capture_output=True, timeout=40, creationflags=NOWIN)
        print("shot", a.out, os.path.exists(a.out)); return
    if a.cmd == "press":
        m = 0
        for name in a.button.upper().split("+"): m |= SR.PS3[name]
        for i in range(a.n):
            pad_write(m, 3); time.sleep(0.15); pad_write(0x10000, 2, 128, 128); time.sleep(a.gap)
        print(f"pressed {a.button} x{a.n}"); return
    if a.cmd == "stick":
        pad_write(0x10000, max(2, int(a.secs * 30)), a.sx, a.sy); time.sleep(a.secs); pad_write(0x10000, 2, 128, 128); return
    g = Game()
    if a.cmd == "pos":
        p = g.pos(); print("pos", None if p is None else "%.1f %.1f %.1f" % p); return
    if a.cmd == "walk":
        sys.exit(0 if walk(g, a.x, a.z, a.tol, a.timeout) else 1)

if __name__ == "__main__":
    main()
