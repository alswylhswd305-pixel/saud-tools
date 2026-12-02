// interp11_present.c -- included after interp11.c: full pipeline state capture/restore and the Present sequence.

#define IP_NSRV 32
typedef struct {
  ID3D11InputLayout *il; D3D11_PRIMITIVE_TOPOLOGY topo;
  ID3D11Buffer *vb[16]; UINT vbs[16], vbo[16]; ID3D11Buffer *ib; DXGI_FORMAT ibf; UINT ibo;
  ID3D11DeviceChild *sh[6];   // VS PS GS HS DS CS
  ID3D11Buffer *cb[6][14]; ID3D11ShaderResourceView *srv[6][IP_NSRV]; ID3D11SamplerState *smp[6][16];
  ID3D11RasterizerState *rs; D3D11_VIEWPORT vp[16]; UINT nvp; D3D11_RECT sc[16]; UINT nsc;
  ID3D11RenderTargetView *rtv[8]; ID3D11DepthStencilView *dsv; ID3D11BlendState *bs; FLOAT bf[4]; UINT bm;
  ID3D11DepthStencilState *dss; UINT sref; ID3D11UnorderedAccessView *csuav[8]; ID3D11Predicate *pred; BOOL predv;
  int valid;
} IpState;
#define RL(p) do { if (p) { ((IUnknown *)(p))->lpVtbl->Release((IUnknown *)(p)); (p) = NULL; } } while (0)
static void st_release(IpState *s) {
  RL(s->il); for (int i = 0; i < 16; i++) RL(s->vb[i]); RL(s->ib);
  for (int i = 0; i < 6; i++) { RL(s->sh[i]); for (int j = 0; j < 14; j++) RL(s->cb[i][j]);
    for (int j = 0; j < IP_NSRV; j++) RL(s->srv[i][j]); for (int j = 0; j < 16; j++) RL(s->smp[i][j]); }
  RL(s->rs); for (int i = 0; i < 8; i++) RL(s->rtv[i]); RL(s->dsv); RL(s->bs); RL(s->dss);
  for (int i = 0; i < 8; i++) RL(s->csuav[i]); RL(s->pred);
  s->valid = 0;
}
static void st_save(ID3D11DeviceContext *x, IpState *s) {
  st_release(s);
  x->lpVtbl->IAGetInputLayout(x, &s->il); x->lpVtbl->IAGetPrimitiveTopology(x, &s->topo);
  x->lpVtbl->IAGetVertexBuffers(x, 0, 16, s->vb, s->vbs, s->vbo); x->lpVtbl->IAGetIndexBuffer(x, &s->ib, &s->ibf, &s->ibo);
  x->lpVtbl->VSGetShader(x, (ID3D11VertexShader **)&s->sh[0], NULL, NULL); x->lpVtbl->PSGetShader(x, (ID3D11PixelShader **)&s->sh[1], NULL, NULL);
  x->lpVtbl->GSGetShader(x, (ID3D11GeometryShader **)&s->sh[2], NULL, NULL); x->lpVtbl->HSGetShader(x, (ID3D11HullShader **)&s->sh[3], NULL, NULL);
  x->lpVtbl->DSGetShader(x, (ID3D11DomainShader **)&s->sh[4], NULL, NULL); x->lpVtbl->CSGetShader(x, (ID3D11ComputeShader **)&s->sh[5], NULL, NULL);
  x->lpVtbl->VSGetConstantBuffers(x, 0, 14, s->cb[0]); x->lpVtbl->PSGetConstantBuffers(x, 0, 14, s->cb[1]); x->lpVtbl->GSGetConstantBuffers(x, 0, 14, s->cb[2]);
  x->lpVtbl->HSGetConstantBuffers(x, 0, 14, s->cb[3]); x->lpVtbl->DSGetConstantBuffers(x, 0, 14, s->cb[4]); x->lpVtbl->CSGetConstantBuffers(x, 0, 14, s->cb[5]);
  x->lpVtbl->VSGetShaderResources(x, 0, IP_NSRV, s->srv[0]); x->lpVtbl->PSGetShaderResources(x, 0, IP_NSRV, s->srv[1]); x->lpVtbl->GSGetShaderResources(x, 0, IP_NSRV, s->srv[2]);
  x->lpVtbl->HSGetShaderResources(x, 0, IP_NSRV, s->srv[3]); x->lpVtbl->DSGetShaderResources(x, 0, IP_NSRV, s->srv[4]); x->lpVtbl->CSGetShaderResources(x, 0, IP_NSRV, s->srv[5]);
  x->lpVtbl->VSGetSamplers(x, 0, 16, s->smp[0]); x->lpVtbl->PSGetSamplers(x, 0, 16, s->smp[1]); x->lpVtbl->GSGetSamplers(x, 0, 16, s->smp[2]);
  x->lpVtbl->HSGetSamplers(x, 0, 16, s->smp[3]); x->lpVtbl->DSGetSamplers(x, 0, 16, s->smp[4]); x->lpVtbl->CSGetSamplers(x, 0, 16, s->smp[5]);
  x->lpVtbl->RSGetState(x, &s->rs); s->nvp = 16; x->lpVtbl->RSGetViewports(x, &s->nvp, s->vp); s->nsc = 16; x->lpVtbl->RSGetScissorRects(x, &s->nsc, s->sc);
  x->lpVtbl->OMGetRenderTargets(x, 8, s->rtv, &s->dsv); x->lpVtbl->OMGetBlendState(x, &s->bs, s->bf, &s->bm);
  x->lpVtbl->OMGetDepthStencilState(x, &s->dss, &s->sref); x->lpVtbl->CSGetUnorderedAccessViews(x, 0, 8, s->csuav);
  x->lpVtbl->GetPredication(x, &s->pred, &s->predv);
  s->valid = 1;
}
static void st_apply(ID3D11DeviceContext *x, const IpState *s) {
  if (!s->valid) return;
  x->lpVtbl->IASetInputLayout(x, s->il); x->lpVtbl->IASetPrimitiveTopology(x, s->topo);
  x->lpVtbl->IASetVertexBuffers(x, 0, 16, s->vb, s->vbs, s->vbo); x->lpVtbl->IASetIndexBuffer(x, s->ib, s->ibf, s->ibo);
  x->lpVtbl->VSSetShader(x, (ID3D11VertexShader *)s->sh[0], NULL, 0); x->lpVtbl->PSSetShader(x, (ID3D11PixelShader *)s->sh[1], NULL, 0);
  x->lpVtbl->GSSetShader(x, (ID3D11GeometryShader *)s->sh[2], NULL, 0); x->lpVtbl->HSSetShader(x, (ID3D11HullShader *)s->sh[3], NULL, 0);
  x->lpVtbl->DSSetShader(x, (ID3D11DomainShader *)s->sh[4], NULL, 0); x->lpVtbl->CSSetShader(x, (ID3D11ComputeShader *)s->sh[5], NULL, 0);
  x->lpVtbl->VSSetConstantBuffers(x, 0, 14, s->cb[0]); x->lpVtbl->PSSetConstantBuffers(x, 0, 14, s->cb[1]); x->lpVtbl->GSSetConstantBuffers(x, 0, 14, s->cb[2]);
  x->lpVtbl->HSSetConstantBuffers(x, 0, 14, s->cb[3]); x->lpVtbl->DSSetConstantBuffers(x, 0, 14, s->cb[4]); x->lpVtbl->CSSetConstantBuffers(x, 0, 14, s->cb[5]);
  x->lpVtbl->OMSetRenderTargets(x, 8, s->rtv, s->dsv);   // outputs first, so shader-resource binds are not refused
  x->lpVtbl->VSSetShaderResources(x, 0, IP_NSRV, s->srv[0]); x->lpVtbl->PSSetShaderResources(x, 0, IP_NSRV, s->srv[1]); x->lpVtbl->GSSetShaderResources(x, 0, IP_NSRV, s->srv[2]);
  x->lpVtbl->HSSetShaderResources(x, 0, IP_NSRV, s->srv[3]); x->lpVtbl->DSSetShaderResources(x, 0, IP_NSRV, s->srv[4]); x->lpVtbl->CSSetShaderResources(x, 0, IP_NSRV, s->srv[5]);
  x->lpVtbl->VSSetSamplers(x, 0, 16, s->smp[0]); x->lpVtbl->PSSetSamplers(x, 0, 16, s->smp[1]); x->lpVtbl->GSSetSamplers(x, 0, 16, s->smp[2]);
  x->lpVtbl->HSSetSamplers(x, 0, 16, s->smp[3]); x->lpVtbl->DSSetSamplers(x, 0, 16, s->smp[4]); x->lpVtbl->CSSetSamplers(x, 0, 16, s->smp[5]);
  x->lpVtbl->RSSetState(x, s->rs); x->lpVtbl->RSSetViewports(x, s->nvp, s->vp); x->lpVtbl->RSSetScissorRects(x, s->nsc, s->sc);
  x->lpVtbl->OMSetBlendState(x, s->bs, s->bf, s->bm); x->lpVtbl->OMSetDepthStencilState(x, s->dss, s->sref);
  UINT ic[8]; for (int i = 0; i < 8; i++) ic[i] = (UINT)-1;
  x->lpVtbl->CSSetUnorderedAccessViews(x, 0, 8, s->csuav, ic);
  x->lpVtbl->SetPredication(x, s->pred, s->predv);
}


