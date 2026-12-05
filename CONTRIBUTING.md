# How to contribute to saud-tools

Thank you for wanting to help. This page is the short version. You do not need to be an expert.

## 1. What this project is
`saud-tools` is a collection of tools, scripts and documents for turning PlayStation 3 games into PC programs
(the main part is `SAUD_Universal_Recomp/`). The code is source code only. There are no games here.

## 2. Ways to help (pick one)
- **Test.** Run the tests (see section 4) on your computer and tell us what fails. Linux, macOS and Windows reports are all useful.
- **Report a bug.** Open an issue. Say what you ran, what you expected, what happened, and paste the last lines of the log.
- **Improve the docs.** If something in `README.md` or `SAUD_Universal_Recomp/START_HERE.md` confused you, fix the words.
- **Write a test** for a tool that has none.
- **Fix a small thing.** See `docs/GOOD_FIRST_ISSUES_DRAFT.md` for ideas that are small and safe.
- **Translate** a document. Arabic is very welcome.

## 3. Rules (please read)
1. **Never upload game files.** No ISO, PKG, RAP, EDAT, SELF, ELF, EBOOT, SPRX, game saves, game screenshots that show copyrighted
   art, console firmware or keys. Use your own legally dumped games on your own computer.
2. **No RPCS3 or other GPL code** copied into this repo. Reading how something works is fine; copy-pasting code is not.
   Code taken from MIT/BSD projects must keep its licence notice and be listed in `NOTICE.md`.
3. **No personal data.** No real names, e-mails, passwords, tokens, or paths like `C:\Users\<your name>\`. Use environment
   variables or relative paths.
4. **No big binaries.** No `.exe`, `.dll`, `.obj`, dumps, or recorded videos. Small text files only.
5. **Measured numbers only.** If you write "this is 20% faster" or "this fixes the freeze", say which command or log shows it.
6. Be kind. Short, clear messages are best.

## 4. Run the tests
You need Python 3.10 or newer. From the repo root:

```
cd SAUD_Universal_Recomp
python -m unittest discover -s tests -p "test_*.py"
```

The diagnostics radar has its own tests: `cd SAUD_Universal_Recomp/tools/diagnostics` then `python -m unittest -v`.

Some tests need Windows-only parts (for example `tkinter` for the GUI) or private engine files that are not in this repo.
Those are skipped or reported as "import error". That is known. A new failure that is not in that list is a bug worth reporting.

## 5. Send a change (pull request)
1. Fork the repo and make a branch.
2. Keep the change small and focused (one idea per pull request).
3. Run the tests. Add a test if you can.
4. Open a pull request and explain what and why in plain words.
5. By sending a contribution you accept `CONTRIBUTING-CLA.md`. This is what lets the project stay dual-licensed
   (AGPL-3.0-or-later for individuals and open source, plus a commercial licence for companies). You keep your copyright.

## 6. Questions
Open an issue with the label `question`.
