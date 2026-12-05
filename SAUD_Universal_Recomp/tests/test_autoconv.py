"""Unit tests for the SAUD PS3 AutoConverter (saud.autoconv + saud.fixmemory). Synthetic data only: no game, no build."""
import os, struct, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saud import autoconv, fixmemory  # noqa: E402


def fake_self_and_elf():
    """minimal SCE container whose plaintext ELF header + 1 program header match a minimal ELF"""
    ph = struct.pack(">IIQQQQQQ", 1, 5, 0, 0x10000, 0x10000, 0x100, 0x100, 0x10000)
    elf_hdr = bytearray(64)
    elf_hdr[:6] = b"\x7fELF\x02\x02"
    struct.pack_into(">HH", elf_hdr, 16, 2, 21)          # ET_EXEC, PPC64
    struct.pack_into(">Q", elf_hdr, 32, 64)              # phoff
    struct.pack_into(">H", elf_hdr, 56, 1)               # phnum
    elf = bytes(elf_hdr) + ph + b"\0" * 0x100
    app_off, elf_off, ph_off, ext_off = 0x80, 0xA0, 0xE0, 0x120
    s = bytearray(0x200)
    s[:4] = b"SCE\0"
    struct.pack_into(">IHHIQQ", s, 4, 2, 0x0A, 1, 0x200, 0x200, len(elf))
    struct.pack_into(">10Q", s, 32, 3, app_off, elf_off, ph_off, 0, ext_off, 0, 0, 0, 0)
    s[elf_off:elf_off + 64] = elf_hdr
    s[ph_off:ph_off + 56] = ph
    struct.pack_into(">QQIIQ", s, ext_off, 0x200, 0x100, 2, 0, 1)   # encrypted
    return bytes(s), elf


class FixMemoryTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.m = fixmemory.FixMemory(os.path.join(self.d, "m.sqlite"))
        fixmemory.seed(self.m)

    def tearDown(self):
        self.m.close()

    def test_seed_has_rules_and_strikeforce_library(self):
        st = self.m.stats()
        self.assertGreaterEqual(st["entries"], 25)
        self.assertGreater(st["auto_applicable"], 5)
        self.assertTrue(any(e["source"].startswith("seed:knowledge") for e in self.m.entries()))

    def test_match_ranks_and_exit_codes(self):
        hits = self.m.match_text("blah\nfatal error C1128: number of sections exceeded\n", "build")
        self.assertEqual(hits[0][0]["id"], "build-too-many-sections")
        hits = self.m.match_text("", "run_test", exit_code=0xC0000005)
        self.assertIn("run-access-violation", [h[0]["id"] for h in hits])

    def test_proven_needs_evidence_and_is_derived(self):
        with self.assertRaises(ValueError):
            self.m.record_outcome("build-too-many-sections", "G1", "r1", "build", "proven")
        self.assertEqual(self.m.get("build-too-many-sections")["status"], "candidate")
        self.m.record_outcome("build-too-many-sections", "G1", "r1", "build", "failed", "log")
        self.assertEqual(self.m.get("build-too-many-sections")["status"], "failed")
        self.m.record_outcome("build-too-many-sections", "G1", "r2", "build", "proven", "log2")
        self.assertEqual(self.m.get("build-too-many-sections")["status"], "proven")
        hits = self.m.match_text("C1128", "build", game="G1")
        self.assertEqual(hits[0][2], 0)          # rank 0 = proven on this game

    def test_game_specific_scope_and_promotion(self):
        self.m.put(dict(id="x-game", title="t", stage="run_test", kind="log_regex", pattern="ZZTOP", action={"type": "set_env",
                        "env": {"A": "1"}}, auto=True, source="test", scope="game:G1"))
        self.assertTrue(self.m.match_text("ZZTOP", "run_test", game="G1"))
        self.assertFalse(self.m.match_text("ZZTOP", "run_test", game="G2"))         # not offered to another game
        self.m.record_outcome("x-game", "G1", "r", "run_test", "proven", "log")
        self.assertEqual(self.m.get("x-game")["scope"], "game:G1")
        self.m.record_outcome("x-game", "G3", "r", "run_test", "proven", "log")     # proven on a 2nd game
        self.assertEqual(self.m.get("x-game")["scope"], "generic")
        self.assertTrue(self.m.match_text("ZZTOP", "run_test", game="G2"))
        self.assertTrue(any(e["scope"] == "game:BLUS30471" for e in self.m.entries()))   # Strikeforce-only signatures

    def test_runtime_entries_apply_to_play_test(self):
        # SW3Z 2026-12-02: the silent-audio signatures were run_test entries and were never offered to play_test
        log = ("[fs] open FAIL '/dev_flash/sys/external/flashATRAC.pic' -> 'D:/x/flashATRAC.pic' (flags=0x0)\n"
               "[spu] img=444417200 branched into unlifted LS 0x30618 (lr=0x0395C) -- ending the job\n")
        ids = [h[0]["id"] for h in self.m.match_text(log, "play_test", game="G1")]
        self.assertIn("run-dev-flash-needed", ids)
        self.assertIn("run-spu-interp-unlifted", ids)

    def test_unless_pattern_means_cured(self):
        # the SPU runtime prints the unlifted branch and THEN interprets it: with the interpreter line the symptom is gone
        cured = ("[spu] img=444417200 branched into unlifted LS 0x30618 (lr=0x0395C) -- ending the job\n"
                 "[spu] img=444417200 interpreting unlifted LS 0x30618 (runtime-loaded code)\n")
        ids = [h[0]["id"] for h in self.m.match_text(cured, "play_test", game="G1")]
        self.assertNotIn("run-spu-interp-unlifted", ids)

    def test_silence_entries_match_engine_lines_only(self):
        # a quiet stretch (empty ring snapshot) is not a symptom; the engine's play summary line is
        quiet = "[audio-ring] port 0 ridx=399 blk=7 ring=[........]\n"
        self.assertNotIn("play-audio-ring-empty", [h[0]["id"] for h in self.m.match_text(quiet, "play_test", game="G1")])
        loud = "[engine] play: movie sound silent: movie099.pam PCM peak 0.867 handed to the game, output peak 0.0000\n"
        ids = [h[0]["id"] for h in self.m.match_text(loud, "play_test", game="BLJM60313")]
        self.assertIn("play-movie-audio-silent", ids)

    def test_learn_unknown_is_stable_and_recognised_next_time(self):
        a = self.m.learn_unknown("G1", "r1", "build", "weird failure at 0x1234 in C:\\x\\y.cpp line 55")
        b = self.m.learn_unknown("G2", "r2", "build", "weird failure at 0xBEEF in D:\\z\\w.cpp line 7")
        self.assertEqual(a, b)
        self.assertEqual(self.m.get(a)["status"], "open")
        self.assertEqual(self.m.seen_in(a), ["G1", "G2"])
        self.assertTrue(self.m.match_text("weird failure at 0x9 in E:\\q.cpp line 1", "build"))


class EngineHelperTests(unittest.TestCase):
    def test_protected_folders(self):
        self.assertTrue(autoconv.is_protected(os.path.join(autoconv.PROJECT_ROOT, "sfauto", "exe_copies", "native_n22")))
        self.assertTrue(autoconv.is_protected(os.path.join(autoconv.PROJECT_ROOT, "stable_backups")))
        self.assertFalse(autoconv.is_protected(autoconv.DEFAULT_WORK))

    def test_self_parse_and_elf_validation(self):
        s, elf = fake_self_and_elf()
        info = autoconv.parse_self(s)
        self.assertEqual(info["encrypted_segments"], 1)
        self.assertFalse(info["debug"])
        d = tempfile.mkdtemp()
        good = os.path.join(d, "good.elf"); open(good, "wb").write(elf)
        self.assertTrue(autoconv.Engine.validate_elf(good, info)[0])
        bad = bytearray(elf); bad[64 + 16] ^= 1                    # change the program header
        p = os.path.join(d, "bad.elf"); open(p, "wb").write(bytes(bad))
        self.assertFalse(autoconv.Engine.validate_elf(p, info)[0])

    def test_sfo(self):
        keys = [(b"TITLE_ID", b"BLJM00001\0", 0x204), (b"APP_VER", b"01.00\0", 0x204)]
        kt, vt, ents, ko, vo = b"", b"", b"", 0, 0
        for k, v, fmt in keys:
            ents += struct.pack("<HHIII", ko, fmt, len(v), len(v), vo)
            kt += k + b"\0"; ko += len(k) + 1; vt += v; vo += len(v)
        kofs = 20 + len(ents); vofs = kofs + len(kt)
        b = b"\0PSF" + struct.pack("<4I", 0x101, kofs, vofs, len(keys)) + ents + kt + vt
        self.assertEqual(autoconv.parse_sfo(b), {"TITLE_ID": "BLJM00001", "APP_VER": "01.00"})


