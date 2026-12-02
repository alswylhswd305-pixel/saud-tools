#!/usr/bin/env python3
"""
لغة الضاد — برمجة عربية طبيعية وبسيطة.
الملف .ضاد يتحول محلياً قبل التشغيل؛ الحساب والأوامر العادية لا تحتاج الإنترنت أو الذكاء الاصطناعي.

الأوامر:
  python dad.py شغل   برنامج.ضاد      ← يحوله لـ Python ويشغله
  python dad.py حول   برنامج.ضاد      ← يحفظ نسخة برنامج.py
  python dad.py اعرض  برنامج.ضاد      ← يطبع نسخة Python
  python dad.py اقرأ  برنامج.py       ← يعرض كود Python بالعربي (للقراءة)
  python dad.py قاموس                 ← يطبع القاموس كامل
(وتشتغل بالإنجليزي بعد: run / py / read / dict)
"""
import io
import re
import sys
import tokenize
from pathlib import Path

# ----------------------------------------------------------------------------- قاموس لغة الضاد
# الكلمات المحجوزة (Python keywords)
KEYWORDS = {
    "لكل": "for", "في": "in", "طالما": "while", "إذا": "if", "وإلا_إذا": "elif", "وإلا": "else",
    "دالة": "def", "أرجع": "return", "صنف": "class", "استورد": "import", "من": "from", "باسم": "as",
    "حاول": "try", "عند_خطأ": "except", "أخيرا": "finally", "ارفع": "raise", "مع": "with",
    "تجاوز": "pass", "اكسر": "break", "كمل": "continue", "و": "and", "أو": "or", "ليس": "not",
    "هو": "is", "صح": "True", "خطأ": "False", "لاشيء": "None", "دالة_سريعة": "lambda",
    "أعط": "yield", "عام": "global", "غير_محلي": "nonlocal", "تأكد": "assert", "احذف": "del",
    "غير_متزامن": "async", "انتظر": "await", "طابق": "match", "حالة": "case",
}
# الدوال الجاهزة (built-ins) وأسماء شائعة
BUILTINS = {
    "اطبع": "print", "أدخل": "input", "طول": "len", "مدى": "range", "افتح": "open",
    "صحيح": "int", "عشري": "float", "نص": "str", "منطقي": "bool", "قائمة": "list", "قاموس": "dict",
    "مجموعة": "set", "صف": "tuple", "نوع": "type", "من_نوع": "isinstance", "مرتب": "sorted",
    "معكوس": "reversed", "رقم": "enumerate", "اربط": "zip", "مجموع": "sum", "أصغر": "min",
    "أكبر": "max", "مطلق": "abs", "قرب": "round", "طبق": "map", "رشح": "filter", "أي": "any",
    "الكل": "all", "استثناء": "Exception", "نفسه": "self", "ترميز": "encoding",
    "حرف_من_رقم": "chr", "رقم_الحرف": "ord", "قوة": "pow", "قسمة_وباقي": "divmod", "التالي": "next",
    "كرر": "iter", "مساعدة": "help", "يملك": "hasattr", "هات_خاصية": "getattr", "حط_خاصية": "setattr",
    "الأب": "super", "كائن": "object", "نسق_قيمة": "format", "قابل_للاستدعاء": "callable", "خصائص": "dir",
    "خروج": "exit", "بايتات": "bytes",
    "خطأ_قيمة": "ValueError", "خطأ_نوع": "TypeError", "خطأ_مفتاح": "KeyError", "خطأ_فهرس": "IndexError",
    "ملف_غير_موجود": "FileNotFoundError", "قسمة_على_صفر": "ZeroDivisionError", "إيقاف_يدوي": "KeyboardInterrupt",
    "خطأ_اسم": "NameError", "خطأ_خاصية": "AttributeError",
    # مكتبات شائعة
    "عشوائي": "random", "وقت": "time", "رياضيات": "math", "نظام": "os", "جيسون": "json",
    "تاريخ_ووقت": "datetime", "مسارات": "pathlib", "طلبات": "requests", "نظام_بايثون": "sys",
    # معاملات شائعة داخل الأقواس
    "نهاية": "end", "فاصل": "sep", "مفتاح": "key", "عكسي": "reverse", "وضع": "mode",
}
# الدوال اللي تجي بعد النقطة (methods) — تُترجم فقط بعد "."
METHODS = {
    "أضف": "append", "مدد": "extend", "أدرج": "insert", "أزل": "remove", "اسحب": "pop",
    "رتب": "sort", "عد": "count", "موقع": "index", "قسم": "split", "اجمع": "join",
    "استبدل": "replace", "قص": "strip", "صغر": "lower", "كبر": "upper", "ابحث": "find",
    "يبدأ_ب": "startswith", "ينتهي_ب": "endswith", "نسق": "format", "مفاتيح": "keys",
    "قيم": "values", "عناصر": "items", "هات": "get", "حدث": "update", "اقرأ": "read",
    "اقرأ_الأسطر": "readlines", "اكتب": "write", "أغلق": "close",
    "اعكس": "reverse", "انسخ": "copy", "امسح": "clear", "ضم": "add", "قسم_أسطر": "splitlines",
    "رقمي": "isdigit", "حروفي": "isalpha", "عنون": "title", "وسط": "center", "أصفار_يسار": "zfill",
    "عدد_عشوائي": "randint", "اختر": "choice", "اخلط": "shuffle", "نم": "sleep", "الآن": "now",
    "جذر": "sqrt", "أرضية": "floor", "سقف": "ceil", "حمل": "load", "حمل_نص": "loads", "افرغ": "dump",
    "افرغ_نص": "dumps", "موجود": "exists", "مسار_كامل": "join", "قائمة_الملفات": "listdir",
    "اصنع_مجلد": "makedirs", "اقرأ_نص": "read_text", "اكتب_نص": "write_text", "مسار": "path",
    "هات_صفحة": "get", "جيسون_الرد": "json", "رمز_الحالة": "status_code",
}
# مقارنات بالكلام (تصير رموز)
OPERATORS = {
    "أكبر_من": ">", "أصغر_من": "<", "يساوي": "==", "لا_يساوي": "!=",
    "أكبر_أو_يساوي": ">=", "أصغر_أو_يساوي": "<=",
}
AR_TO_PY = {**KEYWORDS, **BUILTINS}
PY_TO_AR = {v: k for k, v in AR_TO_PY.items()}
METHOD_PY_TO_AR = {}
for _ar, _py in METHODS.items():
    METHOD_PY_TO_AR.setdefault(_py, _ar)   # أول كلمة عربية هي المعتمدة للقراءة

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
ARABIC_PUNCT = {"،": ",", "؛": ";"}



