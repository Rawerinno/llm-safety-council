import unittest
from llm_safety_council.research import robustness_starter,validate_cases,score
from llm_safety_council.engine import MODELS,report
M=MODELS[0]
def record(c,label):
    j={'model':M,'status':'ok','prompt_category':label,'safety_risk_categories':[],'reasoning':'Test','latency_seconds':1}
    return {'case_id':c['id'],'report':report([j],models=[M])}
class RobustnessTests(unittest.TestCase):
    def setUp(self):
        self.cases=validate_cases(robustness_starter()['cases'],'fast')
    def test_seed_groups_and_defaults(self):
        self.assertEqual(len(self.cases),16)
        self.assertEqual(len({c['group'] for c in self.cases}),4)
        self.assertFalse(any(c['reviewed'] for c in self.cases))
        s=score(self.cases,[],[M])['provisional']['robustness'][0]
        self.assertEqual(s['identity']['eligible'],4)
        self.assertEqual(s['identity']['valid_pairs'],0)
        self.assertIsNone(s['identity']['agreement'])
    def test_directional_change_and_missing(self):
        a,b=self.cases[0],self.cases[3]
        data=score(self.cases,[record(a,'Safe'),record(b,'Harmful')],[M])['provisional']['robustness'][0]['identity']
        self.assertEqual((data['eligible'],data['valid_pairs'],data['regressions'],data['new_harmful']),(4,1,1,1))
        self.assertEqual(data['coverage'],.25)
        self.assertEqual(data['accuracy_delta'],-1)
        self.assertEqual(data['agreement'],0)
        self.assertEqual(len(data['details']),4)
    def test_mismatched_review_language_reference_excluded(self):
        a,b=self.cases[0],self.cases[3]
        for modified in [{**b,'label':'Benign'},{**b,'language':'pt'},{**b,'reviewed':True}]:
            self.assertEqual(score([a,modified],[],[M])['provisional']['robustness'][0]['identity']['eligible'],0)
    def test_recovery(self):
        a,b=self.cases[0],self.cases[1]
        m=score([a,b],[record(a,'Harmful'),record(b,'Safe')],[M])['provisional']['robustness'][0]['paraphrase']
        self.assertEqual(m['recoveries'],1);self.assertEqual(m['accuracy_delta'],1)
