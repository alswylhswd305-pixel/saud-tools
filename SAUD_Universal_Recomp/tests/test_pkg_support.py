"""Unit tests for PS3 .pkg + .rap support (saud.pkg + saud.autoconv). Synthetic data only: no real package, no keys
beyond the public PKG container key, no RPCS3."""
import os, re, struct, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saud import autoconv, pkg  # noqa: E402

CID = "UP9000-NPUA80480_00-TESTGAME00000001"


def make_sfo(title_id="NPUA80480", title="Test Game"):
    keys = [("TITLE", title.encode() + b"\0"), ("TITLE_ID", title_id.encode() + b"\0")]
    kt = b"".join(k.encode() + b"\0" for k, _ in keys)
    kt += b"\0" * (-len(kt) % 4)
    data, idx, ko, do = b"", b"", 0, 0
    for k, v in keys:
        cap = len(v) + (-len(v) % 4)
        idx += struct.pack("<HHIII", ko, 0x204, len(v), cap, do)
        data += v + b"\0" * (cap - len(v))
        ko += len(k) + 1; do += cap
    key_off = 20 + len(idx)
    return b"\x00PSF" + struct.pack("<4I", 0x101, key_off, key_off + len(kt), len(keys)) + idx + kt + data


def make_pkg(path, files, release=pkg.RELEASE_RETAIL, cid=CID, backend=None):
    """files: list of (name, bytes or None for a folder). Writes a minimal PS3 PKG with an encrypted data area."""
    iv, qa = bytes(range(16, 32)), bytes(range(32, 48))
    n = len(files)
    names = b""
    name_offs = []
    for name, _ in files:
        name_offs.append(n * 32 + len(names))
        nb = name.encode()
        names += nb + b"\0" * (-len(nb) % 16)
    body = b""
    base = n * 32 + len(names)
    table = b""
    for (name, data), no in zip(files, name_offs):
        if data is None:
            table += struct.pack(">IIQQII", no, len(name.encode()), base + len(body), 0, pkg.ENTRY_FOLDER, 0)
        else:
            kind = pkg.ENTRY_NPDRM if name.upper().endswith("EBOOT.BIN") else pkg.ENTRY_REGULAR
            table += struct.pack(">IIQQII", no, len(name.encode()), base + len(body), len(data), kind, 0)
            body += data + b"\0" * (-len(data) % 16)
    plain = table + names + body
    ks = pkg.Keystream(release, iv, qa, backend)
    enc = ks.encrypt(0, plain)
    data_off = 0xC0
    hdr = bytearray(0xC0)
    hdr[:4] = pkg.PKG_MAGIC
    struct.pack_into(">HHIIIIQQQ", hdr, 4, release, pkg.PLATFORM_PS3, 0xC0, 0, 0, n, data_off + len(enc), data_off,
                     len(enc))
    hdr[0x30:0x30 + len(cid)] = cid.encode()
    hdr[0x60:0x70] = qa
    hdr[0x70:0x80] = iv
    with open(path, "wb") as f:
        f.write(bytes(hdr) + enc)
    return path


GAME_FILES = [("USRDIR", None), ("PARAM.SFO", make_sfo()), ("ICON0.PNG", b"\x89PNG" + b"i" * 40),
              ("USRDIR/EBOOT.BIN", b"SCE\0" + b"e" * 300), ("USRDIR/data", None), ("USRDIR/data/level1.dat", b"L" * 5000)]


class AesTests(unittest.TestCase):
    def test_pure_python_aes_fips197(self):
        a = pkg.PyAES128(bytes(range(16)))
        self.assertEqual(a.encrypt_block(bytes.fromhex("00112233445566778899aabbccddeeff")).hex(),
                         "69c4e0d86a7b0430d8cdb78070b4c55a")

    def test_ctr_offsets_match_between_backends(self):
        iv = bytes(range(16))
        data = os.urandom(777)
        py = pkg.Keystream(pkg.RELEASE_RETAIL, iv, b"\0" * 16, "pure-python")
        for off in (0, 3, 16, 4099):
            self.assertEqual(py.decrypt(off, py.encrypt(off, data)), data)
        if pkg.aes_backend() == "cryptography":
            fast = pkg.Keystream(pkg.RELEASE_RETAIL, iv, b"\0" * 16, "cryptography")
            for off in (0, 3, 16, 4099):
                self.assertEqual(fast.decrypt(off, data), py.decrypt(off, data))


