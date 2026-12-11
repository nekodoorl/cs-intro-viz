"""界面契约层测试：ui/ 依赖的名字和行为必须稳定。

这些用例模拟 ``ui/main_window.py`` 与 ``ui/widgets.py`` 的真实用法
（位置参数调用 convert、读 Conversion 的属性、读 Step 的 equation
和 remainder_digit），一旦契约被改坏，界面会在合并后直接打不开。
"""

import unittest

from core import converter
from core.converter import (
    BASE_NAMES,
    SUPPORTED_BASES,
    Conversion,
    ConversionError,
    Step,
    convert,
    convert_text,
    format_number,
    parse_number,
)


class TestConvertReturnsConversion(unittest.TestCase):
    """convert() 必须返回对象，而不是字符串。"""

    def test_returns_conversion_object(self):
        result = convert("156", 10, 2)
        self.assertIsInstance(result, Conversion)

    def test_digits_steps_verification(self):
        result = convert("156", 10, 2)
        self.assertEqual(result.digits, "10011100")
        self.assertEqual(len(result.steps), 8)
        self.assertIn("156", result.verification)
        self.assertTrue(result.verification.endswith("= 156"))

    def test_metadata(self):
        result = convert("156", 10, 2)
        self.assertEqual(result.decimal, 156)
        self.assertEqual(result.source_base, 10)
        self.assertEqual(result.target_base, 2)
        self.assertEqual(result.raw_input, "156")
        self.assertEqual(result.source_text, "156")

    def test_hex_input_with_prefix(self):
        result = convert("0xFF", 16, 2)
        self.assertEqual(result.digits, "11111111")

    def test_zero(self):
        result = convert("0", 10, 2)
        self.assertEqual(result.digits, "0")
        self.assertEqual(len(result.steps), 1)

    def test_invalid_input_raises(self):
        with self.assertRaises(ConversionError):
            convert("1G", 16, 2)


class TestStepObject(unittest.TestCase):
    """界面表格逐行读取 Step 的属性。"""

    def test_first_step_fields(self):
        step = convert("156", 10, 2).steps[0]
        self.assertIsInstance(step, Step)
        self.assertEqual(step.index, 1)
        self.assertEqual(step.equation, "156 ÷ 2 = 78")
        self.assertEqual(step.quotient, 78)
        self.assertEqual(step.remainder_digit, "0")
        self.assertTrue(step.note)

    def test_last_step_is_final(self):
        step = convert("156", 10, 2).steps[-1]
        self.assertEqual(step.quotient, 0)
        self.assertEqual(step.remainder_digit, "1")

    def test_remainder_digits_rebuild_the_result(self):
        result = convert("156", 10, 2)
        rebuilt = "".join(s.remainder_digit for s in reversed(result.steps))
        self.assertEqual(rebuilt, result.digits)

    def test_hex_digit_letter(self):
        result = convert("255", 10, 16)
        self.assertEqual(result.digits, "FF")
        self.assertEqual(result.steps[-1].remainder_digit, "F")

    def test_step_is_frozen(self):
        step = convert("10", 10, 2).steps[0]
        with self.assertRaises(Exception):
            step.index = 99  # type: ignore[misc]


class TestConstants(unittest.TestCase):
    """界面下拉框直接用这两个常量。"""

    def test_base_names(self):
        self.assertEqual(BASE_NAMES[2], "二进制")
        self.assertEqual(BASE_NAMES[8], "八进制")
        self.assertEqual(BASE_NAMES[10], "十进制")
        self.assertEqual(BASE_NAMES[16], "十六进制")

    def test_supported_bases(self):
        self.assertEqual(tuple(SUPPORTED_BASES), (2, 8, 10, 16))


class TestAliases(unittest.TestCase):
    """界面用的 parse_number / format_number 名字必须存在且行为一致。"""

    def test_format_number(self):
        self.assertEqual(format_number(156, 16), "9C")
        self.assertEqual(format_number(0, 2), "0")

    def test_parse_number_plain(self):
        self.assertEqual(parse_number("156", 10), 156)
        self.assertEqual(parse_number(" 10011100 ", 2), 156)

    def test_parse_number_prefix(self):
        self.assertEqual(parse_number("0xFF", 16), 255)
        self.assertEqual(parse_number("0b1010", 2), 10)
        self.assertEqual(parse_number("0o17", 8), 15)

    def test_parse_number_prefix_mismatch(self):
        with self.assertRaises(ConversionError):
            parse_number("0xFF", 2)

    def test_parse_number_prefix_only(self):
        with self.assertRaises(ConversionError):
            parse_number("0x", 16)

    def test_parse_number_spaces_and_underscores(self):
        self.assertEqual(parse_number("1 0011 100", 2), 156)
        self.assertEqual(parse_number("1001_1100", 2), 156)

    def test_convert_text_still_returns_string(self):
        self.assertIsInstance(convert_text("156", 10, 2), str)
        self.assertEqual(convert_text("156", 10, 2), "10011100")

    def test_parse_number_rejects_negative(self):
        with self.assertRaises(ConversionError):
            parse_number("-5", 10)


class TestExportsFromPackage(unittest.TestCase):
    """core 包也要导出这些名字，界面可能写 from core import convert。"""

    def test_package_level_names(self):
        for name in (
            "convert",
            "convert_text",
            "Conversion",
            "Step",
            "BASE_NAMES",
            "SUPPORTED_BASES",
            "parse_number",
            "format_number",
        ):
            self.assertTrue(hasattr(converter, name), f"core.converter 缺少 {name}")
        import core

        for name in (
            "convert",
            "convert_text",
            "Conversion",
            "Step",
            "BASE_NAMES",
            "SUPPORTED_BASES",
            "parse_number",
            "format_number",
        ):
            self.assertTrue(hasattr(core, name), f"core 缺少 {name}")


if __name__ == "__main__":
    unittest.main()
