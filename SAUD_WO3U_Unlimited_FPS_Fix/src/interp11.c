// interp11.c -- native in-between frames for a D3D11 game whose logic advances once per frame.
// Every call the game makes on its immediate context between two Presents is recorded (through the context wrapper).
// Buffer writes (Map WRITE_DISCARD / NO_OVERWRITE, UpdateSubresource) go through CPU shadow memory and are kept.
// At Present(N) the recorded frame is executed a second time from its start state, with every constant-buffer write
// blended between frame N-1 and N (t = 0.5): an engine-rendered in-between frame I. I is presented, then N.
// Game logic is untouched (one update per real frame), so game speed does not change.
// The in-between frame is counted and logged apart from native frames.

// ---------------------------------------------------------------------------------------------------------------
// recorded command stream
typedef struct { unsigned short slot, nobj; unsigned int xoff, xlen; ULONG_PTR a[10]; } IpCmd;
typedef struct {
  IpCmd *cmd; size_t ncmd, capcmd;
  unsigned char *x; size_t nx, capx;          // copied arrays / upload data
  IUnknown **obj; size_t nobj, capobj;         // AddRef'd COM objects (released after the frame is done)
} IpFrame;
static IpFrame ip_fr[2]; static int ip_cur;    // ip_fr[ip_cur] = recording, the other = previous frame
static int ip_on, ip_ready, ip_rec = 1, ip_overflow;
// 1.4.1: VSync is only honoured up to 120 fps. Above that (144 / 240 / unlimited) frames are presented with sync interval 0
// (tearing allowed), so the display refresh no longer caps the frame rate. Before the in-between engine is running the
// setting stays as chosen (no generated frames yet, so nothing is lost).
static int eff_vsync(void) { return cfg_vsync && !((cfg_fps > 120 || cfg_fps == 0) && ip_on); }
static CRITICAL_SECTION ip_cs;
static void *ip_grow(void *p, size_t *cap, size_t need, size_t el) {
  if (need <= *cap) return p; size_t nc = *cap ? *cap : 1024; while (nc < need) nc *= 2;
  void *q = realloc(p, nc * el); if (!q) { ip_overflow = 1; return p; } *cap = nc; return q;
}
static IpCmd *ip_new(int slot) {
  IpFrame *f = &ip_fr[ip_cur];
  f->cmd = (IpCmd *)ip_grow(f->cmd, &f->capcmd, f->ncmd + 1, sizeof(IpCmd)); if (ip_overflow) return NULL;
  IpCmd *c = &f->cmd[f->ncmd++]; memset(c, 0, sizeof *c); c->slot = (unsigned short)slot; return c;
}
static unsigned int ip_copy(const void *src, size_t n) {   // returns offset into the frame's byte arena
  IpFrame *f = &ip_fr[ip_cur];
  size_t al = (f->nx + 15) & ~(size_t)15;
  f->x = (unsigned char *)ip_grow(f->x, &f->capx, al + n, 1); if (ip_overflow) return 0;
  if (src) memcpy(f->x + al, src, n); else memset(f->x + al, 0, n);
  f->nx = al + n; return (unsigned int)al;
}
static void ip_ref(void *o) {
  if (!o) return; IpFrame *f = &ip_fr[ip_cur];
  f->obj = (IUnknown **)ip_grow(f->obj, &f->capobj, f->nobj + 1, sizeof(void *)); if (ip_overflow) return;
  ((IUnknown *)o)->lpVtbl->AddRef((IUnknown *)o); f->obj[f->nobj++] = (IUnknown *)o;
}
static void ip_refs(void *const *a, UINT n) { if (a) for (UINT i = 0; i < n; i++) ip_ref(a[i]); }
static void ip_reset(IpFrame *f) {
  for (size_t i = 0; i < f->nobj; i++) f->obj[i]->lpVtbl->Release(f->obj[i]);
  f->ncmd = f->nx = f->nobj = 0;
}

// ---------------------------------------------------------------------------------------------------------------
// buffer shadows: the game writes into CPU memory we own; Unmap copies it to the real mapping and records it
typedef struct { ID3D11Buffer *buf; unsigned char *sh; UINT size, bind; void *real; int mapped; } IpShadow;
#define IP_NSH 4096
static IpShadow ip_sh[IP_NSH];
static IpShadow *ip_shadow(ID3D11Resource *r, int create) {
  size_t h = ((ULONG_PTR)r >> 4) % IP_NSH;
  for (int k = 0; k < IP_NSH; k++) {
    IpShadow *s = &ip_sh[(h + k) % IP_NSH];
    if (s->buf == (ID3D11Buffer *)r) return s;
    if (!s->buf) {
      if (!create) return NULL;
      D3D11_BUFFER_DESC bd; ((ID3D11Buffer *)r)->lpVtbl->GetDesc((ID3D11Buffer *)r, &bd);
      s->sh = (unsigned char *)calloc(1, bd.ByteWidth); if (!s->sh) return NULL;
      s->buf = (ID3D11Buffer *)r; s->size = bd.ByteWidth; s->bind = bd.BindFlags;
      ((IUnknown *)r)->lpVtbl->AddRef((IUnknown *)r);   // keep the key alive (pointer reuse would mix shadows)
      return s;
    }
  }
  return NULL;
}
static int ip_is_buffer(ID3D11Resource *r) { D3D11_RESOURCE_DIMENSION d; r->lpVtbl->GetType(r, &d); return d == D3D11_RESOURCE_DIMENSION_BUFFER; }

// pseudo slots for recorded uploads
enum { IPS_UPLOAD = 1000 };   // a[0]=buffer a[1]=size a[2]=bind ; data at xoff

// ---------------------------------------------------------------------------------------------------------------
// typed intercepts (record, then forward)
#define IPF(c, idx, T) CWF(c, idx, T)
#define REC(slot) IpCmd *k = ip_rec ? ip_new(slot) : NULL
typedef void (STDMETHODCALLTYPE *pf_arr)(ID3D11DeviceContext *, UINT, UINT, void *const *);
#define IP_ARR(slot) static void STDMETHODCALLTYPE ip_arr_##slot(ID3D11DeviceContext *c, UINT s, UINT n, void *const *p) { \
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(slot); if (k) { k->a[0] = s; k->a[1] = n; if (p && n) { k->xoff = ip_copy(p, n * sizeof(void *)); k->xlen = n * sizeof(void *); ip_refs(p, n); } } LeaveCriticalSection(&ip_cs); } \
  IPF(c, slot, pf_arr)(CWI(c), s, n, p); }
IP_ARR(7) IP_ARR(8) IP_ARR(10) IP_ARR(16) IP_ARR(22) IP_ARR(25) IP_ARR(26) IP_ARR(31) IP_ARR(32)
IP_ARR(59) IP_ARR(61) IP_ARR(62) IP_ARR(63) IP_ARR(65) IP_ARR(66) IP_ARR(67) IP_ARR(70) IP_ARR(71)
typedef void (STDMETHODCALLTYPE *pf_shader)(ID3D11DeviceContext *, void *, void *const *, UINT);
#define IP_SHADER(slot) static void STDMETHODCALLTYPE ip_sh_##slot(ID3D11DeviceContext *c, void *sh, void *const *ci, UINT n) { \
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(slot); if (k) { k->a[0] = (ULONG_PTR)sh; ip_ref(sh); k->a[1] = n; if (ci && n) { k->xoff = ip_copy(ci, n * sizeof(void *)); k->xlen = n * sizeof(void *); ip_refs(ci, n); } } LeaveCriticalSection(&ip_cs); } \
  IPF(c, slot, pf_shader)(CWI(c), sh, ci, n); }
