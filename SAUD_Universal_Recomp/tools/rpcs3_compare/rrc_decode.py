"""rrc_decode.py -- turn an RPCS3 RSX capture (*.rrc / *.rrc.gz, "Create RSX Capture" / game-window Alt+C) into a draw
list in the same terms as our RSX_CAP manifest (rt, fp, t0..t3, n), so the two can be diffed.

Clean-room: the container layout was worked out from the bytes of our own captures, not from RPCS3 source.
What was observed (file version 6): "RRC\\0", u32 version, ...memory blocks..., then the frame's command list as
25+ byte records:  u32 header, u32 value, u8 n, n x u64 (memory-block keys), u64, u64.
  header != 0  -> FIFO method header (bits 2..17 method, bits 18..28 count, 0x40000000 non-increment); value = arg 0
  header == 0  -> next argument of the previous header (method + 4*i, or the same method if non-increment)
The method numbers are the public NV40/NV4097 (RSX 3D class) register offsets.

  python rrc_decode.py CAPTURE.rrc.gz [--out manifest_rpcs3.txt]
"""
import argparse, gzip, struct, sys

M_BEGIN_END, M_DRAW_ARRAYS, M_DRAW_INDEX, M_INLINE_ARRAY = 0x1808, 0x1814, 0x1824, 0x1818
M_INDEX_ADDR, M_INDEX_DMA, M_SHADER_PROGRAM, M_TP_START = 0x181C, 0x1820, 0x08E4, 0x1EA0
M_COLOR_A, M_ZETA, M_COLOR_B, M_COLOR_TARGET, M_SURF_FORMAT = 0x0210, 0x0214, 0x0218, 0x0220, 0x0208
M_CLEAR, M_BLEND_EN, M_COLOR_MASK, M_VTX_BASE_OFF, M_VTX_BASE_IDX = 0x1D94, 0x0310, 0x0324, 0x1738, 0x173C
M_ARRAY_ELEM16, M_ARRAY_ELEM32 = 0x180C, 0x1810


def find_commands(d):
    """Longest chain of well-formed command records -> (start, end, count)."""
    N = len(d)

    def ok(h):
        return h == 0 or ((h & 0xA0030003) == 0 and ((h >> 18) & 0x7FF) >= 1)

    def walk(o):
        n = 0; left = 0                 # header with count c is followed by exactly c-1 argument records (header 0)
        while o + 25 <= N:
            h = struct.unpack_from("<I", d, o)[0]
            if not ok(h) or (h == 0) != (left > 0):
                break
            left = ((h >> 18) & 0x7FF) - 1 if h else left - 1
            c = d[o + 8]
            if c >= 128:
                break
            o2 = o + 9 + 8 * c + 16
            if o2 > N:
                break
            o = o2; n += 1
        return n, o

    best = (0, 0, 0)
    o = max(0, N - 48 * 1024 * 1024)      # the command list sits at the end, before the register block (observed)
    while o < N - 25:
        # a chain starts with a real method header (count 1..2047, method aligned)
        if d[o + 3] < 0x20 and (d[o] & 3) == 0 and (d[o + 2] & 0xFC):
            n, e = walk(o)
            if n > best[2]:
                best = (o, e, n)
                o = e; continue
        o += 1
    return best


def decode(d, start, end):
    """-> list of (method, value) register writes in FIFO order."""
    out = []; o = start; meth = 0; inc = 4; i = 0
    while o < end:
        h, v = struct.unpack_from("<II", d, o); c = d[o + 8]; o += 9 + 8 * c + 16
        if h:
            meth = h & 0xFFFC; inc = 0 if h & 0x40000000 else 4; i = 0
        else:
            i += 1
        out.append((meth + inc * i, v))
    return out


def reg_block(d, end):
    """Register file stored after the command list (observed: +0x2200, 16384 x u32, reg[0] = 0x31337000)."""
    o = end + 0x2200
    if o + 0x10000 <= len(d) and struct.unpack_from("<I", d, o)[0] == 0x31337000:
        return {4 * i: v for i, v in enumerate(struct.unpack_from("<16384I", d, o)) if v}
    return None


