"""BTC perpetual research backtest. Never connects to a trading account."""
import argparse
import csv
import datetime as dt
import json
import math


def load(path):
    rows = []
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            d = dt.date.fromisoformat(r['date'])
            o, c, n = float(r['open']), float(r['close']), int(r['minutes'])
            if not (math.isfinite(o) and math.isfinite(c) and o > 0 and c > 0 and 1 <= n <= 1440):
                raise ValueError(f'invalid bar: {d}')
            rows.append({'date': d, 'open': o, 'close': c, 'minutes': n})
    if len(rows) < 202:
        raise ValueError('at least 202 daily bars required')
    for a, b in zip(rows, rows[1:]):
        if (b['date'] - a['date']).days != 1:
            raise ValueError(f'missing or duplicate date: {a["date"]}, {b["date"]}')
    return rows


def run(rows, start, end, fee=0.0005, slip=0.0005, funding_daily=0.0003):
    # Signal uses the previous 200 completed daily closes. A 1x target or zero
    # is rebalanced at the next open; entry/exit/slippage/funding are debited.
    if start < rows[200]['date'] or end > rows[-1]['date'] or start >= end:
        raise ValueError('period is outside available data or lacks 200 days warm-up')
    nav = high = 1.0
    max_dd = weight = total_cost = 0.0
    trades = count = 0
    first = last = None
    for i in range(200, len(rows)-1):
        d = rows[i]['date']
        if d < start or d >= end:
            continue
        if rows[i+1]['date'] > end:
            break
        closes = [x['close'] for x in rows[i-200:i]]
        target = 1.0 if sum(closes[-50:])/50 > sum(closes)/200 else 0.0
        turnover = abs(target-weight)
        if turnover > 1e-12:
            trades += 1
        cost = turnover*(fee+slip) + abs(target)*funding_daily
        ret = rows[i+1]['open']/rows[i]['open']-1
        growth = 1 + target*ret - cost
        if growth <= 0:
            raise ValueError('equity exhausted')
        nav *= growth
        total_cost += cost
        weight = target*(1+ret)/growth
        high = max(high, nav)
        max_dd = min(max_dd, nav/high-1)
        first = first or d
        last = rows[i+1]['date']
        count += 1
    if not count:
        raise ValueError('no bars in requested period')
    exit_cost = abs(weight)*(fee+slip)
    nav *= 1-exit_cost
    total_cost += exit_cost
    max_dd = min(max_dd, nav/high-1)
    years = (last-first).days/365.25
    return {'start':str(first), 'end_exclusive':str(last), 'days':count,
            'cagr':nav**(1/years)-1, 'total_return':nav-1,
            'max_drawdown':max_dd, 'trades_and_rebalances':trades,
            'sum_daily_cost_fractions':total_cost, 'ending_equity_multiple':nav}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', default='data/btc_usdt_swap_1d.csv')
    p.add_argument('--start', default='2024-07-01')
    p.add_argument('--end', default='2026-11-22')
    p.add_argument('--fee', type=float, default=.0005)
    p.add_argument('--slippage', type=float, default=.0005)
    p.add_argument('--funding-daily', type=float, default=.0003)
    a = p.parse_args()
    rows = load(a.data)
    start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    if min(a.fee,a.slippage,a.funding_daily) < 0 or start >= end:
        p.error('costs must be nonnegative and start before end')
    print(json.dumps(run(rows,start,end,a.fee,a.slippage,a.funding_daily), indent=2))


if __name__ == '__main__':
    main()