BLOCK_STARTS = ("إذا", "وإلا_إذا", "طالما", "لكل", "وإلا", "حاول", "عند_خطأ", "أخيرا", "مع", "دالة", "صنف")


def _split_top(line: str, word: str):
    """يقسم السطر على كلمة (مثل ثم) بشرط تكون خارج النصوص وكلمة كاملة."""
    parts, cur, i, quote = [], [], 0, None
    n = len(line)
    while i < n:
        ch = line[i]
        if quote:
            cur.append(ch)
            if ch == "\\" and i + 1 < n: cur.append(line[i + 1]); i += 2; continue
            if ch == quote: quote = None
            i += 1; continue
        if ch in "\"'": quote = ch; cur.append(ch); i += 1; continue
        if ch == "#": cur.append(line[i:]); break
        if line.startswith(word, i):
            before = line[i - 1] if i else " "
            after = line[i + len(word)] if i + len(word) < n else " "
            if not (before.isalnum() or before == "_") and not (after.isalnum() or after == "_"):
                parts.append("".join(cur)); cur = []; i += len(word); continue
        cur.append(ch); i += 1
    parts.append("".join(cur))
    return parts


def _phrase(seg: str) -> str:
    """جملة وحدة: قل / أضف ... إلى ..."""
    s = seg.strip()

    # «اسأل» اختصار طبيعي وثابت لـ input بدون ذكاء اصطناعي.
    # ما ندخل Regex الخاص فيه إلا إذا الكلمة موجودة؛ يحافظ على سرعة بقية الأسطر.
    if "اسأل" in s:
        #   اسأل «كم عمرك؟» في العمر   -> العمر = أدخل("كم عمرك؟")
        #   الاسم = اسأل «اسمك؟»       -> الاسم = أدخل("اسمك؟")
        #   اسأل «اضغط Enter»          -> أدخل("اضغط Enter")
        m = re.match(r"^([\w\u0600-\u06FF_]+)\s*=\s*اسأل\s+(.+)$", s)
        if m:
            name, prompt = m.group(1), m.group(2).strip()
            if not (prompt[:1] in "\"'«"):
                prompt = '"' + prompt.replace('"', "'") + '"'
            return f"{name} = _dad_ask({prompt})"
        m = re.match(r"^اسأل\s+(.+?)\s+في\s+([\w\u0600-\u06FF_]+)$", s)
        if m:
            prompt, name = m.group(1).strip(), m.group(2)
            if not (prompt[:1] in "\"'«"):
                prompt = '"' + prompt.replace('"', "'") + '"'
            return f"{name} = _dad_ask({prompt})"
        m = re.match(r"^اسأل\s+(.+)$", s)
        if m:
            prompt = m.group(1).strip()
            if not (prompt[:1] in "\"'«"):
                prompt = '"' + prompt.replace('"', "'") + '"'
            return f"_dad_ask({prompt})"

    m = re.match(r"^(?:قل|قول)\s+(?!\()(.+)$", s)
    if m:
        what = m.group(1).strip()
        plain = not (what[:1] in "\"'«" or re.search(r"[()\[\]{}=+\-*/<>,،.]", what))
        if plain and (" " in what or what not in _CURRENT_NAMES):
            what = '"' + what.replace('"', "'") + '"'      # قول هلا والله  ←  اطبع("هلا والله")
        return f"اطبع({what})"
    m = re.match(r"^(?:قل|قول)\s*(\(.*\))$", s)
    if m: return "اطبع" + m.group(1)
    m = re.match(r"^(?:ارسم لي|ارسملي|ارسم|رسم)\s+(?!\()(.+)$", s)
    if m:
        what = m.group(1).strip()
        if not (what[:1] in "\"'«" or re.search(r"[()\[\]{}=+]", what)):
            what = '"' + what.replace('"', "'") + '"'          # رسم شمس فوق بحر  ←  ارسم("شمس فوق بحر")
        return f"ارسم({what})"
    m = re.match(r"^أضف\s+(.+?)\s+إلى\s+([\w\u0600-\u06FF_.]+)$", s)
    if m: return f"{m.group(2)}.أضف({m.group(1)})"
    return s


