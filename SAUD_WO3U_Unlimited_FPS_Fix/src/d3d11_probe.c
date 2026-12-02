// d3d11_probe.c -- dev only (included by saud_wo3u.c when SAUD_DEV): what the game issues on the immediate context
// per frame. Answers: how are constants updated (Map DISCARD / NO_OVERWRITE / UpdateSubresource), how many draws,
// render-target switches, copies, compute, deferred contexts. Logged every 5 s as per-frame averages.
enum { PX_DRAW, PX_DRAWI, PX_DRAWINST, PX_DRAWIINST, PX_MAP_DISCARD, PX_MAP_NOOVER, PX_MAP_OTHER, PX_MAP_CB, PX_MAP_VB, PX_MAP_IB,
       PX_MAP_TEX, PX_UPD_CB, PX_UPD_OTHER, PX_VSCB, PX_PSCB, PX_OMRT, PX_CLEARRT, PX_CLEARDS, PX_COPY, PX_COPYREG,
       PX_DISPATCH, PX_EXEC, PX_RESOLVE, PX_GENMIPS, PX_GSCB, PX_N };
static const char *px_names[PX_N] = { "Draw", "DrawIndexed", "DrawInst", "DrawIdxInst", "Map DISCARD", "Map NO_OVERWRITE",
  "Map other", "  map: constant buf", "  map: vertex buf", "  map: index buf", "  map: texture", "UpdateSubresource CB",
  "UpdateSubresource other", "VSSetConstantBuffers", "PSSetConstantBuffers", "OMSetRenderTargets", "ClearRTV", "ClearDSV",
  "CopyResource", "CopySubresourceRegion", "Dispatch", "ExecuteCommandList", "ResolveSubresource", "GenerateMips", "GSSetCB" };
