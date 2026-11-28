import datetime as dt
import unittest
from copy import deepcopy
from portfolio import WEIGHTS, factors, position, simulate
from portfolio_rolling import schedule


def rows(count=900):
    first=dt.date(2023,1,1)
    return [{'date':first+dt.timedelta(days=i),'open':100.,
             'close':100.+(i % 20)*.1, 'minutes':1440} for i in range(count)]


class PortfolioTests(unittest.TestCase):
    def test_signals_do_not_use_yesterday_or_future(self):
        original=rows(); modified=deepcopy(original); i=300
        for bar in modified[i-1:]:
            bar['close']*=5
        self.assertEqual(factors(original,i),factors(modified,i))

    def test_position_bounds_and_volatility_cap(self):
        data=rows()
        for weights in WEIGHTS.values():
            both=position(data,300,weights,'both',False)
            long=position(data,300,weights,'long',False)
            capped=position(data,300,weights,'both',True)
            self.assertTrue(-1<=both<=1 and 0<=long<=1)
            self.assertLessEqual(abs(capped),abs(both)+1e-12)

    def test_flat_and_round_trip_costs(self):
        data=rows(); start=data[250]['date'];end=data[251]['date']
        cash=simulate(data,start,end,lambda r,i:0,fee=.001,slip=0,funding=.001)
        invested=simulate(data,start,end,lambda r,i:.5,fee=.001,slip=0,funding=.001)
        self.assertEqual(cash['total_return'],0)
        self.assertAlmostEqual(invested['total_return'],-.0015005,delta=.00001)

    def test_selection_does_not_use_quarter_prices(self):
        data=rows(); altered=deepcopy(data); quarter=dt.date(2024,7,1)
        for bar in altered:
            if bar['date']>=quarter:
                bar['open']*=3
                bar['close']*=3
        self.assertEqual(schedule(data,quarter,quarter+dt.timedelta(days=1),.0005,.0005,.0003),
                         schedule(altered,quarter,quarter+dt.timedelta(days=1),.0005,.0005,.0003))

if __name__=='__main__':
    unittest.main()
