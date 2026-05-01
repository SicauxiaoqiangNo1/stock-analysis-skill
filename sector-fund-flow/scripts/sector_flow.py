#!/usr/bin/env python3
"""
A股板块主力资金流向深度分析 v2.2
策略: 个股排行（pywencai 最强项）+ 概念聚合 + 地域聚合 + 行业聚合（best effort）
"""
import os, sys
from datetime import datetime

for k in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy']:
    os.environ.pop(k, None)
import requests
orig_init = requests.Session.__init__
def patched_init(self, *args, **kwargs):
    orig_init(self, *args, **kwargs)
    self.trust_env = False
requests.Session.__init__ = patched_init

import pywencai
import pandas as pd

COMPACT = '--compact' in sys.argv

def fm(val, sign=False):
    v = float(val)
    s = '+' if sign and v > 0 else ''
    if abs(v) >= 1e8: return f"{s}{v/1e8:.2f}亿"
    elif abs(v) >= 1e4: return f"{s}{v/1e4:.0f}万"
    return f"{s}{v:.0f}"

def log(msg):
    sys.stderr.write(msg); sys.stderr.flush()

def fetch(query, pages=3, sort_order='desc'):
    frames = []
    for p in range(1, pages+1):
        try:
            df = pywencai.get(query=query, per_page=100, page=p,
                              sort_key='主力净流入', sort_order=sort_order)
            frames.append(df)
        except: pass
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

def find_col(df, *patterns):
    for c in df.columns:
        for p in patterns:
            if p in c: return c
    return None

def main():
    log("🔍 主力资金流入个股...\n")
    df = fetch('行业板块 主力净流入 涨跌幅', 5, 'desc')
    flow_col = find_col(df, '主力资金流向')
    pct_col = find_col(df, '涨跌幅')
    df['_flow'] = pd.to_numeric(df[flow_col], errors='coerce')
    df['_pct'] = pd.to_numeric(df[pct_col], errors='coerce')
    df['一级行业'] = df['所属同花顺行业'].str.split('-').str[0]
    df = df.drop_duplicates('股票代码')
    
    # 行业聚合
    ind_flow = df.groupby('一级行业')['_flow'].sum().sort_values(ascending=False)
    ind_pct = df.groupby('一级行业')['_pct'].mean().round(2)
    ind_cnt = df.groupby('一级行业').size()
    
    # 领涨股 per industry
    leaders = {}
    for grp, gdf in df.groupby('一级行业'):
        t2 = gdf.nlargest(2, '_pct')
        leaders[grp] = list(zip(t2['股票简称'], t2['_pct'], t2['_flow']))
    
    # 个股 TOP
    top_stocks = df.nlargest(15, '_flow')
    
    log("🔍 概念板块聚合...\n")
    dfc = fetch('概念板块 主力资金净流入', 3)
    cflow = {}
    if not dfc.empty:
        cfc = find_col(dfc, '主力资金流向')
        if cfc:
            for _, r in dfc.iterrows():
                for c in str(r.get('所属概念','')).split(';'):
                    c = c.strip()
                    if c and len(c)>1:
                        cflow[c] = cflow.get(c,0) + float(r[cfc])
    cflow = pd.Series(cflow).sort_values(ascending=False)
    
    log("🔍 地域聚合...\n")
    dfr = fetch('地域板块 资金流向', 2)
    rflow = pd.Series()
    if not dfr.empty:
        rfc = find_col(dfr, '资金流向')
        if rfc: rflow = dfr.groupby('省份')[rfc].sum().sort_values(ascending=False)
    
    log("✅ 完成\n")
    
    # === 输出 ===
    print(f"\n{'='*70}")
    print(f"  📊 A股主力资金流向深度分析")
    print(f"  同花顺问财 | {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"  个股: {df.shape[0]}只 | 行业: {len(ind_flow)}个")
    print(f"{'='*70}")
    
    # 大盘概览
    total = ind_flow.sum()
    up = (ind_flow > 0).sum()
    dn = (ind_flow < 0).sum()
    print(f"\n  📈 大盘速览 | 主力净流入: {fm(total, True)}")
    print(f"  净流入行业: {up} | 净流出: {dn} | 总行业: {len(ind_flow)}")
    
    # 行业排行榜
    n = 20
    print(f"\n  🔥 行业板块主力资金排行")
    print(f"  {'─'*72}")
    print(f"  {'':<4} {'行业':<10} {'净流入':>10} {'涨跌':>7} {'只':>4}  {'领涨股'}")
    print(f"  {'─'*72}")
    for i, (ind, val) in enumerate(ind_flow.head(n).items(), 1):
        pct = ind_pct.get(ind, 0)
        cnt = ind_cnt.get(ind, 0)
        ldr = leaders.get(ind, [])
        ls = ', '.join([f"{n}({p:+.1f}%)" for n, p, *_ in ldr[:2]]) if ldr else '-'
        pre = '🔴' if val > 5e8 else ('🟡' if val > 0 else '🟢')
        print(f"  {pre}{i:<2} {ind:<10} {fm(val, True):>10} {pct:>+6.2f}% {cnt:>3}只  {ls}")
    
    # 流出行业
    out = ind_flow[ind_flow < 0].sort_values()
    if len(out) > 0:
        print(f"\n  ⚠️ 净流出行业")
        for i, (ind, val) in enumerate(out.head(8).items(), 1):
            print(f"  {i}. {ind:<10} {fm(val, True):>10}")
    
    # 个股 TOP15
    print(f"\n  🚀 主力净流入个股 TOP15")
    print(f"  {'─'*60}")
    print(f"  {'':<4} {'个股':<10} {'涨跌':>7} {'净流入':>10}  {'行业'}")
    print(f"  {'─'*60}")
    for i, (_, r) in enumerate(top_stocks.iterrows(), 1):
        print(f"  {i:2}. {r['股票简称']:<10} {r['_pct']:>+6.2f}% {fm(r['_flow'], True):>10}  {r['一级行业']}")
    
    if not COMPACT:
        # 概念板块
        print(f"\n  🏷️ 概念板块资金 TOP15")
        print(f"  {'─'*55}")
        mx = abs(cflow.iloc[0]) if len(cflow)>0 else 1
        for i, (c, v) in enumerate(cflow.head(15).items(), 1):
            d = c if len(c)<=28 else c[:27]+'…'
            bw = int(min(abs(v)/mx,1)*15)
            b = '█'*bw if v>=0 else '░'*bw
            print(f"  {i:2}. {d:<28} {fm(v, True):>10}  {b}")
        
        if len(rflow) > 0:
            print(f"\n  📍 地域板块 TOP10")
            print(f"  {'─'*40}")
            for i, (r, v) in enumerate(rflow.head(10).items(), 1):
                print(f"  {i:2}. {r:<10} {fm(v, True):>10}")
    
    print(f"\n{'='*70}")
    print(f"  ⚡ v2.2 | pywencai | 数据延迟1交易日\n")

if __name__ == '__main__':
    main()
