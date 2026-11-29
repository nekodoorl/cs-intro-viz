# -*- coding: utf-8 -*-
"""成员 C：界面通用组件与核心算法适配层。

本文件只负责界面与接口适配，不实现核心转换算法。

与成员 B 的接口约定（推荐写法，均非强制）：

1. core/steps.py
   - 提供 ``generate_steps(source_path: str, options: dict) -> list``
   - 或提供 ``StepGenerator`` 类，其 ``generate/build/run`` 方法返回步骤列表。
   - 每个步骤可以是字符串、字典（title/detail/status）或具备同名属性的对象。

2. core/converter.py
   - 提供 ``convert(source_path, target_path, options, progress_callback,
     log_callback, cancel_event) -> result``
   - 或提供 ``Converter`` 类，其 ``convert`` 方法签名相同。
   - 函数可只声明自己需要的参数；适配层会依据签名自动传参。
   - result 支持 dict、带 success/message/output_path 属性的对象、
     (success, message, output_path) 元组，或仅返回输出路径字符串。

若 core 模块不存在，CoreBridge 会自动切换到内置演示后端，保证界面可独立运行。
"""

from __future__ import annotations

import importlib
import inspect
import json
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QTextCursor
from PyQt5.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


APP_STYLE = """
QWidget {
    background: #f5f7fb;
    color: #1f2937;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 13px;
}
QMainWindow { background: #f5f7fb; }
QFrame#HeaderCard, QGroupBox, QFrame#ResultCard {
    background: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 10px;
}
QGroupBox {
    font-weight: bold;
    margin-top: 10px;
    padding-top: 14px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 5px;
    color: #111827;
}
QLineEdit, QComboBox, QPlainTextEdit, QTextBrowser {
    background: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: #bfdbfe;
}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QTextBrowser:focus {
    border: 1px solid #2563eb;
}
QPushButton {
    background: #ffffff;
    color: #374151;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 7px 14px;
}
QPushButton:hover { background: #f3f4f6; }
QPushButton:disabled { color: #9ca3af; background: #f9fafb; }
QPushButton#primaryButton {
    background: #2563eb;
    color: #ffffff;
    border: 1px solid #1d4ed8;
    font-weight: bold;
}
QPushButton#primaryButton:hover { background: #1d4ed8; }
QPushButton#primaryButton:disabled { background: #93c5fd; border-color: #93c5fd; }
QPushButton#dangerButton { color: #b91c1c; border-color: #fecaca; }
QPushButton#dangerButton:hover { background: #fef2f2; }
QTableWidget {
    background: #ffffff;
    alternate-row-colors: true;
    gridline-color: #eef2f7;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
}
QHeaderView::section {
    background: #f9fafb;
    color: #4b5563;
    border: none;
    border-bottom: 1px solid #e5e7eb;
    padding: 7px;
    font-weight: bold;
}
QProgressBar {
    background: #e5e7eb;
    border: none;
    border-radius: 7px;
    height: 14px;
    text-align: center;
    color: #1f2937;
}
QProgressBar::chunk { background: #2563eb; border-radius: 7px; }
QStatusBar { background: #ffffff; color: #6b7280; border-top: 1px solid #e5e7eb; }
"""


STATUS_LABELS = {
    "pending": "待执行",
    "running": "进行中",
    "done": "已完成",
    "failed": "失败",
    "cancelled": "已取消",
}

STATUS_COLORS = {
    "pending": "#6b7280",
    "running": "#2563eb",
    "done": "#16a34a",
    "failed": "#dc2626",
    "cancelled": "#f59e0b",
}


@dataclass
class Step:
    """步骤清单中的单条记录。"""

    title: str
    detail: str = ""
    status: str = "pending"


