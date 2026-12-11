# -*- coding: utf-8 -*-
"""核心算法单元测试（unittest，无需图形环境）。

运行：python -m unittest discover -s tests -v
"""

from __future__ import annotations

import unittest

from core.converter import ConversionError, convert, format_number, parse_number


class Convert156ToBinaryTest(unittest.TestCase):
    """题目要求的验收用例：156 → 二进制。"""

    def setUp(self) -> None:
        self.result = convert("156", 10, 2)

    def test_step_count_is_eight(self) -> None:
        self.assertEqual(len(self.result.steps), 8)

    def test_first_step(self) -> None:
        step = self.result.steps[0]
        self.assertEqual(
            (step.dividend, step.divisor, step.quotient, step.remainder),
            (156, 2, 78, 0),
        )
        self.assertEqual(step.equation, "156 ÷ 2 = 78")

    def test_last_step(self) -> None:
        step = self.result.steps[-1]
        self.assertEqual((step.dividend, step.quotient, step.remainder), (1, 0, 1))

    def test_digits(self) -> None:
        self.assertEqual(self.result.digits, "10011100")

    def test_remainders_are_digits_reversed(self) -> None:
        digits = "".join(step.remainder_digit for step in reversed(self.result.steps))
        self.assertEqual(digits, "10011100")

    def test_verification(self) -> None:
        self.assertEqual(
            self.result.verification,
            "1×2^7 + 0×2^6 + 0×2^5 + 1×2^4 + 1×2^3 + 1×2^2 + 0×2^1 + 0×2^0 = 156",
        )


class OtherBasesTest(unittest.TestCase):
    """其他进制与边界情况。"""

    def test_decimal_to_hex(self) -> None:
        result = convert("255", 10, 16)
        self.assertEqual(result.digits, "FF")
        self.assertEqual(result.steps[-1].remainder_digit, "F")

    def test_hex_to_binary(self) -> None:
        result = convert("0xFF", 16, 2)
        self.assertEqual(result.decimal, 255)
        self.assertEqual(result.digits, "11111111")

    def test_decimal_to_octal(self) -> None:
        self.assertEqual(convert("156", 10, 8).digits, "234")

    def test_single_digit(self) -> None:
        result = convert("5", 10, 8)
        self.assertEqual(result.digits, "5")
        self.assertEqual(len(result.steps), 1)

    def test_zero(self) -> None:
        result = convert("0", 10, 2)
        self.assertEqual(result.digits, "0")
        self.assertEqual(len(result.steps), 1)
        self.assertEqual(result.steps[0].equation, "0 ÷ 2 = 0")
        self.assertEqual(result.verification, "0 = 0")

    def test_invalid_inputs(self) -> None:
        for text, source, target in (
            ("", 10, 2),
            ("   ", 10, 2),
            ("2", 2, 10),       # 二进制没有数字 2
            ("G", 16, 2),       # 十六进制没有 G
            ("-5", 10, 2),      # 不支持负数
            ("0x10", 10, 2),    # 前缀与源进制不符
            ("1", 10, 3),       # 不支持的进制
            ("0b", 2, 10),      # 只有前缀
        ):
            with self.subTest(text=text, source=source, target=target):
                with self.assertRaises(ConversionError):
                    convert(text, source, target)


class FormatParseTest(unittest.TestCase):
    """解析与格式化互相验证。"""

    def test_roundtrip(self) -> None:
        for base in (2, 8, 10, 16):
            with self.subTest(base=base):
                text = format_number(2026, base)
                self.assertEqual(parse_number(text, base), 2026)

    def test_parse_prefix_and_spaces(self) -> None:
        self.assertEqual(parse_number(" 0b1010 ", 2), 10)
        self.assertEqual(parse_number("0o17", 8), 15)
        self.assertEqual(parse_number("0xFF", 16), 255)

    def test_uppercase_hex(self) -> None:
        self.assertEqual(convert("ff", 16, 10).decimal, 255)


if __name__ == "__main__":
    unittest.main()
