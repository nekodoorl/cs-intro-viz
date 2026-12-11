"""把 :mod:`core.converter` 的计算结果整理成界面能直接显示的步骤文字。

界面表格的列是「序号 / 算式 / 商 / 余数 / 说明」，本模块负责把数字变成
这些文字；界面层只负责摆放控件，不做任何字符串拼接。

三个主要函数：

``build_division_steps(value, base)``
    十进制转其它进制：逐行「除基取余」的记录。

``build_expansion_steps(digits, base)``
    其它进制转十进制：按位权展开的记录。

``explain(text, src_base, dst_base)``
    一次完整转换的全部信息（步骤 + 结果 + 验算），界面调这一个就够。

数据结构遵循需求文档 5.4 节：

    step = {
        "index": 1,
        "dividend": 156,
        "divisor": 2,
        "quotient": 78,
        "remainder": 0,
        "note": "156 ÷ 2 = 78 余 0，最低位是 0",
    }

命令行演示（不需要界面就能看完整过程）：

    python -m core.steps 156 10 2
    python -m core.steps 10011100 2 10
"""

from __future__ import annotations

import sys

try:  # 作为包导入：python -m core.steps / from core import steps
    from core.converter import (
        DIGITS,
        ConversionError,
        check_base,
        digits_of,
        division_steps,
        format_value,
        parse_value,
    )
except ImportError:  # 直接当脚本跑：python core/steps.py
    from converter import (  # type: ignore[no-redef]
        DIGITS,
        ConversionError,
        check_base,
        digits_of,
        division_steps,
        format_value,
        parse_value,
    )

#: 上标数字，用来显示位权，例如 2⁷
SUPERSCRIPT_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"


def superscript(number: int) -> str:
    """把整数转成上标写法：7 → '⁷'，12 → '¹²'。"""

    if number < 0:
        raise ConversionError(f"位权不能是负数（当前是 {number}）")
    return "".join(SUPERSCRIPT_DIGITS[int(char)] for char in str(number))


def _remainder_text(remainder: int) -> str:
    """余数的显示文字：10 以上同时给出字母，例如 '10（A）'。"""

    if remainder < 10:
        return str(remainder)
    return f"{remainder}（{DIGITS[remainder]}）"


def build_division_steps(value: int, base: int) -> list[dict]:
    """生成「除基取余」的逐行记录，供界面表格直接显示。

    >>> rows = build_division_steps(156, 2)
    >>> rows[0]["note"]
    '156 ÷ 2 = 78 余 0，最低位是 0'
    >>> len(rows)
    8
    """

    raw_steps = division_steps(value, base)

    rows: list[dict] = []
    for index, (dividend, quotient, remainder) in enumerate(raw_steps, start=1):
        head = f"{dividend} ÷ {base} = {quotient} 余 {_remainder_text(remainder)}"

        if value == 0:
            note = f"{head}，被除数是 0，任何进制下结果都是 0，不需要做除法"
        elif index == 1:
            note = f"{head}，最低位是 {DIGITS[remainder]}"
        elif quotient == 0:
            note = f"{head}，商为 0，除法结束，把余数倒过来拼成结果"
        else:
            note = f"{head}，继续除以 {base}"

        rows.append(
            {
                "index": index,
                "dividend": dividend,
                "divisor": base,
                "quotient": quotient,
                "remainder": remainder,
                "note": note,
            }
        )

    return rows


def build_expansion_steps(digits, base: int) -> list[dict]:
    """生成「按位权展开」的逐行记录（从最高位到最低位）。

    ``digits`` 可以是 ``"10011100"`` 或 ``['1', '0', ...]``。

    >>> rows = build_expansion_steps("10011100", 2)
    >>> rows[0]["term"]
    '1×2⁷'
    >>> sum(row["value"] for row in rows)
    156
    """

    check_base(base)

    if isinstance(digits, str):
        characters = list(digits.strip().upper())
        if not characters:
            raise ConversionError("请输入要展开的数字")
    else:
        characters = [str(digit).upper() for digit in digits]
        if not characters:
            raise ConversionError("请输入要展开的数字")

    usable = DIGITS[:base]
    length = len(characters)

    rows: list[dict] = []
    for index, char in enumerate(characters, start=1):
        if char not in usable:
            raise ConversionError(
                f"「{char}」不是 {base} 进制的数字（{base} 进制只能用 {usable}）"
            )

        power = length - index
        digit = DIGITS.index(char)
        weight = base**power
        contribution = digit * weight

        rows.append(
            {
                "index": index,
                "power": power,
                "digit": digit,
                "term": f"{char}×{base}{superscript(power)}",
                "value": contribution,
                "note": (
                    f"从右往左第 {power} 位，位权是 {base}{superscript(power)}，"
                    f"{char}×{weight} = {contribution}"
                ),
            }
        )

    return rows


