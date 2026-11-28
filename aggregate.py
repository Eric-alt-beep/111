"""Aggregate UTC OKX 1-minute CSV bars; exclude days without both boundaries."""
import argparse
import csv
import datetime as dt
import sys

p = argparse.ArgumentParser()
p.add_argument('input', help='CSV columns: ts (milliseconds), open, high, low, close')
a = p.parse_args()
days = {}
with open(a.input, newline='', encoding='utf-8-sig') as f:
    for row in csv.DictReader(f):
        ts = int(row['ts'])
        day = ts // 86400000 * 86400000
        days.setdefault(day, []).append((ts, float(row['open']), float(row['high']),
                                        float(row['low']), float(row['close'])))
w = csv.writer(sys.stdout, lineterminator='\n')
w.writerow(['date', 'open', 'high', 'low', 'close', 'minutes'])
for day, bars in sorted(days.items()):
    bars.sort()
    stamps = [b[0] for b in bars]
    if stamps[0] != day or stamps[-1] != day + 86340000 or len(stamps) != len(set(stamps)):
        continue
    w.writerow([dt.datetime.fromtimestamp(day/1000, dt.timezone.utc).date().isoformat(),
                bars[0][1], max(b[2] for b in bars), min(b[3] for b in bars),
                bars[-1][4], len(bars)])
