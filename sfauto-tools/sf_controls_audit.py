"""sf_controls_audit.py -- [2026-11-30] in-battle functional audit of the Modern controller layout through the [sf-vpad]
virtual controller (host level: the same path a physical pad takes, before the button map). Run while
sf_controls_lab.py --battle holds a dev build open with SF_VPAD_FILE set.
  python sf_controls_audit.py OUTDIR
Each function: the PHYSICAL Modern button is pressed and the game's response is measured from guest memory (position,
height) and screenshots (HUD / screen difference). Report: OUTDIR/audit.json + audit.md
"""
import json, math, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_devwalk as DW, sf_vpad as V
import numpy as np
from PIL import Image

def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); g = DW.Game(); R = []
    def shot(n):
        p = os.path.join(out, n + ".png")
        subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "sf_devwalk.py"), "shot", p], capture_output=True, timeout=60)
        return np.asarray(Image.open(p).convert("RGB").resize((640, 360)), dtype=np.float32)
    def region_diff(a, b, box=None):
        if box: x0, y0, x1, y1 = box; a, b = a[y0:y1, x0:x1], b[y0:y1, x0:x1]
        return round(float(np.abs(a - b).mean()), 2)
    def measure(tag, step, hold_s=1.3, box=None, settle=0.0):
        p0 = g.pos(); a = shot(tag + "_a"); ymax = p0[1]
        V.do(step); t = time.time()
        while time.time() - t < hold_s: q = g.pos(); ymax = max(ymax, q[1]) if q else ymax; time.sleep(0.03)
        time.sleep(settle); p1 = g.pos(); b = shot(tag + "_b")
        r = dict(test=tag, step=step, move=round(math.hypot(p1[0] - p0[0], p1[2] - p0[2]), 1), rise=round(ymax - p0[1], 1),
                 screen=region_diff(a, b), box=region_diff(a, b, box) if box else None)
        print(json.dumps(r), flush=True); R.append(r); time.sleep(1.0); return r
    # control: nothing pressed
    measure("idle", "wait_none")  if False else None
    p0 = g.pos(); a = shot("idle_a"); time.sleep(1.3); b = shot("idle_b"); p1 = g.pos()
    R.append(dict(test="idle", move=round(math.hypot(p1[0] - p0[0], p1[2] - p0[2]), 1), screen=region_diff(a, b), box=region_diff(a, b, (40, 290, 220, 340))))
    print(json.dumps(R[-1]), flush=True)
    HUD = (40, 290, 220, 340)                       # weapon icons + gauges, bottom-left (640x360 scale)
    measure("X_attack", "X")
    measure("Y_strong", "Y")
    measure("A_jump", "A")
    measure("RT_dash", "RT*6")
    measure("RB_switch_weapon", "RB", box=HUD)
    measure("RB_switch_back", "RB", box=HUD)
    measure("LB_block_hold", "LB*60", hold_s=1.2)
    measure("LT_lock_on", "LT*6", settle=0.5)
    measure("LT_lock_off", "LT*6", settle=0.5)
    measure("RS_ally_order", "RS*6", settle=0.5)
    measure("B_fury", "B")
    measure("dash_attack_RT+LS+Y", "RT+L@0*4", hold_s=0.2); V.do("Y"); time.sleep(1.0); R[-1]["then"] = "Y"
    measure("special_dash_RT+Y", "RT+Y*6")
    measure("dpad_item_right", "RIGHT", box=HUD)
    measure("back_map", "BACK", settle=0.3)
    V.do("BACK"); time.sleep(0.8)
    json.dump(R, open(os.path.join(out, "audit.json"), "w"), indent=1)
    print("done", out)

if __name__ == "__main__":
    main()
