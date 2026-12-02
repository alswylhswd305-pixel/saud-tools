# win_grab.py OUTNAME [N] -- while the character runs, grab N consecutive images of the sandbox game's window from the
# screen (what you actually see, in-between frames included) and save a contact sheet to tests\shots\OUTNAME.png
import ctypes, ctypes.wintypes as wt, os, subprocess, sys, threading, time
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
from PIL import ImageGrab, Image
H = os.path.dirname(os.path.abspath(__file__)); u = ctypes.windll.user32
name = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 6
pid = int(open(os.path.join(H, 'last_pid.txt')).read().strip()); found = []
E = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
def cb(h, l):
    p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
    if p.value == pid and u.IsWindowVisible(h): found.append(h)
    return True
u.EnumWindows(E(cb), 0)
h = found[0]; r = wt.RECT(); u.GetClientRect(h, ctypes.byref(r)); pt = wt.POINT(0, 0); u.ClientToScreen(h, ctypes.byref(pt))
box = (pt.x, pt.y, pt.x + r.right, pt.y + r.bottom)
threading.Thread(target=lambda: subprocess.run([sys.executable, os.path.join(H, 'cmd.py'), 'stick:90:3000']), daemon=True).start()
time.sleep(0.8)
ims = [ImageGrab.grab(bbox=box, all_screens=True) for i in range(n)]
cols = 3; g = Image.new('RGB', (960 * cols, 540 * ((n + cols - 1) // cols)))
for i, im in enumerate(ims): g.paste(im.resize((960, 540)), ((i % cols) * 960, (i // cols) * 540))
os.makedirs(os.path.join(H, 'shots'), exist_ok=True); g.save(os.path.join(H, 'shots', name + '.png')); print(os.path.join(H, 'shots', name + '.png'))
