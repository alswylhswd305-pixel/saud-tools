"""
الضاد vNext — أمر(كلام طبيعي).

كل سطر مثل  احسب(خمس بيضات وسعر البيضة دينارين)  يمر بـ:
تنظيف ← تقطيع ← تحديد الأمر ← محلل خاص بالأمر ← شجرة ثابتة (AST) ← كود Python سطر بسطر.
إذا الجملة لها أكثر من معنى يغيّر النتيجة: ما نخمّن، نرفع DadError فيه الخيارات.
بدون ذكاء اصطناعي في هذا المسار.
"""
import json
import os
import re
import sys
from semantic import (ExpressionParser, ParseError, QuestionParser, EXPENSE_WORDS,
                      RESULT_WORDS, PRONOUNS, REMAINDERS, CHANGE_VERBS)


class DadError(Exception):
    """خطأ مفهوم بالعربي؛ line يتعبى لاحقاً."""
    def __init__(self, message, options=None):
        super().__init__(message)
        self.options = options or []
        self.line = None

    def arabic(self):
        head = f"السطر {self.line}: " if self.line else ""
        msg = head + str(self)
        # فلسفة الضاد: اقتراح واحد واضح، مو قائمة تربك المبتدئ.
        if self.options:
            msg += "\n✎ اكتبها كذا: " + str(self.options[0])
        return msg


# ============================================================================ تنظيف وتوحيد
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789.")
_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ـ": ""})


def nk(w: str) -> str:
    """شكل موحد للمقارنة فقط (ما يغيّر كلام المستخدم)."""
    return "".join(c for c in w.translate(_NORM) if not "\u064b" <= c <= "\u065f")


def key(w: str) -> str:
    """مفتاح الاسم: بدون «ال» وبدون ضمير الملكية — عمري / عمرك / العمر ← عمر."""
    k = nk(w)
    if k.startswith("ال") and len(k) > 3:
        k = k[2:]
    for suf in ("كم", "نا", "ي", "ك"):          # بدون «ه» — تختلط مع التاء المربوطة (البيضة ≠ البيض)
        if k.endswith(suf) and len(k) - len(suf) >= 2:
            k = k[: -len(suf)]
            break
    return k


TOKEN_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|«[^»]*»|\d+(?:\.\d+)?|\*\*|//|>=|<=|==|!=|[+\-*/×÷%()=<>]|[^\W\d_][\w\u064b-\u065f]*|\S')


def tokens(text: str):
    text = text.translate(AR_DIGITS)
    text = text.replace("٬", "").replace("٪", "%")
    # 2,5 في الكلام الطبيعي = 2.5. داخل القوائم نترك الفاصلة كفاصل عناصر.
    if not any(ch in text for ch in "[]{}"):
        text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    return TOKEN_RE.findall(text.replace("،", " "))


# ============================================================================ ذاكرة قواعد تجريبية آمنة
# الذكاء المحلي ما يكتب كود داخل المترجم. يسمح له فقط بتعليم الضاد مرادفات
# أو كلمات حشو. الملف ينحفظ خارج الإضافة ويمكن تجاهله بالوضع المستقر.
_LEARNED_CACHE = None

def _learned_rules():
    global _LEARNED_CACHE
    data = {"aliases": {}, "ignore": []}
    if os.environ.get("DAD_LEARNING_MODE", "stable") != "experimental":
        return data
    if _LEARNED_CACHE is not None:
        return _LEARNED_CACHE
    path = os.environ.get("DAD_LEARNED_RULES", "").strip()
    if path and os.path.isfile(path):
        try:
            raw = json.loads(open(path, encoding="utf-8").read())
            aliases = raw.get("aliases") if isinstance(raw, dict) else {}
            ignore = raw.get("ignore") if isinstance(raw, dict) else []
            if isinstance(aliases, dict):
                data["aliases"] = {str(k): str(v) for k, v in aliases.items() if k and v}
            if isinstance(ignore, list):
                data["ignore"] = [str(x) for x in ignore if x]
        except Exception:
            pass
    _LEARNED_CACHE = data
    return data

def apply_learned(text: str) -> str:
    rules = _learned_rules()
    aliases = {nk(k): v for k, v in rules.get("aliases", {}).items()}
    ignore = {nk(x) for x in rules.get("ignore", [])}
    if not aliases and not ignore:
        return text
    out = []
    for t in tokens(text):
        k = nk(t)
        if k in ignore:
            continue
        out.append(aliases.get(k, t))
    return " ".join(out)


# ============================================================================ الأرقام بالحروف
def _table(pairs):
    return {nk(k): v for k, v in pairs}


UNITS = _table([("صفر", 0), ("واحد", 1), ("واحده", 1), ("وحده", 1), ("أحد", 1), ("إحدى", 1), ("اثنا", 2), ("اثني", 2), ("اثنتا", 2), ("اثنتي", 2), ("اثنين", 2), ("اثنان", 2), ("ثنين", 2), ("اثنتين", 2),
                ("ثنتين", 2), ("ثلاث", 3), ("ثلاثه", 3), ("ثلاثة", 3), ("اربع", 4), ("اربعه", 4), ("خمس", 5), ("خمسه", 5),
                ("ست", 6), ("سته", 6), ("سبع", 7), ("سبعه", 7), ("ثمان", 8), ("ثماني", 8), ("ثمانيه", 8), ("ثمن", 8),
                ("تسع", 9), ("تسعه", 9), ("عشر", 10), ("عشره", 10)])
TEENS = _table([("حدعش", 11), ("احدعش", 11), ("احدى عشر", 11), ("ثنعش", 12), ("اثنعش", 12), ("اطنعش", 12),
                ("ثلطعش", 13), ("ثلاثطعش", 13), ("اربعطعش", 14), ("خمسطعش", 15), ("سطعش", 16), ("سبعطعش", 17),
                ("ثمنطعش", 18), ("تسعطعش", 19)])
TENS = _table([("عشرين", 20), ("عشرون", 20), ("ثلاثين", 30), ("ثلاثون", 30), ("اربعين", 40), ("اربعون", 40),
               ("خمسين", 50), ("خمسون", 50), ("ستين", 60), ("ستون", 60), ("سبعين", 70), ("سبعون", 70),
               ("ثمانين", 80), ("ثمانون", 80), ("تسعين", 90), ("تسعون", 90)])
HUNDREDS = _table([("ميه", 100), ("مية", 100), ("مئه", 100), ("مئة", 100), ("مائه", 100), ("مائة", 100), ("ميتين", 200),
                   ("مئتين", 200), ("مئتان", 200), ("ثلاثميه", 300), ("اربعميه", 400), ("خمسميه", 500),
                   ("ستميه", 600), ("سبعميه", 700), ("ثمنميه", 800), ("تسعميه", 900)])
THOUSANDS = _table([("الف", 1000), ("الفين", 2000), ("الفان", 2000), ("الاف", 1000), ("الوف", 1000)])
MILLIONS = _table([("مليون", 1000000), ("مليونين", 2000000), ("مليونان", 2000000), ("ملايين", 1000000)])
FRACTIONS = _table([("نص", 0.5), ("نصف", 0.5), ("ربع", 0.25), ("ثلث", 1 / 3)])
UNIT_WORDS = {nk(w) for w in ("دينار", "درهم", "ريال", "فلس", "متر", "كيلو", "لتر", "ساعه", "دقيقه", "يوم",
                              "حبه", "قطعه", "سنه", "شهر", "اسبوع", "كرتون", "علبه")}


def _word_value(w):
    k = nk(w)
    for t in (UNITS, TEENS, TENS, FRACTIONS):
        if k in t:
            return ("n", t[k])
    if k in HUNDREDS:
        return ("h", HUNDREDS[k])
    if k in THOUSANDS:
        return ("k", THOUSANDS[k])
    if k in MILLIONS:
        return ("m", MILLIONS[k])
    # مثنى الوحدات: دينارين / ساعتين / يومين = 2
    for suf in ("ين", "ان"):
        if k.endswith(suf):
            stem = k[: -len(suf)]
            if stem in UNIT_WORDS or (stem.endswith("ت") and stem[:-1] + "ه" in UNIT_WORDS):
                return ("n", 2)
    return None


