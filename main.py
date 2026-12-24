# -*- coding: utf-8 -*-
"""进制转换步骤演示器——程序入口。

运行方式::

    python main.py
"""

from ui.main_window import ConverterApp


def main() -> None:
    """创建主窗口并启动事件循环。"""
    app = ConverterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