class BootWatchTests(unittest.TestCase):
    def _w(self):
        w = autoconv.BootWatch(stall_s=30, min_run_s=30)
        w.t0 -= 100; w.last_progress -= 100          # a run that is 100 s old with no progress so far
        return w

    def test_wait_cycle_is_deadlock(self):
        w = self._w()
        w.feed("[LWM-BLOCK] tid=1 lwm=0x117A77C0 owner=17 recur=1 tmo=0us")
        w.feed("[LWM-BLOCK] tid=17 lwm=0x11103868 owner=1 recur=1 tmo=0us")
        v, why = w.verdict()
        self.assertEqual(v, "deadlock"); self.assertIn("CYCLE", why)

    def test_long_loading_is_not_deadlock(self):
        w = self._w()
        w.feed("[cellSpurs] EventFlagWait BLOCKED tid=5 25s on pattern 0x0001")
        w.feed("[fs] open '/dev_bdvd/PS3_GAME/USRDIR/data/new_file_123.bin' -> fd 4")   # new file = progress just now
        self.assertEqual(w.verdict()[0], "progress")

    def test_idle_without_evidence_only_stalled(self):
        w = self._w()
        w.feed("[WAIT] timer_usleep(1 us) lr=0x0047BADC")
        self.assertEqual(w.verdict()[0], "stalled")

    def test_redrawn_screen_is_progress(self):
        w = self._w()
        w.feed("[sf-frame] flips=300 rendered=248 disp_off=0xDBB0000 last_draws=15 pending_draws=15")
        self.assertEqual(w.verdict()[0], "progress")
        w2 = self._w()
        w2.feed("[sf-frame] flips=300 rendered=248 disp_off=0xDBB0000 last_draws=2 pending_draws=2")   # black fade only
        w2.feed("[cellSpurs] EventFlagWait BLOCKED tid=5 24s on pattern 0x0001")
        self.assertEqual(w2.verdict()[0], "deadlock")


    def test_acquired_lock_is_not_a_wait(self):
        """2026-12-03: an LWM-BLOCK followed by LWM-GOT on the same lwmutex leaves the wait-for graph (inFamous:
        39 BLOCK lines, all 39 acquired, were reported as a CYCLE)"""
        w = self._w()
        w.feed("[LWM-BLOCK] tid=10 lwm=0x108C6A88 owner=11 recur=1 tmo=0us")
        w.feed("[LWM-GOT] tid=10 lwm=0x108C6A88")
        w.feed("[LWM-BLOCK] tid=11 lwm=0x108C5048 owner=10 recur=1 tmo=0us")
        w.feed("[LWM-GOT] tid=11 lwm=0x108C5048")
        self.assertIsNone(w.cycle())
        self.assertEqual(w.verdict()[0], "stalled")
        self.assertEqual(w.chain(), "")

    def test_got_on_other_lock_keeps_the_wait(self):
        w = self._w()
        w.feed("[LWM-BLOCK] tid=1 lwm=0x117A77C0 owner=17 recur=1 tmo=0us")
        w.feed("[LWM-BLOCK] tid=17 lwm=0x11103868 owner=1 recur=1 tmo=0us")
        w.feed("[LWM-GOT] tid=17 lwm=0x22222222")          # a different lwmutex: tid 17 still waits
        v, why = w.verdict()
        self.assertEqual(v, "deadlock"); self.assertIn("CYCLE", why)

    def test_reblock_after_got_counts_again(self):
        w = self._w()
        w.feed("[LWM-BLOCK] tid=1 lwm=0x117A77C0 owner=17 recur=1 tmo=0us")
        w.feed("[LWM-GOT] tid=1 lwm=0x117A77C0")
        w.feed("[LWM-BLOCK] tid=17 lwm=0x11103868 owner=1 recur=1 tmo=0us")
        w.feed("[LWM-BLOCK] tid=1 lwm=0x117A77C0 owner=17 recur=1 tmo=0us")   # blocked again, never acquired
        self.assertEqual(w.verdict()[0], "deadlock")

