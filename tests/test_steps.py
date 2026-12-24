"""core.steps 的单元测试：步骤文字与验算。"""

import io
import unittest
from contextlib import redirect_stdout

from core import steps
from core.converter import ConversionError


class TestDivisionSteps(unittest.TestCase):
    """十进制 → 其它进制的表格行。"""

    def test_row_count_and_index(self):
        rows = steps.build_division_steps(156, 2)
        self.assertEqual(len(rows), 8)
        self.assertEqual([row["index"] for row in rows], list(range(1, 9)))

    def test_first_row_matches_requirement_example(self):
        row = steps.build_division_steps(156, 2)[0]
        self.assertEqual(
            row,
            {
                "index": 1,
                "dividend": 156,
                "divisor": 2,
                "quotient": 78,
                "remainder": 0,
                "note": "156 ÷ 2 = 78 余 0，最低位是 0",
            },
        )

    def test_last_row_ends_the_division(self):
        note = steps.build_division_steps(156, 2)[-1]["note"]
        self.assertIn("商为 0", note)
        self.assertIn("除法结束", note)

    def test_hex_remainder_shows_letter(self):
        rows = steps.build_division_steps(10, 16)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["remainder"], 10)
        self.assertIn("余 10（A）", rows[0]["note"])

    def test_zero_input(self):
        rows = steps.build_division_steps(0, 2)
        self.assertEqual(len(rows), 1)
        self.assertIn("不需要做除法", rows[0]["note"])

    def test_invalid_base(self):
        with self.assertRaises(ConversionError):
            steps.build_division_steps(10, 1)


class TestExpansionSteps(unittest.TestCase):
    """其它进制 → 十进制的按位权展开。"""

    def test_binary_expansion(self):
        rows = steps.build_expansion_steps("10011100", 2)
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows[0]["term"], "1×2⁷")
        self.assertEqual(rows[0]["value"], 128)
        self.assertEqual(rows[-1]["term"], "0×2⁰")
        self.assertEqual(sum(row["value"] for row in rows), 156)

    def test_accepts_digit_list(self):
        rows = steps.build_expansion_steps(["1", "0", "0", "1", "1", "1", "0", "0"], 2)
        self.assertEqual(len(rows), 8)

    def test_invalid_digit(self):
        with self.assertRaises(ConversionError):
            steps.build_expansion_steps("1002", 2)

    def test_empty(self):
        with self.assertRaises(ConversionError):
            steps.build_expansion_steps("", 2)


class TestFormatExpansion(unittest.TestCase):
    def test_full_formula(self):
        rows = steps.build_expansion_steps("10011100", 2)
        self.assertEqual(
            steps.format_expansion(rows, 156),
            "1×2⁷ + 0×2⁶ + 0×2⁵ + 1×2⁴ + 1×2³ + 1×2² + 0×2¹ + 0×2⁰ = 156",
        )

    def test_empty_rows(self):
        self.assertEqual(steps.format_expansion([], 0), "= 0")


class TestSuperscript(unittest.TestCase):
    def test_single_and_multi_digit(self):
        self.assertEqual(steps.superscript(7), "⁷")
        self.assertEqual(steps.superscript(12), "¹²")
        self.assertEqual(steps.superscript(0), "⁰")

    def test_negative_rejected(self):
        with self.assertRaises(ConversionError):
            steps.superscript(-1)


class TestExplain(unittest.TestCase):
    """一次完整转换：步骤 + 结果 + 验算。"""

    def test_decimal_to_binary(self):
        report = steps.explain("156", 10, 2)
        self.assertEqual(report["result"], "10011100")
        self.assertEqual(len(report["steps"]), 8)
        self.assertEqual(report["expansion"], [])
        self.assertTrue(report["verification"]["ok"])

    def test_binary_to_decimal(self):
        report = steps.explain("10011100", 2, 10)
        self.assertEqual(report["result"], "156")
        self.assertEqual(report["steps"], [])
        self.assertEqual(len(report["expansion"]), 8)
        self.assertTrue(report["verification"]["ok"])
        self.assertIn("156", report["verification"]["text"])

    def test_binary_to_hex_shows_both_halves(self):
        report = steps.explain("11111111", 2, 16)
        self.assertEqual(report["result"], "FF")
        self.assertEqual(len(report["expansion"]), 8)
        self.assertEqual(len(report["steps"]), 2)
        self.assertTrue(report["verification"]["ok"])

    def test_zero(self):
        report = steps.explain("0", 10, 2)
        self.assertEqual(report["result"], "0")
        self.assertTrue(report["verification"]["ok"])

    def test_invalid_input_raises(self):
        with self.assertRaises(ConversionError):
            steps.explain("2", 2, 10)
        with self.assertRaises(ConversionError):
            steps.explain("", 10, 2)


class TestCommandLine(unittest.TestCase):
    """M2 验收：命令行能演示一次完整转换。"""

    def test_demo_outputs_result(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = steps.main(["156", "10", "2"])
        output = buffer.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("10011100", output)
        self.assertIn("验算结论：通过", output)

    def test_reverse_demo(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = steps.main(["10011100", "2", "10"])
        self.assertEqual(code, 0)
        self.assertIn("156", buffer.getvalue())

    def test_invalid_input_returns_one(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = steps.main(["1G", "16", "2"])
        self.assertEqual(code, 1)
        self.assertIn("输入有误", buffer.getvalue())

    def test_usage_on_wrong_arguments(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = steps.main([])
        self.assertEqual(code, 2)
        self.assertIn("用法", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