def read_number(tk, i):
    """يقرأ رقم (أرقام أو حروف) من tk[i]؛ يرجع (القيمة، الموقع الجديد) أو None."""
    t = tk[i]
    if re.fullmatch(r"\d+(?:\.\d+)?", t):
        v = float(t) if "." in t else int(t)
        return v, i + 1
    total, current, j, seen = 0, 0, i, False
    previous, joined = None, False
    while j < len(tk):
        w = tk[j]
        if seen and w == "و" and j + 1 < len(tk) and _word_value(tk[j + 1]):
            joined = True
            j += 1; continue
        if seen and w.startswith("و") and _word_value(w[1:]):
            joined = True
            w = w[1:]
        wv = _word_value(w)
        if not wv:
            break
        kind, v = wv
        if previous and previous[0] == kind == "n" and not joined:
            # A teen is one lexical number: ثلاثة عشر. Other adjacent
            # unit/tens words need an explicit conjunction or operation.
            teen = v == 10 and 0 < previous[1] < 10 and float(previous[1]).is_integer()
            if not teen:
                raise DadError("الأعداد المتتابعة غير واضحة؛ اكتب عملية بينها.")
        if kind == "n":
            current += v
        elif kind == "h":
            current = (current or 1) * v if v == 100 else current + v
        elif kind == "k":
            total += (current or 1) * v if v == 1000 else v
            current = 0
        elif kind == "m":
            total += (current or 1) * v if v == 1000000 else v
            current = 0
        previous, joined = wv, False
        seen = True; j += 1
    if not seen:
        return None
    val = total + current
    return (int(val) if float(val).is_integer() else val), j


# ============================================================================ المتغيرات
class Names:
    def __init__(self):
        self.by_key = {}
        self.last = None   # آخر قيمة/جواب؛ تستخدمها الجملة التالية بعد «ثم»
        self.last_kind = None  # numeric / text / list / unknown
        self.topic = None
        self.kinds = {}
        self.ambiguous_last = False
        self.ambiguous_topic = False

    def add(self, name, set_last=False, kind=None):
        self.by_key[key(name)] = name
        self.by_key[nk(name)] = name
        if kind:
            self.kinds[name] = kind
        if set_last:
            self.last = name
            self.last_kind = kind or self.kinds.get(name, "unknown")
            self.ambiguous_last = False
            if name != "الناتج":
                self.topic = name
                self.ambiguous_topic = False

    def alias(self, alias, name):
        self.by_key[nk(alias)] = name
        self.by_key[key(alias)] = name

    def set_last(self, name, kind=None):
        self.last = name
        self.ambiguous_last = False
        if kind:
            self.last_kind = kind
            self.kinds[name] = kind
        if name != "الناتج":
            self.topic = name
            self.ambiguous_topic = False

    def context(self):
        return self.last, self.last_kind, self.topic, self.ambiguous_last, self.ambiguous_topic

    def merge_context(self, before):
        """A branch may not run. Keep aliases, but never guess its referent."""
        last, kind, topic, ambiguous_last, ambiguous_topic = before
        self.ambiguous_last = self.ambiguous_last or ambiguous_last or last != self.last
        self.ambiguous_topic = self.ambiguous_topic or ambiguous_topic or topic != self.topic

    def require_context(self, topic=False):
        if self.ambiguous_topic if topic else self.ambiguous_last:
            raise DadError("مرجع الضمير بعد الشرط غير واضح؛ اذكر الموضوع المقصود.")

    def find(self, w):
        k = nk(w)
        if k in EXPENSE_WORDS:
            return self.by_key.get(nk("المصروف")) or self.by_key.get(k)
        if k in RESULT_WORDS:
            return self.by_key.get(nk("الناتج"))
        # إحالة طبيعية على آخر جواب/قيمة: «احسب هذا ضرب 2»
        if self.last and (k in PRONOUNS or k in REMAINDERS):
            self.require_context()
            return self.last
        return self.by_key.get(k) or self.by_key.get(key(w))


# ============================================================================ تعبير حسابي
OP_WORDS = {nk(w): s for w, s in [("زائد", "+"), ("زايد", "+"), ("وزائد", "+"), ("ناقص", "-"), ("الا", "-"),
            ("ضرب", "*"), ("ضربه", "*"), ("مضروب", "*"), ("مضروبه", "*"), ("قسمه", "/"), ("مقسوم", "/"),
            ("اس", "**"), ("تربيع", "**2")]}
SYM_OPS = {"+": "+", "-": "-", "*": "*", "**": "**", "//": "//", "×": "*", "/": "/", "÷": "/", "(": "(", ")": ")", "%": "%"}
FILLER = {nk(w) for w in ("احسب", "احسبلي", "كم", "يساوي", "يطلع", "الناتج", "ناتج", "النتيجة", "النتيجه", "لي",
                          "على", "في", "=", "؟", "?", "!", ".", "بالله", "لو", "سمحت")}


def items_of(text, names: Names):
    """يحول الكلام لقائمة عناصر: ('num',v) ('var',name) ('op',s) ('word',w)."""
    tk = tokens(text)
    out, i = [], 0
    while i < len(tk):
        t = tk[i]
        # Fractions before a value are unary operators, not an ignored tail.
        prefix = {"جذر": "root", "نص": 2, "نصف": 2, "ثلث": 3, "ربع": 4}.get(nk(t))
        if prefix is not None and i + 1 < len(tk) and (read_number(tk, i + 1) or names.find(tk[i + 1]) or tk[i + 1] == "("):
            out.append(("prefix", prefix)); i += 1; continue
        if len(t) > 1 and t[0] in "بو" and not read_number(tk, i) and read_number([t[1:]] + tk[i + 1:], 0):
            out.append(("word", t[0]))                          # بخمسة ← ب + خمسة ، وخمسة ← و + خمسة
            tk = tk[:i] + [t[1:]] + tk[i + 1:]
            continue
        r = read_number(tk, i)
        if r:
            out.append(("num", r[0])); i = r[1]; continue
        if t in SYM_OPS:
            out.append(("op", SYM_OPS[t])); i += 1; continue
        k = nk(t)
        unit = _unit_info(tk[i:])
        if out and out[-1][0] == "num" and (unit or k in UNIT_WORDS or k in {"دنانير", "دراهم", "ريالات", "امتار", "كيلوات", "ساعات", "ايام", "حبات", "قطع"}):
            if unit:
                out[-1] = ("num", Quantity(out[-1][1], *unit[:3]))
            else:
                out[-1] = ("num", Quantity(out[-1][1], k, 1, t))
            i += unit[3] if unit else 1; continue
        if k in OP_WORDS:
            out.append(("op", OP_WORDS[k])); i += 1; continue
        if k in ("في", "على") and out and out[-1][0] in ("num", "var") and i + 1 < len(tk) and (read_number(tk, i + 1) or names.find(tk[i + 1])):
            out.append(("op", "*" if k == "في" else "/")); i += 1; continue
        if t.startswith("و") and len(t) > 1 and (nk(t[1:]) in OP_WORDS):
            out.append(("op", OP_WORDS[nk(t[1:])])); i += 1; continue
        v = names.find(t)
        if v:
            out.append(("var", v)); i += 1; continue
        if t[:1] in "\"'«":
            out.append(("text", t[1:-1])); i += 1; continue
        out.append(("word", t)); i += 1
    return out


def _fmt(v):
    if isinstance(v, Quantity):
        return repr(v)
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def math_expr(items):
    """يرجع (تعبير Python، وصف عربي) إذا كانت العناصر حساب صافي، وإلا None."""
    core = [x for x in items if not (x[0] == "word" and nk(x[1]) in FILLER)]
    if not core or any(x[0] in ("word", "text") for x in core):
        return None
    try:
        tree = ExpressionParser(core).parse()
        expr = tree.emit()
    except (ParseError, RecursionError):
        return None
    return expr, " ".join(str(x[1]) for x in core)


# ============================================================================ تحويل وحدات وتجميع القوائم
_UNIT_ALIASES = {}
def _add_units(dim, factor, *names_):
    for n in names_:
        _UNIT_ALIASES[nk(n)] = (dim, float(factor), n)

_add_units("mass", 1, "جرام", "غرام", "جرامات", "غرامات")
_add_units("mass", 1000, "كيلو", "كيلوجرام", "كيلوغرام", "كيلو جرام", "كيلو غرام")
_add_units("time", 1, "دقيقة", "دقيقه", "دقائق")
_add_units("time", 60, "ساعة", "ساعه", "ساعات")
_add_units("time", 1/60, "ثانية", "ثانيه", "ثواني")
_add_units("time", 1440, "يوم", "ايام", "أيام")
_add_units("length", 1, "سنتيمتر", "سم")
_add_units("length", 100, "متر", "امتار", "أمتار")
_add_units("length", 100000, "كيلومتر", "كم")
_add_units("length", 0.1, "مليمتر", "ملم")
_add_units("volume", 1, "مل", "مليلتر", "ملي")
_add_units("volume", 1000, "لتر", "لترات")
_add_units("kwd", 1, "دك", "د.ك", "دينار", "دنانير", "دينار كويتي", "دينار كويتى", "د ك", "kwd", "KWD")
_add_units("aed", 1, "درهم", "دراهم", "درهم اماراتي", "AED")
_add_units("sar", 1, "ريال", "ريالات", "ريال سعودي", "SAR")
_add_units("kwd", .001, "فلس", "فلوس")

def _unit_info(words):
    """يرجع (dim,factor,label,consumed) لو بداية الكلمات وحدة معروفة."""
    if not words:
        return None
    for n in (3, 2, 1):
        if len(words) >= n:
            k = nk(" ".join(words[:n]))
            if k in _UNIT_ALIASES:
                d, f, label = _UNIT_ALIASES[k]
                return d, f, label, n
    return None

