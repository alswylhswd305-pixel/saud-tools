"""Unit tests for saud.link_verifier (Green / Yellow / Red classification)."""
import json
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from saud import link_verifier as lv  # noqa: E402
from saud.link_verifier import GREEN, YELLOW, RED  # noqa: E402


class SegmentRules(unittest.TestCase):
    ELF = {"vaddr": 0x10000, "filesz": 0x100, "memsz": 0x100, "flags": 5, "offset": 0}

    def test_green_exact(self):
        img = {"vaddr": 0x10000, "filesz": 0x100, "memsz": 0x100, "flags": 0x400005, "offset": 0}
        self.assertEqual(lv.classify_segment(self.ELF, img)[0], GREEN)

    def test_yellow_permission_difference(self):
        img = {"vaddr": 0x10000, "filesz": 0x100, "memsz": 0x100, "flags": 6, "offset": 0}
        self.assertEqual(lv.classify_segment(self.ELF, img)[0], YELLOW)

    def test_red_size_mismatch_and_missing(self):
        img = {"vaddr": 0x10000, "filesz": 0x100, "memsz": 0x200, "flags": 5, "offset": 0}
        self.assertEqual(lv.classify_segment(self.ELF, img)[0], RED)
        self.assertEqual(lv.classify_segment(self.ELF, None)[0], RED)


class FunctionRules(unittest.TestCase):
    def test_green(self):
        self.assertEqual(lv.classify_function(True, True, True, True, True, True)[0], GREEN)

    def test_yellow_cases(self):
        self.assertEqual(lv.classify_function(True, True, True, True, False, True)[0], YELLOW)
        self.assertEqual(lv.classify_function(True, True, True, True, True, False)[0], YELLOW)
        self.assertEqual(lv.classify_function(True, True, None, True, True, True)[0], YELLOW)
        self.assertEqual(lv.classify_function(True, True, True, True, True, None)[0], YELLOW)

    def test_red_cases(self):
        self.assertEqual(lv.classify_function(True, True, True, False, False, False)[0], RED)
        self.assertEqual(lv.classify_function(False, True, True, True, True, True)[0], RED)
        self.assertEqual(lv.classify_function(True, False, True, True, True, True)[0], RED)
        self.assertEqual(lv.classify_function(True, True, False, True, True, True)[0], RED)


class ExtraAndOrderRules(unittest.TestCase):
    def test_extra(self):
        self.assertEqual(lv.classify_extra(True, True, True, True, True, False)[0], GREEN)
        self.assertEqual(lv.classify_extra(True, True, False, True, True, False)[0], YELLOW)
        self.assertEqual(lv.classify_extra(True, True, True, True, False, False)[0], YELLOW)
        self.assertEqual(lv.classify_extra(False, True, True, True, True, False)[0], RED)
        self.assertEqual(lv.classify_extra(True, True, True, True, True, True)[0], RED)

    def test_order(self):
        self.assertEqual(lv.classify_order(True, True, True)[0], GREEN)
        self.assertEqual(lv.classify_order(True, False, True)[0], YELLOW)
        self.assertEqual(lv.classify_order(False, True, True)[0], RED)
        self.assertEqual(lv.classify_order(True, True, False)[0], RED)
        st, why = lv.classify_order(True, False, True, icf_folded=True)
        self.assertEqual(st, GREEN)
        self.assertIn("ICF", why)

    def test_increasing_members(self):
        self.assertEqual(lv.increasing_members([1, 2, 3, 4]), {0, 1, 2, 3})
        keep = lv.increasing_members([1, 2, 99, 3, 4])
        self.assertEqual(keep, {0, 1, 3, 4})
        self.assertEqual(lv.increasing_members([]), set())


class ImportRules(unittest.TestCase):
    def test_green(self):
        self.assertEqual(lv.classify_import(True, True, True, False)[0], GREEN)
        self.assertEqual(lv.classify_import(True, False, True, True)[0], GREEN)

    def test_yellow(self):
        self.assertEqual(lv.classify_import(True, True, False, False)[0], YELLOW)
        self.assertEqual(lv.classify_import(True, True, None, False)[0], YELLOW)
        self.assertEqual(lv.classify_import(True, False, False, True)[0], YELLOW)

    def test_red(self):
        self.assertEqual(lv.classify_import(True, False, False, False)[0], RED)
        self.assertEqual(lv.classify_import(False, True, True, False)[0], RED)


