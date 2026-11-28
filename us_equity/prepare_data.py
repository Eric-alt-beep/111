"""Extract SPY/QQQ/IWM from the referenced third-party wide CSV snapshot."""
import argparse
import csv
import hashlib
import pathlib

p=argparse.ArgumentParser()
p.add_argument('source')
p.add_argument('--out',default='data/us_etfs.csv')
a=p.parse_args()
source=pathlib.Path(a.source)
raw=source.read_bytes()
# Git blob digest binds the input to the published immutable snapshot.
digest=hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()
if digest!='3e68b4ee92b6a7078e86fc63449bfb7dc23ad071':
    raise SystemExit(f'Unexpected upstream Git blob: {digest}')
with source.open(encoding='utf-8-sig',newline='') as f:
    rows=list(csv.DictReader(f))
out=pathlib.Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
with out.open('w',encoding='utf-8',newline='') as f:
    writer=csv.writer(f,lineterminator='\n');writer.writerow(['Date','SPY','QQQ','IWM'])
    for r in rows:
        if r['Date'] >= '2006-01-01' and all(r[s] for s in ('SPY','QQQ','IWM')):
            writer.writerow([r[s] for s in ('Date','SPY','QQQ','IWM')])
print('Output SHA-256:',hashlib.sha256(out.read_bytes()).hexdigest())
