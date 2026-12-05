import unittest,tempfile,json
from pathlib import Path
from types import SimpleNamespace as N
from adapters04 import html_grid,docling_grid
from benchmark04 import aggregate,cases_load,journal_read,report,ROOT
from benchmark import measure
from worker04 import validate

class NewBenchmarkTests(unittest.TestCase):
    def test_corpus(self):
        cases=cases_load();self.assertEqual(len(cases),100);self.assertEqual(len({c['id'] for c in cases}),100)
    def test_html_cells(self):
        self.assertEqual(html_grid('<table><thead><tr><th>SKU</th><th>Precio</th></tr></thead><tr><td>0001</td><td>1,23 &amp; 2</td></tr></table>'),[['SKU','Precio'],['0001','1,23 & 2']])
    def test_html_spans(self):
        self.assertEqual(html_grid('<table><tr><td colspan="2">Total</td></tr><tr><td rowspan="2">001</td><td>10</td></tr><tr><td>20</td></tr></table>'),[['Total',''],['001','10'],['','20']])
    def test_html_malformed(self):
        with self.assertRaises(ValueError):html_grid('<table><tr><td colspan="10000">A</td></tr></table>')
    def test_docling_spans(self):
        data=N(num_rows=2,num_cols=2,table_cells=[N(start_row_offset_idx=0,end_row_offset_idx=1,start_col_offset_idx=0,end_col_offset_idx=2,text='Title'),N(start_row_offset_idx=1,end_row_offset_idx=2,start_col_offset_idx=0,end_col_offset_idx=1,text='0001')]);self.assertEqual(docling_grid(data),[['Title',''],['0001','']])
    def test_docling_overlap(self):
        cell=N(start_row_offset_idx=0,end_row_offset_idx=1,start_col_offset_idx=0,end_col_offset_idx=1,text='1');data=N(num_rows=1,num_cols=1,table_cells=[cell,cell])
        with self.assertRaises(ValueError):docling_grid(data)
    def test_missing_penalty(self):
        good={'status':'ok','seconds':1.,**measure([[['x']]],[[['x']]])};missing={'status':'not_run','seconds':None,**measure([[['y']]],[])};s=aggregate([good,missing],True);self.assertEqual(s['cell_accuracy_all'],.5);self.assertEqual(s['cell_accuracy_ok'],1.);self.assertEqual(s['not_run'],1);self.assertIsNone(aggregate([missing],False)['cell_accuracy_all'])
    def test_false_positive(self):
        s=aggregate([{'status':'ok','seconds':1,**measure([],[[['x']]])}],True);self.assertEqual(s['false_positive_no_table'],1)
    def test_journal_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test';p.write_bytes(b'{"event":"init"}\n{"event":');self.assertEqual(journal_read(p),[{'event':'init'}])
    def test_numeric_rejected(self):
        with self.assertRaises(ValueError):validate([[[12]]])