// ---- safety net: compare the in-between frame with its real neighbours on tiny downsampled copies --------------
// A good in-between frame is never further from frame N-1 or N than those two are from each other. A frame that
// fails (wrongly paired data, an unforeseen effect) is replaced by frame N before it reaches the screen.
static ID3D11Texture2D *ip_qt[2], *ip_qs[2]; static ID3D11ShaderResourceView *ip_qv[2]; static UINT ip_qmip, ip_qw, ip_qh; static int ip_qok = -1;
static unsigned char *ip_qprev; static int ip_qprev_ok; static ID3D11Texture2D *ip_pn; static LONG ip_rejects;
static void ip_q_release(void) {
  for (int i = 0; i < 2; i++) { RL(ip_qt[i]); RL(ip_qs[i]); RL(ip_qv[i]); } RL(ip_pn);
  free(ip_qprev); ip_qprev = NULL; ip_qprev_ok = 0; ip_qok = -1;
}
static int ip_q_init(ID3D11DeviceContext *x, const D3D11_TEXTURE2D_DESC *bd) {
  if (ip_qok >= 0) return ip_qok;
  ip_qok = 0;
  if (bd->Format != DXGI_FORMAT_B8G8R8A8_UNORM && bd->Format != DXGI_FORMAT_R8G8B8A8_UNORM) return 0;
  ID3D11Device *dev = NULL; x->lpVtbl->GetDevice(x, &dev); if (!dev) return 0;
  ip_qmip = 0; while ((bd->Width >> (ip_qmip + 1)) >= 48) ip_qmip++;
  ip_qw = bd->Width >> ip_qmip; ip_qh = bd->Height >> ip_qmip; if (!ip_qh) ip_qh = 1;
  int ok = 1;
  for (int i = 0; i < 2 && ok; i++) {
    D3D11_TEXTURE2D_DESC d = *bd; d.MipLevels = 0; d.ArraySize = 1; d.SampleDesc.Count = 1; d.SampleDesc.Quality = 0; d.Usage = D3D11_USAGE_DEFAULT;
    d.BindFlags = D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET; d.CPUAccessFlags = 0; d.MiscFlags = D3D11_RESOURCE_MISC_GENERATE_MIPS;
    ok = SUCCEEDED(dev->lpVtbl->CreateTexture2D(dev, &d, NULL, &ip_qt[i])) &&
         SUCCEEDED(dev->lpVtbl->CreateShaderResourceView(dev, (ID3D11Resource *)ip_qt[i], NULL, &ip_qv[i]));
    D3D11_TEXTURE2D_DESC sd = *bd; sd.Width = ip_qw; sd.Height = ip_qh; sd.MipLevels = 1; sd.ArraySize = 1; sd.SampleDesc.Count = 1; sd.SampleDesc.Quality = 0;
    sd.Usage = D3D11_USAGE_STAGING; sd.BindFlags = 0; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; sd.MiscFlags = 0;
    ok = ok && SUCCEEDED(dev->lpVtbl->CreateTexture2D(dev, &sd, NULL, &ip_qs[i]));
  }
  dev->lpVtbl->Release(dev);
  ip_qprev = (unsigned char *)malloc((size_t)ip_qw * ip_qh * 4);
  if (!ok || !ip_qprev) { ip_q_release(); ip_qok = 0; return 0; }
  slog("in-between frames: safety check active (%ux%u comparison images)", ip_qw, ip_qh);
  return ip_qok = 1;
}
// downsample src into slot i and return the small image (rows packed) in out
static int ip_q_small(ID3D11DeviceContext *x, int i, ID3D11Resource *src, unsigned char *out) {
  x->lpVtbl->CopySubresourceRegion(x, (ID3D11Resource *)ip_qt[i], 0, 0, 0, 0, src, 0, NULL);
  x->lpVtbl->GenerateMips(x, ip_qv[i]);
  x->lpVtbl->CopySubresourceRegion(x, (ID3D11Resource *)ip_qs[i], 0, 0, 0, 0, (ID3D11Resource *)ip_qt[i], ip_qmip, NULL);
  D3D11_MAPPED_SUBRESOURCE m;
  if (FAILED(x->lpVtbl->Map(x, (ID3D11Resource *)ip_qs[i], 0, D3D11_MAP_READ, 0, &m))) return 0;
  for (UINT y = 0; y < ip_qh; y++) memcpy(out + (size_t)y * ip_qw * 4, (unsigned char *)m.pData + (size_t)y * m.RowPitch, ip_qw * 4);
  x->lpVtbl->Unmap(x, (ID3D11Resource *)ip_qs[i], 0);
  return 1;
}
static double ip_q_diff(const unsigned char *a, const unsigned char *b) {
  double s = 0; size_t n = (size_t)ip_qw * ip_qh;
  for (size_t p = 0; p < n; p++) for (int c = 0; c < 3; c++) { int d = (int)a[p * 4 + c] - b[p * 4 + c]; s += d < 0 ? -d : d; }
  return s / (n * 3.0);
}

