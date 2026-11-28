"""US ETF long-only monthly momentum research with delayed close execution."""
import argparse
import csv
import datetime as dt
import json
import math

SYMBOLS=('SPY','QQQ','IWM')


def load(path):
    rows=[]
    with open(path,encoding='utf-8-sig',newline='') as f:
        for x in csv.DictReader(f):
            row={'date':dt.date.fromisoformat(x['Date'])}
            for s in SYMBOLS:
                value=float(x[s])
                if not math.isfinite(value) or value<=0: raise ValueError('invalid price')
                row[s]=value
            if rows and row['date']<=rows[-1]['date']: raise ValueError('duplicate or unordered date')
            rows.append(row)
    if len(rows)<254: raise ValueError('insufficient data')
    return rows


def targets(rows,i):
    # At execution close i, use data no later than preceding session close.
    j=i-1
    if j<252: raise ValueError('insufficient signal history')
    score={s:sum(rows[j][s]/rows[j-n][s]-1 for n in (63,126,252))/3 for s in SYMBOLS}
    eligible=[s for s in SYMBOLS if score[s]>0 and rows[j][s]>sum(r[s] for r in rows[j-199:j+1])/200]
    selected=sorted(eligible,key=lambda s:(-score[s],s))[:2]
    return {s:(.5 if s in selected else 0.) for s in SYMBOLS}


def run(rows,start,end,cost=.001,strategy='momentum'):
    if not 0<=cost<1 or start>=end: raise ValueError('invalid cost or date')
    indices=[i for i,r in enumerate(rows) if start<=r['date']<=end]
    if len(indices)<2 or indices[0]<253 or end>rows[-1]['date']: raise ValueError('insufficient data for requested period')
    nav=peak=1.; dd=0.; holdings={s:0. for s in SYMBOLS};cash=1.;turnover=0.; exposure=0.
    first,last=indices[0],indices[-1]
    for i in range(first,last):
        # Initial deployment and first trading session of each calendar month.
        rebalance=(i==first or rows[i]['date'].month!=rows[i-1]['date'].month)
        if rebalance:
            desired=targets(rows,i) if strategy=='momentum' else {s:float(s=='SPY') for s in SYMBOLS}
            traded=sum(abs(desired[s]-holdings[s]) for s in SYMBOLS)
            nav*=1-cost*traded;turnover+=traded
            holdings=desired.copy();cash=1-sum(holdings.values())
        # Adjusted close to next adjusted close; weights drift with returns.
        values={s:holdings[s]*(rows[i+1][s]/rows[i][s]) for s in SYMBOLS}
        growth=cash+sum(values.values())
        if growth<=0: raise ValueError('equity exhausted')
        exposure+=sum(holdings.values())
        nav*=growth;holdings={s:values[s]/growth for s in SYMBOLS};cash/=growth
        peak=max(peak,nav);dd=min(dd,nav/peak-1)
    nav*=1-cost*sum(holdings.values());turnover+=sum(holdings.values());dd=min(dd,nav/peak-1)
    days=(rows[last]['date']-rows[first]['date']).days
    return {'start_close':str(rows[first]['date']),'end_close':str(rows[last]['date']),
            'cagr':nav**(365.25/days)-1,'total_return':nav-1,'max_drawdown':dd,
            'average_invested':exposure/(last-first),'turnover':turnover,'trading_intervals':last-first}


def main():
    p=argparse.ArgumentParser();p.add_argument('--data',default='data/us_etfs.csv');p.add_argument('--start',default='2021-01-01');p.add_argument('--end',default='2026-11-20');p.add_argument('--cost',type=float,default=.001)
    a=p.parse_args();rows=load(a.data);start=dt.date.fromisoformat(a.start);end=dt.date.fromisoformat(a.end)
    print(json.dumps({s:run(rows,start,end,a.cost,s) for s in ('momentum','benchmark')},indent=2))

if __name__=='__main__': main()