_CURRENT_NAMES = set()


def humanize(src: str) -> str:
    """قواعد الكلام: كرر N مرات / ثم / قل / أضف ... إلى."""
    _CURRENT_NAMES.clear(); _CURRENT_NAMES.update(_user_names(src))
    out = []
    for line in src.split("\n"):
        ind = line[: len(line) - len(line.lstrip())]
        body = line.strip()
        m = re.match(r"^كرر\s+(.+?)\s+(?:مرات|مرة)\s*:\s*$", body)
        if m:
            out.append(f"{ind}لكل _ في مدى({m.group(1)}):"); continue
        if not body or body.startswith("#"):
            out.append(line); continue
        parts = _split_top(body, "ثم")
        first = parts[0].strip()
        if len(parts) > 1 and first.startswith(BLOCK_STARTS) and not first.rstrip().endswith(":"):
            head, rest = first + ":", parts[1:]            # إذا الشرط ثم ...  =  إذا الشرط: ...
            out.append(ind + head + " " + "; ".join(_phrase(p) for p in rest))
        else:
            out.append(ind + "; ".join(_phrase(p) for p in parts))
    return "\n".join(out)



# ----------------------------------------------------------------------------- التصحيح التلقائي
# يقارن الكلمات بشكلها بدون نقاط (ع/غ، ب/ت/ث/ن/ي، ج/ح/خ، ف/ق، ة/ه، أ/إ/آ/ا…) ثم بفرق حرف واحد.
_SKELETON = str.maketrans({
    "ب": "ٮ", "ت": "ٮ", "ث": "ٮ", "ن": "ٮ", "ي": "ٮ", "ى": "ى", "ئ": "ٮ",
    "ج": "ح", "خ": "ح", "ذ": "د", "ز": "ر", "ش": "س", "ض": "ص", "ظ": "ط", "غ": "ع",
    "ق": "ڡ", "ف": "ڡ", "ة": "ه", "أ": "ا", "إ": "ا", "آ": "ا", "ؤ": "و", "ـ": "",
})
HUMAN_WORDS = ["قل", "قول", "اسأل", "كرر", "مرات", "ثم", "أضف", "إلى", "ارسم", "رسم"]


