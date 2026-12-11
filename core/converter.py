"""进制转换核心算法（纯函数，不依赖界面）。

界面层只调用这里的函数；本模块不 import tkinter 或任何界面库，
因此可以脱离界面单独跑单元测试。

约定：

- 只处理非负整数（小数、负数不在本期范围内）
- 基数范围 2–16
- 10 以上的数字用大写 A–F 表示

基本用法：

    >>> from core import converter
    >>> converter.to_base(156, 2)
    '10011100'
    >>> converter.from_base("10011100", 2)
    156

输入不合法时统一抛出 ``ConversionError``（``ValueError`` 的子类），
界面层捕获后把 ``str(exc)`` 显示给用户即可，不需要自己判断字符。
"""

from __future__ import annotations

from dataclasses import dataclass

#: 各进制可用的字符，下标就是该字符代表的数值
DIGITS = "0123456789ABCDEF"

#: 支持的进制范围
MIN_BASE = 2
MAX_BASE = 16


class ConversionError(ValueError):
    """输入不合法（空、负数、非法字符、进制越界）时抛出。"""


def check_base(base: int) -> int:
    """检查进制是否在 2–16 之间，返回该进制；不合法则抛 ConversionError。"""

    if isinstance(base, bool) or not isinstance(base, int):
        raise ConversionError(f"进制必须是整数，当前是 {base!r}")
    if not MIN_BASE <= base <= MAX_BASE:
        raise ConversionError(
            f"进制只能是 {MIN_BASE}–{MAX_BASE} 之间的整数，当前是 {base}"
        )
    return base


def check_value(value: int) -> int:
    """检查待转换的数值是否是非负整数，返回该数值。"""

    if isinstance(value, bool) or not isinstance(value, int):
        raise ConversionError(f"要转换的值必须是整数，当前是 {value!r}")
    if value < 0:
        raise ConversionError(f"只支持非负整数，暂不支持负数（当前是 {value}）")
    return value


def parse_value(text, base: int) -> int:
    """把 ``base`` 进制的字符串解析成十进制整数。

    >>> parse_value("9C", 16)
    156
    >>> parse_value("10011100", 2)
    156

    允许前后空格和大小写混写（``"ff"`` 与 ``"FF"`` 等价）；
    其它情况（空串、负号、超出该进制的字符）都会抛 ConversionError。
    """

    check_base(base)

    if text is None:
        raise ConversionError("请输入要转换的数字")
    if not isinstance(text, str):
        text = str(text)

    cleaned = text.strip()
    if not cleaned:
        raise ConversionError("请输入要转换的数字")

    if cleaned.startswith(("-", "＋", "+")):
        raise ConversionError("只支持非负整数，请输入不带正负号的数字")

    cleaned = cleaned.upper()
    usable = DIGITS[:base]

    value = 0
    for position, char in enumerate(cleaned, start=1):
        if char not in usable:
            raise ConversionError(
                f"第 {position} 个字符「{char}」不是 {base} 进制的数字"
                f"（{base} 进制只能用 {usable}）"
            )
        value = value * base + DIGITS.index(char)

    return value


def validate(text, base: int) -> str | None:
    """检查输入是否合法：合法返回 None，不合法返回错误提示文字。

    界面层用这个函数决定「开始演示」按钮是否可点：

    >>> validate("156", 10) is None
    True
    >>> validate("1G", 16)
    '第 2 个字符「G」不是 16 进制的数字（16 进制只能用 0123456789ABCDEF）'
    """

    try:
        parse_value(text, base)
    except ConversionError as exc:
        return str(exc)
    return None


def digits_of(value: int, base: int) -> list[str]:
    """把十进制整数转成 ``base`` 进制的各位字符，最高位在前。

    >>> digits_of(156, 2)
    ['1', '0', '0', '1', '1', '1', '0', '0']
    """

    check_value(value)
    check_base(base)

    if value == 0:
        return ["0"]

    characters: list[str] = []
    remaining = value
    while remaining:
        remaining, remainder = divmod(remaining, base)
        characters.append(DIGITS[remainder])

    characters.reverse()
    return characters


def format_value(value: int, base: int) -> str:
    """十进制整数 → ``base`` 进制字符串（大写）。

    >>> format_value(156, 16)
    '9C'
    """

    return "".join(digits_of(value, base))


def to_base(value: int, base: int) -> str:
    """十进制 → 任意进制，等价于 :func:`format_value`。"""

    return format_value(value, base)


def from_base(text, base: int) -> int:
    """任意进制 → 十进制，等价于 :func:`parse_value`。"""

    return parse_value(text, base)


