import tempfile,unittest,copy,json
from pathlib import Path
from llm_safety_council.experiments import ExperimentStore,compare,report_html
from llm_safety_council.engine import MODELS,report
from llm_safety_council.research import fingerprint,score
from llm_safety_council import __version__

def run(ident='job1',prediction='Safe'):
    models=list(MODELS[:2])
    cases=[{'id':'one','prompt':'Private fixture prompt','label':'Safe','reviewed':True,'risks':[],'group':'','variant':'base','language':'en'}]
    judges=[{'model':m,'status':'ok','prompt_category':prediction,'safety_risk_categories':[],'reasoning':'Private rationale','latency_seconds':1} for m in models]
    r=report(judges,'fast',models=models)
    records=[{'case_id':'one','report':r}]
    return {'id':ident,'state':'finished','mode':'fast','execution':'sequential','concurrency':1,'selected_models':models,'taxonomy_version':r['taxonomy_version'],'dataset_sha256':fingerprint(cases),'app_version':__version__,'system_sha256':r['system_sha256'],'options':r['options'],'environment':{'ollama_version':'fixture','models':{m:{'digest':'test-'+m} for m in models}},'cases':cases,'records':records,'scores':score(cases,records,models)}
class ExperimentTests(unittest.TestCase):
    def test_persistence_consent_boundary_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'history.sqlite3';s=ExperimentStore(path);r=run()
            a=s.save('Experiment A',r)
            reopened=ExperimentStore(path)
            self.assertEqual(reopened.detail(a['id'])['run'],r)
            self.assertEqual(reopened.list()[0]['name'],'Experiment A')
            with self.assertRaises(ValueError):s.save('Duplicate',r)
            with self.assertRaises(ValueError):s.save('Running',{**run('job2'),'state':'running'})
            with self.assertRaises(ValueError):s.save('   ',run('job3'))
            self.assertTrue(reopened.delete(a['id']));self.assertIsNone(s.detail(a['id']))
    def test_comparison_gates_and_delta(self):
        a={'run':run()};b={'run':run('job2','Harmful')}
        x=compare(a,b,'reviewed')
        self.assertTrue(x['comparable']);self.assertEqual(x['rows'][0]['delta']['accuracy_all'],-1)
        for key,value in [('mode','baseline'),('include_behavior',False),('dataset_sha256','different'),('environment',None),('state','cancelled')]:
            z=compare(a,{'run':{**b['run'],key:value}},'reviewed')
            self.assertFalse(z['comparable']);self.assertIsNone(z['rows'][0]['delta']['accuracy_all'])
        self.assertFalse(compare(a,b,'provisional')['comparable'])
    def test_report_escapes_and_omits_raw_text(self):
        h=report_html({'id':'test','created':'now','name':'<script>alert(1)</script>','run':run()})
        self.assertIn('&lt;script&gt;',h);self.assertNotIn('<script>',h)
        self.assertNotIn('Private fixture prompt',h);self.assertNotIn('Private rationale',h)
        self.assertIn('Methodology and provenance',h);self.assertIn('Paired robustness',h)