def format_expansion(rows: list[dict], total: int) -> str:
    """把展开记录拼成一行验算式。

    >>> format_expansion(build_expansion_steps("10011100", 2), 156)
    '1×2⁷ + 0×2⁶ + 0×2⁵ + 1×2⁴ + 1×2³ + 1×2² + 0×2¹ + 0×2⁰ = 156'
    """

    if not rows:
        return f"= {total}"
    return " + ".join(row["term"] for row in rows) + f" = {total}"


def explain(text, src_base: int, dst_base: int) -> dict:
    """一次完整转换的全部信息，界面调这一个函数就够。

    返回 ``dict``：

    - ``steps``：除法记录（十进制 → 其它进制时才有，否则为 ``[]``）
    - ``expansion``：位权展开记录（其它进制 → 十进制时才有，否则为 ``[]``）
    - ``result``：结果字符串
    - ``decimal_value``：输入的十进制值
    - ``verification``：``{"rows", "text", "ok"}``，结果的验算

    >>> report = explain("156", 10, 2)
    >>> report["result"], len(report["steps"]), report["verification"]["ok"]
    ('10011100', 8, True)
    """

    value = parse_value(text, src_base)
    result = format_value(value, dst_base)

    expansion: list[dict] = []
    if src_base != 10:
        expansion = build_expansion_steps(digits_of(value, src_base), src_base)

    steps: list[dict] = []
    if dst_base != 10:
        steps = build_division_steps(value, dst_base)

    # 验算：把结果再按位权展开，看看能不能加回原来的十进制数
    if dst_base != 10:
        verification_rows = build_expansion_steps(digits_of(value, dst_base), dst_base)
        verification_ok = sum(row["value"] for row in verification_rows) == value
        verification_text = format_expansion(verification_rows, value)
    else:
        verification_rows = []
        verification_ok = parse_value(result, dst_base) == value
        verification_text = f"{result}（{dst_base} 进制）= {value}（十进制）"

    return {
        "input": text,
        "source_base": src_base,
        "target_base": dst_base,
        "decimal_value": value,
        "steps": steps,
        "expansion": expansion,
        "result": result,
        "verification": {
            "rows": verification_rows,
            "text": verification_text,
            "ok": verification_ok,
        },
    }


def _print_report(report: dict) -> None:
    """命令行演示用：把 explain() 的结果打印成表格。"""

    source, target = report["source_base"], report["target_base"]
    print(f"输入：{report['input']}（{source} 进制）→ 目标 {target} 进制")
    print()

    if report["expansion"]:
        print(f"按位权展开成十进制（{source} 进制 → 10 进制）：")
        for row in report["expansion"]:
            print(f"  {row['index']:>2}. {row['term']:<10} = {row['value']:<6} {row['note']}")
        print(f"  合计：{report['decimal_value']}")
        print()

    if report["steps"]:
        print(f"除基取余（10 进制 → {target} 进制）：")
        print(f"  {'序号':<4}{'算式':<24}{'商':<8}{'余数':<8}说明")
        for row in report["steps"]:
            formula = f"{row['dividend']} ÷ {row['divisor']} = {row['quotient']} 余 {row['remainder']}"
            print(
                f"  {row['index']:<6}{formula:<24}{row['quotient']:<8}"
                f"{row['remainder']:<8}{row['note']}"
            )
        print()

    print(f"结果：{report['result']}（{target} 进制）")
    print(f"验算：{report['verification']['text']}")
    print(f"验算结论：{'通过' if report['verification']['ok'] else '不通过'}")


def main(argv: list[str] | None = None) -> int:
    """命令行入口：``python -m core.steps 156 10 2``。"""

    arguments = list(sys.argv[1:] if argv is None else argv)

    if len(arguments) == 1:
        text, src_base, dst_base = arguments[0], "10", "2"
    elif len(arguments) == 3:
        text, src_base, dst_base = arguments
    else:
        print("用法：python -m core.steps <数字> [源进制] [目标进制]")
        print("示例：python -m core.steps 156 10 2")
        print("      python -m core.steps 10011100 2 10")
        return 2

    try:
        report = explain(text, int(src_base), int(dst_base))
    except (ConversionError, ValueError) as exc:
        print(f"输入有误：{exc}")
        return 1

    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
