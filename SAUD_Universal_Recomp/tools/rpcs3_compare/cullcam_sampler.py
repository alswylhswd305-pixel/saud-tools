"""cullcam_sampler.py -- read-only timeline of the SW3Z cull-job camera during a run (2026-12-05, walls).

Every --period seconds, reads the 5-plane frustum block that every StageObjVFCull SPU job uses (heap E + 0x2B7EC00:
guest 0x19C7EC00 in our memres exe, 0x38F7EC00 in RPCS3) and writes one line when something changes: seconds since the
sampler started, camera apex (x, y, z), yaw, and the per-job type-5 (in view) record counts of the 8 cull jobs
(job j output buffer = E + 0x2B49200 + j*0x4B80; size word at +0x0C, records [type, size, ptr, ...] from +0x10).
The host base is found the same way as memscan.py (first placement record of a known position; its +0xB4 word is its
own guest address).  Nothing is written to the process.

  python cullcam_sampler.py --proc NAME --out FILE [--frustum 0x19C7EC00] [--period 0.05] [--wait 900]
"""
import argparse, ctypes, json, os, struct, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from memscan import find_pid, scan, k32

ap = argparse.ArgumentParser()
ap.add_argument("--proc", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--frustum", type=lambda s: int(s, 0), default=0x19C7EC00)
ap.add_argument("--period", type=float, default=0.05); ap.add_argument("--wait", type=float, default=900)
ap.add_argument("--raw", default="")   # dir: on every change also save frustum 0x130 + job inputs + 8 job outputs
a = ap.parse_args()
ENT0 = a.frustum - 0x848480                      # job 0 input entries (E+0x2336780)
RAWN = 0x130 + 0x2580 * 8 + 0x4B80 * 8
if a.raw:
    os.makedirs(a.raw, exist_ok=True)
OUT0 = a.frustum - 0x35A00                       # job 0 output buffer (E+0x2B49200) relative to the frustum block
t0 = time.time(); pid = None; hb = None
while time.time() - t0 < a.wait and hb is None:
    pid = pid or find_pid(a.proc)
    if not pid:
        time.sleep(1); continue
    try:
        hits, nb, dt = scan(pid, [(14500.0, 58500.0)], stop_rec=True)
    except SystemExit:
        time.sleep(2); continue
    recs = [x for x in hits["14500.0,58500.0"] if x["dz"] == 8 and x["ctx"][16:24] == "00000001"]
    if recs:
        host = int(recs[0]["host"], 16)
        h = k32.OpenProcess(0x0410, False, pid); buf = ctypes.create_string_buffer(4); got = ctypes.c_size_t(0)
        k32.ReadProcessMemory(h, ctypes.c_void_p(host - 16 + 0xB4), buf, 4, ctypes.byref(got)); k32.CloseHandle(h)
        selfp = struct.unpack(">I", buf.raw)[0]; hb = host - 16 - selfp
        print(json.dumps({"host_base": hex(hb), "record_guest": hex(selfp), "found_after_s": round(time.time() - t0, 1)}),
              flush=True)
    else:
        time.sleep(2)
if hb is None:
    print(json.dumps({"error": "host base not found"})); sys.exit(1)
h = k32.OpenProcess(0x0410, False, pid)
f = open(a.out, "w"); n = 0; last = None
blk = ctypes.create_string_buffer(0x50); outb = ctypes.create_string_buffer(0x4B80 * 8); got = ctypes.c_size_t(0)
while True:
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(hb + a.frustum), blk, 0x50, ctypes.byref(got)):
        break                                        # process gone
    P = np.array(struct.unpack(">20f", blk.raw)).reshape(5, 4)
    try:
        c = np.linalg.lstsq(P[:4, :3], -P[:4, 3], rcond=None)[0]
    except Exception:
        c = np.array([0, 0, 0])
    nv = P[4, :3]; yaw = float(np.degrees(np.arctan2(nv[0], nv[2])))
    k32.ReadProcessMemory(h, ctypes.c_void_p(hb + OUT0), outb, 0x4B80 * 8, ctypes.byref(got))
    cnt = []
    for j in range(8):
        base = j * 0x4B80; p = base + 0x10; c5 = 0
        while p < base + 0x4B80 - 0x14:
            t, sz = struct.unpack_from(">2I", outb.raw, p)
            if t not in (2, 5) or sz not in (0x10, 0x14):
                break
            c5 += t == 5; p += sz
        cnt.append(c5)
    key = (tuple(int(v) for v in np.round(c)), round(yaw, 1), tuple(cnt))
    if key != last:
        f.write(json.dumps({"t": round(time.time() - t0, 2), "cam": list(key[0]), "yaw": key[1], "type5_per_job": cnt})
                + "\n")
        f.flush(); n += 1; last = key
        if a.raw:                                    # layout: frustum 0x130 | inputs 8*0x2580 | outputs 8*0x4B80
            fb = ctypes.create_string_buffer(0x130); ib = ctypes.create_string_buffer(0x2580 * 8)
            k32.ReadProcessMemory(h, ctypes.c_void_p(hb + a.frustum), fb, 0x130, ctypes.byref(got))
            k32.ReadProcessMemory(h, ctypes.c_void_p(hb + ENT0), ib, 0x2580 * 8, ctypes.byref(got))
            with open(os.path.join(a.raw, "s_%04d_%07.2f.bin" % (n, time.time() - t0)), "wb") as rf:
                rf.write(fb.raw + ib.raw + outb.raw)
    time.sleep(a.period)
k32.CloseHandle(h)
print(json.dumps({"samples_written": n}))
