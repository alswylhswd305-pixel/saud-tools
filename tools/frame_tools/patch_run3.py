D = r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\rpcs3_ref\fps_pacing_20261205"
p = D + r"\ref_record_play.py"; t = open(p, encoding="utf-8").read()
a = "                    b = seq[k % len(seq)]; k += 1; last_press = t\n"
assert t.count(a) == 1
t = t.replace(a, a + '                    if b == "START" and NO_START_FROM and t >= NO_START_FROM: b = "CIRCLE"   # [fps_pacing] START would pause the battle\n')
c = '    MASH_FROM = float(os.environ.get("PLAY_MASH_FROM", "0")); last_mash = 0.0\n'
assert t.count(c) == 1
t = t.replace(c, c + '    NO_START_FROM = float(os.environ.get("PLAY_NO_START_FROM", "0"))\n')
open(p, "w", encoding="utf-8").write(t)
p = D + r"\fps_pacing_run.py"; t = open(p, encoding="utf-8").read()
# pick: no RIGHT (default character), same for all modes
t = t.replace('"--out", OUT, "--secs", "620", "--fps", "2"] + [] + [', '"--out", OUT, "--secs", "620", "--fps", "2", "--pick", pick] + [')
t = t.replace('"--out", OUT, "--secs", "760", "--fps", "2"]', '"--out", OUT, "--secs", "760", "--fps", "2", "--pick", pick]')
t = t.replace('RIGHT,CIRCLE,CIRCLE,CIRCLE:1:0.93', 'WAIT,CIRCLE,CIRCLE,CIRCLE:1:0.93')
t = t.replace('WAIT,WAIT,RIGHT/4,CIRCLE,CIRCLE,CIRCLE:1:0.97', 'WAIT,WAIT,WAIT,CIRCLE,CIRCLE,CIRCLE:1:0.97')
t = t.replace('os.environ["PLAY_MASH_FROM"] = "150" if mode == "rpcs3" else "75"', 'os.environ["PLAY_MASH_FROM"] = "0"; os.environ["PLAY_NO_START_FROM"] = "330" if mode == "rpcs3" else "50"')
t = t.replace('if not picked and time.time() - t0 >= 45: picked = True; print("no-pick mode: windows start at 45 s", flush=True)', 'if False: pass')
t = t.replace("if '\"pick\": 6' in open(presses", "if ('\"pick\": %d' % (4 if mode == 'rpcs3' else 6)) in open(presses")
open(p, "w", encoding="utf-8").write(t); print("ok")