def draws(writes, seed=None):
    reg = dict(seed or {}); ops = []; be = 0; cur = None; nclear = 0
    for m, v in writes:
        if m == M_BEGIN_END:
            if v:
                be += 1; cur = {"prim": v, "ranges": [], "rt": reg.get(M_COLOR_A, 0), "rtb": reg.get(M_COLOR_B, 0),
                                "tgt": reg.get(M_COLOR_TARGET, 0), "fp": reg.get(M_SHADER_PROGRAM, 0),
                                "tp": reg.get(M_TP_START, 0), "z": reg.get(M_ZETA, 0), "blend": reg.get(M_BLEND_EN, 0),
                                "cmask": reg.get(M_COLOR_MASK, 0),
                                "tex": [reg.get(0x1A00 + 0x20 * t, 0) for t in range(16)],
                                "va": [reg.get(0x1680 + 4 * a, 0) for a in range(16)],
                                "vf": [reg.get(0x1740 + 4 * a, 0) for a in range(16)],
                                "ix": reg.get(M_INDEX_ADDR, 0), "ixdma": reg.get(M_INDEX_DMA, 0),
                                "vbase": (reg.get(M_VTX_BASE_OFF, 0), reg.get(M_VTX_BASE_IDX, 0)), "inline": 0}
            else:
                if cur is not None:
                    ops.append(cur)
                cur = None
        elif m in (M_DRAW_ARRAYS, M_DRAW_INDEX) and cur is not None:
            cur["ranges"].append(("I" if m == M_DRAW_INDEX else "A", v & 0xFFFFFF, (v >> 24) + 1))
        elif m in (M_INLINE_ARRAY, M_ARRAY_ELEM16, M_ARRAY_ELEM32) and cur is not None:
            cur["inline"] += 1
        elif m == M_CLEAR:
            nclear += 1
        reg[m] = v
    return ops, be, nclear


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("capture"); ap.add_argument("--out")
    a = ap.parse_args()
    raw = open(a.capture, "rb").read()
    d = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    if d[:4] != b"RRC\0":
        sys.exit("not an RRC file")
    ver = struct.unpack_from("<I", d, 4)[0]
    s, e, n = find_commands(d)
    w = decode(d, s, e); seed = reg_block(d, e); ops, be, nclear = draws(w, seed)
    lines = [f"rrc_version={ver} bytes={len(d)} commands={n} at=0x{s:X}..0x{e:X} writes={len(w)}",
             f"begin_end_clauses={be} draws(BEGIN/END with ranges)={sum(1 for o in ops if o['ranges'] or o['inline'])} "
             f"ranges={sum(len(o['ranges']) for o in ops)} clears={nclear} reg_block={'yes' if seed else 'no'}"]
    for k, o in enumerate(ops):
        n_tot = sum(c for _, _, c in o["ranges"])
        kinds = "".join(sorted(set(r[0] for r in o["ranges"]))) or ("inline" if o["inline"] else "-")
        lines.append(f"be{k:04d} rt=0x{o['rt']:08X} fp=0x{o['fp']:08X} tp={o['tp']} prim={o['prim']} kind={kinds} "
                     f"ranges={len(o['ranges'])} n={n_tot} blend={o['blend']} cmask=0x{o['cmask']:X} z=0x{o['z']:X} "
                     + " ".join(f"t{t}=0x{o['tex'][t]:08X}" for t in range(4))
                     + f" ix=0x{o['ix']:08X}/{o['ixdma']} va0=0x{o['va'][0]:08X} va1=0x{o['va'][1]:08X} va2=0x{o['va'][2]:08X}"
                     + f" vbase=0x{o['vbase'][0]:X}/{o['vbase'][1]}")
    txt = "\n".join(lines) + "\n"
    if a.out:
        open(a.out, "w").write(txt)
    print(txt if not a.out else "\n".join(lines[:2]))


if __name__ == "__main__":
    main()
