"""make_fixdb_seed.py -- Strikeforce (BLUS30471) knowledge for the SAUD Fix Database, taken only from evidence on disk
(sfauto/ENGINEERING_JOURNAL.md, sfauto/tools/out/STABILIZATION_20261128.md, build folders). Game-specific: lives in the
profile, imported with `python -m saud fixdb import profiles/strikeforce/fixdb_seed.json`.
Paths in evidence are relative to the ps3recomp-v020-test root."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
P = dict(source="SAUD Strikeforce port, ps3recomp-v020-test", licence="SAUD-original", author="SAUD", game="BLUS30471")
ST = "sfauto/tools/out/STABILIZATION_20261128.md"


def R(key, **k):
    d = dict(P)
    d.update(k)
    return dict(key=key, **d)


records = [
    R("spu.missed-entry.computed-jump", kind="conversion", status="verified", arch="SPU", component="spu_lifter",
      title="SPU function entries reached only through computed jumps are missed by --auto-functions",
      symptom="[spu-smc] NEW site ... handing to the interpreter (entry = stop pc - 4*steps)",
      root_cause="the entry is reached through bi/bisl on a run-time value; straight-line + call-target discovery never sees it",
      fix="re-lift with --extra-funcs <entries>; entries from the hand-off log and from a static walk-back over unlifted gaps "
          "that follow bi/br/stop; confirm with Ghidra+GhidraSPU (saud function-finder)",
      result="native_n19: 0 SPU hand-offs on the village + crowd route (was 2.28M calls/run at 0x13E2C in n4)",
      requires={"arch": ["SPU"], "toolchain": ["ps3recomp-spu_lifter"]},
      evidence=[{"path": "sfauto/fixN19_spuentry/relift_main_n19.py"}, {"path": ST, "note": "sections 37-43"}],
      tests=[{"name": "per-instruction equivalence (interpreter vs lifted C)", "result": "pass"},
             {"name": "crowd route hand-off count", "result": "0"}], tags=["spu", "coverage", "reusable"]),
    R("spu.missed-entry.9d95", kind="conversion", status="candidate", arch="SPU", component="spu_9d95826f (framework)",
      title="Framework SPU program 9d95: 9 entries reached by computed jumps (0x11D28 hot in operator play)",
      symptom="operator session release_n22_20261129-191053: >16,384 hand-offs at entry 0x11D28",
      fix="fixN25_spu9d95 re-lift; then fixN27 adds 0x30A8 (Ghidra) + resume word", result="native_n24/n26 built",
      evidence=[{"path": "sfauto/fixN25_spu9d95/relift_9d95.py"}, {"path": ST, "note": "section 47"}],
      tests=[{"name": "equivalence 18,804 instructions x 24 trials", "result": "0 mismatches"},
             {"name": "game run reaching the site", "result": "pending"}], tags=["spu"]),
    R("spu.ghidra-confirmed-missed-functions", kind="conversion", status="candidate", arch="SPU", component="10 framework SPU programs",
      title="Ghidra+GhidraSPU independently decodes 11 unlifted SPU function bodies (13-101 instructions) in 10 programs",
      root_cause="function bodies called only through pointers; no direct flow reaches them",
      fix="fixN27_ghidraseeds/relift_ghidra.py: seed Ghidra run starts + resume word after stop",
      result="native_n26 built; all 10 programs pass equivalence (1.84M trials, 0 mismatches)",
      evidence=[{"path": "sfauto/tools/out/GHIDRA_SPU_CROSSCHECK_20261129.md"}, {"path": "sfauto/fixN27_ghidraseeds/equiv_summary.txt"}],
      tests=[{"name": "equivalence", "result": "pass"}, {"name": "game regression n26", "result": "pending"}], tags=["spu", "ghidra"]),
    R("rsx.d3d12.maxdraws-batch", kind="performance", status="verified", arch="RSX", component="rsx_d3d12_backend.c",
      title="Crowd battles below 60 fps: per-frame draw cap split frames into several batches",
      fix="[sf-maxdraws] MAX_DRAWS 4096 / 4M indices: one batch per crowd frame", result="crowd 60 fps (native_n16)",
      requires={"arch": ["RSX"], "toolchain": ["ps3recomp-d3d12-backend"]},
      evidence=[{"path": "sfauto/fixN16_maxdraws/patch_maxdraws.py"}, {"path": "sfauto/ENGINEERING_JOURNAL.md"}],
      tests=[{"name": "sf_crowd_ab crowd route", "result": "60 fps"}], tags=["performance", "reusable"]),
    R("rsx.d3d12.native-render-scale", kind="graphics", status="verified", arch="RSX", component="rsx_d3d12_backend.c",
      title="Native 4K: scale every render target, depth buffer, viewport, scissor and copy box (WPOS divided)",
      fix="[sf-rscale] SF_RENDER_SCALE=N with SF_HIDPI=1", result="x3 = 3840x2160 crowd 59.7-59.8 fps, picture verified",
      requires={"arch": ["RSX"], "toolchain": ["ps3recomp-d3d12-backend"]},
      evidence=[{"path": "sfauto/fixN22_rscale/patch_rscale.py"}], tests=[{"name": "crowd x3", "result": "59.8 fps p95 19.1"}],
      tags=["graphics", "4k", "reusable"]),
    R("rsx.d3d12.fp-constant-buffer", kind="graphics", status="verified", arch="RSX", component="rsx_fp_decompiler / backend",
      title="First-battle shader hitch 116-125 ms: fragment programs keyed by code froze the first inline constants",
      root_cause="PSOs were keyed by FP code with inline constants baked in; the game patches constants at run time",
      fix="[sf-fpbuf] buffered FP decompile, inline constants read from per-draw b1 fp_constants[64]",
      result="session 3: 0 shader/pipeline misses; latent wrong-constant bug fixed",
      requires={"arch": ["RSX"], "toolchain": ["ps3recomp-d3d12-backend"]},
      evidence=[{"path": "sfauto/fixN23_fpbuf/patch_fpbuf.py"}, {"path": ST, "note": "section 45"}],
      tests=[{"name": "first battle miss count", "result": "0"}], tags=["shader", "stutter", "reusable"]),
    R("input.sdl3-gamepads", kind="compatibility", status="verified", arch="HLE", component="cellPad.c",
      title="Xbox / DualSense / DualShock 4 via SDL3 loaded at run time (XInput fallback)",
      fix="[sf-sdl3] SDL3 3.4.20 (zlib) dynamic load, button position mapping, hot-plug, rumble",
      result="Xbox Series X pad detected and used in operator play", requires={"arch": ["HLE"], "toolchain": ["ps3recomp-cellPad"]},
      evidence=[{"path": "sfauto/fixN21_sdl3pad/patch_sdl3pad.py"}, {"path": "sfauto/third_party/SDL3-3.4.20/SOURCE.txt"}],
      tests=[{"name": "operator session 2026-11-29 19:10", "result": "pad used, clean quit"}], tags=["input", "reusable"]),
    R("timing.no-high-fps-without-decoupling", kind="failed_experiment", status="info", arch="PPU", component="game frame limiter",
      title="120/144 fps cannot be had by presenting faster: the game steps its simulation once per presented frame",
      root_cause="frame limiter counts 60 Hz vblanks; faster presents speed the game up, a 30 cap slows it down",
      fix="none applied; VRR (tearing-allowed present) for smooth 60 on high-refresh monitors",
      evidence=[{"path": "DEFINITIVE_EDITION.md", "note": "limitation 1"}], tags=["timing", "144fps"]),
    R("tools.disk-full-housekeeping", kind="tool", status="verified", component="sf_housekeeping.py",
      title="Automated tests filled C: and D: (logs ~15 MB/session, 350 MB snapshots, screenshots)",
      fix="sf_housekeeping.py: gzip old automated logs, thin shots, drop old snapshots, refuse tests below 20 GB free",
      evidence=[{"path": "sfauto/tools/sf_housekeeping.py"}, {"path": "sfauto/tools/out/CLEANUP_20261129.txt"}],
      tests=[{"name": "sweep resumed with guard", "result": "free 154 GB"}], tags=["disk"]),
    R("tools.bench-env-syntax", kind="bug", status="verified", component="sf_battle_bench.py",
      title="A comment inside the env list made sf_battle_bench.py a SyntaxError; the sweep failed without launching",
      fix="comment moved; every tool py_compiled before a chain starts", evidence=[{"path": ST, "note": "section 47"}],
      tests=[{"name": "py_compile all tools", "result": "pass"}], tags=["tooling", "lesson"]),
    R("tools.equiv-harness-stderr", kind="bug", status="verified", component="build scripts (PowerShell)",
      title="PowerShell $ErrorActionPreference=Stop turns a native tool's stderr text into a fatal error",
      root_cause="the reference interpreter prints HALT-ASSERT diagnostics on stderr for heqi cases",
      fix="read stdout only through cmd /c ... 2>nul and judge by exit code", evidence=[{"path": "sfauto/fixN27_ghidraseeds/build_native_n26.ps1"}],
      tests=[{"name": "n26 build", "result": "EXIT_OK"}], tags=["tooling", "lesson"]),
    R("perf.presentmon-needs-elevation", kind="compatibility", status="info", component="Intel PresentMon 2.6.0",
      title="PresentMon ETW session: access denied without admin or 'Performance Log Users' membership",
      evidence=[{"path": "sfauto/tools/out/presentmon"}], tags=["performance", "tooling"]),
]

if __name__ == "__main__":
    out = os.path.join(HERE, "fixdb_seed.json")
    json.dump({"schema": 1, "records": records}, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(len(records), "records ->", out)
