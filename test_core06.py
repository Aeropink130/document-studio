"""Core structural recovery: geometry-only regression cases, no fixture lookup."""
import unittest
from engine import Word, infer

def line(y,values,confidence=95):
    return [Word(v,30+j*120,y,30+j*120+len(v)*5,y+10,confidence)
            for j,v in enumerate(values) if v]

class Core06Tests(unittest.TestCase):
    def test_multiline_preserves_logical_row_and_evidence(self):
        w=line(20,['Code','Description','Total'])
        w+=line(44,['001','Office','12.50'])
        w+=line(57,['','supplies',''],confidence=73)
        w+=line(80,['002','Service','-4.25'])
        w+=line(104,['003','Paper','5.00'])
        tables=infer(w)
        self.assertEqual(len(tables),1)
        t=tables[0]
        self.assertEqual(t['rows'],[['Code','Description','Total'],
                         ['001','Office supplies','12.50'],
                         ['002','Service','-4.25'],['003','Paper','5.00']])
        self.assertEqual(t['evidence'][1][1],
                         {'bbox':[150,44,190,67],'ocr_min_word_confidence':73})
        self.assertIn('multiline_cell_candidate',t['flags'])
        self.assertTrue(t['review_required'])

    def test_partial_header_preserves_anchor_and_empty_position(self):
        w=line(20,['Item and name','','Total'])
        w+=line(44,['001','Book','12.50'])
        w+=line(68,['002','Paper','-4.25'])
        w+=line(92,['003','Pen','5.00'])
        t=infer(w)[0]
        self.assertEqual(t['rows'][0],['Item and name','','Total'])
        self.assertEqual(len(t['rows']),4)
        self.assertIsNone(t['evidence'][0][1])
        self.assertIn('partial_header_candidate',t['flags'])

    def test_distant_fragment_not_absorbed(self):
        w=line(20,['ID','Name','Total'])+line(44,['001','Book','3'])
        w+=line(68,['002','Pen','4'])+line(100,['','Note',''])
        w+=line(124,['003','Tape','5'])+line(148,['004','Box','6'])
        tables=infer(w)
        self.assertEqual(len(tables),2)
        self.assertFalse(any('Note' in cell for t in tables for row in t['rows'] for cell in row))

    def test_numeric_fragment_not_absorbed(self):
        w=line(20,['ID','Name','Total'])+line(44,['001','Book','3'])
        w+=line(68,['002','Pen','4'])+line(80,['','123',''])
        w+=line(104,['003','Tape','5'])+line(128,['004','Box','6'])
        self.assertFalse(any('Pen 123' in cell for t in infer(w) for row in t['rows'] for cell in row))

    def test_unaligned_title_not_invented(self):
        w=[Word('Section title',65,20,130,30)]
        w+=line(44,['001','Book','3'])+line(68,['002','Pen','4'])+line(92,['003','Tape','5'])
        t=infer(w)[0]
        self.assertEqual(t['rows'][0],['001','Book','3'])
        self.assertNotIn('partial_header_candidate',t['flags'])

class CorrespondenceTests(unittest.TestCase):
    def test_unruled_correspondence_roles(self):
        for a,b in [('Sender:','Recipient:'),('Destinatario','Remitente'),
                    ('Consignor','Consignee')]:
            w=line(20,[a,'North Company'])+line(44,[b,'South Company'])
            self.assertEqual(infer(w),[])

    def test_real_short_text_table_retained(self):
        w=line(20,['Color','Material'])+line(44,['Green','Cotton'])
        self.assertEqual(infer(w)[0]['rows'],[['Color','Material'],['Green','Cotton']])

    def test_larger_table_with_role_labels_retained(self):
        w=line(20,['Sender','Recipient'])+line(44,['North','South'])+line(68,['East','West'])
        self.assertEqual(len(infer(w)[0]['rows']),3)

if __name__=='__main__':unittest.main()
