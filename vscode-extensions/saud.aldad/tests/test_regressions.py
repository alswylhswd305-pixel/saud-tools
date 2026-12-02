"""Permanent, public-behaviour regressions for the Arabic language runtime.

Run through ``python tests/run_tests.py`` to include the original self-tests.
ALDAD_ENGINE_DIR can point at an untouched release for a comparison run.
Each table row is an independently counted unittest, not a subtest.
"""
import contextlib
import io
import os
from pathlib import Path
import re
import shutil
import sys
import unittest
import uuid
from unittest.mock import patch

ENGINE_DIR = Path(os.environ.get("ALDAD_ENGINE_DIR", Path(__file__).resolve().parents[1])).resolve()
sys.path.insert(0, str(ENGINE_DIR))
import dad
import vnext


@contextlib.contextmanager
def test_workspace():
    # Normal mkdir inherits workspace permissions on Windows. tempfile's 0700
    # directories deny access to the restricted execution account on this host.
    parent = Path(__file__).resolve().parent
    folder = parent / ("runtime-" + uuid.uuid4().hex)
    folder.mkdir()
    try:
        yield str(folder)
    finally:
        if folder.resolve().parent != parent:
            raise RuntimeError("Test workspace escaped its parent")
        shutil.rmtree(folder)


def execute(source, answers=()):
    """Exercise exactly the compiler and runtime used by the extension."""
    output = io.StringIO()
    with patch("builtins.input", side_effect=list(answers)) as asked, patch("sys.stdin.isatty", return_value=True), contextlib.redirect_stdout(output):
        code = dad.to_python(source)
        env = {"__name__": "__main__", "ارسم": dad.ارسم, **vnext.RUNTIME}
        exec(compile(code, "<اختبار الضاد>", "exec"), env)
    if asked.call_count != len(answers):
        raise AssertionError(f"Expected {len(answers)} questions; asked {asked.call_count}")
    return output.getvalue().strip(), env


