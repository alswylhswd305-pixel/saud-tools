D = r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\rpcs3_ref\fps_pacing_20261205"
p = D + r"\ref_record_play.py"; t = open(p, encoding="utf-8").read()
a = "            dt = 1.0 / a.fps - ((time.time() - t0) - t)\n"
assert t.count(a) == 1
inj = '''            if MANUAL and pick is None:    # [fps_pacing] hand-driven by the agent through <out>\\\\inject.txt (e.g. "START,CIRCLE", "FIGHT", "STOP")
                ij = os.path.join(a.out, "inject.txt")
                if os.path.exists(ij):
                    try: toks = [x.strip().upper() for x in open(ij).read().replace("\\n", ",").split(",") if x.strip()]; os.remove(ij)
                    except Exception: toks = []
                    for tok in toks:
                        if tok == "STOP": a.secs = 0
                        elif tok == "FIGHT": fight = True
                        elif tok == "FIGHTOFF": fight = False
                        elif tok in PAD:
                            if a.target == "pc":
                                for _ in range(60):
                                    if os.path.getsize(pad) == 0: break
                                    time.sleep(0.05)
                                open(pad, "w").write(f"0x{PAD[tok]:04X}\\n")
                            elif h: post_key(h, tok)
                            presses.write(json.dumps({"t": round(time.time() - t0, 2), "button": tok, "inject": True}) + "\\n"); presses.flush(); time.sleep(1.5)
                if fight and t - last_fight >= 3.0:
                    last_fight = t
                    if a.target == "pc":
                        if os.path.getsize(pad) == 0: open(pad, "w").write(f"0x{PAD['CIRCLE']:04X}\\n")
                    elif h: post_key(h, "CIRCLE")
                    presses.write(json.dumps({"t": round(t, 2), "button": "CIRCLE", "fight": True}) + "\\n"); presses.flush()
'''
t = t.replace(a, inj + a)
c = '    NO_START_FROM = float(os.environ.get("PLAY_NO_START_FROM", "0"))\n'
assert t.count(c) == 1
t = t.replace(c, c + '    MANUAL = os.environ.get("PLAY_MANUAL", "0") == "1"; fight = False; last_fight = 0.0\n')
d = "                if t > 20 and not (MASH_FROM and t >= MASH_FROM) and (same >= 1 or t - last_press >= 12):\n"
assert t.count(d) == 1
t = t.replace(d, "                if t > 20 and not (MANUAL and pick is None) and not (MASH_FROM and t >= MASH_FROM) and (same >= 1 or t - last_press >= 12):\n")
open(p, "w", encoding="utf-8").write(t)
p = D + r"\fps_pacing_run.py"; t = open(p, encoding="utf-8").read()
t = t.replace('os.environ["PLAY_MASH_FROM"] = "0";', 'os.environ["PLAY_MANUAL"] = "1"; os.environ["PLAY_MASH_FROM"] = "0";')
t = t.replace('"--secs", "330"', '"--secs", "900"').replace('"--secs", "760"', '"--secs", "1100"')
open(p, "w", encoding="utf-8").write(t); print("ok")