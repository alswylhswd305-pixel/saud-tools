"""Run every original self-test and the permanent regression suite, offline."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import re
import sys
import unittest

import test_regressions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, help="Write machine-readable results")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    legacy_out, legacy_err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(legacy_out), contextlib.redirect_stderr(legacy_err):
        legacy_status = test_regressions.dad.selftest()
    match = re.search(r"(?m)^(\d+)/(\d+)$", legacy_out.getvalue())
    if not match:
        raise RuntimeError("Original self-test did not report its test counts")
    legacy_passed, legacy_total = map(int, match.groups())
    print(f"Original self-tests: {legacy_passed}/{legacy_total}")
    if legacy_err.getvalue():
        print(legacy_err.getvalue(), file=sys.stderr)
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_regressions)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    bad = result.failures + result.errors
    report = {
        "engine_directory": str(test_regressions.ENGINE_DIR),
        "legacy": {"total": legacy_total, "passed": legacy_passed, "failed": legacy_total - legacy_passed, "details": legacy_err.getvalue()},
        "regressions": {"total": result.testsRun, "passed": result.testsRun - len(bad) - len(result.skipped), "failed": len(bad), "skipped": len(result.skipped), "failures": [{"test": case.id(), "details": details} for case, details in bad]},
        "total": legacy_total + result.testsRun,
        "passed": legacy_passed + result.testsRun - len(bad) - len(result.skipped),
        "failed": legacy_total - legacy_passed + len(bad),
        "skipped": len(result.skipped),
    }
    print(f"Total: {report['passed']} passed, {report['failed']} failed, {report['skipped']} skipped ({report['total']} tests)")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if legacy_status == 0 and result.wasSuccessful() and not result.skipped else 1


if __name__ == "__main__":
    raise SystemExit(main())