def conversion_expr(text, names: Names):
    """2 كيلو إلى جرام / الوزن كيلو إلى جرام."""
    tk = tokens(text.strip())
    norm = [nk(x) for x in tk]
    try:
        at = norm.index("الي")
    except ValueError:
        return None
    if at < 2 or at >= len(tk) - 1:
        return None
    # الوحدة المصدر آخر كلمة/كلمتين قبل «إلى»
    src = None
    src_start = None
    for n in (2, 1):
        if at - n >= 0:
            hit = _unit_info(tk[at-n:at])
            if hit and hit[3] == n:
                src = hit; src_start = at - n; break
    dst = _unit_info(tk[at+1:])
    if not src or not dst:
        return None
    if at + 1 + dst[3] != len(tk):
        raise DadError("بعد وحدة التحويل كلام زائد؛ اكتب التحويل وحده.")
    if src[0] != dst[0]:
        raise DadError(f"ما أقدر أحول «{src[2]}» إلى «{dst[2]}» لأنهم مو نفس نوع الوحدة.")
    value_tokens = tk[:src_start]
    if value_tokens and nk(value_tokens[0]) in ("حول", "حوّل"):
        value_tokens = value_tokens[1:]
    if not value_tokens:
        raise DadError("التحويل ناقص قيمة. مثال: احسب(2 كيلو إلى جرام)")
    rr = read_number(value_tokens, 0)
    if rr and rr[1] == len(value_tokens):
        value = _fmt(rr[0])
    elif len(value_tokens) == 1 and names.find(value_tokens[0]):
        value = names.find(value_tokens[0])
    else:
        me = math_expr(items_of(" ".join(value_tokens), names))
        if not me:
            raise DadError(f"ما فهمت القيمة اللي تبي تحولها: «{' '.join(value_tokens)}».")
        value = me[0]
    expr = f"_dad_convert({value}, {src[0]!r}, {src[1]}, {dst[1]}, {dst[2]!r})"
    return expr, f"{value} {src[2]} إلى {dst[2]}"

_AGG = {
    "مجموع": "sum", "المجموع": "sum", "اجمالي": "sum", "الاجمالي": "sum",
    "متوسط": "avg", "المتوسط": "avg", "معدل": "avg",
    "اكبر": "max", "الاكبر": "max", "اعلى": "max",
    "اصغر": "min", "الاصغر": "min", "اقل": "min",
}

def aggregate_expr(text, names: Names):
    tk = tokens(text.strip())
    if len(tk) < 2:
        return None
    op = _AGG.get(nk(tk[0]))
    if not op:
        return None
    target_text = " ".join(tk[1:]).strip()
    v = names.find(target_text) or (names.find(tk[-1]) if tk else None)
    if not v:
        raise DadError(f"ما أعرف القائمة «{target_text}». عرّفها أول.")
    if op == "sum":
        return f"sum({v})", f"مجموع {v}"
    if op == "max":
        return f"max({v})", f"أكبر {v}"
    if op == "min":
        return f"min({v})", f"أصغر {v}"
    return f"_dad_avg({v})", f"متوسط {v}"


# ============================================================================ المحللات المتخصصة (ترجع AST)
def _change_operator(word):
    k = nk(word)
    return CHANGE_VERBS.get(k) or (CHANGE_VERBS.get(k[1:]) if k.startswith("و") else None)


def _amount(tk, names):
    """Consume one full arithmetic amount, including supported unit suffixes."""
    expression = math_expr(items_of(" ".join(tk), names))
    if not expression:
        raise DadError("المقدار غير واضح؛ اكتب رقمًا أو حسابًا واضحًا.")
    return expression[0]


def _story_expression(text, names):
    """Possession followed by ordered changes; no operand may disappear."""
    tk = tokens(text)
    boundaries = [i for i, w in enumerate(tk) if _change_operator(w) and not names.find(w)]
    if not boundaries or boundaries[0] == 0:
        return None
    first = tk[:boundaries[0]]
    if first and nk(first[0]) in ("عندي", "معي", "لدي"):
        first = first[1:]
    expression = _amount(first, names)
    for p, start in enumerate(boundaries):
        stop = boundaries[p + 1] if p + 1 < len(boundaries) else len(tk)
        amount_tokens = tk[start + 1:stop]
        if amount_tokens and nk(amount_tokens[-1]) == "و":
            amount_tokens = amount_tokens[:-1]
        amount = _amount(amount_tokens, names)
        expression = f"({expression} {_change_operator(tk[start])} {amount})"
    return expression


def parse_change(text, names):
    """A contextual state change is an UPDATE node, never a Python fallback."""
    tk = tokens(text.strip())
    if not tk or not _change_operator(tk[0]):
        return None
    operator = _change_operator(tk.pop(0))
    target = None
    for i, word in enumerate(tk):
        if nk(word) in ("منه", "منها", "منهم", "منهن", "عليه", "عليها", "اليه", "اليها", "له", "لها"):
            if target:
                raise DadError("التغيير يحتاج موضوعًا واحدًا واضحًا.")
            names.require_context(topic=True)
            target = names.topic or names.last
            if not target:
                raise DadError("ما عندي موضوع سابق يرجع له الضمير.")
            tk.pop(i)
            break
        if nk(word) in ("من", "الي", "علي") and i + 1 < len(tk):
            candidate = names.find(tk[i + 1])
            if candidate:
                target = candidate
                del tk[i:i + 2]
                break
    if target is None:
        names.require_context(topic=True)
        target = names.topic or names.last
    if not target:
        raise DadError("ما عرفت الشيء الذي تغيّره؛ اسأل عنه أولًا.")
    if names.kinds.get(target) in ("text", "list"):
        raise DadError("هذا التغيير يحتاج عددًا.")
    expr = _amount(tk, names)
    names.add(target, set_last=True, kind="numeric")
    names.add("الناتج", kind="numeric")
    return {"op": "UPDATE", "var": target, "operator": operator, "amount": expr}


