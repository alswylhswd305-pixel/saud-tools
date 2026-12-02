/*
 * SAUD System UI -- theme and GDI drawing helpers.
 *
 * Every surface is drawn into a memory DIB and copied in one BitBlt, so nothing flickers and nothing
 * is ever drawn into the game's window or swap chain. Text is ClearType on an opaque background.
 * Georgia is the headline face of the Strikeforce menus; Segoe UI carries game strings (Japanese and
 * other scripts through Windows font linking); Segoe UI Symbol draws the button glyphs.
 */
#include "sysui_draw.h"

#include <map>
#include <tuple>

namespace sysui {
namespace gfx {

HFONT font(int px, int weight, Face face) {
    static std::map<std::tuple<int, int, int>, HFONT> cache;
    if (px < 6) px = 6;
    const auto key = std::make_tuple(px, weight, (int)face);
    auto it = cache.find(key);
    if (it != cache.end()) return it->second;
    static const wchar_t* const faces[] = {L"Georgia", L"Segoe UI", L"Segoe UI Symbol"};
    HFONT h = CreateFontW(-px, 0, 0, 0, weight, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_TT_PRECIS,
                          CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, faces[face]);
    cache[key] = h;
    return h;
}

void Painter::fill(const RECT& r, COLORREF c) const {
    SetDCBrushColor(dc, c);
    FillRect(dc, &r, (HBRUSH)GetStockObject(DC_BRUSH));
}

void Painter::frame(const RECT& r, COLORREF c, int t) const {
    if (t < 1) t = 1;
    RECT a{r.left, r.top, r.right, r.top + t};
    fill(a, c);
    a = {r.left, r.bottom - t, r.right, r.bottom};
    fill(a, c);
    a = {r.left, r.top, r.left + t, r.bottom};
    fill(a, c);
    a = {r.right - t, r.top, r.right, r.bottom};
    fill(a, c);
}

void Painter::text(const std::wstring& t, RECT r, COLORREF c, HFONT fnt, UINT fmt) const {
    HGDIOBJ old = SelectObject(dc, fnt);
    SetTextColor(dc, c);
    SetBkMode(dc, TRANSPARENT);
    DrawTextW(dc, t.c_str(), (int)t.size(), &r, fmt | DT_NOPREFIX);
    SelectObject(dc, old);
}

int Painter::wrapped_height(const std::wstring& t, HFONT fnt, int width) const {
    HGDIOBJ old = SelectObject(dc, fnt);
    RECT r{0, 0, width, 0};
    DrawTextW(dc, t.c_str(), (int)t.size(), &r, DT_CALCRECT | DT_WORDBREAK | DT_NOPREFIX);
    SelectObject(dc, old);
    return r.bottom - r.top;
}

int Painter::width_of(const std::wstring& t, HFONT fnt) const {
    if (t.empty()) return 0;
    HGDIOBJ old = SelectObject(dc, fnt);
    SIZE sz{};
    GetTextExtentPoint32W(dc, t.c_str(), (int)t.size(), &sz);
    SelectObject(dc, old);
    return sz.cx;
}

void Painter::panel(const RECT& r) const {
    fill(r, C_BG);
    frame(r, C_GOLD, px(2));
    RECT in{r.left + px(6), r.top + px(6), r.right - px(6), r.bottom - px(6)};
    frame(in, C_INNER, 1);
}

void Painter::row(const RECT& r, bool focus, bool enabled) const {
    fill(r, focus && enabled ? C_FOCUS : C_ROW);
    if (focus && enabled) frame(r, C_GOLD, 1);
}

void Painter::bitmap(HBITMAP bmp, int x, int y, int w, int h) const {
    if (!bmp) return;
    HDC m = CreateCompatibleDC(dc);
    HGDIOBJ old = SelectObject(m, bmp);
    BLENDFUNCTION bf{AC_SRC_OVER, 0, 255, AC_SRC_ALPHA};
    AlphaBlend(dc, x, y, w, h, m, 0, 0, w, h, bf);
    SelectObject(m, old);
    DeleteDC(m);
}

void Painter::disc(int cx, int cy, int radius, COLORREF c) const {
    SetDCBrushColor(dc, c);
    SetDCPenColor(dc, c);
    HGDIOBJ ob = SelectObject(dc, GetStockObject(DC_BRUSH));
    HGDIOBJ op = SelectObject(dc, GetStockObject(DC_PEN));
    Ellipse(dc, cx - radius, cy - radius, cx + radius, cy + radius);
    SelectObject(dc, ob);
    SelectObject(dc, op);
}

}  // namespace gfx
}  // namespace sysui
