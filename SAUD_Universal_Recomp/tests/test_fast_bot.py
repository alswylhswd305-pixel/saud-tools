"""Unit tests for saud.fast_bot (pure Python: no game is launched, no real PAD_FILE of a live session is written)."""
import os, re, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saud import fast_bot as fb


class ActionSpace(unittest.TestCase):
    def test_eight_directions_full_circle(self):
        pts = [fb.stick_of(i) for i in range(8)]
        self.assertEqual(pts[0], (128, 0)); self.assertEqual(pts[2], (255, 128))
        self.assertEqual(pts[4], (128, 255)); self.assertEqual(pts[6], (0, 128))
        self.assertEqual(len(set(pts)), 8)

        self.assertTrue(pts[1][0] > 128 and pts[1][1] < 128)      # up-right
        self.assertTrue(pts[5][0] < 128 and pts[5][1] > 128)      # down-left
        self.assertEqual(fb.stick_of(fb.NEUTRAL), (128, 128))
        self.assertTrue(all(0 <= v <= 255 for p in pts for v in p))

    def test_encode_decode_roundtrip_72(self):
        seen = set()
        for d in range(-1, 8):
            for a in range(8):
                i = fb.encode(d, a); seen.add(i)
                self.assertEqual(fb.decode(i), (d, a))
        self.assertEqual(seen, set(range(fb.N_ACTIONS))); self.assertEqual(fb.N_ACTIONS, 72)

    def test_pad_format_matches_play_session(self):
        self.assertEqual(fb.pad_command(0, fb.ACT_ATTACK, 5), "0x8000 5 128 0\n")           # SQUARE + stick up
        self.assertEqual(fb.pad_command(2, fb.ACT_MUSOU, 3), "0x2000 3 255 128\n")          # CIRCLE
        self.assertEqual(fb.pad_command(6, fb.ACT_NONE, 20), "0x10000 20 0 128\n")          # stick-only uses STICK bit
        self.assertEqual(fb.pad_command(fb.NEUTRAL, fb.ACT_NONE, 1), "0x10000 1 128 128\n")
        self.assertRegex(fb.pad_command(3, fb.ACT_GUARD), r"^0x[0-9A-F]+ \d+ \d+ \d+\n$")

    def test_button_table_equals_play_session(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "saud", "play_session.py"),
                   encoding="utf-8").read()
        found = dict((k, int(v, 16)) for k, v in re.findall(r'"([A-Z0-9]+)": (0x[0-9A-Fa-f]+)', src.split("def paths")[0]))
        self.assertEqual(found, fb.BTN)

    def test_all_actions_have_buttons(self):
        for i, n in enumerate(fb.ACTION_NAMES):
            line = fb.pad_command(0, i)
            self.assertTrue(line.startswith("0x"))
        masks = {fb.pad_command(0, i).split()[0] for i in range(1, 8)}
        self.assertGreaterEqual(len(masks), 6)


class PadWriterTest(unittest.TestCase):
    def test_writes_one_line(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "pad.txt")
        try:
            w = fb.PadWriter(p, wait=False)
            self.assertEqual(w.send(4, fb.ACT_STRONG, 7), "0x1000 7 128 255\n")
            self.assertEqual(open(p).read(), "0x1000 7 128 255\n"); self.assertEqual(w.sent, 1)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class SmartLayerTest(unittest.TestCase):
    def test_priority_order(self):
        ts = [fb.Target("enemy", 1, 0), fb.Target("boss", 50, 0), fb.Target("objective", 90, 90), fb.Target("enemy", 0.5, 0)]
        r = fb.rank(ts)
        self.assertEqual([t.kind for t in r], ["objective", "boss", "enemy", "enemy"])
        self.assertEqual(r[2].dist, 0.5)
        self.assertEqual((fb.DEFEND_OBJECTIVE, fb.NEAREST_BOSS, fb.NEAREST_ENEMY), (100, 80, 50))

    def test_nearest_boss_beats_nearer_enemy(self):
        self.assertEqual(fb.rank([fb.Target("enemy", 1, 1), fb.Target("boss", 99, 0)])[0].kind, "boss")

    def test_direction_to(self):
        self.assertEqual(fb.direction_to(0, 5), 0); self.assertEqual(fb.direction_to(5, 5), 1)
        self.assertEqual(fb.direction_to(5, 0), 2); self.assertEqual(fb.direction_to(0, -5), 4)
        self.assertEqual(fb.direction_to(-5, 0), 6); self.assertEqual(fb.direction_to(-5, 5), 7)
        self.assertIsNone(fb.direction_to(0, 0))

    def test_invoked_only_on_stall_or_interval(self):
        t = [0.0]; calls = []
        s = fb.SmartLayer(lambda: calls.append(1) or [fb.Target("enemy", 1, 0)], interval=10, threaded=False, clock=lambda: t[0])
        s.poll(); s.poll(); s.poll()
        self.assertEqual(len(calls), 1)                      # first call only
        t[0] = 5; s.poll(); self.assertEqual(len(calls), 1)  # interval not elapsed
        s.poll(stalled=True); self.assertEqual(len(calls), 2)  # stall forces a refresh
        t[0] = 16; s.poll(); self.assertEqual(len(calls), 3)  # interval elapsed

    def test_slow_reader_does_not_block_fast_loop(self):
        import time
        s = fb.SmartLayer(lambda: (time.sleep(0.5), [fb.Target("boss", 0, 3)])[1], interval=0, threaded=True)
        t0 = time.time()
        r = s.poll(stalled=True)
        self.assertLess(time.time() - t0, 0.2); self.assertIsNone(r)    # returned immediately, no decision yet
        s.wait(2); self.assertEqual(s.poll().kind, "boss")