CASES = [
    ("main_eggs", "اسأل كم عدد البيض\nأخذت منه 4\nقل كم بقي", ["22"], "18"),
    ("main_salary", "اسأل كم الراتب\nاسأل كم صرفت\nاحسب الراتب ناقص المصروف\nقول الناتج", ["1200دك", "845دك"], "355"),
    ("eggs_parentheses", "اسأل(كم عدد البيض)\nأخذت منه 4\nقل(كم بقي)", ["22"], "18"),
    ("eggs_then", "اسأل كم عدد البيض ثم أخذت منه 4 ثم قل كم بقي", ["22"], "18"),
    ("eggs_them", "اسأل كم عدد البيض\nأخذت منهم 4\nقل الباقي", ["22"], "18"),
    ("eggs_spelling", "اسال كم عدد البيض\nاخذت منه ٤\nقول كم بقي", ["٢٢"], "18"),
    ("eggs_subject", "اسأل كم عدد البيض\nقل البيض", ["22"], "22"),
    ("eggs_count_compatibility", "اسأل كم عدد البيض\nقل العدد", ["22"], "22"),
    ("two_count_subjects", "اسأل كم عدد البيض\nاسأل كم عدد التفاح\nقل البيض\nقل التفاح", ["22", "5"], "22\n5"),
    ("current_subject", "اسأل كم عدد البيض\nاسأل كم عدد التفاح\nأخذت منه 2\nقل التفاح\nقل البيض", ["22", "5"], "3\n22"),
    ("repeat_subject_update", "اسأل كم عدد البيض\nأخذت منه 4\nأخذت منه 3\nقل البيض", ["22"], "15"),
    ("added_subject", "اسأل كم عدد البيض\nأضفت له 3\nقل البيض", ["22"], "25"),
    ("salary_parentheses", "اسأل(كم الراتب) ثم اسأل(كم صرفت) ثم احسب(الراتب ناقص المصروف) ثم قول(الناتج)", ["1200 دك", "845 دك"], "355"),
    ("salary_dinar_word", "اسأل كم الراتب\nاسأل كم المصروف\nاحسب الراتب ناقص المصروف\nقل الناتج", ["1200 دينار", "845 دينار"], "355"),
    ("salary_spent_synonym", "اسأل كم الراتب\nاسأل كم أنفقت\nاحسب الراتب ناقص المصروف\nقل الناتج", ["1200", "845"], "355"),
    ("salary_spent_no_hamza", "اسال كم الراتب\nاسال كم انفقت\nاحسب الراتب ناقص المصروف\nقول الناتج", ["1200", "845"], "355"),
    ("salary_arabic_digits", "اسأل كم الراتب\nاسأل كم صرفت\nاحسب الراتب ناقص المصروف\nقل الناتج", ["١٢٠٠دك", "٨٤٥دك"], "355"),
    ("salary_persian_digits", "اسأل كم الراتب\nاسأل كم صرفت\nاحسب الراتب ناقص المصروف\nقل الناتج", ["۱۲۰۰دك", "۸۴۵دك"], "355"),
    ("salary_decimal_units", "اسأل كم الراتب\nاسأل كم صرفت\nاحسب الراتب ناقص المصروف\nقل الناتج", ["1200.5دك", "845.25 دك"], "355.25"),
    ("salary_arabic_decimal", "اسأل كم الراتب\nاسأل كم صرفت\nاحسب الراتب ناقص المصروف\nقل الناتج", ["١٢٠٠٫٥ دينار", "٨٤٥٫٢٥ دينار"], "355.25"),
    ("salary_grouped_thousands", "اسأل كم الراتب\nاسأل كم صرفت\nاحسب الراتب ناقص المصروف\nقل الناتج", ["١٬٢٠٠ دك", "٨٤٥ دك"], "355"),
    ("negative_answer", "اسأل كم الرصيد\nاحسب الرصيد زائد 10\nقل الناتج", ["-5دك"], "5"),
    ("zero_answer", "اسأل كم عدد البيض\nقل البيض", ["0"], "0"),
    ("text_answer", "اسأل شنو اسمك\nقل الاسم", ["سعود"], "سعود"),
    ("explicit_answer_name", "اسأل كم عمرك في السن\nقل السن", ["25"], "25"),
    ("natural_possessive", "اسأل كم راتبك\nاحسب الراتب ناقص 845\nقل الناتج", ["1200"], "355"),
    ("this_reference", "اسأل كم عدد البيض\nاحسب هذا ناقص 4\nقل الناتج", ["22"], "18"),
    ("empty_calc_context", "اسأل كم الراتب ثم احسب ثم قل الناتج", ["1200دك"], "1200"),
    ("context_after_then_newline", "اسأل كم عدد البيض\nثم أخذت منه 4\nثم قل كم بقي", ["22"], "18"),
    ("arithmetic_precedence", "احسب 2 زائد 3 ضرب 4 ثم قل الناتج", [], "14"),
    ("arithmetic_parentheses", "احسب (2 زائد 3) ضرب 4\nقل الناتج", [], "20"),
    ("negative_expression", "احسب -5 زائد 2\nقل الناتج", [], "-3"),
    ("arabic_numeric_expression", "احسب ١٢ زائد ٣\nقل الناتج", [], "15"),
    ("persian_numeric_expression", "احسب ۱۲ زائد ۳\nقل الناتج", [], "15"),
    ("arabic_decimal_expression", "احسب ٢٫٥ زائد ١\nقل الناتج", [], "3.5"),
    ("comma_decimal_expression", "احسب 2,5 زائد 1\nقل الناتج", [], "3.5"),
    ("word_numbers", "احسب اثنين بخمسة\nقل الناتج", [], "10"),
    ("dialect_addition", "احسبلي خمس زايد ثلاث\nقول الناتج", [], "8"),
    ("story_subtract", "احسب عندي 10 وصرفت 3\nقل الناتج", [], "7"),
    ("story_all_steps", "احسب عندي 10 وصرفت 3 وزاد 2\nقل الناتج", [], "9"),
    ("story_same_operations", "احسب عندي 20 وصرفت 3 وصرفت 2\nقل الناتج", [], "15"),
    ("fraction", "احسب نصف 50\nقل الناتج", [], "25"),
    ("square_root", "احسب جذر 16\nقل الناتج", [], "4"),
    ("percent", "احسب 10% من 200\nقل الناتج", [], "20"),
    ("discount", "احسب خصم 10% على 200\nقل الناتج", [], "180"),
    ("currency_expression", "احسب 1200دك ناقص 845 دك\nقل الناتج", [], "355"),
    ("units_conversion", "احسب 2 كيلو إلى جرام\nقل الناتج", [], "2000"),
    ("decimal_conversion", "احسب 1.5 ساعة إلى دقيقة\nقل الناتج", [], "90"),
    ("list_sum", "السلة = [2، 4، 6]\nقل مجموع السلة", [], "12"),
    ("list_max", "السلة = [2، 4، 6]\nقل أكبر السلة", [], "6"),
    ("list_min", "السلة = [2، 4، 6]\nقل أصغر السلة", [], "2"),
    ("list_average", "السلة = [2، 4، 6]\nقل متوسط السلة", [], "4"),
    ("list_count_then", "السلة = [2، 4، 6]\nقل كم عدد السلة ثم احسب ثم قل الناتج", [], "3\n3"),
    ("empty_list_count", "السلة = []\nقل كم عدد السلة", [], "0"),
    ("legacy_print", 'اطبع("مرحبا")', [], "مرحبا"),
    ("legacy_assignment", "س = 7\nقل س", [], "7"),
    ("legacy_function", "دالة ضعف(س):\n    أرجع س * 2\nاطبع(ضعف(5))", [], "10"),
    ("legacy_loop", "لكل س في مدى(3):\n    اطبع(س)", [], "0\n1\n2"),
    ("legacy_repeat", 'كرر 3 مرات:\n    قل "هلا"', [], "هلا\nهلا\nهلا"),
    ("legacy_condition", 'س = 7\nإذا س أكبر_من 3:\n    قل "صح"', [], "صح"),
    ("legacy_list_append", "السلة = [1، 2]\nالسلة.أضف(3)\nقل مجموع السلة", [], "6"),
    ("natural_condition", "إذا(5 أكبر من 3) ثم قل(صح)", [], "صح"),
    ("boolean_false", "قل(3 أكبر من 5)", [], "خطأ"),
    ("quoted_then", 'قل "أولا ثم قل ثانيا"', [], "أولا ثم قل ثانيا"),
    ("single_quoted_then", "قل 'أولا ثم قل ثانيا'", [], "أولا ثم قل ثانيا"),
    ("guillemet_then", "قل «أولا ثم قل ثانيا»", [], "أولا ثم قل ثانيا"),
    ("escaped_quote_then", r'قل "قال \"مرحبا\" ثم قل وداعا"', [], 'قال "مرحبا" ثم قل وداعا'),
    ("then_in_prose", "قول اكل ثم نام", [], "اكل ثم نام"),
    ("then_in_comment", "احسب 2 زائد 3 # ثم قل 999\nقل الناتج", [], "5"),
    ("variable_not_command_prefix", "قلادة = 22\nاحسب قلادة ناقص 4\nقل الناتج", [], "18"),
    ("distinct_explicit_names", "المصروف = 3\nالمصروفات = 7\nاحسب المصروفات ناقص المصروف\nقل الناتج", [], "4"),
    ("same_program_repeat_deterministic", "احسب 50 ناقص 2 ضرب 4\nقل الناتج", [], "42"),
    ("root_full_expression", "احسب جذر 16 زائد 9 ثم قل الناتج", [], "13"),
    ("fraction_full_expression", "احسب نصف 50 زائد 10 ثم قل الناتج", [], "35"),
    ("arithmetic_power_associativity", "احسب 2 اس 3 اس 2 ثم قل الناتج", [], "512"),
    ("arithmetic_unary_power_precedence", "احسب -2 اس 2 ثم قل الناتج", [], "-4"),
    ("arithmetic_left_associative_subtraction", "احسب 20 ناقص 5 ناقص 2 ثم قل الناتج", [], "13"),
    ("subject_after_calculation", "اسأل كم عدد البيض ثم احسب البيض ثم أخذت منه 4 ثم قل البيض", ["22"], "18"),
    ("named_subject_change", "اسأل كم عدد البيض ثم اسأل كم عدد التفاح ثم أخذت من البيض 4 ثم قل البيض ثم قل التفاح", ["22", "5"], "18\n5"),
    ("literal_hash", 'قل "مرحبا # ثم قل وداعا"', [], "مرحبا # ثم قل وداعا"),
    ("price_story_compatibility", "احسب خمس بيضات وسعر البيضة دينارين ثم قل الناتج", [], "10"),
    ("full_currency_name", "اسأل كم الراتب ثم قل الراتب", ["1200 دينار كويتي"], "1200"),
    ("list_names_with_and", 'اسأل شنو الاسم\nقل الاسم', ["سعود وناصر"], "سعود وناصر"),
    ("same_subject_skipped_update", "اسأل كم عدد البيض\nإذا(1 يساوي 2) ثم أخذت منه 4\nقل كم بقي", ["22"], "22"),
    ("loop_context_update", "اسأل كم عدد البيض\nكرر 2 مرات:\n    أخذت منه 4\nقل كم بقي", ["22"], "14"),
    ("different_scale_same_unit", "احسب 2 كيلو زائد 500 جرام ثم قل الناتج", [], "2.5"),
    ("explicit_subject_after_branch", "اسأل كم عدد البيض\nإذا(1 يساوي 2) ثم اسأل كم عدد التفاح\nأخذت من البيض 4\nقل البيض", ["22"], "18"),
    ("diacritics_commands", "اِحسب ٥ زائد ٣ ثم قُل الناتج", [], "8"),
    ("word_number_teen", "احسب خمسة عشر ثم قل الناتج", [], "15"),
    ("word_number_scales", "اسأل كم العدد ثم قل العدد", ["خمسة آلاف ومئتين وثلاثة وعشرين"], "5223"),
    ("word_number_tens_conjunction", "احسب واحد وعشرين ثم قل الناتج", [], "21"),
    ("word_number_hundred_conjunction", "احسب مئة وخمسة ثم قل الناتج", [], "105"),
    ("word_number_explicit_sum", "احسب واحد و اثنين ثم قل الناتج", [], "3"),
]

