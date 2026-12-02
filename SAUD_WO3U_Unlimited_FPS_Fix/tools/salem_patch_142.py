import io, sys
def patch(path, pairs):
    s = io.open(path, encoding="utf-8", newline="").read()
    NL = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", NL), new.replace("\n", NL)
        c = s.count(old)
        if c != 1:
            sys.exit("FAIL %s: %d matches for %r" % (path, c, old[:90]))
        s = s.replace(old, new)
    io.open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", path)

patch("src/saud_wo3u.c", [('#define SAUD_VERSION "1.4.1"', '#define SAUD_VERSION "1.4.2"')])
old = 'ini_int("Display", "PanelWithOptions", 1) ? 1 : -1;'
new = 'ini_int("Display", "AutoOpenInOptions", 0) ? 1 : -1;'
patch("src/overlay.c", [(old, new)])
old2 = 'ov_auto_ok > 0 ? "enabled" : "not available for this game build (F10 / L3+R3 still work)"'
new2 = 'ov_auto_ok > 0 ? "enabled" : "off (F10 / L3+R3 still open it)"'
patch("src/overlay.c", [(old2, new2)])