class CoreBridge(QObject):
    """UI 与 core 模块之间的适配桥。

    信号均由工作线程发出，PyQt 会自动排队到 UI 线程，因此组件更新是线程安全的。
    """

    log_emitted = pyqtSignal(str)
    progress_emitted = pyqtSignal(int, str)
    step_emitted = pyqtSignal(int, str, str)
    finished = pyqtSignal(dict)

    def __init__(
        self,
        parent: Optional[QObject] = None,
        converter_module: str = "core.converter",
        steps_module: str = "core.steps",
    ) -> None:
        super().__init__(parent)
        self.converter_module_name = converter_module
        self.steps_module_name = steps_module
        self._converter_module: Optional[Any] = None
        self._steps_module: Optional[Any] = None
        self.load_errors: List[str] = []
        self._load_core_modules()

    # ------------------------------------------------------------------
    # 模块加载与能力探测
    # ------------------------------------------------------------------
    def _load_core_modules(self) -> None:
        for name, attr in (
            (self.converter_module_name, "_converter_module"),
            (self.steps_module_name, "_steps_module"),
        ):
            try:
                setattr(self, attr, importlib.import_module(name))
            except Exception as exc:  # core 尚未完成时允许界面独立运行
                self.load_errors.append(f"{name}: {exc}")

    @property
    def backend_name(self) -> str:
        if self._converter_module is not None and self._steps_module is not None:
            return "已接入 core 模块"
        if self._converter_module is not None or self._steps_module is not None:
            return "部分接入 core 模块"
        return "内置演示后端"

    @property
    def core_available(self) -> bool:
        return self._converter_module is not None or self._steps_module is not None

    def contract_text(self) -> str:
        errors = "\n".join(f"  - {item}" for item in self.load_errors) or "  无"
        return (
            "成员 C 接口约定\n\n"
            "steps 模块：generate_steps(source_path, options) -> list[Step]\n"
            "converter 模块：convert(source_path, target_path, options,\n"
            "    progress_callback, log_callback, cancel_event) -> result\n\n"
            "适配层会按函数签名自动筛选参数；缺少 core 模块时使用演示后端。\n\n"
            f"当前后端：{self.backend_name}\n"
            f"加载提示：\n{errors}"
        )

    # ------------------------------------------------------------------
    # 对外主流程
    # ------------------------------------------------------------------
    def generate_steps(self, source_path: str, options: Dict[str, Any]) -> List[Step]:
        steps: List[Step] = []
        if self._steps_module is not None:
            try:
                steps = self._generate_steps_from_core(source_path, options)
            except Exception as exc:
                self.log_emitted.emit(f"[适配层] 步骤生成失败，改用演示步骤：{exc}")
        if not steps:
            steps = self._demo_steps(options)
        return steps

    def convert(
        self,
        source_path: str,
        options: Dict[str, Any],
        cancel_event: threading.Event,
    ) -> Dict[str, Any]:
        started = time.time()
        self._active_cancel_event = cancel_event
        payload: Dict[str, Any]
        try:
            self.log_emitted.emit(f"开始转换：{source_path}")
            result = None
            if self._converter_module is not None:
                result = self._convert_from_core(source_path, options, cancel_event)
            if result is None:
                result = self._demo_convert(source_path, options, cancel_event)
            payload = self._normalize_result(result)
        except Exception as exc:
            payload = {
                "success": False,
                "message": f"转换失败：{exc}",
                "output_path": "",
            }
        payload["elapsed"] = round(time.time() - started, 2)
        payload["backend"] = self.backend_name
        self.finished.emit(payload)
        return payload

    # ------------------------------------------------------------------
    # core 调用适配
    # ------------------------------------------------------------------
    def _generate_steps_from_core(
        self, source_path: str, options: Dict[str, Any]
    ) -> List[Step]:
        module = self._steps_module
        func: Optional[Callable[..., Any]] = None

        for name in ("generate_steps", "build_steps", "get_steps", "create_steps"):
            candidate = getattr(module, name, None)
            if callable(candidate):
                func = candidate
                break

        if func is None:
            generator_cls = getattr(module, "StepGenerator", None)
            if callable(generator_cls):
                instance = self._instantiate(generator_cls, options)
                for name in ("generate", "build", "run", "__call__"):
                    candidate = getattr(instance, name, None)
                    if callable(candidate):
                        func = candidate
                        break

        if func is None:
            return []

        candidates = self._candidate_kwargs(source_path, options, include_callbacks=False)
        return self._normalize_steps(self._call_with_supported_kwargs(func, candidates))

    def _convert_from_core(
        self,
        source_path: str,
        options: Dict[str, Any],
        cancel_event: threading.Event,
    ) -> Any:
        module = self._converter_module
        func: Optional[Callable[..., Any]] = None

        converter_cls = getattr(module, "Converter", None)
        if callable(converter_cls):
            instance = self._instantiate(converter_cls, options)
            candidate = getattr(instance, "convert", None)
            if callable(candidate):
                func = candidate

        if func is None:
            for name in ("convert", "run", "convert_file"):
                candidate = getattr(module, name, None)
                if callable(candidate):
                    func = candidate
                    break

        if func is None:
            return None

        target_path = str(self._default_output_path(source_path, options))
        candidates = self._candidate_kwargs(source_path, options, include_callbacks=True)
        candidates["target_path"] = target_path
        candidates["output_path"] = target_path
        return self._call_with_supported_kwargs(func, candidates)

    def _instantiate(self, cls: Callable[..., Any], options: Dict[str, Any]) -> Any:
        try:
            return cls()
        except TypeError:
            return cls(options)

    def _candidate_kwargs(
        self,
        source_path: str,
        options: Dict[str, Any],
        include_callbacks: bool,
    ) -> Dict[str, Any]:
        candidates: Dict[str, Any] = {
            "source_path": source_path,
            "input_path": source_path,
            "input_file": source_path,
            "source": source_path,
            "src": source_path,
            "file_path": source_path,
            "options": options,
            "config": options,
            "params": options,
            "output_dir": options.get("output_dir", ""),
            "target_format": options.get("target_format", "txt"),
        }
        if include_callbacks:
            candidates.update(
                {
                    "progress_callback": self._progress_callback,
                    "on_progress": self._progress_callback,
                    "log_callback": self._log_callback,
                    "on_log": self._log_callback,
                }
            )
            event = getattr(self, "_active_cancel_event", None)
            if event is None:
                event = threading.Event()
            candidates["cancel_event"] = event
            candidates["stop_event"] = event
        return candidates

    def _call_with_supported_kwargs(
        self, func: Callable[..., Any], candidates: Dict[str, Any]
    ) -> Any:
        """根据被调函数签名自动筛选/补充参数，降低联调成本。"""
        try:
            signature = inspect.signature(func)
        except (TypeError, ValueError):
            return func(**candidates)

        params = signature.parameters
        if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            return func(**candidates)

        kwargs: Dict[str, Any] = {}
        for name, value in candidates.items():
            param = params.get(name)
            if param is not None and param.kind in (
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            ):
                kwargs[name] = value

        missing: List[str] = []
        for name, param in params.items():
            required = param.default is inspect.Parameter.empty
            positional = param.kind in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
            )
            if required and positional and name not in kwargs:
                missing.append(name)

        if missing:
            # 有未命名必填参数时，统一改为按位置传参，避免
            # "func(target, src=...)" 这类重复赋值冲突。
            positional_names = [
                name
                for name, param in params.items()
                if param.kind
                in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
            ]
            args = [self._positional_value(name, candidates) for name in positional_names]
            keyword_only = {
                name: candidates[name]
                for name, param in params.items()
                if param.kind == inspect.Parameter.KEYWORD_ONLY and name in candidates
            }
            return func(*args, **keyword_only)
        return func(**kwargs)

    @staticmethod
    def _positional_value(name: str, candidates: Dict[str, Any]) -> Any:
        lowered = name.lower()
        if "cancel" in lowered or "stop" in lowered:
            return candidates.get("cancel_event")
        if "progress" in lowered:
            return candidates.get("progress_callback")
        if "log" in lowered:
            return candidates.get("log_callback")
        if "target" in lowered or "output" in lowered or "dest" in lowered or lowered == "dst":
            return candidates.get("target_path")
        if "option" in lowered or "config" in lowered or "param" in lowered:
            return candidates.get("options")
        if "source" in lowered or "input" in lowered or lowered in ("src", "path", "file"):
            return candidates.get("source_path")
        return None

    # ------------------------------------------------------------------
    # 回调签名兼容：core 方法可以只传一个百分比、两个计数或一个字符串
    # ------------------------------------------------------------------
    def _progress_callback(self, value: Any, *args: Any) -> None:
        message = ""
        if isinstance(value, str):
            message = value
            value = 0
        if args:
            first = args[0]
            if isinstance(first, str):
                message = first
            elif isinstance(first, (int, float)) and float(first) > 0:
                # 兼容 callback(current, total)
                value = float(value) / float(first) * 100
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = 0
        if number <= 1 and number >= 0:
            number *= 100
        self.progress_emitted.emit(int(max(0, min(100, number))), message)

    def _log_callback(self, message: Any, *args: Any) -> None:
        text = " ".join(str(part) for part in (message, *args))
        self.log_emitted.emit(text)

    # ------------------------------------------------------------------
    # 结果/步骤归一化
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_steps(raw: Any) -> List[Step]:
        if raw is None:
            return []
        if isinstance(raw, dict):
            raw = raw.get("steps") or raw.get("data") or []
        elif not isinstance(raw, (list, tuple)):
            raw = [raw]

        steps: List[Step] = []
        for item in raw:
            if isinstance(item, Step):
                steps.append(item)
            elif isinstance(item, dict):
                title = item.get("title") or item.get("name") or item.get("step")
                steps.append(
                    Step(
                        title=str(title or f"步骤 {len(steps) + 1}"),
                        detail=str(item.get("detail") or item.get("description") or item.get("msg") or ""),
                        status=str(item.get("status") or "pending"),
                    )
                )
            elif isinstance(item, str):
                steps.append(Step(item))
            else:
                title = getattr(item, "title", None) or getattr(item, "name", None)
                detail = getattr(item, "detail", None) or getattr(item, "description", None)
                status = getattr(item, "status", None) or "pending"
                steps.append(
                    Step(
                        title=str(title or f"步骤 {len(steps) + 1}"),
                        detail=str(detail or ""),
                        status=str(status),
                    )
                )
        return steps

    @staticmethod
    def _normalize_result(result: Any) -> Dict[str, Any]:
        if isinstance(result, dict):
            success = bool(result.get("success", result.get("ok", True)))
            message = result.get("message") or result.get("msg") or "转换完成"
            output = result.get("output_path") or result.get("output") or result.get("path") or ""
            return {
                "success": success,
                "message": str(message),
                "output_path": str(output),
            }

        if isinstance(result, (tuple, list)):
            success = bool(result[0]) if result else False
            message = str(result[1]) if len(result) > 1 else ("转换完成" if success else "转换失败")
            output = str(result[2]) if len(result) > 2 else ""
            return {"success": success, "message": message, "output_path": output}

        if isinstance(result, str):
            return {"success": True, "message": "转换完成", "output_path": result}

        success = bool(getattr(result, "success", getattr(result, "ok", True)))
        message = getattr(result, "message", getattr(result, "msg", "转换完成"))
        output = getattr(result, "output_path", getattr(result, "path", ""))
        return {
            "success": success,
            "message": str(message),
            "output_path": str(output or ""),
        }

    # ------------------------------------------------------------------
    # 演示后端：core 尚未接入时，保证界面可交互、可验收
    # ------------------------------------------------------------------
    @staticmethod
    def _demo_steps(options: Dict[str, Any]) -> List[Step]:
        fmt = str(options.get("target_format", "txt")).lower().lstrip(".")
        return [
            Step("读取源文件", "校验文件存在性与可读编码"),
            Step("解析内容结构", "识别文本、表格与基础元数据"),
            Step(f"映射到 {fmt.upper()} 格式", "按目标格式生成中间表示"),
            Step("写入输出文件", "创建结果文件并检查完整性"),
            Step("汇总执行记录", "生成步骤清单与转换日志"),
        ]

    @staticmethod
    def _default_output_path(source_path: str, options: Dict[str, Any]) -> Path:
        source = Path(source_path)
        fmt = str(options.get("target_format", "txt")).lower().lstrip(".")
        ext_map = {"txt": ".txt", "md": ".md", "json": ".json", "csv": ".csv", "html": ".html"}
        suffix = ext_map.get(fmt, f".{fmt or 'txt'}")
        output_dir = Path(options.get("output_dir") or source.parent)
        output_dir.mkdir(parents=True, exist_ok=True)
        output = output_dir / f"{source.stem}_converted{suffix}"
        if output.exists() and not options.get("overwrite", False):
            output = output.with_name(f"{output.stem}_{int(time.time())}{output.suffix}")
        return output

    def _demo_convert(
        self,
        source_path: str,
        options: Dict[str, Any],
        cancel_event: threading.Event,
    ) -> Dict[str, Any]:
        self._active_cancel_event = cancel_event
        source = Path(source_path)
        if not source.is_file():
            raise FileNotFoundError(f"找不到源文件：{source_path}")

        fmt = str(options.get("target_format", "txt")).lower().lstrip(".")
        output = self._default_output_path(source_path, options)
        steps = self._demo_steps(options)
        total = len(steps)

        for index, step in enumerate(steps, start=1):
            if cancel_event.is_set():
                self.progress_emitted.emit(int((index - 1) / total * 100), "已取消")
                self.log_emitted.emit("用户取消，转换已停止")
                return {
                    "success": False,
                    "message": "转换已取消",
                    "output_path": "",
                }

            self.step_emitted.emit(index - 1, "running", "")
            self.progress_emitted.emit(int((index - 1) / total * 100), step.title)
            self.log_emitted.emit(f"{index}/{total} {step.title}：{step.detail}")
            time.sleep(0.12)
            self.step_emitted.emit(index - 1, "done", "完成")
            self.progress_emitted.emit(int(index / total * 100), step.title)

        try:
            text = source.read_text(encoding="utf-8", errors="ignore")[:200000]
        except Exception as exc:
            text = f"（源文件无法按文本读取：{exc}）"

        if fmt == "json":
            content = json.dumps(
                {
                    "source": source.name,
                    "target_format": fmt,
                    "content": text,
                },
                ensure_ascii=False,
                indent=2,
            )
        elif fmt == "csv":
            safe_content = text[:200].replace("\n", " ").replace(",", " ")
            content = (
                "field,value\n"
                f"source,{source.name}\n"
                f"target_format,{fmt}\n"
                f"content,{safe_content}\n"
            )
        else:
            content = (
                f"# 转换结果\n\n"
                f"源文件：{source.name}\n"
                f"目标格式：{fmt.upper()}\n\n"
                f"{text}"
            )

        output.write_text(content, encoding="utf-8")
        self.log_emitted.emit(f"输出文件已生成：{output}")
        return {
            "success": True,
            "message": "转换完成",
            "output_path": str(output),
        }


