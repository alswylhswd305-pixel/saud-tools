# Runs inside qrenderdoc (--python). Inspect the 6-vertex quad at eid 33491 and its depth-test failure.
import os, struct, traceback
import renderdoc as rd

CAP = r"C:\Users\souds\Documents\Codex\ps3recomp-v020-test\sfauto\captures\shadow_1807trace_20261128-132744_frame9676.rdc"
OUT = r"C:\Users\souds\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\scratch-workspaces\1d33d101-22c5-4a3a-b122-757787878efc\fe4c85c8-c1b4-4a38-99e1-56ee5906849c\scratch-2026-11-28-478ce2\sm_out"
LOG = open(os.path.join(OUT, "quad_log.txt"), "w")
def log(*a):
    LOG.write(" ".join(str(x) for x in a) + "\n"); LOG.flush()
EIDS = [33440, 33491]
PIX = [(1000, 470), (1060, 500), (900, 470)]

def work(controller):
    try:
        textures = {str(t.resourceId): t for t in controller.GetTextures()}
        tex = textures["ResourceId::29284"]
        sub = rd.Subresource(0, 0, 0)
        for (x, y) in PIX:
            for m in controller.PixelHistory(tex.resourceId, x, y, sub, rd.CompType.Typeless):
                if m.eventId in EIDS:
                    try:
                        log("pixel (%d,%d) eid %d: preMod.depth=%.6f shaderOut.depth=%.6f postMod.depth=%.6f  depthTestFailed=%s" % (
                            x, y, m.eventId, m.preMod.depth, m.shaderOut.depth, m.postMod.depth, m.depthTestFailed))
                    except Exception as e:
                        log("depth read failed", e)
        for eid in EIDS:
            controller.SetFrameEvent(eid, True)
            st = controller.GetD3D12PipelineState()
            log("")
            log("=== eid", eid)
            om = st.outputMerger
            try:
                b = om.blendState.blends[0]
                log(" blend enable=%s src=%s dst=%s op=%s srcA=%s dstA=%s writeMask=0x%X" % (
                    b.enabled, b.source, b.destination, b.colorBlend.operation if hasattr(b, 'colorBlend') else '?', b.alphaBlend.source if hasattr(b, 'alphaBlend') else '?', b.alphaBlend.destination if hasattr(b, 'alphaBlend') else '?', b.writeMask))
            except Exception as e:
                log(" blend read failed", e)
            try:
                ds = om.depthStencilState
                log(" depthEnable=%s depthWrite=%s depthFunc=%s" % (ds.depthEnable, ds.depthWrites, ds.depthFunction))
            except Exception as e:
                log(" depth state read failed", e)
            try:
                rs = st.rasterizer.state
                log(" raster: cull=%s depthBias=%s slopeBias=%s clamp=%s frontCCW=%s" % (rs.cullMode, rs.depthBias, rs.slopeScaledDepthBias, rs.depthBiasClamp, rs.frontCCW))
            except Exception as e:
                log(" raster read failed", e)
            try:
                ps = st.pixelShader
                ro = ps.readOnlyResources if hasattr(ps, 'readOnlyResources') else []
                log(" PS resources:", [(str(r.resourceId)) for r in controller.GetPipelineState().GetReadOnlyResources(rd.ShaderStage.Pixel)[:6]] if False else "see below")
            except Exception as e:
                pass
            try:
                for rr in controller.GetPipelineState().GetReadOnlyResources(rd.ShaderStage.Pixel)[:6]:
                    t = textures.get(str(rr.descriptor.resource))
                    log("   PS srv slot%d: %s %s" % (rr.access.index if hasattr(rr, 'access') else -1, str(rr.descriptor.resource), "%dx%d %s" % (t.width, t.height, t.format.Name()) if t else "?"))
            except Exception as e:
                log(" PS srv read failed", e)
            try:
                vs = controller.GetPostVSData(0, 0, rd.MeshDataStage.VSOut)
                data = controller.GetBufferData(vs.vertexResourceId, vs.vertexByteOffset, vs.vertexByteStride * vs.numIndices)
                n = vs.numIndices
                pts = []
                for i in range(min(n, 12)):
                    pts.append(struct.unpack_from("<4f", data, i * vs.vertexByteStride))
                log(" postVS clip positions (x,y,z,w):")
                for p in pts: log("   (%.3f, %.3f, %.4f, %.3f)  ndc=(%.3f,%.3f,%.4f)" % (p[0], p[1], p[2], p[3], p[0] / p[3] if p[3] else 0, p[1] / p[3] if p[3] else 0, p[2] / p[3] if p[3] else 0))
            except Exception as e:
                log(" postVS read failed", traceback.format_exc())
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
