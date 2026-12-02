"""saud.prompts -- dynamic button-prompt replacement sets (game-independent core; the game profile says which texture is
which button).

  python -m saud prompts build [--profile P] [--sets xbox,ps5,kbm] [--out DIR]
      decode each original prompt texture (DDS from SF_TEXDUMP), paint out its PlayStation symbol, draw the target
      symbol on the game's own button body, encode back to the SAME format and size (BC3/DXT5 here), write
      DIR/<set>/<hash16>.dds for the backend's SF_TEXREPLACE (dynamic: SF_PROMPTS / automatic device switching).
      Every file is decoded again and compared with the intended image (round-trip error printed).
Profile (profiles/<game>/prompts.json): {"dump_dir": ..., "out_dir": ..., "icons": {"<hash16>": {"button": "cross",
  "kind": "round"|"tab"}}}. Buttons: cross circle square triangle l1 r1 l2 r2 start select.
Art: SAUD-original drawing on the game's own button body; labels use Pillow's bundled default font (Aileron, CC0).
No platform-owner artwork is copied.
"""
import argparse, json, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- BC3 (DXT5) codec (SAUD-original, numpy)
def _565(c):
    c = np.clip(np.round(c), 0, 255).astype(np.int32)
    return ((c[..., 0] >> 3) << 11) | ((c[..., 1] >> 2) << 5) | (c[..., 2] >> 3)

def _unpack565(v):
    r = ((v >> 11) & 31) * 255 // 31; g = ((v >> 5) & 63) * 255 // 63; b = (v & 31) * 255 // 31
    return np.stack([r, g, b], -1).astype(np.float64)