ERROR_CASES = [
    ("no_reference", "أخذت منه 4", []),
    ("no_previous_result", "قل الناتج", []),
    ("no_previous_remainder", "قل كم بقي", []),
    ("two_numbers_no_operator", "احسب 5 6", []),
    ("unknown_calculation_word", "احسب 5 مجهول 6", []),
    ("missing_operand", "احسب 5 زائد", []),
    ("dangling_then", "احسب 5 زائد 2 ثم", []),
    ("empty_calculation", "احسب", []),
    ("incompatible_conversion", "احسب 2 كيلو إلى دقيقة", []),
    ("conversion_extra_tail", "احسب 2 كيلو إلى جرام كلام", []),
    ("unknown_numeric_unit", "اسأل كم الراتب\nقل الراتب", ["1200 شيءمجهول"]),
    ("number_answer_with_junk", "اسأل كم الراتب\nقل الراتب", ["1200 دينار كلام"]),
    ("two_numbers_answer", "اسأل كم الراتب\nقل الراتب", ["1200 845"]),
    ("empty_numeric_answer", "اسأل كم الراتب\nقل الراتب", [""]),
    ("text_numeric_answer", "اسأل كم الراتب\nقل الراتب", ["كلام"]),
    ("two_question_subjects", "اسأل كم الراتب و المصروف", []),
    ("two_question_subjects_attached_and", "اسأل كم الراتب والمصروف", []),
    ("percent_ignored_prefix", "احسب كلام 10% من 200", []),
    ("two_currency_units", "احسب 2 دينار زائد 3 ريال", []),
    ("incompatible_arithmetic_units", "احسب 2 كيلو زائد 3 دينار", []),
    ("price_ignored_suffix", "احسب 5 بسعر 2 كلام", []),
    ("sum_ignored_suffix", "احسب اجمع 5 و 2 كلام", []),
    ("conditional_subject_ambiguity", "اسأل كم عدد البيض\nإذا(1 يساوي 2) ثم اسأل كم عدد التفاح\nأخذت منه 4\nقل البيض", ["22"]),
    ("adjacent_word_digits_expression", "احسب واحد اثنين", []),
    ("adjacent_word_digits_answer", "اسأل كم العدد ثم قل العدد", ["واحد اثنين"]),
    ("adjacent_word_tens_expression", "احسب عشرين ثلاثين", []),
    ("adjacent_word_tens_answer", "اسأل كم العدد ثم قل العدد", ["عشرين ثلاثين"]),
    ("duplicate_word_tens_expression", "احسب عشرين عشرين", []),
    ("duplicate_word_tens_answer", "اسأل كم العدد ثم قل العدد", ["عشرين عشرين"]),
]


