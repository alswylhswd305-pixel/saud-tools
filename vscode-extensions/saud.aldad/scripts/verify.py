"""Run the unchanged legacy suite, permanent regressions, and extension tests."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def verify():
    import dad
    os.environ['DAD_LEARNING_MODE'] = 'stable'
    started = time.perf_counter()
    groups = []
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = dad.selftest()
    match = re.search(r'^(\d+)/(\d+)$', out.getvalue(), re.M)
    passed, total = map(int, match.groups()) if match else (0, 327)
    groups.append(dict(name='legacy_2.2.0', total=total, passed=passed,
                       failed=total-passed, skipped=0, ok=status == 0 and total == 327,
                       log=out.getvalue()+err.getvalue()))
    output = io.StringIO()
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'), pattern='test_*.py')
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    failed = len(result.failures)+len(result.errors)+len(result.unexpectedSuccesses)
    groups.append(dict(name='python_regressions', total=result.testsRun,
                       passed=result.testsRun-failed-len(result.skipped)-len(result.expectedFailures),
                       failed=failed, skipped=len(result.skipped)+len(result.expectedFailures),
                       ok=result.wasSuccessful() and not result.skipped and not result.expectedFailures,
                       log=output.getvalue()))
    node = shutil.which('node')
    for test in sorted((ROOT / 'tests').glob('test_*.js')):
        if not node:
            groups.append(dict(name=test.name, total=0, passed=0, failed=0, skipped=1,
                               ok=False, log='Node.js is required for extension tests.'))
            continue
        proc = subprocess.run([node, '--test-reporter=tap', str(test)], cwd=ROOT, capture_output=True,
                              text=True, encoding='utf-8', timeout=120)
        log = proc.stdout+proc.stderr
        def count(label):
            hit = re.search(r'^# '+label+r' (\d+)$', log, re.M)
            return int(hit.group(1)) if hit else 0
        groups.append(dict(name=test.name, total=count('tests'), passed=count('pass'),
                           failed=count('fail'), skipped=count('skipped')+count('todo'),
                           ok=proc.returncode == 0 and count('tests') > 0 and count('fail') == 0,
                           log=log))
    syntax_errors = []
    for source in ROOT.rglob('*.py'):
        if '__pycache__' not in source.parts:
            try:
                compile(source.read_text(encoding='utf-8'), str(source), 'exec')
            except Exception as error:
                syntax_errors.append(f'{source.relative_to(ROOT)}: {error}')
    if node:
        for source in ROOT.glob('*.js'):
            proc = subprocess.run([node, '--check', str(source)], capture_output=True,
                                  text=True, encoding='utf-8', timeout=30)
            if proc.returncode:
                syntax_errors.append(proc.stderr)
    return dict(version=json.loads((ROOT/'package.json').read_text(encoding='utf-8'))['version'],
                python=sys.version.split()[0], duration_seconds=round(time.perf_counter()-started, 3),
                total=sum(g['total'] for g in groups), passed=sum(g['passed'] for g in groups),
                failed=sum(g['failed'] for g in groups), skipped=sum(g['skipped'] for g in groups),
                ok=all(g['ok'] for g in groups) and not syntax_errors,
                syntax_errors=syntax_errors, groups=groups)


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('--json', type=Path, help='Write complete test results and logs')
    args = parser.parse_args()
    report = verify()
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    for group in report['groups']:
        print(f"{group['name']}: {group['passed']}/{group['total']} passed, {group['failed']} failed")
        if not group['ok']:
            print(group['log'][-5000:])
    print(f"TOTAL {report['passed']}/{report['total']}; failed={report['failed']}; skipped={report['skipped']}")
    raise SystemExit(0 if report['ok'] else 1)