def parse_calc(text, names: Names):
    text = apply_learned(text)
    raw0 = nk(text.translate(AR_DIGITS)).strip()

    conv = conversion_expr(text, names)
    if conv:
        return {"op": "CALC", "expr": conv[0], "say": conv[1]}
    agg = aggregate_expr(text, names)
    if agg:
        return {"op": "CALC", "expr": agg[0], "say": agg[1]}

    story = _story_expression(text, names)
    if story:
        return {"op": "CALC", "expr": story, "say": text}

    m = re.match(r"^(?:كم\s+)?(?:عدد|طول)\s+(.+?)\s*[؟?]?$", text.strip())
    if m:
        thing = m.group(1).strip(); v = names.find(thing)
        if not v:
            ask = _ask_for(thing, names)
            return {"op": "SEQ", "body": [ask, {"op": "CALC", "expr": f"_dad_count({ask['var']})", "say": f"عدد {ask['var']}"}]}
        return {"op": "CALC", "expr": f"_dad_count({v})", "say": f"عدد {v}"}
    items = items_of(text, names)
    nums = [x for x in items if x[0] in ("num", "var")]
    words = {nk(x[1]) for x in items if x[0] == "word"}
    ops = [x for x in items if x[0] == "op"]
    raw = nk(text)
    # 1) نسبة: 10% من 200 / خصم 10% على 200
    m = re.fullmatch(r"\s*(خصم)?\s*([\d.]+|[^\s]+)\s*(?:%|بالميه|بالمئه|في المئه|في الميه)\s*(?:من|علي)\s*(.+)", raw.translate(AR_DIGITS))
    if m:
        a = read_number(tokens(m.group(2)), 0); b = items_of(m.group(3), names)
        bexp = math_expr(b)
        if a and bexp:
            if m.group(1):
                return {"op": "CALC", "expr": f"({bexp[0]}) - ({bexp[0]}) * {_fmt(a[0])} / 100", "say": f"{bexp[1]} ناقص {_fmt(a[0])}%"}
            return {"op": "CALC", "expr": f"({bexp[0]}) * {_fmt(a[0])} / 100", "say": f"{_fmt(a[0])}% من {bexp[1]}"}
    # 2) عدد × سعر الواحد
    price_words = {nk(w) for w in ("سعر", "بسعر", "وسعر", "ثمن", "وثمن", "قيمه", "الحبه", "للحبه", "الواحد", "الواحده",
                                   "للواحد", "للواحده", "كل", "حق")}
    if len(nums) == 2 and not ops and (words & price_words or any(w.startswith(("سعر", "وسعر", "بسعر")) for w in words)):
        final_value = max(i for i, item in enumerate(items) if item[0] in ("num", "var"))
        if any(kind == "word" and nk(word) not in FILLER for kind, word in items[final_value + 1:]):
            raise DadError("بعد السعر كلام غير واضح؛ اكتب العدد وسعر الواحد فقط.")
        a, b = nums
        va = _fmt(a[1]) if a[0] == "num" else a[1]
        vb = _fmt(b[1]) if b[0] == "num" else b[1]
        return {"op": "CALC", "expr": f"{va} * {vb}", "say": f"{va} × {vb}"}
    # 3) مجموع صريح
    if words & {nk(w) for w in ("اجمع", "مجموع", "المجموع", "جمع", "اجمالي", "الاجمالي")} and len(nums) >= 2 and not ops:
        allowed = FILLER | {"اجمع", "مجموع", "المجموع", "جمع", "اجمالي", "الاجمالي", "و"}
        if words - allowed:
            raise DadError("في الجمع كلام غير واضح؛ اكتب الأعداد فقط.")
        vals = [_fmt(x[1]) if x[0] == "num" else x[1] for x in nums]
        return {"op": "CALC", "expr": " + ".join(vals), "say": " + ".join(vals)}
    # 4) قاعدة الضاد الرسمية: «اثنين بخمسة» داخل احسب = ضرب. تفسير واحد فقط.
    tk = tokens(text)
    for i, t in enumerate(tk):
        if (t == "ب" or (t.startswith("ب") and (_word_value(t[1:]) or t[1:].isdigit()))) and len(nums) == 2 and not ops and not words - FILLER - {"ب"}:
            a, b = (_fmt(x[1]) if x[0] == "num" else x[1] for x in nums)
            return {"op": "CALC", "expr": f"{a} * {b}", "say": f"{a} × {b}"}
    # 5) رقمين بينهم «و» فقط = جمع (معنى واحد واضح)
    if len(nums) == 2 and not ops and "و" in words and all(x[0] != "word" or nk(x[1]) in FILLER | {"و"} for x in items):
        vals = [_fmt(x[1]) if x[0] == "num" else x[1] for x in nums]
        return {"op": "CALC", "expr": " + ".join(vals), "say": " + ".join(vals)}
    # 6) حساب صافي: 5 زائد 3 / (2 + 3) × 4 / العمر ناقص 5
    me = math_expr(items)
    if me:
        return {"op": "CALC", "expr": me[0], "say": me[1]}
    unknown = [x[1] for x in items if x[0] == "word" and nk(x[1]) not in FILLER]
    if not text.strip():
        raise DadError("«احسب» فاضية — ما فيها شي أحسبه. شيلها، أو اكتب وش تحسب:",
                       ["احسب(العدد ضرب 2)", "احسب(خمس بيضات وسعر البيضة دينارين)"])
    if not nums and not ops and not unknown:                 # «احسب الناتج» — ما في شي ينحسب
        known = [n for k, n in names.by_key.items() if k == nk(n) and n != "الناتج"]
        v = known[-1] if known else "العدد"
        raise DadError(f"«احسب» تحتاج شي تحسبه — وش تبي تسوي بـ «{v}»؟",
                       [f"احسب({v} ضرب 2)", f"احسب({v} زائد 10)", f"احسب(10% من {v})"])
    hint = f" ما أعرف: «{'، '.join(unknown[:3])}»." if unknown else ""
    raise DadError(f"ما فهمت الحساب في «{text.strip()}».{hint}",
                   ["احسب(5 زائد 3)", "احسب(خمس بيضات وسعر البيضة دينارين)", "احسب(10% من 200)"])


def _ask_for(thing, names):
    name = thing if nk(thing).startswith("ال") else "ال" + thing
    names.add(name, set_last=True, kind="numeric")
    return {"op": "INPUT", "var": name, "prompt": f"كم عدد {name}؟", "numeric": True}


def _unknown_count(thing):
    name = thing if nk(thing).startswith("ال") else "ال" + thing
    return DadError(f"ما أعرف كم «{thing}» عندك — لازم تقول لي أول.",
                    [f"{name} = 12", f"اسأل(كم عدد {name})", f"{name} = [\"بيضة\"، \"بيضة\"]"])


def parse_output(text, names: Names):
    text = apply_learned(text)
    t = text.strip()
    nt = nk(t.rstrip("؟? "))
    if nt in ("كم الساعه", "الساعه", "الوقت", "كم الوقت"):
        return {"op": "OUTPUT", "expr": "_dad_time()"}
    agg = aggregate_expr(t, names)
    if agg:
        return {"op": "OUTPUT", "expr": agg[0]}
    # قل(5 أكبر من 3) → صح / خطأ
    try:
        if _has_cmp([nk(x) for x in tokens(t)]):
            c = parse_cond(t, names)
            return {"op": "OUTPUT", "expr": c["cond"]}
    except DadError:
        pass
    if not t:
        if names.last:
            names.require_context()
            return {"op": "OUTPUT", "expr": names.last}
        return {"op": "OUTPUT", "expr": '""'}
    if (t[0] in ('"', "'") and t[-1] == t[0]) or (t[0] == "«" and t[-1] == "»"):
        # Preserve escapes as a single literal; do not interpret commands within.
        if t[0] == "«":
            return {"op": "OUTPUT", "expr": json.dumps(t[1:-1], ensure_ascii=False)}
        import ast
        try:
            literal = ast.literal_eval(t)
        except (SyntaxError, ValueError):
            raise DadError("علامات النص تحتاج إغلاقًا صحيحًا.")
        return {"op": "OUTPUT", "expr": json.dumps(literal, ensure_ascii=False)}
    m = re.match(r"^(?:كم\s+)?(?:عدد|طول)\s+(.+?)\s*[؟?]?$", t)
    if m:
        thing = m.group(1).strip()
        v = names.find(thing)
        if not v:
            ask = _ask_for(thing, names)                     # ما أعرفه ← أسأل عنه بدل الخطأ
            names.add("الناتج", set_last=True, kind="numeric")
            return {"op": "SEQ", "body": [ask, {"op": "CALC", "expr": f"_dad_count({ask['var']})", "say": f"عدد {ask['var']}"},
                                           {"op": "OUTPUT", "expr": "الناتج"}]}
        names.add("الناتج", set_last=True, kind="numeric")
        return {"op": "SEQ", "body": [{"op": "CALC", "expr": f"_dad_count({v})", "say": f"عدد {v}"},
                                       {"op": "OUTPUT", "expr": "الناتج"}]}
    bare = t.rstrip("؟?")
    if nk(bare.strip()) in PRONOUNS | REMAINDERS and not names.last:
        raise DadError("ما عندي موضوع سابق يرجع له هذا الكلام.")
    v = names.find(bare)
    if v:
        return {"op": "OUTPUT", "expr": v}
    if nk(bare) in {"الناتج", "ناتج", "النتيجه", "النتيجة"}:
        raise DadError("ما في ناتج للحين — احسب شي أول.")
    items = items_of(t, names)
    if any(x[0] == "op" for x in items) or (any(x[0] == "var" for x in items) and not any(x[0] == "word" and nk(x[1]) not in FILLER for x in items)):
        me = math_expr(items)
        if me:
            return {"op": "OUTPUT", "expr": me[0]}
    # كلام + متغيرات: «هلا الاسم» ← هلا + قيمة الاسم
    if any(x[0] == "var" for x in items) and len(items) <= 6:
        parts = []
        for kind, val in items:
            if kind == "var": parts.append(val)
            elif kind == "num": parts.append(_fmt(val))
            elif kind == "text": parts.append(json.dumps(val, ensure_ascii=False))
            else: parts.append(json.dumps(val, ensure_ascii=False))
        return {"op": "OUTPUT", "expr": ", ".join(parts)}
    return {"op": "OUTPUT", "expr": json.dumps(t, ensure_ascii=False)}


QUESTION_WORDS = {nk(w) for w in ("كم", "وش", "شو", "شنو", "ايش", "ما", "ماهو", "ماهي", "هل", "متى", "وين", "اين",
                                  "كيف", "شلون", "منو", "من", "اش", "شنهو")}


def parse_ask(text, names: Names):
    t = text.strip()
    m = re.match(r"^(.+?)\s+(?:واحفظ\S*\s+)?في\s+([^\W\d]\w*)\s*$", t)
    if m and not re.search(r"[؟?]\s*$", m.group(1)) or (m and names.find(m.group(2))):
        q, var = m.group(1).strip(), m.group(2)
    else:
        q, var = t, None
    q = q.strip().strip("«»\"")
    tk = [w for w in tokens(q) if re.match(r"[^\W\d_]", w)]
    try:
        question = QuestionParser(tk, nk).parse()
    except ParseError as e:
        raise DadError(str(e))
    if var is None:
        subject = " ".join(question.subject)
        var = "ال" + key(question.subject[0])
        if len(question.subject) > 1:
            var += "_" + "_".join(question.subject[1:])
    else:
        subject = " ".join(question.subject)
    numeric = question.numeric
    names.add(var, kind="numeric" if numeric else "text")
    names.alias(subject, var)
    # Existing programs sometimes referred to «العدد» after a count question.
    if question.descriptor:
        names.alias(question.descriptor, var)
        names.alias("ال" + key(question.descriptor), var)
    if nk(subject) in EXPENSE_WORDS:
        for alias in EXPENSE_WORDS:
            names.alias(alias, var)
    prompt = q if re.search(r"[؟?]\s*$", q) else q + "؟"
    return {"op": "INPUT", "var": var, "prompt": prompt, "numeric": numeric}


