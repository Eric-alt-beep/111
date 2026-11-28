"""Exploratory rolling BTC factor comparison; no network or order placement."""
import argparse
import datetime as dt
import json
from backtest import load

# A small, explicit menu. Long/short rules are not spot strategies.
CANDIDATES = tuple((kind, n, side) for kind, n in
                   [('trend', 20), ('trend', 60), ('trend', 120),
                    ('buffered', 20), ('buffered', 60), ('buffered', 120),
                    ('reversal', 3), ('reversal', 7), ('breakout', 20)]
                   for side in ('long', 'both'))


def signal(rows, i, spec):
    kind, n, side = spec
    # Use closes through the day BEFORE the immediately preceding day. Thus,
    # the order at today's open has almost one full day to be submitted.
    close = [r['close'] for r in rows[:i-1]]
    if kind == 'trend':
        raw = 1 if close[-1] > close[-n-1] else -1
    elif kind == 'buffered':
        momentum = close[-1] / close[-n-1] - 1
        raw = 1 if momentum > .05 else (-1 if momentum < -.05 else 0)
    elif kind == 'reversal':
        raw = -1 if close[-1] > close[-n-1] else 1
    elif kind == 'breakout':
        previous = close[-n-1:-1]
        raw = 1 if close[-1] > max(previous) else (-1 if close[-1] < min(previous) else 0)
    else:
        raise ValueError('unknown factor')
    return max(0, raw) if side == 'long' else raw


def simulate(rows, start, end, selector, fee=.0005, slip=.0005, funding=.0003):
    if start < rows[200]['date'] or end > rows[-1]['date'] or start >= end:
        raise ValueError('invalid period or insufficient warm-up')
    nav = peak = 1.0
    drawdown = weight = sum_cost = 0.0
    changes = 0
    count = 0
    first = last = None
    for i in range(200, len(rows)-1):
        day = rows[i]['date']
        if day < start or day >= end:
            continue
        target = selector(rows, i)
        if target not in (-1, 0, 1):
            raise ValueError('invalid target')
        turn = abs(target-weight)
        changes += int(turn > 1e-10)
        cost = turn * (fee+slip) + abs(target)*funding
        price_return = rows[i+1]['open']/rows[i]['open']-1
        growth = 1 + target*price_return - cost
        if growth <= 0:
            raise ValueError('model equity exhausted; liquidation not modelled')
        nav *= growth
        weight = target*(1+price_return)/growth
        sum_cost += cost
        peak = max(peak, nav)
        drawdown = min(drawdown, nav/peak-1)
        first = first or day
        last = rows[i+1]['date']
        count += 1
    if not count:
        raise ValueError('empty period')
    nav *= 1-abs(weight)*(fee+slip)
    drawdown = min(drawdown, nav/peak-1)
    return {'start':str(first),'end':str(last),'days':count,
            'cagr':nav**(365.25/(last-first).days)-1,'total':nav-1,
            'max_drawdown':drawdown,'rebalances':changes,
            'daily_cost_fraction_sum_before_exit':sum_cost}


def rolling_schedule(rows, start, end, fee, slip, funding):
    # Select before each UTC quarter start, leaving one day for calculation.
    # Each training simulation starts flat and ends with a close fee.
    first = dt.date(start.year, (start.month-1)//3*3+1, 1)
    if first != start:
        raise ValueError('rolling start must be a quarter boundary')
    schedule = {}
    day = start
    while day < end:
        train_end = day-dt.timedelta(days=1)
        train_start = train_end-dt.timedelta(days=180)
        scores = []
        for spec in CANDIDATES:
            result = simulate(rows, train_start, train_end, lambda r,i,s=spec: signal(r,i,s),fee,slip,funding)
            scores.append((result['total'], spec))
        # Deterministic ties, no future information.
        best = max(scores, key=lambda x:(x[0], x[1]))
        schedule[day] = {'factor':best[1], 'training_total':best[0]}
        day = dt.date(day.year+(day.month+2)//12, (day.month+2)%12+1, 1)
    return schedule


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--data', default='data/btc_usdt_swap_1d.csv')
    p.add_argument('--start', default='2025-01-01')
    p.add_argument('--end', default='2026-11-22')
    p.add_argument('--fee', type=float, default=.0005)
    p.add_argument('--slippage', type=float, default=.0005)
    p.add_argument('--funding-daily', type=float, default=.0003)
    a=p.parse_args()
    if min(a.fee,a.slippage,a.funding_daily)<0:
        p.error('costs cannot be negative')
    rows=load(a.data); start=dt.date.fromisoformat(a.start); end=dt.date.fromisoformat(a.end)
    cost=(a.fee,a.slippage,a.funding_daily)
    fixed={f'{k}-{n}-{s}':simulate(rows,start,end,lambda r,i,spec=(k,n,s):signal(r,i,spec),*cost)
           for k,n,s in CANDIDATES}
    schedule=rolling_schedule(rows,start,end,*cost)
    def choose(rows,i):
        day=rows[i]['date']
        quarter=dt.date(day.year,(day.month-1)//3*3+1,1)
        return signal(rows,i,schedule[quarter]['factor'])
    rolling=simulate(rows,start,end,choose,*cost)
    print(json.dumps({'fixed':fixed,'rolling':rolling,'schedule':{str(k):v for k,v in schedule.items()}},indent=2))

if __name__=='__main__':
    main()