class SpuRules(unittest.TestCase):
    def test_program(self):
        self.assertEqual(lv.classify_spu_program(True, "registered", 10, 10, False)[0], GREEN)
        self.assertEqual(lv.classify_spu_program(True, "registered", 4, 10, False)[0], YELLOW)
        self.assertEqual(lv.classify_spu_program(True, "registered", 0, 10, False)[0], RED)
        self.assertEqual(lv.classify_spu_program(True, "unsupported", 0, 0, True)[0], GREEN)
        self.assertEqual(lv.classify_spu_program(True, "unsupported", 0, 0, False)[0], RED)
        self.assertEqual(lv.classify_spu_program(False, "registered", 10, 10, False)[0], RED)

    def test_overlay_part(self):
        self.assertEqual(lv.classify_overlay_part(True, 0, 0, 100, 100)[0], GREEN)
        self.assertEqual(lv.classify_overlay_part(True, 0, 0, 100, 90)[0], YELLOW)
        self.assertEqual(lv.classify_overlay_part(True, 1, 0, 100, 100)[0], RED)
        self.assertEqual(lv.classify_overlay_part(True, 0, 3, 100, 100)[0], RED)
        self.assertEqual(lv.classify_spu_capture(True, True)[0], GREEN)
        st, why = lv.classify_spu_capture(False, True)
        self.assertEqual(st, RED)
        self.assertIn("missed", why)
        self.assertEqual(lv.classify_spu_capture(False, False)[0], RED)


def build_elf(path):
    """Tiny big-endian 64-bit PS3-style ELF: code segment 0x10000 (0x100 bytes)
    and a data segment 0x20000 holding two OPD descriptors."""
    code = b"\x60\x00\x00\x00" * 64                                  # 256 bytes of nops
    opd = struct.pack(">II", 0x10000, 0x20800) + struct.pack(">II", 0x10040, 0x20800)
    phoff, phsz = 64, 56
    code_off = 0x200
    data_off = code_off + len(code)
    ehdr = b"\x7fELF" + bytes([2, 2, 1, 0]) + b"\0" * 8
    ehdr += struct.pack(">HHIQQQIHHHHHH", 2, 21, 1, 0x10000, phoff, 0, 0, 64, phsz, 2, 64, 0, 0)
    ph1 = struct.pack(">IIQQQQQQ", 1, 5, code_off, 0x10000, 0x10000, len(code), len(code), 0x10000)
    ph2 = struct.pack(">IIQQQQQQ", 1, 6, data_off, 0x20000, 0x20000, len(opd), len(opd), 0x10000)
    blob = ehdr + ph1 + ph2
    blob += b"\0" * (code_off - len(blob)) + code + opd
    with open(path, "wb") as fh:
        fh.write(blob)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


