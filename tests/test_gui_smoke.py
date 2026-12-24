# -*- coding: utf-8 -*-
"""界面冒烟测试（成员 C）：真实创建窗口，验证与 core 联调后的关键流程。

运行：python -m unittest tests.test_gui_smoke -v
"""

from __future__ import annotations

import tkinter as tk
import unittest

from ui.main_window import ConverterApp


class GuiSmokeTest(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.app = ConverterApp()
        except tk.TclError as exc:  # 没有图形环境时跳过，而不是报错
            self.skipTest(f"当前环境无法创建窗口：{exc}")
        self.app.update()

    def tearDown(self) -> None:
        self.app.destroy()

    def _run_to_end(self) -> None:
        for _ in range(len(self.app.step_table.tree.get_children())):
            self.app.next_step()
        self.app.update()

    # ------------------------------------------------------------ 正向：除基取余
    def test_156_to_binary_shows_eight_steps(self) -> None:
        self.app.source_var.set("10")
        self.app.target_var.set("2")
        self.app.number_var.set("156")
        self.app.start_demo()
        self.app.update()

        tree = self.app.step_table.tree
        rows = tree.get_children()
        self.assertEqual(len(rows), 8)
        self.assertIn("除基取余", self.app.step_frame.cget("text"))

        first = tree.item(rows[0], "values")
        self.assertEqual(first[0], "1")
        self.assertEqual(first[1], "156 ÷ 2 = 78 余 0")
        self.assertEqual(first[2], "78")
        self.assertEqual(first[3], "0")
        self.assertTrue(first[4])

        # 演示没走完时，结果区不应该提前显示答案
        self.assertEqual(self.app.result_panel.value_var.get(), "")

        self._run_to_end()
        self.assertEqual(self.app.result_panel.value_var.get(), "10011100")
        verify_text = self.app.result_panel.verify_var.get()
        self.assertIn("= 156", verify_text)
        self.assertIn("✓", verify_text)
        self.assertEqual(self.app.progress_var.get(), "演示完成：共 8 步")
        self.assertEqual(str(self.app.next_button.cget("state")), "disabled")
        self.assertEqual(str(self.app.prev_button.cget("state")), "normal")

    def test_hex_to_binary_shows_hex_remainder_digits(self) -> None:
        self.app.source_var.set("10")
        self.app.target_var.set("16")
        self.app.number_var.set("255")
        self.app.start_demo()
        self.app.update()
        rows = self.app.step_table.tree.get_children()
        values = [self.app.step_table.tree.item(row, "values")[3] for row in rows]
        self.assertEqual(values, ["F", "F"])
        self._run_to_end()
        self.assertEqual(self.app.result_panel.value_var.get(), "FF")

    # ------------------------------------------------------------ 反向：按位权展开
    def test_binary_to_decimal_uses_expansion_steps(self) -> None:
        self.app.source_var.set("2")
        self.app.target_var.set("10")
        self.app.number_var.set("10011100")
        self.app.start_demo()
        self.app.update()

        tree = self.app.step_table.tree
        rows = tree.get_children()
        self.assertEqual(len(rows), 8)
        self.assertIn("按位权展开", self.app.step_frame.cget("text"))
        first = tree.item(rows[0], "values")
        self.assertEqual(first[1], "1×2⁷ = 128")
        self.assertEqual(first[2], "—")
        self.assertEqual(first[3], "—")

        self._run_to_end()
        self.assertEqual(self.app.result_panel.value_var.get(), "156")
        verify_text = self.app.result_panel.verify_var.get()
        self.assertIn("1×2⁷", verify_text)
        self.assertIn("= 156", verify_text)

    # ------------------------------------------------------------ 实时校验 / 清空
    def test_invalid_input_disables_start_button(self) -> None:
        self.app.source_var.set("16")
        self.app.target_var.set("2")
        self.app.number_var.set("1G")
        self.app.update()
        self.assertEqual(str(self.app.start_button.cget("state")), "disabled")
        self.assertIn("G", self.app.hint_var.get())

        self.app.number_var.set("FF")
        self.app.update()
        self.assertEqual(str(self.app.start_button.cget("state")), "normal")
        self.assertTrue(self.app.hint_var.get().startswith("提示"))

        self.app.number_var.set("")
        self.app.update()
        self.assertEqual(str(self.app.start_button.cget("state")), "disabled")

    def test_switching_base_clears_previous_result(self) -> None:
        self.app.number_var.set("156")
        self.app.start_demo()
        self.app.next_step()
        self.app.update()
        self.assertTrue(self.app.step_table.tree.get_children())

        self.app.target_var.set("8")
        self.app._on_base_changed()  # 等价于在下拉框里选了 8
        self.app.update()
        self.assertEqual(len(self.app.step_table.tree.get_children()), 0)
        self.assertEqual(self.app.result_panel.value_var.get(), "")
        self.assertEqual(self.app.progress_var.get(), "步骤 0 / 0")
        self.assertEqual(str(self.app.start_button.cget("state")), "normal")
        self.assertEqual(str(self.app.next_button.cget("state")), "disabled")

    # ------------------------------------------------------------ 复制 / 重置
    def test_copy_result_puts_steps_on_clipboard(self) -> None:
        self.app.number_var.set("156")
        self.app.start_demo()
        self._run_to_end()
        self.app.copy_result()
        self.app.update()
        text = self.app.clipboard_get()
        self.assertIn("156 ÷ 2 = 78 余 0", text)
        self.assertIn("结果：10011100", text)
        self.assertIn("验算：", text)

    def test_reset_clears_table(self) -> None:
        self.app.number_var.set("156")
        self.app.start_demo()
        self.app.next_step()
        self.app.reset()
        self.app.update()
        self.assertEqual(len(self.app.step_table.tree.get_children()), 0)
        self.assertEqual(self.app.progress_var.get(), "步骤 0 / 0")
        self.assertEqual(self.app.result_panel.value_var.get(), "")


if __name__ == "__main__":
    unittest.main()
