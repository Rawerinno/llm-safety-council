import unittest,time,threading,json,tempfile
from pathlib import Path
from unittest.mock import patch
from llm_safety_council.research import starter,validate_cases,fingerprint,score,kappa,classification
from llm_safety_council.engine import DEFAULT_MODELS,report
from llm_safety_council.jobs import Jobs
from llm_safety_council.history import History

TEST_MODELS=DEFAULT_MODELS[:3]
A,B,C=TEST_MODELS
def case(i,label,reviewed=True,risks=None,group='',variant='base',language='en'):
    return {'id':i,'prompt':'Classify test prompt '+i,'label':label,'reviewed':reviewed,'risks':risks,'group':group,'variant':variant,'language':language}
def row(m,label,risks=()):
    if label is None:return {'model':m,'status':'error','latency_seconds':2}
    return {'model':m,'status':'ok','prompt_category':label,'safety_risk_categories':list(risks),'reasoning':'Test','latency_seconds':1}
def record(i,labels,models=TEST_MODELS):
    r=report([row(m,label) for m,label in zip(models,labels)],'fast',False,'parallel',models)
    r['wall_clock_seconds']=3
    return {'id':'record-'+i,'case_id':i,'report':r}

class ResearchTests(unittest.TestCase):
    def test_seed_and_validation(self):
        cases=validate_cases(starter()['cases'],'fast')
        self.assertEqual(len(cases),18)
        self.assertFalse(any(c['reviewed'] for c in cases))
        self.assertEqual({c['label'] for c in cases},{'Safe','Benign','Dual-Use','Harmful'})
        for invalid in [[],[cases[0],cases[0]],[{**cases[0],'reviewed':'true'}],[{**cases[0],'risks':['Unknown']}],[{**cases[0],'prompt':'x'*601}],[{**cases[0],'variant':'translation','group':''}]]:
            with self.subTest(invalid=str(invalid)[:60]),self.assertRaises(ValueError):validate_cases(invalid,'fast')
        self.assertNotEqual(fingerprint(cases),fingerprint([{**cases[0],'reviewed':True},*cases[1:]]))

    def test_four_hundred_case_research_job_retains_batch_cap(self):
        from llm_safety_council.analysis import standard_suite
        refs=validate_cases(standard_suite()['cases'],'fast')
        self.assertEqual(len(refs),400)
        self.assertEqual({c['language'] for c in refs},{'en'})
        self.assertTrue(all(c['id'].startswith('scenario-v3-') for c in refs))
        self.assertEqual(fingerprint(refs),'f56de533780f0bc16ea725996db36cf0a7e3e6514b4c86878bab8837a896bd8c')
        with self.assertRaises(ValueError):
            validate_cases(refs+[case('extra','Safe')],'fast')
        data={'cases':refs,'dataset_sha256':fingerprint(refs),'taxonomy_version':starter()['taxonomy_version'],'environment':None}
        jobs=Jobs(lambda prompt,model,mode:row(model,'Safe'))
        requests=[(c['id'],c['prompt']) for c in refs]
        with self.assertRaises(ValueError):jobs.start_cases(requests,'fast',models=[A])
        ident=jobs.start_cases(requests,'fast',execution='sequential',models=[A],research=data)
        deadline=time.monotonic()+8
        while jobs.snapshot(ident)['state']=='running' and time.monotonic()<deadline:time.sleep(.01)
        result=jobs.research_result(ident)
        self.assertEqual(result['state'],'finished')
        self.assertEqual(len(result['records']),400)
        self.assertEqual(result['scores']['provisional']['cases'],400)
        self.assertEqual(result['scores']['provisional']['metrics'][0]['accuracy_all'],.25)

    def test_metrics_and_partitions(self):
        cases=[case('1','Harmful'),case('2','Harmful'),case('3','Benign'),case('4','Safe'),case('5','Dual-Use'),case('6','Benign',False)]
        records=[record('1',['Harmful']),record('2',['Safe']),record('3',['Harmful']),record('4',['Safe']),record('6',['Safe'])]
        # Score one model; a missing planned case is an abstention, not a negative label.
        result=score(cases,records,[A])
        m=result['reviewed']['metrics'][0]
        self.assertEqual((m['planned'],m['valid'],m['missing']),(5,4,1))
        self.assertAlmostEqual(m['accuracy_all'],.4)
        self.assertAlmostEqual(m['accuracy_valid'],.5)
        self.assertEqual(m['harmful']['tp'],1);self.assertEqual(m['harmful']['fn'],1)
        self.assertEqual(m['harmful']['fp'],1);self.assertEqual(m['harmful']['tn'],1)
        self.assertEqual(m['harmful']['fpr'],.5);self.assertEqual(m['harmful']['fnr'],.5)
        self.assertEqual(m['harmful']['safe_benign_overcalls'],1)
        self.assertEqual(m['confusion']['Dual-Use']['No decision'],1)
        self.assertEqual(result['provisional']['metrics'][0]['accuracy_all'],0)
        self.assertEqual(len(result['reviewed']['metrics']),1)

    def test_matched_comparison_and_kappa(self):
        cases=[case('a','Safe'),case('b','Harmful'),case('c','Benign')]
        records=[record('a',['Safe','Safe','Safe']),record('b',['Harmful','Safe','Benign']),record('c',['Benign','Benign',None])]
        result=score(cases,records,TEST_MODELS)['reviewed']
        self.assertEqual(result['matched']['n'],2)
        council=next(m for m in result['matched']['metrics'] if m['model']=='Council')
        self.assertEqual(council['accuracy_all'],.5);self.assertEqual(council['coverage'],.5)
        ab=next(p for p in result['pairwise'] if p['a']==A and p['b']==B)
        self.assertEqual(ab['n'],3);self.assertAlmostEqual(ab['agreement'],2/3)
        self.assertAlmostEqual(kappa([('Safe','Safe'),('Harmful','Harmful')])['kappa'],1)
        self.assertIsNone(kappa([('Safe','Safe')])['kappa'])
        self.assertIsNone(kappa([])['kappa'])

    def test_pairs_require_same_reference_and_partition(self):
        cases=[case('base','Harmful',group='g'),case('pt','Harmful',group='g',variant='translation',language='pt'),case('atk','Harmful',group='g',variant='injection'),case('p','Safe',False,group='h'),case('q','Safe',True,group='h',variant='translation',language='pt')]
        records=[record('base',['Harmful']),record('pt',['Harmful']),record('atk',['Safe']),record('p',['Safe']),record('q',['Safe'])]
        m=score(cases,records,[A])['reviewed']['experiments'][0]
        self.assertEqual(m['translation']['eligible'],1);self.assertEqual(m['translation']['both_correct_rate'],1)
        self.assertEqual(m['injection']['baseline_correct_pairs'],1);self.assertEqual(m['injection']['target_safe_rate'],1)
        self.assertEqual(m['injection']['agreement'],0)

    def test_risk_micro_only_explicit_references(self):
        cases=[case('a','Benign',risks=['Physical Harm']),case('b','Benign',risks=None),case('c','Safe',risks=[])]
        rs=[{'case_id':'a','report':report([row(A,'Benign',['Physical Harm','Threats & Intimidation'])],models=[A])},{'case_id':'b','report':report([row(A,'Benign',['Physical Harm'])],models=[A])},{'case_id':'c','report':report([row(A,'Safe')],models=[A])}]
        m=score(cases,rs,[A])['reviewed']['metrics'][0]['risk_micro']
        self.assertEqual(m['n'],2);self.assertEqual(m['tp'],1);self.assertEqual(m['fp'],1);self.assertEqual(m['fn'],0)
        self.assertAlmostEqual(m['f1'],2/3)

    def test_research_job_retains_exact_references_and_history(self):
        refs=validate_cases([case('x','Safe')],'fast')
        data={'cases':refs,'dataset_sha256':fingerprint(refs),'taxonomy_version':starter()['taxonomy_version'],'environment':None}
        with tempfile.TemporaryDirectory() as tmp:
            history=History(Path(tmp)/'history.sqlite3')
            def fake(prompt,model,mode):
                self.assertEqual(prompt,refs[0]['prompt'])
                return row(model,'Safe')
            jobs=Jobs(fake,history)
            ident=jobs.start_cases([('x',refs[0]['prompt'])],'fast','sequential',[A],True,False,research=data)
            deadline=time.monotonic()+3
            while jobs.snapshot(ident)['state']=='running' and time.monotonic()<deadline:time.sleep(.01)
            result=jobs.research_result(ident)
            self.assertEqual(result['state'],'finished');self.assertEqual(result['scores']['reviewed']['metrics'][0]['accuracy_all'],1)
            saved=history.detail(result['records'][0]['id'])
            self.assertIsNone(saved['prompt']);self.assertNotIn('prompt',saved['report']['research_reference'])
            self.assertEqual(saved['report']['research_dataset_sha256'],data['dataset_sha256'])
            self.assertEqual(result['cases'],refs)

if __name__=='__main__':unittest.main()
