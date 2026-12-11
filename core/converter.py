# -*- coding: utf-8 -*-
"""进制转换核心算法。

本模块只负责计算，不导入任何界面库；界面层（ui/）通过 convert()
拿到 Conversion 对象后只做展示，因此算法可以脱离 Tkinter 单独测试。

对外接口::

    result = convert("156", 10, 2)
    result.digits        # "10011100"
    result.steps         # 8 条“除基取余”记录
    result.verification  # "1×2^7 + ... + 0×2^0 = 156"
"""

from __future__ import annotations

from dataclasses import dataclass, replace

# 各进制用到的数字字符，下标正好等于数值（10 -> "A"）
DIGITS = "0123456789ABCDEF"

# 界面下拉框允许选择的进制
SUPPORTED_BASES = (2, 8, 10, 16)

# 进制的中文名称，用于提示信息和结果区
BASE_NAMES = {2: "二进制", 8: "八进制", 10: "十进制", 16: "十六进制"}


class ConversionError(ValueError):
    """输入非法。message 为中文，可以直接弹窗显示给用户。"""


@dataclass(frozen=True)
class Step:
    """一步“除基取余”的完整记录。"""

    index: int      # 步骤序号，从 1 开始
    dividend: int   # 被除数
    divisor: int    # 除数（目标进制）
    quotient: int   # 商
    remainder: int  # 余数（十进制数值）
    note: str = ""  # 中文说明，由 build_steps() 填充

    @property
    def equation(self) -> str:
        """返回“156 ÷ 2 = 78”形式的算式。"""
        return f"{self.dividend} ÷ {self.divisor} = {self.quotient}"

    @property
    def remainder_digit(self) -> str:
        """余数在目标进制中的字符，例如 10 -> 'A'。"""
        return DIGITS[self.remainder]


@dataclass(frozen=True)
class Conversion:
    """一次完整转换的结果，界面直接消费这个对象。"""

    raw_input: str
    source_base: int
    target_base: int
    decimal: int               # 先统一换算成十进制
    digits: str                # 目标进制的数字串
    steps: tuple[Step, ...]    # 除基取余步骤，按低位到高位排列
    verification: str          # 按位权展开的验算式

    @property
    def source_text(self) -> str:
        """输入数字在源进制下的规范写法（去掉前缀、空格）。"""
        return format_number(self.decimal, self.source_base)


def _check_base(base: int) -> None:
    """确认进制在当前范围内。"""
    if base not in SUPPORTED_BASES:
        raise ConversionError(f"不支持的进制：{base}，只能选择 2、8、10、16。")


def parse_number(text: str, base: int) -> int:
    """把 text 按 base 解析成十进制整数；输入非法时抛中文提示。"""
    _check_base(base)
    raw = (text or "").strip().replace(" ", "").replace("_", "")
    if not raw:
        raise ConversionError("请先输入要转换的数字。")
    if raw.startswith("-"):
        raise ConversionError("本演示器只处理非负整数，请不要输入负号。")

    upper = raw.upper()
    # 允许 0b / 0o / 0x 前缀，但必须与所选源进制一致
    for prefix, prefix_base in (("0X", 16), ("0B", 2), ("0O", 8)):
        if upper.startswith(prefix):
            if base != prefix_base:
                raise ConversionError(
                    f"前缀 {prefix} 表示{BASE_NAMES[prefix_base]}，"
                    f"与所选源进制（{BASE_NAMES[base]}）不一致。"
                )
            upper = upper[2:]
            break

    if not upper:
        raise ConversionError("请在前缀后面补上具体的数字。")

    allowed = DIGITS[:base]
    for char in upper:
        if char not in allowed:
            raise ConversionError(
                f"「{char}」不是{BASE_NAMES[base]}的有效数字，只能使用：{allowed}。"
            )
    return int(upper, base)


def format_number(value: int, base: int) -> str:
    """把十进制整数 value 转成 base 进制的数字串。"""
    _check_base(base)
    if value < 0:
        raise ConversionError("本演示器只处理非负整数。")
    if value == 0:
        return "0"

    chars: list[str] = []
    while value > 0:
        value, remainder = divmod(value, base)
        chars.append(DIGITS[remainder])
    return "".join(reversed(chars))


def build_steps(value: int, base: int) -> tuple[Step, ...]:
    """生成“除基取余”的每一步，余数按低位到高位排列。"""
    _check_base(base)
    if value == 0:
        # 0 是个特例：补一行，保证表格里始终有内容
        return (Step(1, 0, base, 0, 0, "被除数为 0，直接得到一位 0"),)

    steps: list[Step] = []
    dividend = value
    while dividend > 0:
        quotient, remainder = divmod(dividend, base)
        steps.append(Step(len(steps) + 1, dividend, base, quotient, remainder))
        dividend = quotient

    # 补上每一步的中文说明：余数在第几位、为何结束
    described: list[Step] = []
    for step in steps:
        digit = step.remainder_digit
        if step.quotient == 0:
            note = f"商为 0，余数 {digit} 是最高位，计算结束"
        elif step.index == 1:
            note = f"余数 {digit} 是最低位"
        else:
            note = f"余数 {digit}，从右往左第 {step.index} 位"
        described.append(replace(step, note=note))
    return tuple(described)


def build_verification(digits: str, base: int, decimal: int) -> str:
    """按位权展开生成验算式，例如 1×2^7 + ... + 0×2^0 = 156。"""
    if decimal == 0:
        return "0 = 0"

    length = len(digits)
    terms: list[str] = []
    for position, char in enumerate(digits):
        weight = DIGITS.index(char)
        power = length - 1 - position
        terms.append(f"{weight}×{base}^{power}")
    return " + ".join(terms) + f" = {decimal}"


def convert(text: str, source_base: int, target_base: int) -> Conversion:
    """完整流程：源进制 → 十进制 → 目标进制（带除基取余步骤）。"""
    _check_base(source_base)
    _check_base(target_base)

    value = parse_number(text, source_base)
    digits = format_number(value, target_base)
    steps = build_steps(value, target_base)
    verification = build_verification(digits, target_base, value)

    return Conversion(
        raw_input=(text or "").strip(),
        source_base=source_base,
        target_base=target_base,
        decimal=value,
        digits=digits,
        steps=steps,
        verification=verification,
    )