COMPARATORS = [  # (كلمات موحدة، رمز) — الأطول أول
    (("اكبر", "من", "او", "يساوي"), ">="), (("اكثر", "من", "او", "يساوي"), ">="),
    (("اصغر", "من", "او", "يساوي"), "<="), (("اقل", "من", "او", "يساوي"), "<="),
    (("لا", "يساوي"), "!="), (("مو", "يساوي"), "!="), (("ما", "يساوي"), "!="), (("ليس",), "!="), (("مو",), "!="),
    (("اكبر", "من"), ">"), (("اكثر", "من"), ">"), (("فوق",), ">"),
    (("اصغر", "من"), "<"), (("اقل", "من"), "<"), (("تحت",), "<"),
    (("يساوي",), "=="), (("هو",), "=="), (("هي",), "=="),
    ((">=",), ">="), (("<=",), "<="), (("!=",), "!="), (("==",), "=="), (("=",), "=="), ((">",), ">"), (("<",), "<"),
]


def _operand(tk, names, side):
    text = " ".join(tk)
    if not tk:
        raise DadError("الشرط ناقص.")
    items = items_of(text, names)
    me = math_expr(items)
    if me:
        return me[0]
    if len(items) == 1 and items[0][0] == "text":
        return json.dumps(items[0][1], ensure_ascii=False)
    if side == "right":
        return json.dumps(text, ensure_ascii=False)   # إذا(الاسم يساوي سعود) ← نص
    raise DadError(f"ما أعرف شنو «{text}» في الشرط. عرّفه أول أو اسأل عنه بـ اسأل(...).")


def parse_cond(text, names: Names):
    tk = tokens(text.strip().rstrip(":"))
    norm = [nk(t) for t in tk]
    # قسّم على «و / أو» بين شرطين كاملين
    groups, cur, joins = [], [], []
    i = 0
    while i < len(tk):
        if norm[i] in ("و", "او") and cur and any(_find_cmp(norm[s:], 0) for s in range(len(cur))) and _has_cmp(norm[i + 1:]):
            groups.append(cur); joins.append("and" if norm[i] == "و" else "or"); cur = []; i += 1; continue
        cur.append(i); i += 1
    groups.append(cur)
    parts = []
    for g in groups:
        sub, subn = [tk[j] for j in g], [norm[j] for j in g]
        hit = None
        for s in range(len(subn)):
            f = _find_cmp(subn, s)
            if f:
                hit = (s, f); break
        if not hit:
            raise DadError(f"ما لقيت مقارنة في «{' '.join(sub)}». استخدم: أكبر من، أصغر من، يساوي، مو يساوي.")
        s, (length, sym) = hit
        left = _operand(sub[:s], names, "left"); right = _operand(sub[s + length:], names, "right")
        parts.append(f"{left} {sym} {right}")
    out = parts[0]
    for j, p in zip(joins, parts[1:]):
        out += f" {j} {p}"
    return {"op": "IF", "cond": out}


def _find_cmp(norm, s):
    for words, sym in COMPARATORS:
        if tuple(norm[s:s + len(words)]) == words:
            return len(words), sym
    return None


def _has_cmp(norm):
    return any(_find_cmp(norm, s) for s in range(len(norm)))


# ============================================================================ ارسم — مشهد بقوالب ثابتة (بدون ذكاء)
COLORS = {nk(k): v for k, v in [("احمر", "#D84A3A"), ("حمراء", "#D84A3A"), ("ازرق", "#2F6FD0"), ("زرقاء", "#2F6FD0"),
          ("اخضر", "#3A9D5D"), ("خضراء", "#3A9D5D"), ("اصفر", "#F2C230"), ("صفراء", "#F2C230"), ("ابيض", "#F5F5F0"),
          ("بيضاء", "#F5F5F0"), ("اسود", "#2A2A2A"), ("سوداء", "#2A2A2A"), ("برتقالي", "#EE8A2C"), ("برتقاليه", "#EE8A2C"),
          ("بنفسجي", "#7E5BC4"), ("بنفسجيه", "#7E5BC4"), ("وردي", "#E07BA8"), ("ورديه", "#E07BA8"), ("بني", "#8A5A36"),
          ("بنيه", "#8A5A36"), ("رمادي", "#8E959C"), ("رماديه", "#8E959C")]}
OBJECTS = {}
for _names, _obj in [(("سفينه", "سفينة", "سفين", "سفن", "قارب", "مركب", "بوم", "لنج"), "ship"), (("بحر", "البحر", "موج", "شاطئ"), "sea"),
                     (("شمس", "الشمس"), "sun"), (("قمر", "القمر"), "moon"), (("نجوم", "نجمه", "نجوم"), "stars"),
                     (("بيت", "منزل", "بيوت"), "house"), (("شجره", "شجرة", "اشجار", "شجر"), "tree"), (("نخله", "نخلة", "نخيل"), "palm"),
                     (("جبل", "جبال"), "mountain"), (("غيمه", "غيوم", "سحاب", "سحابه"), "cloud"), (("ليل", "بالليل", "الليل"), "night")]:
    for _n in _names:
        OBJECTS[key(_n)] = _obj
POS = {nk("يمين"): 0.78, nk("اليمين"): 0.78, nk("يسار"): 0.22, nk("اليسار"): 0.22, nk("الوسط"): 0.5, nk("وسط"): 0.5, nk("النص"): 0.5}
DEFAULT_X = {"ship": 0.5, "house": 0.3, "tree": 0.62, "palm": 0.86, "mountain": 0.5, "cloud": 0.3, "sun": 0.82, "moon": 0.8}
NAME_RE = re.compile(r"(?:و?اسمه?ا?|و?اسمها|مكتوب عليه?ا?)\s+(.+?)(?:\s+(?:و|في|على)\s|$)")


def parse_draw(text):
    raw = re.sub(r"^(?:لي|لنا)\s+", "", text.strip()).strip("«»\"")
    label = None
    m = NAME_RE.search(raw)
    if m:
        label = m.group(1).strip(" «»\"")
        raw = raw[: m.start()] + " " + raw[m.end():]
    objs, unknown, last = [], [], None
    for w in tokens(raw):
        k = key(w.lstrip("و") if w.startswith("و") and len(w) > 2 and key(w[1:]) in OBJECTS else w)
        n = nk(w.lstrip("و")) if w.startswith("و") and len(w) > 2 else nk(w)
        if k in OBJECTS:
            last = {"type": OBJECTS[k], "color": None, "x": None}; objs.append(last); continue
        if n in COLORS and last:
            last["color"] = COLORS[n]; continue
        if n in POS and last:
            last["x"] = POS[n]; continue
        if re.match(r"[^\W\d_]", w) and n not in {nk(x) for x in ("في", "على", "فوق", "تحت", "و", "مع", "جنب", "عند", "كبيره", "كبير", "صغيره", "صغير", "لونها", "لونه", "داخل")}:
            unknown.append(w)
    kinds = {o["type"] for o in objs}
    if not objs:
        raise DadError("ما عرفت الشكل المطلوب. جرّب: ارسم شمس أو بيت أو سفينة.")
    return {"op": "DRAW", "objects": objs, "label": label, "night": bool(kinds & {"moon", "stars", "night"}),
            "sea": "sea" in kinds, "unknown": unknown}


