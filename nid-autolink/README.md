# nid_autolink.py — أداة ربط دوال النظام (NIDs) / NID auto-link helper

## بالعربي (مختصر)

**وش تسوي؟** تقرا قائمة دوال النظام اللي تطلبها اللعبة (346)، وتعرف اسم كل وحدة بنفسها (SHA-1)،
وتدوّر في سورس ps3recomp والبورت: مربوطة صح؟ دمية (stub)؟ ناقصة؟ بعدين ترتّبها بالأهمية
وتطلع ملف هياكل (skeletons) **يسجّل كل نداء** للدوال الناقصة.

**قواعد الأمان:**
- قراءة بس. ما تكتب إلا داخل مجلد `--out` الجديد (وترفض إذا كان داخل السورس).
- بايثون 3 عادي، بدون تنزيل ولا تثبيت، بدون إنترنت.
- ما تنسخ EBOOT ولا كود مرفوع (lifted) لأي مكان، وتتخطى ملفات الكود المرفوع الكبيرة.
- الهياكل **مو إصلاح**: ترجع نفس CELL_OK اللي يرجعه المسار الحالي، وتشتغل بس إذا `SF_AUTOLINK=1`،
  واسمها في اللوق `[sf-autolink-STUB]`. فايدتها نشوف مين ينادي ووش يرسل، عشان نكتب السلوك الصحيح.

**الخطوات:**
1. `python nid_autolink.py --selftest` ← لازم يطلع `ALL PASS`.
2. شغّل الأمر اللي تحت (قراءة بس).
3. أرسل `summary.md` و `report.csv` (أرقام وأسماء بس، ما فيها كود اللعبة).

## English

### Inputs (pick one import source)
| flag | what | status |
|---|---|---|
| `--imports out/EBOOT.imports.json` | ps3recomp `gen_imports.py` (`lib`) or sfauto (`library`) JSON: `nid`, `stub` | **KNOWN** format (read on the box from the 2026-11-26 copy) |
| `--elf EBOOT.elf` | decrypted ELF, parsed read-only here; also counts `bl` call sites and whether r3 is tested after the call | layout **KNOWN** (two public sources); stub-target meaning **VERIFY** on the real EBOOT — if every `static_sites` is 0, the address interpretation is wrong |
| `--imports list.txt` | lines `<library> 0xNNNNNNNN` | own format |

Other flags: `--src DIR|FILE` (repeat: `ps3recomp/runtime`, `ps3recomp/libs`, `port`, `port/bld/ppu_hle_nids.cpp`),
`--log` (repeat, globs ok: stderr logs, `unresolved_nids.txt`, `*findings.json`), `--names FILE`, `--headers DIR`,
`--weight MODULE=N`, `--exclude REGEX`, `--out NEWDIR`.

### NID formula — KNOWN
`NID = u32_le(SHA1(name || 67 59 65 99 04 25 04 90 56 64 27 49 94 89 74 1A)[0:4])`.
Sources: psdevwiki "NID" page (`_sys_sprintf` → `0xA1F9EAFE`), ps3recomp `tools/nid_database.py`,
mercs2_exemap docs (citing RPCS3 `ppu_generate_id`). Self-test checks 6 published/verified values.

### What is detected in the source tree
- `ps3_hle_register(0x…u, "name", (void*)fn)` — generated table (KNOWN, gen_hle_nids.py)
- `ps3_hle_register_ctx(0x…u | ps3_compute_nid("x"), "label", fn)` — ctx handlers, port `.inc` (KNOWN)
- `{ "name", handler }` tables in files that register by `ps3_compute_nid` (sysNet style) — ASSUMED pattern
- `ps3_hle_register_fast` is ignored (it falls back to the normal handler).
- Liveness one level up: a register function never called → `dead-reg`; only called under
  `if (getenv(...))` / `#if` → `conditional` (e.g. the 7 sys_net calls under `PS3_NET_ONLINE`).
- Winner when several registrations exist: ctx before table (KNOWN: `ps3_hle_call` searches ctx first),
  port before library (ASSUMED from init order).

### Status meanings
`linked` real code · `partial` real code but labelled TODO/stub · `stub` body only logs / zero-fills /
returns a constant · `uncertain` registered but body not found · `conditional` · `dead-reg` · `missing`.
Stub detection is a heuristic — every P1/P2 must be checked by eye.

### Ranking (ASSUMED weights, documented in the script)
score = module weight×10 + call evidence (log counts) + (ELF only) call sites + return-value checked
+ status bonus. cellAtrac is always weight 5 and carries the note about the mixer voice leak /
6-channel AT3P `0x80610315`: `linked` proves registration, not correct behaviour.

### Outputs (only in `--out`)
`summary.md`, `report.csv`, `report.json`, `unnamed_nids.txt`, `sf_autolink_stubs.inc`.

### Using the skeletons (only after Saud approves a build change)
`#include "sf_autolink_stubs.inc"` in `port/stubs.cpp`, call `sf_register_autolink_stubs()` last in
`ps3_load_prx_modules()`, run with `SF_AUTOLINK=1`. Every call logs
`[sf-autolink] STUB name nid=… call#N tid lr r3..r10` (first 8 calls, then powers of two). Feed that log
back with `--log` to get exact counts. Note: while enabled, `PS3_HLE_UNRESOLVED=fail` no longer applies to
these NIDs. One change per build; it is a diagnostic, not a fix.

### Not automatic
Real behaviour (write it from the logged registers, never from GPL source), prototypes that no readable
header declares, and deciding whether a `stub` is harmless.
