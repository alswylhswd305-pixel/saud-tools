"""saud.hangdump -- guest-thread dump parsing, stack classification, trigger handshake (2026-12-04). Synthetic data."""
import os, sys, tempfile, threading, time, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saud import hangdump as hd     # noqa: E402

DUMP = ("# saud-hangdump 1 pid 100 tick_ms 5\n"
        "slot=0|guest_tid=1|name=main|state=running|host_tid=11|blocked=1|cia=0x00010000|lr=0x00020000|callsite=0x00030000|"
        "hle=-|r11=130|r3=0x5|r4=0x0|r5=0x0|r6=0x0|r7=0x0|r8=0x0\n"
        "slot=1|guest_tid=2|name=loader|state=running|host_tid=12|blocked=0|cia=0x0|lr=0x0|callsite=0x0|"
        "hle=cellFsRead|r11=0|r3=0x7|r4=0x1000|r5=0x0|r6=0x0|r7=0x0|r8=0x0\n")


class Parse(unittest.TestCase):
    def test_parse_dump(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "guest_threads_1.txt"); open(p, "w").write(DUMP)
            t = hd.parse_dump(p)
        self.assertEqual([x["name"] for x in t], ["main", "loader"])
        self.assertEqual(t[0]["r11"], 130); self.assertEqual(t[1]["hle"], "cellFsRead"); self.assertEqual(t[0]["host_tid"], 11)

    def test_syscall_names_from_runtime_table(self):
        n = hd.syscall_names()
        if not n:
            self.skipTest("needs a ps3recomp checkout next to this folder (lv2_syscall_table.h)")
        self.assertEqual(n.get(130), "sys_event_queue_receive")

    def test_fd_paths_last_open_wins(self):
        log = "[fs] open '/a.bin' -> fd 7\n[fs] open '/b.bin' -> fd 7  (opened by x)\n"
        self.assertEqual(hd.fd_paths(log), {7: "/b.bin"})


class Classify(unittest.TestCase):
    def test_blocked(self):
        s = ("ntdll!NtWaitForSingleObject+0x14", "KERNELBASE!WaitForSingleObjectEx+0x8e", "func_00012340+0x10")
        state, guest, top, _ = hd._classify([s, s, s])
        self.assertTrue(state.startswith("BLOCKED")); self.assertEqual(guest, ["func_00012340"])

    def test_spinning_in_one_guest_function(self):
        a = ("func_00045600+0x10", "func_00010000+0x8"); b = ("func_00045600+0x24", "func_00010000+0x8")
        state, _, _, _ = hd._classify([a, b, a])
        self.assertTrue(state.startswith("SPINNING in func_00045600"), state)

    def test_running(self):
        state, _, _, _ = hd._classify([("func_00000001+0x0",), ("func_00000002+0x0",)])
        self.assertTrue(state.startswith("RUNNING"))


class Trigger(unittest.TestCase):
    def test_handshake(self):
        with tempfile.TemporaryDirectory() as d:
            trig = os.path.join(d, "t.txt"); open(trig, "w").write("4")

            def game():                         # stands in for saud_hangdump.c's watcher
                for _ in range(40):
                    time.sleep(0.05)
                    if open(trig).read().strip() == "5":
                        open(os.path.join(d, "guest_threads_5.txt"), "w").write(DUMP); return
            th = threading.Thread(target=game); th.start()
            p = hd.request_dump(trig, d, timeout=3)
            th.join()
            self.assertTrue(p and p.endswith("guest_threads_5.txt"))


if __name__ == "__main__":
    unittest.main()
