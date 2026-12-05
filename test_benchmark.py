import unittest
from benchmark import measure
class ScoreTests(unittest.TestCase):
    def test_exact(self): self.assertEqual(measure([[['001','1,25']]],[[['001','1,25']]])['cell_accuracy'],1)
    def test_missing(self): self.assertEqual(measure([[['001','']]],[[['001']]])['cell_accuracy'],.5)
    def test_extra(self): self.assertEqual(measure([[['a']]],[[['a','b']]])['cell_accuracy'],.5)
    def test_none(self): self.assertEqual(measure([[['']]],[[[None]]])['cell_accuracy'],1)
    def test_numeric(self): self.assertRaises(ValueError,measure,[[['001']]],[[[1]]])
    def test_empty(self): self.assertEqual(measure([[['a']]],[])['cell_accuracy'],0)
    def test_swapped(self): self.assertEqual(measure([[['a','b']]],[[['b','a']]])['cell_accuracy'],0)
if __name__=='__main__': unittest.main()