class EndToEnd(unittest.TestCase):
    def make_project(self, root, with_map=True):
        os.makedirs(os.path.join(root, "elf"))
        build_elf(os.path.join(root, "elf", "EBOOT.elf"))
        write(os.path.join(root, "out", "T.image.json"), json.dumps([
            {"vaddr": "0x10000", "filesz": "0x100", "memsz": "0x100", "flags": 5, "file_offset": "0x200"},
            {"vaddr": "0x20000", "filesz": "0x10", "memsz": "0x10", "flags": 6, "file_offset": "0x300"}]))
        # f0: perfect, f1: not in the function table (RED), f2: in table but not linked (YELLOW)
        write(os.path.join(root, "out", "T.functions.json"), json.dumps([
            {"start": "0x10000", "end": "0x10040", "toc": "0x20800", "opd": "0x20000"},
            {"start": "0x10040", "end": "0x10080", "toc": "0x20800", "opd": "0x20008"},
            {"start": "0x10080", "end": "0x100c0", "toc": "0x20800"}]))
        write(os.path.join(root, "out", "T.loader.json"), json.dumps(
            {"entry_opd": "0x20000", "entry_code": "0x10000", "module_toc": "0x20800"}))
        write(os.path.join(root, "out", "T.imports.json"), json.dumps([
            {"library": "libA", "nid": "0x11111111", "stub": "0x10010"},
            {"library": "libA", "nid": "0x22222222", "stub": "0x10010"},
            {"library": "libA", "nid": "0x33333333", "stub": "0x99999999"}]))
        write(os.path.join(root, "project", "recompiled", "ppu_recomp_000.cpp"),
              'const func_entry function_table[] = {\n'
              '    { 0x00010000ULL, func_00010000, "func_00010000" },\n'
              '    { 0x00010080ULL, func_00010080, "func_00010080" },\n'
              '};\n')
        write(os.path.join(root, "project", "recompiled", "ppu_hle_nids.cpp"),
              'void r(){ ps3_hle_register(0x11111111u, "alpha", (void*)alpha);\n'
              ' ps3_hle_register(0x33333333u, "gamma", (void*)gamma); }\n')
        if with_map:
            write(os.path.join(root, "build", "T.map"),
                  " 0001:00000010       ?func_00010000@@YAXPEAUppu_context@@@Z 0000000140001010 a.obj\n"
                  " 0001:00000200       alpha                  0000000140001200 rt.obj\n")

    def test_end_to_end_classification(self):
        with tempfile.TemporaryDirectory() as root:
            self.make_project(root)
            rep = lv.verify(root)
            by = dict((i.name, i) for i in rep.items if i.category == lv.CAT_FUNCS)
            self.assertEqual(by["func_00010000"].status, GREEN)
            self.assertEqual(by["func_00010040"].status, RED)      # missing from table
            self.assertEqual(by["func_00010080"].status, YELLOW)   # table entry, no linked symbol
            imports = [i for i in rep.items if i.category == lv.CAT_IMPORTS]
            self.assertEqual(imports[0].status, GREEN)       # registered + handler linked
            self.assertEqual(imports[1].status, RED)         # no handler
            self.assertEqual(imports[2].status, RED)         # stub outside ELF
            seg = [i.status for i in rep.items if i.category == lv.CAT_SEGMENTS]
            self.assertEqual(seg, [GREEN, GREEN])
            total = rep.counts()
            self.assertEqual(sum(total.values()), len(rep.items))
            self.assertGreater(total[GREEN], 0)
            self.assertGreater(total[YELLOW], 0)
            self.assertGreater(total[RED], 0)

    def test_reports_render_in_english(self):
        with tempfile.TemporaryDirectory() as root:
            self.make_project(root)
            rep = lv.verify(root)
            text = lv.render_text(rep)
            page = lv.render_html(rep)
            data = json.dumps(rep.to_dict())
            for blob in (text, page, data):
                self.assertTrue(all(ord(ch) < 128 for ch in blob), "report must be plain English/ASCII")
            self.assertIn("GREEN", text)
            self.assertIn("TOTAL", text)

    def test_no_map_never_reaches_green_for_link(self):
        with tempfile.TemporaryDirectory() as root:
            self.make_project(root, with_map=False)
            rep = lv.verify(root)
            by = dict((i.name, i) for i in rep.items if i.category == lv.CAT_FUNCS)
            self.assertEqual(by["func_00010000"].status, YELLOW)

    def test_missing_elf_raises(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(FileNotFoundError):
                lv.verify(root)


class RegistrationParsing(unittest.TestCase):
    def test_compute_nid_known_vectors(self):
        self.assertEqual(lv.compute_nid("_cellGcmInitBody"), 0x15BAE46B)
        self.assertEqual(lv.compute_nid("sys_ppu_thread_create"), 0x24A1EA07)
        self.assertEqual(lv.compute_nid("cellFsGetDirectoryEntries"), 0x9B882495)

    def test_hex_and_compute_and_table_forms(self):
        text = (
            'ps3_hle_register_ctx(0x15BAE46Bu, "_cellGcmInitBody", hle_cellGcmInitBody);\n'
            'ps3_hle_register_ctx(ps3_compute_nid("cellFsRmdir"), "cellFsRmdir", cellFsRmdir);\n'
            'static const T t[] = {\n'
            '    {0x0247C69Eu, "cellSailGraphicsAdapterGetFrame[sfm]", h_gfx_get_frame},\n'
            '};\n'
        )
        out, _src = lv.parse_registrations_text(text, "unit")
        self.assertIn(0x15BAE46B, out)
        self.assertEqual(out[0x15BAE46B][0][1], "hle_cellGcmInitBody")
        self.assertIn(lv.compute_nid("cellFsRmdir"), out)
        self.assertIn(0x0247C69E, out)
        self.assertEqual(out[0x0247C69E][0][1], "h_gfx_get_frame")

    def test_handler_is_linked_uses_map_names_only(self):
        names = {"hle_cellGcmInitBody", "h_gfx_get_frame"}
        self.assertTrue(lv.handler_is_linked([("_cellGcmInitBody", "hle_cellGcmInitBody")], names))
        self.assertFalse(lv.handler_is_linked([("_cellGcmInitBody", "missing_fn")], names))
        self.assertIsNone(lv.handler_is_linked([("_cellGcmInitBody", "hle_cellGcmInitBody")], None))

    def test_cxx_qualified_handler_names(self):
        text = (
            'ps3_hle_register_ctx(0x2AD091C6u, "UCS2stoUTF8s[sf-port]", sf_l10n::hle_ucs2_to_utf8s);\n'
            'ps3_hle_register_ctx(0xF244E799u, "_cellSpursCreateJobQueue[saud-jq]", saud_jq::h_create);\n'
            'static const T t[] = {{0x5F7C7A6Fu, "cellSailPlayerSetParameter[saud]", saud_hle::h_player_set_parameter}};\n'
        )
        out, _src = lv.parse_registrations_text(text, "unit")
        self.assertEqual(out[0x2AD091C6][0][1], "sf_l10n::hle_ucs2_to_utf8s")
        self.assertEqual(out[0xF244E799][0][1], "saud_jq::h_create")
        self.assertEqual(out[0x5F7C7A6F][0][1], "saud_hle::h_player_set_parameter")
        # read_map demangled-lite keeps the bare ident; also accept raw MSVC spelling
        names = {"hle_ucs2_to_utf8s", "?h_create@saud_jq@@YAXPEAUppu_context@@@Z"}
        self.assertTrue(lv.handler_is_linked(out[0x2AD091C6], names))
        self.assertTrue(lv.handler_is_linked(out[0xF244E799], names))
        self.assertFalse(lv.handler_is_linked(out[0x5F7C7A6F], names))


class RecognitionEndToEnd(unittest.TestCase):
    def test_icf_extension_overlay_and_missed_pc(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "elf"))
            build_elf(os.path.join(root, "elf", "EBOOT.elf"))
            write(os.path.join(root, "out", "T.image.json"), json.dumps([
                {"vaddr": "0x10000", "filesz": "0x100", "memsz": "0x100", "flags": 5, "file_offset": "0x200"},
                {"vaddr": "0x20000", "filesz": "0x10", "memsz": "0x10", "flags": 6, "file_offset": "0x300"}]))
            write(os.path.join(root, "out", "T.functions.json"), json.dumps([
                {"start": "0x10000", "end": "0x10040", "toc": "0x20800", "opd": "0x20000"},
                {"start": "0x10040", "end": "0x10080", "toc": "0x20800", "opd": "0x20008"},
                {"start": "0x10080", "end": "0x100c0", "toc": "0x20800"}]))
            write(os.path.join(root, "out", "T.loader.json"), json.dumps(
                {"entry_opd": "0x20000", "entry_code": "0x10000", "module_toc": "0x20800"}))
            write(os.path.join(root, "out", "T.imports.json"), json.dumps([
                {"library": "cellSpurs", "nid": "0x8A85674D", "stub": "0x10010"},
                {"library": "sys_fs", "nid": "0x2796FDF3", "stub": "0x10010"},
                # a NID registered nowhere: compute_nid("saud_test_never_registered_import"). (It used to be 0x3140F6E1,
                # cellFsSetIoBuffer, which ppu_fs.cpp -- read by the verifier -- really registers since 2026-12-02.)
                {"library": "missing", "nid": "0x4ECF3D06", "stub": "0x10010"}]))
            write(os.path.join(root, "project", "recompiled", "ppu_recomp_000.cpp"),
                  'const func_entry function_table[] = {\n'
                  '    { 0x00010000ULL, func_00010000, "func_00010000" },\n'
                  '    { 0x00010040ULL, func_00010040, "func_00010040" },\n'
                  '    { 0x00010080ULL, func_00010080, "func_00010080" },\n'
                  '};\n')
            write(os.path.join(root, "project", "recompiled", "ppu_hle_nids.cpp"),
                  "/* none of the test NIDs */\n")
            write(os.path.join(root, "project", "strikeforce_lfqueue.inc"),
                  'ps3_hle_register_ctx(0x8A85674Du, "_cellSpursLFQueuePushBody[sf-port]", hle_push);\n')
            write(os.path.join(root, "project", "strikeforce_movie.inc"),
                  'struct { uint32_t nid; const char* name; void (*fn)(ppu_context*); } t[] = {\n'
                  '    {0x2796FDF3u, "cellFsRmdir[sfm]", cellFsRmdir},\n'
                  '};\n'
                  'for (auto& x : t) ps3_hle_register_ctx(x.nid, x.name, x.fn);\n')
            write(os.path.join(root, "build", "T.map"),
                  " 0001:000015d0       ?func_00010000@@YAXPEAUppu_context@@@Z 00000001400025d0 a.obj\n"
                  " 0001:000015d0       ?func_00010040@@YAXPEAUppu_context@@@Z 00000001400025d0 a.obj\n"
                  " 0001:00010000       ?func_00010080@@YAXPEAUppu_context@@@Z 0000000140011000 a.obj\n"
                  " 0001:00020000       ?hle_push@sf_lfq@@YAXPEAUppu_context@@@Z 0000000140020000 stubs.cpp.obj\n"
                  " 0001:00020010       ?cellFsRmdir@@YAXPEAUppu_context@@@Z 0000000140020010 ppu_fs.cpp.obj\n")
            inv = {
                "schema_version": 1, "complete": False,
                "programs": [{
                    "name": "spu_deadbeef", "sha256": "aa" * 32, "size": 4,
                    "image_id": 444417200, "status": "unsupported",
                    "reason": "unsupported instructions emitted by lifter",
                    "occurrences": [],
                }],
            }
            write(os.path.join(root, "project", "spu", "inventory.json"), json.dumps(inv))
            write(os.path.join(root, "project", "spu", "mod_444417200_30080_ab", "spu_recomp.c"), "/* lifted */\n")
            write(os.path.join(root, "project", "spu", "mod_444417200_30080_ab", "functions.json"),
                  json.dumps({"functions": [[0x30090, 0x300A8]]}))
            write(os.path.join(root, "spu_unlifted", "ls_img444417200_pc30090.txt"), "img 444417200 pc 0x30090\n")
            write(os.path.join(root, "spu_unlifted", "ls_img444417200_pc16520.txt"), "img 444417200 pc 0x16520\n")

            rep = lv.verify(root)
            order = dict((i.name, i) for i in rep.items if i.category == lv.CAT_ORDER)
            self.assertEqual(order["func_00010000"].status, GREEN)
            self.assertEqual(order["func_00010040"].status, GREEN)
            self.assertIn("ICF", order["func_00010040"].detail)
            self.assertEqual(order["func_00010080"].status, GREEN)

            spurs = [i for i in rep.items if i.category == lv.CAT_IMPORTS and "8A85674D" in i.name][0]
            self.assertEqual(spurs.status, GREEN, spurs.detail)
            rmdir = [i for i in rep.items if i.category == lv.CAT_IMPORTS and "2796FDF3" in i.name][0]
            self.assertEqual(rmdir.status, GREEN, rmdir.detail)
            missing = [i for i in rep.items if i.category == lv.CAT_IMPORTS and "4ECF3D06" in i.name][0]
            self.assertEqual(missing.status, RED, missing.detail)

            progs = [i for i in rep.items if i.category == lv.CAT_SPU]
            self.assertEqual(len(progs), 1)
            self.assertEqual(progs[0].status, GREEN, progs[0].detail)

            exact = [i for i in rep.items if "0x30090" in i.name]
            missed = [i for i in rep.items if "0x16520" in i.name]
            self.assertTrue(exact, "expected exact-entry capture item")
            self.assertEqual(exact[0].status, GREEN, exact[0].detail)
            self.assertTrue(missed)
            self.assertEqual(missed[0].status, RED, missed[0].detail)


if __name__ == "__main__":
    unittest.main()
