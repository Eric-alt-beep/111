import datetime as dt
import unittest
from copy import deepcopy
from backtest import run, targets


def data():
    first=dt.date(2020,1,1)
    return [{'date':first+dt.timedelta(days=i),'SPY':100.+i,'QQQ':100.+i*.5,'IWM':100.}
            for i in range(310)]


class EquityTests(unittest.TestCase):
    def test_no_signal_lookahead(self):
        rows=data(); edited=deepcopy(rows)
        for r in edited[280:]:
            r['SPY']=.01;r['QQQ']=.01;r['IWM']=100000
        self.assertEqual(targets(rows,280),targets(edited,280))

    def test_benchmark_entry_exit_cost(self):
        rows=data()
        for r in rows:r['SPY']=100
        result=run(rows,rows[280]['date'],rows[285]['date'],.001,'benchmark')
        self.assertAlmostEqual(result['total_return'],.999**2-1)
        self.assertAlmostEqual(result['turnover'],2)

    def test_empty_eligible_universe(self):
        rows=data()
        for r in rows:
            for s in ('SPY','QQQ','IWM'):r[s]=100
        self.assertEqual(sum(targets(rows,280).values()),0)

    def test_period_beyond_data_rejected(self):
        rows=data()
        with self.assertRaises(ValueError):run(rows,rows[280]['date'],rows[-1]['date']+dt.timedelta(days=1))

if __name__=='__main__':unittest.main()
