"""Tests for the 2026-12-02 fixes of the link verifier's Red items (BLJM60313): firmware functions that had no handler,
data words lifted as SPU code, and SPU entries only seen at run time. Synthetic inputs only (no game data)."""
import inspect, io, contextlib, os, re, struct, subprocess, sys, tempfile, unittest

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, WS)
TOOLS = os.path.join(os.path.dirname(WS), "ps3recomp", "tools")
PS3RECOMP = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

from saud import autoconv, link_verifier as lv          # noqa: E402
from saud.spu_overlay import capture_seeds               # noqa: E402
import find_spu_functions as fsf                          # noqa: E402

BI_R0, NOP, DATA = 0x35000000, 0x40200000, 0xA5A5A5A5


def ila(rt, imm):          # SPU ila: 7-bit opcode 0x21, 18-bit immediate, rt
    return (0x21 << 25) | ((imm & 0x3FFFF) << 7) | rt


def image(*words):
    return b"".join(struct.pack(">I", w) for w in words)


def detect(buf):
    with contextlib.redirect_stdout(io.StringIO()):
        funcs, _ = fsf.detect_functions(buf, base_override=0, verbose=False, raw=True)
    return funcs


class SpuFinderDataWords(unittest.TestCase):
    def test_data_word_is_not_an_entry(self):
        # 0x00 loads the ADDRESS of a data block (a string, a header) -- not a continuation into code
        buf = image(ila(3, 0x10), BI_R0, NOP, NOP, DATA, DATA, DATA, DATA)
        starts = {s for s, _ in detect(buf)}
        self.assertNotIn(0x10, starts)
        self.assertEqual(starts, {0x0})

    def test_function_extent_stops_before_data(self):
        # 0x08 is a real continuation (decodes), followed by data: the function must not run into the data
        buf = image(ila(3, 0x08), BI_R0, NOP, DATA, DATA, NOP, BI_R0)
        funcs = dict(detect(buf))
        self.assertIn(0x08, funcs)
        self.assertEqual(funcs[0x08], 0x0C)
        for s, e in funcs.items():
            for a in range(s, e, 4):
                self.assertNotEqual(buf[a:a + 4], struct.pack(">I", DATA), f"data word at 0x{a:X} inside a function")

    def test_decodes(self):
        from spu_disasm import disassemble_spu
        ins = {i.addr: i for i in disassemble_spu(image(NOP, DATA), 0)}
        self.assertTrue(fsf.decodes(ins[0]))
        self.assertFalse(fsf.decodes(ins[4]))

    def test_lifter_stops_when_running_into_data(self):
        with tempfile.TemporaryDirectory() as d:
            raw = os.path.join(d, "img.bin")
            open(raw, "wb").write(image(NOP, NOP, DATA, DATA))
            fj = os.path.join(d, "f.json")
            open(fj, "w").write('[{"start": "0x0", "end": "0x8"}]')
            r = subprocess.run([sys.executable, "-B", os.path.join(TOOLS, "spu_lifter.py"), raw, "--base", "0", "--offset", "0",
                                "--functions", fj, "-o", os.path.join(d, "out")], capture_output=True, text=True, cwd=TOOLS)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            src = open(os.path.join(d, "out", "spu_recomp.c")).read()
            self.assertIn("ran into data, SPU stopped", src)
            self.assertNotIn("spu_unsupported", src)


