"""saud.gfxaudit -- prove (or disprove) every graphics setting on real 3D gameplay, with measured evidence.

  python -m saud gfxaudit run [--configs c720,c1080,...] [--out DIR]   play each config on the same scene and capture
  python -m saud gfxaudit analyse DIR                                    metrics + side-by-side montages + report

run: for each config the release candidate is started on a SANDBOX copy of the newest save backup (never the player's
save), loads it into the village (same spawn = same camera), waits, presses F12 twice ([sf-shot]: the game's INTERNAL
render target at full resolution + local VRAM in use), records frame times from the frame log, and closes only its own
process. analyse: resizes every capture to the 3840x2160 screen exactly like the present pass does (box down / point up /
bilinear for fractional), measures detail on fixed crops (luma Laplacian energy = edge/texture detail the player sees)
and writes montages + docs/GRAPHICS_AUDIT.md. A setting is "effective" only if its metric changes beyond the
run-to-run noise measured between the two captures of the same run.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, time

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIGS = {   # name: (render scale, aniso, label)
    "c720": ("1", "0", "720p, filtering original (= Classic preset)"),
    "c1080": ("1.5", "16", "1080p, AF16"),
    "c1440": ("2", "16", "1440p, AF16"),
    "c4k_af0": ("3", "0", "4K, filtering original"),
    "c4k": ("3", "16", "4K, AF16 (= Enhanced preset)"),
    "c8k": ("6", "16", "8K supersampled, AF16"),
    "c4k_fxaa": ("3", "16", "4K, AF16, FXAA", {"SF_AA": "fxaa"}),
    "c4k_nomip": ("3", "16", "4K, AF16, game mipmaps OFF (SF_MIPS=0, the old upload)", {"SF_MIPS": "0"}),
}
CROPS = {"centre": (0.38, 0.30, 0.24, 0.24), "ground": (0.30, 0.72, 0.30, 0.22), "far": (0.40, 0.12, 0.24, 0.18)}


def run(root, names, out, bat="PLAY_Strikeforce_RC3S.bat"):
    tools = os.path.join(root, "sfauto", "tools"); py = [sys.executable, "-I", "-B"]
    # a PINNED reference save, copied fresh for EVERY config: runs must not inherit a save changed by an earlier run
    # (2026-11-30: one shared sandbox + 'newest backup' made later runs start in menus)
    ref = os.path.join(root, "sfauto", "save_backups", "auto_20261129-023449", "savedata")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    os.makedirs(out, exist_ok=True); rp = os.path.join(out, "runs.json")
    res = json.load(open(rp)) if os.path.isfile(rp) else {}   # re-runs merge into an existing audit
    for n in names:
        sb = os.path.join(root, "sfauto", "sandboxes", f"gfxaudit_{stamp}_{n}", "gamedata", "dev_hdd0", "home", "00000001")
        os.makedirs(sb); shutil.copytree(ref, os.path.join(sb, "savedata")); gd = sb.split(os.sep + "dev_hdd0")[0]
        rs, af, label = CONFIGS[n][:3]; extra = CONFIGS[n][3] if len(CONFIGS[n]) > 3 else {}; sd = os.path.join(out, n); os.makedirs(sd, exist_ok=True)
        env = [f"{k}={v}" for k, v in extra.items()] + [f"PS3_GAMEDATA_ROOT={gd}", "SAUD_SETTINGS_OFF=1", "SF_HIDPI=1", f"SF_RENDER_SCALE={rs}", f"SF_ANISO={af}", f"SF_SHOT_DIR={sd}"]
        cmd = py + [os.path.join(tools, "sf_session.py"), "start", "--bat", bat, "--secs", "90"] + sum((["--env", e] for e in env), [])
        t0 = time.time(); r = subprocess.run(cmd, capture_output=True, text=True, cwd=root, timeout=900)
        print(f"[gfxaudit] {n}: started ({r.stdout.strip().splitlines()[-1][:80] if r.stdout.strip() else r.stderr[-200:]})", flush=True)
        time.sleep(25)                                   # settle in the village
        st = json.load(open(os.path.join(tools, "out", "session", "session.json")))
        for _ in range(2):
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(tools, "sf_winkey.ps1"),
                            "-ProcId", str(st["game_pid"]), "-Keys", "F12"], capture_output=True, timeout=60)
            time.sleep(6)
        log = max(glob.glob(os.path.join(root, "play_logs", bat.replace("PLAY_Strikeforce_", "").replace(".bat", "").lower() + "_*_stderr.log")), key=os.path.getmtime)
        shots = [l.strip() for l in open(log, encoding="utf-8", errors="replace") if l.startswith("[sf-shot]")]
        frames = log.replace("_stderr.log", "_frames.csv")
        res[n] = dict(label=label, scale=rs, aniso=af, shots=shots, log=os.path.relpath(log, root), frames=os.path.relpath(frames, root) if os.path.isfile(frames) else None,
                      nativeres=[l.strip() for l in open(log, encoding="utf-8", errors="replace") if "[sf-nativeres]" in l][:6], seconds=round(time.time() - t0))
        subprocess.run(py + [os.path.join(tools, "sf_session.py"), "stop"], capture_output=True, cwd=root, timeout=120)
        print(f"[gfxaudit] {n}: {len(shots)} capture(s); {shots[-1][:150] if shots else 'NO CAPTURE'}", flush=True)
        time.sleep(6)
    json.dump(res, open(os.path.join(out, "runs.json"), "w"), indent=1)
    return res


def frame_stats(path, secs=12):
    """median frame time over the last `secs` seconds of the frame log (standing in the village)"""
    try:
        import csv
        rows = [r for r in csv.reader(open(path, encoding="utf-8", errors="replace")) if r and not r[0].startswith("#")]
        h = rows[0]; ix = h.index("dt_ms")
        v = [float(r[ix]) for r in rows[1:] if len(r) > ix and re.match(r"^[0-9.]+$", r[ix])]
        v = v[-int(secs * 60):]; v.sort()
        return round(v[len(v) // 2], 2) if v else None
    except Exception:
        return None


def to_screen(img, W=3840, H=2160):
    from PIL import Image
    w, h = img.size; s = min(W / w, H / h)
    if abs(s - 1) < 1e-3: return img
    if s < 1: return img.resize((round(w * s), round(h * s)), Image.BOX)
    return img.resize((round(w * s), round(h * s)), Image.NEAREST if abs(s - round(s)) < 1e-3 else Image.BILINEAR)


def detail(img):
    """mean absolute Laplacian of luma (0-255 scale): edge + texture detail"""
    import numpy as np
    a = np.asarray(img.convert("L"), dtype=np.float32)
    lap = 4 * a[1:-1, 1:-1] - a[:-2, 1:-1] - a[2:, 1:-1] - a[1:-1, :-2] - a[1:-1, 2:]
    return float(np.abs(lap).mean())


def thumb(img):
    import numpy as np
    a = np.asarray(img.convert("L").resize((160, 90)), dtype=np.float32); a -= a.mean(); return a / (a.std() + 1e-6)


def same_camera(a, b):
    """correlation of 160x90 luma thumbnails: >= 0.85 = same camera framing"""
    return float((thumb(a) * thumb(b)).mean())


def psnr(a, b):
    import numpy as np
    x = np.asarray(a.convert("RGB"), dtype=np.float32); y = np.asarray(b.convert("RGB").resize(a.size), dtype=np.float32)
    m = float(((x - y) ** 2).mean()); return round(10 * np.log10(255 * 255 / m), 2) if m > 0 else 99.0


def analyse(root, out):
    from PIL import Image, ImageDraw
    runs = json.load(open(os.path.join(out, "runs.json"))); rows = {}
    for n, r in runs.items():
        bmps = sorted(glob.glob(os.path.join(out, n, "*.bmp")))
        for b in bmps:
            Image.open(b).convert("RGB").save(b[:-4] + ".png"); os.remove(b)
        pngs = sorted(glob.glob(os.path.join(out, n, "*.png")))[-2:]
        if not pngs: rows[n] = dict(r, error="no capture"); continue
        caps = []
        for png in pngs:
            im = Image.open(png).convert("RGB"); sc = to_screen(im); caps.append((im.size, sc, png))
        m = {}
        for cn, (x, y, w, h) in CROPS.items():
            vals = [detail(sc.crop((int(x * sc.width), int(y * sc.height), int((x + w) * sc.width), int((y + h) * sc.height)))) for _, sc, _ in caps]
            m[cn] = (round(sum(vals) / len(vals), 3), round(abs(vals[0] - vals[-1]), 3))
        vram = [float(v) for s in r["shots"] for v in re.findall(r"VRAM in use (\d+) MB", s)]
        rows[n] = dict(r, internal=f"{caps[0][0][0]}x{caps[0][0][1]}", detail=m, vram_mb=max(vram) if vram else None,
                       frame_ms=frame_stats(os.path.join(root, r["frames"])) if r.get("frames") else None, png=[os.path.relpath(c[2], root) for c in caps])
        caps[0][1].save(os.path.join(out, n + "_screen.png"))
    ref = "c8k" if "internal" in rows.get("c8k", {}) else None
    if ref:
        R = Image.open(os.path.join(out, ref + "_screen.png"))
        for n in rows:
            if "internal" in rows[n]:
                S = Image.open(os.path.join(out, n + "_screen.png"))
                rows[n]["same_camera"] = round(same_camera(S, R), 3); rows[n]["psnr_vs_8k"] = psnr(S, R) if rows[n]["same_camera"] >= 0.85 else None
    # montages: same crop from every config, at screen pixels 1:1
    names = [n for n in runs if "internal" in rows.get(n, {})]
    for cn, (x, y, w, h) in CROPS.items():
        tiles = []
        for n in names:
            sc = Image.open(os.path.join(out, n + "_screen.png"))
            t = sc.crop((int(x * sc.width), int(y * sc.height), int((x + w) * sc.width), int((y + h) * sc.height)))
            ImageDraw.Draw(t).rectangle((0, 0, t.width, 34), fill=(0, 0, 0)); ImageDraw.Draw(t).text((8, 8), f"{n}: {rows[n]['internal']} AF{runs[n]['aniso']}", fill=(255, 255, 0))
            tiles.append(t)
        if tiles:
            cols = 3; tw, th = tiles[0].size; M = Image.new("RGB", (tw * cols, th * ((len(tiles) + cols - 1) // cols)))
            for i, t in enumerate(tiles): M.paste(t, ((i % cols) * tw, (i // cols) * th))
            M.save(os.path.join(out, f"montage_{cn}.png"))
    json.dump(rows, open(os.path.join(out, "analysis.json"), "w"), indent=1)
    md = os.path.join(WS, "docs", "GRAPHICS_AUDIT.md")
    with open(md, "w", encoding="utf-8") as f:
        f.write(f"# Graphics audit (generated {time.strftime('%Y-%m-%d %H:%M')} by `saud gfxaudit`)\n\nScene: village after loading the same save "
                "(sandbox copy), same spawn camera. Captures = the game's internal render target ([sf-shot]); 'detail' = mean |Laplacian| of luma "
                "after scaling to the 3840x2160 screen like the present pass (higher = more visible edge/texture detail); ± = difference between "
                "the two captures of the same run (noise: animated NPCs, effects).\n\n")
        f.write("PSNR vs 8K = closeness of the image on the 4K screen to the 8K supersampled reference (higher = cleaner, fewer jaggies); "
                "only for runs whose camera matches the reference (thumbnail correlation >= 0.85). Detail counts stair-step aliasing as "
                "detail, so read it only between runs at the same resolution (texture filtering).\n\n")
        f.write("| config | setting | internal target | same camera | PSNR vs 8K dB | detail ground | detail far | VRAM MB | median frame ms |\n|---|---|---|---|---|---|---|---|---|\n")
        for n, r in rows.items():
            if "internal" not in r: f.write(f"| {n} | {r['label']} | NO CAPTURE | | | | | | |\n"); continue
            d = r["detail"]
            f.write(f"| {n} | {r['label']} | {r['internal']} | {r.get('same_camera')} | {r.get('psnr_vs_8k')} | {d['ground'][0]} ±{d['ground'][1]} | "
                    f"{d['far'][0]} ±{d['far'][1]} | {r['vram_mb']} | {r['frame_ms']} |\n")
        f.write("\nMontages (same crop, screen pixels): " + ", ".join(f"`{os.path.relpath(os.path.join(out, 'montage_' + c + '.png'), root)}`" for c in CROPS) + "\n")
    print(f"[gfxaudit] -> {md}")
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud gfxaudit"); ap.add_argument("sub", choices=["run", "analyse"]); ap.add_argument("dir", nargs="?")
    ap.add_argument("--configs", default=",".join(CONFIGS)); ap.add_argument("--bat", default="PLAY_Strikeforce_RC3S.bat")
    a = ap.parse_args(argv)
    root = json.load(open(os.path.join(WS, "profiles", "strikeforce", "profile.json")))["root"]
    out = a.dir or os.path.join(root, "sfauto", "gfx_audit", time.strftime("%Y%m%d-%H%M%S"))
    if a.sub == "run":
        run(root, a.configs.split(","), out, a.bat); analyse(root, out); return 0
    analyse(root, out); return 0


if __name__ == "__main__":
    sys.exit(main())
