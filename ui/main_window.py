# -*- coding: utf-8 -*-
"""成员 C：主窗口与界面联调入口。

运行方式：
    python -m ui.main_window

本模块只依赖 ui/widgets.py 中定义的 CoreBridge 与界面组件；
核心算法由成员 B 在 core/ 目录实现，接入方式见 CoreBridge 文档字符串。
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Optional

try:
    from .widgets import (
        APP_STYLE,
        CoreBridge,
        FilePicker,
        HeaderWidget,
        LogPanel,
        OptionsPanel,
        ResultPanel,
        StatusPanel,
        StepListWidget,
    )
except ImportError:  # 支持 python ui/main_window.py 直接运行
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from ui.widgets import (
        APP_STYLE,
        CoreBridge,
        FilePicker,
        HeaderWidget,
        LogPanel,
        OptionsPanel,
        ResultPanel,
        StatusPanel,
        StepListWidget,
    )

from PyQt5.QtCore import Qt, QThread
from PyQt5.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)


class ConvertWorker(QThread):
    """在后台线程执行转换，避免阻塞界面。"""

    def __init__(
        self,
        bridge: CoreBridge,
        source_path: str,
        options: dict,
        cancel_event: threading.Event,
    ) -> None:
        super().__init__()
        self.bridge = bridge
        self.source_path = source_path
        self.options = options
        self.cancel_event = cancel_event

    def run(self) -> None:
        self.bridge.convert(self.source_path, self.options, self.cancel_event)


class MainWindow(QMainWindow):
    """转换工具主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("格式转换工作台 - 成员C界面模块")
        self.resize(1180, 760)
        self.setMinimumSize(960, 620)

        self.bridge = CoreBridge(self)
        self._worker: Optional[ConvertWorker] = None
        self._cancel_event = threading.Event()

        self._build_ui()
        self._wire_signals()
        self.statusBar().showMessage("就绪")

    # ------------------------------------------------------------------
    # 界面搭建
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 18, 22, 14)
        root.setSpacing(14)

        self.header = HeaderWidget()
        self.header.set_backend(self.bridge.backend_name)
        root.addWidget(self.header)

        toolbar = QHBoxLayout()
        self.start_button = QPushButton("开始转换")
        self.start_button.setObjectName("primaryButton")
        self.stop_button = QPushButton("停止")
        self.stop_button.setObjectName("dangerButton")
        self.stop_button.setEnabled(False)
        self.clear_button = QPushButton("清空日志")
        self.export_button = QPushButton("导出步骤")
        self.contract_button = QPushButton("查看接口约定")

        toolbar.addWidget(self.start_button)
        toolbar.addWidget(self.stop_button)
        toolbar.addWidget(self.clear_button)
        toolbar.addWidget(self.export_button)
        toolbar.addStretch(1)
        toolbar.addWidget(self.contract_button)
        root.addLayout(toolbar)

        splitter = QSplitter(Qt.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)
        self.source_picker = FilePicker(
            "输入文件",
            filters="支持的文件 (*.txt *.md *.json *.csv *.html *.log);;所有文件 (*.*)",
            placeholder="请选择需要转换的文件…",
        )
        self.options_panel = OptionsPanel()
        self.step_list = StepListWidget()
        left_layout.addWidget(self.source_picker)
        left_layout.addWidget(self.options_panel)
        left_layout.addWidget(self.step_list, 1)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)
        self.result_panel = ResultPanel()
        self.log_panel = LogPanel()
        self.status_panel = StatusPanel()
        right_layout.addWidget(self.result_panel)
        right_layout.addWidget(self.log_panel, 1)
        right_layout.addWidget(self.status_panel)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter, 1)

    def _wire_signals(self) -> None:
        self.bridge.log_emitted.connect(self.log_panel.append_log)
        self.bridge.progress_emitted.connect(self.status_panel.set_progress)
        self.bridge.step_emitted.connect(self.step_list.update_step)
        self.bridge.finished.connect(self._on_finished)

        self.source_picker.pathChanged.connect(self._on_source_changed)
        self.start_button.clicked.connect(self._on_start)
        self.stop_button.clicked.connect(self._on_stop)
        self.clear_button.clicked.connect(self.log_panel.clear)
        self.export_button.clicked.connect(self._on_export_steps)
        self.contract_button.clicked.connect(self._on_show_contract)

    # ------------------------------------------------------------------
    # 交互逻辑
    # ------------------------------------------------------------------
    def _on_source_changed(self, path: str) -> None:
        if path:
            self.statusBar().showMessage(f"已选择：{path}")

    def _on_start(self) -> None:
        source_path = self.source_picker.get()
        if not source_path:
            QMessageBox.warning(self, "提示", "请先选择输入文件。")
            return
        if not Path(source_path).is_file():
            QMessageBox.warning(self, "提示", f"文件不存在或不可读：\n{source_path}")
            return

        options = self.options_panel.get_options()
        self._cancel_event = threading.Event()
        self.log_panel.clear()
        self.result_panel.clear()
        self.status_panel.set_progress(0, "正在准备步骤…")

        steps = self.bridge.generate_steps(source_path, options)
        self.step_list.set_steps(steps)
        self.log_panel.append_log(f"已生成 {len(steps)} 个步骤，后端：{self.bridge.backend_name}")

        self._set_running(True)
        self._worker = ConvertWorker(self.bridge, source_path, options, self._cancel_event)
        self._worker.finished.connect(self._on_worker_done)
        self._worker.start()
        self.statusBar().showMessage("转换进行中…")

    def _on_stop(self) -> None:
        if self._worker is None or not self._worker.isRunning():
            return
        self._cancel_event.set()
        self.log_panel.append_log("已发送停止请求，正在等待当前步骤结束…")
        self.statusBar().showMessage("正在停止…")

    def _on_finished(self, payload: dict) -> None:
        self._set_running(False)
        self.result_panel.set_result(payload)
        message = str(payload.get("message", ""))
        if payload.get("success"):
            self.statusBar().showMessage(f"完成：{message}")
        else:
            self.statusBar().showMessage(f"未完成：{message}")

    def _on_worker_done(self) -> None:
        self._worker = None

    def _on_export_steps(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出步骤清单",
            str(Path.home() / "conversion_steps.txt"),
            "文本文件 (*.txt)",
        )
        if not path:
            return
        try:
            Path(path).write_text(self.step_list.export_text(), encoding="utf-8")
            self.log_panel.append_log(f"步骤清单已导出：{path}")
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))

    def _on_show_contract(self) -> None:
        QMessageBox.information(self, "接口约定", self.bridge.contract_text())

    def _set_running(self, running: bool) -> None:
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        self.source_picker.setEnabled(not running)
        self.options_panel.set_enabled(not running)
        self.export_button.setEnabled(not running)

    def closeEvent(self, event) -> None:  # noqa: N802 - PyQt 固定命名
        if self._worker is not None and self._worker.isRunning():
            answer = QMessageBox.question(
                self,
                "确认退出",
                "转换仍在进行，是否停止并退出？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                event.ignore()
                return
            self._cancel_event.set()
            self._worker.wait(1500)
        event.accept()


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(APP_STYLE)
    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