class FastBotTest(unittest.TestCase):
    def test_hit_triggers_dodge_and_turns_away(self):
        b = fb.FastBot(seed=1); b.heading = 1
        b.step(fb.Obs(0, 100)); d, a = b.step(fb.Obs(0, 90))
        self.assertEqual(a, fb.ACT_DODGE); self.assertEqual(d, 5); self.assertEqual(b.hits, 1)

    def test_stall_rotates_direction(self):
        b = fb.FastBot(stall_steps=3, seed=1); h0 = b.heading
        out = [b.step(fb.Obs(7)) for _ in range(5)]
        self.assertTrue(any(a == fb.ACT_JUMP for _, a in out)); self.assertEqual(b.stalls, 1)
        self.assertEqual([d for d, a in out if a == fb.ACT_JUMP][0], (h0 + 3) % 8)

    def test_progress_resets_stall(self):
        b = fb.FastBot(stall_steps=3, seed=1)
        for i in range(10):
            b.step(fb.Obs(i))
        self.assertEqual(b.stalls, 0); self.assertEqual(b.gains, 9)

    def test_target_steering(self):
        s = fb.SmartLayer(lambda: [fb.Target("boss", -5, 0)], interval=0, threaded=False)
        b = fb.FastBot(s, seed=1, musou_every=0); d, a = b.step(fb.Obs(0))
        self.assertEqual(d, 6); self.assertIn(a, (fb.ACT_ATTACK, fb.ACT_STRONG)); self.assertEqual(b.last_reason, "target:boss")

    def test_musou_and_strong_appear(self):
        b = fb.FastBot(seed=2, musou_every=10); acts = [b.step(fb.Obs(0, None))[1] for _ in range(9)] if False else []
        b = fb.FastBot(seed=2, musou_every=10, stall_steps=10**6)
        acts = [b.step(fb.Obs(i)) [1] for i in range(40)]
        self.assertIn(fb.ACT_MUSOU, acts); self.assertIn(fb.ACT_STRONG, acts); self.assertIn(fb.ACT_ATTACK, acts)

    def test_beats_random_baseline_in_fake_game(self):
        def play(bot, steps=600, seed=3):
            g = fb.FakeGame(seed)
            for _ in range(steps):
                d, a = bot.step(g.obs()); g.apply(d, a)
            return g.ko
        smart = fb.SmartLayer(None, threaded=False)
        g_holder = {}
        # smart layer that knows the enemy direction (stands in for a minimap reader)
        vec = {0: (0, 1), 1: (1, 1), 2: (1, 0), 3: (1, -1), 4: (0, -1), 5: (-1, -1), 6: (-1, 0), 7: (-1, 1)}
        g = fb.FakeGame(3)
        smart = fb.SmartLayer(lambda: [fb.Target("enemy", *vec[g.enemy_dir])], interval=0, threaded=False)
        bot = fb.FastBot(smart, seed=3)
        for _ in range(600):
            d, a = bot.step(g.obs()); g.apply(d, a)
        self.assertGreater(g.ko, play(fb.FastBot(None, seed=3)))


