# -*- coding: utf-8 -*-
"""界面冒烟测试：真实创建窗口，验证“156 → 二进制”是 8 行。

运行：python tests/test_gui_smoke.py
"""

from __future__ import annotations

import sys
import tkinter as tk
import unittest
from pathlib import Path

# 允许直接执行本文件时找到项目根目录
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui.main_window import ConverterApp  # noqa: E402


class GuiSmokeTest(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.app = ConverterApp()
        except tk.TclError as exc:  # 没有图形环境时跳过，而不是报错
            self.skipTest(f"当前环境无法创建窗口：{exc}")
        self.app.update()

    def tearDown(self) -> None:
        self.app.destroy()

    def test_156_to_binary_shows_eight_rows(self) -> None:
        self.app.source_var.set("10")
        self.app.target_var.set("2")
        self.app.number_var.set("156")
        self.app.start_demo()
        self.app.update()

        rows = self.app.step_table.tree.get_children()
        self.assertEqual(len(rows), 8)
        self.assertEqual(self.app.result_panel.value_var.get(), "")

        for _ in range(8):
            self.app.next_step()
        self.app.update()

        self.assertEqual(self.app.result_panel.value_var.get(), "10011100")
        self.assertIn("= 156", self.app.result_panel.verify_var.get())
        self.assertEqual(self.app.progress_var.get(), "演示完成：共 8 步")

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
