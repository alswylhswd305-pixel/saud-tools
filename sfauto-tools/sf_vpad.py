"""sf_vpad.py -- drive the [sf-vpad] host-level virtual controller (dev builds, SF_VPAD_FILE) like a physical Xbox pad:
the input enters where a real controller's buttons enter, so the Modern / custom map and the prompts are exercised.
  python sf_vpad.py OUTDIR step step ...
steps: A B X Y LB RB LT RT LS RS BACK START UP DOWN LEFT RIGHT (tap), NAME*polls (hold), A+RB (together),
       stick:<angle>:<polls> (left stick), rstick:<angle>:<polls>, wait:<s>, shot:<name>, pos:<tag> (prints position),
       measure:<tag>:<step>  (position + height before/after the step, screenshots a/b)
"""
import math, os, subprocess, sys, time, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_devwalk as DW
VP = os.path.join(DW.SF, "ringwatch_work", "vpad.txt")
BIT = dict(A=0x4000, B=0x2000, X=0x8000, Y=0x1000, LB=0x0400, RB=0x0800, LS=0x0002, RS=0x0004, BACK=0x0001, START=0x0008,
           UP=0x0010, RIGHT=0x0020, DOWN=0x0040, LEFT=0x0080)

def send(mask, lt, rt, lx, ly, rx, ry, polls):
    t = time.time()
    while os.path.exists(VP) and os.path.getsize(VP) > 0 and time.time() - t < 2: time.sleep(0.003)
    with open(VP, "w") as f: f.write(f"{mask:x} {lt} {rt} {lx} {ly} {rx} {ry} {polls}")

def stick(angle, mag=1.0):
    r = math.radians(angle); return int(round(128 + 127 * mag * math.sin(r))), int(round(128 - 127 * mag * math.cos(r)))

def do(step):
    polls = 4
    if "*" in step: step, p = step.split("*"); polls = int(p)
    if step.startswith("stick:") or step.startswith("rstick:"):
        _, ang, p = step.split(":"); x, y = stick(float(ang))
        if step.startswith("stick:"): send(0, 0, 0, x, y, 128, 128, int(p))
        else: send(0, 0, 0, 128, 128, x, y, int(p))
        time.sleep(int(p) / 60 + 0.1); return
    mask = lt = rt = 0; lx = ly = 128
    for b in step.split("+"):
        if b == "LT": lt = 255
        elif b == "RT": rt = 255
        elif b.startswith("L@"): lx, ly = stick(float(b[2:]))
        else: mask |= BIT[b]
    send(mask, lt, rt, lx, ly, 128, 128, polls); time.sleep(polls / 60 + 0.15)

def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); g = None; res = []
    shot = lambda n: subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "sf_devwalk.py"), "shot", os.path.join(out, n + ".png")], capture_output=True, timeout=60)
    for st in sys.argv[2:]:
        if st.startswith("wait:"): time.sleep(float(st[5:]))
        elif st.startswith("shot:"): shot(st[5:])
        elif st.startswith("pos:"):
            g = g or DW.Game(); print(st[4:], g.pos(), flush=True)
        elif st.startswith("measure:"):
            _, tag, s2 = st.split(":", 2); g = g or DW.Game()
            p0 = g.pos(); shot(tag + "_a"); ymax = p0[1]; do(s2); t = time.time()
            while time.time() - t < 1.3: q = g.pos(); ymax = max(ymax, q[1]) if q else ymax; time.sleep(0.03)
            p1 = g.pos(); shot(tag + "_b")
            r = dict(test=tag, step=s2, move=round(math.hypot(p1[0] - p0[0], p1[2] - p0[2]), 1), rise=round(ymax - p0[1], 1))
            print(json.dumps(r), flush=True); res.append(r); time.sleep(0.8)
        else: do(st)
    if res: open(os.path.join(out, "measures.jsonl"), "a").write("".join(json.dumps(r) + "\n" for r in res))

if __name__ == "__main__":
    main()
