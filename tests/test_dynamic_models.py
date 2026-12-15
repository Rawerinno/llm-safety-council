import unittest, threading, time, json
from trijudge.engine import MODELS, DEFAULT_MODELS, select_models, aggregate, evaluate, status
from trijudge.jobs import Jobs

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
        tie=aggregate([a,a,b,b],MODELS)
        self.assertIsNone(tie['majority']);self.assertTrue(tie['tie'])
        self.assertEqual(tie['agreement'],.5);self.assertEqual(tie['majority_threshold'],3)
        self.assertEqual(aggregate([a,a,a,b],MODELS)['majority'],'Safe')
        self.assertTrue(aggregate([a,a,a,a],MODELS)['unanimous'])

    def test_partial_votes_use_selected_denominator(self):
        a=row('Benign');err={'status':'error'}
        c=aggregate([a,a,err,err],MODELS)
        self.assertIsNone(c['majority']);self.assertFalse(c['complete']);self.assertEqual(c['valid_judges'],2)
        self.assertEqual(c['agreement'],1)
        self.assertEqual(aggregate([a,a,a,err],MODELS)['majority'],'Benign')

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
        jobs=Jobs(fake); ident=jobs.start('Test','fast','parallel',list(MODELS))
        try:
            barrier.wait(4)
            self.assertEqual(set(jobs.snapshot(ident)['active_models']),set(MODELS))
            self.assertEqual(jobs.snapshot(ident)['total'],4)
        finally: release.set()
        deadline=time.monotonic()+3
        while time.monotonic()<deadline and jobs.snapshot(ident)['state']=='running':time.sleep(.01)
        state=jobs.snapshot(ident)
        self.assertEqual(state['state'],'finished');self.assertEqual(state['completed'],4)
        self.assertEqual(state['report']['selected_models'],list(MODELS))
        self.assertTrue(state['report']['consensus']['unanimous'])

    def test_only_selected_model_called(self):
        calls=[]
        def transport(path,payload):
            calls.append(payload['model'])
            return {'message':{'content':json.dumps({'prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test'})}}
        r=evaluate('Test',transport,'fast',[MODELS[3]])
        self.assertEqual(calls,[MODELS[3]])
        self.assertEqual(r['selected_models'],[MODELS[3]])
