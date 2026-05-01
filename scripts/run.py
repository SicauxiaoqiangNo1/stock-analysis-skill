#!/Users/duanmengbiao/myenv/bin/python3
"""个股技术面分析 — A股 + 美股，实时行情 + 技术指标 + 数据输出供 AI 解读"""
import os, sys, re

# --- 禁用代理 ---
for key in list(os.environ.keys()):
    if key.upper() in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY'):
        del os.environ[key]
os.environ['no_proxy'] = '*'
import requests as _r
_orig = _r.Session.__init__
def _p(self, *a, **kw): _orig(self, *a, **kw); self.trust_env = False
_r.Session.__init__ = _p

import http.client, ssl, json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from indicators import compute_all, last


# ─── 市场识别 ───

def detect_market(query):
    """返回 ('a'/'us', symbol)"""
    q = query.strip().upper()
    if re.match(r'^[A-Z]{1,5}$', q) and q not in ('SH','SZ','HK','SSE','HKEX'):
        return 'us', q
    return 'a', query


# ─── 新浪数据接口 ───

def _http_get(host, path, referer='https://finance.sina.com.cn/'):
    ctx = ssl.create_default_context()
    conn = http.client.HTTPSConnection(host, 443, context=ctx, timeout=15)
    conn.request('GET', path, headers={'Referer': referer, 'User-Agent': 'Mozilla/5.0'})
    resp = conn.getresponse()
    data = resp.read()
    conn.close()
    return data


def _sina_code(query):
    """A 股名字 → 代码"""
    try:
        import urllib.parse
        raw = _http_get('suggest3.sinajs.cn',
                        f'/suggest/type=11&key={urllib.parse.quote(query)}&name=suggestdata_{urllib.parse.quote(query)}')
        raw = raw.decode('gbk', errors='ignore')
        m = re.search(r'sh(\d{6})|sz(\d{6})|(\d{6})', raw)
        return (m.group(1) or m.group(2) or m.group(3)) if m else None
    except:
        return None


def _sina_quote(symbol):
    """新浪实时行情（A 股/美股通用）"""
    try:
        raw = _http_get('hq.sinajs.cn', f'/list={symbol}')
        raw = raw.decode('gbk', errors='ignore')
        m = re.search(r'"([^"]+)"', raw)
        return m.group(1).split(',') if m else None
    except:
        return None


# ─── A 股数据 ───

def fetch_a_stock(query):
    code = query if (query.isdigit() and len(query) <= 6) else _sina_code(query)
    if not code:
        return None, None, None, None
    code = code.zfill(6)
    prefix = 'sh' if code.startswith(('6','9','5','7')) else 'sz'

    qt = _sina_quote(f'{prefix}{code}')
    if not qt or len(qt) < 30:
        return code, None, None, None

    name = qt[0]
    quote = {
        'price': float(qt[3]), 'open': float(qt[1]), 'prev_close': float(qt[2]),
        'high': float(qt[4]), 'low': float(qt[5]), 'volume': int(qt[8]),
        'amount': float(qt[9]), 'date': qt[30],
    }

    # 历史 K 线（AKShare 新浪接口）
    try:
        import akshare as ak
        end_date = datetime.now().strftime('%Y%m%d')
        start_date = (datetime.now() - timedelta(days=400)).strftime('%Y%m%d')
        df = ak.stock_zh_a_daily(symbol=f'{prefix}{code}', start_date=start_date,
                                 end_date=end_date, adjust='qfq')
        if df is not None and not df.empty:
            df = df.rename(columns={'open': 'open', 'high': 'high', 'low': 'low',
                                     'close': 'close', 'volume': 'volume'})
            df['date'] = pd.to_datetime(df['date'])
            df = df.set_index('date').sort_index()
            return code, name, quote, df
    except:
        pass

    return code, name, quote, None


# ─── 美股数据 ───

