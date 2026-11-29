# BarCheck · 行情体检

回测之前，先检查输入行情。一只股票同一天出现两次、收盘价高于当天最高价、复权价格列里混入空值，都可能改变回测结果。BarCheck 读取 CSV，报告问题所在的原始行号、代码和字段。它在本机运行，只读输入文件。

## 一分钟试用

需要 Python 3.10 或更高版本。克隆仓库后，在项目目录运行。以下示例使用手写的演示数据。

```sh
git clone https://github.com/Eric-alt-beep/111.git
cd 111/market-barcheck
python -m barcheck examples/clean.csv
python -m barcheck examples/broken.csv
python -m barcheck --wide examples/wide.csv
```

`broken.csv` 包含 6 行行情。检查会报告 4 个错误和 1 条警告。比如，第 4 行与第 3 行是同一标的同一天的两条记录，工具会同时标出这两个位置。

```text
line 4  ERROR  duplicate_bar  ALPHA / date  2024-01-03 first appeared on line 3.
```

Windows 也可以用 `py` 替代 `python`。日常反复使用时，可以在这个目录执行 `python -m pip install .`，之后在任意目录用 `barcheck 行情.csv`。

## 两种输入

| 数据布局 | CSV 表头示例 | 命令 |
| --- | --- | --- |
| 长表，每行是一个标的的一根日线 | `Date,Symbol,Open,High,Low,Close,Volume` | `python -m barcheck stocks.csv` |
| 宽表，每个标的一列价格 | `Date,SPY,QQQ,IWM` | `python -m barcheck --wide etfs.csv` |

使用 UTF-8 编码（可带 BOM）、英文逗号和 `YYYY-MM-DD` 格式的日期。只含一个标的的长表可以省略整列 `Symbol`。宽表中的价格应使用一致的口径，例如各列都是复权收盘价。

## 看懂报告

按代码分别检查交易日重复和倒序，因此同一天出现不同行情代码是正常的。工具也会检查日期、价格、成交量，以及开盘和收盘是否落在当日高低价范围内。发现倒序时，请先核对数据源排序，再决定是否按日期重排；发现重复时，请核对来源再决定保留哪条。

终端先展示前 25 条问题。以下命令把全部问题写入一个单独的 JSON 文件，适合提交回测作业之前自动检查。

```sh
python -m barcheck --json --strict prices.csv > report.json
```

退出码 `0` 表示通过，`1` 表示发现错误（指定 `--strict` 时警告也会导致失败），`2` 表示命令参数或输入读取失败。行号从 1 开始，包含表头。检查通过表示文件符合这些结构和数值规则；是否漏了一个完整交易日、分红拆股是否复权正确，仍需交易日历或独立行情源核对。

在项目目录运行 `python -m unittest discover -s tests -v` 可执行测试。
