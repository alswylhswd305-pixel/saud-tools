# grab_win.py OUTNAME -- one screen grab of the sandbox game's window (what is really on screen, overlay included)
import ctypes, ctypes.wintypes as wt, os, sys
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
from PIL import ImageGrab
H = os.path.dirname(os.path.abspath(__file__)); u = ctypes.windll.user32
pid = int(open(os.path.join(H, 'last_pid.txt')).read().strip()); found = []
E = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
def cb(h, l):
    p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
    if p.value == pid and u.IsWindowVisible(h): found.append(h)
    return True
u.EnumWindows(E(cb), 0)
h = found[0]; r = wt.RECT(); u.GetClientRect(h, ctypes.byref(r)); pt = wt.POINT(0, 0); u.ClientToScreen(h, ctypes.byref(pt))
im = ImageGrab.grab(bbox=(pt.x, pt.y, pt.x + r.right, pt.y + r.bottom), all_screens=True)
out = os.path.join(H, 'shots', sys.argv[1] + '.png'); im.save(out); print(out)
