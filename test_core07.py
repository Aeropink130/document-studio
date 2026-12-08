"""Synthetic PDFium recovery regressions; no private source document."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import pypdfium2 as pdfium
from reportlab.pdfgen import canvas
from core07 import suspicious, recover_grids, _preserves_clean_values


class Grid:
    def __init__(self,bbox,old,heights):
        self.bbox=bbox
        self.old=old
        self.rows=[]
        y=bbox[1]
        for h in heights:
            self.rows.append(SimpleNamespace(bbox=(bbox[0],y,bbox[2],y+h)))
            y+=h
    def extract(self):
        return self.old


class Core07Tests(unittest.TestCase):
    def make_pdf(self,lines):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/'synthetic.pdf'
        c=canvas.Canvas(str(path),pagesize=(300,400))
        c.setFont('Helvetica',9)
        for top,label,value in lines:
            c.drawString(25,400-top,label)
            if value is not None:
                c.drawRightString(255,400-top,value)
        c.save()
        doc=pdfium.PdfDocument(str(path))
        self.addCleanup(doc.close)
        page=doc[0]
        self.addCleanup(page.close)
        return SimpleNamespace(width=300,height=400,rotation=0),page

    def test_private_unicode_detection(self):
        self.assertTrue(suspicious('x\ue123'))
        self.assertTrue(suspicious('x\ufffd'))
        self.assertFalse(suspicious('México € 001 -4.25 中文'))

    def test_recover_merged_rows_and_final_row(self):
        p,pdf=self.make_pdf([(30,'Category','Count'),(54,'Alpha group','10'),
                             (78,'Beta','-4'),(102,'Gamma','001')])
        grid=Grid((15,15,280,87),[['Category','Count'],['Alpha group 10',''],['Beta','\ue123']],[24,24,24])
        result=recover_grids(p,pdf,[grid])
        table,box=result[grid.bbox]
        self.assertEqual(table['rows'],[['Category','Count'],['Alpha group','10'],['Beta','-4'],['Gamma','001']])
        self.assertGreater(box[3],87)
        self.assertTrue(table['review_required'])
        self.assertEqual(table['method'],'pdfium_recovered_grid')
        self.assertTrue(all(e is not None for row in table['evidence'] for e in row))
        self.assertLess(table['evidence'][1][0]['bbox'][2],table['evidence'][1][1]['bbox'][0])

    def test_recover_single_row_card(self):
        p,pdf=self.make_pdf([(30,'Sources',None),(54,'Example','30')])
        grid=Grid((15,15,280,39),[['Sources']],[24])
        table,_=recover_grids(p,pdf,[grid])[grid.bbox]
        self.assertEqual(table['rows'],[['Sources',''],['Example','30']])
        self.assertIsNone(table['evidence'][0][1])

    def test_clean_grid_not_replaced(self):
        p,pdf=self.make_pdf([(30,'Label','Count'),(54,'A','10'),(78,'B','20')])
        grid=Grid((15,15,280,87),[['Label','Count'],['A','10'],['B','20']],[24]*3)
        self.assertEqual(recover_grids(p,pdf,[grid]),{})

    def test_conflict_preserves_baseline(self):
        p,pdf=self.make_pdf([(30,'Label','Count'),(54,'A','10'),(78,'B','20')])
        grid=Grid((15,15,280,87),[['Label','Count'],['A','999'],['B','\ue123']],[24]*3)
        self.assertEqual(recover_grids(p,pdf,[grid]),{})

    def test_non_numeric_body_not_reinterpreted(self):
        p,pdf=self.make_pdf([(30,'Label','Name'),(54,'A','Red'),(78,'B','Blue')])
        grid=Grid((15,15,280,87),[['Label','Name'],['A','\ue123'],['B','Blue']],[24]*3)
        self.assertEqual(recover_grids(p,pdf,[grid]),{})

    def test_reconciliation(self):
        self.assertTrue(_preserves_clean_values([['Alpha 10','']], [['Alpha','10']]))
        self.assertFalse(_preserves_clean_values([['Alpha','10']], [['Alpha','11']]))


if __name__=='__main__':
    unittest.main()
