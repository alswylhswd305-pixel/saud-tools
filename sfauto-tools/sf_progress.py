"""sf_progress.py -- SAUD progression decoder + sandbox unlock (Strikeforce; game data read from the local cache only).

Game data (EBOOT file table index -> cache file sfauto/state_ringwatch/hdd1/cache/BLUS30471/NNNN):
  0011 QuestInfoData.bin  302 records x 28 B (record k = quest id k)
  0014 StorySetGi.bin / 0015 StorySetGo.bin / 0016 StorySetShoku.bin / 0017 StorySetCommon.bin / 0018 StorySetMulti.bin
       150 steps x 12 B: [0]=step [1]=set (0 Wei,1 Wu,2 Shu,4 common) [2]=chapter [3]=type (00 Gatekeeper story,
       01 Noticeboard request, 02 duel, 03/04 special, 07 arena/online) [4:6]=quest id (BE) [6]=next step (ff = none)
       [7]=AVAILABLE [8]=CLEARED [9:12]=0.  Step 255 = unused filler.
Save (APP.BIN, 3 slots of 0x18000): each slot holds its own copy of the five tables at slot+0x6460/0x6B68/0x7270/0x7978/
0x8080 with [7]/[8] updated by the game (verified: the operator's Shu save differs from StorySetShoku.bin exactly in
[7]/[8] of steps 0,3,4,5 = YT Menace, Bandit Trap, Officer Pursuit cleared; Lost Belongings available).

  python sf_progress.py report [--save APP.BIN] [--slot 0]   all 145 named quests: sets/chapters/types/steps + save state
  python sf_progress.py unlock --out NAME [--set shoku] [--avail all|chapter:N] [--clear-before]
      new sandbox save (sf_savegen-style copy into sfauto/save_gen/NAME) with AVAILABLE=1 on the chosen steps
"""
import argparse, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SF = os.path.abspath(os.path.join(HERE, ".."))
CACHE = os.path.join(SF, "state_ringwatch", "hdd1", "cache", "BLUS30471")
BASE = os.path.join(SF, "save_backups", "auto_20261129-023449", "savedata")
SETS = [("gi", "0014", 0x6460), ("go", "0015", 0x6B68), ("shoku", "0016", 0x7270), ("common", "0017", 0x7978), ("multi", "0018", 0x8080)]
TYPES = {0: "story(Gatekeeper)", 1: "request(Noticeboard)", 2: "duel", 3: "special", 4: "special", 7: "arena/online"}
SLOT = 0x18000

def names():
    sys.path.insert(0, HERE); import sf_explorer as E
    e = E.Elf(E.ELF); out = []
    for i in range(400):
        p = e.u32(0x8327E8 + 4 * i); s = e.cstr(p) if p else None
        if s is None: break
        out.append(s)
    return out

def steps(blob):
    for k in range(150):
        r = blob[12 * k:12 * k + 12]
        if r[0] == 255: continue
        yield k, dict(step=r[0], set=r[1], chapter=r[2], type=r[3], quest=int.from_bytes(r[4:6], "big"), next=r[6], avail=r[7], cleared=r[8])

def report(a):
    N = names(); qi = open(os.path.join(CACHE, "0011"), "rb").read(); nqi = len(qi) // 28
    sv = open(a.save, "rb").read() if a.save else None; base = a.slot * SLOT
    where = {}
    for lab, f, off in SETS:
        orig = open(os.path.join(CACHE, f), "rb").read(); cur = sv[base + off:base + off + 1800] if sv else orig
        for k, s in steps(cur): where.setdefault(s["quest"], []).append((lab, s))
    rows = ["| quest | name | QuestInfo record | campaign steps (set:chapter:type:step -> next) | save state |", "|---|---|---|---|---|"]
    playable = 0
    for q, n in enumerate(N):
        w = where.get(q, []); playable += bool(w)
        st = "; ".join(f"{lab}:ch{s['chapter']}:{TYPES.get(s['type'], s['type'])}:#{s['step']}->{s['next'] if s['next'] != 255 else '-'}" for lab, s in w)
        sv_st = ", ".join(f"{lab}{'+A' if s['avail'] else ''}{'+C' if s['cleared'] else ''}" for lab, s in w if s["avail"] or s["cleared"])
        rows.append(f"| {q} | {n} | {'yes' if q < nqi else 'NO'} | {st or 'not in any progression table'} | {sv_st} |")
    extra = sorted(q for q in where if q >= len(N))
    print(f"named quests {len(N)}, in a progression table {playable}, QuestInfo records {nqi}; unnamed quest ids referenced: {extra}")
    print("\n".join(rows))

def unlock(a):
    dst = os.path.join(SF, "save_gen", a.out, "savedata")
    if os.path.exists(dst): sys.exit(f"{dst} exists (nothing is overwritten)")
    shutil.copytree(a.base, dst); p = os.path.join(dst, "BLUS30471-SAVEDATA", "APP.BIN"); b = bytearray(open(p, "rb").read())
    base = a.slot * SLOT; n = 0; log = []
    for lab, f, off in SETS:
        if a.set != "all" and lab != a.set: continue
        for k, s in steps(bytes(b[base + off:base + off + 1800])):
            if a.avail.startswith("chapter:") and s["chapter"] > int(a.avail.split(":")[1]): continue
            o = base + off + 12 * k
            if not b[o + 7]: b[o + 7] = 1; n += 1; log.append(f"{lab}#{k} q{s['quest']} avail")
            if a.clear_before and a.avail.startswith("chapter:") and s["chapter"] < int(a.avail.split(":")[1]) and not b[o + 8]:
                b[o + 8] = 1; n += 1; log.append(f"{lab}#{k} q{s['quest']} cleared")
    open(p, "wb").write(b)
    open(os.path.join(SF, "save_gen", a.out, "PATCH.txt"), "w").write(" ".join(sys.argv[1:]) + "\n" + "\n".join(log) + "\n")
    print(f"{dst}: {n} flags set ({len(log)} entries)")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["report", "unlock"]); ap.add_argument("--save", default="")
    ap.add_argument("--slot", type=int, default=0); ap.add_argument("--out"); ap.add_argument("--base", default=BASE)
    ap.add_argument("--set", default="shoku"); ap.add_argument("--avail", default="all"); ap.add_argument("--clear-before", action="store_true")
    a = ap.parse_args(); (report if a.mode == "report" else unlock)(a)

if __name__ == "__main__":
    main()
