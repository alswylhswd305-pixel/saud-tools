"""CLI regressions: Arabic diagnostics, question discovery, and offline drawing."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import shutil
import uuid
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import dad
import vnext


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        temp_root = ROOT / 'work'
        temp_root.mkdir(exist_ok=True)
        self.folder = temp_root / ('runtime-' + uuid.uuid4().hex)
        self.folder.mkdir()
        self.program = self.folder / 'برنامج.ضاد'

    def tearDown(self):
        self.assertTrue(self.folder.resolve().is_relative_to((ROOT / 'work').resolve()))
        shutil.rmtree(self.folder)

    def cli(self, text, command='run', input=''):
        self.program.write_text(text, encoding='utf-8')
        env = dict(os.environ, PYTHONIOENCODING='utf-8', DAD_LEARNING_MODE='stable',
                   DAD_OUT_DIR=str(self.folder), DAD_LM_BASE='http://127.0.0.1:1/v1')
        return subprocess.run([sys.executable, str(ROOT / 'dad.py'), command, str(self.program)],
                              input=input, capture_output=True, text=True, encoding='utf-8', env=env, timeout=10)

    def assert_arabic_error(self, result, line=None):
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('⚠', result.stderr)
        self.assertNotRegex(result.stderr, r'Traceback|SyntaxError|TokenError|NameError|TypeError|ValueError|FileNotFoundError|EOFError')
        if line:
            self.assertIn(f'السطر {line}', result.stderr)

    def test_syntax_error_points_to_program_line(self):
        self.assert_arabic_error(self.cli('قل بداية\nالقيمة ='), line=2)

    def test_runtime_error_points_to_program_frame(self):
        self.assert_arabic_error(self.cli('السلة = [1]\nاطبع(السلة[3])'), line=2)

    def test_runtime_helper_error_points_to_program_frame(self):
        self.assert_arabic_error(self.cli('قل بداية\nافتح مفقود.txt'), line=2)

    def test_custom_exception_does_not_leak_message(self):
        result = self.cli('ارفع استثناء("internal English detail")')
        self.assert_arabic_error(result, line=1)
        self.assertNotIn('internal English detail', result.stderr)

    def test_system_exit_text_does_not_leak_message(self):
        result = self.cli('خروج("SyntaxError: raw detail")')
        self.assert_arabic_error(result)

    def test_base_exception_does_not_leak_traceback(self):
        result = self.cli('ارفع BaseException("raw internal detail")')
        self.assert_arabic_error(result, line=1)
        self.assertNotIn('raw internal detail', result.stderr)

    def test_missing_input_is_arabic(self):
        self.assert_arabic_error(self.cli('اسأل كم العمر'), line=1)

    def test_missing_library_is_arabic(self):
        self.assert_arabic_error(self.cli('استورد aldad_missing_module_regression'), line=1)

    def test_bom_file_runs(self):
        result = self.cli('\ufeffاحسب 2 زائد 3\nقل الناتج')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), '5')

    def test_question_discovery_ignores_text_that_looks_like_code(self):
        result = self.cli('النص = "_dad_ask(\'ليس سؤالاً\')"\nقل النص', 'questions')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_question_discovery_preserves_order(self):
        result = self.cli('اسأل كم الراتب ثم اسأل كم صرفت', 'questions')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ['كم الراتب؟', 'كم صرفت؟'])

    def test_question_discovery_rejects_invalid_program(self):
        self.assert_arabic_error(self.cli('القيمة =', 'questions'))

    def test_drawing_is_local_even_through_legacy_runtime(self):
        with patch('urllib.request.urlopen', side_effect=AssertionError('network used')):
            svg = dad.draw_svg('بيت وشجرة')
        self.assertIn('<svg', svg)
        self.assertIn('</svg>', svg)

    def test_unknown_drawing_does_not_request_ai(self):
        with patch('urllib.request.urlopen', side_effect=AssertionError('network used')):
            with self.assertRaises(vnext.DadError):
                dad.draw_svg('تنين')

    def test_redraw_keeps_existing_file(self):
        self.program.write_text('<svg>original</svg>', encoding='utf-8')
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = dad.main(['dad.py', 'redraw', str(self.program), 'اجعلها حمراء'])
        self.assertEqual(code, 1)
        self.assertEqual(self.program.read_text(encoding='utf-8'), '<svg>original</svg>')
        self.assertNotIn('Traceback', err.getvalue())


def missing_file_case(command):
    def test(self):
        missing = self.folder / 'غير_موجود.ضاد'
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = dad.main(['dad.py', command, str(missing)])
        self.assertEqual(code, 1)
        self.assertIn('الملف غير موجود', err.getvalue())
        self.assertNotIn('Traceback', err.getvalue())
    return test


def unclosed_case(command):
    def test(self):
        self.assert_arabic_error(self.cli('اطبع(', command))
    return test


for _command in ['run', 'check', 'show', 'py', 'questions', 'read']:
    setattr(RuntimeTests, 'test_missing_file_' + _command, missing_file_case(_command))
for _command in ['run', 'check', 'show', 'py', 'questions', 'read']:
    setattr(RuntimeTests, 'test_unclosed_parenthesis_' + _command, unclosed_case(_command))


if __name__ == '__main__':
    unittest.main()
