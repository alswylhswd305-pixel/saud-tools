# Good first issues (drafts)

These are texts for issues that can be opened on GitHub. They are small, safe, and need no game files. Labels: `good first issue`.

---
## 1. Tests: skip cleanly when `tkinter` is missing
**Where:** `SAUD_Universal_Recomp/tests/test_verify_integrate.py`
**Problem:** On a machine without `tkinter` (most Linux servers) the test file fails to import (`from saud import autoconv_gui`), so one error is reported instead of a skip.
**Task:** Guard the import so the tests are *skipped* with a clear message when `tkinter` is not available. Do not change what the tests check.
**Done when:** `python -m unittest discover -s tests -p "test_*.py"` shows a skip, not an import error, for this file.

---
## 2. Tests: handle the missing `find_spu_functions` helper
**Where:** `SAUD_Universal_Recomp/tests/test_red12_fixes.py`
**Problem:** The test imports `find_spu_functions`, which is not part of this repo, so the file errors on import.
**Task:** Either skip the test when that module is not importable, or mock the small part it needs. Explain in a comment which you chose.
**Done when:** The file is skipped or passes, with no import error.

---
## 3. Add a tiny synthetic example for `rrc_decode.py`
**Where:** `SAUD_Universal_Recomp/tools/rpcs3_compare/rrc_decode.py`
**Problem:** There is no test, because real RPCS3 captures contain game data and cannot be shared.
**Task:** Write a small script (or test) that builds a fake capture with 2 or 3 invented draw records and checks that `rrc_decode.py` reads them back. No real game data.
**Done when:** A new test file passes and the README of the folder says how to run it.

---
## 4. `--help` for every tool in `tools/rpcs3_compare/`
**Problem:** Some tools only explain themselves in the first lines of the file.
**Task:** Make sure each script prints a useful `--help` (use `argparse`) with one example line, and does nothing else when `--help` is given. Do not change what the tools do.
**Done when:** `python tool.py --help` works for each file and exits with code 0.

---
## 5. Docs: a "for non-programmers" page
**Where:** new file `docs/FOR_BEGINNERS.md`
**Task:** In plain English (or Arabic), explain in one page: what recompilation means, why a game can freeze or show a black screen, and what the colour result GREEN / YELLOW / RED of the link verifier means. Use `SAUD_Universal_Recomp/START_HERE.md` as the source and do not invent numbers.
**Done when:** Someone who has never programmed can follow it. Link it from `README.md`.
