// ctxwrap.c -- a wrapper object for the game's immediate D3D11 context. The D3D11 runtime keeps (and rewrites) a
// per-object function table inside the context, so patching that table does not stick. The game is handed this
// wrapper instead: every method forwards to the real context through a generated thunk; methods we need to see are
// replaced by typed C functions in the wrapper's own table.
#include "ctxwrap_thunks.inc"
typedef struct { void **vt; ID3D11DeviceContext *inner; } CtxWrap;
static CtxWrap g_cw; static void *g_cw_vt[256];
#define CWI(c) (((CtxWrap *)(c))->inner)
#define CWF(c, idx, T) ((T)((*(void ***)CWI(c))[idx]))

static HRESULT STDMETHODCALLTYPE cw_QI(ID3D11DeviceContext *c, REFIID r, void **o) {
  HRESULT hr = CWF(c, 0, HRESULT (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, REFIID, void **))(CWI(c), r, o);
  if (SUCCEEDED(hr) && o && *o == (void *)CWI(c)) *o = c;   // same object (ID3D11DeviceContext1..4, IUnknown): keep the wrapper
  return hr;
}
static ID3D11DeviceContext *cw_wrap(ID3D11DeviceContext *inner) {
  if (!inner) return inner;
  if (g_cw.inner == inner) return (ID3D11DeviceContext *)&g_cw;
  if (g_cw.inner) return inner;                              // only the first (immediate) context is wrapped
  for (int i = 0; i < 256; i++) if (!g_cw_vt[i]) g_cw_vt[i] = cw_thunks[i];
  g_cw_vt[0] = (void *)cw_QI;
  g_cw.vt = g_cw_vt; g_cw.inner = inner;
  return (ID3D11DeviceContext *)&g_cw;
}
// install a typed intercept (call before or after wrapping)
static void cw_set(int idx, void *fn) { for (int i = 0; i < 256; i++) if (!g_cw_vt[i]) g_cw_vt[i] = cw_thunks[i]; g_cw_vt[idx] = fn; }

// ID3D11Device::GetImmediateContext (slot 40) hands out the wrapper too
static void (STDMETHODCALLTYPE *o_GetImmCtx)(ID3D11Device *, ID3D11DeviceContext **);
static void STDMETHODCALLTYPE h_GetImmCtx(ID3D11Device *d, ID3D11DeviceContext **pp) {
  o_GetImmCtx(d, pp);
  if (pp && *pp && *pp == g_cw.inner) *pp = (ID3D11DeviceContext *)&g_cw;
}
