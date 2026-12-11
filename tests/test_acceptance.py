"""需求文档「八、验收标准」对应的验收测试。

前面两个测试文件关注「每个函数对不对」，这个文件关注「老师验收时看的
那几条过不过」，所以用例名字直接照抄验收标准的措辞，方便对照检查表。
"""

import unittest

from core import converter, steps
from core.converter import ConversionError


class TestAcceptance(unittest.TestCase):
    """逐条覆盖需求文档第八节的验收标准。"""

    def test_1_decimal_156_to_binary_is_10011100_with_8_steps(self):
        """输入 156、目标进制 2，输出 10011100，步骤共 8 行。"""

        report = steps.explain("156", 10, 2)
        self.assertEqual(report["result"], "10011100")
        self.assertEqual(len(report["steps"]), 8)

    def test_2_reverse_binary_to_decimal(self):
        """反向转换 10011100 → 156 正确。"""

        report = steps.explain("10011100", 2, 10)
        self.assertEqual(report["result"], "156")
        self.assertEqual(report["decimal_value"], 156)

    def test_3_invalid_input_raises_instead_of_crashing(self):
        """非法输入（字母、负数、空）有提示且不崩溃。"""

        cases = [
            ("1G", 16),      # 16 进制里没有 G
            ("12", 2),       # 2 进制里没有 2
            ("abc", 10),     # 10 进制里没有字母
            ("-5", 10),      # 负数不在范围内
            ("1.5", 10),     # 小数不在范围内
            ("", 10),        # 空输入
            ("   ", 10),     # 只有空格
            (None, 10),      # 没有输入
        ]
        for text, base in cases:
            with self.subTest(text=text, base=base):
                with self.assertRaises(ConversionError):
                    converter.parse_value(text, base)

    def test_4_verification_result_is_correct(self):
        """验算结果与实际一致。"""

        for value, base in ((156, 2), (255, 16), (2026, 8), (7, 2)):
            with self.subTest(value=value, base=base):
                report = steps.explain(str(value), 10, base)
                self.assertTrue(report["verification"]["ok"])
                self.assertEqual(
                    sum(row["value"] for row in report["verification"]["rows"]),
                    value,
                )

    def test_5_any_base_between_2_and_16_can_convert(self):
        """选做 6：任意进制互转（2–16）。"""

        for src in range(2, 17):
            for dst in range(2, 17):
                with self.subTest(src=src, dst=dst):
                    source_text = converter.to_base(300, src)
                    self.assertEqual(converter.convert_text(source_text, src, dst),
                                     converter.to_base(300, dst))

    def test_6_first_and_last_step_texts_support_ui_buttons(self):
        """首尾步骤的信息足够界面判断「上一步/下一步」是否置灰。"""

        rows = steps.build_division_steps(156, 2)
        self.assertEqual(rows[0]["index"], 1)
        self.assertEqual(rows[-1]["index"], len(rows))
        # 最后一行的商一定是 0，界面上「下一步」到这里就该置灰
        self.assertEqual(rows[-1]["quotient"], 0)

    def test_7_result_only_uses_standard_library(self):
        """只装 Python 的电脑上能运行：core 不依赖第三方库。"""

        import ast

        from pathlib import Path

        core_dir = Path(__file__).resolve().parent.parent / "core"
        allowed = {
            "sys",
            "__future__",
            "typing",
            "dataclasses",
            "converter",
            "steps",
            "core",
        }
        for path in core_dir.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertIn(alias.name.split(".")[0], allowed,
                                      f"{path.name} 引入了非标准库：{alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertIn(node.module.split(".")[0], allowed,
                                  f"{path.name} 引入了非标准库：{node.module}")


if __name__ == "__main__":
    unittest.main()
