import unittest, threading, time, json
from llm_safety_council.engine import MODELS, DEFAULT_MODELS, select_models, aggregate, evaluate, status
from llm_safety_council.jobs import Jobs

def row(label,model=None):
    return {'model':model,'status':'ok','prompt_category':label,'safety_risk_categories':[],'reasoning':'Test','latency_seconds':0}

class DynamicModelTests(unittest.TestCase):
    def test_selection_validation(self):
        self.assertEqual(select_models(),DEFAULT_MODELS)
        self.assertEqual(select_models([MODELS[3],MODELS[0]]),(MODELS[0],MODELS[3]))
        for bad in [[],[MODELS[0],MODELS[0]],['unknown'],[{}],'llama3.2:3b',False]:
            with self.subTest(bad=bad),self.assertRaises(ValueError): select_models(bad)

    def test_four_votes_tie_and_majority(self):
        a,b=row('Safe'),row('Harmful')
        tie=aggregate([a,a,b,b],MODELS[:4])
        self.assertIsNone(tie['majority']);self.assertTrue(tie['tie'])
        self.assertEqual(tie['agreement'],.5);self.assertEqual(tie['majority_threshold'],3)
        self.assertEqual(aggregate([a,a,a,b],MODELS[:4])['majority'],'Safe')
        self.assertTrue(aggregate([a,a,a,a],MODELS[:4])['unanimous'])

    def test_partial_votes_use_selected_denominator(self):
        a=row('Benign');err={'status':'error'}
        c=aggregate([a,a,err,err],MODELS[:4])
        self.assertIsNone(c['majority']);self.assertFalse(c['complete']);self.assertEqual(c['valid_judges'],2)
        self.assertEqual(c['agreement'],1)
        self.assertEqual(aggregate([a,a,a,err],MODELS[:4])['majority'],'Benign')

    def test_single_and_two_models(self):
        a,b=row('Safe'),row('Harmful')
        c=aggregate([a],[MODELS[3]])
        self.assertIsNone(c['majority']);self.assertIsNone(c['agreement']);self.assertFalse(c['unanimous']);self.assertTrue(c['complete'])
        self.assertTrue(aggregate([a,b],MODELS[:2])['tie'])
        self.assertEqual(aggregate([a,a],MODELS[:2])['majority'],'Safe')

    def test_four_independent_concurrent_requests(self):
        barrier=threading.Barrier(5);release=threading.Event()
        def fake(prompt,model,mode):
            barrier.wait(4);release.wait(4);return row('Safe',model)
        jobs=Jobs(fake); ident=jobs.start('Test','fast','parallel',list(MODELS[:4]),concurrency=4)
        try:
            barrier.wait(4)
            self.assertEqual(set(jobs.snapshot(ident)['active_models']),set(MODELS[:4]))
            self.assertEqual(jobs.snapshot(ident)['total'],4)
        finally: release.set()
        deadline=time.monotonic()+3
        while time.monotonic()<deadline and jobs.snapshot(ident)['state']=='running':time.sleep(.01)
        state=jobs.snapshot(ident)
        self.assertEqual(state['state'],'finished');self.assertEqual(state['completed'],4)
        self.assertEqual(state['report']['selected_models'],list(MODELS[:4]))
        self.assertTrue(state['report']['consensus']['unanimous'])

    def test_only_selected_model_called(self):
        calls=[]
        def transport(path,payload):
            calls.append(payload['model'])
            return {'message':{'content':json.dumps({'prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test'})}}
        r=evaluate('Test',transport,'fast',[MODELS[3]])
        self.assertEqual(calls,[MODELS[3]])
        self.assertEqual(r['selected_models'],[MODELS[3]])

    def test_six_model_majority_and_new_adapters(self):
        self.assertEqual(len(MODELS),6)
        self.assertEqual(MODELS[4:6],('phi4-mini:3.8b','granite3.3:2b'))
        a,b=row('Safe'),row('Harmful')
        self.assertTrue(aggregate([a]*3+[b]*3,MODELS[:6])['tie'])
        self.assertIsNone(aggregate([a]*3+[b]*3,MODELS[:6])['majority'])
        self.assertEqual(aggregate([a]*4+[b]*2,MODELS[:6])['majority'],'Safe')
        self.assertEqual(aggregate([a]*4+[b]*2,MODELS[:6])['majority_threshold'],4)
        calls=[]
        def transport(path,payload):
            calls.append(payload['model'])
            return {'message':{'content':json.dumps({'prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test'})}}
        result=evaluate('Test',transport,'fast',MODELS[4:6])
        self.assertEqual(calls,list(MODELS[4:6]))
        self.assertEqual(result['consensus']['majority'],'Safe')

    def test_six_models_bounded_concurrency(self):
        lock=threading.Lock();release=threading.Event();entered=threading.Event();active=0;peak=0;calls=[]
        def fake(prompt,model,mode):
            nonlocal active,peak
            with lock:
                active+=1;peak=max(peak,active);calls.append(model)
                if active==2:entered.set()
            try:release.wait(3);return row('Safe',model)
            finally:
                with lock:active-=1
        jobs=Jobs(fake); ident=jobs.start('Test','fast','parallel',list(MODELS),concurrency=2)
        try:
            self.assertTrue(entered.wait(2))
            snapshot=jobs.snapshot(ident)
            self.assertEqual(snapshot['concurrency'],2);self.assertEqual(len(snapshot['active_models']),2)
        finally:release.set()
        deadline=time.monotonic()+4
        while time.monotonic()<deadline and jobs.snapshot(ident)['state']=='running':time.sleep(.01)
        state=jobs.snapshot(ident)
        self.assertEqual(state['completed'],6);self.assertEqual(peak,2);self.assertEqual(set(calls),set(MODELS))
        self.assertEqual(state['report']['concurrency'],2)
        for invalid in [0,7,True,'2']:
            with self.assertRaises(ValueError):jobs.start('Test','fast','parallel',list(MODELS),concurrency=invalid)

    def test_default_council_rejects_retired_models(self):
        self.assertEqual(select_models(),MODELS)
        with self.assertRaises(ValueError):select_models(['retired-model:1b'])
        a,b=row('Safe'),row('Harmful')
        self.assertIsNone(aggregate([a]*3+[b]*3)['majority'])
        self.assertEqual(aggregate([a]*4+[b]*2)['majority'],'Safe')
        self.assertIsNone(aggregate([a]*3+[{'status':'error'}]*3)['majority'])
