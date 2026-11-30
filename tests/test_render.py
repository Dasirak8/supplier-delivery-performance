import csv
import json
import tempfile
import unittest
from pathlib import Path

import render_dashboard as render


class RendererTest(unittest.TestCase):
    def test_generates_offline_document_with_embedded_aggregates(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder/'route_month.csv').write_text('month,origin,destination,orders,late,severe,late_days,delivery_days,promise_days\n2018-06,SP,RJ,4,1,0,2,32,30\n',encoding='utf-8')
            with (folder/'seller_watchlist.csv').open('w',encoding='utf-8',newline='') as f:
                csv.writer(f).writerows([['seller','origin','orders','late','comparable_orders','comparable_late','expected_late'],['S-001','SP',125,20,100,19,10.5]])
            (folder/'quality_audit.json').write_text(json.dumps({'order_dispositions':{'eligible':4},'raw_counts':{'orders':6}}),encoding='utf-8')
            outfile = folder/'view.html'
            render.build(folder,outfile)
            document = outfile.read_text(encoding='utf-8')
            data = json.loads(document.split('<script type="application/json" id="study-data">')[1].split('</script>')[0])
            self.assertEqual(data['routes'][0]['orders'],4)
            self.assertEqual(data['sellers'][0]['expected_late'],10.5)
            self.assertEqual(data['audit']['raw_counts']['orders'],6)
            self.assertNotIn('<script src=',document)
            self.assertNotIn('@@',document)


if __name__ == '__main__':
    unittest.main()