static volatile LONG64 px_cnt[PX_N]; static volatile LONG64 px_bytes[PX_N]; static LONG px_frames;
static DWORD px_main_tid;
static LONG px_other_thread;
#define PXV(idx, ret, name, params, args) \
  typedef ret (STDMETHODCALLTYPE *pf_px_##name) params; enum { ix_px_##name = idx }; \
  static ret STDMETHODCALLTYPE h_px_##name params
#define PXO(name) CWF(c, ix_px_##name, pf_px_##name)
static UINT px_bind(ID3D11Resource *r, UINT *bytes) {
  D3D11_RESOURCE_DIMENSION d; r->lpVtbl->GetType(r, &d);
  if (d == D3D11_RESOURCE_DIMENSION_BUFFER) { D3D11_BUFFER_DESC bd; ((ID3D11Buffer *)r)->lpVtbl->GetDesc((ID3D11Buffer *)r, &bd); *bytes = bd.ByteWidth; return bd.BindFlags; }
  *bytes = 0; return 0x80000000u;
}
static void px_tid(void) { if (GetCurrentThreadId() != px_main_tid) InterlockedIncrement(&px_other_thread); }
PXV(13, void, Draw, (ID3D11DeviceContext *c, UINT n, UINT s), (c, n, s)) { InterlockedIncrement64(&px_cnt[PX_DRAW]); px_tid(); PXO(Draw)(CWI(c), n, s); }
PXV(12, void, DrawIndexed, (ID3D11DeviceContext *c, UINT n, UINT s, INT b), (c, n, s, b)) { InterlockedIncrement64(&px_cnt[PX_DRAWI]); px_tid(); PXO(DrawIndexed)(CWI(c), n, s, b); }
PXV(21, void, DrawInstanced, (ID3D11DeviceContext *c, UINT a, UINT b, UINT d, UINT e), (c, a, b, d, e)) { InterlockedIncrement64(&px_cnt[PX_DRAWINST]); PXO(DrawInstanced)(CWI(c), a, b, d, e); }
PXV(20, void, DrawIndexedInstanced, (ID3D11DeviceContext *c, UINT a, UINT b, UINT d, INT e, UINT f), (c, a, b, d, e, f)) { InterlockedIncrement64(&px_cnt[PX_DRAWIINST]); PXO(DrawIndexedInstanced)(CWI(c), a, b, d, e, f); }
PXV(14, HRESULT, Map, (ID3D11DeviceContext *c, ID3D11Resource *r, UINT sub, D3D11_MAP t, UINT fl, D3D11_MAPPED_SUBRESOURCE *m), (c, r, sub, t, fl, m)) {
  UINT bytes; UINT bind = px_bind(r, &bytes);
  int k = t == D3D11_MAP_WRITE_DISCARD ? PX_MAP_DISCARD : t == D3D11_MAP_WRITE_NO_OVERWRITE ? PX_MAP_NOOVER : PX_MAP_OTHER;
  InterlockedIncrement64(&px_cnt[k]); InterlockedAdd64(&px_bytes[k], bytes);
  int b = bind == 0x80000000u ? PX_MAP_TEX : (bind & D3D11_BIND_CONSTANT_BUFFER) ? PX_MAP_CB : (bind & D3D11_BIND_VERTEX_BUFFER) ? PX_MAP_VB : (bind & D3D11_BIND_INDEX_BUFFER) ? PX_MAP_IB : PX_MAP_TEX;
  InterlockedIncrement64(&px_cnt[b]); InterlockedAdd64(&px_bytes[b], bytes);
  return PXO(Map)(CWI(c), r, sub, t, fl, m);
}
PXV(48, void, UpdateSubresource, (ID3D11DeviceContext *c, ID3D11Resource *r, UINT sub, const D3D11_BOX *bx, const void *d, UINT rp, UINT dp), (c, r, sub, bx, d, rp, dp)) {
  UINT bytes; UINT bind = px_bind(r, &bytes); int k = (bind != 0x80000000u && (bind & D3D11_BIND_CONSTANT_BUFFER)) ? PX_UPD_CB : PX_UPD_OTHER;
  InterlockedIncrement64(&px_cnt[k]); InterlockedAdd64(&px_bytes[k], bytes);
  PXO(UpdateSubresource)(CWI(c), r, sub, bx, d, rp, dp);
}
PXV(7, void, VSSetConstantBuffers, (ID3D11DeviceContext *c, UINT s, UINT n, ID3D11Buffer *const *b), (c, s, n, b)) { InterlockedIncrement64(&px_cnt[PX_VSCB]); PXO(VSSetConstantBuffers)(CWI(c), s, n, b); }
PXV(16, void, PSSetConstantBuffers, (ID3D11DeviceContext *c, UINT s, UINT n, ID3D11Buffer *const *b), (c, s, n, b)) { InterlockedIncrement64(&px_cnt[PX_PSCB]); PXO(PSSetConstantBuffers)(CWI(c), s, n, b); }
PXV(22, void, GSSetConstantBuffers, (ID3D11DeviceContext *c, UINT s, UINT n, ID3D11Buffer *const *b), (c, s, n, b)) { InterlockedIncrement64(&px_cnt[PX_GSCB]); PXO(GSSetConstantBuffers)(CWI(c), s, n, b); }
PXV(33, void, OMSetRenderTargets, (ID3D11DeviceContext *c, UINT n, ID3D11RenderTargetView *const *v, ID3D11DepthStencilView *ds), (c, n, v, ds)) { InterlockedIncrement64(&px_cnt[PX_OMRT]); PXO(OMSetRenderTargets)(CWI(c), n, v, ds); }
PXV(50, void, ClearRenderTargetView, (ID3D11DeviceContext *c, ID3D11RenderTargetView *v, const FLOAT col[4]), (c, v, col)) { InterlockedIncrement64(&px_cnt[PX_CLEARRT]); PXO(ClearRenderTargetView)(CWI(c), v, col); }
PXV(53, void, ClearDepthStencilView, (ID3D11DeviceContext *c, ID3D11DepthStencilView *v, UINT f, FLOAT d, UINT8 s), (c, v, f, d, s)) { InterlockedIncrement64(&px_cnt[PX_CLEARDS]); PXO(ClearDepthStencilView)(CWI(c), v, f, d, s); }
PXV(47, void, CopyResource, (ID3D11DeviceContext *c, ID3D11Resource *a, ID3D11Resource *b), (c, a, b)) { InterlockedIncrement64(&px_cnt[PX_COPY]); PXO(CopyResource)(CWI(c), a, b); }
PXV(46, void, CopySubresourceRegion, (ID3D11DeviceContext *c, ID3D11Resource *a, UINT s, UINT x, UINT y, UINT z, ID3D11Resource *b, UINT s2, const D3D11_BOX *bx), (c, a, s, x, y, z, b, s2, bx)) { InterlockedIncrement64(&px_cnt[PX_COPYREG]); PXO(CopySubresourceRegion)(CWI(c), a, s, x, y, z, b, s2, bx); }
PXV(41, void, Dispatch, (ID3D11DeviceContext *c, UINT x, UINT y, UINT z), (c, x, y, z)) { InterlockedIncrement64(&px_cnt[PX_DISPATCH]); PXO(Dispatch)(CWI(c), x, y, z); }
PXV(58, void, ExecuteCommandList, (ID3D11DeviceContext *c, ID3D11CommandList *l, BOOL r), (c, l, r)) { InterlockedIncrement64(&px_cnt[PX_EXEC]); PXO(ExecuteCommandList)(CWI(c), l, r); }
PXV(57, void, ResolveSubresource, (ID3D11DeviceContext *c, ID3D11Resource *a, UINT s, ID3D11Resource *b, UINT s2, DXGI_FORMAT f), (c, a, s, b, s2, f)) { InterlockedIncrement64(&px_cnt[PX_RESOLVE]); PXO(ResolveSubresource)(CWI(c), a, s, b, s2, f); }
PXV(54, void, GenerateMips, (ID3D11DeviceContext *c, ID3D11ShaderResourceView *v), (c, v)) { InterlockedIncrement64(&px_cnt[PX_GENMIPS]); PXO(GenerateMips)(CWI(c), v); }

static int px_installed; static ID3D11DeviceContext *px_ctx;
static void px_install(ID3D11DeviceContext *ctx) {
  if (px_installed || !ctx) return; px_installed = 1; px_main_tid = GetCurrentThreadId(); px_ctx = ctx;
#define PXH(i, n) cw_set(i, (void *)h_px_##n)
  PXH(13, Draw); PXH(12, DrawIndexed); PXH(21, DrawInstanced); PXH(20, DrawIndexedInstanced); PXH(14, Map); PXH(48, UpdateSubresource);
  PXH(7, VSSetConstantBuffers); PXH(16, PSSetConstantBuffers); PXH(22, GSSetConstantBuffers); PXH(33, OMSetRenderTargets);
  PXH(50, ClearRenderTargetView); PXH(53, ClearDepthStencilView); PXH(47, CopyResource); PXH(46, CopySubresourceRegion);
  PXH(41, Dispatch); PXH(58, ExecuteCommandList); PXH(57, ResolveSubresource); PXH(54, GenerateMips);
  slog("probe: intercepts installed in the context wrapper");
}
static void px_frame(void) {   // called from Present
  if (!px_installed) return;
  if (++px_frames < 300) return;
  char line[2048]; int o = sprintf_s(line, sizeof line, "d3d11 per frame (%ld frames):", px_frames);
  for (int i = 0; i < PX_N; i++) {
    LONG64 n = InterlockedExchange64(&px_cnt[i], 0), b = InterlockedExchange64(&px_bytes[i], 0);
    if (n) o += sprintf_s(line + o, sizeof line - o, " | %s %.1f%s", px_names[i], (double)n / px_frames,
                          b ? "" : ""), (b ? (o += sprintf_s(line + o, sizeof line - o, " (%.0f KB)", b / 1024.0 / px_frames)) : 0);
  }
  slog("%s | calls from other threads %ld", line, InterlockedExchange(&px_other_thread, 0));
  { char cl[4096]; int q = 0; for (int i = 0; i < 256; i++) { long long n = InterlockedExchange64(&cw_cnt[i], 0);
      if (n) q += sprintf_s(cl + q, sizeof cl - q, " %d:%.1f", i, (double)n / px_frames); }
    slog("context census (slot:calls per frame, forwarded methods only):%s", cl); }
  px_frames = 0;
}
