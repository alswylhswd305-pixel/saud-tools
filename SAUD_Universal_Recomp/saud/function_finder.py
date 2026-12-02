"""saud.function_finder -- SPU missed-entry finder (adapter over the validated sfauto/tools/sf_ghidra_spu.py).

  python -m saud find-spu [--images DIR] [--only ID_PREFIX] [--skip-ghidra] [--resume]

Runs the Ghidra + GhidraSPU cross-check (missing entry points vs the lifter) and, with --resume, also lists the
"resume after stop" candidates: the word after a `stop`/`bi $lr` that starts a non-zero run (the static rule that found
the 21 fixN35 entries). Every candidate still needs the per-instruction equivalence test before it is lifted (4 of 25
in fixN35 were data tables, not code).
"""
import argparse, json, os, struct, subprocess, sys

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _paths(profile):
    prof = json.load(open(os.path.join(WS, "profiles", profile, "profile.json"), encoding="utf-8"))
    root = prof["root"]
    return root, os.path.join(root, "sfauto", "tools", "sf_ghidra_spu.py"), prof.get("spu_elf_dir") or os.path.join(root, "port", "spu")


def resume_candidates(elf_bytes, lifted_entries):
    """resume entries: the `bi $lr` right after a `stop <signal>` that the lifter did not make an entry point"""
    b = elf_bytes
    phoff = struct.unpack_from(">I", b, 28)[0]; n = struct.unpack_from(">H", b, 44)[0]; out = []
    for k in range(n):
        t, off, va, pa, fs, ms, fl, al = struct.unpack_from(">IIIIIIII", b, phoff + 32 * k)
        if t != 1 or not (fl & 1) or not fs:
            continue
        words = [struct.unpack_from(">I", b, off + i)[0] for i in range(0, fs - fs % 4, 4)]
        for i in range(len(words) - 1):
            w = words[i]
            # the fixN35 rule: `stop <signal>` immediately followed by `bi $lr`; the PPU restarts the SPU at stop+4
            if (w >> 21) == 0 and w != 0 and words[i + 1] == 0x35000000:
                pc = va + 4 * (i + 1)
                if pc not in lifted_entries:
                    out.append(pc)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud find-spu")
    ap.add_argument("--profile", default="strikeforce"); ap.add_argument("--images"); ap.add_argument("--only", default="")
    ap.add_argument("--skip-ghidra", action="store_true"); ap.add_argument("--resume", action="store_true")
    a = ap.parse_args(argv)
    root, tool, images = _paths(a.profile); images = a.images or images
    if a.resume:
        tot = 0
        for d in sorted(os.listdir(images)):
            if a.only and not (d.startswith(a.only) or d.startswith("spu_" + a.only)): continue
            elf, lj = os.path.join(images, d, "image.elf"), os.path.join(images, d, "lift.json")
            if not os.path.isfile(elf): continue
            lifted = set()
            if os.path.isfile(lj):
                lifted = {int(f[0]) if not isinstance(f[0], str) else int(f[0], 16) for f in json.load(open(lj)).get("functions", [])}
            c = resume_candidates(open(elf, "rb").read(), lifted); tot += len(c)
            if c: print(f"{d[:16]} {len(c)} resume candidate(s): {' '.join(hex(x) for x in c[:8])}")
        print(f"resume candidates: {tot} (each needs the equivalence test before lifting)")
        return 0
    cmd = [sys.executable, "-I", "-B", tool, "--images", images] + (["--only", a.only] if a.only else []) + \
          (["--skip-ghidra"] if a.skip_ghidra else [])
    return subprocess.call(cmd, cwd=os.path.dirname(tool))


if __name__ == "__main__":
    sys.exit(main())
