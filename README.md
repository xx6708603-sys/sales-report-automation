# sales-report-automation

[![Tests](https://img.shields.io/badge/tests-191%20passing-brightgreen)](tests/)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)
[![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)](pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

零依赖销售报表自动化：把订单 CSV 变成清洗后的订单、MoM/YoY/QoQ 增长、漏斗转化、队列留存、营收异常、趋势预测与 Excel 安全导出，一条命令出管理层报告。

## 3 步上手

```bash
# 1. 跑示例（内置样本数据，零配置）
PYTHONPATH=src python3 examples/demo.py

# 2. 对自己的订单 CSV 出管理层报告
PYTHONPATH=src python3 -m sales_report_automation executive orders.csv --funnel visits=1200,leads=480,orders=60 --out executive.md

# 3. 导出 Excel 安全 CSV（UTF-8 BOM + 公式注入防护）
PYTHONPATH=src python3 -m sales_report_automation export orders.csv --kind all --out-dir exports
```

订单 CSV 表头：`order_id,date,product,channel,salesperson,quantity,amount`（金额可带 ¥/$/千分位，日期支持多种格式，坏行逐行报告原因不中断）。

## 功能表

| 功能 | 说明 | 版本 |
| --- | --- | --- |
| 订单清洗导入 | 金额/日期/数量规范化、缺失/非正/重复逐行拒绝并给原因 | v1 |
| 多维汇总 | 按产品/渠道/销售员汇总金额、单数、数量、客单价 | v1 |
| 月度对比与目标达成 | MoM/YoY 对比、目标达成率与缺口 | v1 |
| Markdown 销售报告 | 总览 + 分维表 + 月度对比 + 目标达成 + 拒绝行清单 | v1 |
| 多周期增长 | MoM/YoY/QoQ、季度对比、滚动 3 月、CAGR、零基数显式语义 | v2 新增 |
| 漏斗转化分析 | 步转化率、总转化、流失排名、数据质量告警、目标反推所需流量 | v2 新增 |
| 队列留存 | 首购月队列、按月偏移留存率与收入、复购率 | v2 新增 |
| 营收异常检测 | 日营收 z-score 与 IQR 双法，阈值可配，缺口日补零 | v2 新增 |
| 趋势预测与回测 | 线性趋势 + 移动平均混合、残差预测区间、留出回测 MAPE | v2 新增 |
| Excel 安全导出 | UTF-8 BOM、CRLF、公式注入防护（=/+/-/@ 前缀加引号） | v2 新增 |
| 管理层报告 | 增长、头部贡献、漏斗、留存、异常、预测与回测误差一页合一 | v2 新增 |
| CLI | summary/compare/funnel/cohort/anomaly/forecast/export/report/executive 九个子命令 | v2 新增 |

## 示例输出

运行 `PYTHONPATH=src python3 examples/demo.py` 的逐字输出：

```text
Accepted: 6  Rejected: 3
  row 8: duplicate_order_id
  row 9: missing_field:salesperson
  row 10: non_positive_amount

# Sales Report

## Overview

- Total amount: 2,330.00
- Orders: 6
- Quantity sold: 13
- Average order value: 388.33
- Rejected rows: 3

## By Product

| Key | Amount | Orders | Quantity | Avg Order Value |
| --- | ---: | ---: | ---: | ---: |
| Widget | 1,220.00 | 3 | 6 | 406.67 |
| Gadget | 1,110.00 | 3 | 7 | 370.00 |

## By Channel

| Key | Amount | Orders | Quantity | Avg Order Value |
| --- | ---: | ---: | ---: | ---: |
| online | 1,640.00 | 3 | 9 | 546.67 |
| retail | 370.00 | 2 | 2 | 185.00 |
| partner | 320.00 | 1 | 2 | 320.00 |

## By Salesperson

| Key | Amount | Orders | Quantity | Avg Order Value |
| --- | ---: | ---: | ---: | ---: |
| Alice | 1,640.00 | 3 | 9 | 546.67 |
| Bob | 370.00 | 2 | 2 | 185.00 |
| Carol | 320.00 | 1 | 2 | 320.00 |

## Monthly Comparison (MoM / YoY)

| Month | Amount | MoM Change | MoM Rate | YoY Change | YoY Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2025-02 | 550.00 | n/a | n/a | n/a | n/a |
| 2026-01 | 920.00 | n/a | n/a | n/a | n/a |
| 2026-02 | 860.00 | -60.00 | -6.52% | +310.00 | 56.36% |

## Target Achievement

### product

| Key | Actual | Target | Achievement Rate | Gap |
| --- | ---: | ---: | ---: | ---: |
| Widget | 1,220.00 | 1,500.00 | 81.33% | 280.00 |
| Gadget | 1,110.00 | 1,200.00 | 92.50% | 90.00 |

### salesperson

| Key | Actual | Target | Achievement Rate | Gap |
| --- | ---: | ---: | ---: | ---: |
| Alice | 1,640.00 | 1,800.00 | 91.11% | 160.00 |
| Bob | 370.00 | 500.00 | 74.00% | 130.00 |
| Carol | 320.00 | 400.00 | 80.00% | 80.00 |

## Rejected Rows

| Row | Reason |
| ---: | --- |
| 8 | duplicate_order_id |
| 9 | missing_field:salesperson |
| 10 | non_positive_amount |
=== v2: period growth ===
2025-02 amount=550.00 mom=None yoy=None qoq=None
2026-01 amount=920.00 mom=None yoy=None qoq=None
2026-02 amount=860.00 mom=-0.0652 yoy=0.5636 qoq=None

=== v2: funnel ===
visits->leads: 1200->480 conversion=40.00% drop_off=720
leads->quotes: 480->240 conversion=50.00% drop_off=240
quotes->orders: 240->60 conversion=25.00% drop_off=180
overall=5.00% worst=quotes->orders

=== v2: cohort retention (salesperson cohorts) ===
2025-02 size=2 retention=[100%, 0%, 0%, 0%, 0%, 0%, 0%, 0%, 0%, 0%, 0%, 50%, 100%]
2026-01 size=1 retention=[100%, 0%]

=== v2: anomaly + forecast ===
daily series days=370 anomaly_flags=12
forecast 2026-03: 931.67 [733.02, 1130.32]
forecast 2026-04: 1009.17 [728.23, 1290.10]
trend slope=155.00 r2=0.61

=== v2: Excel-safe CSV export (first 3 lines, BOM shown as ﻿) ===
'\ufeffmonth,amount,order_count,quantity_total,mom_change,mom_rate,yoy_change,yoy_rate'
'2025-02,550.00,2,3,,,,'
'2026-01,920.00,2,5,,,,'

=== v2: executive report (headline excerpt) ===
# Sales Executive Report

## Headline

- Total revenue: 2,330.00 across 6 orders
- Average order value: 388.33
- Latest month 2026-02: 860.00 (MoM -6.52%, YoY +56.36%, QoQ n/a)
- Best MoM: 2026-02 at -6.52%; worst MoM: 2026-02 at -6.52%
- Momentum: 0 up months vs 1 down months

## Top Contributors
```

## 性能基准（本机实测 2026-12-10）

20,000 笔合成订单（24 个月），复跑：`PYTHONPATH=src python3 benchmarks/bench.py`

| 阶段 | 耗时 |
| --- | ---: |
| 导入清洗 ingest | 0.325s |
| 聚合 + 多周期对比 aggregate | 0.077s |
| 异常检测 anomaly | 0.014s |
| 队列 + 预测 + 回测 cohort/forecast | 0.058s |
| 报告 + CSV 导出 report/export | 0.223s |
| 合计 total | 0.698s（28,670 单/秒） |

回测 MAPE（合成数据留出 3 月）：0.0317。

## 测试

191 个 unittest 测试全部通过（含 v1 原有 29 个），其中随机对照覆盖增长计算、漏斗转化率、预测 MAPE 与异常标记的朴素参考实现比对（固定种子）。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

CI workflow 内容存 `ci/tests.yml`（Python 3.11/3.12 跑测试 + demo + 基准）。

## FAQ

**Q1：坏行会中断导入吗？**
不会。每行独立校验，拒绝行记录行号与原因（missing_field / duplicate_order_id / invalid_date / non_positive_amount 等），好行照常导入。

**Q2：增长率为 n/a 是什么意思？**
基数月缺失或基数为 0 且本期非 0 时增长率未定义，显式报 n/a 而不是无穷大；基数与本期同为 0 时记 0%。

**Q3：预测可信吗？**
预测是透明的基线模型（线性趋势 + 移动平均），报告同时给出留出回测的 MAPE 与预测区间，先看回测误差再决定是否采信；季节性强的业务请对照 seasonal-naive 基线。

**Q4：队列留存按什么键分组？**
默认按销售员（salesperson）建队列；有客户 ID 时用 `events_from_orders(orders, key_of=...)` 传入客户映射即可，口径不变。

**Q5：导出的 CSV 在 Excel 里打开安全吗？**
文件带 UTF-8 BOM 保证中文不乱码；以 =、+、-、@ 开头的文本单元格会加单引号前缀防止公式注入，数值单元格保持数值。

**Q6：漏斗某步转化率超过 100% 怎么办？**
工具会给出数据质量告警（后段计数大于前段通常是口径或采集问题），并继续计算，方便定位问题而不是静默吞掉。

**Q7：需要安装依赖吗？**
不需要。纯 Python 3.11+ 标准库，`PYTHONPATH=src` 直接运行；也可用 pip 安装本仓库。

## 同类差异说明

与电子表格手工报表相比：清洗规则、增长口径、异常阈值与预测回测全部代码化且有随机对照测试锁定，同一输入永远得到同一输出。与重型 BI 平台相比：零部署、零依赖，单文件 CSV 进、Markdown/CSV 出，适合把销售复盘嵌进脚本、定时任务或 CI；代价是没有交互式看板与数据库连接器，需要时可把导出 CSV 接入现有 BI。

## 许可证

MIT
