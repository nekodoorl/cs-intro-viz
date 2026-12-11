# -*- coding: utf-8 -*-
"""界面层可复用控件（成员 C 负责）。

包含：
    apply_theme()  统一样式与字体
    StepTable      “除基取余”步骤表格（ttk.Treeview 封装）
    ResultPanel    结果区（最终结果 + 验算式）

主窗口只负责组合这些控件并处理交互，不直接操作 Treeview 的细节。
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Sequence

from core.converter import BASE_NAMES, Conversion

# 全局字体：Windows 自带微软雅黑，显示中文最稳妥
FONT_FAMILY = "Microsoft YaHei UI"
FONT_SIZE = 10

# 步骤表格的列定义：键、标题、初始宽度、最小宽度、对齐方式
COLUMNS = (
    ("index", "序号", 56, 50, "center"),
    ("equation", "算式", 190, 150, "w"),
    ("quotient", "商", 72, 56, "center"),
    ("remainder", "余数", 72, 56, "center"),
    ("note", "说明", 250, 160, "w"),
)


def apply_theme(root: tk.Misc) -> ttk.Style:
    """统一字体、行高和配色；Windows 下优先使用 vista 主题。"""
    style = ttk.Style(root)
    for theme in ("vista", "clam"):
        if theme in style.theme_names():
            style.theme_use(theme)
            break

    # 下拉框弹出列表的字体（这是 tk.Listbox，不受 ttk 样式控制）
    root.option_add("*TCombobox*Listbox.font", f"{{{FONT_FAMILY}}} {FONT_SIZE}")

    style.configure(".", font=(FONT_FAMILY, FONT_SIZE))
    style.configure("TLabel", font=(FONT_FAMILY, FONT_SIZE))
    # 按钮留出内边距，鼠标点击更舒服
    style.configure("TButton", font=(FONT_FAMILY, FONT_SIZE), padding=(12, 4))
    # 分区标题加粗
    style.configure(
        "TLabelframe.Label",
        font=(FONT_FAMILY, FONT_SIZE, "bold"),
        foreground="#1f2937",
    )
    # 表格行高 24，800x600 窗口内可以一次看全 8 行步骤
    style.configure("Step.Treeview", font=(FONT_FAMILY, FONT_SIZE), rowheight=24)
    style.configure(
        "Step.Treeview.Heading",
        font=(FONT_FAMILY, FONT_SIZE, "bold"),
        padding=(6, 4),
    )
    # 灰色提示文字
    style.configure("Muted.TLabel", foreground="#6b7280")
    # 结果区的大号数字
    style.configure(
        "Result.TLabel",
        font=(FONT_FAMILY, 22, "bold"),
        foreground="#1d4ed8",
    )
    style.configure("Verify.TLabel", font=(FONT_FAMILY, FONT_SIZE), foreground="#374151")
    return style


class StepTable(ttk.Frame):
    """步骤表格：Treeview + 滚动条，支持“当前行”高亮。"""

    def __init__(self, master: tk.Misc, **kwargs) -> None:
        super().__init__(master, **kwargs)

        # 纵向滚动条：步骤较多时也能完整浏览
        self.scrollbar = ttk.Scrollbar(self, orient="vertical")

        # 步骤表格：五列、只读、表头显示列名
        self.tree = ttk.Treeview(
            self,
            columns=[column[0] for column in COLUMNS],
            show="headings",
            selectmode="none",
            yscrollcommand=self.scrollbar.set,
            style="Step.Treeview",
        )
        self.scrollbar.configure(command=self.tree.yview)

        for key, title, width, minwidth, anchor in COLUMNS:
            # 表头文字，统一居中
            self.tree.heading(key, text=title, anchor="center")
            # 列宽：算式、说明两列随窗口拉伸，其余固定
            self.tree.column(
                key,
                width=width,
                minwidth=minwidth,
                stretch=key in ("equation", "note"),
                anchor=anchor,
            )

        # “当前步骤”高亮：浅蓝底、深蓝字
        self.tree.tag_configure("current", background="#dbeafe", foreground="#1e3a8a")
        # 已经演示过的步骤：灰色字，形成进度感
        self.tree.tag_configure("done", foreground="#9ca3af")

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")

    def set_rows(self, rows: Sequence[Sequence[str]]) -> None:
        """一次性填入全部步骤；行号（序号）作为 iid，方便定位高亮。"""
        self.clear()
        for row in rows:
            self.tree.insert("", "end", iid=str(row[0]), values=tuple(row))

    def clear(self) -> None:
        """清空表格。"""
        self.tree.delete(*self.tree.get_children())

    def highlight(self, index: int | None) -> None:
        """高亮第 index 步（序号从 1 开始），None 表示取消高亮。"""
        current = index or 0
        for item in self.tree.get_children():
            number = int(item)
            if index is not None and number == index:
                tags = ("current",)
            elif index is not None and number < current:
                tags = ("done",)
            else:
                tags = ()
            self.tree.item(item, tags=tags)
        if index is not None:
            # 行数多时自动滚动到当前行
            self.tree.see(str(index))


class ResultPanel(ttk.LabelFrame):
    """结果区：显示转换摘要、最终结果和验算式。"""

    def __init__(self, master: tk.Misc, **kwargs) -> None:
        super().__init__(master, text="④ 结果区", padding=(12, 6), **kwargs)
        self.columnconfigure(0, weight=1)

        # 摘要行：源数 → 十进制 → 目标数
        self.summary_var = tk.StringVar()
        self.summary_label = ttk.Label(
            self,
            textvariable=self.summary_var,
            style="Muted.TLabel",
            anchor="w",
        )
        self.summary_label.grid(row=0, column=0, sticky="ew")

        # 最终结果：放在固定高度的容器里，出结果前后界面高度不变
        self.value_var = tk.StringVar()
        self.value_holder = ttk.Frame(self, height=42)
        self.value_holder.grid(row=1, column=0, sticky="ew", pady=(2, 2))
        self.value_holder.grid_propagate(False)
        self.value_label = ttk.Label(
            self.value_holder,
            textvariable=self.value_var,
            style="Result.TLabel",
            anchor="w",
        )
        self.value_label.place(x=0, rely=0.5, anchor="w")

        # 验算式：按位权展开，宽度不够时自动换行
        self.verify_var = tk.StringVar()
        self.verify_label = ttk.Label(
            self,
            textvariable=self.verify_var,
            style="Verify.TLabel",
            anchor="w",
            justify="left",
            wraplength=700,
        )
        self.verify_label.grid(row=2, column=0, sticky="ew")

        # 窗口缩放时同步调整文字换行宽度
        self.bind("<Configure>", self._on_resize)
        self.set_message("点击「开始演示」，这里会显示最终结果与验算式")

    def _on_resize(self, event: tk.Event) -> None:
        width = max(event.width - 30, 240)
        self.verify_label.configure(wraplength=width)
        self.summary_label.configure(wraplength=width)

    def set_message(self, text: str, badge: str = "") -> None:
        """演示尚未完成时，只显示提示文字；badge 是结果位置的灰色小字。"""
        self.summary_var.set(text)
        if badge:
            # 结果位置显示灰色提示，避免出现大片空白
            self.value_label.configure(style="Muted.TLabel")
            self.value_var.set(badge)
        else:
            self.value_label.configure(style="Result.TLabel")
            self.value_var.set("")
        # 留一个空格占位，保证验算式那一行的高度不会塌陷
        self.verify_var.set(" ")

    def show_result(self, conversion: Conversion) -> None:
        """演示完成后展示最终结果与验算式。"""
        source_name = BASE_NAMES[conversion.source_base]
        target_name = BASE_NAMES[conversion.target_base]
        self.value_label.configure(style="Result.TLabel")
        if conversion.source_base == 10:
            # 源进制本来就是十进制，不用再重复一遍
            self.summary_var.set(
                f"{conversion.decimal}（十进制）  →  {conversion.digits}（{target_name}）"
            )
        else:
            self.summary_var.set(
                f"{conversion.source_text}（{source_name}）= {conversion.decimal}（十进制）"
                f"  →  {conversion.digits}（{target_name}）"
            )
        self.value_var.set(conversion.digits)
        self.verify_var.set(f"验算：{conversion.verification}")
