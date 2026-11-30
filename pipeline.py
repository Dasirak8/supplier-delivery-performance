"""Reproduce delivery cohorts and aggregate dashboard data with Python and SQLite."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCK = json.loads((ROOT/'source.lock.json').read_text(encoding='utf-8'))
MONTHS = tuple(f'{year}-{month:02d}' for year,num in [(2017,12),(2018,6)] for month in range(1,num+1))
STATES = set('AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO'.split())
STATUS = set('approved canceled created delivered invoiced processing shipped unavailable'.split())
FIELDS = {
    'customers': ('customer_id','customer_state'),
    'sellers': ('seller_id','seller_state'),
    'orders': ('order_id','customer_id','order_status','order_purchase_timestamp','order_delivered_customer_date','order_estimated_delivery_date'),
    'items': ('order_id','order_item_id','seller_id'),
}


def check_archive(path, lock):
    with path.open('rb') as f:
        if path.stat().st_size > lock['max_archive_bytes'] or hashlib.file_digest(f,'sha256').hexdigest() != lock['archive_sha256']:
            raise ValueError('Source archive does not match locked SHA-256/size. Cache was not changed.')


def acquire(path, lock):
    if path.exists():
        check_archive(path,lock)
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        tmp = None
        try:
            read = urllib.request.Request(lock['url'], headers={'User-Agent':'OlistDeliveryStudy/1.0'})
            with urllib.request.urlopen(read, timeout=30) as response, tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
                tmp = Path(f.name)
                size = 0
                while block := response.read(1024*1024):
                    size += len(block)
                    if size > lock['max_archive_bytes']:
                        raise ValueError('Source exceeded download bound')
                    f.write(block)
            check_archive(tmp,lock)
            tmp.replace(path)
            return path
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt == 2 or (isinstance(exc, urllib.error.HTTPError) and exc.code not in {408,429,500,502,503,504}):
                raise
            time.sleep(2**attempt)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
    raise AssertionError('unreachable')


def project_rows(reader, required):
    header = next(reader, [])
    if len(header) != len(set(header)) or not set(required) <= set(header):
        raise ValueError(f'Unexpected CSV header: {header}')
    indices = [header.index(k) for k in required]
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f'Wrong CSV row width at line {reader.line_num}')
        yield tuple(row[i].strip() for i in indices)


def day(value):
    value = value.strip()
    if not value:
        return None
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}',value):
        raise ValueError(f'Malformed timestamp: {value!r}')
    return datetime.fromisoformat(value).date().isoformat()


def normalize(table, row):
    def identity(value):
        if not re.fullmatch(r'[a-f0-9]{32}',value):
            raise ValueError(f'Invalid identifier in {table}')
        return value
    if table in {'customers','sellers'}:
        key,state = row
        state = state.upper()
        if state not in STATES:
            raise ValueError(f'Invalid state in {table}: {state!r}')
        return (identity(key),state)
    if table == 'orders':
        key,customer,status,*timestamps = row
        status = status.lower()
        if status not in STATUS:
            raise ValueError(f'Unknown order status: {status!r}')
        return (identity(key),identity(customer),status,*map(day,timestamps))
    key,item,seller = row
    if not item.isascii() or not item.isdecimal() or int(item) < 1:
        raise ValueError('Invalid item sequence')
    return (identity(key),int(item),identity(seller))


def open_model():
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    db.executescript('''
        PRAGMA foreign_keys=ON;
        CREATE TABLE customers(customer_id TEXT NOT NULL PRIMARY KEY, state TEXT NOT NULL);
        CREATE TABLE sellers(seller_id TEXT NOT NULL PRIMARY KEY, state TEXT NOT NULL);
        CREATE TABLE orders(order_id TEXT NOT NULL PRIMARY KEY,
            customer_id TEXT NOT NULL REFERENCES customers, status TEXT NOT NULL,
            purchase_day TEXT, actual_day TEXT, promise_day TEXT);
        CREATE TABLE items(order_id TEXT NOT NULL REFERENCES orders,
            item_id INTEGER NOT NULL, seller_id TEXT NOT NULL REFERENCES sellers,
            PRIMARY KEY(order_id,item_id));
    ''')
    return db


def load(db,path):
    with zipfile.ZipFile(path) as archive, db:
        approved = LOCK['members']
        if any(archive.namelist().count(name) != 1 for name in approved):
            raise ValueError('Missing or duplicate archive member')
        for table, fields in FIELDS.items():
            name = f'olist_{"order_items" if table == "items" else table}_dataset.csv'
            spec = approved[name]
            if archive.getinfo(name).file_size != spec['bytes']:
                raise ValueError(f'Unexpected bytes in {name}')
            with archive.open(name) as member:
                data = member.read(spec['bytes']+1)
            if len(data) != spec['bytes'] or hashlib.sha256(data).hexdigest() != spec['sha256']:
                raise ValueError(f'Member checksum mismatch: {name}')
            reader = csv.reader(io.TextIOWrapper(io.BytesIO(data), encoding='utf-8-sig', newline=''))
            placeholders = ','.join('?' for _ in fields)
            db.executemany(f'INSERT INTO {table} VALUES ({placeholders})',
                           (normalize(table,row) for row in project_rows(reader,fields)))


def run_model(db):
    db.executescript((ROOT/'sql/model.sql').read_text(encoding='utf-8'))


def result_rows(db, statement):
    return [dict(row) for row in db.execute(statement)]


def export(db,output):
    output.mkdir(parents=True, exist_ok=True)
    cube = result_rows(db,'SELECT * FROM route_cube ORDER BY month,origin,destination')
    counts = dict(db.execute('SELECT bucket,COUNT(*) FROM classified GROUP BY bucket ORDER BY bucket').fetchall())
    if sorted({r['month'] for r in cube}) != list(MONTHS):
        raise ValueError('Eligible cohorts do not cover every expected month')
    if sum(r['orders'] for r in cube) != counts['eligible'] or sum(counts.values()) != db.execute('SELECT COUNT(*) FROM orders').fetchone()[0]:
        raise ValueError('Cohort reconciliation failed')
    if any(not 0 <= r['severe'] <= r['late'] <= r['orders'] for r in cube):
        raise ValueError('Invalid counts in route cube')
    sellers = result_rows(db, '''SELECT * FROM seller_scores
        WHERE comparable_orders >= 100 AND 5 * comparable_orders >= 4 * orders ORDER BY seller_id''')
    for i,row in enumerate(sellers,1):
        del row['seller_id']
        row['seller'] = f'S-{i:03d}'
        row['expected_late'] = round(row['expected_late'],6)
    seller_total = db.execute('SELECT COUNT(*) FROM seller_scores').fetchone()[0]
    audit = {
        'raw_counts': {t: db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in FIELDS},
        'purchase_window': ['2017-01-01','2018-06-30'], 'promise_cutoff_inclusive':'2018-07-31',
        'actual_cutoff_inclusive':'2018-08-31', 'order_dispositions': counts,
        'status_by_purchase_month': result_rows(db,'''SELECT substr(purchase_day,1,7) AS month,status,COUNT(*) AS orders
            FROM orders GROUP BY month,status ORDER BY month,status'''),
        'total_eligible_sellers':seller_total, 'watchlist_sellers':len(sellers),
    }
    for filename, rows in [('route_month.csv',cube),('seller_watchlist.csv',sellers)]:
        with (output/filename).open('w',newline='',encoding='utf-8') as f:
            writer = csv.DictWriter(f, rows[0].keys(),lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    (output/'quality_audit.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8',newline='\n')
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,default=ROOT/'.cache/olist-v2.zip')
    parser.add_argument('--output',type=Path,default=ROOT/'outputs')
    args = parser.parse_args()
    with open_model() as db:
        load(db,acquire(args.cache,LOCK))
        run_model(db)
        print(json.dumps(export(db,args.output),sort_keys=True))
    db.close()


if __name__ == '__main__':
    main()
