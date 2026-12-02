"""saud.inputdesign -- SAUD Input Designer: layouts from MEASURED play, not guesses (reusable for any converted game).

  python -m saud input usage   [--recordings DIR]    real play (saud_recorder inputs.jsonl) -> per-button rate, hold time,
                                                     simultaneous pairs, fast sequences, stick/camera use + heatmap PNGs
  python -m saud input score   [--ini FILE]          ergonomic cost of a keyboard/mouse layout against that usage
                                                     + conflicts (duplicate keys, co-pressed buttons on one finger)
  python -m saud input recommend                     search the key assignment with the lowest cost under the same
                                                     constraints -> profiles/<game>/input_recommended.ini
Data: profiles/<game>/actions.json (button -> game action, with 'verified' and its source). The cost model is generic:
key effort (home position = WASD + thumb on Space, mouse buttons), finger per key, and penalties for pairs that are held
together on the same finger or need the left hand to leave the movement keys. Results are evidence for a layout, which
must still be confirmed in real gameplay (sf_kbm_test / play).
"""
import argparse, collections, glob, itertools, json, os, sys, time

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XBTN = {0x1000: "cross", 0x2000: "circle", 0x4000: "square", 0x8000: "triangle", 0x100: "l1", 0x200: "r1",
        0x10: "start", 0x20: "select", 0x40: "l3", 0x80: "r3", 0x1: "up", 0x2: "down", 0x4: "left", 0x8: "right"}
# key -> (effort 1 = best, finger) for a left hand on WASD (thumb on Space) and the mouse in the right hand
KEYS = {
    "Space": (1.0, "lthumb"), "LMB": (1.0, "rindex"), "RMB": (1.1, "rmiddle"), "Shift": (1.3, "lpinky"),
    "E": (1.25, "lmiddle"), "Q": (1.35, "lring"), "F": (1.35, "lindex"), "R": (1.45, "lindex"), "C": (1.6, "lmiddle"),
    "Ctrl": (1.6, "lpinky"), "MMB": (1.6, "rindex"), "Mouse4": (1.4, "rthumb"), "Mouse5": (1.6, "rthumb"),
    "X": (1.7, "lring"), "Z": (1.9, "lpinky"), "V": (1.7, "lindex"), "T": (1.8, "lindex"), "G": (1.8, "lindex"),
    "Tab": (1.9, "lpinky"), "1": (2.0, "lpinky"), "2": (2.0, "lring"), "3": (2.0, "lmiddle"), "4": (2.1, "lindex"),
    "Enter": (2.5, "rpinky"), "Backspace": (2.8, "rpinky"), "Esc": (2.6, "lpinky"),
}
MOVE_FINGERS = {"lring", "lmiddle", "lindex"}   # A / W+S / D: busy while moving
NAV = {"up", "down", "left", "right", "start", "select"}


def recordings(root):
    return sorted(glob.glob(os.path.join(root, "sfauto", "recordings", "2*", "inputs.jsonl")))


