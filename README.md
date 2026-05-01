# Hermes Agent FSI Skills

> A股 + 美股量化分析工具集，部署于 [Hermes Agent](https://hermes-agent.nousresearch.com) 平台

## 概览

| Skill | 市场 | 能力 | 数据源 |
|-------|------|------|--------|
| **stock-analysis** | A股 + 美股 | 个股技术面深度分析（SMA/MACD/RSI/布林/ATR/KDJ + 近10日 OHLCV） | 新浪财经 |
| **sector-fund-flow** | A股 | 主力资金流向板块聚合（行业/概念/地域 + 个股 TOP15） | 同花顺问财 (pywencai) |

---

## 1. stock-analysis — 个股技术面分析

### 用法

在 Hermes Agent 中直接说：

```
分析 中芯国际
分析 贵州茅台
分析 AAPL
分析 TSLA
```

自动识别 A 股（中文名/6位代码）vs 美股（ticker）。

### 输出内容

```
=== 股票名（代码）技术面快照 ===
数据日期 + 现价 + 涨跌

── 趋势结构 ──
SMA20 / SMA50 / SMA200 + 现价相对位置

── 动能指标 ──
RSI(14) + MACD(DIF/DEA/Hist)

── 摆动指标 ──
KDJ (K/D/J)

── 波动区间 ──
布林带（上/中/下轨）+ ATR(14)

── 均线评分 ──
MA Score（综合多空评分，>0 偏多 / <0 偏空）

── 近10日行情 ──
日级别 OHLCV 明细
```

Agent 基于以上数据生成：
- 趋势判断（多/空/震荡）
- 关键支撑/压力位
- 具体操作建议（含风控位）

### 计算指标

| 指标 | 参数 | 说明 |
|------|------|------|
| SMA | 20/50/200 | 简单移动平均，判断短/中/长期趋势 |
| MACD | 12/26/9 | 指数平滑异同移动平均线 |
| RSI | 14 | 相对强弱指标，超买>70 / 超卖<30 |
| Bollinger | 20, 2σ | 布林带，衡量波动率与价格区间 |
| ATR | 14 | 平均真实波幅，止损位参考 |
| KDJ | 9 | 随机指标，短周期摆动 |
| MA Score | - | 综合均线多空评分 |

### 数据源

| 市场 | 实时行情 | 历史K线 |
|------|---------|---------|
| A 股 | 新浪 `hq.sinajs.cn` | AKShare `stock_zh_a_daily`（新浪接口，前复权） |
| 美股 | 新浪 `hq.sinajs.cn` (`gb_` 前缀) | 新浪 `US_MinKService.getDailyK` |

全部免费，无需 API Key。A 股取 400 日 K 线，美股取近 400 日。

### 设计要点

- **4 层代理绕过**：macOS 系统代理会干扰新浪接口。脚本通过 monkey-patch `requests.Session.__init__` 设 `trust_env=False` + 清理环境变量 + 直连 socket 三个层级确保连通
- **通用化路径**：SKILL.md 中的绝对路径可按需替换，脚本内部使用相对 import
- **市场自动识别**：大写 ticker（1-5位）→ 美股；中文名/6位数字 → A股

---

## 2. sector-fund-flow — A股板块资金流向

### 用法

```bash
~/myenv/bin/python ~/scripts/sector_flow.py [--compact]
```

`--compact` 仅输出行业 + 个股排行，跳过概念和地域。

### 输出内容

1. **大盘速览** — 覆盖个股数、行业数、净流入/流出行业数、总净额
2. **行业板块排行** — 按同花顺一级行业聚合主力净流入/流出，含涨跌均值、领涨股
3. **个股 TOP15** — 主力净流入最大个股（含涨跌幅、所属行业）
4. **概念板块 TOP15** — 概念标签级聚合（融资融券、芯片、AI 等），含可视化柱状图
5. **地域板块 TOP10** — 省份级别聚合

### 数据源

- **pywencai** → 同花顺问财，多页拉取 500+ 个股
- 行业：同花顺一级行业（"所属同花顺行业"字段第一级）
- 概念：拆分"所属概念"分号分隔字段，逐标签聚合
- 地域：按"省份"字段 groupby

### 技术细节

- 3 轮查询：行业个股（5页 × 100只）→ 概念（3页）→ 地域（2页），约 15-30 秒
- Node.js 运行时是 pywencai 的硬依赖（同花顺加密算法）
- 资金流排序仅覆盖有显著资金流动的个股，非全市场统计
- 行业覆盖约 10-20 个（仅含活跃行业），概念/地域覆盖更广（多标签覆盖）

### 限制

- 基于资金流排序的 TOP N 个股聚合，非全市场统计
- 节假日/周末显示上一交易日数据
- 需 Node.js 运行时

---

## 3. Cron 自动化

### 交易日历检测

`cron/check_trading_day.py` — 基于 AKShare 官方交易日历，判断当天是否为 A 股交易日。

```bash
python check_trading_day.py
# 输出: "交易日" 或 "休市"
```

### Cron 配置示例

Hermes Agent 定时任务：

```
名称: 主力资金流向日报
时间: 20 15 * * 1-5（工作日 15:20）
技能: sector-fund-flow
前置脚本: check_trading_day.py
逻辑: 休市 → 跳过；交易日 → 输出完整分析
```

---

## 安装

### 依赖

```bash
pip install akshare pandas numpy pywencai
```

pywencai 还需 Node.js 运行时。

### 部署到 Hermes Agent

```bash
# 复制 Skills 到 Hermes 目录
cp -r stock-analysis ~/.hermes/skills/fsi/
cp -r sector-fund-flow ~/.hermes/skills/fsi/

# 复制 cron 脚本
cp cron/check_trading_day.py ~/.hermes/scripts/

# 板块资金流脚本（独立脚本，非 Skill 管理）
cp sector-fund-flow/scripts/sector_flow.py ~/scripts/
```

### Python 环境

推荐独立 venv，避免系统代理干扰：

```bash
python3 -m venv ~/myenv
~/myenv/bin/pip install akshare pandas numpy pywencai
```

---

## 目录结构

```
stock-analysis-skill/
├── README.md                          # 本文档
├── stock-analysis/                    # 个股技术面分析
│   ├── SKILL.md                       # Hermes Skill 定义
│   └── scripts/
│       ├── run.py                     # 主入口（市场识别 + 数据拉取 + 报告输出）
│       └── indicators.py              # 技术指标计算库
├── sector-fund-flow/                  # 板块资金流向
│   ├── SKILL.md                       # Hermes Skill 定义
│   └── scripts/
│       └── sector_flow.py             # 主力资金多维度聚合分析
└── cron/
    └── check_trading_day.py           # A股交易日历检测
```

---

## 设计哲学

- **单数据源优先**：不过度设计多层降级。新浪 -> A股/美股行情，同花顺 -> 资金流，各司其职
- **Skill 单职责**：个股分析归 stock-analysis，资金流归 sector-fund-flow，不混合
- **AI 解读层**：脚本只输出结构化数据，趋势判断和操作建议由 LLM 生成
- **反爬对抗**：macOS 系统代理 monkey-patch + 直连 socket，确保国内金融 API 连通