IP_SHADER(9) IP_SHADER(11) IP_SHADER(23) IP_SHADER(60) IP_SHADER(64) IP_SHADER(69)
// one COM object (+ optional scalars)
typedef void (STDMETHODCALLTYPE *pf_o)(ID3D11DeviceContext *, void *);
#define IP_O(slot) static void STDMETHODCALLTYPE ip_o_##slot(ID3D11DeviceContext *c, void *o) { \
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(slot); if (k) { k->a[0] = (ULONG_PTR)o; ip_ref(o); } LeaveCriticalSection(&ip_cs); } IPF(c, slot, pf_o)(CWI(c), o); }
IP_O(17) IP_O(43) IP_O(54)
static void STDMETHODCALLTYPE ip_topo(ID3D11DeviceContext *c, D3D11_PRIMITIVE_TOPOLOGY t) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(24); if (k) k->a[0] = t; LeaveCriticalSection(&ip_cs); }
  IPF(c, 24, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, D3D11_PRIMITIVE_TOPOLOGY))(CWI(c), t); }
static void STDMETHODCALLTYPE ip_draw(ID3D11DeviceContext *c, UINT n, UINT s) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(13); if (k) { k->a[0] = n; k->a[1] = s; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 13, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, UINT))(CWI(c), n, s); }
static void STDMETHODCALLTYPE ip_drawi(ID3D11DeviceContext *c, UINT n, UINT s, INT b) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(12); if (k) { k->a[0] = n; k->a[1] = s; k->a[2] = (ULONG_PTR)(LONG_PTR)b; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 12, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, UINT, INT))(CWI(c), n, s, b); }
static void STDMETHODCALLTYPE ip_drawii(ID3D11DeviceContext *c, UINT a, UINT b, UINT d, INT e, UINT f) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(20); if (k) { k->a[0] = a; k->a[1] = b; k->a[2] = d; k->a[3] = (ULONG_PTR)(LONG_PTR)e; k->a[4] = f; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 20, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, UINT, UINT, INT, UINT))(CWI(c), a, b, d, e, f); }
static void STDMETHODCALLTYPE ip_drawin(ID3D11DeviceContext *c, UINT a, UINT b, UINT d, UINT e) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(21); if (k) { k->a[0] = a; k->a[1] = b; k->a[2] = d; k->a[3] = e; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 21, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, UINT, UINT, UINT))(CWI(c), a, b, d, e); }
static void STDMETHODCALLTYPE ip_vbs(ID3D11DeviceContext *c, UINT s, UINT n, ID3D11Buffer *const *b, const UINT *st, const UINT *of) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(18); if (k && n) { k->a[0] = s; k->a[1] = n; k->xoff = ip_copy(NULL, n * (sizeof(void *) + 8)); k->xlen = n * (sizeof(void *) + 8);
      unsigned char *x = ip_fr[ip_cur].x + k->xoff; for (UINT i = 0; i < n; i++) { ((void **)x)[i] = b ? b[i] : NULL; ((UINT *)(x + n * sizeof(void *)))[i] = st ? st[i] : 0; ((UINT *)(x + n * (sizeof(void *) + 4)))[i] = of ? of[i] : 0; }
      if (b) ip_refs((void *const *)b, n); } LeaveCriticalSection(&ip_cs); }
  IPF(c, 18, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, UINT, ID3D11Buffer *const *, const UINT *, const UINT *))(CWI(c), s, n, b, st, of); }
static void STDMETHODCALLTYPE ip_ib(ID3D11DeviceContext *c, ID3D11Buffer *b, DXGI_FORMAT f, UINT o) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(19); if (k) { k->a[0] = (ULONG_PTR)b; ip_ref(b); k->a[1] = f; k->a[2] = o; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 19, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11Buffer *, DXGI_FORMAT, UINT))(CWI(c), b, f, o); }
static void STDMETHODCALLTYPE ip_pred(ID3D11DeviceContext *c, ID3D11Predicate *p, BOOL v) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(30); if (k) { k->a[0] = (ULONG_PTR)p; ip_ref(p); k->a[1] = v; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 30, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11Predicate *, BOOL))(CWI(c), p, v); }
static void STDMETHODCALLTYPE ip_omrt(ID3D11DeviceContext *c, UINT n, ID3D11RenderTargetView *const *v, ID3D11DepthStencilView *ds) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(33); if (k) { k->a[0] = n; k->a[1] = (ULONG_PTR)ds; ip_ref(ds); if (v && n && n <= 8) { k->xoff = ip_copy(v, n * sizeof(void *)); k->xlen = n * sizeof(void *); ip_refs((void *const *)v, n); } } LeaveCriticalSection(&ip_cs); }
  IPF(c, 33, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, ID3D11RenderTargetView *const *, ID3D11DepthStencilView *))(CWI(c), n, v, ds); }
static void STDMETHODCALLTYPE ip_omrtuav(ID3D11DeviceContext *c, UINT n, ID3D11RenderTargetView *const *v, ID3D11DepthStencilView *ds, UINT us, UINT un, ID3D11UnorderedAccessView *const *u, const UINT *ic) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(34); if (k) { k->a[0] = n; k->a[1] = (ULONG_PTR)ds; k->a[2] = us; k->a[3] = un; ip_ref(ds);
      UINT nr = (n <= 8) ? n : 0, nu = (un <= 8) ? un : 0; k->a[4] = nr; k->a[5] = nu;
      k->xoff = ip_copy(NULL, 8 * (nr + nu) + 4 * nu + 8); k->xlen = 8 * (nr + nu) + 4 * nu;
      unsigned char *x = ip_fr[ip_cur].x + k->xoff;
      for (UINT i = 0; i < nr; i++) { ((void **)x)[i] = v ? v[i] : NULL; } for (UINT i = 0; i < nu; i++) { ((void **)x)[nr + i] = u ? u[i] : NULL; ((UINT *)(x + 8 * (nr + nu)))[i] = ic ? ic[i] : (UINT)-1; }
      if (v) ip_refs((void *const *)v, nr); if (u) ip_refs((void *const *)u, nu); } LeaveCriticalSection(&ip_cs); }
  IPF(c, 34, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, ID3D11RenderTargetView *const *, ID3D11DepthStencilView *, UINT, UINT, ID3D11UnorderedAccessView *const *, const UINT *))(CWI(c), n, v, ds, us, un, u, ic); }
static void STDMETHODCALLTYPE ip_blend(ID3D11DeviceContext *c, ID3D11BlendState *b, const FLOAT f[4], UINT m) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(35); if (k) { k->a[0] = (ULONG_PTR)b; ip_ref(b); k->a[1] = m; k->a[2] = f != NULL; if (f) { k->xoff = ip_copy(f, 16); k->xlen = 16; } } LeaveCriticalSection(&ip_cs); }
  IPF(c, 35, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11BlendState *, const FLOAT *, UINT))(CWI(c), b, f, m); }
