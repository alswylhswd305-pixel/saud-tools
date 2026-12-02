/* sf_dd_count.c -- [2026-12-01] counts the frames that REALLY reach the screen, without admin rights (PresentMon needs
 * them): DXGI desktop duplication of the primary monitor for N seconds. Every new desktop image is copied (every 8th
 * pixel of the whole screen) and hashed; an image that differs from the previous one is a "distinct" frame.
 *   distinct/s   = what the eye sees move (native game frames + any driver-generated frames, e.g. Smooth Motion)
 *   updates/s    = desktop updates delivered to the duplication (includes repeats)
 * The game's own log gives the NATIVE rate (presents/s); distinct/s above that = generated frames.
 *   sf_dd_count.exe SECONDS [OUT.csv]
 * Build: clang-cl /O2 sf_dd_count.c d3d11.lib dxgi.lib
 */
#define COBJMACROS
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <stdio.h>
#include <stdlib.h>
#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "dxguid.lib")

int main(int argc, char** argv)
{
    const double secs = argc > 1 ? atof(argv[1]) : 10.0;
    FILE* csv = argc > 2 ? fopen(argv[2], "w") : NULL;
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    ID3D11Device* dev; ID3D11DeviceContext* ctx; D3D_FEATURE_LEVEL fl;
    if (FAILED(D3D11CreateDevice(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, 0, NULL, 0, D3D11_SDK_VERSION, &dev, &fl, &ctx))) { puts("no d3d11"); return 1; }
    IDXGIDevice* dd; ID3D11Device_QueryInterface(dev, &IID_IDXGIDevice, (void**)&dd);
    IDXGIAdapter* ad; IDXGIDevice_GetAdapter(dd, &ad);
    IDXGIOutput* out; if (FAILED(IDXGIAdapter_EnumOutputs(ad, 0, &out))) { puts("no output"); return 1; }
    IDXGIOutput1* out1; IDXGIOutput_QueryInterface(out, &IID_IDXGIOutput1, (void**)&out1);
    IDXGIOutputDuplication* dup;
    HRESULT hr = IDXGIOutput1_DuplicateOutput(out1, (IUnknown*)dev, &dup);
    if (FAILED(hr)) { printf("DuplicateOutput failed 0x%08lX\n", hr); return 1; }
    DXGI_OUTDUPL_DESC od; IDXGIOutputDuplication_GetDesc(dup, &od);
    const UINT W = od.ModeDesc.Width, H = od.ModeDesc.Height;
    D3D11_TEXTURE2D_DESC sd = {0}; sd.Width = W; sd.Height = H; sd.MipLevels = 1; sd.ArraySize = 1; sd.Format = od.ModeDesc.Format;
    sd.SampleDesc.Count = 1; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    ID3D11Texture2D* stg; ID3D11Device_CreateTexture2D(dev, &sd, NULL, &stg);
    LARGE_INTEGER f, t0, t; QueryPerformanceFrequency(&f); QueryPerformanceCounter(&t0);
    long updates = 0, distinct = 0, timeouts = 0; unsigned long long prev = 0; double last_distinct = -1;
    int hist[8] = {0};   /* gaps between distinct frames, in ms buckets: <6, <10, <14, <20, <25, <40, <70, more */
    for (;;) {
        QueryPerformanceCounter(&t); const double now = (double)(t.QuadPart - t0.QuadPart) / f.QuadPart;
        if (now >= secs) break;
        DXGI_OUTDUPL_FRAME_INFO fi; IDXGIResource* res;
        hr = IDXGIOutputDuplication_AcquireNextFrame(dup, 100, &fi, &res);
        if (hr == DXGI_ERROR_WAIT_TIMEOUT) { timeouts++; continue; }
        if (FAILED(hr)) { printf("acquire failed 0x%08lX\n", hr); break; }
        if (fi.LastPresentTime.QuadPart) {
            updates++;
            ID3D11Texture2D* tex; IDXGIResource_QueryInterface(res, &IID_ID3D11Texture2D, (void**)&tex);
            { static int made = 0; if (!made) { D3D11_TEXTURE2D_DESC td; ID3D11Texture2D_GetDesc(tex, &td); made = 1;
                if (getenv("DD_DBG")) fprintf(stderr, "acquired tex %ux%u fmt %d (mode fmt %d)%c", td.Width, td.Height, (int)td.Format, (int)od.ModeDesc.Format, 10);
                od.ModeDesc.Format = td.Format; td.Usage = D3D11_USAGE_STAGING; td.CPUAccessFlags = D3D11_CPU_ACCESS_READ; td.BindFlags = 0; td.MiscFlags = 0; td.MipLevels = 1; td.ArraySize = 1;
                ID3D11Texture2D_Release(stg); ID3D11Device_CreateTexture2D(dev, &td, NULL, &stg); } }
            ID3D11DeviceContext_CopyResource(ctx, (ID3D11Resource*)stg, (ID3D11Resource*)tex);
            D3D11_MAPPED_SUBRESOURCE m;
            if (SUCCEEDED(ID3D11DeviceContext_Map(ctx, (ID3D11Resource*)stg, 0, D3D11_MAP_READ, 0, &m))) {
                unsigned long long h = 1469598103934665603ull; long nz = 0;
                for (UINT y = 0; y < H; y += 8) { const unsigned* row = (const unsigned*)((const char*)m.pData + (size_t)y * m.RowPitch);
                    if (od.ModeDesc.Format == DXGI_FORMAT_R16G16B16A16_FLOAT) { const unsigned long long* r8 = (const unsigned long long*)row;   /* HDR desktop: 8-byte pixels */
                        for (UINT x = 0; x < W; x += 8) { const unsigned long long v = r8[x] & 0x0000FFC0FFC0FFC0ull; nz += v != 0; h ^= v; h *= 1099511628211ull; } }
                    else for (UINT x = 0; x < W; x += 8) { nz += (row[x] & 0xFFFFFF) != 0; h ^= row[x] & 0x00F8F8F8u; h *= 1099511628211ull; } }
                if (getenv("DD_DBG") && updates <= 5) { const unsigned* c = (const unsigned*)((const char*)m.pData + (size_t)(H/2) * m.RowPitch);
                    fprintf(stderr, "dbg nz %ld upd %ld hash %016llX px %08X %08X pitch %u fmt %d acc %u%c", nz, updates, h, c[W/2], c[W/4], m.RowPitch, (int)od.ModeDesc.Format, fi.AccumulatedFrames, 10); }
                ID3D11DeviceContext_Unmap(ctx, (ID3D11Resource*)stg, 0);
                const double pt = (double)(fi.LastPresentTime.QuadPart - t0.QuadPart) / f.QuadPart;
                if (h != prev) {
                    if (last_distinct >= 0) { const double g = (pt - last_distinct) * 1000.0;
                        hist[g < 6 ? 0 : g < 10 ? 1 : g < 14 ? 2 : g < 20 ? 3 : g < 25 ? 4 : g < 40 ? 5 : g < 70 ? 6 : 7]++; }
                    distinct++; last_distinct = pt; prev = h; }
                if (csv) fprintf(csv, "%.6f,%u,%d\n", pt, fi.AccumulatedFrames, h == prev);
            }
            ID3D11Texture2D_Release(tex);
        }
        IDXGIResource_Release(res); IDXGIOutputDuplication_ReleaseFrame(dup);
    }
    printf("{\"seconds\": %.2f, \"screen\": \"%ux%u@%u/%u\", \"updates_per_s\": %.2f, \"distinct_per_s\": %.2f, \"timeouts\": %ld, "
           "\"gap_ms_hist\": {\"<6\": %d, \"6-10\": %d, \"10-14\": %d, \"14-20\": %d, \"20-25\": %d, \"25-40\": %d, \"40-70\": %d, \">70\": %d}}\n",
           secs, W, H, od.ModeDesc.RefreshRate.Numerator, od.ModeDesc.RefreshRate.Denominator, updates / secs, distinct / secs, timeouts,
           hist[0], hist[1], hist[2], hist[3], hist[4], hist[5], hist[6], hist[7]);
    if (csv) fclose(csv);
    return 0;
}
