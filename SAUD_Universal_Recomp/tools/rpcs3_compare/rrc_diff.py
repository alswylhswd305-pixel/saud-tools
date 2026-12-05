"""rrc_diff.py -- diff one frame's draw list: RPCS3 (rrc_decode.py output) vs ours (RSX_CAP manifest.txt).

Key of a draw = (rt, fp, t0, t1, t2, t3): colour target offset, fragment program register, first four texture
offsets.  These are guest addresses chosen by the game, so the same object has the same key in both.
Ours lists one op per draw range; RPCS3 lists one line per BEGIN/END with its ranges, so consecutive ops with the same
key are merged before the order is aligned (difflib).

  python rrc_diff.py RPCS3_MANIFEST OUR_MANIFEST [--show 40]
"""
import argparse, collections, difflib, re

KV = re.compile(r"(\w+)=(\S+)")


NOFP = False      # --nofp: leave the fragment program out of the key (programs living in a ring buffer move)


def mk(rt, fp, t):
    return (rt, 0 if NOFP else fp, *t)


def parse_rpcs3(path):
    out = []
    for ln in open(path):
        if re.match(r"be[0-9]+ ", ln):
            d = dict(KV.findall(ln))
            key = mk(int(d["rt"], 16), int(d["fp"], 16), [int(d[f"t{i}"], 16) for i in range(4)])
            if not int(d["ranges"]):
                continue
            if out and out[-1]["key"] == key:      # merged like ours (ours has no BEGIN/END marks per op)
                out[-1]["ranges"] += int(d["ranges"]); out[-1]["n"] += int(d["n"]); out[-1]["be"] += 1
            else:
                out.append({"key": key, "ranges": int(d["ranges"]), "n": int(d["n"]), "kind": d["kind"], "be": 1,
                            "line": ln.strip()})
    return out


def parse_ours(path):
    out = []
    for ln in open(path):
        if re.match(r"op\d+ DRAW", ln):
            d = dict(KV.findall(ln))
            key = mk(int(d["rt"], 16), int(d["fp"], 16), [int(d.get(f"t{i}", "0"), 16) for i in range(4)])
            if out and out[-1]["key"] == key:
                out[-1]["ranges"] += 1; out[-1]["n"] += int(d["n"])
            else:
                out.append({"key": key, "ranges": 1, "n": int(d["n"]), "line": ln.strip()})
    return out


def fk(k):
    return f"rt={k[0]:08X} fp={k[1]:08X} t0={k[2]:08X} t1={k[3]:08X} t2={k[4]:08X} t3={k[5]:08X}"


