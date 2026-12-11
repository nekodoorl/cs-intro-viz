# -*- coding: utf-8 -*-
"""主窗口：界面布局与交互流程。

这里只负责“界面怎么动”，所有进制计算都委托给 core.converter，
界面层不重复实现任何算法。
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from core.converter import Conversion, ConversionError, convert
from ui.widgets import ResultPanel, StepTable, apply_theme

# 自动播放时每步的间隔（毫秒）
PLAY_INTERVAL_MS = 800

# 下拉框可选的进制
BASE_CHOICES = ("2", "8", "10", "16")

# 自动播放按钮在“播放/暂停”两种状态的文字
PLAY_TEXT = "▶ 自动播放"
PAUSE_TEXT = "■ 暂停"


class ConverterApp(tk.Tk):
    """进制转换步骤演示器主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.title("进制转换步骤演示器")
        self.geometry("800x600")
        self.minsize(760, 560)

        # ---- 运行状态 ----
        self._conversion: Conversion | None = None  # 当前转换结果
        self._current: int = -1                      # 当前高亮到第几步（下标，-1 表示未开始）
        self._play_job: str | None = None            # after() 定时器 id

        # ---- 输入区变量 ----
        self.source_var = tk.StringVar(value="10")   # 源进制
        self.target_var = tk.StringVar(value="2")    # 目标进制
        self.number_var = tk.StringVar(value="156")  # 要转换的数字
        # ---- 控制区进度文字 ----
        self.progress_var = tk.StringVar(value="步骤 0 / 0")

        apply_theme(self)
        self._build_ui()
        self._sync_controls()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ 布局
    def _build_ui(self) -> None:
        """按“输入区 → 步骤区 → 控制区 → 结果区”从上到下排四块。"""
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)  # 步骤区吃掉窗口剩余高度

        self._build_input_area()
        self._build_step_area()
        self._build_control_area()
        self._build_result_area()

    def _build_input_area(self) -> None:
        """① 输入区：源进制、目标进制、数字输入框、开始按钮。"""
        frame = ttk.LabelFrame(self, text="① 输入区", padding=(12, 6))
        frame.grid(row=0, column=0, sticky="ew", padx=14, pady=(8, 4))
        # 让数字输入框所在的列随窗口拉伸
        frame.columnconfigure(5, weight=1)

        # “源进制”标签
        ttk.Label(frame, text="源进制：").grid(row=0, column=0, sticky="w")
        # 源进制下拉框：只读，只能选 2/8/10/16
        self.source_box = ttk.Combobox(
            frame,
            textvariable=self.source_var,
            values=BASE_CHOICES,
            state="readonly",
            width=5,
        )
        self.source_box.grid(row=0, column=1, padx=(4, 16))

        # “目标进制”标签
        ttk.Label(frame, text="目标进制：").grid(row=0, column=2, sticky="w")
        # 目标进制下拉框
        self.target_box = ttk.Combobox(
            frame,
            textvariable=self.target_var,
            values=BASE_CHOICES,
            state="readonly",
            width=5,
        )
        self.target_box.grid(row=0, column=3, padx=(4, 16))

        # “数字”标签
        ttk.Label(frame, text="数字：").grid(row=0, column=4, sticky="w")
        # 数字输入框：回车等价于点击“开始演示”
        self.number_entry = ttk.Entry(frame, textvariable=self.number_var, width=24)
        self.number_entry.grid(row=0, column=5, sticky="ew", padx=(4, 12))
        self.number_entry.bind("<Return>", lambda _event: self.start_demo())

        # “开始演示”按钮
        self.start_button = ttk.Button(
            frame,
            text="开始演示",
            width=10,
            command=self.start_demo,
        )
        self.start_button.grid(row=0, column=6, sticky="e")

        # 操作提示文字（灰色小字，限制宽度以便窗口变窄时自动换行）
        ttk.Label(
            frame,
            text="提示：选好源进制与目标进制后点「开始演示」，再用「下一步」逐行查看除基取余过程。",
            style="Muted.TLabel",
            wraplength=720,
        ).grid(row=1, column=0, columnspan=7, sticky="w", pady=(6, 0))

    def _build_step_area(self) -> None:
        """② 步骤区：五列表格，随窗口拉伸。"""
        frame = ttk.LabelFrame(self, text="② 步骤区（除基取余）", padding=(10, 5))
        frame.grid(row=1, column=0, sticky="nsew", padx=14, pady=4)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        # 步骤表格控件（见 ui/widgets.py）
        self.step_table = StepTable(frame)
        self.step_table.grid(row=0, column=0, sticky="nsew")

    def _build_control_area(self) -> None:
        """③ 控制区：上一步、下一步、自动播放、重置。"""
        frame = ttk.LabelFrame(self, text="③ 控制区", padding=(12, 4))
        frame.grid(row=2, column=0, sticky="ew", padx=14, pady=4)
        frame.columnconfigure(4, weight=1)

        # “上一步”按钮：回退一行
        self.prev_button = ttk.Button(
            frame,
            text="← 上一步",
            command=self._on_prev_click,
            width=10,
        )
        self.prev_button.grid(row=0, column=0, padx=(0, 8))

        # “下一步”按钮：高亮下一行
        self.next_button = ttk.Button(
            frame,
            text="下一步 →",
            command=self._on_next_click,
            width=10,
        )
        self.next_button.grid(row=0, column=1, padx=(0, 8))

        # “自动播放”按钮：每 800ms 前进一行，再点一次暂停
        self.play_button = ttk.Button(
            frame,
            text=PLAY_TEXT,
            command=self.toggle_play,
            width=12,
        )
        self.play_button.grid(row=0, column=2, padx=(0, 8))

        # “重置”按钮：清空表格与结果，回到初始状态
        self.reset_button = ttk.Button(
            frame,
            text="重置",
            command=self.reset,
            width=8,
        )
        self.reset_button.grid(row=0, column=3)

        # 进度文字：步骤 3 / 8
        self.progress_label = ttk.Label(
            frame,
            textvariable=self.progress_var,
            style="Muted.TLabel",
        )
        self.progress_label.grid(row=0, column=5, sticky="e")

    def _build_result_area(self) -> None:
        """④ 结果区：转换摘要、最终结果、验算式。"""
        # 结果区控件（见 ui/widgets.py），同样随窗口拉伸
        self.result_panel = ResultPanel(self)
        self.result_panel.grid(row=3, column=0, sticky="ew", padx=14, pady=(4, 8))

    # ------------------------------------------------------------------ 交互
    def start_demo(self) -> None:
        """读取输入 → 调用 core 计算 → 一次性把全部步骤填进表格。"""
        self._stop_play()
        try:
            conversion = convert(
                self.number_var.get(),
                int(self.source_var.get()),
                int(self.target_var.get()),
            )
        except ConversionError as exc:
            # 输入不合法：弹窗提示，不改变当前演示内容
            messagebox.showerror("输入有误", str(exc), parent=self)
            return

        self._conversion = conversion
        self._current = -1

        # 先把全部步骤写进表格，再由“下一步”逐行高亮
        rows = [
            (
                str(step.index),
                step.equation,
                str(step.quotient),
                step.remainder_digit,
                step.note,
            )
            for step in conversion.steps
        ]
        self.step_table.set_rows(rows)
        self.step_table.highlight(None)

        self._update_progress()
        self._refresh_message()
        self._sync_controls()

    def next_step(self) -> None:
        """高亮下一行；走完最后一步后显示结果与验算式。"""
        if self._conversion is None:
            return
        total = len(self._conversion.steps)
        if self._current >= total - 1:
            return

        self._current += 1
        self.step_table.highlight(self._conversion.steps[self._current].index)
        self._update_progress()

        if self._current >= total - 1:
            self._finish()
        else:
            self._refresh_message()
        self._sync_controls()

    def prev_step(self) -> None:
        """回退一行；退到第一行之前则取消高亮。"""
        if self._conversion is None or self._current < 0:
            return

        self._current -= 1
        index = self._conversion.steps[self._current].index if self._current >= 0 else None
        self.step_table.highlight(index)
        self._update_progress()
        # 回退后隐藏之前的结果，避免提前“剧透”
        self._refresh_message()
        self._sync_controls()

    def toggle_play(self) -> None:
        """自动播放/暂停：每 800ms 前进一步。"""
        if self._play_job is not None:
            self._stop_play()
            self._sync_controls()
            return
        if self._conversion is None:
            return

        total = len(self._conversion.steps)
        if self._current >= total - 1:
            # 已经演示完，再点播放则从头重放
            self._current = -1
            self.step_table.highlight(None)
            self._refresh_message()
            self._update_progress()

        self.play_button.configure(text=PAUSE_TEXT)
        self._sync_controls()
        self._schedule_tick()

    def reset(self) -> None:
        """清空表格与结果，回到初始状态（保留已输入的进制和数字）。"""
        self._stop_play()
        self._conversion = None
        self._current = -1
        self.step_table.clear()
        self.step_table.highlight(None)
        self.progress_var.set("步骤 0 / 0")
        self._refresh_message()
        self._sync_controls()
        # 聚焦并全选数字，方便直接重新输入
        self.number_entry.focus_set()
        self.number_entry.selection_range(0, "end")

    # ------------------------------------------------------------------ 内部
    def _on_next_click(self) -> None:
        """手动点“下一步”：若正在自动播放，先暂停。"""
        self._stop_play()
        self.next_step()
        self._sync_controls()

    def _on_prev_click(self) -> None:
        """手动点“上一步”：若正在自动播放，先暂停。"""
        self._stop_play()
        self.prev_step()
        self._sync_controls()

    def _schedule_tick(self) -> None:
        """安排下一次自动播放。"""
        self._play_job = self.after(PLAY_INTERVAL_MS, self._on_tick)

    def _on_tick(self) -> None:
        """自动播放的一次心跳。"""
        self._play_job = None
        if self._conversion is None:
            return

        total = len(self._conversion.steps)
        if self._current >= total - 1:
            self._stop_play()
            return

        self.next_step()
        if self._current < total - 1:
            self._schedule_tick()
        else:
            self._stop_play()

    def _stop_play(self) -> None:
        """取消定时器并恢复按钮文字。"""
        if self._play_job is not None:
            self.after_cancel(self._play_job)
            self._play_job = None
        if hasattr(self, "play_button"):
            self.play_button.configure(text=PLAY_TEXT)

    def _finish(self) -> None:
        """最后一步结束：展示最终结果与验算式。"""
        self._stop_play()
        if self._conversion is None:
            return
        self.result_panel.show_result(self._conversion)
        self.progress_var.set(f"演示完成：共 {len(self._conversion.steps)} 步")

    def _update_progress(self) -> None:
        """刷新“步骤 x / y”文字。"""
        total = len(self._conversion.steps) if self._conversion else 0
        current = max(self._current + 1, 0)
        self.progress_var.set(f"步骤 {current} / {total}")

    def _refresh_message(self) -> None:
        """演示未完成时，在结果区显示当前进度提示。"""
        if self._conversion is None:
            self.result_panel.set_message("点击「开始演示」，这里会显示最终结果与验算式")
            return
        total = len(self._conversion.steps)
        if self._current < 0:
            self.result_panel.set_message(
                f"共 {total} 步：点击「下一步」逐行查看，或使用「自动播放」"
            )
        else:
            self.result_panel.set_message(
                f"演示中：已完成第 {self._current + 1} / {total} 步",
                badge="结果将在演示完成后显示",
            )

    def _sync_controls(self) -> None:
        """根据当前进度启用/禁用按钮。"""
        started = self._conversion is not None
        total = len(self._conversion.steps) if started else 0
        finished = started and self._current >= total - 1

        # 上一步：至少已高亮一行才可用
        self.prev_button.configure(
            state="normal" if started and self._current >= 0 else "disabled"
        )
        # 下一步：没走完最后一步时可用
        self.next_button.configure(
            state="normal" if started and not finished else "disabled"
        )
        # 自动播放：有结果就能用
        self.play_button.configure(state="normal" if started else "disabled")

    def _on_close(self) -> None:
        """关闭窗口前先停掉定时器。"""
        self._stop_play()
        self.destroy()


def main() -> None:
    """入口函数：创建窗口并进入事件循环。"""
    app = ConverterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
