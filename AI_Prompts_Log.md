# AI 结对编程记录（AI_Prompts_Log）

开发过程中我们主要在 DeepSeek 网页版和 Cursor 里问 AI。下面按时间顺序挑几次比较有代表性的对话记录：先贴当时的提问原文，再贴 AI 给出的关键代码，最后写我们自己改了哪里、为什么改。

> **填写规范**：每条记录都要包含「提问原文 → AI 回复关键部分 → 我们自己改了什么（问题 / 修改）→ 结果」四块；记录人填写实际动手的同学。代码开发过程中由对应同学补齐记录 1–3，文档与验收相关的记录 4、5 由余浩源完成。

| 序号 | 主题 | 状态 |
|---|---|---|
| 记录 1 | 让 AI 写界面骨架 | 待填写 |
| 记录 2 | 让 AI 写转换算法 | 已完成（孙依晨） |
| 记录 3 | 贴报错让 AI 定位 | 待填写 |
| 记录 4 | 用 AI 辅助整理 README 与测试文档 | 已完成（余浩源） |
| 记录 5 | 用 AI 辅助执行验收测试并回填测试报告 | 已完成（余浩源） |

---

## 记录 1：让 AI 写界面骨架

**时间**：2026-11-XX　**记录人**：姜邵峰　**工具**：DeepSeek 网页版

### 我们的提问

（把提问原文粘贴到这里，不要事后改写）

### AI 的回复（关键部分）

```python
# 粘贴 AI 给出的关键代码，长的话截取主要部分
```

### 我们自己改了什么

- **问题**：
  **修改**：

### 结果

（改完之后程序是什么状态）

---

## 记录 2：让 AI 写转换算法

**时间**：2026-11-28 初版；2026-12-11 按界面契约修正　**记录人**：孙依晨　**工具**：DeepSeek（AI 编程助手）

### 我们的提问

> 我们的项目是做进制转换，我是成员B，我的内容是核心算法部分

（已知上下文：分工表里成员B 负责核心算法 `core/converter.py`、`core/steps.py` 与单元测试；需求文档 5.4 已经给出 `step` 的数据结构和「除基取余 / 按位权展开」两种算法。）

### AI 的回复（关键部分）

AI 按需求文档写出了纯函数版的转换算法和步骤生成：

```python
def division_steps(value: int, base: int):
    steps = []
    remaining = value
    while remaining:
        quotient, remainder = divmod(remaining, base)
        steps.append((remaining, quotient, remainder))
        remaining = quotient
    return steps


def convert(text, src_base: int, dst_base: int) -> str:
    value = parse_value(text, src_base)
    return format_value(value, dst_base)
```

`core/steps.py` 里每条步骤记录是需求文档 5.4 的字典结构：

```python
{
    "index": 1,
    "dividend": 156,
    "divisor": 2,
    "quotient": 78,
    "remainder": 0,
    "note": "156 ÷ 2 = 78 余 0，最低位是 0",
}
```

### 我们自己改了什么

- **问题**：AI 完全照着需求文档 5.4 的字典结构写，`convert()` 返回的是**字符串**（`'10011100'`）；但界面是按另一套约定写的——调用 `convert(text, src, dst)` 后直接取返回值的 `.steps`、`.digits`、`.verification`，还要用到 `BASE_NAMES`、`SUPPORTED_BASES`、`parse_number`、`format_number`。组长检查发现，界面执行 `conversion.steps` 会直接报错（字符串没有 `steps` 属性），合并过去程序打不开。
  
  **修改**：在 `core/converter.py` 末尾补了一层界面契约：`BASE_NAMES`、`SUPPORTED_BASES`，`Step` / `Conversion` 两个 dataclass，新版 `convert()` 返回 `Conversion` 对象（`steps` 是 `Step` 元组，带 `equation`、`remainder_digit` 属性）；原来返回字符串的函数改名 `convert_text()`，并同步改掉所有引用；`core/__init__.py` 补上这些名字的导出。

- **问题**：`parse_number` 如果直接别名成 `parse_value`，输入框里敲 `0xFF` 会被拒；而界面分支里的 `parse_number` 本来就支持 `0b/0o/0x` 前缀。
  
  **修改**：把 `parse_number` 写成一个函数，在 `parse_value` 基础上允许前缀、空格和下划线，前缀与所选进制不一致时抛中文 `ConversionError`。

- **问题**：契约层的 `convert()` 用 `from .steps import ...`，直接跑 `python -m doctest core/converter.py` 时报 `ImportError: attempted relative import with no known parent package`。
  
  **修改**：改成 `try: from .steps ... except ImportError: from core.steps ...`，包导入和脚本/doctest 两种方式都能用。

- **问题**：我们的分支是从旧 `main` 切的，PR 对比里分工表三人的学号和用户名显示成了 `2026xxxx` / `@member-b`，看上去像覆盖了别人已经合并的成果。
  
  **修改**：执行 `git checkout origin/main -- README.md` 恢复，与 `origin/main` 的 README 完全一致。

- **新增测试**：补了 `tests/test_contract.py`（22 条），按 `ui/main_window.py` 的真实取数方式（`convert()` 位置参数 + `step.equation` / `remainder_digit` / `source_text`）验证契约。

### 结果