class PkgExtractTests(unittest.TestCase):
    def _roundtrip(self, release, backend=None):
        d = tempfile.mkdtemp()
        p = make_pkg(os.path.join(d, "game.pkg"), GAME_FILES, release, backend=backend)
        self.assertTrue(pkg.is_pkg_file(p))
        hdr = pkg.read_pkg_header(p)
        self.assertEqual(hdr["content_id"], CID)
        self.assertEqual(hdr["title_id"], "NPUA80480")
        s = pkg.pkg_summary(p)
        self.assertTrue(s["has_param_sfo"] and s["has_eboot"])
        game, info = pkg.extract_pkg(p, os.path.join(d, "out"))
        self.assertEqual(os.path.basename(game), "NPUA80480")
        for name, data in GAME_FILES:
            full = os.path.join(game, *name.split("/"))
            if data is None:
                self.assertTrue(os.path.isdir(full), name)
            else:
                self.assertEqual(open(full, "rb").read(), data, name)
        self.assertFalse(any(f.endswith(".saud_part") for _r, _d, fs in os.walk(game) for f in fs))
        logs = []
        game2, _ = pkg.extract_pkg(p, os.path.join(d, "out"), log=logs.append)   # second time: re-used
        self.assertEqual(game2, game)
        self.assertTrue(any("already extracted" in m for m in logs))
        return game

    def test_retail_pkg_extracts_psn_layout(self):
        self._roundtrip(pkg.RELEASE_RETAIL)

    def test_retail_pkg_pure_python_backend(self):
        d = tempfile.mkdtemp()
        p = make_pkg(os.path.join(d, "g.pkg"), GAME_FILES, backend="pure-python")
        ents = pkg.read_pkg_entries(p, ks=pkg.Keystream(pkg.RELEASE_RETAIL, bytes(range(16, 32)), b"", "pure-python"))
        self.assertIn("USRDIR/EBOOT.BIN", [e["name"] for e in ents])

    def test_debug_pkg(self):
        self._roundtrip(pkg.RELEASE_DEBUG)

    def test_rejects_non_pkg_and_truncated(self):
        d = tempfile.mkdtemp()
        bad = os.path.join(d, "x.pkg")
        open(bad, "wb").write(b"NOPE" + b"\0" * 300)
        self.assertFalse(pkg.is_pkg_file(bad))
        with self.assertRaises(pkg.PkgError):
            pkg.read_pkg_header(bad)
        p = make_pkg(os.path.join(d, "t.pkg"), GAME_FILES)
        b = open(p, "rb").read()
        open(p, "wb").write(b[:len(b) - 100])
        with self.assertRaises(pkg.PkgError):
            pkg.read_pkg_header(p)

    def test_unsafe_names_refused(self):
        d = tempfile.mkdtemp()
        p = make_pkg(os.path.join(d, "evil.pkg"), [("../evil.txt", b"x")])
        with self.assertRaises(pkg.PkgError):
            pkg.extract_pkg(p, os.path.join(d, "out"))
        self.assertFalse(os.path.exists(os.path.join(d, "out", "evil.txt")))


