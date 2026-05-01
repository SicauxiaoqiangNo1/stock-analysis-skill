"""技术指标计算库 — SMA / EMA / MACD / RSI / Bollinger / ATR / KDJ"""
import numpy as np


def sma(close, period):
    """简单移动平均"""
    return np.convolve(close, np.ones(period)/period, mode='valid')


def ema(close, period):
    """指数移动平均"""
    result = np.zeros_like(close)
    result[0] = close[0]
    alpha = 2.0 / (period + 1)
    for i in range(1, len(close)):
        result[i] = alpha * close[i] + (1 - alpha) * result[i-1]
    return result


def macd(close, fast=12, slow=26, signal=9):
    """MACD: 返回 (macd_line, signal_line, histogram)"""
    ema_fast = ema(close, fast)
    ema_slow = ema(close, slow)
    dif = ema_fast - ema_slow
    dea = ema(dif, signal)
    hist = 2 * (dif - dea)
    return dif, dea, hist


def rsi(close, period=14):
    """RSI 相对强弱指标"""
    delta = np.diff(close, prepend=close[0])
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)
    avg_gain = np.zeros_like(close)
    avg_loss = np.zeros_like(close)
    avg_gain[period-1] = np.mean(gain[:period])
    avg_loss[period-1] = np.mean(loss[:period])
    for i in range(period, len(close)):
        avg_gain[i] = (avg_gain[i-1] * (period-1) + gain[i]) / period
        avg_loss[i] = (avg_loss[i-1] * (period-1) + loss[i]) / period
    rs = np.divide(avg_gain, avg_loss, out=np.zeros_like(avg_gain), where=avg_loss!=0)
    return 100 - (100 / (1 + rs))


def bollinger(close, period=20, std=2):
    """布林带: (upper, middle, lower)"""
    mid = np.concatenate([np.full(period-1, np.nan), sma(close, period)])
    rolling_std = np.array([np.nan]*(period-1) + [np.std(close[i-period:i]) for i in range(period, len(close)+1)])
    upper = mid + std * rolling_std
    lower = mid - std * rolling_std
    return upper, mid, lower


def atr(high, low, close, period=14):
    """ATR 平均真实波幅"""
    tr = np.zeros(len(close))
    tr[0] = high[0] - low[0]
    for i in range(1, len(close)):
        tr[i] = max(
            high[i] - low[i],
            abs(high[i] - close[i-1]),
            abs(low[i] - close[i-1])
        )
    atr_vals = np.zeros(len(close))
    atr_vals[period-1] = np.mean(tr[:period])
    for i in range(period, len(close)):
        atr_vals[i] = (atr_vals[i-1] * (period-1) + tr[i]) / period
    return atr_vals


def kdj(high, low, close, period=9):
    """KDJ: (k, d, j)"""
    n = len(close)
    k_vals = np.full(n, 50.0)
    d_vals = np.full(n, 50.0)
    j_vals = np.full(n, 50.0)
    for i in range(period-1, n):
        hh = np.max(high[i-period+1:i+1])
        ll = np.min(low[i-period+1:i+1])
        rsv = (close[i] - ll) / (hh - ll) * 100 if hh != ll else 50
        k_vals[i] = 2/3 * k_vals[i-1] + 1/3 * rsv
        d_vals[i] = 2/3 * d_vals[i-1] + 1/3 * k_vals[i]
        j_vals[i] = 3 * k_vals[i] - 2 * d_vals[i]
    return k_vals, d_vals, j_vals


def ma_score(close, sma20, sma50, sma200):
    """均线评分: 看价格与各均线的关系"""
    price = close[-1]
    score = 0
    score += 1 if price > sma20[-1] else -1
    score += 1 if price > sma50[-1] else -1
    score += 1 if price > sma200[-1] else -1
    return score / 3


def compute_all(df):
    """输入 DataFrame (含 open/high/low/close)，返回所有指标字典"""
    high = df['high'].values.astype(float)
    low = df['low'].values.astype(float)
    close = df['close'].values.astype(float)

    n = len(close)
    result = {'close': close, 'date': df.index.values}

    # SMA
    result['sma20'] = np.concatenate([np.full(19, np.nan), sma(close, 20)])
    result['sma50'] = np.concatenate([np.full(49, np.nan), sma(close, 50)]) if n >= 50 else np.full(n, np.nan)
    result['sma200'] = np.concatenate([np.full(199, np.nan), sma(close, 200)]) if n >= 200 else np.full(n, np.nan)

    # MACD
    dif, dea, hist = macd(close)
    result['macd'] = dif; result['macd_signal'] = dea; result['macd_hist'] = hist

    # RSI
    result['rsi14'] = rsi(close, 14)

    # Bollinger
    result['bb_upper'], result['bb_mid'], result['bb_lower'] = bollinger(close)

    # ATR
    result['atr14'] = atr(high, low, close, 14)

    # KDJ
    result['kdj_k'], result['kdj_d'], result['kdj_j'] = kdj(high, low, close)

    # 均线评分
    if n >= 200:
        result['ma_score'] = ma_score(close, result['sma20'], result['sma50'], result['sma200'])
    else:
        result['ma_score'] = 0.0

    return result


def last(indicator):
    """取指标最后一个有效值"""
    arr = indicator[~np.isnan(indicator)]
    return float(arr[-1]) if len(arr) > 0 else float('nan')