def clauses(a):
    """--clauses: one entry per guest BEGIN/END on both sides (ours grouped by the be= field of patch_capdiag2).
    Key = (rt, t0, t1): colour target and the object's own textures (t2/t3 can be stale state from the draw before)."""
    R = []
    for ln in open(a.rpcs3):
        if re.match(r"be[0-9]+ ", ln):
            d = dict(KV.findall(ln))
            if int(d["ranges"]):
                R.append({"key": (int(d["rt"], 16), int(d["t0"], 16), int(d["t1"], 16)), "ranges": int(d["ranges"]),
                          "line": ln.strip()})
    O = []
    for ln in open(a.ours):
        if re.match(r"op\d+ DRAW", ln):
            d = dict(KV.findall(ln))
            if "be" not in d:
                raise SystemExit("our manifest has no be= field (needs the patch_capdiag2 side exe)")
            if O and O[-1]["be"] == d["be"]:
                O[-1]["ranges"] += 1
            else:
                O.append({"key": (int(d["rt"], 16), int(d["t0"], 16), int(d["t1"], 16)), "ranges": 1, "be": d["be"],
                          "line": ln.strip()})
    sm = difflib.SequenceMatcher(None, [r["key"] for r in R], [o["key"] for o in O], autojunk=False)
    miss = []; extra = []; rng = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            rng += [(R[i1 + q], O[j1 + q]) for q in range(i2 - i1) if R[i1 + q]["ranges"] != O[j1 + q]["ranges"]]
        if tag in ("delete", "replace"):
            miss += [(i, R[i]) for i in range(i1, i2)]
        if tag in ("insert", "replace"):
            extra += [(j, O[j]) for j in range(j1, j2)]
    print(f"clauses: RPCS3 {len(R)}, ours {len(O)}, aligned {sum(t[2] for t in sm.get_matching_blocks())} "
          f"(ratio {sm.ratio():.3f}); only RPCS3 {len(miss)}, only ours {len(extra)}, aligned with other range count {len(rng)}")
    tex = collections.Counter(r["key"][1] for _, r in miss)
    print("  only-RPCS3 clauses by t0: " + ", ".join(f"{t:08X}x{n}" for t, n in tex.most_common(20)))
    print("\n-- only in RPCS3 --")
    for i, r in miss[:a.show]:
        print(f"  [{i:3d}] " + r["line"][:230])
    print("\n-- only in ours --")
    for j, o in extra[:a.show]:
        print(f"  [{j:3d}] " + o["line"][:200])
    print("\n-- aligned, range count differs (RPCS3 vs ours) --")
    for r, o in rng[:a.show]:
        print(f"  {r['ranges']} vs {o['ranges']}  " + r["line"][:200])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("rpcs3"); ap.add_argument("ours"); ap.add_argument("--show", type=int, default=40)
    ap.add_argument("--nofp", action="store_true"); ap.add_argument("--clauses", action="store_true")
    a = ap.parse_args()
    if a.clauses:
        return clauses(a)
    global NOFP
    NOFP = a.nofp
    R = [r for r in parse_rpcs3(a.rpcs3) if r["ranges"]]; O = parse_ours(a.ours)
    print(f"RPCS3: {sum(r['be'] for r in R)} BEGIN/END with ranges, {len(R)} merged draws, {sum(r['ranges'] for r in R)} ranges, {sum(r['n'] for r in R)} n")
    print(f"ours : {len(O)} merged draws, {sum(o['ranges'] for o in O)} ops, {sum(o['n'] for o in O)} n")
    for name, L in (("RPCS3", R), ("ours", O)):
        c = collections.Counter(x["key"][0] for x in L)
        print(f"  per rt {name}: " + ", ".join(f"{rt:08X}:{n}" for rt, n in c.most_common(6)))
    # per key totals
    cr = collections.defaultdict(lambda: [0, 0]); co = collections.defaultdict(lambda: [0, 0])
    for r in R:
        cr[r["key"]][0] += 1; cr[r["key"]][1] += r["n"]
    for o in O:
        co[o["key"]][0] += 1; co[o["key"]][1] += o["n"]
    only_r = sorted((k for k in cr if k not in co), key=lambda k: -cr[k][1])
    only_o = sorted((k for k in co if k not in cr), key=lambda k: -co[k][1])
    fewer = sorted((k for k in cr if k in co and co[k][0] < cr[k][0]), key=lambda k: -(cr[k][1] - co[k][1]))
    print(f"\nkeys: RPCS3 {len(cr)}, ours {len(co)}, both {len(set(cr) & set(co))}, only RPCS3 {len(only_r)} "
          f"({sum(cr[k][0] for k in only_r)} draws, n={sum(cr[k][1] for k in only_r)}), only ours {len(only_o)} "
          f"({sum(co[k][0] for k in only_o)} draws, n={sum(co[k][1] for k in only_o)})")
    print(f"\n-- only in RPCS3 (draws, n) --")
    for k in only_r[:a.show]:
        print(f"  {cr[k][0]:3d} {cr[k][1]:7d}  {fk(k)}")
    print(f"\n-- only in ours (draws, n) --")
    for k in only_o[:a.show]:
        print(f"  {co[k][0]:3d} {co[k][1]:7d}  {fk(k)}")
    print(f"\n-- in both, fewer draws in ours (RPCS3 draws/n vs ours draws/n) --")
    for k in fewer[:a.show]:
        print(f"  {cr[k][0]:3d}/{cr[k][1]:7d} vs {co[k][0]:3d}/{co[k][1]:7d}  {fk(k)}")
    # order alignment
    sm = difflib.SequenceMatcher(None, [r["key"] for r in R], [o["key"] for o in O], autojunk=False)
    print(f"\n-- order alignment (ratio {sm.ratio():.3f}); RPCS3 runs with no match in ours --")
    shown = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("delete", "replace") and shown < a.show:
            print(f"  RPCS3 be[{i1}:{i2}] ({i2 - i1}) <-> ours [{j1}:{j2}] ({j2 - j1}) {tag}")
            for r in R[i1:min(i2, i1 + 4)]:
                print("     R " + r["line"][:170])
            for o in O[j1:min(j2, j1 + 2)]:
                print("     O " + o["line"][:170])
            shown += 1


if __name__ == "__main__":
    main()
