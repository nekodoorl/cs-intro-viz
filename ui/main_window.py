# -*- coding: utf-8 -*-
"""主窗口：界面布局与交互流程。

界面只负责展示和响应点击：输入解析、步骤生成、验算全部委托给 core。
- 十进制 → 其他进制：显示 core.steps 的「除基取余」步骤
- 其他进制 → 十进制：显示 core.steps 的「按位权展开」步骤
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from core import steps as core_steps
from core.converter import (
    BASE_NAMES,
    DIGITS,
    SUPPORTED_BASES,
    ConversionError,
    format_number,
    parse_number,
)

from ui.widgets import ResultPanel, StepTable, apply_theme

# 自动播放时每步的间隔（毫秒）
PLAY_INTERVAL_MS = 800

# 下拉框可选的进制（与核心层的界面契约保持一致）
BASE_CHOICES = tuple(str(base) for base in SUPPORTED_BASES)

# 自动播放按钮在“播放/暂停”两种状态的文字
PLAY_TEXT = "▶ 自动播放"
PAUSE_TEXT = "■ 暂停"

# 输入合法时显示在输入框下方的一句提示
DEFAULT_HINT = "提示：选好源进制与目标进制后点「开始演示」，再用「下一步」逐行查看。"

# 步骤区标题：根据当前演示的方法切换
MODE_TITLES = {
    "division": "② 步骤区（除基取余）",
    "expansion": "② 步骤区（按位权展开）",
}


class ConverterApp(tk.Tk):
    """进制转换步骤演示器主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.title("进制转换步骤演示器")
        self.geometry("800x600")
        self.minsize(760, 560)

        # ---- 运行状态 ----
        self._report: dict | None = None  # core.steps.explain() 返回的完整报告
        self._mode: str | None = None  # "division"（除基取余）或 "expansion"（按位权展开）
        self._rows: list[tuple[str, ...]] = []  # 当前表格里的行，复制时使用
        self._current: int = -1  # 当前高亮行下标，-1 表示还没开始
        self._play_job: str | None = None  # 自动播放定时器 id
        self._status_job: str | None = None  # “已复制”提示的恢复定时器 id

        # ---- 输入区变量 ----
        self.source_var = tk.StringVar(value="10")  # 源进制
        self.target_var = tk.StringVar(value="2")  # 目标进制
        self.number_var = tk.StringVar(value="156")  # 要转换的数字
        self.hint_var = tk.StringVar(value=DEFAULT_HINT)  # 输入框下方的提示文字
        # ---- 控制区进度文字 ----
        self.progress_var = tk.StringVar(value="步骤 0 / 0")

        apply_theme(self)
        self._build_ui()
        self._sync_controls()

        # 实时校验：数字一改就刷新提示和「开始演示」按钮状态
        self.number_var.trace_add("write", self._on_input_changed)
        self._on_input_changed()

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
        # 源进制下拉框：只读，选项来自核心层导出的 SUPPORTED_BASES
        self.source_box = ttk.Combobox(
            frame,
            textvariable=self.source_var,
            values=BASE_CHOICES,
            state="readonly",
            width=5,
        )
        self.source_box.grid(row=0, column=1, padx=(4, 16))
        self.source_box.bind("<<ComboboxSelected>>", self._on_base_changed)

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
        self.target_box.bind("<<ComboboxSelected>>", self._on_base_changed)

        # “数字”标签
        ttk.Label(frame, text="数字：").grid(row=0, column=4, sticky="w")
        # 数字输入框：回车等价于点击“开始演示”
        self.number_entry = ttk.Entry(frame, textvariable=self.number_var, width=24)
        self.number_entry.grid(row=0, column=5, sticky="ew", padx=(4, 12))
        self.number_entry.bind("<Return>", lambda _event: self.start_demo())

        # “开始演示”按钮：输入不合法时会被置灰
        self.start_button = ttk.Button(
            frame,
            text="开始演示",
            width=10,
            command=self.start_demo,
        )
        self.start_button.grid(row=0, column=6, sticky="e")

        # 输入框下方的实时提示：合法时是灰色说明，不合法时变红报错
        self.hint_label = ttk.Label(
            frame,
            textvariable=self.hint_var,
            style="Muted.TLabel",
            wraplength=720,
        )
        self.hint_label.grid(row=1, column=0, columnspan=7, sticky="w", pady=(6, 0))

    def _build_step_area(self) -> None:
        """② 步骤区：五列表格，随窗口拉伸；标题随演示方法切换。"""
        self.step_frame = ttk.LabelFrame(self, text=MODE_TITLES["division"], padding=(10, 5))
        self.step_frame.grid(row=1, column=0, sticky="nsew", padx=14, pady=4)
        self.step_frame.columnconfigure(0, weight=1)
        self.step_frame.rowconfigure(0, weight=1)

        # 步骤表格控件（见 ui/widgets.py）
        self.step_table = StepTable(self.step_frame)
        self.step_table.grid(row=0, column=0, sticky="nsew")

    def _build_control_area(self) -> None:
        """③ 控制区：上一步、下一步、自动播放、重置、复制结果。"""
        frame = ttk.LabelFrame(self, text="③ 控制区", padding=(12, 4))
        frame.grid(row=2, column=0, sticky="ew", padx=14, pady=4)
        frame.columnconfigure(5, weight=1)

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
        self.reset_button.grid(row=0, column=3, padx=(0, 8))

        # “复制结果”按钮：把步骤文字、结果和验算一起复制到剪贴板
        self.copy_button = ttk.Button(
            frame,
            text="复制结果",
            command=self.copy_result,
            width=10,
        )
        self.copy_button.grid(row=0, column=4)

        # 进度文字：步骤 3 / 8
        self.progress_label = ttk.Label(
            frame,
            textvariable=self.progress_var,
            style="Muted.TLabel",
        )
        self.progress_label.grid(row=0, column=6, sticky="e")

    def _build_result_area(self) -> None:
        """④ 结果区：转换摘要、最终结果、验算式。"""
        # 结果区控件（见 ui/widgets.py），同样随窗口拉伸
        self.result_panel = ResultPanel(self)
        self.result_panel.grid(row=3, column=0, sticky="ew", padx=14, pady=(4, 8))

    # ------------------------------------------------------------------ 输入校验
    def _validation(self) -> tuple[int | None, str | None]:
        """返回 (输入的十进制值, 错误提示)；合法时错误提示为 None。"""
        source = int(self.source_var.get())
        target = int(self.target_var.get())
        if source == target:
            return None, "源进制与目标进制相同，请更换其中一个。"
        try:
            # parse_number 是 core 给界面用的入口：可容忍空格、下划线、0x 前缀
            value = parse_number(self.number_var.get(), source)
        except ConversionError as exc:
            return None, str(exc)
        return value, None

    def _on_input_changed(self, *_args) -> None:
        """输入或进制变化时实时校验：刷新提示文字和「开始演示」按钮状态。"""
        _value, error = self._validation()
        if error:
            self.hint_var.set(error)
            self.hint_label.configure(style="Error.TLabel")
            self.start_button.configure(state="disabled")
        else:
            self.hint_var.set(DEFAULT_HINT)
            self.hint_label.configure(style="Muted.TLabel")
            self.start_button.configure(state="normal")

    def _on_base_changed(self, _event=None) -> None:
        """切换源进制 / 目标进制时清空上一次的结果，避免混淆。"""
        self.reset(focus_entry=False)

    # ------------------------------------------------------------------ 交互
    def start_demo(self) -> None:
        """校验输入 → 调用 core.steps.explain() 拿报告 → 把步骤填进表格。"""
        self._stop_play()
        self._cancel_status()

        value, error = self._validation()
        if error:
            # 按钮正常情况下是灰的；按回车硬触发时只刷新提示，不弹窗打断
            self._on_input_changed()
            return

        source = int(self.source_var.get())
        target = int(self.target_var.get())
        # core 的 explain() 走 parse_value（最严格）；这里先规范化成纯数字串
        canonical = format_number(value, source)
        report = core_steps.explain(canonical, source, target)

        self._report = report
        # 目标为十进制且源不是十进制：按位权展开；其余情况：除基取余
        self._mode = "expansion" if target == 10 and source != 10 else "division"
        self._current = -1
        if self._mode == "expansion":
            self._rows = self._build_expansion_rows(report)
        else:
            self._rows = self._build_division_rows(report)

        self.step_frame.configure(text=MODE_TITLES[self._mode])
        self.step_table.set_rows(self._rows)
        self.step_table.highlight(None)

        self._update_progress()
        self._refresh_message()
        self._sync_controls()

    @staticmethod
    def _build_division_rows(report: dict) -> list[tuple[str, ...]]:
        """把 core 的“除基取余”记录整理成表格的五列文字。

        core 的 note 形如“156 ÷ 2 = 78 余 0，最低位是 0”，
        逗号前是算式、逗号后是说明，界面只做拆分展示。
        """
        rows: list[tuple[str, ...]] = []
        for row in report["steps"]:
            head, sep, tail = row["note"].partition("，")
            rows.append(
                (
                    str(row["index"]),
                    head if sep else row["note"],
                    str(row["quotient"]),
                    DIGITS[row["remainder"]],
                    tail if sep else "",
                )
            )
        return rows

    @staticmethod
    def _build_expansion_rows(report: dict) -> list[tuple[str, ...]]:
        """把 core 的“按位权展开”记录整理成表格的五列文字。

        展开步骤没有商和余数，这两列显示“—”；算式列例如“1×2⁷ = 128”。
        """
        rows: list[tuple[str, ...]] = []
        for row in report["expansion"]:
            rows.append(
                (
                    str(row["index"]),
                    f"{row['term']} = {row['value']}",
                    "—",
                    "—",
                    row["note"],
                )
            )
        return rows

    def next_step(self) -> None:
        """高亮下一行；走完最后一步后显示结果与验算式。"""
        if self._report is None:
            return
        total = len(self._rows)
        if self._current >= total - 1:
            return

        self._current += 1
        self.step_table.highlight(int(self._rows[self._current][0]))
        self._update_progress()

        if self._current >= total - 1:
            self._finish()
        else:
            self._refresh_message()
        self._sync_controls()

    def prev_step(self) -> None:
        """回退一行；退到第一行之前则取消高亮。"""
        if self._report is None or self._current < 0:
            return

        self._current -= 1
        index = int(self._rows[self._current][0]) if self._current >= 0 else None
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
        if self._report is None:
            return

        total = len(self._rows)
        if self._current >= total - 1:
            # 已经演示完，再点播放则从头重放
            self._current = -1
            self.step_table.highlight(None)
            self._refresh_message()
            self._update_progress()

        self.play_button.configure(text=PAUSE_TEXT)
        self._sync_controls()
        self._schedule_tick()

    def reset(self, focus_entry: bool = True) -> None:
        """清空表格与结果，回到初始状态（保留已输入的进制和数字）。"""
        self._stop_play()
        self._cancel_status()
        self._report = None
        self._mode = None
        self._rows = []
        self._current = -1
        self.step_table.clear()
        self.step_table.highlight(None)
        self.step_frame.configure(text=MODE_TITLES["division"])
        self.progress_var.set("步骤 0 / 0")
        self._refresh_message()
        self._sync_controls()
        self._on_input_changed()
        if focus_entry:
            # 聚焦并全选数字，方便直接重新输入
            self.number_entry.focus_set()
            self.number_entry.selection_range(0, "end")

    def copy_result(self) -> None:
        """一键复制：把表格里的步骤文字、结果和验算式放进剪贴板。"""
        if self._report is None:
            return

        lines = ["进制转换步骤演示器", self._summary_text(), ""]
        lines.append("序号\t算式\t商\t余数\t说明")
        for row in self._rows:
            lines.append("\t".join(row))
        lines.append("")
        target_name = BASE_NAMES.get(self._report["target_base"], f"{self._report['target_base']} 进制")
        lines.append(f"结果：{self._report['result']}（{target_name}）")
        verify, _ok = self._verification_text()
        lines.append(verify)
        text = "\n".join(lines)

        self.clipboard_clear()
        self.clipboard_append(text)
        self.update_idletasks()

        # 在进度位置给一个短暂的“已复制”反馈，1.8 秒后恢复
        self._cancel_status()
        self.progress_var.set("已复制到剪贴板 ✓")
        self._status_job = self.after(1800, self._restore_progress)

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
        if self._report is None:
            return

        total = len(self._rows)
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

    def _cancel_status(self) -> None:
        """取消“已复制”提示的恢复定时器。"""
        if self._status_job is not None:
            self.after_cancel(self._status_job)
            self._status_job = None

    def _restore_progress(self) -> None:
        """“已复制”提示到时后，把进度文字恢复成当前真实进度。"""
        self._status_job = None
        self._refresh_progress_text()

    def _refresh_progress_text(self) -> None:
        """按当前状态重写进度文字（复制提示过后会调用）。"""
        if self._report is None:
            self.progress_var.set("步骤 0 / 0")
            return
        total = len(self._rows)
        if self._current >= total - 1:
            self.progress_var.set(f"演示完成：共 {total} 步")
        else:
            self.progress_var.set(f"步骤 {max(self._current + 1, 0)} / {total}")

    def _finish(self) -> None:
        """最后一步结束：展示最终结果与验算式。"""
        self._stop_play()
        if self._report is None:
            return
        verification, ok = self._verification_text()
        self.result_panel.show_result(
            self._summary_text(),
            self._report["result"],
            verification,
            ok,
        )
        self.progress_var.set(f"演示完成：共 {len(self._rows)} 步")

    def _update_progress(self) -> None:
        """刷新“步骤 x / y”文字。"""
        total = len(self._rows) if self._report is not None else 0
        current = max(self._current + 1, 0)
        self.progress_var.set(f"步骤 {current} / {total}")

    def _summary_text(self) -> str:
        """结果区的转换摘要：源数 → 目标数（必要时带上十进制值）。"""
        report = self._report
        if report is None:
            return ""
        source = report["source_base"]
        target = report["target_base"]
        source_name = BASE_NAMES.get(source, f"{source} 进制")
        target_name = BASE_NAMES.get(target, f"{target} 进制")
        source_text = report["input"]
        result = report["result"]
        if source != 10 and target != 10:
            return (
                f"{source_text}（{source_name}）= {report['decimal_value']}（十进制）"
                f" → {result}（{target_name}）"
            )
        return f"{source_text}（{source_name}） → {result}（{target_name}）"

    def _verification_text(self) -> tuple[str, bool]:
        """返回（带 ✓/✗ 的验算式，是否通过）。"""
        report = self._report
        assert report is not None
        ok = bool(report["verification"]["ok"])
        if self._mode == "expansion":
            # 反向转换时，把按位权展开的求和式子当验算式
            text = core_steps.format_expansion(report["expansion"], report["decimal_value"])
        else:
            text = report["verification"]["text"]
        mark = "✓" if ok else "✗ 验算未通过"
        return f"验算：{text} {mark}", ok

    def _refresh_message(self) -> None:
        """演示未完成时，在结果区显示当前进度提示。"""
        if self._report is None:
            self.result_panel.set_message("点击「开始演示」，这里会显示最终结果与验算式")
            return
        total = len(self._rows)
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
        started = self._report is not None
        total = len(self._rows) if started else 0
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
        # 复制结果：有结果就能复制
        self.copy_button.configure(state="normal" if started else "disabled")

    def _on_close(self) -> None:
        """关闭窗口前先停掉定时器。"""
        self._stop_play()
        self._cancel_status()
        self.destroy()


def main() -> None:
    """入口函数：创建窗口并进入事件循环。"""
    app = ConverterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
