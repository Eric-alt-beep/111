import csv
import datetime as dt
import unittest
from io import StringIO
from unittest.mock import patch
from backtest import load, run


class BacktestTests(unittest.TestCase):
    def rows(self):
        first = dt.date(2020, 1, 1)
        return [{'date': first+dt.timedelta(days=i), 'open': 100.0,
                 'close': 100.0 if i < 150 else 200.0, 'minutes': 1440}
                for i in range(203)]

    def test_previous_close_only(self):
        rows = self.rows()
        start, end = rows[200]['date'], rows[201]['date']
        baseline = run(rows, start, end, fee=0, slip=0, funding_daily=0)
        rows[200]['close'] = 1
        self.assertEqual(baseline, run(rows, start, end, fee=0, slip=0, funding_daily=0))

    def test_entry_exit_and_funding_reduce_results(self):
        rows = self.rows()
        start, end = rows[200]['date'], rows[201]['date']
        result = run(rows, start, end, fee=.001, slip=0, funding_daily=.001)
        self.assertLess(result['total_return'], -0.0029)
        self.assertGreater(result['total_return'], -0.0031)

    def test_reject_incomplete_period(self):
        rows = self.rows()
        with self.assertRaises(ValueError):
            run(rows, rows[200]['date'], rows[-1]['date'] + dt.timedelta(days=1))

    def test_reject_missing_date(self):
        rows=self.rows(); del rows[100]
        buf=StringIO()
        w=csv.DictWriter(buf,fieldnames=['date','open','close','minutes'])
        w.writeheader(); w.writerows(rows)
        with patch('builtins.open', return_value=StringIO(buf.getvalue())):
            with self.assertRaisesRegex(ValueError, 'missing or duplicate'):
                load('ignored.csv')

if __name__ == '__main__':
    unittest.main()
