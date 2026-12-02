# Runs inside qrenderdoc (--python). Exports the 1024x1024 shadow depth map after the last shadow-pass draw.
import os, sys, traceback
import renderdoc as rd

CAP = r"C:\Users\souds\Documents\Codex\ps3recomp-v020-test\sfauto\captures\shadow_1807trace_20261128-132744_frame9676.rdc"
OUT = r"C:\Users\souds\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\scratch-workspaces\1d33d101-22c5-4a3a-b122-757787878efc\fe4c85c8-c1b4-4a38-99e1-56ee5906849c\scratch-2026-11-28-478ce2\sm_out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "export_log.txt"), "w")
def log(*a):
    LOG.write(" ".join(str(x) for x in a) + "\n"); LOG.flush()

def flatten(actions, acc):
    for a in actions:
        if a.flags & rd.ActionFlags.Drawcall:
            acc.append(a)
        flatten(a.children, acc)

def work(controller):
    try:
        textures = controller.GetTextures()
        sm = [t for t in textures if t.width == 1024 and t.height == 1024 and (t.creationFlags & rd.TextureCategory.DepthTarget)]
        log("depth textures 1024:", [(str(t.resourceId), str(t.format.Name())) for t in sm])
        if not sm:
            sm = [t for t in textures if t.width == 1024 and t.height == 1024]
            log("fallback 1024 textures:", [(str(t.resourceId), t.format.Name()) for t in sm])
        tex = sm[0]
        draws = []
        flatten(controller.GetRootActions(), draws)
        log("draw count", len(draws))
        last_sh = None; first_sh = None; n_sh = 0
        for a in draws:
            controller.SetFrameEvent(a.eventId, False)
            dt = controller.GetPipelineState().GetDepthTarget()
            if dt.resource == tex.resourceId:
                n_sh += 1
                last_sh = a.eventId
                if first_sh is None: first_sh = a.eventId
        log("shadow draws", n_sh, "first eid", first_sh, "last eid", last_sh)
        controller.SetFrameEvent(last_sh, True)
        sub = rd.Subresource(0, 0, 0)
        mm = controller.GetMinMax(tex.resourceId, sub, rd.CompType.Typeless)
        lo = mm[0].floatValue[0]; hi = mm[1].floatValue[0]
        log("depth min/max", lo, hi)
        ts = rd.TextureSave()
        ts.resourceId = tex.resourceId
        ts.destType = rd.FileType.PNG
        ts.mip = 0
        ts.slice.sliceIndex = 0
        ts.alpha = rd.AlphaMapping.Discard
        ts.comp.blackPoint = lo
        ts.comp.whitePoint = hi if hi > lo else lo + 1.0
        controller.SaveTexture(ts, os.path.join(OUT, "shadowmap_depth.png"))
        log("saved depth png")
        # also the final back buffer / main RT at the end of the frame
        last = draws[-1].eventId
        controller.SetFrameEvent(last, True)
        outs = controller.GetPipelineState().GetOutputTargets()
        log("last draw outputs", [str(o.resource) for o in outs])
        # find the 1280x720 colour target used by main pass (largest draw count target)
        cands = [t for t in textures if t.width == 1280 and t.height == 720 and (t.creationFlags & rd.TextureCategory.ColorTarget)]
        for t in cands[:3]:
            ts2 = rd.TextureSave()
            ts2.resourceId = t.resourceId
            ts2.destType = rd.FileType.PNG
            ts2.mip = 0; ts2.slice.sliceIndex = 0
            ts2.alpha = rd.AlphaMapping.Discard
            controller.SaveTexture(ts2, os.path.join(OUT, "color_%s.png" % str(t.resourceId).replace("ResourceId::", "")))
            log("saved color", str(t.resourceId))
        log("DONE")
    except Exception:
        log("EXCEPTION", traceback.format_exc())

def loaded():
    try:
        pyrenderdoc.Replay().BlockInvoke(work)
    except Exception:
        log("EXCEPTION invoke", traceback.format_exc())
    LOG.close()
    os._exit(0)

try:
    pyrenderdoc.LoadCapture(CAP, rd.ReplayOptions(), CAP, False, False)
    log("LoadCapture issued")
    pyrenderdoc.Replay().BlockInvoke(lambda c: None)
    log("replay ready")
    loaded()
except Exception:
    log("EXCEPTION top", traceback.format_exc())
    LOG.close()
    os._exit(1)
