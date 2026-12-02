"""sf_kbm_test.py -- automated functional test of the [sf-kbm] PC keyboard + mouse layout (native_n23 and later).

  python sf_kbm_test.py [--bat PLAY_Strikeforce_NATIVE_N24.bat@SF_RENDER_SCALE=3]

Our own test game only (sandbox save, sf_battle_bench --kbm: keyboard on, SDL3 + XInput off, so port 0 is the keyboard).
Replay to the village, then with the game window in the foreground and the game's own input = real Windows input
(keybd_event / mouse_event, read by the game with GetAsyncKeyState / GetCursorPos exactly as a person's keys):
  1. idle 2 s                       -> position must not change (control)
  2. hold W 2 s, then S 2 s         -> the player must move > 300 units, and S must bring it back toward the start
  3. hold A 1.5 s / D 1.5 s         -> moves sideways
  4. mouse right 1 s (camera)       -> picture must change much more than in the idle control (screenshot diff)
  5. Space (jump)                   -> height (y) must rise during the jump
Every key/button is released at the end and the focus handed back (the game releases its cursor clip on focus loss).
This takes the PC's real keyboard focus for ~30 s: run it only when nobody is using the PC.
Report: battle_bench/<ts>_kbm_test/kbm.md
"""
import argparse, ctypes, datetime, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sf_quests as Q
CA, DW, SF = Q.CA, Q.DW, Q.SF
u32 = ctypes.windll.user32
KEYUP, MOVE = 0x0002, 0x0001
VK = {"W": 0x57, "A": 0x41, "S": 0x53, "D": 0x44, "E": 0x45, "SPACE": 0x20, "ALT": 0x12}

def key(vk, down): u32.keybd_event(vk, 0, 0 if down else KEYUP, 0)
def hold(name, secs): key(VK[name], True); time.sleep(secs); key(VK[name], False)
def release_all():
    for v in VK.values(): key(v, False)

def game_window(pid):
    found = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        p = ctypes.c_ulong(); u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(h) and u32.GetWindowTextLengthW(h) > 0: found.append(h)
        return True
    u32.EnumWindows(cb, 0); return found[0] if found else None

def focus(h):
    key(VK["ALT"], True); key(VK["ALT"], False)   # lets SetForegroundWindow pass the foreground lock
    u32.ShowWindow(h, 5); u32.SetForegroundWindow(h); time.sleep(0.8)
    return u32.GetForegroundWindow() == h

def shot_arr(path):
    Q.shot(path)
    from PIL import Image; import numpy as np
    return np.asarray(Image.open(path).convert("L").resize((480, 270)), dtype=np.float32)

