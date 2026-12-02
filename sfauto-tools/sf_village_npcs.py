"""sf_village_npcs.py -- SAUD village explorer: walk to candidate NPC positions (found in a village memory snapshot as
static entity x,y,z float triples) and screenshot what CROSS opens there. Sandbox save; our test game only.

  python sf_village_npcs.py [--bat PLAY_Strikeforce_NATIVE_N16.bat] [--save-dir DIR] [--pt X,Z ...]
Output: battle_bench/<ts>_npcs/<k>_<x>_<z>_{near,talk1,talk2}.png; CIRCLE x3 backs out after each.
"""
import argparse, datetime, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_quests as Q
DW = Q.DW; CA = Q.CA
# entity triples clustered from battle_bench/20261129-142823_msel_probe/S0.snap (static area 0x905000-0x917000)
DEFAULT = [(11350, 14100), (9850, 13750), (9400, 14750), (9000, 15850), (10100, 16300), (10700, 12800), (8850, 14450), (9650, 13300)]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--bat", default="PLAY_Strikeforce_NATIVE_N16.bat"); ap.add_argument("--save-dir", default="")
    ap.add_argument("--pt", action="append", default=[]); a = ap.parse_args(); Q.SAVE_DIR = a.save_dir
    pts = [tuple(float(v) for v in p.split(",")) for p in a.pt] or DEFAULT
    rd = os.path.join(Q.SF, "battle_bench", datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "_npcs"); os.makedirs(rd)
    say = CA.log_to(open(os.path.join(rd, "run_log.txt"), "a", encoding="utf-8")); bench = None
    try:
        bench, brd, g = Q.start_to_board(a.bat, rd, "npcs", say)
        for k, (x, z) in enumerate(pts):
            tag = f"{k}_{int(x)}_{int(z)}"; lg = lambda s: say(f"[{tag}] {s}")
            ok = DW.walk(g, x, z, 120, 30, log=lg)       # stops when blocked by the NPC itself
            Q.shot(os.path.join(rd, tag + "_near.png"))
            Q.press("CROSS"); time.sleep(2.5); Q.shot(os.path.join(rd, tag + "_talk1.png"))
            Q.press("CROSS"); time.sleep(2.5); Q.shot(os.path.join(rd, tag + "_talk2.png"))
            for _ in range(4): Q.press("CIRCLE"); time.sleep(0.8)
            say(f"{tag}: walk {'ok' if ok else 'stopped'} at {g.pos()}")
    finally:
        if bench: Q.close(bench)

if __name__ == "__main__":
    main()