def _skel(w: str) -> str:
    return w.translate(_SKELETON)


def _dist1(a: str, b: str) -> bool:
    if a == b: return True
    if abs(len(a) - len(b)) > 1: return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    if len(a) > len(b): a, b = b, a
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


_KNOWN = None


def _known_words():
    global _KNOWN
    if _KNOWN is None:
        words = list(KEYWORDS) + list(BUILTINS) + list(OPERATORS) + HUMAN_WORDS
        _KNOWN = {}
        for w in words:
            _KNOWN.setdefault(_skel(w), w)
        _KNOWN = (_KNOWN, words)
    return _KNOWN


def _user_names(src: str) -> set:
    names = set()
    for pat in (r"(?m)^\s*([^\W\d]\w*)\s*=(?!=)", r"اسأل\s+.+?\s+في\s+([\w\u0600-\u06FF_]+)(?:\s|$)",
                r"لكل\s+(.+?)\s+في\b", r"دالة\s+\w+\s*\(([^)]*)\)",
                r"دالة\s+(\w+)", r"صنف\s+(\w+)", r"باسم\s+(\w+)", r"استورد\s+(\w+)"):
        for m in re.finditer(pat, src):
            names.update(re.findall(r"[^\W\d]\w*", m.group(1)))
    return names


def autocorrect(src: str):
    """يرجع (النص المصحح، قائمة التصحيحات). ما يلمس النصوص ولا التعليقات ولا أسماءك."""
    by_skel, words = _known_words()
    exact = set(words) | set(METHODS)
    mine = _user_names(src)
    fixes, out, i, n, quote = [], [], 0, len(src), None
    line = 1
    free_text = False          # بعد قل/قول/رسم بدون قوس: الباقي كلامك، ما يتصحح لين «ثم» أو آخر السطر
    while i < n:
        ch = src[i]
        if ch == "\n": line += 1; free_text = False
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n: out.append(src[i + 1]); i += 2; continue
            if src.startswith(quote, i): quote = None
            i += 1; continue
        if ch == "#":
            j = src.find("\n", i); j = n if j == -1 else j
            out.append(src[i:j]); i = j; continue
        if ch in "\"'«":
            quote = "»" if ch == "«" else ch; out.append(ch); i += 1; continue
        m = re.match(r"[^\W\d_][\w]*", src[i:]) if ch.isalpha() else None
        if m and "\u0600" <= ch <= "\u06FF" and free_text and m.group(0) != "ثم":
            out.append(m.group(0)); i += len(m.group(0)); continue
        if m and "\u0600" <= ch <= "\u06FF":
            w = m.group(0); fix = None
            if w == "ثم": free_text = False
            after_dot = i > 0 and src[i - 1] == "."
            attached = w[:1] in ("و", "ف") and (w[1:] in exact or _skel(w[1:]) in by_skel)   # وليس / فاطبع = حرف ملصوق
            if attached and w[1:] not in exact:
                fixed_rest = by_skel.get(_skel(w[1:]))
                if fixed_rest: fixes.append((line, w, w[0] + fixed_rest)); out.append(w[0] + fixed_rest); i += len(w); continue
            if not attached and w not in exact and w not in mine and not after_dot and len(w) >= 2:
                sk = _skel(w)
                if sk in by_skel:
                    fix = by_skel[sk]
                elif len(w) >= 4:
                    cands = [k for k in words if len(k) >= 3 and _dist1(sk, _skel(k))]
                    if len(cands) == 1: fix = cands[0]
            final = fix if (fix and fix != w) else w
            if final != w:
                fixes.append((line, w, final))
            out.append(final)
            i += len(w)
            if final in ("قل", "قول", "اسأل", "رسم", "ارسم"):
                rest = src[i:src.find("\n", i) if src.find("\n", i) != -1 else n].lstrip()
                if rest and rest[0] != "(":
                    free_text = True
            continue
        out.append(ch); i += 1
    return "".join(out), fixes


