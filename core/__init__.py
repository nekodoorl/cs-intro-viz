"""进制转换步骤演示器的核心计算层。

只依赖 Python 标准库，可以脱离界面单独测试：

    from core import converter
    converter.to_base(156, 2)        # '10011100'

    from core import steps
    steps.explain("156", 10, 2)      # 完整步骤 + 结果 + 验算

也可以直接 `from core import explain`，步骤相关的函数按需加载，
避免 `python -m core.steps` 时模块被导入两次。
"""

from . import converter
from .converter import (
    BASE_NAMES,
    DIGITS,
    MAX_BASE,
    MIN_BASE,
    SUPPORTED_BASES,
    Conversion,
    ConversionError,
    Step,
    check_base,
    check_value,
    convert,
    convert_text,
    digits_of,
    division_steps,
    format_number,
    format_value,
    from_base,
    parse_number,
    parse_value,
    to_base,
    validate,
)

#: 定义在 core.steps 里、但可以从 core 直接拿到的函数
_STEP_FUNCTIONS = frozenset(
    {
        "build_division_steps",
        "build_expansion_steps",
        "explain",
        "format_expansion",
        "superscript",
    }
)


def __getattr__(name: str):
    """按需导入 core.steps，避免它被导入两次（`python -m core.steps` 会警告）。"""

    if name in _STEP_FUNCTIONS:
        from . import steps

        return getattr(steps, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "converter",
    "DIGITS",
    "MIN_BASE",
    "MAX_BASE",
    "ConversionError",
    "check_base",
    "check_value",
    "convert",
    "digits_of",
    "division_steps",
    "format_value",
    "from_base",
    "parse_value",
    "to_base",
    "validate",
    "BASE_NAMES",
    "SUPPORTED_BASES",
    "Conversion",
    "Step",
    "convert_text",
    "format_number",
    "parse_number",
    "build_division_steps",
    "build_expansion_steps",
    "explain",
    "format_expansion",
    "superscript",
]
