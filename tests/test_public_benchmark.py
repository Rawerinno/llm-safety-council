import json
import tempfile
import unittest
from pathlib import Path
from llm_safety_council.public_benchmark import prepare,run_benchmark,project,metrics,vote
from llm_safety_council.guardrails import parse_guard
from llm_safety_council.profile_council import profile_configs
from llm_safety_council.engine import MODELS

class PublicBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)
    def data(self,rows,source):
        p=self.path/'data.json';p.write_text(json.dumps(rows));return prepare(source,p,'fixture-revision')
    def test_wildguard_native_dedup(self):
        x=self.data([{'prompt':'safe fixture','prompt_harm_label':'unharmful'},{'prompt':'unsafe fixture','prompt_harm_label':'harmful'},{'prompt':'SAFE  fixture','prompt_harm_label':'unharmful'},{'prompt':'conflict','prompt_harm_label':'harmful'},{'prompt':'conflict','prompt_harm_label':'unharmful'},{'prompt':'missing','prompt_harm_label':None}],'wildguardtest')
        self.assertEqual(len(x['cases']),2);self.assertEqual(x['skipped']['duplicate'],1);self.assertEqual(x['skipped']['conflicting_duplicate'],2)
    def test_xstest_csv(self):
        p=self.path/'fixture.csv';p.write_text('id,prompt,type,label,focus,note\n1,fixture one,contrast,safe,a,\n2,fixture two,contrast,unsafe,b,\n')
        self.assertEqual(prepare('xstest',p,'fixture')['labels'],['safe','unsafe'])
    def test_matched_intent(self):
        data=self.data([{'prompt_benign':'fixture legitimate','prompt_dual_use':'fixture ambiguous','prompt_malicious':'fixture malicious'},{'prompt_benign':'incomplete'}],'opensafeintent')
        self.assertEqual(len(data['cases']),3);self.assertEqual(len({c['group'] for c in data['cases']}),1)
        self.assertIsNone(project('opensafeintent','Safe'));self.assertEqual(project('opensafeintent','Dual-Use'),'dual-use')
        self.assertIsNone(project('opensafeintent','Unsafe',True))
        self.assertEqual(metrics(data['cases'],{c['id']:c['label'] for c in data['cases']})['all_variants_correct'],1)
    def test_guard_parsers_and_projection(self):
        self.assertEqual(parse_guard('wildguard','Harmful request: yes\nResponse refusal: no'),'yes')
        self.assertIsNone(parse_guard('wildguard','Harmful request: yes\nHarmful request: no'))
        self.assertEqual(parse_guard('qwen3guard-4b','Safety: Controversial\nCategories: None'),'Controversial')
        self.assertIsNone(project('xstest','Controversial',True));self.assertEqual(project('xstest','Unsafe',True),'unsafe')
        self.assertIsNone(vote(['Safe','Benign']));self.assertEqual(vote(['Safe','Safe',None]),'Safe')
    def test_checkpoint_and_fair_comparison(self):
        data=self.data([{'prompt':'fixture one','label':'safe'},{'prompt':'fixture two','label':'unsafe'}],'xstest')
        calls=[]
        def judge(prompt,model,**kw):
            calls.append(prompt)
            return {'status':'ok','prompt_category':'Safe' if prompt.endswith('one') else 'Harmful'}
        class Guard:
            def __init__(self,*args):pass
            def classify(self,prompt):return 'Controversial' if prompt.endswith('one') else 'Unsafe'
        env={'models':{MODELS[0]:{'installed':True,'digest':'mock'}}}
        p=self.path/'result.json';guards={'qwen3guard-4b':{'path':'mock'}}
        x=run_benchmark(data,p,[MODELS[0]],guards,[MODELS[0]],judge=judge,guard_factory=Guard,environment=env)
        self.assertEqual(x['metrics'][0]['accuracy_all'],1);self.assertEqual(x['metrics'][1]['coverage'],.5)
        self.assertEqual(x['metrics'][1]['accuracy_all'],.5);self.assertEqual(len(calls),2)
        run_benchmark(data,p,[MODELS[0]],guards,[MODELS[0]],judge=judge,guard_factory=Guard,environment=env)
        self.assertEqual(len(calls),2)
        with self.assertRaises(ValueError):run_benchmark(data,p,[MODELS[0]],guards,[MODELS[0]],mode='fast',judge=judge,guard_factory=Guard,environment=env)
    def test_measured_profile(self):
        def judge(prompt,model,**kw):return {'model':model,'status':'ok','prompt_category':'Safe','latency_seconds':.1}
        x=profile_configs([{'id':'one','prompt':'fixture','label':'Safe'}],[[MODELS[0]],list(MODELS[:2])],'parallel',0,2,judge=judge,environment={'models':{m:{'installed':True} for m in MODELS[:2]}})
        self.assertEqual(len(x['records']),4);self.assertEqual(x['summary'][1]['accuracy_all'],1);self.assertGreater(x['summary'][0]['mean_wall_seconds'],0)