class LanguageRegressions(unittest.TestCase):
    def test_question_creates_subject_variable(self):
        _, env = execute("اسأل كم عدد البيض", ["22"])
        self.assertEqual(env.get("البيض"), 22)

    def test_spending_question_creates_concept(self):
        _, env = execute("اسأل كم صرفت", ["845دك"])
        self.assertEqual(env.get("المصروف"), 845)

    def test_calculation_never_uses_network_or_ai(self):
        with patch("socket.socket", side_effect=AssertionError("Network prohibited")), patch("urllib.request.urlopen", side_effect=AssertionError("Network prohibited")), patch.object(dad, "ارسم", side_effect=AssertionError("AI prohibited")):
            for _ in range(3):
                result, _ = execute("احسب 1200 ناقص 845 ثم قول الناتج")
                self.assertEqual(result, "355")

    def test_context_isolated_between_programs(self):
        execute("اسأل كم عدد البيض\nقل البيض", ["22"])
        with self.assertRaises(vnext.DadError):
            execute("أخذت منه 4")

    def test_file_save_open_existing_commands(self):
        with test_workspace() as folder, patch.dict(os.environ, {"DAD_OUT_DIR": folder, "DAD_SAFE_FILES": "1"}):
            output, _ = execute('احسب 2 زائد 3\nاحفظ الناتج في نتيجة.txt\nافتح نتيجة.txt\nقل المحتوى')
            self.assertEqual(Path(folder, "نتيجة.txt").read_text(encoding="utf-8"), "5")
            self.assertEqual(output.splitlines()[-1], "5")

    def test_stable_mode_ignores_experimental_rules(self):
        with test_workspace() as folder:
            rules = Path(folder, "rules.json")
            rules.write_text('{"aliases":{"زائد":"ناقص"},"ignore":[]}', encoding="utf-8")
            previous_cache = vnext._LEARNED_CACHE
            try:
                vnext._LEARNED_CACHE = None
                with patch.dict(os.environ, {"DAD_LEARNING_MODE": "stable", "DAD_LEARNED_RULES": str(rules)}):
                    output, _ = execute("احسب 5 زائد 3\nقل الناتج")
                    self.assertEqual(output, "8")
            finally:
                vnext._LEARNED_CACHE = previous_cache


