"""Tests for the `python -m saud verify` command and the AutoConverter Verify Links helper."""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from saud import autoconv_gui
import saud.__main__ as saud_main


def _make_converted(path):
    os.makedirs(os.path.join(path, "elf"), exist_ok=True)
    os.makedirs(os.path.join(path, "project"), exist_ok=True)
    with open(os.path.join(path, "analysis.json"), "w", encoding="utf-8") as fh:
        fh.write("{}")


class ResolveVerifyGameDir(unittest.TestCase):
    def test_work_dir_already_converted(self):
        with tempfile.TemporaryDirectory() as root:
            _make_converted(root)
            self.assertEqual(
                autoconv_gui.resolve_verify_game_dir(root),
                os.path.abspath(root),
            )

    def test_single_title_id_subfolder_is_auto_picked(self):
        with tempfile.TemporaryDirectory() as root:
            game = os.path.join(root, "BLJM60313")
            _make_converted(game)
            os.makedirs(os.path.join(root, "empty"))
            self.assertEqual(
                autoconv_gui.resolve_verify_game_dir(root),
                os.path.abspath(game),
            )

    def test_multiple_converted_folders_without_hint_returns_work_dir(self):
        with tempfile.TemporaryDirectory() as root:
            _make_converted(os.path.join(root, "BLJM60313"))
            _make_converted(os.path.join(root, "BLUS12345"))
            self.assertEqual(
                autoconv_gui.resolve_verify_game_dir(root),
                os.path.abspath(root),
            )

    def test_title_id_hint_picks_the_matching_folder(self):
        with tempfile.TemporaryDirectory() as root:
            game = os.path.join(root, "BLJM60313")
            _make_converted(game)
            _make_converted(os.path.join(root, "BLUS12345"))
            self.assertEqual(
                autoconv_gui.resolve_verify_game_dir(root, title_id="BLJM60313"),
                os.path.abspath(game),
            )

    def test_engine_wdir_is_preferred(self):
        with tempfile.TemporaryDirectory() as root:
            game = os.path.join(root, "BLJM60313")
            _make_converted(game)
            _make_converted(os.path.join(root, "BLUS12345"))
            self.assertEqual(
                autoconv_gui.resolve_verify_game_dir(root, engine_wdir=game),
                os.path.abspath(game),
            )

    def test_missing_work_dir_returns_normalized_path(self):
        path = os.path.join(tempfile.gettempdir(), "no_such_saud_work_dir_xyz")
        self.assertFalse(os.path.isdir(path))
        self.assertEqual(
            autoconv_gui.resolve_verify_game_dir(path),
            os.path.abspath(path),
        )


class VerifyCli(unittest.TestCase):
    def test_verify_delegates_game_dir_and_report_flags(self):
        with mock.patch("saud.link_verifier.main", return_value=0) as fn:
            rc = saud_main.main(["verify", r"C:\game", "--json", "out.json", "--html", "out.html"])
        self.assertEqual(rc, 0)
        fn.assert_called_once_with([r"C:\game", "--json", "out.json", "--html", "out.html"])

    def test_verify_gui_flag_is_forwarded(self):
        with mock.patch("saud.link_verifier.main", return_value=0) as fn:
            rc = saud_main.main(["verify", "--gui"])
        self.assertEqual(rc, 0)
        fn.assert_called_once_with(["--gui"])

    def test_verify_gui_with_game_dir_is_forwarded(self):
        with mock.patch("saud.link_verifier.main", return_value=0) as fn:
            rc = saud_main.main(["verify", r"C:\game", "--gui"])
        self.assertEqual(rc, 0)
        fn.assert_called_once_with([r"C:\game", "--gui"])


class VerifierLaunchCommand(unittest.TestCase):
    def test_command_uses_gui_and_path(self):
        cmd, cwd = autoconv_gui.verifier_command(r"C:\work\BLJM60313")
        self.assertIn("-m", cmd)
        self.assertIn("saud.link_verifier", cmd)
        self.assertIn("--gui", cmd)
        self.assertEqual(cmd[-1], r"C:\work\BLJM60313")
        self.assertTrue(os.path.isdir(cwd))
        self.assertTrue(os.path.isfile(os.path.join(cwd, "saud", "link_verifier.py")))

    def test_launch_does_not_block_or_start_without_popen(self):
        with mock.patch("subprocess.Popen") as popen:
            popen.return_value = mock.Mock()
            autoconv_gui.launch_link_verifier(r"C:\work\BLJM60313")
        popen.assert_called_once()
        args, kwargs = popen.call_args
        cmd = args[0]
        self.assertIn("saud.link_verifier", cmd)
        self.assertIn("--gui", cmd)
        self.assertTrue(kwargs.get("cwd"))


class VerifyLinksButton(unittest.TestCase):
    def test_button_label_present_on_app(self):
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
        root.withdraw()
        try:
            autoconv_gui.App(root)
            texts = []

            def walk(w):
                try:
                    texts.append(str(w.cget("text")))
                except tk.TclError:
                    pass
                for c in w.winfo_children():
                    walk(c)

            walk(root)
            self.assertIn("Verify Links", texts)
            self.assertIn("Open report", texts)
            self.assertIn("Open work folder", texts)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