static void STDMETHODCALLTYPE ip_dss(ID3D11DeviceContext *c, ID3D11DepthStencilState *d, UINT r) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(36); if (k) { k->a[0] = (ULONG_PTR)d; ip_ref(d); k->a[1] = r; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 36, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11DepthStencilState *, UINT))(CWI(c), d, r); }
static void STDMETHODCALLTYPE ip_so(ID3D11DeviceContext *c, UINT n, ID3D11Buffer *const *b, const UINT *o) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(37); if (k) { k->a[0] = n; if (n && n <= 4) { k->xoff = ip_copy(NULL, n * 12); k->xlen = n * 12; unsigned char *x = ip_fr[ip_cur].x + k->xoff;
      for (UINT i = 0; i < n; i++) { ((void **)x)[i] = b ? b[i] : NULL; ((UINT *)(x + n * 8))[i] = o ? o[i] : 0; } if (b) ip_refs((void *const *)b, n); } } LeaveCriticalSection(&ip_cs); }
  IPF(c, 37, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, ID3D11Buffer *const *, const UINT *))(CWI(c), n, b, o); }
static void STDMETHODCALLTYPE ip_disp(ID3D11DeviceContext *c, UINT x, UINT y, UINT z) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(41); if (k) { k->a[0] = x; k->a[1] = y; k->a[2] = z; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 41, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, UINT, UINT))(CWI(c), x, y, z); }
static void STDMETHODCALLTYPE ip_vp(ID3D11DeviceContext *c, UINT n, const D3D11_VIEWPORT *v) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(44); if (k) { k->a[0] = n; if (v && n) { k->xoff = ip_copy(v, n * sizeof *v); k->xlen = n * sizeof *v; } } LeaveCriticalSection(&ip_cs); }
  IPF(c, 44, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, const D3D11_VIEWPORT *))(CWI(c), n, v); }
static void STDMETHODCALLTYPE ip_sc(ID3D11DeviceContext *c, UINT n, const D3D11_RECT *r) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(45); if (k) { k->a[0] = n; if (r && n) { k->xoff = ip_copy(r, n * sizeof *r); k->xlen = n * sizeof *r; } } LeaveCriticalSection(&ip_cs); }
  IPF(c, 45, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, const D3D11_RECT *))(CWI(c), n, r); }
static void STDMETHODCALLTYPE ip_copyreg(ID3D11DeviceContext *c, ID3D11Resource *d, UINT ds, UINT x, UINT y, UINT z, ID3D11Resource *s, UINT ss, const D3D11_BOX *b) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(46); if (k) { k->a[0] = (ULONG_PTR)d; k->a[1] = ds; k->a[2] = x; k->a[3] = y; k->a[4] = z; k->a[5] = (ULONG_PTR)s; k->a[6] = ss; ip_ref(d); ip_ref(s);
      if (b) { k->xoff = ip_copy(b, sizeof *b); k->xlen = sizeof *b; } } LeaveCriticalSection(&ip_cs); }
  IPF(c, 46, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11Resource *, UINT, UINT, UINT, UINT, ID3D11Resource *, UINT, const D3D11_BOX *))(CWI(c), d, ds, x, y, z, s, ss, b); }
static void STDMETHODCALLTYPE ip_copy_(ID3D11DeviceContext *c, ID3D11Resource *d, ID3D11Resource *s) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(47); if (k) { k->a[0] = (ULONG_PTR)d; k->a[1] = (ULONG_PTR)s; ip_ref(d); ip_ref(s); } LeaveCriticalSection(&ip_cs); }
  IPF(c, 47, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11Resource *, ID3D11Resource *))(CWI(c), d, s); }
static void STDMETHODCALLTYPE ip_clrt(ID3D11DeviceContext *c, ID3D11RenderTargetView *v, const FLOAT col[4]) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(50); if (k) { k->a[0] = (ULONG_PTR)v; ip_ref(v); k->xoff = ip_copy(col, 16); k->xlen = 16; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 50, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11RenderTargetView *, const FLOAT *))(CWI(c), v, col); }
static void STDMETHODCALLTYPE ip_clds(ID3D11DeviceContext *c, ID3D11DepthStencilView *v, UINT f, FLOAT d, UINT8 s) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(53); if (k) { k->a[0] = (ULONG_PTR)v; ip_ref(v); k->a[1] = f; memcpy(&k->a[2], &d, 4); k->a[3] = s; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 53, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11DepthStencilView *, UINT, FLOAT, UINT8))(CWI(c), v, f, d, s); }
static void STDMETHODCALLTYPE ip_resolve(ID3D11DeviceContext *c, ID3D11Resource *d, UINT ds, ID3D11Resource *s, UINT ss, DXGI_FORMAT f) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(57); if (k) { k->a[0] = (ULONG_PTR)d; k->a[1] = ds; k->a[2] = (ULONG_PTR)s; k->a[3] = ss; k->a[4] = f; ip_ref(d); ip_ref(s); } LeaveCriticalSection(&ip_cs); }
  IPF(c, 57, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11Resource *, UINT, ID3D11Resource *, UINT, DXGI_FORMAT))(CWI(c), d, ds, s, ss, f); }
static void STDMETHODCALLTYPE ip_exec(ID3D11DeviceContext *c, ID3D11CommandList *l, BOOL r) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(58); if (k) { k->a[0] = (ULONG_PTR)l; ip_ref(l); k->a[1] = r; } LeaveCriticalSection(&ip_cs); }
  IPF(c, 58, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11CommandList *, BOOL))(CWI(c), l, r); }
static void STDMETHODCALLTYPE ip_csuav(ID3D11DeviceContext *c, UINT s, UINT n, ID3D11UnorderedAccessView *const *u, const UINT *ic) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(68); if (k && n && n <= 8) { k->a[0] = s; k->a[1] = n; k->xoff = ip_copy(NULL, n * 12); k->xlen = n * 12; unsigned char *x = ip_fr[ip_cur].x + k->xoff;
      for (UINT i = 0; i < n; i++) { ((void **)x)[i] = u ? u[i] : NULL; ((UINT *)(x + n * 8))[i] = ic ? ic[i] : (UINT)-1; } if (u) ip_refs((void *const *)u, n); } LeaveCriticalSection(&ip_cs); }
  IPF(c, 68, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, UINT, UINT, ID3D11UnorderedAccessView *const *, const UINT *))(CWI(c), s, n, u, ic); }
static void STDMETHODCALLTYPE ip_clearstate(ID3D11DeviceContext *c) {
  if (ip_rec) { EnterCriticalSection(&ip_cs); REC(110); LeaveCriticalSection(&ip_cs); }
  IPF(c, 110, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *))(CWI(c)); }