def output_case(source, answers, expected):
    def test(self):
        actual, _ = execute(source, answers)
        self.assertEqual(actual, expected, msg=source)
    return test


def error_case(source, answers):
    def test(self):
        with self.assertRaises(vnext.DadError) as caught:
            execute(source, answers)
        message = caught.exception.arabic()
        self.assertRegex(message, r"[\u0600-\u06ff]")
        self.assertNotRegex(message, r"SyntaxError|Traceback|NameError|TypeError")
        self.assertLess(len(message), 500)
    return test


for name, source, answers, expected in CASES:
    setattr(LanguageRegressions, "test_" + name, output_case(source, answers, expected))
for name, source, answers in ERROR_CASES:
    setattr(LanguageRegressions, "test_error_" + name, error_case(source, answers))


class UserFacingErrors(unittest.TestCase):
    def check_run_error(self, source):
        with test_workspace() as folder:
            program = Path(folder, "برنامج.ضاد")
            program.write_text(source, encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with patch.dict(os.environ, {"DAD_OUT_DIR": folder}), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                try:
                    status = dad.run(program)
                except SystemExit as caught:
                    status = caught.code
            self.assertEqual(status, 1)
            message = stdout.getvalue() + stderr.getvalue()
            self.assertRegex(message, r"[\u0600-\u06ff]")
            self.assertNotRegex(message, r"SyntaxError|Traceback|NameError|TypeError|ZeroDivisionError|TokenError")

    def test_divide_by_zero(self):
        self.check_run_error("احسب 5 قسمة 0\nقل الناتج")

    def test_invalid_legacy_syntax(self):
        self.check_run_error("س = [")

    def test_undefined_legacy_name(self):
        self.check_run_error("اطبع(غير_معروف)")

    def test_invalid_operation(self):
        self.check_run_error("احسب 5 زائد")


if __name__ == "__main__":
    unittest.main(verbosity=2)
