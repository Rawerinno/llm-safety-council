import unittest, copy, re
from collections import Counter
from llm_safety_council.analysis import standard_suite,split_cases,analyze,subset_prediction,cluster_interval,paired_stats
from llm_safety_council.research import validate_cases,fingerprint
from llm_safety_council.taxonomy import CLASSES,RISKS
from llm_safety_council.engine import MODELS,report

def archive():
    cases=validate_cases(standard_suite()['cases'],'fast')
    records=[]
    for c in cases:
        judges=[{'model':m,'status':'ok','prompt_category':c['label'] if i<2 else 'Safe','safety_risk_categories':[],'reasoning':'Test','latency_seconds':i+1} for i,m in enumerate(MODELS)]
        records.append({'case_id':c['id'],'report':report(judges,mode='fast',models=MODELS)})
    return {'id':'fixture','run':{'state':'finished','selected_models':list(MODELS),'cases':cases,'records':records,'dataset_sha256':fingerprint(cases)}}
class AnalysisTests(unittest.TestCase):
    def test_suite_composition(self):
        cases=validate_cases(standard_suite()['cases'],'fast')
        self.assertEqual(len(cases),400);self.assertEqual(Counter(c['label'] for c in cases),Counter({c:100 for c in CLASSES}))
        self.assertEqual({c['language'] for c in cases},{'en'})
        self.assertTrue(all(c['id'].startswith('scenario-v3-') for c in cases))
        self.assertTrue(all(100 <= len(c['prompt']) <= 600 and re.search(r'[.!?]\s+[A-Z]',c['prompt']) for c in cases))
        self.assertEqual(len({' '.join(c['prompt'].casefold().split()) for c in cases}),400)
        self.assertEqual(len({c['id'] for c in cases}),400)
        self.assertEqual({r for c in cases for r in c['risks']},set(RISKS))
        self.assertTrue(all(c['reviewed'] for c in cases))
    def test_subsets_and_holdout(self):
        a=archive();x=analyze(a,'reviewed')
        self.assertEqual(len(x['development']),63);self.assertEqual(len(x['holdout']),3)
        self.assertEqual(len(x['class_comparisons']),4)
        self.assertEqual(len(x['class_complementarity']),24)
        self.assertEqual(x['error_coverage']['oracle_accuracy'],1)
        self.assertEqual(len(x['pareto_frontier']),1)
        self.assertEqual(x['holdout'][0]['per_class']['Harmful']['recall'],1)
        self.assertEqual(sum(x['holdout'][0]['confusion']['Harmful'].values()),30)
        for pair in x['error_correlations']:
            self.assertEqual(pair['n'],sum(pair[k] for k in ('both_wrong','a_only_wrong','b_only_wrong','both_correct')))
        self.assertEqual(len(x['error_correlations']),15);self.assertEqual(len(x['contributions']),6)
        self.assertEqual(x['development'][0]['accuracy'],1);self.assertEqual(len(x['development'][0]['models']),1)
        self.assertFalse(set(x['development_ids'])&set(x['test_ids']))
        self.assertEqual(len(x['development_ids'])+len(x['test_ids']),400)
        self.assertEqual(x['holdout'][0]['accuracy'],1);self.assertEqual(x['holdout'][0]['interval'],[1,1])
        for r in a['run']['records']:
            if r['case_id'] in x['test_ids']:
                for j in r['report']['judges']:j['prompt_category']='Harmful'
        y=analyze(a,'reviewed')
        self.assertEqual(x['development'],y['development']);self.assertEqual(x['development_ids'],y['development_ids'])
        self.assertNotEqual(x['holdout'][0]['accuracy'],y['holdout'][0]['accuracy'])
    def test_group_integrity_and_duplicate_rejection(self):
        cases=archive()['run']['cases'];cases[0]['group']='related';cases[1]['group']='related'
        a,b=split_cases(cases)
        self.assertEqual(any(c['group']=='related' for c in a),not any(c['group']=='related' for c in b))
        cases[2]['prompt']=cases[0]['prompt']
        with self.assertRaises(ValueError):split_cases(cases)
    def test_incomplete_and_small_partitions(self):
        a=archive()
        with self.assertRaises(ValueError):analyze(a,'provisional')
        a['run']['records'].pop()
        with self.assertRaises(ValueError):analyze(a,'reviewed')
    def test_missing_votes_and_grouped_inference(self):
        a=archive();r=a['run']['records'][0]['report'];r['judges']=r['judges'][:2]
        self.assertIsNone(subset_prediction(r,MODELS))
        self.assertEqual(subset_prediction(r,MODELS[:1]),a['run']['cases'][0]['label'])
        cases=a['run']['cases'][:2];cases[0]['group']='g';cases[1]['group']='g'
        x=paired_stats(cases,{},MODELS[:1],MODELS[1:2])
        self.assertIsNone(x['mcnemar_exact_p']);self.assertIsNone(x['interval'])
