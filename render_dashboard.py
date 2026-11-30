"""Embed the study aggregates and UI in one offline HTML dashboard."""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_metrics(path, integers, decimals=()):
    with path.open(encoding='utf-8',newline='') as f:
        for row in csv.DictReader(f):
            yield {key:(int(value) if key in integers else float(value) if key in decimals else value)
                   for key,value in row.items()}


def build(data,output):
    route_int = {'orders','late','severe','late_days','delivery_days','promise_days'}
    seller_int = {'orders','late','comparable_orders','comparable_late'}
    raw_audit = json.loads((data/'quality_audit.json').read_text(encoding='utf-8'))
    audit = {k:raw_audit[k] for k in ('order_dispositions','raw_counts')}
    payload = {'routes':list(read_metrics(data/'route_month.csv', route_int)),
               'sellers':list(read_metrics(data/'seller_watchlist.csv', seller_int, {'expected_late'})), 'audit':audit}
    embedded = json.dumps(payload,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
    template = (ROOT/'dashboard/index.template.html').read_text(encoding='utf-8')
    for key,value in {'STYLE':(ROOT/'dashboard/style.css').read_text(encoding='utf-8'),
                      'DATA':embedded,'SCRIPT':(ROOT/'dashboard/view.js').read_text(encoding='utf-8')}.items():
        template = template.replace(f'@@{key}@@',value)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template,encoding='utf-8',newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=ROOT/'outputs')
    parser.add_argument('--output',type=Path,default=ROOT/'docs/dashboard.html')
    args = parser.parse_args()
    build(args.data,args.output)
