# focus_cycle.py PID N -- N times: Alt+Tab away from the game (it leaves exclusive fullscreen), wait, bring it back,
# move around for a few seconds. Prints 'CRASHED at cycle k' if the game process disappears.
import ctypes, ctypes.wintypes as wt, subprocess, sys, time, os
u = ctypes.windll.user32; k32 = ctypes.windll.kernel32
pid, n = int(sys.argv[1]), int(sys.argv[2]); H = os.path.dirname(os.path.abspath(__file__))
def alive():
    h = k32.OpenProcess(0x1000, False, pid)
    if not h: return False
    c = wt.DWORD(); k32.GetExitCodeProcess(h, ctypes.byref(c)); k32.CloseHandle(h); return c.value == 259
def game_hwnd():
    f = []; E = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h): f.append(h)
        return True
    u.EnumWindows(E(cb), 0); return f[0] if f else None
def key(*vs):
    for v in vs: u.keybd_event(v, 0, 0, 0); time.sleep(0.05)
    for v in reversed(vs): u.keybd_event(v, 0, 2, 0); time.sleep(0.03)
for i in range(1, n + 1):
    if not alive(): print('CRASHED before cycle', i); sys.exit(1)
    key(0x12, 0x09); time.sleep(4)                       # Alt+Tab away
    h = game_hwnd()
    if h: u.ShowWindow(h, 9); key(0x12); u.SetForegroundWindow(h)   # back to the game
    time.sleep(3)
    subprocess.run([sys.executable, os.path.join(H, 'cmd.py'), 'stick:%d:2000' % (i * 70 % 360), 'X', 'wait:300', 'X'], timeout=60)
    time.sleep(1)
    fg = wt.DWORD(); u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(fg))
    print('cycle %d done, game alive %s, game in front %s' % (i, alive(), fg.value == pid), flush=True)
print('CRASHED' if not alive() else 'SURVIVED', n, 'cycles')