# ----------------------------------------------------------------------
# 可复用界面组件
# ----------------------------------------------------------------------
class HeaderWidget(QFrame):
    """窗口顶部标题区。"""

    def __init__(self, title: str = "格式转换工作台", subtitle: str = "成员 C · 界面开发 / 界面联调") -> None:
        super().__init__()
        self.setObjectName("HeaderCard")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)

        left = QVBoxLayout()
        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei UI", 18, QFont.Bold))
        sub_label = QLabel(subtitle)
        sub_label.setStyleSheet("color: #6b7280;")
        left.addWidget(title_label)
        left.addWidget(sub_label)

        self.backend_label = QLabel("后端：检测中")
        self.backend_label.setStyleSheet(
            "color: #1d4ed8; background: #eff6ff; border-radius: 12px; padding: 5px 12px;"
        )

        layout.addLayout(left)
        layout.addStretch(1)
        layout.addWidget(self.backend_label)

    def set_backend(self, text: str) -> None:
        self.backend_label.setText(f"后端：{text}")


class FilePicker(QWidget):
    """文件/目录选择组件。"""

    pathChanged = pyqtSignal(str)

    def __init__(
        self,
        label: str = "源文件",
        mode: str = "file",
        filters: str = "所有文件 (*.*)",
        placeholder: str = "请选择文件…",
    ) -> None:
        super().__init__()
        self.mode = mode
        self.filters = filters
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        caption = QLabel(label)
        caption.setFixedWidth(66)
        self.line_edit = QLineEdit()
        self.line_edit.setPlaceholderText(placeholder)
        self.line_edit.setReadOnly(True)
        button = QPushButton("浏览…")
        button.clicked.connect(self._browse)

        layout.addWidget(caption)
        layout.addWidget(self.line_edit, 1)
        layout.addWidget(button)

    def _browse(self) -> None:
        if self.mode == "dir":
            path = QFileDialog.getExistingDirectory(self, "选择目录", self.get() or "")
        else:
            path, _ = QFileDialog.getOpenFileName(self, "选择文件", self.get() or "", self.filters)
        if path:
            self.set_path(path)

    def set_path(self, path: str) -> None:
        self.line_edit.setText(path)
        self.pathChanged.emit(path)

    def get(self) -> str:
        return self.line_edit.text().strip()


