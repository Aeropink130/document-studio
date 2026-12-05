import unittest
from pathlib import Path
from unittest.mock import patch
from engine import extract, restore_rotation, scan_tables, Word

ROOT=Path(__file__).resolve().parent

class Core05Tests(unittest.TestCase):
    def test_rotated_digital(self):
        tables=extract(ROOT/'extended/09_rotated_digital.pdf')['tables']
        self.assertEqual(len(tables),1)
        self.assertEqual(tables[0]['rows'][0],['Clave','Descripción','Total'])
        self.assertEqual(tables[0]['rows'][-1],['09005','Revisión','168.25'])
        self.assertIn('orientation_corrected_90',tables[0]['flags'])
    def test_rotation_evidence(self):
        for angle,expected in [(90,[70,10,80,30]),(270,[20,170,30,190])]:
            t={'evidence':[[{'bbox':[10,20,30,30]},None]]}
            self.assertEqual(restore_rotation([t],angle,100,200)[0]['evidence'][0][0]['bbox'],expected)
    def test_mixed_layer_fallback(self):
        t={'rows':[['a','b'],['c','d']],'evidence':[[None,None],[None,None]],'method':'ocr_aligned_words'}
        with patch('engine.scan_tables',return_value=[t]) as scan:
            d=extract(ROOT/'extended/17_mixed_layer_scan.pdf')
            scan.assert_called_once()
        self.assertIn('mixed_layer_ocr_fallback',d['tables'][0]['flags'])
    def test_readable_page_does_not_rotate(self):
        words=[Word(v,20+j*120,20+i*24,20+j*120+len(v)*5,30+i*24,95) for i,r in enumerate([['ID','Total'],['001','12.50'],['002','-4.25']]) for j,v in enumerate(r)]
        with patch('engine.ocr_words',return_value=words) as ocr:
            tables=scan_tables(None,'eng+spa')
            ocr.assert_called_once_with(None,'eng+spa')
        self.assertEqual(tables[0]['rows'][2],['002','-4.25'])

if __name__=='__main__':unittest.main()