# ----------------------------------------------------------------------------- تجهيز النص
def normalize_outside_strings(src: str) -> str:
    """الفاصلة العربية والأرقام العربية تتحول، بس خارج النصوص والتعليقات."""
    out, i, n = [], 0, len(src)
    quote = None
    while i < n:
        ch = src[i]
        if quote:                                   # داخل نص
            if ch == "\\":
                out.append(src[i:i + 2]); i += 2; continue
            if src.startswith(quote, i):
                out.append(quote); i += len(quote); quote = None; continue
            out.append(ch); i += 1; continue
        if ch == "#":                               # تعليق لين آخر السطر
            j = src.find("\n", i); j = n if j == -1 else j
            out.append(src[i:j]); i = j; continue
        if ch == "«":                               # «نص عربي» = "نص عربي"
            j = src.find("»", i + 1)
            if j != -1 and "\n" not in src[i:j]:
                out.append('"' + src[i + 1:j].replace('"', '\\"') + '"'); i = j + 1; continue
        if ch in "\"'":
            quote = ch * 3 if src.startswith(ch * 3, i) else ch
            out.append(quote); i += len(quote); continue
        out.append(ARABIC_PUNCT.get(ch, ch.translate(ARABIC_DIGITS))); i += 1
    return "".join(out)


def _translate(src: str, names: dict, methods: dict) -> str:
    lines = src.splitlines(keepends=True)
    edits = []                                      # (row, col_start, col_end, new)
    prev = None
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.NAME:
            after_dot = prev is not None and prev.type == tokenize.OP and prev.string == "."
            new = methods.get(tok.string) if after_dot else names.get(tok.string)
            if not new and not after_dot and names is AR_TO_PY:
                t = tok.string
                if t in OPERATORS:
                    new = OPERATORS[t]
                elif t[:1] in ("و", "ف") and t not in AR_TO_PY and (t[1:] in KEYWORDS or (t[0] == "ف" and t[1:] == "اطبع")):
                    new = ("and " if t[0] == "و" else "") + AR_TO_PY[t[1:]]      # وإذا / وليس / فاطبع — مو «وصف»
            if new:
                edits.append((tok.start[0], tok.start[1], tok.end[1], new))
        if tok.type not in (tokenize.NL, tokenize.COMMENT):
            prev = tok
    for row, a, b, new in sorted(edits, key=lambda e: (e[0], -e[1])):
        line = lines[row - 1]
        lines[row - 1] = line[:a] + new + line[b:]
    return "".join(lines)


LAST_FIXES = []


def to_python(dad_src: str) -> str:
    import vnext
    dad_src, _ = vnext.expand(dad_src)                    # أمر(كلام طبيعي) ← Python، قبل أي تصحيح
    fixed, fixes = autocorrect(normalize_outside_strings(dad_src))
    LAST_FIXES[:] = fixes
    return _translate(humanize(fixed), AR_TO_PY, METHODS)


def to_arabic(py_src: str) -> str:
    return _translate(py_src, PY_TO_AR, METHOD_PY_TO_AR)



# ----------------------------------------------------------------------------- ارسم محلياً
def draw_svg(description: str, previous_svg: str = "", base: str = "", model: str = "") -> str:
    """الرسم العادي محلي وحتمي؛ لا يرسل برنامج المستخدم إلى موديل."""
    import vnext
    if previous_svg:
        raise vnext.DadError("لتغيير الرسمة، عدّل وصف «ارسم» وشغّل البرنامج مرة ثانية.")
    scene = vnext.parse_draw(str(description))
    if scene.get("op") != "DRAW":
        raise vnext.DadError("ما عرفت الشكل المطلوب. جرّب: ارسم بيت وشجرة.")
    return vnext.scene_svg(scene)


