"""core.converter 的单元测试：算法本身是否正确。"""

import unittest

from core import converter
from core.converter import ConversionError


class TestToBase(unittest.TestCase):
    """十进制 → 其它进制。"""

    def test_decimal_to_binary(self):
        self.assertEqual(converter.to_base(156, 2), "10011100")

    def test_decimal_to_octal(self):
        self.assertEqual(converter.to_base(156, 8), "234")

    def test_decimal_to_hex(self):
        self.assertEqual(converter.to_base(156, 16), "9C")

    def test_hex_uses_uppercase(self):
        self.assertEqual(converter.to_base(255, 16), "FF")
        self.assertEqual(converter.to_base(4095, 16), "FFF")

    def test_zero(self):
        self.assertEqual(converter.to_base(0, 2), "0")
        self.assertEqual(converter.to_base(0, 16), "0")

    def test_one(self):
        self.assertEqual(converter.to_base(1, 2), "1")

    def test_same_base_is_identity(self):
        self.assertEqual(converter.to_base(2026, 10), "2026")


class TestFromBase(unittest.TestCase):
    """其它进制 → 十进制。"""

    def test_binary_to_decimal(self):
        self.assertEqual(converter.from_base("10011100", 2), 156)

    def test_octal_to_decimal(self):
        self.assertEqual(converter.from_base("234", 8), 156)

    def test_hex_to_decimal(self):
        self.assertEqual(converter.from_base("9C", 16), 156)

    def test_lowercase_hex(self):
        self.assertEqual(converter.from_base("9c", 16), 156)

    def test_surrounding_spaces_are_ignored(self):
        self.assertEqual(converter.from_base("  10011100  ", 2), 156)

    def test_leading_zeros(self):
        self.assertEqual(converter.from_base("0010011100", 2), 156)


class TestRoundTrip(unittest.TestCase):
    """任意进制互转再转回来，值必须不变。"""

    def test_all_bases_two_to_sixteen(self):
        for base in range(converter.MIN_BASE, converter.MAX_BASE + 1):
            for value in range(0, 301):
                text = converter.to_base(value, base)
                self.assertEqual(
                    converter.from_base(text, base),
                    value,
                    f"{value} 在 {base} 进制下往返失败：{text}",
                )

    def test_convert_text_through_hex(self):
        for value in (0, 1, 15, 16, 156, 255, 4096):
            hex_text = converter.convert_text(str(value), 10, 16)
            self.assertEqual(
                converter.convert_text(hex_text, 16, 2), converter.to_base(value, 2)
            )


class TestDigitsOf(unittest.TestCase):
    def test_most_significant_first(self):
        self.assertEqual(
            converter.digits_of(156, 2), ["1", "0", "0", "1", "1", "1", "0", "0"]
        )

    def test_zero(self):
        self.assertEqual(converter.digits_of(0, 8), ["0"])


class TestDivisionSteps(unittest.TestCase):
    """除基取余的中间数据。"""

    def test_156_in_binary_has_eight_rows(self):
        steps = converter.division_steps(156, 2)
        self.assertEqual(len(steps), 8)

    def test_first_step(self):
        self.assertEqual(converter.division_steps(156, 2)[0], (156, 78, 0))

    def test_last_step(self):
        self.assertEqual(converter.division_steps(156, 2)[-1], (1, 0, 1))

    def test_remainders_reversed_make_the_result(self):
        steps = converter.division_steps(156, 2)
        remainders = "".join(str(row[2]) for row in reversed(steps))
        self.assertEqual(remainders, "10011100")

    def test_zero_has_single_row(self):
        self.assertEqual(converter.division_steps(0, 5), [(0, 0, 0)])


class TestInvalidInput(unittest.TestCase):
    """非法输入必须抛 ConversionError，不能静默算错。"""

    def test_base_too_small(self):
        with self.assertRaises(ConversionError):
            converter.to_base(10, 1)

    def test_base_too_large(self):
        with self.assertRaises(ConversionError):
            converter.to_base(10, 17)

    def test_base_must_be_int(self):
        for bad_base in (True, 2.0, "2", None):
            with self.assertRaises(ConversionError, msg=f"进制 {bad_base!r} 应当被拒绝"):
                converter.check_base(bad_base)

    def test_negative_value(self):
        with self.assertRaises(ConversionError):
            converter.to_base(-1, 2)

    def test_value_must_be_int(self):
        for bad_value in (True, 1.5, "10", None):
            with self.assertRaises(ConversionError, msg=f"数值 {bad_value!r} 应当被拒绝"):
                converter.check_value(bad_value)

    def test_empty_input(self):
        for empty in ("", "   ", None):
            with self.assertRaises(ConversionError):
                converter.parse_value(empty, 10)

    def test_signed_input(self):
        for signed in ("-5", "+5"):
            with self.assertRaises(ConversionError):
                converter.parse_value(signed, 10)

    def test_digit_out_of_range(self):
        with self.assertRaises(ConversionError):
            converter.parse_value("12", 2)

    def test_letter_out_of_range(self):
        with self.assertRaises(ConversionError):
            converter.parse_value("1G", 16)

    def test_decimal_point(self):
        with self.assertRaises(ConversionError):
            converter.parse_value("1.5", 10)

    def test_error_is_value_error(self):
        self.assertTrue(issubclass(ConversionError, ValueError))


class TestValidate(unittest.TestCase):
    """界面层用 validate() 决定按钮是否可点。"""

    def test_valid_returns_none(self):
        self.assertIsNone(converter.validate("156", 10))
        self.assertIsNone(converter.validate("9C", 16))

    def test_invalid_returns_message(self):
        message = converter.validate("1G", 16)
        self.assertIsInstance(message, str)
        self.assertIn("G", message)


if __name__ == "__main__":
    unittest.main()
