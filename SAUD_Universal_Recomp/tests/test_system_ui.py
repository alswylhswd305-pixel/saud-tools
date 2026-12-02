"""SAUD System UI (system_ui/): the module's pure-logic unit tests (C++, built with clang-cl) and its engine wiring.
Synthetic data only: no game is started and no game build is touched."""
import inspect, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from saud import autoconv  # noqa: E402

SYSUI = os.path.join(ROOT, "system_ui")


class SystemUiLogicTests(unittest.TestCase):
    """system_ui/tests/test_sysui_logic.cpp against system_ui/src/sysui_logic.cpp"""

    def test_cpp_logic_unit_tests(self):
        clang, vcvars = autoconv.find_tool("clang_cl"), autoconv.find_tool("vcvars")
        if not clang or not vcvars:
            self.skipTest("clang-cl / vcvars not found")
        out = tempfile.mkdtemp(prefix="sysui_test_")
        exe = os.path.join(out, "test_sysui_logic.exe")
        bat = os.path.join(out, "build.bat")
        src = os.path.join(SYSUI, "src")
        with open(bat, "w") as f:
            f.write("@echo off\r\n"
                    f'call "{vcvars}" >nul || exit /b 90\r\n'
                    f'cd /d "{out}"\r\n'
                    f'"{clang}" /nologo /std:c++17 /EHsc /utf-8 /W3 /I"{src}" "{os.path.join(SYSUI, "tests", "test_sysui_logic.cpp")}" '
                    f'"{os.path.join(src, "sysui_logic.cpp")}" /Fe"{exe}" || exit /b 91\r\n')
        b = subprocess.run(["cmd", "/c", bat], capture_output=True, text=True, timeout=300)
        self.assertEqual(b.returncode, 0, b.stdout + b.stderr)
        r = subprocess.run([exe], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("CHECKS PASSED", r.stdout)


class SystemUiBuildGuardTests(unittest.TestCase):
    def test_extension_compiles_nothing_without_the_flag(self):
        cm = open(os.path.join(SYSUI, "saud_system_ui.cmake"), encoding="utf-8").read()
        guard = cm.index("if(NOT SAUD_SYSTEM_UI)")
        ret = cm.index("return()", guard)
        self.assertLess(ret, cm.index("add_library"))          # the flag check comes before anything is added
        self.assertNotIn("add_compile_options", cm)            # no global flag change for the game's other sources
        self.assertNotIn("add_definitions", cm)
        self.assertNotIn("CMAKE_CXX_FLAGS", cm)
        for f in ("sysui_core", "sysui_hle", "sysui_ui", "sysui_draw", "sysui_settings", "sysui_platform", "sysui_saves",
                  "sysui_trophy", "sysui_logic"):
            self.assertTrue(os.path.isfile(os.path.join(SYSUI, "src", f + ".cpp")), f)
            self.assertIn(f"/src/{f}.cpp", cm)

    def test_sources_keep_the_hle_rules(self):
        hle = open(os.path.join(SYSUI, "src", "sysui_hle.cpp"), encoding="utf-8").read()
        self.assertNotIn("PS3_HLE_UNRESOLVED", hle)            # never touched by the module
        # every dialog NID is only taken over when the overlay owns the service (test env = headless)
        self.assertIn("if (g_cfg.own_msgdialog)", hle)
        self.assertIn("if (g_cfg.own_osk)", hle)
        for nid in ("0x7603D3DBu", "0x20543730u", "0x62B0F803u", "0x7FCFC915u", "0x3D1E1931u"):
            self.assertIn(nid, hle)


class SystemUiEngineTests(unittest.TestCase):
    def engine(self, system_ui=True):
        e = autoconv.Engine(os.path.join(tempfile.mkdtemp(), "game.iso"), tempfile.mkdtemp(), system_ui=system_ui)
        e.wdir = tempfile.mkdtemp(prefix="sysui_work_")
        e.game_id = "BLJM00000"
        e.state = {"stages": {}, "options": {"env": {}}}
        return e

    def test_stage_is_last_and_on_by_default(self):
        self.assertEqual(autoconv.STAGES[-1], "system_ui")
        self.assertIn("system_ui", autoconv.STAGE_AR)
        self.assertIn("system_ui", autoconv.DEFAULT_TIMEOUT)
        d = autoconv.Engine(os.path.join(tempfile.mkdtemp(), "game.iso"), tempfile.mkdtemp())
        self.assertTrue(d.system_ui_on)                    # every converted game gets the overlay, no user step
        self.assertIn("--no-system-ui", inspect.getsource(autoconv.main))
        gui = open(os.path.join(ROOT, "saud", "autoconv_gui.py"), encoding="utf-8").read()
        self.assertIn("self.sysui = tk.BooleanVar(value=True)", gui)
        e = self.engine(system_ui=False)                   # switched off: the stage passes and builds nothing
        self.assertFalse(e.system_ui_on)
        r = e.st_system_ui(1)
        self.assertEqual(r.status, "PASS")
        self.assertIn("switched off", r.message)
        self.assertTrue(e._outputs_ok("system_ui"))
        self.assertIn("--system-ui", inspect.getsource(autoconv.main))
        self.assertTrue(os.path.isfile(autoconv.SYSTEM_UI_EXT))

    def test_stage_needs_the_base_boot(self):
        e = self.engine(system_ui=True)
        e.state["stages"] = {"run_test": {"status": "FAIL"}}
        r = e.st_system_ui(1)
        self.assertEqual(r.status, "FAIL")
        self.assertTrue(r.data.get("no_retry"))
        self.assertFalse(e._outputs_ok("system_ui"))      # on, but no exe yet

    def test_changed_overlay_sources_rebuild_the_exe(self):
        e = self.engine(system_ui=True)
        base, ui = self._exes(e)
        e.state["stages"] = {"build": {"exe": base}, "system_ui": {"exe": ui, "status": "PASS"}}
        self.assertFalse(e._outputs_ok("system_ui"))       # built before the source hash was recorded: rebuild once
        e.state["stages"]["system_ui"]["src_hash"] = autoconv.system_ui_src_hash()
        self.assertTrue(e._outputs_ok("system_ui"))
        e.state["stages"]["system_ui"]["src_hash"] = "0" * 16
        self.assertFalse(e._outputs_ok("system_ui"))
        self.assertEqual(autoconv.system_ui_src_hash(), autoconv.system_ui_src_hash())

    def test_test_environment_keeps_dialogs_headless(self):
        e = self.engine()
        env = e._boot_env()
        self.assertEqual(env["MSGDIALOG_ANSWER"], "yes")   # = the runtime default when unset
        self.assertEqual(env["SAUD_SETTINGS_OFF"], "1")
        self.assertEqual(env["PS3_HLE_UNRESOLVED"], "fail")
        e.state["options"]["env"] = {"MSGDIALOG_ANSWER": "no", "PS3_HLE_UNRESOLVED": "ignore"}
        env = e._boot_env()
        self.assertEqual(env["MSGDIALOG_ANSWER"], "no")    # a learned answer still wins
        self.assertEqual(env["PS3_HLE_UNRESOLVED"], "fail")

    def _exes(self, e):
        base = os.path.join(e.wdir, "build", "SAUD_PS3_BLJM00000.exe")
        ui = os.path.join(e.wdir, "build_system_ui", "SAUD_PS3_BLJM00000.exe")
        for p in (base, ui):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(b"MZ")
        os.utime(base, (1000000000, 1000000000))           # the System UI exe is built after the base exe
        os.utime(ui, (1000000100, 1000000100))
        return base, ui

    def test_launchers(self):
        e = self.engine(system_ui=True)
        base, ui = self._exes(e)
        e.state["stages"] = {"build": {"exe": base}}
        e._write_launcher("COMPLETE")
        normal = open(os.path.join(e.wdir, "PLAY_BLJM00000.bat"), encoding="ascii").read()
        self.assertIn(f'"{base}"', normal)                 # no System UI exe yet: the base exe
        self.assertFalse(os.path.exists(os.path.join(e.wdir, "PLAY_BLJM00000_SystemUI.bat")))
        self.assertFalse(os.path.exists(os.path.join(e.wdir, "PLAY_BLJM00000_Base.bat")))
        e.state["stages"]["system_ui"] = {"exe": ui, "status": "PASS"}
        e._write_launcher("COMPLETE")
        s = open(os.path.join(e.wdir, "PLAY_BLJM00000.bat"), encoding="ascii").read()
        self.assertIn(ui, s)                               # the player's launcher starts the System UI exe
        self.assertNotIn(f'"{base}"', s)
        self.assertNotIn("MSGDIALOG_ANSWER", s)            # a player run: the overlay draws the dialogs
        self.assertNotIn("SAUD_SETTINGS_OFF", s)
        self.assertEqual(open(os.path.join(e.wdir, "PLAY_BLJM00000_SystemUI.bat"), encoding="ascii").read(), s)
        b = open(os.path.join(e.wdir, "PLAY_BLJM00000_Base.bat"), encoding="ascii").read()
        self.assertIn(f'"{base}"', b)
        self.assertEqual([ln for ln in b.splitlines() if not ln.startswith("rem")],
                         [ln for ln in normal.splitlines() if not ln.startswith("rem")])   # = the base launcher
        if os.path.isfile(autoconv.SDL3_DLL):              # PlayStation pads: SDL3 next to the System UI exe only
            self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(ui), "SDL3.dll")))
            self.assertFalse(os.path.isfile(os.path.join(os.path.dirname(base), "SDL3.dll")))

    def test_launcher_ignores_a_stale_or_failed_system_ui_exe(self):
        e = self.engine(system_ui=True)
        base, ui = self._exes(e)
        e.state["stages"] = {"build": {"exe": base}, "system_ui": {"exe": ui, "status": "FAIL"}}
        e._write_launcher("COMPLETE_BASE_ONLY")
        self.assertIn(f'"{base}"', open(os.path.join(e.wdir, "PLAY_BLJM00000.bat"), encoding="ascii").read())
        e.state["stages"]["system_ui"]["status"] = "PASS"
        os.utime(ui, (999999000, 999999000))                # older than the base exe: built for an earlier base
        e._write_launcher("COMPLETE")
        self.assertIn(f'"{base}"', open(os.path.join(e.wdir, "PLAY_BLJM00000.bat"), encoding="ascii").read())

    def test_copy_sdl3_never_replaces_another_file(self):
        e = self.engine()
        e.log = lambda *a, **k: None
        d = tempfile.mkdtemp(prefix="sysui_sdl_")
        open(os.path.join(d, "SDL3.dll"), "wb").write(b"other")
        note = e._copy_sdl3(d)
        self.assertEqual(open(os.path.join(d, "SDL3.dll"), "rb").read(), b"other")
        self.assertTrue("kept" in note or "missing" in note)

    def test_menu_text_is_english_only(self):
        """every source of the overlay (what the player reads) and the engine/GUI text: no Arabic letters"""
        files = [os.path.join(SYSUI, "src", f) for f in os.listdir(os.path.join(SYSUI, "src"))]
        files += [os.path.join(SYSUI, "tests", f) for f in os.listdir(os.path.join(SYSUI, "tests"))]
        files += [os.path.join(SYSUI, "README.md"), os.path.join(ROOT, "saud", "autoconv_gui.py")]
        for p in files:
            if os.path.isfile(p) and ".bak" not in p:
                t = open(p, encoding="utf-8").read()
                bad = [c for c in t if 0x0600 <= ord(c) <= 0x06FF or 0x0750 <= ord(c) <= 0x077F or 0xFB50 <= ord(c) <= 0xFEFF and c != "\ufeff"]
                self.assertEqual(bad, [], p)

    def test_settings_rows_are_real_switches(self):
        """the Settings screen: every row that can change is wired; HDR is shown as not available (never a toggle)"""
        ui = open(os.path.join(SYSUI, "src", "sysui_ui.cpp"), encoding="utf-8").read()
        for label in ("Display mode", "Window size", "Render resolution", "VSync", "Frame-rate cap", "HDR",
                      "Master volume", "Button prompts", "Esc key pauses the game", "Trophy notifications"):
            self.assertIn(f'L"{label}"', ui)
        self.assertIn('r.push_back({R_HDR, L"HDR", L"Not available"', ui)
        hdr = ui[ui.index("r.push_back({R_HDR"):]
        self.assertTrue(hdr[:hdr.index("});")].rstrip().endswith("false"))   # disabled row
        self.assertIn("case R_HDR:\n        return;", ui)
        st = open(os.path.join(SYSUI, "src", "sysui_settings.cpp"), encoding="utf-8").read()
        self.assertIn('_putenv_s("SF_RENDER_SCALE"', st)   # render resolution drives the backend's own switch
        self.assertIn('_putenv_s("SF_HIDPI", "1")', st)
        plat = open(os.path.join(SYSUI, "src", "sysui_platform.cpp"), encoding="utf-8").read()
        self.assertIn('"SDL_GetGamepadType"', plat)        # PlayStation pads are told apart by their SDL3 type


if __name__ == "__main__":
    unittest.main()
