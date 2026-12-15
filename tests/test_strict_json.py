import unittest
from llm_safety_council.strict_json import loads
from llm_safety_council.engine import NoRedirect
class StrictJSONTests(unittest.TestCase):
    def test_invalid_inputs(self):
        for raw in ('{"x":1,"x":2}','{"x":1e309}','{"x":NaN}',r'{"x":"\ud800"}','['*40+'0'+']'*40):
            with self.subTest(raw=raw),self.assertRaises(ValueError):loads(raw)
        self.assertEqual(loads('{"x":[1,2.0,"ok"]}'),{'x':[1,2.0,'ok']})
    def test_redirect_refused(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,'',{},'http://example.invalid'))
