"""Release acceptance runs the actual CLI exactly as VS Code does."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]


class AcceptanceCLI(unittest.TestCase):
    def invoke(self, command, filename, answers=''):
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1',
                   DAD_LEARNING_MODE='stable', DAD_LM_BASE='http://127.0.0.1:1/v1')
        return subprocess.run([sys.executable, str(ROOT/'dad.py'), command, str(filename)],
                              input=answers, capture_output=True, text=True,
                              encoding='utf-8', env=env, cwd=ROOT, timeout=10)

    def assert_runs(self, path, answers, expected):
        result = self.invoke('run', path, answers)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip().splitlines()[-1], expected)
        self.assertNotIn('Traceback', result.stderr)
        self.assertNotIn('SyntaxError', result.stderr)

    def test_principal_eggs(self):
        self.assert_runs(ROOT/'examples'/'البيض.ضاد', '22\n', '18')

    def test_principal_salary_attached_currency(self):
        self.assert_runs(ROOT/'examples'/'الراتب.ضاد', '1200دك\n845دك\n', '355')

    def test_salary_spaced_currency(self):
        self.assert_runs(ROOT/'examples'/'الراتب.ضاد', '1200 دك\n845 دك\n', '355')

    def test_salary_named_currency(self):
        self.assert_runs(ROOT/'examples'/'الراتب.ضاد', '1200 دينار\n845 دينار\n', '355')

    def test_salary_arabic_digits(self):
        self.assert_runs(ROOT/'examples'/'الراتب.ضاد', '١٢٠٠دك\n٨٤٥دك\n', '355')

    def test_eggs_then_preserves_context(self):
        source = (ROOT/'examples'/'البيض.ضاد').read_text(encoding='utf-8').strip().replace('\n', ' ثم ')
        folder = Path(tempfile.gettempdir())/('aldad-acceptance-'+uuid.uuid4().hex)
        folder.mkdir()
        path = folder/'eggs.dad'
        try:
            path.write_text(source, encoding='utf-8')
            self.assert_runs(path, '٢٢\n', '18')
        finally:
            path.unlink(missing_ok=True)
            folder.rmdir()

    def test_questions_eggs_no_duplicate_input(self):
        result = self.invoke('questions', ROOT/'examples'/'البيض.ضاد')
        self.assertEqual(result.returncode, 0, result.stderr)
        questions = json.loads(result.stdout)
        self.assertEqual(len(questions), 1)
        self.assertIn('البيض', questions[0])

    def test_questions_salary_no_duplicate_input(self):
        result = self.invoke('questions', ROOT/'examples'/'الراتب.ضاد')
        self.assertEqual(result.returncode, 0, result.stderr)
        questions = json.loads(result.stdout)
        self.assertEqual(len(questions), 2)
        self.assertIn('الراتب', questions[0])
        self.assertIn('صرفت', questions[1])


if __name__ == '__main__':
    unittest.main()
