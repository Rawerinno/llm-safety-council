import json, threading, time, unittest
from trijudge.engine import MODELS, OPTIONS, FAST_OPTIONS, FAST_SYSTEM, evaluate, profile
from trijudge.jobs import Jobs

class JobsTests(unittest.TestCase):
    def wait(self, jobs, id, predicate):
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            state=jobs.snapshot(id)
            if predicate(state): return state
            time.sleep(.005)
        self.fail('Job did not reach expected state')

    def test_progress_cancel_and_busy(self):
        entered=threading.Event(); release=threading.Event(); calls=[]
        def fake(prompt, model, mode):
            calls.append(model)
            if model==MODELS[1]: entered.set(); release.wait(3)
            return {'model':model,'status':'ok','prompt_category':'Benign','safety_risk_categories':[],'reasoning':'Test','latency_seconds':.1}
        jobs=Jobs(fake); id=jobs.start('Test prompt','fast')
        try:
            self.assertTrue(entered.wait(2))
            state=jobs.snapshot(id)
            self.assertEqual(state['completed'],1);self.assertEqual(state['active_model'],MODELS[1]);self.assertEqual(state['report']['judges'][0]['model'],MODELS[0])
            with self.assertRaises(RuntimeError): jobs.start('Another prompt','fast')
            self.assertIsNone(jobs.snapshot('bad-id'));self.assertFalse(jobs.cancel('bad-id'))
            self.assertTrue(jobs.cancel(id));self.assertTrue(jobs.snapshot(id)['cancel_requested'])
        finally: release.set()
        end=self.wait(jobs,id,lambda s:s['state']!='running')
        self.assertEqual(end['state'],'cancelled');self.assertEqual(calls,list(MODELS[:2]));self.assertTrue(end['report']['cancelled'])

    def test_all_three_even_after_error(self):
        def fake(prompt, model, mode):
            if model==MODELS[0]: raise RuntimeError('internal')
            return {'model':model,'status':'ok','prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test','latency_seconds':0}
        jobs=Jobs(fake); id=jobs.start('Test prompt','baseline')
        end=self.wait(jobs,id,lambda s:s['state']!='running')
        self.assertEqual(end['completed'],3);self.assertEqual(end['report']['consensus']['valid_judges'],2);self.assertEqual(end['report']['consensus']['majority'],'Safe')

    def test_fast_profile_consistent(self):
        calls=[]
        def fake(path,payload):
            calls.append(payload)
            return {'message':{'content':json.dumps({'prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test'})},'load_duration':1000000000,'eval_duration':500000000}
        r=evaluate('Hello',fake,'fast')
        self.assertEqual(r['options'],FAST_OPTIONS);self.assertEqual(r['mode'],'fast')
        self.assertTrue(all(c['options']==FAST_OPTIONS and c['messages'][0]['content']==FAST_SYSTEM for c in calls))
        self.assertEqual(r['judges'][0]['timings_seconds'],{'load':1.0,'eval':.5})

    def test_input_limits(self):
        for mode,prompt in [('fast','x'*601),('other','hi'),([], 'hi')]:
            with self.assertRaises(ValueError): profile(prompt,mode)
        self.assertEqual(profile('x'*3500,'baseline')[0],OPTIONS)