def scene_svg(ast):
    W, H = 640, 400
    night, sea = ast["night"], ast["sea"]
    horizon = 250 if sea else 300
    sky = ("#1B2440", "#2E3D6B") if night else ("#8EC9F0", "#DDF1FC")
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">',
         f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{sky[0]}"/><stop offset="1" stop-color="{sky[1]}"/></linearGradient></defs>',
         f'<rect width="{W}" height="{H}" fill="url(#sky)"/>']
    if sea:
        s.append(f'<rect y="{horizon}" width="{W}" height="{H - horizon}" fill="{"#1D3F6E" if night else "#2E86C1"}"/>')
        for y in range(horizon + 18, H, 26):
            s.append(f'<path d="M0 {y} ' + " ".join(f"q20 -8 40 0 t40 0" for _ in range(1)) + " " + " ".join("t40 0" for _ in range(15)) + f'" stroke="#FFFFFF" stroke-opacity=".35" fill="none" stroke-width="2"/>')
    else:
        s.append(f'<rect y="{horizon}" width="{W}" height="{H - horizon}" fill="{"#2F4A2A" if night else "#7CBF5E"}"/>')
    if night and not any(o["type"] in ("stars", "moon", "sun") for o in ast["objects"]):
        ast = dict(ast, objects=[{"type": "stars", "color": None, "x": None}, {"type": "moon", "color": None, "x": None}] + ast["objects"])
    order = {"stars": 0, "night": 0, "moon": 1, "sun": 1, "cloud": 2, "mountain": 3, "sea": 4, "house": 5, "tree": 6, "palm": 6, "ship": 7}
    for o in sorted(ast["objects"], key=lambda o: order.get(o["type"], 9)):
        t, c = o["type"], o["color"]
        x = int(W * (o["x"] if o["x"] is not None else DEFAULT_X.get(t, 0.5)))
        if t == "sun" and not night:
            s.append(f'<circle cx="{x}" cy="70" r="38" fill="{c or "#F7C948"}"/>')
        elif t in ("moon",) or (t == "sun" and night):
            s.append(f'<circle cx="{x}" cy="70" r="30" fill="{c or "#F4F1D0"}"/><circle cx="{x + 12}" cy="62" r="26" fill="{sky[0]}"/>')
        elif t == "stars":
            for sx, sy in ((60, 40), (140, 90), (230, 30), (320, 70), (410, 40), (520, 100), (590, 45), (270, 120)):
                s.append(f'<circle cx="{sx}" cy="{sy}" r="2.2" fill="#FFF8D6"/>')
        elif t == "cloud":
            s.append(f'<g fill="{c or "#FFFFFF"}" opacity=".92"><circle cx="{x}" cy="80" r="22"/><circle cx="{x + 24}" cy="70" r="28"/><circle cx="{x + 52}" cy="82" r="20"/></g>')
        elif t == "mountain":
            s.append(f'<path d="M{x - 200} {horizon} L{x - 60} {horizon - 130} L{x + 60} {horizon} Z" fill="{c or "#6F7F8F"}"/><path d="M{x - 20} {horizon} L{x + 90} {horizon - 100} L{x + 210} {horizon} Z" fill="{c or "#5B6B7B"}"/>')
        elif t == "house":
            y0 = horizon + 20
            s.append(f'<rect x="{x - 55}" y="{y0 - 80}" width="110" height="80" fill="{c or "#E8D3A8"}"/><path d="M{x - 68} {y0 - 78} L{x} {y0 - 130} L{x + 68} {y0 - 78} Z" fill="#B5523B"/><rect x="{x - 14}" y="{y0 - 40}" width="28" height="40" fill="#7A4A2A"/>')
        elif t == "tree":
            y0 = horizon + 25
            s.append(f'<rect x="{x - 8}" y="{y0 - 70}" width="16" height="70" fill="#7A4A2A"/><circle cx="{x}" cy="{y0 - 95}" r="42" fill="{c or "#3E9A4E"}"/>')
        elif t == "palm":
            y0 = horizon + 25
            s.append(f'<path d="M{x - 6} {y0} Q{x + 4} {y0 - 70} {x + 2} {y0 - 140}" stroke="#8A5A36" stroke-width="12" fill="none"/>')
            for dx, dy in ((-60, 10), (60, 10), (-45, -25), (45, -25), (0, -40)):
                s.append(f'<path d="M{x + 2} {y0 - 140} Q{x + dx / 2} {y0 - 160 + dy / 2} {x + dx} {y0 - 130 + dy}" stroke="{c or "#2E8B3E"}" stroke-width="8" fill="none" stroke-linecap="round"/>')
        elif t == "ship":
            y0 = horizon + 8 if sea else horizon + 30
            hull = c or "#7A3E2A"
            s.append(f'<path d="M{x - 110} {y0 - 30} L{x + 110} {y0 - 30} L{x + 80} {y0 + 10} L{x - 80} {y0 + 10} Z" fill="{hull}"/>'
                     f'<rect x="{x - 4}" y="{y0 - 150}" width="8" height="120" fill="#5A3A22"/>'
                     f'<path d="M{x + 4} {y0 - 145} L{x + 80} {y0 - 45} L{x + 4} {y0 - 45} Z" fill="#FAFAF2"/>'
                     f'<path d="M{x - 4} {y0 - 130} L{x - 70} {y0 - 45} L{x - 4} {y0 - 45} Z" fill="#EDEDE2"/>')
            if ast.get("label"):
                lbl = ast["label"].replace("&", "&amp;").replace("<", "&lt;")
                s.append(f'<text x="{x}" y="{y0 - 5}" text-anchor="middle" font-family="Tahoma, Segoe UI, sans-serif" font-size="20" fill="#FFFFFF" direction="rtl">{lbl}</text>')
                ast = dict(ast, label=None)
    if ast.get("label"):
        lbl = ast["label"].replace("&", "&amp;").replace("<", "&lt;")
        s.append(f'<text x="{W // 2}" y="{H - 16}" text-anchor="middle" font-family="Tahoma, Segoe UI, sans-serif" font-size="22" fill="#FFFFFF" direction="rtl">{lbl}</text>')
    s.append("</svg>")
    return "".join(s)


# ============================================================================ افتح / احفظ / كرر
def parse_open(text):
    m = re.match(r"^(?:ملف\s+)?[\"«]?(.+?)[\"»]?\s*$", text.strip())
    return {"op": "READ", "path": m.group(1)}


def parse_save(text, names: Names):
    m = re.match(r"^(.+?)\s+في\s+(?:ملف\s+)?[\"«]?(.+?)[\"»]?\s*$", text.strip())
    if not m:
        raise DadError(f"ما فهمت وش أحفظ ووين في «{text.strip()}». مثل: احفظ(الناتج في نتيجة.txt)")
    what = parse_output(m.group(1), names)["expr"]
    return {"op": "WRITE", "expr": what, "path": m.group(2)}


TIMES_RE = re.compile(r"^(.*?)\s*(\S+(?:\s+\S+)?)\s+(?:مرات|مره|مرة|مرّات)\s*(.*)$")


def parse_repeat(text, names: Names):
    t = text.strip()
    m = TIMES_RE.match(t)
    count, rest = None, t
    if m:
        before, num_words, after = m.group(1), m.group(2), m.group(3)
        tk = tokens(num_words)
        for s in range(len(tk)):
            r = read_number(tk, s)
            if r and r[1] == len(tk):
                count = r[0]
                rest = (before + " " + " ".join(tk[:s]) + " " + after).strip()
                break
    if count is None:
        tk = tokens(t)
        r = read_number(tk, 0) if tk else None
        if r:
            count, rest = r[0], " ".join(tk[r[1]:])
        else:
            raise DadError(f"ما عرفت كم مرة في «{t}». مثل: كرر(قل مرحبا خمس مرات) أو كرر(3 مرات)")
    inner = None
    if rest:
        inner = parse_statement(rest, names, loose=True)
        if inner is None:
            raise DadError(f"ما فهمت وش أكرر في «{rest}». مثل: كرر(قل مرحبا خمس مرات)")
    return {"op": "REPEAT", "count": count, "body": inner}


# ============================================================================ توزيع الأوامر
COMMANDS = {}
for _w, _c in [("قل", "OUT"), ("قول", "OUT"), ("اطبع", "OUT"), ("اعرض", "OUT"), ("اسأل", "ASK"), ("اسال", "ASK"),
               ("احسب", "CALC"), ("احسبلي", "CALC"), ("حول", "CALC"), ("حوّل", "CALC"), ("ارسم", "DRAW"), ("رسم", "DRAW"), ("ارسملي", "DRAW"),
               ("إذا", "IF"), ("اذا", "IF"), ("لو", "IF"), ("وإلا إذا", "ELIF"), ("والا اذا", "ELIF"), ("كرر", "REPEAT"),
               ("افتح", "OPEN"), ("احفظ", "SAVE")]:
    COMMANDS[nk(_w)] = _c

_SK = str.maketrans({"ب": "ٮ", "ت": "ٮ", "ث": "ٮ", "ن": "ٮ", "ي": "ٮ", "ج": "ح", "خ": "ح", "ذ": "د", "ز": "ر",
                     "ش": "س", "ض": "ص", "ظ": "ط", "غ": "ع", "ق": "ڡ", "ف": "ڡ"})
_CMD_SK = {nk(k).translate(_SK): c for k, c in COMMANDS.items()}


def _cmd_of(word):
    """الأمر حتى لو فيه غلط نقاط، ومع «احسبه/احسبها» كتكملة طبيعية بعد «ثم»."""
    k = nk(word)
    direct = COMMANDS.get(k) or _CMD_SK.get(k.translate(_SK))
    if direct:
        return direct
    # فقط «احسبه/احسبها» حالياً: الضمير يشير لآخر جواب، ولا نعممها حتى ما نخمن.
    for suf in ("ها", "ه"):
        if k.endswith(suf) and len(k) > len(suf) + 2:
            base = k[:-len(suf)]
            c = COMMANDS.get(base) or _CMD_SK.get(base.translate(_SK))
            if c == "CALC":
                return c
    return None


def _attached_last(word):
    k = nk(word)
    return any(k.endswith(suf) and _cmd_of(k[:-len(suf)]) == "CALC" for suf in ("ها", "ه"))