def bc3_decode(data, w, h):
    out = np.zeros((h, w, 4), np.uint8); o = 0
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            blk = data[o:o + 16]; o += 16
            a0, a1 = blk[0], blk[1]
            ai = int.from_bytes(blk[2:8], "little")
            al = [a0, a1] + ([((6 - i) * a0 + (i + 1) * a1) // 7 for i in range(6)] if a0 > a1 else
                             [((4 - i) * a0 + (i + 1) * a1) // 5 for i in range(4)] + [0, 255])
            c0, c1 = struct.unpack_from("<HH", blk, 8); ci = struct.unpack_from("<I", blk, 12)[0]
            p0, p1 = _unpack565(np.array(c0)), _unpack565(np.array(c1))
            pal = [p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3]
            for i in range(16):
                y, x = by + i // 4, bx + i % 4
                out[y, x, :3] = np.clip(pal[(ci >> (2 * i)) & 3], 0, 255); out[y, x, 3] = al[(ai >> (3 * i)) & 7]
    return out

def bc3_encode(img):
    """img: HxWx4 uint8 -> bytes. Colour: endpoints from the principal axis of the block; alpha: 8-level ramp."""
    h, w = img.shape[:2]; out = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            b = img[by:by + 4, bx:bx + 4].reshape(16, 4).astype(np.float64)
            a = b[:, 3]; a0, a1 = int(a.max()), int(a.min())
            if a0 == a1: ai = 0; a0, a1 = a0, max(0, a0 - 1) if a0 > 0 else 0
            ramp = [a0, a1] + [((6 - i) * a0 + (i + 1) * a1) // 7 for i in range(6)]
            ai = 0
            for i, v in enumerate(a): ai |= int(np.argmin([abs(v - r) for r in ramp])) << (3 * i)
            rgb = b[:, :3]; wgt = (a > 8)
            pts = rgb[wgt] if wgt.any() else rgb
            mean = pts.mean(0); d = pts - mean
            ax = np.linalg.svd(d, full_matrices=False)[2][0] if len(pts) > 1 and np.abs(d).sum() > 0 else np.array([1., 1., 1.])
            t = d @ ax; lo, hi = mean + ax * t.min(), mean + ax * t.max()
            c0, c1 = int(_565(hi)), int(_565(lo))
            if c0 < c1: c0, c1 = c1, c0
            if c0 == c1:
                ci = 0
            else:
                p0, p1 = _unpack565(np.array(c0)), _unpack565(np.array(c1))
                pal = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3])
                idx = np.argmin(((rgb[:, None, :] - pal[None]) ** 2).sum(-1), 1)
                ci = 0
                for i, k in enumerate(idx): ci |= int(k) << (2 * i)
            out += bytes([a0, a1]) + ai.to_bytes(6, "little") + struct.pack("<HHI", c0, c1, ci)
    return bytes(out)

def dds_read(path):
    b = open(path, "rb").read(); h, w = struct.unpack_from("<II", b, 12); fourcc = b[84:88]
    if fourcc != b"DXT5": raise ValueError(f"{path}: {fourcc} (only DXT5 handled)")
    return bc3_decode(b[128:], w, h), w, h

def dds_write(path, w, h, payload):
    hd = [0] * 32
    hd[0] = 0x20534444; hd[1] = 124; hd[2] = 0x1007 | 0x80000; hd[3] = h; hd[4] = w; hd[5] = len(payload); hd[7] = 1
    hd[19] = 32; hd[20] = 4; hd[21] = 0x35545844; hd[27] = 0x1000
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(struct.pack("<32I", *hd) + payload)

# ---------------------------------------------------------------- art
XBOX = {"cross": ("A", (96, 186, 70)), "circle": ("B", (215, 60, 50)), "square": ("X", (60, 120, 215)), "triangle": ("Y", (235, 190, 40)),
        "l1": ("LB", None), "r1": ("RB", None), "l2": ("LT", None), "r2": ("RT", None), "start": ("≡", None), "select": ("⧉", None)}
KBM = {"cross": "Spc", "circle": "E", "square": "LMB", "triangle": "RMB", "l1": "Q", "r1": "F", "l2": "R", "r2": "T", "start": "Ent", "select": "Tab", "l3": "C", "r3": "MMB"}
SHORT = {"space": "Spc", "enter": "Ent", "return": "Ent", "backspace": "Bksp", "pageup": "PgUp", "pagedown": "PgDn",
         "insert": "Ins", "delete": "Del", "control": "Ctrl", "ctrl": "Ctrl", "shift": "Shft", "alt": "Alt", "tab": "Tab",
         "home": "Home", "end": "End", "up": "↑", "down": "↓", "left": "←", "right": "→", "lmb": "LMB", "rmb": "RMB", "mmb": "MMB", "mouse4": "M4", "mouse5": "M5"}

def kbm_from_ini(path):
    """keyboard labels follow the player's bindings (the same saud_input.ini the game reads): first key of each action."""
    lab = dict(KBM)
    if not path or not os.path.exists(path): return lab
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.split(";")[0].split("#")[0]
        if "=" not in line: continue
        k, v = [x.strip() for x in line.split("=", 1)]; k = k.lower()
        if k in lab and v:
            first = v.split(",")[0].strip(); low = first.lower()
            lab[k] = SHORT.get(low, first.upper() if len(first) <= 3 else first[:4].title())
    return lab

def font(px):
    try: return ImageFont.load_default(size=px)
    except TypeError: return ImageFont.load_default()

def paint_out_symbol(im):
    """remove the coloured PlayStation symbol: saturated pixels (incl. their anti-aliased edge, dilated by 1) are replaced
    by the median grey of the button body."""
    a = np.asarray(im).astype(np.float64); rgb = a[..., :3]
    sat = rgb.max(-1) - rgb.min(-1)
    sym = (sat > 16) & (a[..., 3] > 40)
    sym = np.asarray(Image.fromarray((sym * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
    sym &= a[..., 3] > 40
    body = (a[..., 3] > 200) & ~sym & (rgb.sum(-1) > 120)
    grey = np.median(rgb[body], 0) if body.any() else np.array([90., 90., 90.])
    a[..., :3] = np.where(sym[..., None], grey, rgb)
    return Image.fromarray(a.astype(np.uint8), "RGBA"), int(sym.sum())


def button_box(im):
    """visible button area: bounding box of the opaque, non-outline pixels (the art is not centred in its texture)."""
    a = np.asarray(im); m = a[..., 3] > 128
    ys, xs = np.nonzero(m)
    return (xs.min(), ys.min(), xs.max(), ys.max()) if len(xs) else (0, 0, im.width - 1, im.height - 1)

def draw_symbol(base, button, kind, sset):
    im, removed = paint_out_symbol(base) if kind == "round" else (base.copy(), 0)
    W, H = im.size; d = ImageDraw.Draw(im)
    if kind == "tab":     # L1/R1 tab: erase only the old light letters inside the dark label field, fit the new label
        a = np.asarray(im).astype(np.int32); lum = a[..., :3].sum(-1)
        dark = (lum < 260) & (a[..., 3] > 128)
        ys, xs = np.nonzero(dark)
        x0, y0, x1, y1 = (xs.min(), ys.min(), xs.max(), ys.max()) if len(xs) else (4, 6, W - 5, H - 7)
        field = np.median(a[dark][:, :3], 0) if dark.any() else np.array([28, 34, 40])
        inner = np.zeros(dark.shape, bool); inner[y0 + 1:y1, x0 + 1:x1] = True
        letters = inner & (lum >= 260)
        b = a.copy(); b[..., :3] = np.where(letters[..., None], field, b[..., :3])
        im = Image.fromarray(b.astype(np.uint8), "RGBA"); d = ImageDraw.Draw(im)
        base = sset.replace("_modern", ""); lab = XBOX[button][0] if base == "xbox" else (KBM[button] if base == "kbm" else button.upper())
        if sset.endswith("_modern") and button == "r1": lab = "RT" if base == "xbox" else "R2"   # Modern Controls (2026-11-30): the game's R1 (dash) is on RT / R2
        fw, fh = x1 - x0 - 2, y1 - y0 - 2
        size = max(6, int(fh * 1.05))
        while size > 6 and d.textlength(lab, font=font(size)) > fw: size -= 1
        d.text(((x0 + x1) / 2, (y0 + y1) / 2 + 0.5), lab, font=font(size), fill=(228, 232, 236, 255), anchor="mm")
        return im, int(letters.sum())
    bx0, by0, bx1, by1 = button_box(im)
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2 - 0.5; r = min(bx1 - bx0, by1 - by0) * 0.24
    if sset.startswith("xbox"):
        lab, col = XBOX[button]
        f = font(max(7, int(r * 2.6))); d.text((cx, cy + 0.5), lab, font=f, fill=col + (255,), anchor="mm")
    elif sset.startswith("ps5"):   # PS5-style: same shapes, light outline glyphs (no colour)
        c = (225, 228, 232, 255); wdt = max(1, int(round(r / 3.5)))
        if button == "cross": d.line([cx - r, cy - r, cx + r, cy + r], c, wdt); d.line([cx - r, cy + r, cx + r, cy - r], c, wdt)
        elif button == "circle": d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=c, width=wdt)
        elif button == "square": d.rectangle([cx - r * 0.9, cy - r * 0.9, cx + r * 0.9, cy + r * 0.9], outline=c, width=wdt)
        elif button == "triangle": d.polygon([(cx, cy - r), (cx + r, cy + r * 0.8), (cx - r, cy + r * 0.8)], outline=c, width=wdt)
    elif sset == "kbm":
        lab = KBM[button]; size = max(6, int(r * (2.4 if len(lab) == 1 else 1.7)))
        while size > 6 and d.textlength(lab, font=font(size)) > (bx1 - bx0) * 0.82: size -= 1
        f = font(size)
        d.text((cx, cy + 0.5), lab, font=f, fill=(235, 235, 235, 255), anchor="mm")
    return im, removed

# ---------------------------------------------------------------- build
def build(profile, sets, out=None, ini=None):
    P = json.load(open(profile, encoding="utf-8")); root = os.path.dirname(os.path.abspath(profile))
    global KBM
    KBM = kbm_from_ini(ini or os.path.join(root, P.get("input_ini", "saud_input.ini")))
    dump = os.path.normpath(os.path.join(root, P["dump_dir"])); out = out or os.path.normpath(os.path.join(root, P["out_dir"]))
    files = os.listdir(dump); rep = []; previews = []
    for h, meta in P["icons"].items():
        src = next((f for f in files if f.upper().startswith(h.upper())), None)
        if not src: rep.append(dict(hash=h, error="not in dump")); continue
        rgba, w, hgt = dds_read(os.path.join(dump, src)); base = Image.fromarray(rgba, "RGBA")
        row = [base]
        for s in sets:
            im, removed = draw_symbol(base, meta["button"], meta.get("kind", "round"), s)
            arr = np.asarray(im.convert("RGBA")); payload = bc3_encode(arr)
            back = bc3_decode(payload, w, hgt); err = float(np.abs(back.astype(int) - arr.astype(int)).mean())
            dds_write(os.path.join(out, s, h.upper() + ".dds"), w, hgt, payload)
            rep.append(dict(hash=h, button=meta["button"], set=s, size=f"{w}x{hgt}", bytes=len(payload), symbol_px_removed=removed, roundtrip_err=round(err, 2)))
            row.append(Image.fromarray(back, "RGBA"))
        previews.append(row)
    # preview sheet: original + each set, 8x
    if previews:
        S = 8; cw = max(r[0].width for r in previews) * S; ch = max(r[0].height for r in previews) * S
        sheet = Image.new("RGB", (cw * (len(sets) + 1), ch * len(previews)), (255, 0, 255))
        for j, row in enumerate(previews):
            for i, im in enumerate(row):
                bg = Image.new("RGBA", im.size, (120, 120, 120, 255)); bg.alpha_composite(im)
                sheet.paste(bg.convert("RGB").resize((im.width * S, im.height * S), Image.NEAREST), (i * cw, j * ch))
        sheet.save(os.path.join(out, "preview.png"))
    json.dump(rep, open(os.path.join(out, "build_report.json"), "w"), indent=1)
    json.dump({h.upper(): m["button"] for h, m in P["icons"].items()}, open(os.path.join(out, "icons.json"), "w"), indent=1)   # settings window: which texture is which button
    return rep, out

BINDABLE = (["Space", "Enter", "Tab", "Backspace", "Shift", "Ctrl", "Alt", "Up", "Down", "Left", "Right", "Insert", "Delete",
             "Home", "End", "PageUp", "PageDown", "LMB", "RMB", "MMB", "Mouse4", "Mouse5"]
            + [chr(c) for c in range(ord("A"), ord("Z") + 1)] + [str(d) for d in range(10)] + [f"F{i}" for i in range(1, 13)])

def build_key_variants(profile, out=None):
    """every icon x every bindable key, so the settings window can rebind without Python: kbm_keys/<KEY>/<hash>.dds"""
    P = json.load(open(profile, encoding="utf-8")); root = os.path.dirname(os.path.abspath(profile))
    dump = os.path.normpath(os.path.join(root, P["dump_dir"])); out = out or os.path.normpath(os.path.join(root, P["out_dir"]))
    files = os.listdir(dump); n = 0
    global KBM
    for key in BINDABLE:
        label = SHORT.get(key.lower(), key.upper() if len(key) <= 3 else key[:4].title())
        KBM = {b: label for b in KBM}
        for h, meta in P["icons"].items():
            src = next((f for f in files if f.upper().startswith(h.upper())), None)
            if not src: continue
            rgba, w, hgt = dds_read(os.path.join(dump, src))
            im, _ = draw_symbol(Image.fromarray(rgba, "RGBA"), meta["button"], meta.get("kind", "round"), "kbm")
            dds_write(os.path.join(out, "kbm_keys", key.upper(), h.upper() + ".dds"), w, hgt, bc3_encode(np.asarray(im.convert("RGBA")))); n += 1
    return n, os.path.join(out, "kbm_keys")


# ---------------------------------------------------------------- [sf-padmap] per-physical-button variants
PHYS = ["cross", "circle", "square", "triangle", "l1", "r1", "l2", "r2", "l3", "r3", "select"]
PS_COL = {"cross": (120, 160, 230), "circle": (230, 90, 90), "square": (220, 130, 200), "triangle": (80, 200, 160)}
XB_LAB = {"l3": "LS", "r3": "RS", "select": "View"}

def _shape(d, kind, cx, cy, r, col, w):
    if kind == "cross": d.line([cx - r, cy - r, cx + r, cy + r], col, w); d.line([cx - r, cy + r, cx + r, cy - r], col, w)
    elif kind == "circle": d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=w)
    elif kind == "square": d.rectangle([cx - r * 0.9, cy - r * 0.9, cx + r * 0.9, cy + r * 0.9], outline=col, width=w)
    elif kind == "triangle": d.polygon([(cx, cy - r), (cx + r, cy + r * 0.8), (cx - r, cy + r * 0.8)], outline=col, width=w)

def phys_label(p, dev):
    if dev == "xbox": return XBOX[p][0] if p in XBOX and p != "select" else XB_LAB[p]
    if p == "select": return "Create" if dev == "ps5" else "Share"
    return p.upper()

def draw_phys(base, p, kind, dev):
    """the game's own button art (round face button or L/R tab) showing PHYSICAL button p of device family dev
    (xbox | ps5 | ps4): face buttons as the device's symbol, the rest as their printed name."""
    face = p in PS_COL
    if kind == "round":
        im, _ = paint_out_symbol(base); d = ImageDraw.Draw(im)
        bx0, by0, bx1, by1 = button_box(im); cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2 - 0.5; r = min(bx1 - bx0, by1 - by0) * 0.24
        fw = (bx1 - bx0) * 0.82
    else:   # tab: erase the old light letters inside the dark field (as draw_symbol)
        a = np.asarray(base).astype(np.int32); lum = a[..., :3].sum(-1); dark = (lum < 260) & (a[..., 3] > 128)
        ys, xs = np.nonzero(dark); W, H = base.size
        x0, y0, x1, y1 = (xs.min(), ys.min(), xs.max(), ys.max()) if len(xs) else (4, 6, W - 5, H - 7)
        field = np.median(a[dark][:, :3], 0) if dark.any() else np.array([28, 34, 40])
        inner = np.zeros(dark.shape, bool); inner[y0 + 1:y1, x0 + 1:x1] = True; letters = inner & (lum >= 260)
        b = a.copy(); b[..., :3] = np.where(letters[..., None], field, b[..., :3])
        im = Image.fromarray(b.astype(np.uint8), "RGBA"); d = ImageDraw.Draw(im)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 0.5; r = (y1 - y0) * 0.36; fw = x1 - x0 - 2
    if face and dev != "xbox":
        col = (225, 228, 232, 255) if dev == "ps5" else PS_COL[p] + (255,)
        _shape(d, p, cx, cy, r, col, max(1, int(round(r / 3.5))))
    else:
        lab = phys_label(p, dev); colr = XBOX[p][1] if dev == "xbox" and face else None
        size = max(6, int(r * (2.6 if len(lab) == 1 else 1.8)))
        while size > 6 and d.textlength(lab, font=font(size)) > fw: size -= 1
        d.text((cx, cy + 0.5), lab, font=font(size), fill=tuple(colr or (230, 233, 236)) + (255,), anchor="mm")
    return im

def build_padkeys(profile, out=None, devs=("xbox", "ps5", "ps4")):
    """padkeys/<dev>/<PHYS>/<hash>.dds: every prompt icon x every remappable physical button, so the game shows the
    button really mapped to each function (Original, Modern or any custom map) without Python at run time."""
    P = json.load(open(profile, encoding="utf-8")); root = os.path.dirname(os.path.abspath(profile))
    dump = os.path.normpath(os.path.join(root, P["dump_dir"])); out = out or os.path.normpath(os.path.join(root, P["out_dir"]))
    files = os.listdir(dump); n = 0; sheet_rows = []
    for h, meta in P["icons"].items():
        src = next((f for f in files if f.upper().startswith(h.upper())), None)
        if not src: continue
        rgba, w, hgt = dds_read(os.path.join(dump, src)); base = Image.fromarray(rgba, "RGBA"); row = []
        for dev in devs:
            for p in PHYS:
                im = draw_phys(base, p, meta.get("kind", "round"), dev)
                dds_write(os.path.join(out, "padkeys", dev, p, h.upper() + ".dds"), w, hgt, bc3_encode(np.asarray(im.convert("RGBA")))); n += 1
                row.append(im)
        sheet_rows.append(row)
    if sheet_rows:   # preview: one row per icon, columns = devs x PHYS
        S = 4; cw, ch = sheet_rows[0][0].width * S, sheet_rows[0][0].height * S
        sh = Image.new("RGB", (cw * len(sheet_rows[0]), ch * len(sheet_rows)), (120, 120, 120))
        for j, row in enumerate(sheet_rows):
            for i, im in enumerate(row):
                bg = Image.new("RGBA", im.size, (120, 120, 120, 255)); bg.alpha_composite(im)
                sh.paste(bg.convert("RGB").resize((cw, ch), Image.NEAREST), (i * cw, j * ch))
        sh.save(os.path.join(out, "padkeys", "preview.png"))
    json.dump({h.upper(): m["button"] for h, m in P["icons"].items()}, open(os.path.join(out, "icons.json"), "w"), indent=1)
    return n, os.path.join(out, "padkeys")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud prompts"); ap.add_argument("step", choices=["build", "keys", "padkeys"])
    ap.add_argument("--profile", default=os.path.join(WS, "profiles", "strikeforce", "prompts.json"))
    ap.add_argument("--sets", default="xbox,ps5,kbm"); ap.add_argument("--out", default=None); ap.add_argument("--ini", default=None)
    a = ap.parse_args(argv)
    if a.step == "padkeys":
        n, d = build_padkeys(a.profile, a.out); print(n, "pad variants ->", d); return 0
    if a.step == "keys":
        n, d = build_key_variants(a.profile, a.out); print(n, "key variants ->", d); return 0
    rep, out = build(a.profile, [s for s in a.sets.split(",") if s], a.out, a.ini)
    for r in rep: print(r)
    print("out", out); return 0 if not any("error" in r for r in rep) else 1

if __name__ == "__main__":
    sys.path.insert(0, WS); sys.exit(main())
