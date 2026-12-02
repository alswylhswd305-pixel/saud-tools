"""Unit tests of the Knowledge Recovery Engine (saud.knowledge, saud.toolchain, saud.function_finder).
Synthetic inputs only (temp folders); no game, no project files are modified."""
import json, os, struct, subprocess, sys, tempfile, unittest

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, WS)
from saud import knowledge as K, function_finder as FF  # noqa: E402


def spu_elf(words, va=0x3000):
    """minimal big-endian 32-bit ELF with one executable PT_LOAD holding `words`"""
    code = b"".join(struct.pack(">I", w) for w in words)
    hdr = bytearray(52); hdr[:4] = b"\x7fELF"; hdr[4] = 1; hdr[5] = 2
    struct.pack_into(">I", hdr, 28, 52); struct.pack_into(">H", hdr, 44, 1)
    ph = struct.pack(">IIIIIIII", 1, 84, va, va, len(code), len(code), 5, 4)
    return bytes(hdr) + ph + code


class TestFunctionFinder(unittest.TestCase):
    def test_resume_after_stop(self):
        # stop 0x102 ; bi $lr  -> resume entry = address of the bi
        w = [0x40800103, 0x00000102, 0x35000000, 0x00200000, 0x35000000, 0, 0x00000102, 0x35000000]
        c = FF.resume_candidates(spu_elf(w), lifted_entries=set())
        self.assertEqual(c, [0x3008, 0x301C])

    def test_lifted_entry_is_not_a_candidate(self):
        w = [0x00000102, 0x35000000]
        self.assertEqual(FF.resume_candidates(spu_elf(w), {0x3004}), [])

    def test_plain_return_is_not_a_candidate(self):
        self.assertEqual(FF.resume_candidates(spu_elf([0x35000000, 0x35000000, 0x00200000]), set()), [])


class TestDiagnose(unittest.TestCase):
    def test_real_signatures_match_real_lines(self):
        d = tempfile.mkdtemp()
        lines = ["[spu-smc] microstep img=391227015 pc=0x0AF90 word 0x0400019A not in the microstep set -- handing to the interpreter (steps=1)",
                 "[spu-smc] NEW site #0 img=433674278 entry=0x11D28 stop pc=0x11D54 word 0xB0E6CD1C (steps=11) -- handing to the interpreter",
                 "[fs] open '/dev_flash/sys/external/flashATRAC.pic' -> fd 3",
                 "[cellSaveData] [sf-atomicsave] replace failed (5): old save kept",
                 "harmless line"]
        open(os.path.join(d, "x_stderr.log"), "w").write("\n".join(lines) + "\n")
        files, hits = K.diagnose([d], None, generic_only=True)
        self.assertEqual(len(files), 1)
        self.assertEqual(set(hits), {"spu-interp-microstep", "spu-interp-new-site", "firmware-file-read", "save-replace-failed"})
        self.assertEqual(hits["spu-interp-new-site"]["groups"].most_common(1)[0][0], "433674278 11D28")

    def test_every_signature_compiles_and_has_a_recipe(self):
        for s in K.signatures(None):
            self.assertIn(s["severity"], ("high", "medium", "low", "info"))
            self.assertIn(s.get("recipe", {}).get("type"), ("patch", "command", "spu-relift", "env", "manual"))


class TestPatchReplay(unittest.TestCase):
    def test_argv_and_inplace_patch_replay(self):
        d = tempfile.mkdtemp()
        inp = os.path.join(d, "a.c"); open(inp, "w").write("int x;\n")
        argv = os.path.join(d, "patch_argv.py")
        open(argv, "w").write("import sys\ns=open(sys.argv[1]).read()\nassert '[sf-t]' not in s\nopen(sys.argv[2],'w').write(s+'/* [sf-t] */\\n')\n")
        out = os.path.join(d, "o.c")
        rc, _ = K._run_patch(d, {"script": "patch_argv.py", "convention": "argv IN OUT"}, inp, out)
        self.assertEqual(rc, 0); self.assertIn("[sf-t]", open(out).read())
        inpl = os.path.join(d, "patch_inpl.py")
        open(inpl, "w").write("P = r'C:/nonexistent/x.c'\ns=open(P).read()\nopen(P,'w').write(s+'/* [sf-u] */\\n')\n")
        out2 = os.path.join(d, "o2.c")
        rc, log = K._run_patch(d, {"script": "patch_inpl.py", "convention": "in-place (hard-coded path)"}, inp, out2)
        self.assertEqual(rc, 0, log); self.assertIn("[sf-u]", open(out2).read())
        self.assertEqual(open(inp).read(), "int x;\n")       # the input is never modified


class TestUdiff(unittest.TestCase):
    def test_roundtrip_and_moved_hunk(self):
        a = "".join(f"line {i}\n" for i in range(40))
        b = a.replace("line 10\n", "line 10\n/* [sf-x] new */\n").replace("line 30\n", "")
        d = K._udiff(a.splitlines(True), b.splitlines(True), "f.c")
        self.assertEqual(K.apply_udiff(a, d), b)
        moved = "header\nheader2\n" + a                      # same code shifted down: hunks must still find their place
        self.assertEqual(K.apply_udiff(moved, d), "header\nheader2\n" + b)

    def test_conflict_is_reported(self):
        a = "".join(f"line {i}\n" for i in range(20)); b = a.replace("line 5\n", "line 5 changed\n")
        d = K._udiff(a.splitlines(True), b.splitlines(True), "f.c")
        with self.assertRaises(ValueError):
            K.apply_udiff(a.replace("line 4\n", "other\n"), d)


class TestNormalise(unittest.TestCase):
    def test_pe_timestamp_and_checksum_ignored(self):
        b = bytearray(512); b[:2] = b"MZ"; struct.pack_into("<I", b, 0x3C, 128); b[128:132] = b"PE\0\0"
        b2 = bytearray(b); struct.pack_into("<I", b2, 136, 0x12345678); struct.pack_into("<I", b2, 128 + 24 + 64, 0xABCD)
        self.assertEqual(K._normalise_pe(bytes(b)), K._normalise_pe(bytes(b2)))
        b3 = bytearray(b); b3[300] = 1
        self.assertNotEqual(K._normalise_pe(bytes(b)), K._normalise_pe(bytes(b3)))


class TestJournalParsing(unittest.TestCase):
    def test_sections_and_bullets(self):
        t = "## 3. Failed approaches (do not repeat)\n- first lesson\n  continued\n- second\n\n## 4. Other\ntext\n"
        s = K.journal_sections(t)
        self.assertEqual(K.bullets(s["3. Failed approaches (do not repeat)"]), ["first lesson continued", "second"])


class TestCommands(unittest.TestCase):
    def test_every_subcommand_imports(self):
        for c in ("tools --help", "find-spu --help", "kb --help", "fixdb stats"):
            r = subprocess.run([sys.executable, "-m", "saud"] + c.split(), capture_output=True, text=True, cwd=WS, timeout=120)
            self.assertEqual(r.returncode, 0, c + ": " + r.stderr[-300:])


if __name__ == "__main__":
    unittest.main()
