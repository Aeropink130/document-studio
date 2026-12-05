import unittest,tempfile,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from engine import infer,Word,extract
from export_results import xlsx,review_html
ROOT=Path(__file__).resolve().parent
class NewTests(unittest.TestCase):
    def test_right(self):
        rows=[['ID','Amount'],['001','12.00'],['002','-999.25']]
        words=[Word(v,(30 if j==0 else 300-len(v)*5),20+i*25,(30+len(v)*5 if j==0 else 300),30+i*25) for i,r in enumerate(rows) for j,v in enumerate(r)]
        self.assertEqual(infer(words)[0]['rows'],rows)
    def test_short(self):
        d=extract(ROOT/'challenges/short2_digital.pdf');self.assertEqual(len(d['tables']),1);self.assertIn('short_table_candidate',d['tables'][0]['flags'])
    def test_multiple(self):
        d=extract(ROOT/'extended/05_mixed_digital.pdf');self.assertEqual(len(d['tables']),2);self.assertEqual([t['method'] for t in d['tables']],['pdf_grid','aligned_words'])
    def test_multipage(self):
        d=extract(ROOT/'extended/04_multipage_digital.pdf');self.assertEqual([t['page'] for t in d['tables']],[1,2])
    def test_bad_geometry(self):
        with self.assertRaises(ValueError):infer([Word('bad',float('nan'),0,1,1)])
    def test_export_literal_and_no_overwrite(self):
        values=['00123','=HYPERLINK("https://example.org")','+12','-1,25','@SUM(A1)','https://example.org','<script>alert(1)</script>','Código']
        d={'tables':[{'page':1,'method':'test','rows':[values],'evidence':[[None]*len(values)]}],'warnings':['<img src=x onerror=alert(1)>']}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'out.xlsx';h=Path(td)/'review.html';xlsx(d,p);review_html(d,h)
            with zipfile.ZipFile(p) as z:
                ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};ss=ET.fromstring(z.read('xl/sharedStrings.xml'));strings=[''.join(si.itertext()) for si in ss]
                self.assertTrue(all(v in strings for v in values));
                for name in z.namelist():
                    if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                        root=ET.fromstring(z.read(name));self.assertFalse(root.findall('.//s:f',ns));self.assertFalse(root.findall('.//s:hyperlink',ns))
            original=p.read_bytes()
            with self.assertRaises(FileExistsError):xlsx(d,p)
            self.assertEqual(original,p.read_bytes());self.assertNotIn('<script>',h.read_text());self.assertIn('&lt;script&gt;',h.read_text())
    def test_invalid_shape(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.xlsx'
            with self.assertRaises(ValueError):xlsx({'tables':[{'page':1,'method':'test','rows':[['a','b']],'evidence':[[None]]}],'warnings':[]},p)
            self.assertFalse(p.exists())
if __name__=='__main__':unittest.main()