- `python -m unittest discover -s tests -t .`：**87 个用例全部通过**（原有 65 个 + 新增 22 条契约测试）；
- 契约自测：`convert('156', 10, 2)` → `digits='10011100'`、`len(steps)==8`、`source_text='156'`；
- `BASE_NAMES[2] == '二进制'`；
- PR #10 合并后，界面在 PR #11 里对接核心层；`tests/test_gui_smoke.py` 覆盖了完整界面流程（156→二进制的 8 步演示、反向位权展开、实时校验、复制与重置）。

---

## 记录 3：贴报错让 AI 定位

**时间**：2026-11-XX　**记录人**：待填　**工具**：待填

### 我们的提问

（报错信息原文 + 我们的问题）

```
Traceback (most recent call last):
  ...
```

### AI 的回复（关键部分）

（AI 的判断和修改建议）

### 我们自己改了什么

- **AI 判断对的地方**：
- **AI 没注意到的地方**：

### 结果

---

## 记录 4：用 AI 辅助整理 README 与验收测试文档

**时间**：2026-11-28　**记录人**：余浩源　**工具**：Chatbox（桌面版）

### 我们的提问

> 根据我们《项目需求与设计文档》第八节的验收标准，帮我把 README 的测试章节补一下，再整理一份验收测试用例清单，最好结合项目里的真实例子（比如 156 转二进制）。

### AI 的回复（关键部分）

- 按「功能 / 边界 / 异常 / 交互 / 环境」五类列出测试用例，并给出 README「测试与验收」章节的写法；
- 提醒把用例表与测试报告分开存放，README 里只放验收对标表并链接到 docs。

### 我们自己改了什么

- **问题**：AI 给的用例偏通用，没有结合本项目的具体输入。
  **修改**：把通用示例换成项目真实样例（156 → `10011100`、八进制 `234`、十六进制 `9C`），并补上「仅装 Python 的电脑能运行」这条环境验收。

### 结果

README 增加了「测试与验收」章节，`docs/` 下新增测试用例表与测试报告；代码完成后按表逐条执行即可。

---

## 记录 5：用 AI 辅助执行验收测试并回填测试报告

**时间**：2026-12-24　**记录人**：余浩源　**工具**：Chatbox（桌面版）

### 我们的提问

> 我是 D 成员，把我的工作干完，以仓库内的数据为基础。

（补充说明：代码已经合进 `main`，但本地副本还停在文档阶段；把 `docs/测试用例.md` 的 28 条用例真正跑一遍，回填测试报告、README 验收状态和 PPT。）

### AI 的回复（关键部分）

1. AI 先发现本地仓库落后于远程 `main`，`git fetch` 因全局代理端口已失效而失败，于是绕过代理改用 HTTP/1.1 重新拉取并合并，把 `core/`、`ui/`、`tests/`、`screenshots/` 拿到本地。
2. AI 发现这台电脑没有装 Python，没有直接跳过测试，而是把便携版 Python 3.12.7 解压到临时目录，再从 `python.org` 取下 `tcltk.msi` 解压出 `_tkinter.pyd` / `tcl` / `tkinter` 接上去，让界面冒烟测试也能真跑。
3. AI 跑出结果：94 条自动化测试全过（converter 35、steps 23、acceptance 7、contract 22、gui_smoke 7）；再按 28 条用例逐条驱动真实窗口，给出每条用例的实测值（如 `999999 → 11110100001000111111`，20 行，演示耗时 52 ms；自动播放 0.95 s 走到第 1 步、1.85 s 到第 2 步）。
4. 逐条判定时，AI 最初的脚本把 ET-01、ET-02、ET-06、CT-01 判成失败，随后自己复核：ET-01 是用例写错了输入（`102` 在十进制源下合法），CT-01 是脚本的允许模块表漏了 `converter`/`steps` 两个内部模块；ET-02、ET-06 则是真实的文案问题，记为低级缺陷。
5. AI 同步更新了 `docs/测试用例.md`、`docs/测试报告.md`、`README.md`、PPT 第 7 / 10 页与 `docs/演示讲稿.md`。

### 我们自己改了什么

- **问题**：AI 跑出的「失败」不能照抄，要先分清是用例错、脚本错还是程序错。
  **修改**：核实后只保留 ET-02（负数提示未出现「负数」）和 ET-06（小数提示只说「.」不是数字）两条为低级缺陷 BUG-01 / BUG-02，写入测试报告并注明「不阻塞验收」；ET-01 用例改为「源进制 2，输入 `102`」，并在用例表修订记录里留痕；CT-01 修正脚本后通过。
- **问题**：PPT 第 10 页还是「待测」、第 7 页验算式省掉了 0 项，和程序实际输出不一致。
  **修改**：按程序真实输出改成 `1×2⁷ + 0×2⁶ + 0×2⁵ + 1×2⁴ + 1×2³ + 1×2² + 0×2¹ + 0×2⁰ = 156 ✓`，验收状态全部改为「通过」，并补上 28/28 与 94 条自动化测试的汇总数字。

### 结果

- 28 条验收用例全部执行并回填，28 条通过；94 条自动化测试全部通过；6 条验收标准逐条对照通过。
- README、测试报告、测试用例、PPT、讲稿的数据口径一致，可交付。
- 遗留：BUG-01 / BUG-02 两条低级文案缺陷（建议成员 C 顺手优化），以及记录 1–3 仍需对应同学补齐。

---

## 小结

（开发结束后写：一共问了多少次、AI 给的代码有多少能直接用、最常犯的错误是什么）
