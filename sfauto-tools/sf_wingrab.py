"""sf_wingrab.py -- capture OUR game's window at its real on-screen pixel size (DPI aware; the old shot tools capture a
DPI-virtualised, downscaled image, which hides resolution differences).   python sf_wingrab.py PID OUT.png"""
import ctypes, ctypes.wintypes as wt, sys
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # per-monitor v2
from PIL import ImageGrab
pid, out = int(sys.argv[1]), sys.argv[2]
u = ctypes.windll.user32; found = []
E = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
def cb(h, l):
    p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
    if p.value == pid and u.IsWindowVisible(h) and u.GetWindowTextLengthW(h) > 0: found.append(h)
    return True
u.EnumWindows(E(cb), 0)
if not found: sys.exit("no window")
h = found[0]; r = wt.RECT(); u.GetClientRect(h, ctypes.byref(r)); pt = wt.POINT(0, 0); u.ClientToScreen(h, ctypes.byref(pt))
u.SetForegroundWindow(h)
import time; time.sleep(0.4)
im = ImageGrab.grab(bbox=(pt.x, pt.y, pt.x + r.right, pt.y + r.bottom), all_screens=True); im.save(out); print(out, im.size)
