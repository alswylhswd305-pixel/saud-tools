"""sf_units.py -- SAUD battle unit finder (memory layer, read-only; our test game; sandbox save).

  python sf_units.py probe [--bat PLAY_Strikeforce_NATIVE_N16.bat]
      Bandit Trap -> battle start -> snapshot A; walk north into the mob -> snapshot B; attack 12 s -> snapshot C;
      writes battle_bench/<ts>_units/{A,B,C}.snap + pos.json (player position at each snapshot). Game closed after.
  python sf_units.py analyze DIR
      unit table candidates: big-endian float triples (x, y~ground, z) within 4000 of the player in B, grouped by the
      most common address stride (= struct size); per struct, fields that DECREASE B->C for units near the player
      (HP candidates) and fields constant across units (type/team candidates).
"""
import argparse, collections, datetime, json, math, os, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_quests as Q
import sf_devmem as DM
CA = Q.CA; DW = Q.DW

def snap(rd, n):
    p = os.path.join(rd, n + ".snap"); DM.snap(DW.our_game(), p); return p

def probe(a):
    rd = os.path.join(Q.SF, "battle_bench", datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "_units"); os.makedirs(rd)
    say = CA.log_to(open(os.path.join(rd, "run_log.txt"), "a", encoding="utf-8")); bench = None; pos = {}
    try:
        bench, brd, g = Q.start_to_board(a.bat, rd, "units", say)
        at_start = lambda: (lambda q: q if q and abs(q[0] - 6500) < 50 and abs(q[2] - 6500) < 50 else None)(g.pos())
        Q.press("CROSS"); time.sleep(2.5); Q.press("CROSS"); time.sleep(2.0)
        for i in range(6):
            if at_start(): break
            Q.press("CROSS")
            if CA.wait_for(at_start, 2.5 if i < 3 else 20): break
        if not CA.wait_for(at_start, 60): say("battle did not start"); return
        time.sleep(3); pos["A"] = g.pos(); snap(rd, "A"); Q.shot(os.path.join(rd, "A.png"))
        DW.walk(g, 6500, 20000, 100, 25, log=say); pos["B"] = g.pos(); snap(rd, "B"); Q.shot(os.path.join(rd, "B.png"))
        t0 = time.time()
        while time.time() - t0 < 12:
            for _ in range(4): Q.press("SQUARE"); time.sleep(0.15)
            Q.press("TRIANGLE"); time.sleep(0.3)
        pos["C"] = g.pos(); snap(rd, "C"); Q.shot(os.path.join(rd, "C.png"))
        json.dump(pos, open(os.path.join(rd, "pos.json"), "w")); say(f"probe done {rd}")
    finally:
        if bench: Q.close(bench)

def regs_of(p): return [(ga, d) for ga, d in DM.load(p)[1] if ga < 0x40000000]

def triples(regs, c, r):
    out = []
    for ga, d in regs:
        for i in range(0, len(d) - 12, 4):
            x, y, z = struct.unpack_from(">fff", d, i)
            if abs(x - c[0]) < r and abs(z - c[2]) < r and abs(y - c[1]) < 400 and (x, z) != (0.0, 0.0): out.append((ga + i, x, y, z))
    return out

def u32(regs, ga):
    for b, d in regs:
        if b <= ga < b + len(d) - 4: return struct.unpack_from(">I", d, ga - b)[0]

def analyze(a):
    pos = json.load(open(os.path.join(a.dir, "pos.json"))); B = regs_of(os.path.join(a.dir, "B.snap")); C = regs_of(os.path.join(a.dir, "C.snap"))
    tb = triples(B, pos["B"], 4000); print(f"{len(tb)} triples near the player in B")
    # stride between consecutive triples in the same heap area
    addrs = sorted(t[0] for t in tb); st = collections.Counter(b - a_ for a_, b in zip(addrs, addrs[1:]) if 0x40 <= b - a_ <= 0x4000)
    print("most common strides:", [(hex(s), n) for s, n in st.most_common(8)])
    for s, n in st.most_common(3):
        # chains of addresses with this stride
        S = set(addrs); chains = []
        for x in addrs:
            if x - s in S: continue
            ch = [x]
            while ch[-1] + s in S: ch.append(ch[-1] + s)
            if len(ch) >= 5: chains.append(ch)
        for ch in chains[:3]:
            print(f"\nstride {hex(s)}: chain of {len(ch)} from 0x{ch[0]:08X}")
            # fields relative to the triple: words in [-0x200, +0x400) that decrease B->C for >= 3 units
            dec = collections.Counter()
            for x in ch:
                for off in range(-0x200, 0x400, 4):
                    vb, vc = u32(B, x + off), u32(C, x + off)
                    if vb is None or vc is None: continue
                    fb, fc = struct.unpack(">f", struct.pack(">I", vb))[0], struct.unpack(">f", struct.pack(">I", vc))[0]
                    if 0 < vc < vb < 100000 or (0 <= fc < fb <= 1e5 and fb >= 1 and math.isfinite(fb)): dec[off] += 1
            print("  decreasing fields (offset from x: units):", [(hex(o), k) for o, k in dec.most_common(10)])
            for x in ch[:8]:
                p = [round(v) for v in struct.unpack(">fff", struct.pack(">III", u32(B, x), u32(B, x + 4), u32(B, x + 8)))]
                print(f"   0x{x:08X} pos {p}")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["probe", "analyze"]); ap.add_argument("dir", nargs="?")
    ap.add_argument("--bat", default="PLAY_Strikeforce_NATIVE_N16.bat"); a = ap.parse_args()
    (probe if a.mode == "probe" else analyze)(a)

if __name__ == "__main__":
    main()
