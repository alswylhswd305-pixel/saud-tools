# Runs inside qrenderdoc (--python). Pixel history on the main colour target of frame9676.
import os, traceback
import renderdoc as rd

CAP = r"C:\Users\souds\Documents\Codex\ps3recomp-v020-test\sfauto\captures\shadow_1807trace_20261128-132744_frame9676.rdc"
OUT = r"C:\Users\souds\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\scratch-workspaces\1d33d101-22c5-4a3a-b122-757787878efc\fe4c85c8-c1b4-4a38-99e1-56ee5906849c\scratch-2026-11-28-478ce2\sm_out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "pixhist_log.txt"), "w")
def log(*a):
    LOG.write(" ".join(str(x) for x in a) + "\n"); LOG.flush()

# ground pixels around/below the well (well roof ~ x1000-1150, y190; posts to y~350; ground ~y 400-520)
PIXELS = [(900, 470), (1000, 470), (1060, 500), (1150, 470), (1000, 560), (700, 470)]

def col(mv):
    try:
        c = mv.col.floatValue
        return "(%.3f,%.3f,%.3f,%.3f)" % (c[0], c[1], c[2], c[3])
    except Exception:
        return "?"

def work(controller):
    try:
        textures = {str(t.resourceId): t for t in controller.GetTextures()}
        tex = textures.get("ResourceId::29284")
        log("main colour texture:", tex.width, tex.height, tex.format.Name())
        actions = {}
        def walk(acts):
            for a in acts:
                actions[a.eventId] = a
                walk(a.children)
        walk(controller.GetRootActions())
        sub = rd.Subresource(0, 0, 0)
        for (x, y) in PIXELS:
            hist = controller.PixelHistory(tex.resourceId, x, y, sub, rd.CompType.Typeless)
            log("")
            log("=== pixel (%d,%d): %d modifications" % (x, y, len(hist)))
            for m in hist:
                a = actions.get(m.eventId)
                nm = a.GetName(controller.GetStructuredFile()) if a is not None else "?"
                nv = a.numIndices if a is not None else "?"
                flags = []
                for f in ("backfaceCulled", "depthClipped", "viewClipped", "scissorClipped", "shaderDiscarded", "depthTestFailed", "stencilTestFailed", "predicationSkipped"):
                    if getattr(m, f, False): flags.append(f)
                log("  eid %d  %s  verts=%s  pre=%s shaderOut=%s post=%s  %s" % (
                    m.eventId, nm[:40], nv, col(m.preMod), col(m.shaderOut), col(m.postMod), ",".join(flags) or "passed"))
        log("DONE")
    except Exception:
        log("EXCEPTION", traceback.format_exc())

try:
    pyrenderdoc.LoadCapture(CAP, rd.ReplayOptions(), CAP, False, False)
    pyrenderdoc.Replay().BlockInvoke(lambda c: None)
    pyrenderdoc.Replay().BlockInvoke(work)
except Exception:
    log("EXCEPTION top", traceback.format_exc())
LOG.close()
os._exit(0)
