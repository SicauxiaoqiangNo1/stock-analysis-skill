---
name: stock-analysis
description: A股个股技术面深度分析——实时行情+技术指标+近10日OHLCV，供AI解读生成操作建议
version: 1.0.0
platforms: [macos, linux]
metadata:
  hermes:
    tags: [finance, technical-analysis, a-stock]
    category: fsi
    requires_toolsets: [terminal]
---
# 个股技术面分析

## When to Use
- 用户要求分析某只 A 股的技术面
- 用户说"分析 XXX"、"XXX 技术面"、"XXX 怎么样"
- 需要基于技术指标的操作建议

## Procedure
1. 执行脚本拉取实时行情 + 200 日历史 K 线：
   ```bash
   /Users/duanmengbiao/myenv/bin/python3 /Users/duanmengbiao/.hermes/skills/fsi/stock-analysis/scripts/run.py "股票名称或代码"
   ```
2. 脚本输出结构化数据（行情+指标+近10日OHLCV）
3. Agent 基于输出数据，结合市场环境，给出：
   - 趋势判断（多/空/震荡）
   - 关键支撑/压力位
   - 具体操作建议（含风控位）

## 计算指标
SMA(20/50/200), MACD(12/26/9), RSI(14), Bollinger(20,2), ATR(14), KDJ(9), MA Score

## 数据源
- 实时行情：新浪 hq.sinajs.cn
- 历史 K 线：AKShare stock_zh_a_daily（新浪接口）

## Pitfalls
- 需要至少 20 天历史数据才能生成报告
- 非交易时间返回上一交易日收盘数据
- AKShare 偶尔被限流，等一会重试即可
