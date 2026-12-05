p = r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\rpcs3_ref\fps_pacing_20261205\fps_pacing_run.py"
t = open(p, encoding="utf-8").read()
n0 = t.count('os.path.join(REF, "ref_record.py")'); assert n0 == 2, n0
t = t.replace('os.path.join(REF, "ref_record.py")', 'os.path.join(REF, "fps_pacing_20261205", "ref_record_play.py")')
assert t.count('if mode == "pc" else []') == 1
t = t.replace('(["--pick", pick] if mode == "pc" else [])', '[]')
assert t.count('mode != "pc" and time.time() - t0 >= 45') == 1
t = t.replace('mode != "pc" and time.time() - t0 >= 45', 'time.time() - t0 >= 45')
t = t.replace('    rp = subprocess.Popen(cmd,', '    os.environ["PLAY_MASH_FROM"] = "150" if mode == "rpcs3" else "75"\n    rp = subprocess.Popen(cmd,')
open(p, "w", encoding="utf-8").write(t); print("ok")