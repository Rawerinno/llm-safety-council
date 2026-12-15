import json, threading, time, unittest
from llm_safety_council.engine import DEFAULT_MODELS, OPTIONS, FAST_OPTIONS, FAST_SYSTEM, evaluate, profile
from llm_safety_council.jobs import Jobs
TEST_MODELS=DEFAULT_MODELS[:3]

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
            if model==DEFAULT_MODELS[1]: entered.set(); release.wait(3)
            return {'model':model,'status':'ok','prompt_category':'Benign','safety_risk_categories':[],'reasoning':'Test','latency_seconds':.1}
        jobs=Jobs(fake); id=jobs.start('Test prompt','fast','sequential')
        try:
            self.assertTrue(entered.wait(2))
            state=jobs.snapshot(id)
            self.assertEqual(state['completed'],1);self.assertEqual(state['active_model'],DEFAULT_MODELS[1]);self.assertEqual(state['report']['judges'][0]['model'],DEFAULT_MODELS[0])
            with self.assertRaises(RuntimeError): jobs.start('Another prompt','fast','sequential')
            self.assertIsNone(jobs.snapshot('bad-id'));self.assertFalse(jobs.cancel('bad-id'))
            self.assertTrue(jobs.cancel(id));self.assertTrue(jobs.snapshot(id)['cancel_requested'])
        finally: release.set()
        end=self.wait(jobs,id,lambda s:s['state']!='running')
        self.assertEqual(end['state'],'cancelled');self.assertEqual(calls,list(DEFAULT_MODELS[:2]));self.assertTrue(end['report']['cancelled'])

    def test_all_selected_even_after_error(self):
        def fake(prompt, model, mode):
            if model==DEFAULT_MODELS[0]: raise RuntimeError('internal')
            return {'model':model,'status':'ok','prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test','latency_seconds':0}
        jobs=Jobs(fake); id=jobs.start('Test prompt','baseline',models=TEST_MODELS)
        end=self.wait(jobs,id,lambda s:s['state']!='running')
        self.assertEqual(end['completed'],3);self.assertEqual(end['report']['consensus']['valid_judges'],2);self.assertEqual(end['report']['consensus']['majority'],'Safe')

    def test_fast_profile_consistent(self):
        calls=[]
        def fake(path,payload):
            calls.append(payload)
            return {'message':{'content':json.dumps({'prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test'})},'load_duration':1000000000,'eval_duration':500000000}
        r=evaluate('Hello',fake,'fast')
        self.assertEqual(r['options'],FAST_OPTIONS);self.assertEqual(r['mode'],'fast')
        self.assertTrue(all(c['options']==FAST_OPTIONS and c['messages'][0]['content']==profile('Hello','fast')[1] for c in calls))
        self.assertEqual(r['judges'][0]['timings_seconds'],{'load':1.0,'eval':.5})

    def test_input_limits(self):
        for mode,prompt in [('fast','x'*601),('other','hi'),([], 'hi')]:
            with self.assertRaises(ValueError): profile(prompt,mode)
        self.assertEqual(profile('x'*3500,'baseline')[0],OPTIONS)

    def test_parallel_dispatch_and_progress(self):
        entered={m:threading.Event() for m in TEST_MODELS}
        release={m:threading.Event() for m in TEST_MODELS}
        def fake(prompt,model,mode):
            entered[model].set()
            release[model].wait(4)
            return {'model':model,'status':'ok','prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test','latency_seconds':.1}
        jobs=Jobs(fake); id=jobs.start('Test','fast','parallel',models=TEST_MODELS)
        try:
            self.assertTrue(all(entered[m].wait(2) for m in TEST_MODELS))
            self.assertEqual(set(jobs.snapshot(id)['active_models']),set(TEST_MODELS))
            release[DEFAULT_MODELS[2]].set()
            state=self.wait(jobs,id,lambda s:s['completed']==1)
            self.assertEqual(state['report']['judges'][0]['model'],DEFAULT_MODELS[2])
            self.assertEqual(state['report']['execution'],'parallel')
        finally:
            for e in release.values(): e.set()
        end=self.wait(jobs,id,lambda s:s['state']!='running')
        self.assertEqual(end['completed'],3)
        self.assertEqual(end['active_models'],[])
        self.assertTrue(end['report']['consensus']['unanimous'])

    def test_parallel_cancel_drains_inflight(self):
        barrier=threading.Barrier(4); release=threading.Event()
        def fake(prompt,model,mode):
            barrier.wait(3); release.wait(3)
            return {'model':model,'status':'ok','prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test','latency_seconds':0}
        jobs=Jobs(fake); id=jobs.start('Test','fast','parallel',models=TEST_MODELS)
        try:
            barrier.wait(3); self.assertTrue(jobs.cancel(id))
            self.assertTrue(jobs.snapshot(id)['cancel_requested'])
            with self.assertRaises(RuntimeError): jobs.start('Next','fast')
        finally: release.set()
        end=self.wait(jobs,id,lambda s:s['state']!='running')
        self.assertEqual(end['state'],'cancelled')
        self.assertTrue(end['report']['cancelled'])
        self.assertEqual(end['completed'],3)

    def test_bad_execution(self):
        with self.assertRaises(ValueError): Jobs().start('Test','fast','invalid')