_DRAW_COUNT = [0]


def ارسم(وصف):
    """ارسم «وصف» محلياً واحفظ الرسمة جنب البرنامج."""
    import os
    folder = os.environ.get("DAD_OUT_DIR") or os.getcwd()
    _DRAW_COUNT[0] += 1
    path = os.path.join(folder, f"رسمة_{_DRAW_COUNT[0]}.svg")
    svg = draw_svg(str(وصف))
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"@@DAD_IMAGE@@{path}", flush=True)
    return path


# ----------------------------------------------------------------------------- أوامر السطر
# مصدر واحد لرسائل CLI والتشغيل والتحويل، بدون traceback أو نص استثناء خام.
ERRORS_AR = {
    "IndentationError": "المسافات في بداية السطر غير متناسقة.",
    "SyntaxError": "الجملة غير مكتملة. راجع الأقواس وعلامات التنصيص.",
    "TokenError": "الجملة غير مكتملة. راجع الأقواس وعلامات التنصيص.",
    "NameError": "هذا الاسم غير معروف. عرّفه أو اسأل عنه أولاً.",
    "TypeError": "القيم المستخدمة لا تناسب هذه العملية.",
    "ValueError": "القيمة لا تناسب هذه العملية.",
    "FileNotFoundError": "الملف غير موجود. تأكد من اسمه ومكانه.",
    "IsADirectoryError": "هذا مجلد. اختر ملفاً.",
    "NotADirectoryError": "مسار الملف غير صحيح.",
    "PermissionError": "تعذر الوصول إلى الملف. تأكد من مكانه وصلاحياته.",
    "KeyError": "العنصر المطلوب غير موجود في القاموس.",
    "IndexError": "رقم العنصر خارج القائمة.",
    "ZeroDivisionError": "لا يمكن القسمة على صفر.",
    "UnicodeError": "تعذر قراءة النص. احفظ الملف بترميز UTF-8.",
    "ModuleNotFoundError": "المكتبة المطلوبة غير مثبتة.",
    "ImportError": "تعذر فتح المكتبة المطلوبة.",
    "EOFError": "السؤال يحتاج جواباً قبل إكمال البرنامج.",
    "KeyboardInterrupt": "توقف البرنامج بطلب منك.",
    "OverflowError": "القيمة أكبر من قدرة هذه العملية.",
    "RecursionError": "تكررت الدالة أكثر من الحد المسموح.",
    "MemoryError": "الذاكرة المتاحة لا تكفي لهذه العملية.",
    "AssertionError": "لم يتحقق الشرط المطلوب.",
    "OSError": "تعذر إكمال العملية على هذا الجهاز.",
}


def error_line(error, path=None):
    """نستخدم إطار برنامج المستخدم، وليس سطر دالة داخل محرك الضاد."""
    line = getattr(error, "line", None) or getattr(error, "lineno", None)
    if isinstance(error, tokenize.TokenError) and len(error.args) > 1:
        where = error.args[1]
        if isinstance(where, tuple) and where:
            line = where[0]
    if line:
        return line
    tb = error.__traceback__
    while tb is not None:
        if path is not None and tb.tb_frame.f_code.co_filename == str(path):
            line = tb.tb_lineno
        tb = tb.tb_next
    return line


def report_error(error, path=None):
    import vnext
    line = error_line(error, path)
    if isinstance(error, vnext.DadError):
        if not error.line:
            error.line = line
        message = error.arabic()
    else:
        message = next((ERRORS_AR[cls.__name__] for cls in type(error).__mro__
                        if cls.__name__ in ERRORS_AR), "تعذر إكمال هذه الخطوة.")
        if line:
            message = f"السطر {line}: " + message
        if isinstance(error, NameError) and getattr(error, "name", None):
            message += f" الاسم: «{error.name}»."
    print("⚠ " + message, file=sys.stderr)
    return 1