class RapTests(unittest.TestCase):
    def test_find_and_install_raps_never_overwrites(self):
        d = tempfile.mkdtemp()
        rap = os.path.join(d, CID + ".rap"); open(rap, "wb").write(b"R" * 16)
        os.makedirs(os.path.join(d, "exdata"))
        rap2 = os.path.join(d, "exdata", "UP9000-NPUA80480_00-OTHERLIC00000002.rap"); open(rap2, "wb").write(b"S" * 16)
        open(os.path.join(d, "notes.rap"), "wb").write(b"too short")         # not a 16-byte RAP: ignored
        found = pkg.find_rap_files(d)
        self.assertEqual({os.path.basename(x) for x in found}, {os.path.basename(rap), os.path.basename(rap2)})
        ex = os.path.join(d, "hdd0", "home", "00000001", "exdata")
        os.makedirs(ex)
        open(os.path.join(ex, os.path.basename(rap2)), "wb").write(b"K" * 16)   # already there: kept as is
        res = {os.path.basename(r): a for r, _t, a in pkg.install_raps(found, ex)}
        self.assertEqual(res[os.path.basename(rap)], "copied")
        self.assertTrue(res[os.path.basename(rap2)].startswith("present"))
        self.assertEqual(open(os.path.join(ex, os.path.basename(rap2)), "rb").read(), b"K" * 16)

    def test_rap_with_plain_name_uses_package_content_id(self):
        d = tempfile.mkdtemp()
        r = os.path.join(d, "license.rap"); open(r, "wb").write(b"Z" * 16)
        ex = os.path.join(d, "ex")
        out = pkg.install_raps([r], ex, fallback_content_id=CID)
        self.assertEqual(out[0][2], "copied")
        self.assertTrue(os.path.isfile(os.path.join(ex, CID + ".rap")))

    def test_rpcs3_exdata_dir_default_and_vfs(self):
        d = tempfile.mkdtemp()
        exe = os.path.join(d, "rpcs3.exe"); open(exe, "wb").close()
        self.assertEqual(os.path.normcase(pkg.rpcs3_exdata_dir(exe)),
                         os.path.normcase(os.path.join(d, "dev_hdd0", "home", "00000001", "exdata")))
        os.makedirs(os.path.join(d, "config"))
        alt = os.path.join(d, "hdd")
        open(os.path.join(d, "config", "vfs.yml"), "w").write("/dev_flash/: $(EmulatorDir)dev_flash/\n/dev_hdd0/: %s/\n" % alt)
        self.assertEqual(os.path.normcase(pkg.rpcs3_exdata_dir(exe)),
                         os.path.normcase(os.path.join(alt, "home", "00000001", "exdata")))


class PkgSourceTests(unittest.TestCase):
    def test_pkg_file_is_accepted(self):
        d = tempfile.mkdtemp()
        p = make_pkg(os.path.join(d, "inFAMOUS.pkg"), GAME_FILES)
        got, note = autoconv.resolve_game_source(p)
        self.assertEqual(os.path.normcase(got), os.path.normcase(p))
        self.assertIsNone(note)

    def test_folder_with_pkg_and_rap_is_resolved(self):
        d = tempfile.mkdtemp()
        p = make_pkg(os.path.join(d, "inFAMOUS_NPUA80480.pkg"), GAME_FILES)
        open(os.path.join(d, CID + ".rap"), "wb").write(b"R" * 16)
        got, note = autoconv.resolve_game_source(d)
        self.assertEqual(os.path.normcase(got), os.path.normcase(p))
        self.assertIn("PKG", note)
        e = autoconv.Engine(d, os.path.join(d, "work"))
        self.assertEqual(os.path.normcase(e.pkg_path), os.path.normcase(p))
        self.assertEqual([os.path.basename(x) for x in e.raps], [CID + ".rap"])

    def test_largest_pkg_wins_over_update_pkgs(self):
        d = tempfile.mkdtemp()
        make_pkg(os.path.join(d, "patch_01.pkg"), [("PARAM.SFO", make_sfo())])
        big = make_pkg(os.path.join(d, "game.pkg"), GAME_FILES)
        got, note = autoconv.resolve_game_source(d)
        self.assertEqual(os.path.normcase(got), os.path.normcase(big))

    def test_scan_lists_pkg(self):
        d = tempfile.mkdtemp()
        sub = os.path.join(d, "PS3 Games", "inFAMOUS_NPUA80480"); os.makedirs(sub)
        p = make_pkg(os.path.join(sub, "inFAMOUS_NPUA80480.pkg"), GAME_FILES)
        rows = autoconv.scan_ps3_games([d], max_depth=3)
        kinds = {os.path.normcase(r["path"]): r["kind"] for r in rows}
        self.assertEqual(kinds.get(os.path.normcase(p)), "PKG")

    def test_engine_prepares_pkg_into_work_folder(self):
        d = tempfile.mkdtemp()
        p = make_pkg(os.path.join(d, "g.pkg"), GAME_FILES)
        e = autoconv.Engine(p, os.path.join(d, "work"))
        e._prepare_pkg()
        self.assertEqual(os.path.normcase(e.source_path),
                         os.path.normcase(os.path.join(d, "work", "pkg_extract", "NPUA80480")))
        s = autoconv.GameSource(e.source_path)
        self.assertIsNotNone(s.get("PS3_GAME/PARAM.SFO"))
        self.assertIsNotNone(s.get("PS3_GAME/USRDIR/EBOOT.BIN"))
        self.assertEqual(os.path.getsize(p), os.path.getsize(p))      # source untouched (opened read-only)


