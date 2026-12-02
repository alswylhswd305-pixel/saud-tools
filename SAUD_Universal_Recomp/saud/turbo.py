"""saud.turbo -- resource-aware parallel execution for CPU-only SAUD work (lift, case generation, compile, equivalence).

Modes (SAUD_MODE=balanced|turbo, default balanced):
  balanced  workers = logical cores / 2            (development while you use the PC)
  turbo     workers = logical cores - 2            (unattended)
Guards, always on:
  * memory: a job is started only while free RAM >= SAUD_MIN_FREE_GB (default 8); workers shrink to fit
    an estimated per-job size (mem_per_job_gb)
  * GPU test isolation: while a game test is running (MyGameRecomp.exe), workers = 2 and every child process runs at
    BELOW_NORMAL priority, so a live frame-rate measurement is not disturbed
No "maximum" mode: CPU temperature needs administrator access on Windows (not requested); turbo is the safe ceiling.
"""
import concurrent.futures as cf, ctypes, os, subprocess, time

BELOW_NORMAL = 0x00004000


def free_gb():
    class MS(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                    ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("x", ctypes.c_ulonglong)]
    m = MS(); m.len = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / 2**30


def game_running():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq MyGameRecomp.exe", "/NH"], capture_output=True, text=True, timeout=10).stdout
        return "MyGameRecomp.exe" in out
    except Exception:
        return False


def plan(mem_per_job_gb=1.0, mode=None):
    """-> (workers, creationflags, reason)"""
    mode = (mode or os.environ.get("SAUD_MODE", "balanced")).lower()
    n = os.cpu_count() or 4
    w = max(1, n // 2) if mode != "turbo" else max(1, n - 2)
    flags, why = 0, f"{mode}: {w} of {n} logical cores"
    if game_running():
        w, flags, why = min(w, 2), BELOW_NORMAL, "game test running: 2 workers, below-normal priority"
    room = free_gb() - float(os.environ.get("SAUD_MIN_FREE_GB", "8"))
    cap = max(1, int(room / mem_per_job_gb)) if room > 0 else 1
    if cap < w: w, why = cap, why + f"; memory caps at {cap}"
    return w, flags, why


def run_cmds(cmds, mem_per_job_gb=1.0, mode=None, cwd=None, env=None, timeout=None):
    """run shell-free commands in parallel; -> list of (cmd, returncode, stdout+stderr, seconds) in input order"""
    w, flags, why = plan(mem_per_job_gb, mode)
    def one(c):
        t0 = time.time()
        r = subprocess.run(c, capture_output=True, text=True, cwd=cwd, env=env, creationflags=flags, timeout=timeout)
        return c, r.returncode, (r.stdout or "") + (r.stderr or ""), time.time() - t0
    with cf.ThreadPoolExecutor(max_workers=w) as ex:
        res = list(ex.map(one, cmds))
    return res, w, why
