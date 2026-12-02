"""Small deterministic syntax trees shared by the natural-language front end.

This module has no network, model, eval or regular-expression dependency. The
front end supplies normalized tokens; every parser consumes its whole input.
"""
from dataclasses import dataclass


class ParseError(ValueError):
    pass


@dataclass(frozen=True)
class Number:
    value: object

    def emit(self):
        return repr(self.value)


@dataclass(frozen=True)
class Reference:
    name: str

    def emit(self):
        if not self.name.isidentifier():
            raise ParseError("اسم غير صالح")
        return self.name


@dataclass(frozen=True)
class Unary:
    operator: str
    operand: object

    def emit(self):
        return f"({self.operator}{self.operand.emit()})"


@dataclass(frozen=True)
class Binary:
    operator: str
    left: object
    right: object

    def emit(self):
        return f"({self.left.emit()} {self.operator} {self.right.emit()})"


class ExpressionParser:
    """Pratt parser: arithmetic precedence, unary signs, powers and percent."""
    PRECEDENCE = {"+": 10, "-": 10, "*": 20, "/": 20, "//": 20, "**": 40}

    def __init__(self, items):
        self.items = list(items)
        self.position = 0

    def peek(self):
        return self.items[self.position] if self.position < len(self.items) else None

    def take(self):
        token = self.peek()
        if token is None:
            raise ParseError("الحساب ناقص")
        self.position += 1
        return token

    def parse(self):
        value = self.expression(0)
        if self.peek() is not None:
            raise ParseError("بقي كلام غير واضح في الحساب")
        return value

    def expression(self, minimum):
        kind, value = self.take()
        if kind == "num":
            left = Number(value)
        elif kind == "var":
            left = Reference(value)
        elif kind == "op" and value in ("+", "-"):
            left = Unary(value, self.expression(30))
        elif kind == "op" and value == "(":
            left = self.expression(0)
            if self.take() != ("op", ")"):
                raise ParseError("القوس يحتاج إغلاق")
        elif kind == "prefix":
            operand = self.expression(30)
            left = Binary("**", operand, Number(0.5)) if value == "root" else Binary("/", operand, Number(value))
        else:
            raise ParseError("أحتاج قيمة في الحساب")
        while self.peek() is not None:
            kind, operator = self.peek()
            if kind != "op":
                break
            if operator in ("%", "**2"):
                if 50 < minimum:
                    break
                self.take()
                left = Binary("/", left, Number(100)) if operator == "%" else Binary("**", left, Number(2))
                continue
            precedence = self.PRECEDENCE.get(operator)
            if precedence is None or precedence < minimum:
                break
            self.take()
            right = self.expression(precedence if operator == "**" else precedence + 1)
            left = Binary(operator, left, right)
        return left


@dataclass(frozen=True)
class Question:
    subject: tuple
    numeric: bool
    descriptor: str = ""


QUESTION_WORDS = frozenset(("كم", "وش", "شو", "شنو", "ايش", "ما", "ماهو", "ماهي", "هل", "متي", "وين", "اين", "كيف", "شلون", "منو", "من", "اش", "شنهو"))
QUESTION_FILLER = frozenset(("هو", "هي", "عندك", "عندي", "لدي", "لديك", "لك", "لي", "من", "فضلك", "لو", "سمحت"))
DESCRIPTORS = frozenset(("عدد", "العدد", "مقدار", "المقدار", "قيمه", "القيمه"))
EXPENSE_WORDS = frozenset(("صرفت", "صرفنا", "انفقت", "انفقنا", "دفعت", "المصروف", "مصروف", "مصروفي", "المصاريف", "مصاريف", "الانفاق", "انفاق"))
RESULT_WORDS = frozenset(("ناتج", "الناتج", "نتيجه", "النتيجه"))
PRONOUNS = frozenset(("هذا", "هذه", "هذي", "هاذا", "منه", "منها", "منهم", "منهن", "الباقي", "باقي", "المتبقي", "متبقي", "الجواب", "القيمه", "السابق", "السابقه"))
REMAINDERS = frozenset(("الباقي", "باقي", "المتبقي", "متبقي", "كم بقي", "كم باقي", "كم تبقي", "كم تبقى", "كم المتبقي", "كم الباقي", "وش بقي", "شنو باقي"))
CHANGE_VERBS = {
    "اخذت": "-", "اخذنا": "-", "خذيت": "-", "شلت": "-", "نقصت": "-", "نقص": "-", "صرفت": "-", "انفقت": "-", "دفعت": "-", "خسرت": "-", "اكلت": "-", "بعت": "-",
    "اضفت": "+", "زدت": "+", "زاد": "+", "زادت": "+", "ربحت": "+", "جاني": "+", "جاءني": "+",
}


class QuestionParser:
    def __init__(self, words, normalize):
        self.words = words
        self.normalize = normalize

    def parse(self):
        normalized = [self.normalize(w) for w in self.words]
        content = [w for w, n in zip(self.words, normalized) if n not in QUESTION_WORDS | QUESTION_FILLER]
        descriptor = ""
        if len(content) > 1 and self.normalize(content[0]) in DESCRIPTORS:
            descriptor = content.pop(0)
        if not content:
            raise ParseError("السؤال يحتاج موضوعًا واضحًا")
        # One answer cannot bind two different subjects.
        if any(self.normalize(w) in ("و", "او") or (self.normalize(w).startswith("وال") and len(w) > 3) for w in content[1:]):
            raise ParseError("اسأل عن موضوع واحد في كل سؤال")
        numeric = bool(normalized) and (normalized[0] == "كم" or any(w in EXPENSE_WORDS for w in normalized) or any(w in ("عمر", "عمرك", "عمري", "العمر", "رقم", "عدد", "سعر", "طول", "وزن") for w in normalized))
        if len(content) == 1 and self.normalize(content[0]) in EXPENSE_WORDS:
            content = ["المصروف"]
        return Question(tuple(content), numeric, descriptor)
