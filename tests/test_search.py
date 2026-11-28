import datetime as dt
import unittest
from copy import deepcopy
from search import signal, simulate, rolling_schedule


def bars(count=800):
    start=dt.date(2023, 1, 1)
    return [{'date':start+dt.timedelta(days=i), 'open':100.0,
             'close':100.0+i*.1, 'minutes':1440} for i in range(count)]


class SearchTests(unittest.TestCase):
    def test_signal_ignores_most_recent_and_future_closes(self):
        rows=bars(); altered=deepcopy(rows); i=300
        for row in altered[i-1:]:
            row['close']=1.0
        for spec in [('trend',60,'both'),('reversal',7,'both'),('breakout',20,'both'),('buffered',60,'long')]:
            self.assertEqual(signal(rows,i,spec),signal(altered,i,spec))

    def test_schedule_ignores_quarter_future_prices(self):
        rows=bars(900); quarter=dt.date(2024,7,1)
        altered=deepcopy(rows)
        for row in altered:
            if row['date'] >= quarter:
                row['open'] *= 10
                row['close'] *= 10
        self.assertEqual(rolling_schedule(rows,quarter,quarter+dt.timedelta(days=1),.0005,.0005,.0003),
                         rolling_schedule(altered,quarter,quarter+dt.timedelta(days=1),.0005,.0005,.0003))

    def test_short_pays_assumed_funding_and_round_trip(self):
        rows=bars(); start=rows[250]['date']; end=rows[251]['date']
        result=simulate(rows,start,end,lambda r,i:-1,fee=.001,slip=0,funding=.001)
        self.assertLess(result['total'],-.0029)
        self.assertGreater(result['total'],-.0031)

if __name__=='__main__':
    unittest.main()