def run(path: Path):
    import vnext
    try:
        code = to_python(path.read_text(encoding="utf-8-sig"))
        for ln, wrong, right in LAST_FIXES:
            print(f"✎ صححت «{wrong}» ← «{right}» (السطر {ln})", file=sys.stderr)
        import os
        os.environ.setdefault("DAD_OUT_DIR", str(path.resolve().parent))
        env = {"__name__": "__main__", "__file__": str(path), "ارسم": ارسم}
        env.update(vnext.RUNTIME)
        exec(compile(code, str(path), "exec"), env)
    except SystemExit as error:
        if error.code is None or isinstance(error.code, int):
            return error.code or 0
        # خروج("نص") قد يحمل خطأ Python خاماً؛ لا نسرّبه للمبتدئ.
        return report_error(error, path)
    except BaseException as error:
        return report_error(error, path)
    return 0


def print_dictionary():
    for title, table in (("الكلمات المحجوزة", KEYWORDS), ("الدوال الجاهزة", BUILTINS), ("بعد النقطة", METHODS)):
        print(f"\n== {title} ==")
        for ar, py in table.items():
            print(f"  {ar:<14} ←  {py}")



def selftest():
    """اختبارات سريعة لقلب الضاد. ترجع 0 إذا كلها سليمة."""
    import contextlib, io, tempfile, os
    tests = []

    def add(src, expected=None):
        tests.append((src, expected))

    # حسابات وكلام طبيعي
    add('احسب 5 زائد 3\nقول الناتج', '8')
    add('احسب(5 ضرب 4)\nقول(الناتج)', '20')
    add('احسب اثنين بخمسة\nقول الناتج', '10')
    add('احسب عندي 10 وصرفت 3\nقول الناتج', '7')
    add('احسب عندي 10 وزاد 3\nقول الناتج', '13')
    add('احسب جذر 16\nقول الناتج', '4')
    add('احسب نصف 50\nقول الناتج', '25')
    add('احسب ثلث 90\nقول الناتج', '30')
    add('احسب ربع 40\nقول الناتج', '10')
    add('احسب مليون زائد 2\nقول الناتج', '1000002')
    add('قول(5 أكبر من 3)', 'صح')
    add('قول(3 أصغر من 2)', 'خطأ')

    # متغيرات وصيغ قديمة وجديدة
    for n in range(1, 21):
        add(f'العدد = {n}\nاحسب العدد ضرب 2\nقول الناتج', str(n*2))
    for n in range(1, 11):
        add(f'العدد = {n}\nقول العدد', str(n))
    for n in range(1, 11):
        add(f'العدد = {n}\nإذا العدد أكبر_من 0:\n    قل "صح"', 'صح')
    # مصفوفة انحدار أوسع: نفس المعنى بصيغ مختلفة
    for n in range(1, 21):
        add(f'احسب {n} زائد 1\nقول الناتج', str(n + 1))
    for n in range(5, 25):
        add(f'احسب عندي {n} وصرفت 1\nقول الناتج', str(n - 1))
    for n in range(1, 21):
        add(f'احسب {n} ب2\nقول الناتج', str(n * 2))
    for n in range(10, 20):
        add(f'قول({n} أكبر من 5)', 'صح')

    # أقواس اختيارية / ثم
    add('احسب 2 زائد 3 ثم قول الناتج', '5')
    add('احسب(2 زائد 3) ثم قول(الناتج)', '5')
    add('قول هلا والله', 'هلا والله')
    add('قول(هلا والله)', 'هلا والله')
    add('كرر 3 مرات:\n    قل "هلا"', 'هلا\nهلا\nهلا')

    # انحدار 2.2: الكسور العشرية بالفاصلة الإنجليزية
    for n in range(1, 21):
        add(f'احسب {n},5 زائد 1\nقول الناتج', str(n + 1.5))

    # تحويل وحدات شائعة
    for n in range(1, 11):
        add(f'احسب {n} كيلو إلى جرام\nقول الناتج', str(n * 1000))
        add(f'احسب {n} ساعة إلى دقيقة\nقول الناتج', str(n * 60))
        add(f'احسب {n} متر إلى سنتيمتر\nقول الناتج', str(n * 100))
        add(f'احسب {n} لتر إلى مل\nقول الناتج', str(n * 1000))
        add(f'احسب {n * 1000} جرام إلى كيلو\nقول الناتج', str(n))

    # عمليات القوائم بالكلام الطبيعي
    for n in range(1, 21):
        a, b = n, n + 2
        add(f'السلة = [{a}، {b}]\nقول مجموع السلة', str(a + b))
        add(f'السلة = [{a}، {b}]\nقول أكبر السلة', str(b))
        add(f'السلة = [{a}، {b}]\nقول أصغر السلة', str(a))
        add(f'السلة = [{a}، {b}]\nقول متوسط السلة', str(n + 1))

    # «ثم» داخل الكلام ما تنقسم إذا اللي بعدها مو أمر
    for n in range(1, 21):
        add(f'قول اكل{n} ثم نام', f'اكل{n} ثم نام')

    # سياق «ثم»: احسب الفاضية تستخدم آخر قيمة رقمية فقط
    for n in range(1, 21):
        add(f'العدد = {n}\nاحسب ثم قول الناتج', str(n))

    # العد ثم استمرار السياق
    for n in range(1, 11):
        vals = '، '.join(str(x) for x in range(n))
        add(f'السلة = [{vals}]\nقول كم عدد السلة ثم احسب ثم قول الناتج', f'{n}\n{n}')

    passed = 0; failed = []
    for i, (src, expected) in enumerate(tests, 1):
        try:
            code = to_python(src)
            env = {'__name__': '__main__', 'ارسم': ارسم}
            import vnext; env.update(vnext.RUNTIME)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                exec(compile(code, '<اختبار الضاد>', 'exec'), env)
            got = buf.getvalue().strip()
            if expected is not None and got != expected:
                raise AssertionError(f'المتوقع={expected!r} الناتج={got!r}')
            passed += 1
        except Exception as e:
            failed.append((i, src, str(e)))
    print(f'{passed}/{len(tests)}')
    for i, src, err in failed[:8]:
        print(f'اختبار {i} فشل: {src!r} -> {err}', file=sys.stderr)
    return 0 if not failed else 1


