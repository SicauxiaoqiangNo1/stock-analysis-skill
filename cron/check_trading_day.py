#!/usr/bin/env python3
"""Check if today is an A-share trading day via akshare trade calendar."""
import sys
from datetime import date

try:
    import akshare as ak
    trade_dates = ak.tool_trade_date_hist_sina()
    today_str = date.today().strftime("%Y-%m-%d")
    if today_str in trade_dates["trade_date"].values:
        print("交易日")
    else:
        print("休市")
except Exception as e:
    print(f"休市 (查询失败: {e})", file=sys.stderr)
    print("休市")