class OverlayCaptureSeeds(unittest.TestCase):
    def _capture(self, d, img, pc, ls):
        open(os.path.join(d, f"ls_img{img}_pc{pc:X}.txt"), "w").write(f"img {img} pc 0x{pc:05X} lr 0x0\n")
        open(os.path.join(d, f"ls_img{img}_pc{pc:X}.bin"), "wb").write(ls)

    def test_verified_capture_becomes_a_seed(self):
        code = bytes(range(256)) * 4                              # segment at 0x1000, 1 KB
        ls = bytearray(256 * 1024); ls[0x1000:0x1000 + len(code)] = code
        with tempfile.TemporaryDirectory() as d:
            self._capture(d, 7, 0x1100, bytes(ls))                  # same bytes: accepted
            bad = bytearray(ls); bad[0x1204] ^= 0xFF
            self._capture(d, 7, 0x1200, bytes(bad))                 # other code loaded there: rejected
            self._capture(d, 7, 0x9000, bytes(ls))                  # outside the segment: rejected
            self._capture(d, 8, 0x1100, bytes(ls))                  # another image: ignored
            seeds = capture_seeds(d, 7, [(0x1000, code)], log=lambda m: None)
        self.assertEqual(seeds, [0x1100])

    def test_no_capture_dir(self):
        self.assertEqual(capture_seeds(None, 7, [(0, b"\0" * 64)], log=lambda m: None), [])


class FirmwareHandlers(unittest.TestCase):
    NIDS = {"cellFsSetIoBuffer": 0x3140F6E1, "cellMsgDialogOpenErrorCode": 0x3E22CB4B,
            "cellSaveDataListAutoSave": 0x4DD03A4E, "sceNpScoreGetBoardInfoAsync": 0xDDCE7D15,
            "sceNpTrophyAbortHandle": 0x48BD97C7, "cellGameGetDiscContentInfoUpdatePath": 0x2A8E6B92,
            "cellRescSetWaitFlip": 0x0D3C22CE, "sys_prx_register_library": 0x42B23552}

    def test_nids_match_names(self):
        for name, nid in self.NIDS.items():
            self.assertEqual(lv.compute_nid(name), nid, name)

    def test_generated_table_registers_the_library_functions(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "nids.cpp")
            r = subprocess.run([sys.executable, "-I", "-B", os.path.join(TOOLS, "gen_hle_nids.py"), "--all", "--out", out],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            regs, _ = lv.parse_registrations_text(open(out).read())
        for name in ("cellSaveDataListAutoSave", "cellMsgDialogOpenErrorCode", "cellGameGetDiscContentInfoUpdatePath",
                     "cellRescSetWaitFlip", "sceNpTrophyAbortHandle"):
            self.assertIn(self.NIDS[name], regs, name)

    def test_ctx_registrations_the_verifier_reads(self):
        files = {"cellFsSetIoBuffer": os.path.join(PS3RECOMP, "runtime", "ppu", "ppu_fs.cpp"),
                 "sceNpScoreGetBoardInfoAsync": os.path.join(PS3RECOMP, "libs", "network", "sceNpScore.c"),
                 "sys_prx_register_library": os.path.join(WS, "hle_pack", "n22", "saud_missing_hle.inc")}
        for name, path in files.items():
            regs = lv.read_registrations(path)
            self.assertIn(self.NIDS[name], regs, f"{name} in {os.path.basename(path)}")
        src = open(os.path.join(PS3RECOMP, "libs", "system", "cellSaveData.c"), encoding="latin1").read()
        self.assertRegex(src, r'ps3_hle_register_ctx\(0x4DD03A4Eu, "cellSaveDataListAutoSave",\s*ps3_savedata_list_auto_save\)')

    def test_pack_file_is_english(self):
        txt = open(os.path.join(WS, "hle_pack", "n22", "saud_missing_hle.inc"), encoding="utf-8").read()
        self.assertFalse(re.search(r"[^\x00-\x7F]", txt), "non-ASCII text in saud_missing_hle.inc")


class EngineHashes(unittest.TestCase):
    def test_spu_tools_hash_covers_finder_and_disassembler(self):
        src = inspect.getsource(autoconv.Engine._spu_tools_hash)
        self.assertIn("find_spu_functions.py", src)
        self.assertIn("spu_disasm.py", src)
        self.assertIn("SPU_STAGE_VERSION=4", src)

    def test_runtime_src_hash(self):
        h = autoconv.Engine._runtime_src_hash()
        self.assertRegex(h, r"^[0-9a-f]{16}$")
        self.assertEqual(h, autoconv.Engine._runtime_src_hash())


if __name__ == "__main__":
    unittest.main()
