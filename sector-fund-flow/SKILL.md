---
name: sector-fund-flow
description: A股主力资金流向深度分析 — 行业/概念/地域板块聚合 + 个股排行，via pywencai+同花顺问财
version: 2.2.0
metadata:
  hermes:
    tags: [finance, fund-flow, sector, concept, regional, a-stock]
    category: fsi
    requires_toolsets: [terminal]
---

# A股主力资金流向深度分析

## When to Use
- "主力资金流入哪些板块" / "板块资金流向" / "今天哪个板块资金多"
- 需要概念板块、地域板块资金流向
- 需要主力净流入个股排行
- 需要大盘资金面速览

## Procedure
```bash
~/myenv/bin/python ~/scripts/sector_flow.py [--compact]
```
`--compact` 跳过概念/地域板块，只出行业+个股排行。

## 输出内容
1. **大盘速览** — 覆盖个股数、行业数、净流入/流出行业数、总净额
2. **行业板块排行** — 按一级行业聚合的主力净流入/流出排名，含涨跌均值、领涨股
3. **个股 TOP15** — 主力净流入最大个股
4. **概念板块 TOP15** — 概念标签级聚合（融资融券、芯片、AI 等）
5. **地域板块 TOP10** — 省份级别聚合

## 数据源
- pywencai → 同花顺问财（多页拉取，500+个股）
- 行业分类基于同花顺一级行业
- 概念板块通过拆分"所属概念"字段聚合

## 限制
- 基于资金流排序的 TOP N 个股聚合，非全市场统计
- 行业覆盖约 10-20 个（仅覆盖有显著资金流的行业）
- 概念/地域数据更全面（多概念标签覆盖广）
- 节假日显示上一交易日数据
- 需 Node.js 运行时（pywencai 依赖）