def dist(a, b): return ((a[0] - b[0]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--bat", default="PLAY_Strikeforce_NATIVE_N24.bat@SF_RENDER_SCALE=3"); a = ap.parse_args()
    rd = os.path.join(SF, "battle_bench", datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "_kbm_test"); os.makedirs(rd)
    lf = open(os.path.join(rd, "run_log.txt"), "a", encoding="utf-8")
    def say(s): s = time.strftime("%H:%M:%S ") + s; print(s, flush=True); lf.write(s + "\n"); lf.flush()
    bat, *envs = a.bat.split("@"); res = dict(bat=a.bat); bench = None
    try:
        before = set(os.listdir(os.path.join(SF, "battle_bench")))
        bench = subprocess.Popen(Q.PY + [os.path.join(HERE, "sf_battle_bench.py"), "--bat", bat, "--rec", Q.REC, "--label", "kbm",
                                         "--until-anchor", "1508:10", "--extra", "600", "--anchor-timeout", "60", "--kbm"]
                                 + sum((["--env", e] for e in envs), []), stdout=open(os.path.join(rd, "bench.txt"), "w"), stderr=subprocess.STDOUT)
        brd = CA.wait_for(lambda: next((os.path.join(SF, "battle_bench", n) for n in os.listdir(os.path.join(SF, "battle_bench"))
                                        if n not in before and n.endswith("kbm") and "kbm_test" not in n), None), 60)
        ev = CA.wait_for(lambda: CA.until_event(brd) if brd else None, 300, 1.0)
        if ev != "until" and not getattr(main, "_retried", False):   # replay desync happens now and then: one fresh retry
            say(f"replay did not reach the village ({ev}); one retry"); Q.close(bench); main._retried = True; release_all()
            before = set(os.listdir(os.path.join(SF, "battle_bench")))
            bench = subprocess.Popen(Q.PY + [os.path.join(HERE, "sf_battle_bench.py"), "--bat", bat, "--rec", Q.REC, "--label", "kbm",
                                             "--until-anchor", "1508:10", "--extra", "600", "--anchor-timeout", "60", "--kbm"]
                                     + sum((["--env", e] for e in envs), []), stdout=open(os.path.join(rd, "bench2.txt"), "w"), stderr=subprocess.STDOUT)
            brd = CA.wait_for(lambda: next((os.path.join(SF, "battle_bench", n) for n in os.listdir(os.path.join(SF, "battle_bench"))
                                            if n not in before and n.endswith("kbm") and "kbm_test" not in n), None), 60)
            ev = CA.wait_for(lambda: CA.until_event(brd) if brd else None, 300, 1.0)
        if ev != "until": raise RuntimeError(f"replay did not reach the village ({ev})")
        g = DW.Game(); time.sleep(3); pid = DW.our_game(); h = game_window(pid)
        if not h or not focus(h): raise RuntimeError("could not bring the game window to the foreground")
        say("game window in the foreground; keyboard/mouse test starts")
        p0 = g.pos(); s0 = shot_arr(os.path.join(rd, "0_start.png")); time.sleep(2.0)
        p1 = g.pos(); s1 = shot_arr(os.path.join(rd, "1_idle.png"))
        res["idle_move"] = round(dist(p0, p1), 1); res["idle_diff"] = round(float(abs(s1 - s0).mean()), 2)
        hold("W", 2.0); time.sleep(0.4); p2 = g.pos(); res["W_move"] = round(dist(p1, p2), 1)
        hold("S", 2.0); time.sleep(0.4); p3 = g.pos(); res["S_move"] = round(dist(p2, p3), 1); res["S_back_to_start"] = round(dist(p1, p3), 1)
        hold("A", 1.5); time.sleep(0.4); p4 = g.pos(); hold("D", 1.5); time.sleep(0.4); p5 = g.pos()
        res["A_move"] = round(dist(p3, p4), 1); res["D_move"] = round(dist(p4, p5), 1)
        say(f"moves idle {res['idle_move']} W {res['W_move']} S {res['S_move']} (end {res['S_back_to_start']} from start) A {res['A_move']} D {res['D_move']}")
        s5 = shot_arr(os.path.join(rd, "2_before_mouse.png"))
        for _ in range(50): u32.mouse_event(MOVE, 40, 0, 0, 0); time.sleep(0.02)
        time.sleep(0.5); s6 = shot_arr(os.path.join(rd, "3_after_mouse.png")); res["mouse_diff"] = round(float(abs(s6 - s5).mean()), 2)
        # [2026-11-30] Cross/Circle in the village: Space (= Cross) at the Noticeboard opens its menu, E (= Circle) closes it.
        # (Cross does not jump in the village, so the earlier jump check could not pass there.)
        # [2026-11-30 layout 1.0] Shift = dash (R1), Esc = game pause (Start), F10 = PC Options (not Esc)
        q0 = g.pos(); key(0x10, True); time.sleep(0.12); key(0x10, False); time.sleep(1.0); q1 = g.pos()
        res["shift_dash_move"] = round(dist(q0, q1), 1)
        b0 = shot_arr(os.path.join(rd, "3b_before_esc.png")); key(0x1B, True); time.sleep(0.12); key(0x1B, False); time.sleep(1.8)
        b1 = shot_arr(os.path.join(rd, "3c_after_esc.png")); res["esc_pause_diff"] = round(float(abs(b1 - b0).mean()), 2)
        key(0x1B, True); time.sleep(0.12); key(0x1B, False); time.sleep(1.8)   # Esc again: back out of the pause menu
        key(0x79, True); time.sleep(0.12); key(0x79, False); time.sleep(1.2)   # F10: PC Options
        b2 = shot_arr(os.path.join(rd, "3d_after_f10.png")); key(0x79, True); time.sleep(0.12); key(0x79, False); time.sleep(1.0)
        res["f10_menu_diff"] = round(float(abs(b2 - b0).mean()), 2)
        say(f"Shift dash move {res['shift_dash_move']}, Esc pause diff {res['esc_pause_diff']}, F10 menu diff {res['f10_menu_diff']}")
        say(f"mouse diff {res['mouse_diff']} (idle {res['idle_diff']}); walking to the Noticeboard for Space/E")
        DW.walk_to_board(g, Q.BOARD, log=say); time.sleep(1.5)
        base = shot_arr(os.path.join(rd, "4_board.png"))
        key(VK["SPACE"], True); time.sleep(0.15); key(VK["SPACE"], False); time.sleep(2.5)
        opened = shot_arr(os.path.join(rd, "5_after_space.png")); res["space_diff"] = round(float(abs(opened - base).mean()), 2)
        # the first Space shows the board's dialogue box, which only Cross advances (n31 run 2026-11-30): a second Space
        # opens the request list; E (= Circle) must then leave the list (screen changes away from the list again)
        key(VK["SPACE"], True); time.sleep(0.15); key(VK["SPACE"], False); time.sleep(2.0)
        lst = shot_arr(os.path.join(rd, "5b_list.png")); res["list_vs_dialogue"] = round(float(abs(lst - opened).mean()), 2)
        closed_diff = None
        for k in range(3):
            key(VK["E"], True); time.sleep(0.15); key(VK["E"], False); time.sleep(1.5)
            cl = shot_arr(os.path.join(rd, f"6_after_e{k}.png")); closed_diff = round(float(abs(cl - lst).mean()), 2)
            if closed_diff > 12.0: break
        res["e_left_list_diff"] = closed_diff
        say(f"Space: dialogue diff {res['space_diff']}, list vs dialogue {res['list_vs_dialogue']}; E left the list: diff {closed_diff}")
        chk = dict(idle_still=res["idle_move"] < 30, W_moves=res["W_move"] > 300, S_returns=res["S_back_to_start"] < res["W_move"] * 0.6,
                   A_moves=res["A_move"] > 200, D_moves=res["D_move"] > 200, mouse_turns_camera=res["mouse_diff"] > max(4.0, 3 * res["idle_diff"]),
                   space_confirms=res["space_diff"] > 12.0 and res["list_vs_dialogue"] > 12.0, e_cancels=closed_diff is not None and closed_diff > 12.0,
                   esc_pauses=res.get("esc_pause_diff", 0) > max(2.0, 3 * res["idle_diff"]), f10_opens_pc_menu=res.get("f10_menu_diff", 0) > 12.0)
        res["checks"] = chk; res["pass"] = all(chk.values())
    except Exception as ex:
        res["error"] = f"{type(ex).__name__}: {ex}"; res["pass"] = False
    finally:
        release_all()
        u32.SetForegroundWindow(u32.GetShellWindow())   # focus away: the game drops its cursor clip
        if bench: Q.close(bench)
    say(json.dumps(res))
    with open(os.path.join(rd, "kbm.md"), "w", encoding="utf-8") as f:
        f.write(f"# [sf-kbm] keyboard+mouse functional test ({a.bat})\n\nResult: **{'PASS' if res.get('pass') else 'FAIL'}**\n\n")
        for k, v in res.items(): f.write(f"- {k}: {v}\n")
    sys.exit(0 if res.get("pass") else 1)

if __name__ == "__main__":
    main()