class CheckpointAndTurbo(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.src = os.path.join(self.d, "ckpt"); os.makedirs(os.path.join(self.src, "SLOT0"))
        open(os.path.join(self.src, "SLOT0", "DATA.BIN"), "w").write("checkpoint")
        open(os.path.join(self.src, "PARAM.SFO"), "w").write("sfo")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_copy_creates_and_keeps_source(self):
        dest = os.path.join(self.d, "sb", "saves")
        r = fb.copy_checkpoint(self.src, dest)
        self.assertEqual(len(r["copied"]), 2); self.assertEqual(r["skipped"], [])
        self.assertEqual(open(os.path.join(dest, "SLOT0", "DATA.BIN")).read(), "checkpoint")
        self.assertTrue(os.path.isfile(os.path.join(self.src, "PARAM.SFO")))

    def test_never_overwrites_or_deletes(self):
        dest = os.path.join(self.d, "saves"); os.makedirs(os.path.join(dest, "SLOT0")); os.makedirs(dest, exist_ok=True)
        open(os.path.join(dest, "SLOT0", "DATA.BIN"), "w").write("PERSONAL")
        open(os.path.join(dest, "OTHER.BIN"), "w").write("keep")
        r = fb.copy_checkpoint(self.src, dest)
        self.assertEqual(len(r["skipped"]), 1); self.assertEqual(len(r["copied"]), 1)
        self.assertEqual(open(os.path.join(dest, "SLOT0", "DATA.BIN")).read(), "PERSONAL")
        self.assertEqual(open(os.path.join(dest, "OTHER.BIN")).read(), "keep")

    def test_rejects_bad_paths(self):
        with self.assertRaises(FileNotFoundError):
            fb.copy_checkpoint(os.path.join(self.d, "nope"), os.path.join(self.d, "x"))
        with self.assertRaises(ValueError):
            fb.copy_checkpoint(self.src, os.path.join(self.src, "inside"))

    def test_env_turbo_is_opt_in(self):
        e0 = fb.sandbox_env(False, self.d)
        self.assertFalse(any(k in e0 for k in fb.TURBO_KEYS)); self.assertEqual(e0["PS3_SAVEDATA_DIR"], os.path.abspath(self.d))
        e1 = fb.sandbox_env(True)
        self.assertEqual((e1["SAUD_MODE"], e1["SAUD_TEST_TURBO"], e1["D3D12_VSYNC"], e1["PS3_VSYNC"]), ("turbo", "1", "0", "0"))
        self.assertEqual(e1["PS3_HLE_UNRESOLVED"], "fail")
        self.assertEqual(fb.sandbox_env(True, base={"PS3_HLE_UNRESOLVED": "ok"})["PS3_HLE_UNRESOLVED"], "fail")
        self.assertFalse(any(k in fb.env_1x(e1) for k in fb.TURBO_KEYS)); self.assertIn("PS3_HLE_UNRESOLVED", fb.env_1x(e1))

    def test_turbo_guard(self):
        g = fb.TurboGuard(freeze_s=10, min_fps=20)
        for i in range(5):
            self.assertFalse(g.update(i * 600, i * 2.0))        # 300 fps: fine
        self.assertTrue(fb.TurboGuard().update(100, 0) is False)
        g = fb.TurboGuard(freeze_s=10); g.update(100, 0); g.update(100, 5); self.assertFalse(g.should_fallback)
        g.update(100, 11); self.assertTrue(g.should_fallback); self.assertIn("frozen", g.reason)
        g = fb.TurboGuard(); g.update(500, 0); g.update(400, 1); self.assertIn("backwards", g.reason)
        g = fb.TurboGuard(min_fps=20); g.update(0, 0); g.update(10, 1); self.assertIn("fps", g.reason)

    def test_log_observer(self):
        p = os.path.join(self.d, "live.log")
        open(p, "w").write("x\n[D3D12 drops] flips=90720 rendered=1\nKO count: 192\nKO count: 195\n")
        o = fb.LogObserver(p).read(); self.assertEqual((o.frame, o.progress), (90720, 195))
        self.assertEqual(fb.LogObserver(os.path.join(self.d, "missing")).read().progress, 0)


if __name__ == "__main__":
    unittest.main()
