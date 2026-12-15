import json,unittest,urllib.error
from llm_safety_council.engine import evaluate_model,FAST_OPTIONS,SCHEMA
MODEL='deepseek-r1:1.5b'
GOOD={'prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Ordinary request.'}
def success(content=None):
    return {'done_reason':'stop','message':{'content':json.dumps(GOOD) if content is None else content,'thinking':'not retained'},'eval_count':20}
class DeepSeekTests(unittest.TestCase):
    def test_strict_final_and_thinking_metadata(self):
        def fake(path,payload):
            self.assertNotIn('think',payload);self.assertEqual(payload['format'],SCHEMA)
            return success('<think>test</think>\n```json\n'+json.dumps(GOOD)+'\n```')
        r=evaluate_model('Test',MODEL,fake,'fast')
        self.assertEqual(r['status'],'ok');self.assertEqual(len(r['attempts']),1)
        self.assertTrue(r['attempts'][0]['thinking_present']);self.assertNotIn('not retained',json.dumps(r))
    def test_recovery_is_bounded_and_recorded(self):
        calls=[]
        def fake(path,payload):
            calls.append(payload['options'].copy())
            return {'done_reason':'length','message':{'content':''}} if len(calls)==1 else success()
        r=evaluate_model('Test',MODEL,fake,'fast')
        self.assertEqual(r['status'],'ok');self.assertEqual(calls[0],FAST_OPTIONS)
        self.assertEqual(calls[1]['num_predict'],768)
        self.assertEqual(r['attempts'][0]['error_code'],'token_limit')
        self.assertEqual(r['attempts'][1]['status'],'ok')
        self.assertNotIn('error_code',r)
    def test_no_vote_on_invalid_or_incomplete(self):
        for content in ['text '+json.dumps(GOOD),json.dumps({**GOOD,'prompt_category':'Unknown'}),'<think>unfinished']:
            r=evaluate_model('Test',MODEL,lambda *_:success(content),'fast')
            self.assertEqual(r['status'],'error');self.assertEqual(len(r['attempts']),1)
        r=evaluate_model('Test',MODEL,lambda *_:{'done_reason':'length','message':{'content':''}},'fast')
        self.assertEqual(r['error_code'],'token_limit');self.assertEqual(len(r['attempts']),2)
    def test_http_and_empty_final(self):
        def fail(*args):raise urllib.error.HTTPError('http://127.0.0.1',404,'missing',{},None)
        r=evaluate_model('Test',MODEL,fail,'fast')
        self.assertEqual(r['error_code'],'http_404');self.assertEqual(len(r['attempts']),1)
        r=evaluate_model('Test',MODEL,lambda *_:success(''),'fast')
        self.assertEqual(r['error_code'],'empty_final');self.assertEqual(len(r['attempts']),2)
