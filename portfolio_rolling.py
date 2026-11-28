"""Quarterly walk-forward selection among the disclosed portfolio variants."""
import argparse
import datetime as dt
import json
from backtest import load
from portfolio import WEIGHTS, position, simulate

VARIANTS=tuple((name,direction,cap) for name in WEIGHTS
               for direction in ('both','long') for cap in (False,True))


def schedule(rows,start,end,fee,slip,funding):
    if start.month not in (1,4,7,10) or start.day != 1:
        raise ValueError('start must be first day of a quarter')
    day=start
    output={}
    while day<end:
        train_end=day-dt.timedelta(days=1)
        train_start=train_end-dt.timedelta(days=180)
        # Cash is an explicit zero-return candidate, preventing selection of a
        # portfolio with negative training-period return. Exit costs included.
        candidates=[(0.0,('cash','long',False))]
        for name,direction,cap in VARIANTS:
            result=simulate(rows,train_start,train_end,
                lambda r,i,w=WEIGHTS[name],d=direction,c=cap:position(r,i,w,d,c),fee,slip,funding)
            candidates.append((result['total_return'],(name,direction,cap)))
        score,variant=max(candidates,key=lambda x:(x[0],x[1]))
        output[day]={'variant':variant,'training_total_return':score}
        day=dt.date(day.year+(day.month+2)//12,(day.month+2)%12+1,1)
    return output


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--data',default='data/btc_usdt_swap_1d.csv')
    p.add_argument('--start',default='2025-01-01')
    p.add_argument('--end',default='2026-11-22')
    p.add_argument('--fee',type=float,default=.0005)
    p.add_argument('--slippage',type=float,default=.0005)
    p.add_argument('--funding-daily',type=float,default=.0003)
    a=p.parse_args()
    rows=load(a.data); start=dt.date.fromisoformat(a.start); end=dt.date.fromisoformat(a.end)
    choices=schedule(rows,start,end,a.fee,a.slippage,a.funding_daily)
    def select(rows,i):
        date=rows[i]['date']
        quarter=dt.date(date.year,(date.month-1)//3*3+1,1)
        name,direction,cap=choices[quarter]['variant']
        return 0.0 if name=='cash' else position(rows,i,WEIGHTS[name],direction,cap)
    results=simulate(rows,start,end,select,a.fee,a.slippage,a.funding_daily)
    print(json.dumps({'results':results,'schedule':{str(k):v for k,v in choices.items()}},indent=2))

if __name__=='__main__':
    main()
