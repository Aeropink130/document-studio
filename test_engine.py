import unittest
from engine import Word,infer

def words(rows):
    return [Word(v,30+j*120,20+i*24,30+j*120+len(v)*5,30+i*24) for i,row in enumerate(rows) for j,v in enumerate(row) if v]

class GeometryTests(unittest.TestCase):
    def test_empty(self): self.assertEqual(infer([]),[])
    def test_prose(self): self.assertEqual(infer(words([['A sentence'],['Another sentence'],['Last sentence']])),[])
    def test_two_columns(self):
        rows=[['ID','Amount'],['001','-1,25'],['002','0,00']]
        self.assertEqual(infer(words(rows))[0]['rows'],rows)
    def test_empty_middle_cell(self):
        rows=[['ID','Name','Amount'],['001','','1,25'],['002','Book','2,00']]
        table=infer(words(rows))[0]
        self.assertEqual(table['rows'],rows)
        self.assertIsNone(table['evidence'][1][1])
    def test_provenance(self):
        table=infer(words([['ID','Value'],['001','2'],['002','3']]))[0]
        self.assertTrue(table['review_required'])
        self.assertEqual(table['evidence'][1][0]['bbox'],[30,44,45,54])
    def test_no_guessing(self):
        rows=[['ID','Quantity'],['001','A'],['002','4']]
        self.assertEqual(infer(words(rows))[0]['rows'],rows)
if __name__=='__main__': unittest.main()
