"""sf_linkdata.py -- SAUD archive scanner for Koei LINKDATA.BIN / LINKDATA.IDX (read-only; original files untouched).

  python sf_linkdata.py scan [--usrdir DIR] [--out tools/out/LINKDATA_SCAN.csv]
IDX = 12-byte big-endian records (size, compressed_size, flags); entry k starts at the running sum of stored sizes
(compressed_size if non-zero, else size) rounded up to 0x800. Compressed entries are "LZP2" streams; the decompressed
file's magic is visible in the first literal run after the 16-byte LZP2 header, so most entries classify without a
decoder. Per entry: offset, sizes, compression, magic/class, and CODE flags (SPU/PPU ELF magic, PS3 SELF/SPRX).
Prints a class histogram and every entry that could contain executable code.
"""
import argparse, collections, csv, os, re, struct

DEF = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "vfs", "dev_bdvd", "PS3_GAME", "USRDIR"))
MAGIC = [(rb"G1TG", "texture (g1t)"), (rb"_M1G", "model (g1m)"), (rb"_A1G|G1A_", "animation (g1a)"), (rb"G1L_|_L1G", "audio bank (g1l)"),
         (rb"\x7fELF", "ELF"), (rb"SCE\x00", "SELF/SPRX"), (rb"KOVS|KTSS|KTSR", "audio (Koei KT*)"), (rb"G1EM|G1E_", "effect (g1e)"),
         (rb"G1CO|G1C_", "collision (g1co)"), (rb"G1S_|_S1G", "shader/strings (g1s)"), (rb"G1FX|G1F_", "fx (g1f)"), (rb"G1M_|_M1G", "model (g1m)"),
         (rb"GT1G", "texture (gt1g)"), (rb"DDS ", "texture (dds)"), (rb"RIFF", "audio (riff)"), (rb"\x89PNG", "png")]

def entries(usr):
    b = open(os.path.join(usr, "LINKDATA.IDX"), "rb").read(); w = struct.unpack(">%dI" % (len(b) // 4), b[:len(b) // 4 * 4])
    E = [w[i:i + 3] for i in range(0, len(w) - 2, 3)]; off = 0; out = []
    for k, (s, z, fl) in enumerate(E):
        out.append((k, off, s, z, fl)); off += ((z or s) + 0x7FF) // 0x800 * 0x800
    return out

def classify(h, comp):
    body = h[16:80] if comp else h[:64]
    for rx, name in MAGIC:
        m = re.search(rx, body[:24] if comp else body[:8])
        if m: return name
    if not comp and len(h) >= 4 and h[:4] == b"\x00\x00\x00\x00": return "zero-start (table/raw)"
    t = re.match(rb"[A-Za-z0-9_]{4}", body[:4] if not comp else body[1:5])
    return ("magic " + t.group().decode()) if t else "unknown/raw"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["scan"]); ap.add_argument("--usrdir", default=DEF)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "out", "LINKDATA_SCAN_20261129.csv")); a = ap.parse_args()
    E = entries(a.usrdir); size = os.path.getsize(os.path.join(a.usrdir, "LINKDATA.BIN")); f = open(os.path.join(a.usrdir, "LINKDATA.BIN"), "rb")
    hist = collections.Counter(); hb = collections.Counter(); code = []; beyond = 0; rows = []
    for k, off, s, z, fl in E:
        if s == 0 and z == 0: cls = "empty"; comp = False
        elif off >= size: cls = "beyond LINKDATA.BIN end"; comp = False; beyond += 1
        else:
            f.seek(off); h = f.read(96); comp = h[:4] == b"LZP2"; cls = classify(h, comp)
        hist[cls] += 1; hb[cls] += s
        if cls in ("ELF", "SELF/SPRX"): code.append((k, off, s, z, cls))
        rows.append((k, hex(off), s, z, fl, "LZP2" if comp else "raw", cls))
    with open(a.out, "w", newline="") as o:
        w = csv.writer(o); w.writerow(["index", "offset", "size", "stored_compressed", "flags", "compression", "class"]); w.writerows(rows)
    print(f"{len(E)} entries, LINKDATA.BIN {size} bytes, {beyond} entries start beyond its end; csv {a.out}")
    for c, n in hist.most_common(): print(f"  {n:5d}  {hb[c] / 2**20:9.1f} MB  {c}")
    print("entries with an executable signature:", code or "none")

if __name__ == "__main__":
    main()