def division_steps(value: int, base: int) -> list[tuple[int, int, int]]:
    """「除基取余」的每一步原始数据，供 :mod:`core.steps` 生成文字。

    返回 ``[(被除数, 商, 余数), ...]``，顺序就是计算顺序——
    也就是余数从低位到高位。被除数为 0 时返回单条 ``[(0, 0, 0)]``。

    >>> division_steps(156, 2)[0]
    (156, 78, 0)
    >>> len(division_steps(156, 2))
    8
    """

    check_value(value)
    check_base(base)

    if value == 0:
        return [(0, 0, 0)]

    steps: list[tuple[int, int, int]] = []
    remaining = value
    while remaining:
        quotient, remainder = divmod(remaining, base)
        steps.append((remaining, quotient, remainder))
        remaining = quotient
    return steps


def convert_text(text, src_base: int, dst_base: int) -> str:
    """一步完成进制转换，返回结果字符串。

    界面层请用 :func:`convert`（返回 :class:`Conversion` 对象），
    这里保留纯字符串版本，方便脚本和命令行使用。

    >>> convert_text("156", 10, 2)
    '10011100'
    >>> convert_text("10011100", 2, 16)
    '9C'
    """

    value = parse_value(text, src_base)
    return format_value(value, dst_base)


# ============ 界面契约层，ui/ 依赖这些名字 ============

BASE_NAMES = {2: "二进制", 8: "八进制", 10: "十进制", 16: "十六进制"}
SUPPORTED_BASES = (2, 8, 10, 16)

#: 界面允许输入 0b / 0o / 0x 前缀，前缀必须与所选源进制一致
_PREFIXES = (("0X", 16), ("0B", 2), ("0O", 8))


def parse_number(text, base: int) -> int:
    """界面入口：在 :func:`parse_value` 之上容忍前缀、空格和下划线。

    输入 ``0xFF`` 且源进制选 16 时能直接解析；前缀和所选进制不一致时
    给出明确提示，而不是只报「x 不是数字」。

    >>> parse_number("0xFF", 16)
    255
    >>> parse_number("1 0011 100", 2)
    156
    """

    check_base(base)

    if text is None:
        raise ConversionError("请输入要转换的数字")

    compact = str(text).strip().replace(" ", "").replace("_", "")
    if not compact:
        raise ConversionError("请输入要转换的数字")

    upper = compact.upper()
    for prefix, prefix_base in _PREFIXES:
        if upper.startswith(prefix):
            if base != prefix_base:
                raise ConversionError(
                    f"前缀 {prefix} 表示{BASE_NAMES[prefix_base]}，"
                    f"与所选源进制（{BASE_NAMES[base]}）不一致"
                )
            rest = compact[2:]
            if not rest:
                raise ConversionError(f"前缀 {prefix} 后面缺少数字")
            return parse_value(rest, base)

    return parse_value(compact, base)


format_number = format_value


@dataclass(frozen=True)
class Step:
    """表格里的一行：序号、被除数、除数、商、余数与中文说明。"""

    index: int
    dividend: int
    divisor: int
    quotient: int
    remainder: int
    note: str = ""

    @property
    def equation(self) -> str:
        return f"{self.dividend} ÷ {self.divisor} = {self.quotient}"

    @property
    def remainder_digit(self) -> str:
        return DIGITS[self.remainder]


@dataclass(frozen=True)
class Conversion:
    """一次完整转换的结果，界面拿到后只做展示。"""

    raw_input: str
    source_base: int
    target_base: int
    decimal: int
    digits: str
    steps: tuple
    verification: str

    @property
    def source_text(self) -> str:
        return format_number(self.decimal, self.source_base)


def convert(text, src_base: int, dst_base: int) -> Conversion:
    """界面调用的主入口：返回带 steps / digits / verification 的 Conversion。

    >>> result = convert("156", 10, 2)
    >>> result.digits, len(result.steps)
    ('10011100', 8)
    >>> convert("0xFF", 16, 2).digits
    '11111111'
    """

    try:  # 作为包导入：ui/ 与 unittest 的正常路径
        from .steps import (
            build_division_steps,
            build_expansion_steps,
            format_expansion,
        )
    except ImportError:  # 当脚本/doctest 直接加载本文件时没有父包
        from core.steps import (  # type: ignore[no-redef]
            build_division_steps,
            build_expansion_steps,
            format_expansion,
        )

    check_base(src_base)
    check_base(dst_base)
    value = parse_number(text, src_base)
    digits = format_number(value, dst_base)

    rows = build_division_steps(value, dst_base)
    steps = tuple(
        Step(
            index=row["index"],
            dividend=row["dividend"],
            divisor=row["divisor"],
            quotient=row["quotient"],
            remainder=row["remainder"],
            note=row["note"],
        )
        for row in rows
    )
    verification = format_expansion(
        build_expansion_steps(digits, dst_base), value
    )

    return Conversion(
        raw_input=(text or "").strip(),
        source_base=src_base,
        target_base=dst_base,
        decimal=value,
        digits=digits,
        steps=steps,
        verification=verification,
    )

# ============ 契约层结束 ============
