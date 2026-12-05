src = open(r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\rpcs3_ref\ref_record.py", encoding="utf-8").read()
a = "            dt = 1.0 / a.fps - ((time.time() - t0) - t)\n"
assert src.count(a) == 1
b = '''            if MASH_FROM and t >= MASH_FROM and t - last_mash >= 0.5:   # [fps_pacing] attack/confirm with CIRCLE only (no START = no pause)
                last_mash = t
                if a.target == "pc":
                    if os.path.getsize(pad) == 0: open(pad, "w").write(f"0x{PAD['CIRCLE']:04X}\\n")
                elif h:
                    post_key(h, "CIRCLE")
                presses.write(json.dumps({"t": round(t, 2), "button": "CIRCLE", "mash": True}) + "\\n"); presses.flush()
'''
src = src.replace(a, b + a)
c = "    last_hash, same, last_press, next_tick, nframes = None, 0, 0.0, 4.0, 0\n"
assert src.count(c) == 1
src = src.replace(c, c + '    MASH_FROM = float(os.environ.get("PLAY_MASH_FROM", "0")); last_mash = 0.0\n')
d = "                if t > 20 and (same >= 1 or t - last_press >= 12):\n"
assert src.count(d) == 1
src = src.replace(d, '                if t > 20 and not (MASH_FROM and t >= MASH_FROM) and (same >= 1 or t - last_press >= 12):\n')
open(r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\rpcs3_ref\fps_pacing_20261205\ref_record_play.py", "w", encoding="utf-8").write(src)
print("ok")