def usage(paths, near_ms=250):
    pressed, hold, holds, pairs, seq = collections.Counter(), collections.Counter(), collections.defaultdict(list), collections.Counter(), collections.Counter()
    t_total = 0.0; stick_l = stick_r = 0.0; trig = collections.Counter()
    for p in paths:
        rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip().startswith("{")]
        rows = [r for r in rows if r.get("pad", 0) == 0]
        if len(rows) < 2: continue
        t_total += rows[-1]["t_ms"] - rows[0]["t_ms"]
        down = {}; last_press = None
        for a, b in zip(rows, rows[1:]):
            dt = b["t_ms"] - a["t_ms"]
            if abs(a["lx"]) > 8000 or abs(a["ly"]) > 8000: stick_l += dt
            if abs(a["rx"]) > 8000 or abs(a["ry"]) > 8000: stick_r += dt
        prev = 0; prev_lt = prev_rt = 0
        for r in rows:
            cur = {n for bit, n in XBTN.items() if r["buttons"] & bit}
            if r.get("lt", 0) > 30: cur.add("l2")
            if r.get("rt", 0) > 30: cur.add("r2")
            for n in cur - set(down):
                down[n] = r["t_ms"]; pressed[n] += 1
                if last_press and r["t_ms"] - last_press[1] <= near_ms and last_press[0] != n: seq[(last_press[0], n)] += 1
                last_press = (n, r["t_ms"])
                for o in down:
                    if o != n: pairs[tuple(sorted((n, o)))] += 1
            for n in set(down) - cur:
                d = r["t_ms"] - down.pop(n); hold[n] += d; holds[n].append(d)
    mins = t_total / 60000.0 if t_total else 1
    btn = {n: dict(presses=c, per_min=round(c / mins, 1), hold_s=round(hold[n] / 1000, 1),
                   median_hold_ms=round(sorted(holds[n])[len(holds[n]) // 2]) if holds[n] else 0) for n, c in pressed.most_common()}
    return dict(sessions=len(paths), minutes=round(mins, 1), buttons=btn,
                together=[dict(pair=list(k), count=v) for k, v in pairs.most_common(15)],
                sequences=[dict(first=k[0], then=k[1], count=v) for k, v in seq.most_common(15)],
                left_stick_pct=round(100 * stick_l / t_total, 1) if t_total else 0, right_stick_pct=round(100 * stick_r / t_total, 1) if t_total else 0)


def heatmaps(U, out):
    from PIL import Image, ImageDraw
    b = U["buttons"]; names = [n for n in b if n not in NAV] + [n for n in b if n in NAV]
    W, H = 900, 40 + 26 * len(names); im = Image.new("RGB", (W, H), (22, 31, 41)); d = ImageDraw.Draw(im)
    mx = max((v["per_min"] for v in b.values()), default=1) or 1
    d.text((10, 10), f"Presses per minute (real play: {U['sessions']} sessions, {U['minutes']} min)", fill=(242, 230, 201))
    for i, n in enumerate(names):
        y = 40 + i * 26; v = b[n]["per_min"]; w = int(600 * v / mx)
        d.rectangle((120, y, 120 + w, y + 18), fill=(201, 170, 104)); d.text((10, y + 3), n, fill=(242, 230, 201))
        d.text((130 + w, y + 3), f"{v}/min  hold {b[n]['median_hold_ms']} ms", fill=(242, 230, 201))
    im.save(os.path.join(out, "input_usage.png"))
    act = [n for n in names if n not in NAV][:10]; S = 46; im2 = Image.new("RGB", (120 + S * len(act), 120 + S * len(act)), (22, 31, 41)); d2 = ImageDraw.Draw(im2)
    pc = {tuple(p["pair"]): p["count"] for p in U["together"]}; m2 = max(pc.values(), default=1) or 1
    for i, a in enumerate(act):
        d2.text((120 + i * S + 4, 100), a[:6], fill=(242, 230, 201)); d2.text((10, 120 + i * S + 14), a, fill=(242, 230, 201))
        for j, c in enumerate(act):
            v = pc.get(tuple(sorted((a, c))), 0) if a != c else 0; k = v / m2
            d2.rectangle((120 + j * S, 120 + i * S, 120 + j * S + S - 2, 120 + i * S + S - 2), fill=(int(30 + 200 * k), int(40 + 120 * k), 50))
            if v: d2.text((120 + j * S + 6, 120 + i * S + 14), str(v), fill=(255, 255, 255))
    d2.text((10, 10), "Buttons held together (count)", fill=(242, 230, 201)); im2.save(os.path.join(out, "input_together.png"))


def read_ini(path):
    m = {}
    for line in open(path, encoding="utf-8"):
        line = line.split(";")[0].strip()
        if "=" in line:
            k, v = (x.strip() for x in line.split("=", 1)); m[k] = [x.strip() for x in v.split(",") if x.strip()]
    return m


def score(U, binding, priority=None):
    """lower = better. cost = sum(rate x effort of its first key) + same-finger penalties for co-pressed pairs +
    penalty when a frequent action needs a movement finger (left hand leaves WASD)"""
    b = U["buttons"]; cost = 0.0; issues = []
    used = collections.defaultdict(list)
    for act, keys in binding.items():
        for k in keys: used[k].append(act)
    for k, acts in used.items():
        if len(acts) > 1: issues.append(f"key {k} bound to {', '.join(acts)} (conflict)")
    for act, v in b.items():
        if act in NAV or act not in binding or not binding[act]: continue
        k = binding[act][0]; eff, finger = KEYS.get(k, (3.0, "?"))
        w = v["per_min"] * (priority or {}).get(act, 1.0); cost += w * eff
        if finger in MOVE_FINGERS: cost += w * 0.4
    for p in U["together"]:
        a, c = p["pair"]
        if a in binding and c in binding and binding[a] and binding[c]:
            fa, fc = KEYS.get(binding[a][0], (0, a))[1], KEYS.get(binding[c][0], (0, c))[1]
            if fa == fc:
                cost += p["count"] * 0.5; issues.append(f"{a}+{c} held together {p['count']}x on one finger ({fa})")
    return round(cost, 1), issues


def recommend(U, fixed=None):
    """greedy by rate, then pairwise improvement: each action gets the cheapest free key not sharing a finger with a
    frequent co-pressed partner"""
    acts = [a for a in U["buttons"] if a not in NAV]
    keys = sorted(KEYS, key=lambda k: KEYS[k][0]); B = dict(fixed or {})
    pc = collections.Counter({tuple(p["pair"]): p["count"] for p in U["together"]})
    for a in acts:
        if a in B: continue
        taken = {v[0] for v in B.values() if v}
        best = None
        for k in keys:
            if k in taken or k in ("Esc", "Enter"): continue
            clash = any(pc.get(tuple(sorted((a, o))), 0) >= 3 and KEYS.get(B[o][0], (0, None))[1] == KEYS[k][1] for o in B if B[o])
            if not clash: best = k; break
        if best: B[a] = [best]
    for _ in range(3):   # swap pass
        improved = False
        for a, c in itertools.combinations([x for x in B if x in acts], 2):
            s0, _ = score(U, B); B[a], B[c] = B[c], B[a]; s1, _ = score(U, B)
            if s1 < s0: improved = True
            else: B[a], B[c] = B[c], B[a]
        if not improved: break
    return B


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud input"); ap.add_argument("sub", choices=["usage", "score", "recommend"])
    ap.add_argument("--profile", default="strikeforce"); ap.add_argument("--ini"); ap.add_argument("--recordings")
    a = ap.parse_args(argv)
    prof = json.load(open(os.path.join(WS, "profiles", a.profile, "profile.json"), encoding="utf-8")); root = prof["root"]
    out = os.path.join(WS, "knowledge", a.profile); os.makedirs(out, exist_ok=True)
    paths = sorted(glob.glob(os.path.join(a.recordings, "*", "inputs.jsonl"))) if a.recordings else recordings(root)
    U = usage(paths); json.dump(U, open(os.path.join(out, "input_usage.json"), "w"), indent=1)
    if a.sub == "usage":
        heatmaps(U, out)
        print(f"[input] {U['sessions']} sessions, {U['minutes']} min of real play; left stick {U['left_stick_pct']}% / camera stick {U['right_stick_pct']}% of the time")
        for n, v in U["buttons"].items(): print(f"  {n:9} {v['per_min']:6}/min  presses {v['presses']:5}  median hold {v['median_hold_ms']} ms")
        print("  held together:", ", ".join(f"{p['pair'][0]}+{p['pair'][1]} {p['count']}" for p in U["together"][:8]))
        print("  fast sequences:", ", ".join(f"{s['first']}>{s['then']} {s['count']}" for s in U["sequences"][:8]))
        print(f"  heatmaps -> {out}\\input_usage.png, input_together.png"); return 0
    ini = a.ini or os.path.join(WS, "profiles", a.profile, "saud_input.ini")
    if a.sub == "score":
        c, issues = score(U, read_ini(ini)); print(f"[input] {os.path.basename(ini)}: cost {c}")
        for i in issues: print("  !", i)
        return 0
    if a.sub == "recommend":
        cur = read_ini(ini); fixed = {k: v for k, v in cur.items() if k.startswith("move_") or k in NAV}
        B = recommend(U, fixed); c0, _ = score(U, cur); c1, iss = score(U, B)
        rp = os.path.join(WS, "profiles", a.profile, "input_recommended.ini")
        with open(rp, "w", encoding="utf-8") as f:
            f.write(f"; recommended by saud input recommend from {U['sessions']} recorded sessions ({U['minutes']} min); cost {c1} vs current {c0}\n")
            for k, v in B.items(): f.write(f"{k} = {', '.join(v)}\n")
        print(f"[input] current cost {c0} -> recommended {c1} ({rp})")
        for k in sorted(B, key=lambda x: -U['buttons'].get(x, {}).get('per_min', 0)):
            if k in U["buttons"]: print(f"  {k:9} {U['buttons'][k]['per_min']:6}/min  current {','.join(cur.get(k, ['-'])):10} -> {','.join(B[k])}")
        for i in iss: print("  !", i)
        return 0


if __name__ == "__main__":
    sys.exit(main())
