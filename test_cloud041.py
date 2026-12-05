import unittest
from adapters04 import paddle_tables

class PaddleTests(unittest.TestCase):
    def test_tables(self):
        self.assertEqual(paddle_tables({'res':{'table_res_list':[{'pred_html':'<table><tr><td>0001</td></tr></table>'}]}}),[[['0001']]])
    def test_empty_list(self):
        self.assertEqual(paddle_tables({'table_res_list':[]}),[])
    def test_no_table_evidence(self):
        self.assertEqual(paddle_tables({'parsing_res_list':[{'block_label':'text'}],'layout_det_res':{'boxes':[{'label':'text'}]}}),[])
    def test_missing_results(self):
        for value in ({},{'table_res_list':None},{'parsing_res_list':[],'layout_det_res':{'boxes':[{'label':'table'}]}},{'model_settings':{'use_table_recognition':False},'table_res_list':[]}):
            with self.subTest(value=value),self.assertRaises(ValueError):paddle_tables(value)
    def test_parsed_html(self):
        self.assertEqual(paddle_tables({'parsing_res_list':[{'block_label':'table','block_content':'<table><tr><td>x</td></tr></table>'}],'layout_det_res':{'boxes':[{'label':'table'}]}}),[[['x']]])
    def test_malformed_parsed_html(self):
        with self.assertRaises(ValueError):paddle_tables({'parsing_res_list':[{'block_label':'table','block_content':'bad'}],'layout_det_res':{'boxes':[{'label':'table'}]}})