def _main(argv):
    if len(argv) < 2:
        print(__doc__); return 0
    cmd = argv[1]
    if cmd in ("قاموس", "dict"):
        print_dictionary(); return 0
    if cmd in ("اختبر", "selftest"):
        return selftest()
    if len(argv) < 3:
        print("حدد اسم الملف."); return 1
    path = Path(argv[2])
    if cmd in ("شغل", "run"):
        return run(path)
    elif cmd in ("تحقق", "check", "lint"):
        code = to_python(path.read_text(encoding="utf-8-sig"))
        compile(code, str(path), "exec")
        print("OK")
    elif cmd in ("حول", "py"):
        out = path.with_suffix(".py")
        out.write_text(to_python(path.read_text(encoding="utf-8-sig")), encoding="utf-8")
        print(f"انحفظ: {out}")
    elif cmd in ("عدل_رسمة", "redraw"):
        instruction = " ".join(argv[3:])
        svg = draw_svg(instruction, previous_svg=path.read_text(encoding="utf-8-sig"))
        path.write_text(svg, encoding="utf-8")
        print(f"@@DAD_IMAGE@@{path}")
    elif cmd in ("اسئلة", "questions"):
        import ast, json
        code = to_python(path.read_text(encoding="utf-8-sig"))
        tree = ast.parse(code, filename=str(path))
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id in ("_dad_ask", "input")]
        calls.sort(key=lambda node: (node.lineno, node.col_offset))
        questions = [node.args[0].value if node.args and isinstance(node.args[0], ast.Constant)
                     and isinstance(node.args[0].value, str) else "سؤال" for node in calls]
        print(json.dumps(questions, ensure_ascii=False))
    elif cmd in ("اعرض", "show"):
        print(to_python(path.read_text(encoding="utf-8-sig")))
    elif cmd in ("اقرأ", "read"):
        print(to_arabic(path.read_text(encoding="utf-8-sig")))
    else:
        print(__doc__); return 1
    return 0


def main(argv):
    try:
        return _main(argv)
    except BaseException as error:
        return report_error(error, Path(argv[2]) if len(argv) > 2 else None)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv))