static IpState ip_start, ip_end;
static ID3D11Texture2D *ip_tmp; static UINT ip_tw, ip_th; static DXGI_FORMAT ip_tf;
static int ip_have_prev, ip_want, ip_broken, ip_shotpair_req;
static LONG ip_made, ip_skipped; static double ip_cost_ms;
static void ip_drop_refs_nolock(void);
typedef HRESULT (STDMETHODCALLTYPE *pf_present)(IDXGISwapChain *, UINT, UINT);
// Generated frames per game frame for the chosen limit: 120 -> 1, 144 -> 1 (2 needs 180 Hz), 240 -> 3, unlimited -> 3.
// With VSync on, never more than the display can show in one game frame (else Present would wait and slow the game).
// 1.4.1: the target is a (fractional) number of frames shown per game frame: 120 -> 2, 144 -> 2.4 (2,2,3,2,3 ...),
// 240 -> 4, unlimited -> up to 8. VSync on (only up to 120 fps) never shows more than the display can. A time budget keeps
// the game itself at 60: if the game frame rate sinks below ~55, one generated frame less is allowed (and not tried again
// for a minute); when it holds 60 for a few seconds, one more is tried, up to the target.
static double ip_acc, ip_dt_ema = 16.67, ip_last_t; static int ip_nlim = 99, ip_nfail = 99, ip_good, ip_bad, ip_cool, ip_last_fps = -1, ip_n_want, ip_n_used, ip_age;
static double ip_tm_rep, ip_tm_res, ip_tm_q, ip_tm_pnt, ip_tm_prs; static LONG ip_tm_n;   // work time per generated frame (spin waits excluded)
static void ip_budget_tick(void) {
  double t = now_ms(), dt = ip_last_t ? t - ip_last_t : 16.67; ip_last_t = t;
  if (dt > 40) dt = 40;
  ip_dt_ema += (dt - ip_dt_ema) * 0.03;
  if (ip_cool > 0) ip_cool--;
  if (ip_nfail < 99 && ++ip_age > 300) { ip_nfail = 99; ip_age = 0; }   // allow another try after ~5 s
  // 1.4.3: micro-dips never change anything. Only a sustained slowdown (the smoothed game frame time above 22 ms, i.e.
  // below ~45 fps, for 2.5 s in a row) takes one generated frame away; it is tried again after ~5 s of a steady 60.
  if (ip_dt_ema > 22.0) ip_bad++; else ip_bad = 0;
  if (ip_bad >= 150 && ip_cool == 0 && ip_n_used > 1) {
    int cur = ip_nlim < ip_n_used ? ip_nlim : ip_n_used;
    ip_nfail = cur; ip_nlim = cur - 1; ip_cool = 120; ip_good = 0; ip_bad = 0; ip_age = 0; ip_dt_ema = 16.67;
    slog("in-between frames: game below 45 fps for 2.5 s -> at most %d generated frames per game frame", ip_nlim);
  } else if (ip_dt_ema < 17.3) {
    if (++ip_good > 180 && ip_n_want > ip_nlim && ip_nlim + 1 < ip_nfail) {
      ip_nlim++; ip_good = 0; ip_cool = 90; ip_dt_ema = 16.67; slog("in-between frames: trying %d generated frames per game frame", ip_nlim); }
  } else ip_good = 0;
}
static int ip_gen_count(void) {
  if (cfg_fps != ip_last_fps) { ip_last_fps = cfg_fps; ip_acc = 0; ip_nlim = 99; ip_nfail = 99; ip_good = 0; ip_bad = 0; ip_cool = 0; }   // live change: start over
  double T = cfg_fps == 0 ? 8.0 : cfg_fps / 60.0;
  if (eff_vsync()) { int hz = g_fullscreen && g_mode_hz ? g_mode_hz : g_desktop_hz; double cap = hz / 60; if (cap < 2) cap = 2; if (T > cap) T = cap; }
  ip_acc += T + 1e-9; int tot = (int)ip_acc; ip_acc -= tot;
  int n = tot - 1; if (n < 1) n = 1; if (n > 7) n = 7;
  ip_n_want = n; if (n > ip_nlim) n = ip_nlim;
  ip_n_used = n; return n;
}
static HRESULT ip_present(IDXGISwapChain *sc, UINT sync, UINT flags, pf_present present) {
  ID3D11DeviceContext *x = g_cw.inner; HRESULT hr;
  ip_budget_tick();
  EnterCriticalSection(&ip_cs); ip_rec = 0; LeaveCriticalSection(&ip_cs);
  IpFrame *cur = &ip_fr[ip_cur], *prev = &ip_fr[ip_cur ^ 1];
  if (ip_broken) return present(sc, sync, flags);   // failed once: the game runs with its own frames only
  int go = ip_want && x && ip_have_prev && ip_start.valid && !ip_overflow && cur->ncmd > 0;
  if (go) __try {
    double t0 = now_ms();
    ID3D11Texture2D *bb = NULL; go = 0;
    int n = ip_gen_count();   // generated frames per game frame (time-based t = k / (n + 1))
    UINT isync = eff_vsync() ? 1 : 0, iflags = flags;
    double spacing = 16.6667 * (*(volatile int *)((BYTE *)g_exe + 0xBA536C) == 2 ? 2 : 1) / (n + 1);
    if (SUCCEEDED(sc->lpVtbl->GetBuffer(sc, 0, &IID_ID3D11Texture2D, (void **)&bb)) && bb) {
      D3D11_TEXTURE2D_DESC d; bb->lpVtbl->GetDesc(bb, &d);
      if (!ip_tmp || ip_tw != d.Width || ip_th != d.Height || ip_tf != d.Format) {
        if (ip_tmp) ip_tmp->lpVtbl->Release(ip_tmp); ip_tmp = NULL;
        ID3D11Device *dev = NULL; x->lpVtbl->GetDevice(x, &dev);
        D3D11_TEXTURE2D_DESC td = d; td.BindFlags = 0; td.MiscFlags = 0; td.CPUAccessFlags = 0; td.Usage = D3D11_USAGE_DEFAULT;
        if (dev) { dev->lpVtbl->CreateTexture2D(dev, &td, NULL, &ip_tmp); dev->lpVtbl->Release(dev); }
        ip_tw = d.Width; ip_th = d.Height; ip_tf = d.Format;
      }
      if (ip_tmp) {
        st_save(x, &ip_end);
        x->lpVtbl->CopyResource(x, (ID3D11Resource *)ip_tmp, (ID3D11Resource *)bb);   // keep frame N
        static int net = -1; if (net < 0) net = GetPrivateProfileIntA("FrameRate", "SafetyCheck", 1, g_ini);
        static unsigned char *qi, *qn; int qok = 0;
        if (net && ip_q_init(x, &d)) {
          if (!qi) { qi = (unsigned char *)malloc((size_t)ip_qw * ip_qh * 4); qn = (unsigned char *)malloc((size_t)ip_qw * ip_qh * 4); }
          qok = qi && qn && ip_q_small(x, 1, (ID3D11Resource *)ip_tmp, qn);
        }
        double tnext = now_ms();
        for (int k = 1; k <= n; k++) {
          if (k > 1) { bb->lpVtbl->Release(bb); bb = NULL;
            if (FAILED(sc->lpVtbl->GetBuffer(sc, 0, &IID_ID3D11Texture2D, (void **)&bb)) || !bb) break; }
          st_apply(x, &ip_start);
          if (k == 1) { ip_gs_build(cur); for (int s = 0; s < 5; s++) if (s != 1) for (int j = 0; j < 14; j++) ip_gs_add((ULONG_PTR)ip_start.cb[s][j]); }   // 1.4.4
          { double tA = now_ms(); ip_cache_fill = (k == 1);
            ip_replay(x, cur, prev, (float)k / (n + 1));                               // in-between frame I_k
            double tB = now_ms(); ip_restore_buffers(x, cur); ip_cache_fill = 1; ip_tm_rep += tB - tA; ip_tm_res += now_ms() - tB; }
          double tq0 = now_ms();
          if (qok && ip_qprev_ok && ip_q_small(x, 0, (ID3D11Resource *)bb, qi)) {
            // safety net: an in-between frame further from both real neighbours than they are apart is replaced
            double dIP = ip_q_diff(qi, ip_qprev), dIN = ip_q_diff(qi, qn), dPN = ip_q_diff(ip_qprev, qn);
            if ((dIP > dIN ? dIP : dIN) > dPN + 2.0) { x->lpVtbl->CopyResource(x, (ID3D11Resource *)bb, (ID3D11Resource *)ip_tmp); InterlockedIncrement(&ip_rejects); }
          }
          ip_tm_q += now_ms() - tq0; double tp0 = now_ms();
          ov_paint(sc);                                                                // menu / counter on generated frames too
          ip_tm_pnt += now_ms() - tp0;
          if (!eff_vsync()) { while (now_ms() < tnext) Sleep(0); tnext += spacing; }     // VSync off: spread the frames evenly
          { double tr0 = now_ms(); present(sc, isync, iflags); ip_tm_prs += now_ms() - tr0; ip_tm_n++; }   // show I_k
          InterlockedIncrement(&ip_made); InterlockedIncrement(&g_gen_total); go = 1;
        }
        if (qok) { memcpy(ip_qprev, qn, (size_t)ip_qw * ip_qh * 4); ip_qprev_ok = 1; }
        if (bb) { bb->lpVtbl->Release(bb); bb = NULL; }
        if (go && SUCCEEDED(sc->lpVtbl->GetBuffer(sc, 0, &IID_ID3D11Texture2D, (void **)&bb)) && bb)
          x->lpVtbl->CopyResource(x, (ID3D11Resource *)bb, (ID3D11Resource *)ip_tmp);   // frame N back
        st_apply(x, &ip_end);
        if (go && !eff_vsync()) while (now_ms() < tnext) Sleep(0);
      }
      if (bb) { bb->lpVtbl->Release(bb); bb = NULL; }
    }
    if (go) ip_cost_ms += now_ms() - t0;
  } __except (EXCEPTION_EXECUTE_HANDLER) {
    // safety: any fault in the in-between renderer turns it off for this session; the game's own frame is still shown
    ip_broken = 1; go = 0; ip_rec = 0;
    slog("in-between frames: FAULT %08lx in the renderer -- switched off, game continues with native frames only", GetExceptionCode());
    __try { st_apply(x, &ip_end); } __except (EXCEPTION_EXECUTE_HANDLER) {}
  }
  if (!go) InterlockedIncrement(&ip_skipped);
  if (ip_broken) { hr = present(sc, sync, flags); ip_drop_refs_nolock(); return hr; }
  hr = present(sc, sync, flags);                                                       // show N
  ip_index_prev(cur);                                                                  // N becomes the previous frame
  ip_cur ^= 1; ip_reset(&ip_fr[ip_cur]);
  ip_have_prev = !ip_overflow; ip_overflow = 0;
  if (x) st_save(x, &ip_start);                                                        // frame N+1 starts here
  EnterCriticalSection(&ip_cs); ip_rec = 1; LeaveCriticalSection(&ip_cs);
  return hr;
}
// ResizeBuffers / mode changes need every back-buffer reference gone: drop recorded frames and saved states
static void ip_drop_refs(void) {
  if (!ip_on) return;
  EnterCriticalSection(&ip_cs);
  ip_reset(&ip_fr[0]); ip_reset(&ip_fr[1]); st_release(&ip_start); st_release(&ip_end);
  if (ip_tmp) { ip_tmp->lpVtbl->Release(ip_tmp); ip_tmp = NULL; }
  ip_q_release();
  ip_have_prev = 0; ip_nprevup = 0;
  LeaveCriticalSection(&ip_cs);
}
static void ip_drop_refs_nolock(void) {
  ip_q_release();
  ip_reset(&ip_fr[0]); ip_reset(&ip_fr[1]); st_release(&ip_start); st_release(&ip_end);
  if (ip_tmp) { ip_tmp->lpVtbl->Release(ip_tmp); ip_tmp = NULL; }
  ip_have_prev = 0; ip_nprevup = 0;
}
