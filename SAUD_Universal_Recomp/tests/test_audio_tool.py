"""saud.audio_tool: log parsing, causes and FixMemory rules on synthetic logs (no game, no build)."""
import os, re, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saud import audio_tool as at  # noqa: E402

SAUD = ("[saud-audio] queue_ms min {mn} avg {avg} max 10.7 cap_ms 16.0 buffer_ms 22.0 period_ms 10.00 stream_latency_ms 0.00 "
        "est_output_latency_ms {avg} low_queue {lq} ring_lead_avg 1.80 lead1_pct 1 notify_per_block {npb} tap off\n")
MOVIE = "C:/w/game/PS3_GAME/USRDIR/movie/{m}.pam"


def log_text(double=False, low_queue=0, blocks=10000):
    L = ["[cellAudio] PortOpen(nChannel=8, nBlock=8)\n",
         "[cellAudio] CreateNotifyEventQueue -> id=1 key=0x8000000000000001\n",
         "[cellAudio] SetNotifyEventQueue(key=0x8000000000000001)\n"]
    if not double:
        L.append("[saud-audio] notify queue key 0x8000000000000001 already registered (slot 0): not adding a second slot\n")
    for i in range(4):
        L.append(f"[audio-peak] block#{(i + 1) * 200} peak=0.3000\n")
        L.append(SAUD.format(mn=0.7 if low_queue else 1.3, avg=6.0, lq=low_queue // 4, npb="2.00" if double else "1.00"))
    L.append(f"[sf-mixpace1805] blocks {blocks} slips: device-full 7 device-empty 0 late 1\n")
    # movie A, then movie B allocated at the same address (shares no session line), then movie C with its own session
    L.append(f"[sf-movie] OpenStream {MOVIE.format(m='movieA')} 1280x720 29.970 fps video stream 0 audio stream 1 (6 ch)\n")
    L.append("[saud-audio] movie session 1: 6 ch handed (stream header 6 ch), PCM also offered to the host movie tap\n")
    L.append("[saud-movietap] movie session 1: first PCM at block#1000\n")
    L.append(f"[sf-movie] REPORT {MOVIE.format(m='movieA')} (end of stream): frames decoded 10 shown 10, sound 6 ch samples "
             "handed 245760 (5.12 s), rms[0.1,0.1] peak 0.867\n")
    L.append("[saud-movietap] movie session 1 ended at block#2047: 1000 blocks, game output audible in 900, tap mixed 0 blocks "
             "(0.00 s), tap short 0, stopped: the game plays this movie itself\n")
    L.append(f"[sf-movie] OpenStream {MOVIE.format(m='movieC')} 1280x592 29.970 fps video stream 0 audio stream 1 (6 ch)\n")
    L.append("[saud-audio] movie session 2: 6 ch handed (stream header 6 ch), PCM also offered to the host movie tap\n")
    L.append("[saud-movietap] movie session 2: first PCM at block#5000\n")
    L.append(f"[sf-movie] REPORT {MOVIE.format(m='movieC')} (stop): frames decoded 10 shown 10, sound 6 ch samples handed "
             "344832 (7.18 s), rms[0.1,0.1] peak 0.975\n")
    L.append("[saud-movietap] movie session 2 ended at block#6347: 1300 blocks, game output audible in 1200, tap mixed 0 blocks "
             "(0.00 s), tap short 0, stopped: the game plays this movie itself\n")
    L.append("[saud-audio] movie session 2 GetFrame polls (movie changed): calls 900 served 880 refused 20 over 4.80 s = 187.5 "
             "calls/s (audio blocks/s 187.5)\n" if not double else
             "[sf-movie] [sf-1804] sound GetFrame calls 2048 ok 1021 empty: state 24 pace 1002 nodata 0 (clock 5.42 s)\n")
    return "".join(L)


class AudioToolTest(unittest.TestCase):
    def analyze(self, text):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "game.log")
        open(p, "w", encoding="utf-8").write(text)
        return at.summarize(at.parse_log(p)), at.parse_log(p)

    def test_double_notify_named(self):
        s, _ = self.analyze(log_text(double=True))
        ids = [c["id"] for c in s["causes"]]
        self.assertIn("double_notify", ids)
        self.assertEqual(s["notify"]["per_block"], 2.0)
        self.assertEqual(s["movie_getframe"]["calls_per_s"], 377.9)
        line = at.cause_lines(s)[0]
        rule = next(r for r in at.AUDIO_RULES if r["id"] == "audio-double-notify")
        self.assertTrue(re.search(rule["pattern"], line))

    def test_dedup_is_clean(self):
        s, _ = self.analyze(log_text())
        self.assertNotIn("double_notify", [c["id"] for c in s["causes"]])
        self.assertEqual(s["notify"]["dedup"], ["0x8000000000000001"])
        self.assertEqual(s["movie_getframe"]["source"], "saud_audio.inc per movie")

    def test_movie_sessions_bound_by_number(self):
        _, f = self.analyze(log_text())
        mv = {m["movie"]: m for m in f["movies"]}
        self.assertEqual(mv["movieA.pam"]["window"][0], 1000)
        self.assertEqual(mv["movieC.pam"]["window"][0], 5000)

    def test_low_margin_with_mixpace(self):
        s, _ = self.analyze(log_text(low_queue=400, blocks=10000))   # 4% of the blocks
        self.assertIn("device_underrun", [c["id"] for c in s["causes"]])
        s, _ = self.analyze(log_text(low_queue=40, blocks=10000))    # 0.4%
        self.assertNotIn("device_underrun", [c["id"] for c in s["causes"]])

    def test_rules_have_no_control_chars(self):
        for r in at.AUDIO_RULES:
            self.assertFalse(any(ord(c) < 32 for c in r["pattern"]), r["id"])
            self.assertTrue(r["pattern"].startswith(r"\[audio-tool\] cause "), r["id"])


if __name__ == "__main__":
    unittest.main()