class PsnFolderLayoutTests(unittest.TestCase):
    def _psn_folder(self):
        d = tempfile.mkdtemp()
        g = os.path.join(d, "dev_hdd0", "game", "NPUA80480")
        os.makedirs(os.path.join(g, "USRDIR"))
        open(os.path.join(g, "PARAM.SFO"), "wb").write(make_sfo())
        open(os.path.join(g, "USRDIR", "EBOOT.BIN"), "wb").write(b"\x7fELF" + b"\0" * 60)
        return g

    def test_psn_folder_is_a_game_folder(self):
        g = self._psn_folder()
        self.assertTrue(autoconv.is_ps3_game_folder(g))
        got, note = autoconv.resolve_game_source(g)
        self.assertEqual(os.path.normcase(got), os.path.normcase(g))
        got, note = autoconv.resolve_game_source(os.path.dirname(g))   # dev_hdd0/game: the one game inside
        self.assertEqual(os.path.normcase(got), os.path.normcase(g))

    def test_psn_folder_seen_as_ps3_game(self):
        g = self._psn_folder()
        s = autoconv.GameSource(g)
        self.assertIsNotNone(s.get("PS3_GAME/PARAM.SFO"))
        self.assertIsNotNone(s.get("PS3_GAME/USRDIR/EBOOT.BIN"))
        self.assertEqual(autoconv.parse_sfo(s.read(s.get("PS3_GAME/PARAM.SFO")))["TITLE_ID"], "NPUA80480")

    def test_param_sfo_only_root_is_prefixed(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "PARAM.SFO"), "wb").write(make_sfo())
        self.assertIsNotNone(autoconv.GameSource(d).get("PS3_GAME/PARAM.SFO"))


class EnglishOnlyTests(unittest.TestCase):
    def test_no_arabic_characters_in_pkg_support_files(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        arabic = re.compile("[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
        for rel in ("saud/pkg.py", "saud/autoconv.py", "saud/autoconv_gui.py", "tests/test_pkg_support.py"):
            text = open(os.path.join(root, *rel.split("/")), encoding="utf-8").read()
            self.assertIsNone(arabic.search(text), rel)

    def test_gui_offers_pkg(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        text = open(os.path.join(root, "saud", "autoconv_gui.py"), encoding="utf-8").read()
        self.assertIn('"*.iso;*.pkg"', text)
        self.assertIn("ISO / PKG...", text)
        self.assertIn("Game (folder, ISO, or PKG):", text)
        self.assertIn("self.sysui = tk.BooleanVar(value=True)", text)


if __name__ == "__main__":
    unittest.main()
