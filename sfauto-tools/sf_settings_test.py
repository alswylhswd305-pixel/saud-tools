"""sf_settings_test.py -- [2026-12-01] proves the display / frame-rate settings on a dev build, one game at a time, sandbox
save, the build's own saud_settings.ini (the file the in-game menu writes). Per case: write the settings, start the game,
read what Windows and the monitor really report (window style + client size, monitor refresh) and the game's own log
(present rate, display/refresh lines), screenshot, close; finally check Windows restored the desktop refresh rate.
  python sf_settings_test.py --exe-dir sfauto/exe_copies/rc15 --bat PLAY_Strikeforce_RC15.bat [--only name,...]
"""
import argparse, ctypes, json, os, re, shutil, subprocess, sys, time
from ctypes import wintypes
T = r"C:\Users\souds\Documents\Codex\ps3recomp-v020-test"; u32 = ctypes.windll.user32
u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # physical pixels, as the game
class DM(ctypes.Structure):
    _fields_ = [('n', ctypes.c_wchar * 32), ('a', wintypes.WORD * 4), ('f', wintypes.DWORD), ('pos', ctypes.c_long * 2), ('o', wintypes.DWORD * 2),
                ('s', ctypes.c_short * 5), ('form', ctypes.c_wchar * 32), ('lp', wintypes.WORD), ('bpp', wintypes.DWORD), ('w', wintypes.DWORD),
                ('h', wintypes.DWORD), ('fl', wintypes.DWORD), ('hz', wintypes.DWORD), ('x', wintypes.DWORD * 8)]
def monitor():
    d = DM(); d.a[2] = ctypes.sizeof(DM); u32.EnumDisplaySettingsW(None, -1, ctypes.byref(d)); return (d.w, d.h, d.hz)
def ps(cmd): return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True).stdout.strip()
def game_pid():
    o = ps("Get-Process MyGameRecomp -EA 0 | % { $_.Id }"); return int(o.split()[0]) if o else None
def window(pid):
    found = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        p = ctypes.c_ulong(); u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(h) and u32.GetWindowTextLengthW(h) > 0: found.append(h)
        return True
    u32.EnumWindows(cb, 0)
    if not found: return None
    h = found[0]; r = wintypes.RECT(); c = wintypes.RECT(); u32.GetWindowRect(h, ctypes.byref(r)); u32.GetClientRect(h, ctypes.byref(c))
    st = u32.GetWindowLongW(h, -16) & 0xFFFFFFFF
    return dict(hwnd=h, window=[r.left, r.top, r.right - r.left, r.bottom - r.top], client=[c.right, c.bottom],
                caption=bool(st & 0x00C00000) and not bool(st & 0x80000000), popup=bool(st & 0x80000000))

CASES = {
    "win_1280": dict(display_mode="0", win_size="1280", refresh="0", fps_limit="60"),
    "win_1920": dict(display_mode="0", win_size="1920", refresh="0", fps_limit="60"),
    "win_fit": dict(display_mode="0", win_size="0", refresh="0", fps_limit="60"),
    "borderless": dict(display_mode="1", win_size="0", refresh="0", fps_limit="60"),
    "fullscreen_120": dict(display_mode="2", win_size="0", refresh="120", fps_limit="60"),
    "fullscreen_60": dict(display_mode="2", win_size="0", refresh="60", fps_limit="60"),
    "fps_30": dict(display_mode="1", win_size="0", refresh="0", fps_limit="30"),
    "fps_off": dict(display_mode="1", win_size="0", refresh="0", fps_limit="0"),
    "vsync_off": dict(display_mode="1", win_size="0", refresh="0", fps_limit="60", vsync="0"),
}

def set_ini(path, kv):
    lines = open(path, encoding="utf-8").read().splitlines() if os.path.exists(path) else ["; test"]
    keys = set()
    for i, l in enumerate(lines):
        k = l.split("=")[0].strip()
        if k in kv: lines[i] = f"{k} = {kv[k]}"; keys.add(k)
    lines += [f"{k} = {v}" for k, v in kv.items() if k not in keys]
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--exe-dir", required=True); ap.add_argument("--bat", required=True); ap.add_argument("--only", default="")
    ap.add_argument("--wait", type=float, default=28); a = ap.parse_args()
    exe_dir = os.path.join(T, a.exe_dir); ini = os.path.join(exe_dir, "saud_settings.ini")
    out = os.path.join(T, "sfauto", "battle_bench", time.strftime("%Y%m%d-%H%M%S") + "_settings"); os.makedirs(out)
    sandbox = os.path.join(out, "sandbox"); shutil.copytree(os.path.join(T, "sfauto", "res_test_sandbox"), sandbox, ignore=shutil.ignore_patterns("*.png"))
    desk0 = monitor(); R = dict(desktop_before=desk0, cases={})
    shutil.copy(ini, os.path.join(out, "settings_before.ini")) if os.path.exists(ini) else None
    for name, kv in CASES.items():
        if a.only and name not in a.only.split(","): continue
        if game_pid(): print("a game is already running: stop"); break
        set_ini(ini, {"vsync": "1", **kv})
        env = dict(os.environ, PS3_GAMEDATA_ROOT=sandbox, PAD_NO_KEYBOARD="1", PS3_MUTE="1")
        subprocess.Popen(["cmd", "/c", os.path.join(T, a.bat)], cwd=T, env=env, creationflags=0x08000000)
        time.sleep(a.wait); pid = game_pid(); res = dict(settings=kv)
        if not pid: res["error"] = "game did not start"; R["cases"][name] = res; continue
        res["window"] = window(pid); res["monitor_during"] = monitor()
        if res["window"]: res["window"].pop("hwnd")
        subprocess.run([sys.executable, "-I", "-B", os.path.join(T, "sfauto", "tools", "sf_wingrab.py"), str(pid), os.path.join(out, name + ".png")], capture_output=True)
        time.sleep(6)
        logs = sorted([f for f in os.listdir(os.path.join(T, "play_logs")) if f.endswith("_stderr.log")], key=lambda f: os.path.getmtime(os.path.join(T, "play_logs", f)))[-1]
        txt = open(os.path.join(T, "play_logs", logs), errors="replace").read()
        so = open(os.path.join(T, "play_logs", logs.replace("_stderr", "_stdout")), errors="replace").read()
        fps = re.findall(r"presents=\d+ in [\d.]+s = ([\d.]+) game fps", txt + so)
        res["game_fps_samples"] = fps[-3:]
        res["log"] = [l for l in (txt + so).splitlines() if re.search(r"\[sf-settings\]|\[sf-display\] windowed|tearing|FPS_CAP", l)][-6:]
        ps(f"Stop-Process -Id {pid} -Force"); time.sleep(4); res["monitor_after_exit"] = monitor()
        R["cases"][name] = res; print(name, json.dumps(res), flush=True)
    R["desktop_after"] = monitor()
    if os.path.exists(os.path.join(out, "settings_before.ini")): shutil.copy(os.path.join(out, "settings_before.ini"), ini)
    json.dump(R, open(os.path.join(out, "settings_test.json"), "w"), indent=1); print("report", out)

if __name__ == "__main__":
    main()