class OptionsPanel(QGroupBox):
    """转换参数区。"""

    def __init__(self) -> None:
        super().__init__("转换选项")
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        format_row = QHBoxLayout()
        format_label = QLabel("目标格式")
        format_label.setFixedWidth(66)
        self.format_combo = QComboBox()
        self.format_combo.addItems(["txt", "md", "json", "csv", "html"])
        format_row.addWidget(format_label)
        format_row.addWidget(self.format_combo)
        format_row.addStretch(1)

        self.output_picker = FilePicker("输出目录", mode="dir", placeholder="默认与源文件相同")
        self.overwrite_check = QCheckBoxCompat("覆盖同名文件")
        self.steps_check = QCheckBoxCompat("生成步骤清单")
        self.steps_check.setChecked(True)

        layout.addLayout(format_row)
        layout.addWidget(self.output_picker)
        layout.addWidget(self.overwrite_check)
        layout.addWidget(self.steps_check)

    def get_options(self) -> Dict[str, Any]:
        return {
            "target_format": self.format_combo.currentText(),
            "output_dir": self.output_picker.get(),
            "overwrite": self.overwrite_check.isChecked(),
            "generate_steps": self.steps_check.isChecked(),
        }

    def set_enabled(self, enabled: bool) -> None:
        self.format_combo.setEnabled(enabled)
        self.output_picker.setEnabled(enabled)
        self.overwrite_check.setEnabled(enabled)
        self.steps_check.setEnabled(enabled)