CALL_RE = re.compile(r"^\s*(وإلا إذا|والا اذا|(?:[^\W\d_]|[\u064b-\u065f])+)\s*\((.*)\)\s*(:?)\s*$")


LOOSE_OK = {"OUT", "ASK", "CALC", "DRAW", "SAVE", "OPEN"}   # إذا/كرر بدون أقواس = صيغة الضاد القديمة


def _cmd_words(text):
    """مواقع كلمات الأوامر خارج النصوص."""
    hits = []
    for m in TOKEN_RE.finditer(text):
        w = m.group(0)
        if w[:1] in "\"'«":
            continue
        c = _cmd_of(w)
        if c in LOOSE_OK:
            hits.append((m.start(), m.end(), w, c))
    return hits


def natural_line(text):
    """«احسب كم عدد البيض» / «كم عدد البيض احسب» ← احسب(كم عدد البيض). None إذا ما ينطبق."""
    t = text.strip()
    if not t or "(" in t.split(None, 1)[0]:
        return None
    hits = _cmd_words(t)
    if not hits:
        return None
    first, last = hits[0], hits[-1]
    starts, ends = first[0] == 0, last[1] == len(t.rstrip("؟?.! "))
    if len(hits) >= 2 and starts and (ends or len(hits) > 1):
        a, b = hits[0], hits[-1]
        mid = t[a[1]:b[0]].strip()
        if a[3] != b[3] and mid and not re.search(r"^[\"«]", mid):
            raise DadError(f"في السطر أمرين: «{a[2]}» و«{b[2]}». تبيني أ{b[2][1:] if b[2].startswith('ا') else b[2]} وبعدين أعرض؟ اكتبها كذا:",
                           [f"{b[2]}({mid}) ثم {a[2]}(الناتج)"])
    if starts:
        return f"{first[2]}({t[first[1]:].strip()})"
    if ends and len(hits) == 1:
        return f"{last[2]}({t[:last[0]].strip()})"
    return None


def parse_statement(text, names: Names, loose=False):
    """أمر(كلام) — أو بدون أقواس. «ثم» تفصل خطوات، والخطوة الجديدة ترث آخر جواب بالسياق."""
    m = CALL_RE.match(text)
    change = parse_change(text, names)
    if change:
        return change
    cmd_word = None
    if m and _cmd_of(m.group(1)):
        cmd_word, cmd, body = m.group(1), _cmd_of(m.group(1)), m.group(2)
        if nk(m.group(1)) == "اطبع" or re.search(r"[\[{]", body) or ("(" in body and cmd != "CALC"):
            return None                                        # صيغة الضاد القديمة / Python — تمشي في المسار القديم
    elif loose:
        w = text.strip().split(None, 1)
        if not w or not _cmd_of(w[0]):
            return None
        cmd_word, cmd, body = w[0], _cmd_of(w[0]), (w[1] if len(w) > 1 else "")
    else:
        return None
    body = apply_learned(body)
    if cmd == "CALC" and cmd_word and _attached_last(cmd_word):
        names.require_context()
        if not names.last:
            raise DadError(f"«{cmd_word}» تشير لشي سابق، بس ما عندي جواب سابق للحين.")
        body = f"{names.last} {body}".strip()
    if cmd == "OUT":
        return parse_output(body, names)
    if cmd == "ASK":
        a = parse_ask(body, names)
        names.set_last(a.get("var") or names.last, "numeric" if a.get("numeric") else "text")
        return a
    if cmd == "CALC":
        # «ثم احسب» تكمل من آخر قيمة رقمية فقط؛ ما نخترع عملية جديدة.
        if not body.strip():
            names.require_context()
            if names.last and names.last_kind == "numeric":
                a = {"op": "CALC", "expr": names.last, "say": names.last}
            else:
                raise DadError("«احسب» تحتاج قيمة رقمية قبلها أو عملية بعدها.")
        else:
            a = parse_calc(body, names)
        names.add("الناتج", set_last=True, kind="numeric")
        return a
    if cmd == "DRAW":
        return parse_draw(body)
    if cmd in ("IF", "ELIF"):
        a = parse_cond(body, names); a["op"] = cmd; return a
    if cmd == "REPEAT":
        return parse_repeat(body, names)
    if cmd == "OPEN":
        names.add("المحتوى", set_last=True, kind="text"); return parse_open(body)
    if cmd == "SAVE":
        return parse_save(body, names)
    return None


# ============================================================================ من AST إلى Python (سطر مقابل سطر)
def codegen(a):
    op = a["op"]
    if op == "SEQ":
        return "; ".join(codegen(x) for x in a["body"])
    if op == "OUTPUT":
        return f"_dad_show({a['expr']})"
    if op == "INPUT":
        return f"{a['var']} = _dad_ask({json.dumps(a['prompt'], ensure_ascii=False)}, {a['numeric']})"
    if op == "CALC":
        return f"الناتج = _dad_num({a['expr']})"
    if op == "UPDATE":
        return f"{a['var']} = _dad_num({a['var']} {a['operator']} ({a['amount']})); الناتج = {a['var']}"
    if op == "DRAW":
        return f"_dad_svg({json.dumps(scene_svg(a), ensure_ascii=False)})"
    if op == "DRAW_AI":
        return f"ارسم({json.dumps(a['text'], ensure_ascii=False)})"
    if op == "IF":
        return f"if {a['cond']}:"
    if op == "ELIF":
        return f"elif {a['cond']}:"
    if op == "REPEAT":
        head = f"for _ in range({int(a['count'])}):"
        return head + (" " + codegen(a["body"]) if a.get("body") else "")
    if op == "READ":
        return f"المحتوى = _dad_read({json.dumps(a['path'], ensure_ascii=False)})"
    if op == "WRITE":
        return f"_dad_write({json.dumps(a['path'], ensure_ascii=False)}, {a['expr']})"
    raise DadError("أمر غير معروف")


def _split_then(body):
    """يقسم على «ثم» فقط إذا اللي بعدها أمر معروف؛ داخل الكلام تبقى «ثم» كلمة عادية."""
    parts, cur, depth, q, i = [], [], 0, None, 0
    while i < len(body):
        ch = body[i]
        if q:
            cur.append(ch)
            if ch == "\\" and q != "»" and i + 1 < len(body):
                cur.append(body[i + 1]); i += 2; continue
            if ch == q:
                q = None
            i += 1
            continue
        if ch in "\"'«":
            q = "»" if ch == "«" else ch
            cur.append(ch); i += 1; continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        boundary = depth == 0 and body.startswith("ثم", i) and (i == 0 or body[i - 1].isspace()) and (i + 2 == len(body) or body[i + 2].isspace() or body[i + 2] == "(")
        if boundary:
            rest = body[i + 2:].lstrip()
            words = tokens(rest)
            next_word = words[0] if words else ""
            is_next_command = bool(next_word and (_cmd_of(next_word) or _change_operator(next_word))) or bool(ELSE_RE.match(rest))
            if is_next_command:
                parts.append("".join(cur)); cur = []; i += 2; continue
        cur.append(ch); i += 1
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


ELSE_RE = re.compile(r"^(وإلا|والا|غير ذلك|وإلا:|والا:)\s*:?\s*$")


