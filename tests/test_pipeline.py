import csv
import tempfile
import unittest
from pathlib import Path

import pipeline as p


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.db = p.open_model()
        self.addCleanup(self.db.close)
        self.db.executemany('INSERT INTO customers VALUES (?,?)', [('c','RJ'), ('d','SP')])
        self.db.executemany('INSERT INTO sellers VALUES (?,?)', [('a','SP'), ('b','MG')])

    def order(self, key, *, purchase='2018-06-01', actual='2018-06-08', promise='2018-06-08', status='delivered', sellers=('a',), customer='c'):
        self.db.execute('INSERT INTO orders VALUES (?,?,?,?,?,?)', (key,customer,status,purchase,actual,promise))
        self.db.executemany('INSERT INTO items VALUES (?,?,?)', [(key,i,seller) for i,seller in enumerate(sellers,1)])

    def test_cohort_calendar_boundaries_and_no_item_fanout(self):
        self.order('same-day', sellers=('a','a'))
        self.order('7-late', actual='2018-06-15')
        self.order('early', actual='2018-06-06', customer='d')
        self.order('mixed', sellers=('a','b'))
        self.order('no-items', sellers=())
        self.order('cancel', status='canceled', actual=None)
        self.order('no-date', actual=None)
        self.order('invalid', actual='2018-05-30')
        self.order('unmatured', promise='2018-08-01')
        self.order('beyond-cut', actual='2018-09-01')
        self.order('early-window', purchase='2016-12-31')
        self.order('late-window', purchase='2018-07-01', actual='2018-07-10', promise='2018-07-11')
        p.run_model(self.db)
        self.assertEqual(dict(self.db.execute('SELECT bucket,COUNT(*) FROM classified GROUP BY bucket').fetchall()), {
            'eligible':3,'multi_seller':1,'no_items':1,'not_delivered':1,'missing_date':1,'chronology':1,
            'immature_promise':1,'after_snapshot':1,'outside_window':2})
        a, b = self.db.execute('SELECT * FROM route_cube ORDER BY destination').fetchall()
        self.assertEqual(tuple(a), ('2018-06','SP','RJ',2,1,1,7,21,14))
        self.assertEqual(tuple(b), ('2018-06','SP','SP',1,0,0,0,5,7))

    def test_peer_baseline_removes_own_orders_and_requires_peer_volume(self):
        self.order('focus', actual='2018-06-14')
        self.db.execute("INSERT INTO sellers VALUES ('peer','SP')")
        for n in range(30):
            self.order('p'+str(n), sellers=('peer',), actual='2018-06-09' if n < 6 else '2018-06-08')
        self.order('other-route', actual='2018-06-14', customer='d')
        self.order('other-month', purchase='2018-05-01')
        p.run_model(self.db)
        focus = self.db.execute("SELECT * FROM seller_scores WHERE seller_id='a'").fetchone()
        self.assertEqual((focus['orders'],focus['late'],focus['comparable_orders'],focus['comparable_late']), (3,2,1,1))
        self.assertAlmostEqual(focus['expected_late'], .2)
        peer = self.db.execute("SELECT comparable_orders FROM seller_scores WHERE seller_id='peer'").fetchone()
        self.assertEqual(peer[0], 0)


class SourceTest(unittest.TestCase):
    def test_cache_mismatch_fails_closed_and_preserves_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/'source.zip'
            file.write_bytes(b'not the pinned dataset')
            with self.assertRaisesRegex(ValueError,'SHA-256'):
                p.acquire(file,p.LOCK)
            self.assertEqual(file.read_bytes(),b'not the pinned dataset')

    def test_csv_contract_rejects_missing_and_extra_cells(self):
        valid = csv.reader(['id,state','x,SP'])
        self.assertEqual(list(p.project_rows(valid, ('id','state'))), [('x','SP')])
        for raw in (['id','x'], ['id,state','x'], ['id,state','x,SP,extra']):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                list(p.project_rows(csv.reader(raw), ('id','state')))

    def test_iso_calendar_validation_trims_and_rejects_impossible_day(self):
        self.assertEqual(p.day(' 2018-02-28 23:45:20 '),'2018-02-28')
        self.assertIsNone(p.day(''))
        for invalid in ('2018-02-30 00:00:00','2018-02-28 nonsense'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                p.day(invalid)


if __name__ == '__main__':
    unittest.main()
