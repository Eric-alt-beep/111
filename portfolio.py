"""Exploratory BTC multi-factor portfolios. Offline; no trading functionality."""
import argparse
import datetime as dt
import json
import math
import statistics
from backtest import load

WEIGHTS = {'balanced': (1/3, 1/3, 1/3),
           'trend_heavy': (.6, .2, .2),
           'reversal_heavy': (.2, .6, .2)}


def factors(rows, i):
    """Return grouped factor signals using information known before yesterday."""
    close = [r['close'] for r in rows[:i-1]]
    if len(close) < 121:
        raise ValueError('insufficient history')
    sign = lambda x: (x > 0) - (x < 0)
    momentum = [sign(close[-1]/close[-n-1]-1) for n in (20,60,120)]
    averages = [sign(sum(close[-short:])/short - sum(close[-long:])/long)
                for short,long in ((10,60),(20,120))]
    reversal = [-sign(close[-1]/close[-n-1]-1) for n in (3,7)]
    returns = [close[j]/close[j-1]-1 for j in range(len(close)-7,len(close))]
    gains = sum(max(0,r) for r in returns)
    losses = sum(max(0,-r) for r in returns)
    rsi = 50 if gains+losses == 0 else 100*gains/(gains+losses)
    reversal.append(1 if rsi < 30 else (-1 if rsi > 70 else 0))
    window = close[-20:]
    stdev = statistics.pstdev(window)
    z = (close[-1]-statistics.mean(window))/stdev if stdev else 0
    reversal.append(1 if z < -1.5 else (-1 if z > 1.5 else 0))
    breakout = []
    for n in (20,60):
        previous = close[-n-1:-1]
        breakout.append(1 if close[-1] > max(previous) else (-1 if close[-1] < min(previous) else 0))
    daily = [math.log(close[j]/close[j-1]) for j in range(len(close)-30,len(close))]
    vol = statistics.pstdev(daily)*math.sqrt(365)
    return {'trend': momentum+averages, 'reversal': reversal,
            'breakout': breakout, 'annual_vol': vol}


def position(rows, i, weights, direction, vol_cap):
    f = factors(rows,i)
    group = [statistics.mean(f[x]) for x in ('trend','reversal','breakout')]
    weight = sum(w*v for w,v in zip(weights,group))
    if direction == 'long':
        weight = max(0,weight)
    elif direction != 'both':
        raise ValueError('invalid direction')
    if vol_cap:
        weight *= min(1, .30/f['annual_vol']) if f['annual_vol'] else 1
    return max(-1,min(1,weight))


def simulate(rows, start, end, selector, fee=.0005, slip=.0005, funding=.0003):
    if not (0 <= fee < 1 and 0 <= slip < 1 and 0 <= funding < 1):
        raise ValueError('invalid costs')
    if start < rows[200]['date'] or end > rows[-1]['date'] or start >= end:
        raise ValueError('invalid interval or warm-up')
    nav=peak=1.0
    drawdown=weight=turnover=active=0.0
    first=last=None
    days=0
    for i in range(200,len(rows)-1):
        day=rows[i]['date']
        if not start <= day < end:
            continue
        target=selector(rows,i)
        if not math.isfinite(target) or abs(target)>1+1e-12:
            raise ValueError('invalid exposure')
        traded=abs(target-weight)
        cost=traded*(fee+slip)+abs(target)*funding
        price_return=rows[i+1]['open']/rows[i]['open']-1
        growth=1+target*price_return-cost
        if growth <= 0:
            raise ValueError('equity depleted; liquidation not modelled')
        nav*=growth
        weight=target*(1+price_return)/growth
        peak=max(peak,nav)
        drawdown=min(drawdown,nav/peak-1)
        turnover+=traded
        active+=abs(target)
        days+=1
        first=first or day
        last=rows[i+1]['date']
    if not days:
        raise ValueError('empty interval')
    turnover+=abs(weight)
    nav*=1-abs(weight)*(fee+slip)
    drawdown=min(drawdown,nav/peak-1)
    return {'start':str(first),'end_exclusive':str(last),'days':days,
            'cagr':nav**(365.25/(last-first).days)-1,'total_return':nav-1,
            'max_drawdown':drawdown,'turnover_sum':turnover,
            'mean_absolute_exposure':active/days}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--data', default='data/btc_usdt_swap_1d.csv')
    p.add_argument('--start',default='2025-01-01')
    p.add_argument('--end',default='2026-11-22')
    p.add_argument('--fee',type=float,default=.0005)
    p.add_argument('--slippage',type=float,default=.0005)
    p.add_argument('--funding-daily',type=float,default=.0003)
    a=p.parse_args()
    rows=load(a.data); start=dt.date.fromisoformat(a.start); end=dt.date.fromisoformat(a.end)
    output={}
    for name,weights in WEIGHTS.items():
        for direction in ('both','long'):
            for vol_cap in (False,True):
                key=f'{name}-{direction}-volcap{int(vol_cap)}'
                output[key]=simulate(rows,start,end,
                    lambda r,i,w=weights,d=direction,v=vol_cap: position(r,i,w,d,v),
                    a.fee,a.slippage,a.funding_daily)
    print(json.dumps(output,indent=2))

if __name__=='__main__':
    main()
