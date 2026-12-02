/*
 * SAUD System UI -- theme and GDI drawing helpers (UI thread only).
 * The Strikeforce [sf-options] / [sf-osk] palette: dark slate, thin gold frame, cream text.
 */
#ifndef SAUD_SYSUI_DRAW_H
#define SAUD_SYSUI_DRAW_H

#include <windows.h>
#include <string>

namespace sysui {
namespace gfx {

constexpr COLORREF C_BG = RGB(22, 31, 41);
constexpr COLORREF C_GOLD = RGB(201, 170, 104);
constexpr COLORREF C_INNER = RGB(120, 100, 62);
constexpr COLORREF C_CREAM = RGB(242, 230, 201);
constexpr COLORREF C_GREY = RGB(110, 112, 112);
constexpr COLORREF C_ROW = RGB(31, 43, 56);
constexpr COLORREF C_FOCUS = RGB(48, 62, 78);
constexpr COLORREF C_HINT = RGB(150, 140, 120);
constexpr COLORREF C_SUB = RGB(170, 160, 135);
constexpr COLORREF C_KEY = RGB(38, 52, 67);
constexpr COLORREF C_FIELD = RGB(12, 18, 25);

enum Face { F_SERIF = 0, F_UI = 1, F_SYMBOL = 2 };
HFONT font(int px, int weight, Face face);   // cached for the process

struct Painter {
    HDC dc = nullptr;
    double s = 1.0;   // physical pixels per design unit (720p design)
    int px(double v) const {
        const int r = (int)(v * s + (v >= 0 ? 0.5 : -0.5));
        return (v > 0 && r < 1) ? 1 : r;
    }
    RECT rc(double x, double y, double w, double h) const {
        RECT r{px(x), px(y), px(x) + px(w), px(y) + px(h)};
        return r;
    }
    HFONT f(double size, int weight, Face face = F_UI) const { return font(px(size), weight, face); }
    void fill(const RECT& r, COLORREF c) const;
    void frame(const RECT& r, COLORREF c, int t) const;
    void text(const std::wstring& t, RECT r, COLORREF c, HFONT fnt, UINT fmt) const;
    int wrapped_height(const std::wstring& t, HFONT fnt, int width) const;
    int width_of(const std::wstring& t, HFONT fnt) const;
    void panel(const RECT& r) const;                       // slate + gold frame + inner frame
    void row(const RECT& r, bool focus, bool enabled = true) const;
    void bitmap(HBITMAP bmp, int x, int y, int w, int h) const;   // 32bpp premultiplied
    void disc(int cx, int cy, int radius, COLORREF c) const;
};

}  // namespace gfx
}  // namespace sysui

#endif