class QCheckBoxCompat(QWidget):
    """轻量复选按钮，保持布局与其他组件一致。"""

    def __init__(self, text: str) -> None:
        super().__init__()
        from PyQt5.QtWidgets import QCheckBox

        layout = QHBoxLayout(self)
        layout.setContentsMargins(66, 0, 0, 0)
        self._checkbox = QCheckBox(text)
        layout.addWidget(self._checkbox)
        layout.addStretch(1)

    def isChecked(self) -> bool:
        return self._checkbox.isChecked()

    def setChecked(self, value: bool) -> None:
        self._checkbox.setChecked(value)

    def setEnabled(self, value: bool) -> None:
        self._checkbox.setEnabled(value)


class StepListWidget(QGroupBox):
    """步骤清单表格。"""

    def __init__(self) -> None:
        super().__init__("转换步骤")
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["#", "状态", "步骤", "说明"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setColumnWidth(0, 42)
        self.table.setColumnWidth(1, 78)
        self.table.setColumnWidth(2, 170)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

    def set_steps(self, steps: Iterable[Step]) -> None:
        self.table.setRowCount(0)
        for index, step in enumerate(steps, start=1):
            row = self.table.rowCount()
            self.table.insertRow(row)
            self._set_item(row, 0, str(index), "#6b7280")
            self._set_item(row, 1, STATUS_LABELS.get(step.status, step.status), STATUS_COLORS.get(step.status, "#6b7280"))
            self._set_item(row, 2, step.title, "#111827")
            self._set_item(row, 3, step.detail, "#6b7280")

    def update_step(self, index: int, status: str, detail: Optional[str] = None) -> None:
        if index < 0 or index >= self.table.rowCount():
            return
        self._set_item(index, 1, STATUS_LABELS.get(status, status), STATUS_COLORS.get(status, "#6b7280"))
        if detail is not None and self.table.item(index, 3) is not None:
            self.table.item(index, 3).setText(detail)

    def export_text(self) -> str:
        lines = ["转换步骤清单", ""]
        for row in range(self.table.rowCount()):
            number = self.table.item(row, 0).text()
            status = self.table.item(row, 1).text()
            title = self.table.item(row, 2).text()
            detail = self.table.item(row, 3).text()
            lines.append(f"{number}. [{status}] {title} - {detail}")
        return "\n".join(lines)

    def _set_item(self, row: int, column: int, text: str, color: str) -> None:
        item = QTableWidgetItem(text)
        item.setForeground(QColor(color))
        self.table.setItem(row, column, item)


class LogPanel(QGroupBox):
    """运行日志区。"""

    def __init__(self) -> None:
        super().__init__("运行日志")
        layout = QVBoxLayout(self)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(600)
        layout.addWidget(self.text)

    def append_log(self, message: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self.text.appendPlainText(f"[{stamp}] {message}")
        self.text.moveCursor(QTextCursor.End)

    def clear(self) -> None:
        self.text.clear()


class StatusPanel(QFrame):
    """进度显示区。"""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("ResultCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.label = QLabel("就绪")
        self.label.setStyleSheet("color: #6b7280;")
        layout.addWidget(self.bar)
        layout.addWidget(self.label)

    def set_progress(self, value: int, message: str = "") -> None:
        self.bar.setValue(int(value))
        self.label.setText(message or f"进度 {int(value)}%")


class ResultPanel(QGroupBox):
    """结果摘要区。"""

    def __init__(self) -> None:
        super().__init__("转换结果")
        layout = QVBoxLayout(self)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.clear()
        layout.addWidget(self.browser)

    def clear(self) -> None:
        self.browser.setHtml(
            '<p style="color:#6b7280;">尚未执行转换。选择源文件后点击“开始转换”。</p>'
        )

    def set_result(self, payload: Dict[str, Any]) -> None:
        success = bool(payload.get("success"))
        color = "#16a34a" if success else "#dc2626"
        title = "转换成功" if success else "转换失败"
        output = payload.get("output_path") or "—"
        rows = [
            ("状态", title),
            ("说明", str(payload.get("message", ""))),
            ("输出", output),
            ("耗时", f"{payload.get('elapsed', 0)} 秒"),
            ("后端", str(payload.get("backend", ""))),
        ]
        body = "".join(
            f'<tr><td style="color:#6b7280;padding-right:12px;">{key}</td>'
            f'<td style="color:#111827;">{value}</td></tr>'
            for key, value in rows
        )
        self.browser.setHtml(
            f'<p style="color:{color};font-weight:bold;font-size:14px;">{title}</p>'
            f'<table cellspacing="4">{body}</table>'
        )