def fetch_us_stock(symbol):
    symbol_lower = symbol.lower()

    # 实时行情
    qt = _sina_quote(f'gb_{symbol_lower}')
    if not qt or len(qt) < 5:
        return symbol, None, None, None

    name = qt[0]
    price = float(qt[1])
    chg_pct = float(qt[2]) if len(qt) > 2 else 0
    prev_close = price / (1 + chg_pct/100) if chg_pct != -100 else 0
    quote = {
        'price': price, 'open': price, 'prev_close': prev_close,
        'high': price, 'low': price, 'volume': 0, 'amount': 0,
        'date': qt[3] if len(qt) > 3 else '?',
    }

    # 历史日 K（新浪美股接口）
    try:
        raw = _http_get('stock.finance.sina.com.cn',
                        f'/usstock/api/json_v2.php/US_MinKService.getDailyK?symbol={symbol_lower}&type=daily')
        raw = raw.decode('utf-8', errors='ignore')
        # 清理 JSONP 包装
        if '/*' in raw:
            raw = raw.split('*/', 1)[-1].strip()
        data = json.loads(raw)
        if isinstance(data, list) and len(data) > 0:
            rows = []
            for r in data:
                rows.append({
                    'date': r['d'], 'open': float(r['o']), 'high': float(r['h']),
                    'low': float(r['l']), 'close': float(r['c']), 'volume': int(r['v']),
                })
            df = pd.DataFrame(rows)
            df['date'] = pd.to_datetime(df['date'])
            df = df.set_index('date').sort_index()
            # 只取最近 400 天
            cutoff = datetime.now() - timedelta(days=400)
            df = df[df.index >= pd.Timestamp(cutoff)]
            return symbol, name, quote, df
    except Exception as e:
        pass

    return symbol, name, quote, None


# ─── 统一入口 ───

def fetch_data(query):
    market, parsed = detect_market(query)
    if market == 'us':
        return fetch_us_stock(parsed)
    return fetch_a_stock(parsed)


# ─── 格式化输出 ───

def _fmt(val, decimals=2):
    if np.isnan(val): return 'N/A'
    return f'{val:.{decimals}f}'


def format_report(code, name, quote, df):
    """生成结构化报告（AI 解读前的数据层）"""
    if df is None or len(df) < 20:
        return f"数据不足，无法生成「{name}」的技术分析报告"

    ind = compute_all(df)
    price = quote['price']
    prev = quote['prev_close']
    chg = price - prev
    chg_pct = chg / prev * 100 if prev else 0

    lines = []
    lines.append(f"=== {name}（{code}）技术面快照 ===")
    lines.append(f"数据日期: {quote.get('date','?')}  现价: ¥{price:.2f}（{chg:+.2f}  {chg_pct:+.2f}%）")

    # 趋势结构
    lines.append(f"\n── 趋势结构 ──")
    sma20 = last(ind['sma20']); sma50 = last(ind['sma50']); sma200 = last(ind['sma200'])
    lines.append(f"SMA20={_fmt(sma20)} / SMA50={_fmt(sma50)} / SMA200={_fmt(sma200)}")
    rel20 = "上方" if price > sma20 else "下方"; rel50 = "上方" if price > sma50 else "下方"; rel200 = "上方" if price > sma200 else "下方"
    lines.append(f"现价在 SMA20{rel20} / SMA50{rel50} / SMA200{rel200}")

    # 动能
    lines.append(f"\n── 动能指标 ──")
    rsi14 = last(ind['rsi14'])
    macd_v = last(ind['macd']); macd_s = last(ind['macd_signal']); macd_h = last(ind['macd_hist'])
    lines.append(f"RSI(14)={_fmt(rsi14)}  MACD={_fmt(macd_v,4)}  Signal={_fmt(macd_s,4)}  Hist={_fmt(macd_h,4)}")

    # 摆动
    k = last(ind['kdj_k']); d = last(ind['kdj_d']); j = last(ind['kdj_j'])
    lines.append(f"KDJ: K={_fmt(k)}  D={_fmt(d)}  J={_fmt(j)}")

    # 波动
    lines.append(f"\n── 波动区间 ──")
    bb_u = last(ind['bb_upper']); bb_m = last(ind['bb_mid']); bb_l = last(ind['bb_lower'])
    atr14 = last(ind['atr14'])
    lines.append(f"布林: 下轨={_fmt(bb_l)}  中轨={_fmt(bb_m)}  上轨={_fmt(bb_u)}")
    lines.append(f"ATR(14)={_fmt(atr14)}")

    # 均线评分
    lines.append(f"\n── 均线评分 ──")
    ms = ind.get('ma_score', 0)
    lines.append(f"MA Score={ms:.2f}（>0 偏多 / <0 偏空）")

    # 最近 10 日 OHLCV
    lines.append(f"\n── 近10日行情 ──")
    recent = df.tail(10)
    for dt, row in reversed(list(recent.iterrows())):
        d_str = dt.strftime('%m-%d') if hasattr(dt, 'strftime') else str(dt)[:10]
        lines.append(f"{d_str}  O:{row['open']:.2f} H:{row['high']:.2f} L:{row['low']:.2f} C:{row['close']:.2f} V:{row['volume']:.0f}")

    return "\n".join(lines)


# ─── 入口 ───

def main(query):
    code, name, quote, df = fetch_data(query)
    if not name:
        return f"未找到「{query}」"
    return format_report(code, name, quote, df)


if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "贵州茅台"
    print(main(query))