def expand(src: str):
    """يحول أسطر vNext إلى Python، ويترك أي سطر ثاني (الضاد القديمة) مثل ما هو. نفس عدد الأسطر."""
    names = Names()
    for m in re.finditer(r"(?m)^\s*([^\W\d]\w*)\s*=(?!=)", src):
        names.add(m.group(1))
    for m in re.finditer(r"لكل\s+(.+?)\s+في\b", src):
        for n in re.findall(r"[^\W\d]\w*", m.group(1)): names.add(n)
    lines = src.split("\n")
    out, asts = [], []
    scopes = []
    for no, line in enumerate(lines, 1):
        ind = line[: len(line) - len(line.lstrip())]
        body = line.strip()
        if not body or body.startswith("#"):
            out.append(line); continue
        level = len(ind.expandtabs(4))
        while scopes and level <= scopes[-1][0]:
            _, context, definition = scopes.pop()
            if definition:
                names.last, names.last_kind, names.topic, names.ambiguous_last, names.ambiguous_topic = context
            else:
                names.merge_context(context)
        before = names.context()
        for token in TOKEN_RE.finditer(body):
            if token.group(0) == "#":
                body = body[:token.start()].rstrip()
                break
        if body.startswith("ثم ") or body.startswith("ثم("):
            body = body[2:].strip()
        if ELSE_RE.match(body):
            scopes.append((level, before, False))
            out.append(ind + "else:"); continue
        if re.search(r"(?:^|\s)ثم\s*$", body):
            raise DadError("«ثم» تعني خطوة جديدة، بس ما كتبت الأمر اللي بعدها.")
        parts = _split_then(body)
        try:
            parts = [natural_line(p) or p for p in parts]         # الأقواس اختيارية لـ قل/احسب/اسأل/ارسم/احفظ/افتح
            parsed = [parse_statement(p, names) for p in parts]
            if len(parts) > 1:
                for idx, (part, ast) in enumerate(zip(parts, parsed), 1):
                    if ast is None:
                        raise DadError(f"بعد «ثم» الخطوة {idx} مو أمر واضح: «{part}». ابدأها بأمر مثل قل أو احسب أو اسأل أو ارسم.")
            first_op = parsed[0].get("op") if parsed and parsed[0] else None
            first_word = nk(body.split(None, 1)[0]) if body else ""
            block_header = first_op in ("IF", "ELIF", "REPEAT") or (body.endswith(":") and first_word in ("اذا", "لو", "لكل", "كرر", "طالما", "بينما", "داله", "if", "elif", "for", "while", "def"))
            if block_header:
                if len(parsed) > 1 or (first_op == "REPEAT" and parsed[0].get("body")):
                    names.merge_context(before)
                else:
                    scopes.append((level, before, first_word in ("داله", "def")))
        except DadError as e:
            if re.search(r"[<>=!]", body) and not re.search(r"(اكبر|أكبر|اصغر|أصغر|يساوي|اكثر|أكثر|اقل|أقل) ", body):
                out.append(line); continue                   # شرط مكتوب بالرموز — المسار القديم يتكفل
            e.line = no; raise
        if not any(parsed):
            m = re.match(r"^\s*([^\W\d]\w*)\s*=\s*(.*)$", body)
            if m:
                rhs = m.group(2).strip()
                kind = "unknown"
                if rhs.startswith("[") or rhs.startswith("(") or rhs.startswith("{"):
                    kind = "list"
                elif (rhs.startswith('"') and rhs.endswith('"')) or (rhs.startswith("«") and rhs.endswith("»")):
                    kind = "text"
                else:
                    rr = read_number(tokens(rhs), 0) if rhs else None
                    if rr and rr[1] == len(tokens(rhs)):
                        kind = "numeric"
                names.add(m.group(1), set_last=True, kind=kind)
            out.append(line); continue
        if not all(parsed):
            out.append(line); continue                       # جزء قديم الصيغة — السطر كامل للمسار القديم
        code = [codegen(a) for a in parsed]
        asts.append((no, parsed))
        if code[0].endswith(":") and len(code) > 1:           # إذا(...) ثم قل(...)  ←  if ...: print(...)
            out.append(ind + code[0] + " " + "; ".join(code[1:]))
        else:
            out.append(ind + "; ".join(code))
    return "\n".join(out), asts


# ============================================================================ دوال التشغيل (تنحقن في البرنامج)
class Quantity(float):
    """A number with private unit metadata; printed exactly like an ordinary number."""
    def __new__(cls, value, dimension, factor, label):
        obj = super().__new__(cls, value)
        obj.dimension, obj.factor, obj.label = dimension, factor, label
        return obj

    def __repr__(self):
        return f"_dad_quantity({float(self)!r}, {self.dimension!r}, {self.factor!r}, {self.label!r})"

    def __str__(self):
        return str(_dad_num(float(self)))

    def equivalent(self, other):
        if isinstance(other, Quantity):
            if self.dimension != other.dimension:
                raise DadError("الوحدتان مختلفتان؛ وضّح القيم بوحدة واحدة.")
            return float(other) * other.factor / self.factor
        if isinstance(other, (int, float)):
            return other
        raise DadError("الحساب يحتاج أرقامًا.")

    def with_value(self, value):
        return Quantity(value, self.dimension, self.factor, self.label)

    def __add__(self, other):
        return self.with_value(float(self) + self.equivalent(other))

    __radd__ = __add__

    def __sub__(self, other):
        return self.with_value(float(self) - self.equivalent(other))

    def __rsub__(self, other):
        return self.with_value(self.equivalent(other) - float(self))

    def __mul__(self, other):
        if isinstance(other, Quantity):
            raise DadError("ضرب قيمتين بوحدات يحتاج توضيحًا؛ استخدم العدد مع سعر الوحدة.")
        return self.with_value(float(self) * self.equivalent(other))

    __rmul__ = __mul__

    def __truediv__(self, other):
        if isinstance(other, Quantity):
            return float(self) / self.equivalent(other)
        return self.with_value(float(self) / self.equivalent(other))

    def __rtruediv__(self, other):
        return self.equivalent(other) / float(self)

    def __neg__(self):
        return self.with_value(-float(self))

    def __pos__(self):
        return self

    def __lt__(self, other): return float(self) < self.equivalent(other)
    def __le__(self, other): return float(self) <= self.equivalent(other)
    def __gt__(self, other): return float(self) > self.equivalent(other)
    def __ge__(self, other): return float(self) >= self.equivalent(other)
    def __eq__(self, other): return float(self) == self.equivalent(other)
    def __ne__(self, other): return not self == other


def _dad_convert(value, dimension, source_factor, target_factor, label):
    if isinstance(value, Quantity):
        if value.dimension != dimension or value.factor != source_factor:
            raise DadError("وحدة القيمة تختلف عن وحدة التحويل المذكورة.")
    return Quantity(float(value) * source_factor / target_factor, dimension, target_factor, label)


def _dad_num(v):
    if isinstance(v, Quantity):
        return v.with_value(_dad_num(float(v)))
    return int(v) if isinstance(v, float) and v.is_integer() else (round(v, 6) if isinstance(v, float) else v)


def _dad_show(*vals):
    def shown(v):
        if isinstance(v, bool): return "صح" if v else "خطأ"
        if isinstance(v, (int, float)): return _dad_num(float(v)) if isinstance(v, Quantity) else _dad_num(v)
        return v
    print(*[shown(v) for v in vals])


def _dad_ask(prompt, numeric=False):
    ans = input(prompt + " ")
    if not sys.stdin.isatty():
        print(ans)                                            # يبين الجواب تحت السؤال في لوحة النتائج
    if numeric:
        tk = tokens(ans.strip())
        sign = -1 if tk and tk[0] == "-" else 1
        if tk and tk[0] in ("-", "+"):
            tk = tk[1:]
        r = read_number(tk, 0) if tk else None
        if r:
            remaining = tk[r[1]:]
            unit = _unit_info(remaining)
            if not remaining:
                return sign * r[0]
            if unit and unit[3] == len(remaining):
                return Quantity(sign * r[0], *unit[:3])
            if len(remaining) == 1 and nk(remaining[0]) in UNIT_WORDS:
                return Quantity(sign * r[0], nk(remaining[0]), 1, remaining[0])
        raise DadError("الجواب يحتاج رقمًا، ويمكن كتابة الوحدة معه مثل 1200دك.")
    return ans


def _dad_count(x):
    return len(x) if hasattr(x, "__len__") and not isinstance(x, str) else x

def _dad_avg(x):
    vals = list(x)
    if not vals:
        return 0
    return sum(vals) / len(vals)

def _dad_time():
    import datetime
    return datetime.datetime.now().strftime("%H:%M")


_SVG_N = [0]


def _dad_svg(svg):
    folder = os.environ.get("DAD_OUT_DIR") or os.getcwd()
    _SVG_N[0] += 1
    path = os.path.join(folder, f"رسمة_{_SVG_N[0]}.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"@@DAD_IMAGE@@{path}", flush=True)


def _dad_safe_path(path):
    """في حماية الملفات: القراءة/الكتابة تبقى داخل مجلد برنامج الضاد."""
    root = os.path.realpath(os.environ.get("DAD_OUT_DIR") or os.getcwd())
    p = os.path.realpath(path if os.path.isabs(str(path)) else os.path.join(root, str(path)))
    safe = os.environ.get("DAD_SAFE_FILES", "1").lower() not in ("0", "false", "off", "no")
    if safe:
        try:
            inside = os.path.commonpath([root, p]) == root
        except ValueError:
            inside = False
        if not inside:
            raise RuntimeError("حماية الضاد منعت الوصول لملف خارج مجلد البرنامج. عطّل «حماية الملفات» فقط إذا أنت متأكد.")
    return p


def _dad_safe_open(file, *args, **kwargs):
    return open(_dad_safe_path(file), *args, **kwargs)


def _dad_read(path):
    p = _dad_safe_path(path)
    with open(p, encoding="utf-8") as f:
        return f.read()


def _dad_write(path, value):
    p = _dad_safe_path(path)
    with open(p, "w", encoding="utf-8") as f:
        f.write(str(_dad_num(value) if isinstance(value, (int, float)) else value))
    print(f"✓ انحفظ في {os.path.basename(p)}")


RUNTIME = {"_dad_num": _dad_num, "_dad_quantity": Quantity, "_dad_convert": _dad_convert, "_dad_show": _dad_show, "_dad_ask": _dad_ask, "_dad_count": _dad_count, "_dad_avg": _dad_avg, "_dad_time": _dad_time,
           "_dad_svg": _dad_svg, "_dad_read": _dad_read, "_dad_write": _dad_write, "open": _dad_safe_open}