// Map / Unmap / UpdateSubresource: buffers go through shadows; every upload is recorded with its data
typedef HRESULT (STDMETHODCALLTYPE *pf_map)(ID3D11DeviceContext *, ID3D11Resource *, UINT, D3D11_MAP, UINT, D3D11_MAPPED_SUBRESOURCE *);
typedef void (STDMETHODCALLTYPE *pf_unmap)(ID3D11DeviceContext *, ID3D11Resource *, UINT);
static HRESULT STDMETHODCALLTYPE ip_map(ID3D11DeviceContext *c, ID3D11Resource *r, UINT sub, D3D11_MAP t, UINT fl, D3D11_MAPPED_SUBRESOURCE *m) {
  HRESULT hr = IPF(c, 14, pf_map)(CWI(c), r, sub, t, fl, m);
  if (SUCCEEDED(hr) && m && (t == D3D11_MAP_WRITE_DISCARD || t == D3D11_MAP_WRITE_NO_OVERWRITE) && ip_is_buffer(r)) {
    EnterCriticalSection(&ip_cs);
    IpShadow *s = ip_shadow(r, 1);
    if (s) { s->real = m->pData; s->mapped = 1; m->pData = s->sh; }
    LeaveCriticalSection(&ip_cs);
  }
  return hr;
}
static void STDMETHODCALLTYPE ip_unmap(ID3D11DeviceContext *c, ID3D11Resource *r, UINT sub) {
  EnterCriticalSection(&ip_cs);
  IpShadow *s = ip_shadow(r, 0);
  if (s && s->mapped) {
    memcpy(s->real, s->sh, s->size); s->mapped = 0;   // shadow -> driver memory (sequential write)
    if (ip_rec) { REC(IPS_UPLOAD); if (k) { k->a[0] = (ULONG_PTR)r; ip_ref(r); k->a[1] = s->size; k->a[2] = s->bind; k->xoff = ip_copy(s->sh, s->size); k->xlen = s->size; } }
  }
  LeaveCriticalSection(&ip_cs);
  IPF(c, 15, pf_unmap)(CWI(c), r, sub);
}
static void STDMETHODCALLTYPE ip_update(ID3D11DeviceContext *c, ID3D11Resource *r, UINT sub, const D3D11_BOX *b, const void *d, UINT rp, UINT dp) {
  if (ip_rec && d && ip_is_buffer(r)) {
    EnterCriticalSection(&ip_cs);
    D3D11_BUFFER_DESC bd; ((ID3D11Buffer *)r)->lpVtbl->GetDesc((ID3D11Buffer *)r, &bd);
    UINT off = b ? b->left : 0, n = b ? b->right - b->left : bd.ByteWidth;
    REC(48); if (k) { k->a[0] = (ULONG_PTR)r; ip_ref(r); k->a[1] = off; k->a[2] = n; k->a[3] = b != NULL; k->a[4] = bd.BindFlags; k->xoff = ip_copy(d, n); k->xlen = n; }
    LeaveCriticalSection(&ip_cs);
  }
  IPF(c, 48, void (STDMETHODCALLTYPE *)(ID3D11DeviceContext *, ID3D11Resource *, UINT, const D3D11_BOX *, const void *, UINT, UINT))(CWI(c), r, sub, b, d, rp, dp);
}

static void ip_install(void) {
  InitializeCriticalSection(&ip_cs);
  int arr[] = {7, 8, 10, 16, 22, 25, 26, 31, 32, 59, 61, 62, 63, 65, 66, 67, 70, 71};
  void *arrf[] = {ip_arr_7, ip_arr_8, ip_arr_10, ip_arr_16, ip_arr_22, ip_arr_25, ip_arr_26, ip_arr_31, ip_arr_32, ip_arr_59, ip_arr_61, ip_arr_62, ip_arr_63, ip_arr_65, ip_arr_66, ip_arr_67, ip_arr_70, ip_arr_71};
  for (int i = 0; i < 18; i++) cw_set(arr[i], arrf[i]);
  cw_set(9, ip_sh_9); cw_set(11, ip_sh_11); cw_set(23, ip_sh_23); cw_set(60, ip_sh_60); cw_set(64, ip_sh_64); cw_set(69, ip_sh_69);
  cw_set(17, ip_o_17); cw_set(43, ip_o_43); cw_set(54, ip_o_54); cw_set(24, ip_topo);
  cw_set(13, ip_draw); cw_set(12, ip_drawi); cw_set(20, ip_drawii); cw_set(21, ip_drawin);
  cw_set(18, ip_vbs); cw_set(19, ip_ib); cw_set(30, ip_pred); cw_set(33, ip_omrt); cw_set(34, ip_omrtuav);
  cw_set(35, ip_blend); cw_set(36, ip_dss); cw_set(37, ip_so); cw_set(41, ip_disp); cw_set(44, ip_vp); cw_set(45, ip_sc);
  cw_set(46, ip_copyreg); cw_set(47, ip_copy_); cw_set(50, ip_clrt); cw_set(53, ip_clds); cw_set(57, ip_resolve);
  cw_set(58, ip_exec); cw_set(68, ip_csuav); cw_set(110, ip_clearstate);
  if (!GetPrivateProfileIntA("Dev", "IpNoMap", 0, g_ini)) { cw_set(14, ip_map); cw_set(15, ip_unmap); cw_set(48, ip_update); }
  if (GetPrivateProfileIntA("Dev", "IpNoRec", 0, g_ini)) { for (int i = 0; i < 256; i++) g_cw_vt[i] = cw_thunks[i]; g_cw_vt[0] = (void *)cw_QI; }
  ip_on = 1;
}

// ---------------------------------------------------------------------------------------------------------------
// replay with blended uploads
static float ip_blend1(float a, float b, float t) {
  if (a == b) return b;
  unsigned int ua, ub; memcpy(&ua, &a, 4); memcpy(&ub, &b, 4);
  unsigned int ea = (ua >> 23) & 0xFF, eb = (ub >> 23) & 0xFF;
  // not finite: take N's value
  if (ea == 0xFF || eb == 0xFF) return b;
  // integers / flags stored in constant buffers look like denormals (zero exponent, non-zero bits): take N's value.
  // A real 0.0 next to a normal float is just a value crossing zero and is blended.
  if ((ea == 0 && (ua & 0x7FFFFFFF)) || (eb == 0 && (ub & 0x7FFFFFFF))) return b;
  // No size limit on the change: this engine's matrices carry large translation terms (the camera term moves by
  // ~2000 per frame while the rotation terms move by ~0.03, and they cancel world coordinates of ~60000). Blending
  // one but not the other displaced every character by ~40% of the screen. Real jumps are caught per upload.
  return a + (b - a) * t;
}
static unsigned char *ip_blendbuf; static size_t ip_blendcap;
// 1.4.3: pairing of each upload with the previous frame's upload (and the whole-upload jump test) depends only on the two
// real frames, not on the in-between time t. It is worked out once per game frame (first in-between frame) and reused
// for the next ones; the result is identical, the hashing / candidate search / jump scan is not repeated.
typedef struct { unsigned int po; unsigned char jump; } IpMc;
static IpMc *ip_mc; static size_t ip_mccap; static int ip_cache_fill = 1, ip_cache_cut;
// 1.4.4: constant buffers bound to a geometry stage (VS / GS / HS / DS) in this frame or in its start state. Only those
// carry motion (camera / world matrices, bone palettes). A buffer used by the pixel shader only (UV offsets, texture-atlas
// rectangles, UV scroll, material / fog / lighting values) is never blended: the in-between frame uses frame N's values,
// exactly what the game itself draws. Blending them could show an atlas rectangle or UV offset half way between two
// values, i.e. a sliced / smeared texture on generated frames only. [FrameRate] BlendPixelShaderConstants=1 = old behaviour.
#define IP_GS 8192
static ULONG_PTR ip_gs_k[IP_GS]; static unsigned ip_gs_g[IP_GS], ip_gs_gen = 1; static int ip_ps_noblend = -1; static LONG64 ip_stat_psonly;
static unsigned ip_gs_h(ULONG_PTR p) { return (unsigned)(((p >> 4) * 2654435761u) >> 7) & (IP_GS - 1); }
static void ip_gs_add(ULONG_PTR p) { if (!p) return; unsigned h = ip_gs_h(p);
  for (int n = 0; n < IP_GS && ip_gs_g[h] == ip_gs_gen; n++) { if (ip_gs_k[h] == p) return; h = (h + 1) & (IP_GS - 1); }
  if (ip_gs_g[h] != ip_gs_gen) { ip_gs_k[h] = p; ip_gs_g[h] = ip_gs_gen; } }