class RetryBoundTests(unittest.TestCase):
    """the retry loop stops at max_attempts and never loops forever, with an auto fix that never helps"""
    def test_bounded(self):
        d = tempfile.mkdtemp()
        e = autoconv.Engine(d, os.path.join(d, "work"), max_attempts=3,
                            memory_path=os.path.join(d, "m.sqlite"))
        e.mem = fixmemory.FixMemory(os.path.join(d, "m.sqlite")); fixmemory.seed(e.mem)
        e.wdir = os.path.join(d, "work", "T"); os.makedirs(os.path.join(e.wdir, "logs"))
        e.game_id = "T"; e.pending_proof = {}
        e.state = {"stages": {"build": {"status": "PENDING", "attempts": 0}}, "options": {"build_jobs": 64, "cflags": [], "env": {},
                   "timeouts": {}}, "fix_history": []}
        calls = []

        def failing(attempt):
            calls.append(attempt)
            lp = os.path.join(e.wdir, "logs", f"b{attempt}.log")
            open(lp, "w").write("LLVM ERROR: out of memory\n")
            return autoconv.Result("FAIL", "compile failed", log=lp)
        e.st_build = failing
        res = e._run_stage_with_retries("build")
        self.assertEqual(res.status, "FAIL")
        self.assertEqual(len(calls), 2)            # first try + one retry with the halved jobs; then the fix is spent
        self.assertEqual(e.state["options"]["build_jobs"], 32)
        self.assertEqual(e.mem.get("build-heap-exhausted")["status"], "failed")
        e.mem.close()


class ResolveGameSourceTests(unittest.TestCase):
    def test_iso_inside_folder_is_resolved(self):
        d = tempfile.mkdtemp()
        iso = os.path.join(d, "Sengoku Musou 3 Z (Japan).iso")
        open(iso, "wb").close()
        got, note = autoconv.resolve_game_source(d)
        self.assertEqual(os.path.normcase(got), os.path.normcase(iso))
        self.assertIsNotNone(note)

    def test_nested_ps3_game_folder_is_resolved(self):
        d = tempfile.mkdtemp()
        wrapper = os.path.join(d, "SomeGame")
        game = os.path.join(wrapper, "PS3_GAME")
        os.makedirs(game)
        open(os.path.join(game, "PARAM.SFO"), "wb").close()
        got, note = autoconv.resolve_game_source(d)
        self.assertEqual(os.path.normcase(got), os.path.normcase(wrapper))
        self.assertIsNotNone(note)

    def test_direct_game_folder_unchanged(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "PARAM.SFO"), "wb").close()
        got, note = autoconv.resolve_game_source(d)
        self.assertEqual(os.path.normcase(got), os.path.normcase(d))
        self.assertIsNone(note)

    def test_unknown_folder_unchanged(self):
        d = tempfile.mkdtemp()
        got, note = autoconv.resolve_game_source(d)
        self.assertEqual(os.path.normcase(got), os.path.normcase(d))
        self.assertIsNone(note)

    def test_scan_finds_iso_and_folder(self):
        d = tempfile.mkdtemp()
        iso = os.path.join(d, "Game.iso")
        open(iso, "wb").close()
        game = os.path.join(d, "MyGame", "PS3_GAME")
        os.makedirs(game)
        open(os.path.join(game, "PARAM.SFO"), "wb").close()
        rows = autoconv.scan_ps3_games([d], max_depth=3)
        paths = {os.path.normcase(r["path"]) for r in rows}
        self.assertIn(os.path.normcase(iso), paths)
        # parent MyGame is a PS3 game folder (contains PS3_GAME), so the scanner records that and does not walk inside
        self.assertTrue(os.path.normcase(game) in paths or os.path.normcase(os.path.dirname(game)) in paths)


if __name__ == "__main__":
    unittest.main()