static int ip_gs_has(ULONG_PTR p) { unsigned h = ip_gs_h(p);
  for (int n = 0; n < IP_GS && ip_gs_g[h] == ip_gs_gen; n++) { if (ip_gs_k[h] == p) return 1; h = (h + 1) & (IP_GS - 1); } return 0; }
static void ip_gs_build(IpFrame *f) {
  if (!++ip_gs_gen) { memset(ip_gs_g, 0, sizeof ip_gs_g); ip_gs_gen = 1; }
  for (size_t i = 0; i < f->ncmd; i++) { IpCmd *k = &f->cmd[i];
    if ((k->slot == 7 || k->slot == 22 || k->slot == 62 || k->slot == 66) && k->xlen) {
      void **v = (void **)(f->x + k->xoff); for (UINT j = 0; j < (UINT)k->a[1] && j < 14; j++) ip_gs_add((ULONG_PTR)v[j]); } }
}
// Matching constant uploads between frames. A buffer such as a per-object constant buffer is written hundreds of
// times per frame; the n-th write is a different object whenever the draw order changes. Each write is therefore
// keyed by the buffer, the draw that consumes it (shaders, index/vertex buffer, first texture, draw arguments) and the
// occurrence of that pair -- the same draw-signature idea that matches 96-98% of draws in the Strikeforce engine.
static unsigned long long ip_fnv(unsigned long long h, unsigned long long v) { h ^= v; h *= 1099511628211ull; return h; }
static int ip_is_draw(int s) { return s == 12 || s == 13 || s == 20 || s == 21; }
static unsigned long long *ip_keybuf; static size_t ip_keycap;
#define IP_HT 32768
static unsigned long long ip_ht_k[IP_HT]; static unsigned int ip_ht_v[IP_HT];
static void ip_keys(IpFrame *f, unsigned long long *key) {
  ULONG_PTR vs = 0, ps = 0, ib = 0, vb0 = 0, srv0 = 0;
  for (size_t i = 0; i < f->ncmd; i++) {
    IpCmd *k = &f->cmd[i]; key[i] = 0;
    switch (k->slot) {
    case 11: vs = k->a[0]; break; case 9: ps = k->a[0]; break; case 19: ib = k->a[0]; break;
    case 18: if (k->a[0] == 0 && k->a[1] && k->xlen) vb0 = (ULONG_PTR)((void **)(f->x + k->xoff))[0]; break;
    case 8: if (k->a[0] == 0 && k->a[1] && k->xlen) srv0 = (ULONG_PTR)((void **)(f->x + k->xoff))[0]; break;
    }
    if (ip_is_draw(k->slot)) {
      unsigned long long h = 1469598103934665603ull;
      h = ip_fnv(h, vs); h = ip_fnv(h, ps); h = ip_fnv(h, ib); h = ip_fnv(h, vb0); h = ip_fnv(h, srv0);
      h = ip_fnv(h, k->slot); h = ip_fnv(h, k->a[0]); h = ip_fnv(h, k->a[1]); h = ip_fnv(h, k->a[2]);
      key[i] = h | 1;
    }
  }
  unsigned long long next = 0;
  for (size_t i = f->ncmd; i-- > 0;) {
    IpCmd *k = &f->cmd[i];
    if (ip_is_draw(k->slot)) { next = key[i]; key[i] = 0; }
    else if (k->slot == IPS_UPLOAD && (k->a[2] & D3D11_BIND_CONSTANT_BUFFER)) key[i] = ip_fnv(ip_fnv(next, k->a[0]), k->a[1]);
  }
}
// previous frame: uploads sorted by key. Identical-looking draws (instances of one mesh) share a key; each upload of
// the current frame is paired with the unused previous upload of the same key whose data is closest.
typedef struct { unsigned long long k; unsigned int off, len; int used; } IpPrev;
static LONG64 ip_stat_amb;   // uploads not blended because the instance pairing was ambiguous
static IpPrev *ip_pv; static size_t ip_npv, ip_cappv; static size_t ip_nprevup; static IpFrame *ip_pvframe;
static int ip_pv_cmp(const void *x, const void *y) { const IpPrev *a = x, *b = y; return a->k < b->k ? -1 : a->k > b->k; }
static void ip_index_prev(IpFrame *f) {
  ip_npv = 0; ip_nprevup = 0; ip_pvframe = f;
  ip_keybuf = (unsigned long long *)ip_grow(ip_keybuf, &ip_keycap, f->ncmd + 1, 8); if (ip_overflow) return;
  ip_keys(f, ip_keybuf);
  for (size_t i = 0; i < f->ncmd; i++) if (ip_keybuf[i]) {
    ip_pv = (IpPrev *)ip_grow(ip_pv, &ip_cappv, ip_npv + 1, sizeof(IpPrev)); if (ip_overflow) return;
    IpPrev e = { ip_keybuf[i], f->cmd[i].xoff, f->cmd[i].xlen, 0 }; ip_pv[ip_npv++] = e;
  }
  qsort(ip_pv, ip_npv, sizeof(IpPrev), ip_pv_cmp); ip_nprevup = ip_npv;
}
static int ip_find_prev_best(unsigned long long k, const float *cur, unsigned int len, unsigned int *off) {
  if (!k || !ip_npv) return 0;
  size_t lo = 0, hi = ip_npv; while (lo < hi) { size_t m = (lo + hi) / 2; if (ip_pv[m].k < k) lo = m + 1; else hi = m; }
  int best = -1, second = -1; double bd = 1e300, sd = 1e300;
  unsigned int nw = len / 4, st = nw > 128 ? 3 : 1;   // whole buffer (sampled): per-object data sits after the shared camera
  for (size_t j = lo; j < ip_npv && ip_pv[j].k == k; j++) {
    if (ip_pv[j].used || ip_pv[j].len != len) continue;
    const float *a = (const float *)(ip_pvframe->x + ip_pv[j].off); double d = 0;
    for (unsigned int w = 0; w < nw; w += st) { double t = (double)a[w] - cur[w]; d += t < 0 ? -t : t; }
    if (d < bd) { sd = bd; second = best; bd = d; best = (int)j; } else if (d < sd) { sd = d; second = (int)j; }
  }
  if (best < 0) return 0;
  ip_pv[best].used = 1; *off = ip_pv[best].off;
  // Ambiguity guard: several look-alike instances (soldiers of one type). Compare the two closest candidates only on
  // the values where they differ from each other (their own position / pose, not the shared camera). If frame N's
  // data is not clearly nearer the best one, the pairing may be the wrong soldier: no blend, N's values are used.
  static int amb = -1; if (amb < 0) amb = GetPrivateProfileIntA("FrameRate", "AmbiguityPercent", 50, g_ini);
  if (amb && second >= 0 && bd > 0) {
    const float *p1 = (const float *)(ip_pvframe->x + ip_pv[best].off), *p2 = (const float *)(ip_pvframe->x + ip_pv[second].off);
    double d1 = 0, d2 = 0;
    for (unsigned int w = 0; w < nw; w++) if (p1[w] != p2[w]) { d1 += fabs((double)p1[w] - cur[w]); d2 += fabs((double)p2[w] - cur[w]); }
    if (d1 > d2 * amb / 100.0) { ip_stat_amb++; return 0; }
  }
  return 1;
}
static int ip_find_prev(unsigned long long k, unsigned int *off, unsigned int *len) {   // any candidate (cut detector)
  if (!k || !ip_npv) return 0;
  size_t lo = 0, hi = ip_npv; while (lo < hi) { size_t m = (lo + hi) / 2; if (ip_pv[m].k < k) lo = m + 1; else hi = m; }
  if (lo < ip_npv && ip_pv[lo].k == k) { *off = ip_pv[lo].off; *len = ip_pv[lo].len; return 1; }
  return 0;
}
static LONG64 ip_stat_up, ip_stat_blend, ip_stat_jump;
static void ip_upload(ID3D11DeviceContext *x, ID3D11Resource *r, const unsigned char *data, UINT len) {
  D3D11_MAPPED_SUBRESOURCE m;
  if (SUCCEEDED(x->lpVtbl->Map(x, r, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) { memcpy(m.pData, data, len); x->lpVtbl->Unmap(x, r, 0); }
}
static int ip_dump_req;   // dev: dump one replayed frame's constant uploads to the log
static int ip_skipmask;   // dev diagnosis: size classes whose uploads are not blended (bit per class)
static int ip_skip_lo = -1, ip_skip_hi = -1, ip_last_n3, ip_n3, ip_dump_n3 = -1;   // dev: range of 257-512 byte uploads (by order) not blended
static int ip_lenclass(UINT len) { return len <= 64 ? 0 : len <= 128 ? 1 : len <= 256 ? 2 : len <= 512 ? 3 : len <= 2048 ? 4 : 5; }
static LONG ip_stat_cuts; static double ip_last_cut_metric;
// Camera cut / snap detector: the constant buffer written most often in a frame carries the camera (its first 16
// floats are the view-projection matrix in this engine). If it moved by more than a normal frame's camera motion,
// blending across it would show a camera position that never existed -> no blending this frame.
static int ip_block_jumps(const float *a, const float *b, UINT nf) {   // 1 if a 16-float block moved abruptly
  float mx = 0; for (UINT w = 0; w < nf; w++) { float m = a[w] < 0 ? -a[w] : a[w], mb = b[w] < 0 ? -b[w] : b[w]; if (m > mx) mx = m; if (mb > mx) mx = mb; }
  static float tf = -1; if (tf < 0) tf = GetPrivateProfileIntA("FrameRate", "BlendTolerancePercent", 20, g_ini) / 100.0f;
  const float tol = tf * mx;   // scale-invariant: this engine's matrices hold values around 0.001
  for (UINT w = 0; w < nf; w++) { float d = a[w] - b[w]; if (d < 0) d = -d; if (!(d <= tol)) return 1; }
  return 0;
}
// Cut / snap detector: in a camera cut or snap most matched matrix blocks change abruptly at once. Blending across
// it would show a camera position that never existed, so such a frame gets no blending (in-between = frame N).
static int ip_is_cut(IpFrame *f, IpFrame *pf, unsigned long long *keys) {
  if (!pf) return 0;
  long blocks = 0, jumps = 0;
  for (size_t i = 0; i < f->ncmd; i++) { IpCmd *k = &f->cmd[i]; unsigned int po, pl;
    if (k->slot != IPS_UPLOAD || !ip_find_prev(keys[i], &po, &pl) || pl != k->xlen) continue;
    const float *a = (const float *)(pf->x + po), *b = (const float *)(f->x + k->xoff);
    for (UINT w0 = 0; w0 < k->xlen / 4; w0 += 16) { UINT n = k->xlen / 4 - w0 < 16 ? k->xlen / 4 - w0 : 16;
      int same = 1; for (UINT w = 0; w < n; w++) if (a[w0 + w] != b[w0 + w]) { same = 0; break; }
      if (same) continue; blocks++; jumps += ip_block_jumps(a + w0, b + w0, n); } }
  ip_last_cut_metric = blocks ? (double)jumps / blocks : 0;
  { static int thr = -1; if (thr < 0) thr = GetPrivateProfileIntA("FrameRate", "CutThresholdPercent", 30, g_ini);
    return blocks > 20 && ip_last_cut_metric * 100.0 > thr; }
}
static void ip_replay(ID3D11DeviceContext *x, IpFrame *f, IpFrame *pf, float t) {
  int dump = ip_dump_req; ip_dump_req = 0; int nup = 0; ip_n3 = 0;
  if (ip_cache_fill) {
    ip_keybuf = (unsigned long long *)ip_grow(ip_keybuf, &ip_keycap, f->ncmd + 1, 8); if (ip_overflow) return;
    ip_mc = (IpMc *)ip_grow(ip_mc, &ip_mccap, f->ncmd + 1, sizeof(IpMc)); if (ip_overflow) return;
    ip_keys(f, ip_keybuf);
    ip_cache_cut = 0;
    if (ip_is_cut(f, pf, ip_keybuf)) { pf = NULL; ip_cache_cut = 1; InterlockedIncrement(&ip_stat_cuts); }   // cut / snap: in-between = frame N
    for (size_t j = 0; j < ip_npv; j++) ip_pv[j].used = 0;
  } else if (ip_cache_cut) pf = NULL;
  for (size_t i = 0; i < f->ncmd; i++) {
    IpCmd *k = &f->cmd[i]; unsigned char *xd = f->x + k->xoff; void **v = (void **)xd;
    switch (k->slot) {
    case IPS_UPLOAD: {
      const unsigned char *src = xd; UINT len = k->xlen; unsigned int po, pl;
      static int lmin = -1, lmax; if (lmin < 0) { lmin = GetPrivateProfileIntA("Dev", "IpLenMin", 0, g_ini); lmax = GetPrivateProfileIntA("Dev", "IpLenMax", 1 << 30, g_ini); }
      int have = 0;
      if (ip_cache_fill) {
        if (ip_ps_noblend < 0) ip_ps_noblend = !GetPrivateProfileIntA("FrameRate", "BlendPixelShaderConstants", 0, g_ini);
        int psonly = pf && ip_ps_noblend && (k->a[2] & D3D11_BIND_CONSTANT_BUFFER) && !ip_gs_has(k->a[0]);
        if (psonly) ip_stat_psonly++;
        have = !psonly && pf && (int)len >= lmin && (int)len <= lmax && !(ip_skipmask >> ip_lenclass(len) & 1) && !(ip_lenclass(len) == 3 && ip_n3 >= ip_skip_lo && ip_n3 < ip_skip_hi) && ip_find_prev_best(ip_keybuf[i], (const float *)xd, len, &po);
        ip_mc[i].po = have ? po : 0xFFFFFFFFu; ip_mc[i].jump = 0;
      } else if (pf && ip_mc[i].po != 0xFFFFFFFFu) { have = 1; po = ip_mc[i].po; }
      if (have) {
        ip_blendbuf = (unsigned char *)ip_grow(ip_blendbuf, &ip_blendcap, len, 1);
        const float *a = (const float *)(pf->x + po), *b = (const float *)xd; float *o = (float *)ip_blendbuf;
        // blend per 16-float block (one matrix) only when the two blocks are plausibly the same thing one frame
        // apart; a block that jumps (another pass's camera, an object swapped in, a teleport) takes N's values
        // Matrices in this engine's buffers do not line up with 16-float blocks (e.g. a camera at [24..39], a world
        // matrix at [40..51]), so a per-block decision can leave one matrix half blended and half from N, which
        // displaces the object. With WholeUploadJump=1 any jump keeps N's values for the whole upload.
        static int whole = -1; if (whole < 0) whole = GetPrivateProfileIntA("FrameRate", "WholeUploadJump", 1, g_ini);
        int anyjump = 0;
        if (whole) {
          if (ip_cache_fill) { for (UINT w0 = 0; w0 < len / 4 && !anyjump; w0 += 16) { UINT w1 = w0 + 16 < len / 4 ? w0 + 16 : len / 4; anyjump = ip_block_jumps(a + w0, b + w0, w1 - w0); }
            ip_mc[i].jump = (unsigned char)anyjump; }
          else anyjump = ip_mc[i].jump;
        }
        if (anyjump) { memcpy(o, b, len); ip_stat_jump++; }
        else for (UINT w0 = 0; w0 < len / 4; w0 += 16) {
          UINT w1 = w0 + 16 < len / 4 ? w0 + 16 : len / 4; int jump = !whole && ip_block_jumps(a + w0, b + w0, w1 - w0);
          if (jump) { for (UINT w = w0; w < w1; w++) o[w] = b[w]; ip_stat_jump++; }
          else for (UINT w = w0; w < w1; w++) o[w] = ip_blend1(a[w], b[w], t);
        }
        src = ip_blendbuf; ip_stat_blend++;
        if (dump == 3 && ip_lenclass(len) == 3 && (ip_n3 == ip_dump_n3 || ip_n3 == ip_dump_n3 - 1)) {   // dev: the one upload found by the diagnosis
          char ln[7000]; int q = sprintf_s(ln, sizeof ln, "diag upload n3=%d cmd %zu buf %p len %u key %016llx prev-candidates", ip_n3, i, (void *)k->a[0], len, ip_keybuf[i]);
          { size_t lo2 = 0, hi2 = ip_npv; while (lo2 < hi2) { size_t m = (lo2 + hi2) / 2; if (ip_pv[m].k < ip_keybuf[i]) lo2 = m + 1; else hi2 = m; }
            int nc = 0; while (lo2 + nc < ip_npv && ip_pv[lo2 + nc].k == ip_keybuf[i]) nc++; q += sprintf_s(ln + q, sizeof ln - q, " %d", nc); }
          for (UINT w = 0; w < len / 4 && q < 5600; w++) q += sprintf_s(ln + q, sizeof ln - q, "%s[%u] %.5g>%.5g", w % 8 == 0 ? " ||| " : "  ", w, a[w], b[w]);
          slog("%s", ln);
          q = sprintf_s(ln, sizeof ln, "diag next cmds:");
          for (size_t j = i + 1; j < f->ncmd && j < i + 40 && q < 6800; j++) { IpCmd *c2 = &f->cmd[j];
            q += sprintf_s(ln + q, sizeof ln - q, " %u(%llx,%llx,%llx)", c2->slot, (unsigned long long)c2->a[0], (unsigned long long)c2->a[1], (unsigned long long)c2->a[2]);
            if (ip_is_draw(c2->slot)) break; }
          slog("%s", ln);
        }
        if (dump == 2 && ip_lenclass(len) == 3) {   // dev: largest relative changes among 257-512 byte uploads
          static int nd; if (nup == 0) nd = 0;
          double ch = 0, mg = 0, mr = 0; for (UINT w = 0; w < len / 4; w++) { double dd = (double)a[w] - b[w]; ch += dd < 0 ? -dd : dd; mg += b[w] < 0 ? -b[w] : b[w];
            double s2 = fabs(a[w]) + fabs(b[w]); if (s2 > 0.01 && fabs(dd) / s2 > mr) mr = fabs(dd) / s2; }
          if (mr > 0.3 && nd < 8) { nd++; char ln[6000]; int q = sprintf_s(ln, sizeof ln, "dump512 up#%d len %u rel %.3f key %016llx", nup, len, ch / mg, ip_keybuf[i]);
            for (UINT w = 0; w < len / 4 && q < 5800; w++) q += sprintf_s(ln + q, sizeof ln - q, "%s[%u] %.5g>%.5g", w % 8 == 0 ? " ||| " : "  ", w, a[w], b[w]);
            slog("%s", ln); } }
        if (dump == 1 && nup == 0) slog("dump camera change metric %.4f", ip_last_cut_metric);
        { double ch = 0, mg = 0; for (UINT w = 0; w < len / 4; w++) { double dd = (double)a[w] - b[w]; ch += dd < 0 ? -dd : dd; mg += b[w] < 0 ? -b[w] : b[w]; }
          if (dump == 1) { double mx = 0; int at = -1; for (UINT w = 0; w < len / 4; w++) { double dd = (double)a[w] - b[w]; if (dd < 0) dd = -dd; if (dd > mx) { mx = dd; at = (int)w; } }
            if (mx > 0.2) { const float *o = (const float *)ip_blendbuf; slog("dump ABS up#%d len %u buf %p maxabs %.4g at [%d]: %.6g > %.6g = %.6g", nup, len, (void *)k->a[0], mx, at, a[at], b[at], o[at]); } }
          if (dump == 1 && ch > 0.02 * mg && ch > 0) { slog("dump CHANGED up#%d len %u buf %p rel %.3f", nup, len, (void *)k->a[0], mg > 0 ? ch / mg : 0);
            if (len <= 256) { const float *o = (const float *)ip_blendbuf; char ln[4000]; int q = 0;
              for (int w = 0; w < (int)(len / 4); w++) q += sprintf_s(ln + q, sizeof ln - q, " [%d] %.6g > %.6g = %.6g", w, a[w], b[w], o[w]); slog("dump V%s", ln); } } }
        if (dump && 0) slog("dump up#%d cmd %zu buf %p len %u MATCH key %016llx | cur %g %g %g %g | %g %g %g %g | prev %g %g %g %g | %g %g %g %g", nup, i, (void *)k->a[0], len, ip_keybuf[i],
                       b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7], a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
      } else if (dump && 0 && (k->a[2] & D3D11_BIND_CONSTANT_BUFFER)) {
        const float *b = (const float *)xd;
        slog("dump up#%d cmd %zu buf %p len %u NOMATCH key %016llx | cur %g %g %g %g | %g %g %g %g", nup, i, (void *)k->a[0], len, ip_keybuf[i], b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7]);
      }
      if (k->a[2] & D3D11_BIND_CONSTANT_BUFFER) nup++;
      if (ip_lenclass(len) == 3) ip_n3++;
      ip_upload(x, (ID3D11Resource *)k->a[0], src, len); ip_stat_up++; break; }
    case 48: {   // UpdateSubresource on a buffer
      D3D11_BOX b = { (UINT)k->a[1], 0, 0, (UINT)(k->a[1] + k->a[2]), 1, 1 };
      x->lpVtbl->UpdateSubresource(x, (ID3D11Resource *)k->a[0], 0, k->a[3] ? &b : NULL, xd, 0, 0); break; }
    case 7: case 8: case 10: case 16: case 22: case 25: case 26: case 31: case 32:
    case 59: case 61: case 62: case 63: case 65: case 66: case 67: case 70: case 71:
      ((pf_arr)((*(void ***)x)[k->slot]))(x, (UINT)k->a[0], (UINT)k->a[1], k->xlen ? v : NULL); break;
    case 9: case 11: case 23: case 60: case 64: case 69:
      ((pf_shader)((*(void ***)x)[k->slot]))(x, (void *)k->a[0], k->xlen ? v : NULL, (UINT)k->a[1]); break;
    case 17: case 43: case 54: ((pf_o)((*(void ***)x)[k->slot]))(x, (void *)k->a[0]); break;
    case 24: x->lpVtbl->IASetPrimitiveTopology(x, (D3D11_PRIMITIVE_TOPOLOGY)k->a[0]); break;
    case 13: x->lpVtbl->Draw(x, (UINT)k->a[0], (UINT)k->a[1]); break;
    case 12: x->lpVtbl->DrawIndexed(x, (UINT)k->a[0], (UINT)k->a[1], (INT)(LONG_PTR)k->a[2]); break;
    case 20: x->lpVtbl->DrawIndexedInstanced(x, (UINT)k->a[0], (UINT)k->a[1], (UINT)k->a[2], (INT)(LONG_PTR)k->a[3], (UINT)k->a[4]); break;
    case 21: x->lpVtbl->DrawInstanced(x, (UINT)k->a[0], (UINT)k->a[1], (UINT)k->a[2], (UINT)k->a[3]); break;
    case 18: { UINT n = (UINT)k->a[1]; if (n) x->lpVtbl->IASetVertexBuffers(x, (UINT)k->a[0], n, (ID3D11Buffer *const *)xd, (const UINT *)(xd + n * 8), (const UINT *)(xd + n * 12)); break; }
    case 19: x->lpVtbl->IASetIndexBuffer(x, (ID3D11Buffer *)k->a[0], (DXGI_FORMAT)k->a[1], (UINT)k->a[2]); break;
    case 30: x->lpVtbl->SetPredication(x, (ID3D11Predicate *)k->a[0], (BOOL)k->a[1]); break;
    case 33: x->lpVtbl->OMSetRenderTargets(x, (UINT)k->a[0], k->xlen ? (ID3D11RenderTargetView *const *)v : NULL, (ID3D11DepthStencilView *)k->a[1]); break;
    case 34: { UINT nr = (UINT)k->a[4], nu = (UINT)k->a[5];
      x->lpVtbl->OMSetRenderTargetsAndUnorderedAccessViews(x, (UINT)k->a[0], nr ? (ID3D11RenderTargetView *const *)v : NULL, (ID3D11DepthStencilView *)k->a[1],
          (UINT)k->a[2], (UINT)k->a[3], nu ? (ID3D11UnorderedAccessView *const *)(v + nr) : NULL, nu ? (const UINT *)(xd + 8 * (nr + nu)) : NULL); break; }
    case 35: x->lpVtbl->OMSetBlendState(x, (ID3D11BlendState *)k->a[0], k->a[2] ? (const FLOAT *)xd : NULL, (UINT)k->a[1]); break;
    case 36: x->lpVtbl->OMSetDepthStencilState(x, (ID3D11DepthStencilState *)k->a[0], (UINT)k->a[1]); break;
    case 37: { UINT n = (UINT)k->a[0]; x->lpVtbl->SOSetTargets(x, n, k->xlen ? (ID3D11Buffer *const *)xd : NULL, k->xlen ? (const UINT *)(xd + n * 8) : NULL); break; }
    case 41: x->lpVtbl->Dispatch(x, (UINT)k->a[0], (UINT)k->a[1], (UINT)k->a[2]); break;
    case 44: x->lpVtbl->RSSetViewports(x, (UINT)k->a[0], k->xlen ? (const D3D11_VIEWPORT *)xd : NULL); break;
    case 45: x->lpVtbl->RSSetScissorRects(x, (UINT)k->a[0], k->xlen ? (const D3D11_RECT *)xd : NULL); break;
    case 46: x->lpVtbl->CopySubresourceRegion(x, (ID3D11Resource *)k->a[0], (UINT)k->a[1], (UINT)k->a[2], (UINT)k->a[3], (UINT)k->a[4], (ID3D11Resource *)k->a[5], (UINT)k->a[6], k->xlen ? (const D3D11_BOX *)xd : NULL); break;
    case 47: x->lpVtbl->CopyResource(x, (ID3D11Resource *)k->a[0], (ID3D11Resource *)k->a[1]); break;
    case 50: x->lpVtbl->ClearRenderTargetView(x, (ID3D11RenderTargetView *)k->a[0], (const FLOAT *)xd); break;
    case 53: { float d; memcpy(&d, &k->a[2], 4); x->lpVtbl->ClearDepthStencilView(x, (ID3D11DepthStencilView *)k->a[0], (UINT)k->a[1], d, (UINT8)k->a[3]); break; }
    case 57: x->lpVtbl->ResolveSubresource(x, (ID3D11Resource *)k->a[0], (UINT)k->a[1], (ID3D11Resource *)k->a[2], (UINT)k->a[3], (DXGI_FORMAT)k->a[4]); break;
    case 58: x->lpVtbl->ExecuteCommandList(x, (ID3D11CommandList *)k->a[0], (BOOL)k->a[1]); break;
    case 68: { UINT n = (UINT)k->a[1]; x->lpVtbl->CSSetUnorderedAccessViews(x, (UINT)k->a[0], n, (ID3D11UnorderedAccessView *const *)xd, (const UINT *)(xd + n * 8)); break; }
    case 110: x->lpVtbl->ClearState(x); break;
    }
  }
}
// after the in-between pass: every buffer gets frame N's final content back
static void ip_restore_buffers(ID3D11DeviceContext *x, IpFrame *f) {
  static ULONG_PTR seen[8192]; static unsigned sgen[8192]; static unsigned cur_gen; int ns = 0;   // 1.4.3: O(1) "already restored" test
  cur_gen++; if (!cur_gen) { memset(sgen, 0, sizeof sgen); cur_gen = 1; }
  for (size_t i = f->ncmd; i-- > 0;) {
    IpCmd *k = &f->cmd[i];
    if (k->slot != IPS_UPLOAD) continue;
    unsigned hh = (unsigned)(((k->a[0] >> 4) * 2654435761u) >> 7) & 8191; int found = 0;
    while (sgen[hh] == cur_gen) { if (seen[hh] == k->a[0]) { found = 1; break; } hh = (hh + 1) & 8191; }
    if (found) continue; if (ns < 4096) { seen[hh] = k->a[0]; sgen[hh] = cur_gen; ns++; }
    ip_upload(x, (ID3D11Resource *)k->a[0], f->x + k->xoff, k->xlen);
  }
}
