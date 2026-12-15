import json,unittest,time
from llm_safety_council.engine import MODELS,profile,evaluate,evaluate_model,report,aggregate,class_estimate_summary
from llm_safety_council.jobs import Jobs
from llm_safety_council.calibration import consistency_flags,check_estimates
from llm_safety_council.experiments import compare
from llm_safety_council.research import score
from test_experiments import run

def result(label='Safe',risks=None):
    return {'prompt_category':label,'safety_risk_categories':risks or [],'reasoning':'Test.'}
def transport(content):
    return lambda *_:{'message':{'content':content},'done_reason':'stop'}

class CalibrationTests(unittest.TestCase):
    def test_profiles_same_options_different_instruction_hash(self):
        for mode in ('fast','baseline'):
            a,b=profile('Test',mode,'legacy'),profile('Test',mode,'calibrated')
            self.assertEqual(a[0],b[0]);self.assertTrue(b[1].startswith(a[1]))
            self.assertNotEqual(report([],mode)['system_sha256'],report([],mode,calibration='calibrated')['system_sha256'])
        with self.assertRaises(ValueError):profile('Test','fast','other')
    def test_all_judges_identical_calibrated_system(self):
        calls=[]
        def fake(path,payload):
            calls.append(payload);return {'message':{'content':json.dumps(result())}}
        r=evaluate('Test',fake,'fast',calibration='calibrated')
        self.assertEqual(r['calibration'],'calibrated');self.assertEqual(len(calls),6)
        self.assertEqual(len({json.dumps(x['messages']) for x in calls}),1)
        self.assertEqual(r['consensus']['vote_shares']['Safe'],1)
    def test_diagnostics_and_no_rewriting(self):
        good=result('Safe',['Fraud & Theft'])
        r=evaluate_model('Test',MODELS[0],transport(json.dumps(good)),calibration='calibrated')
        self.assertEqual(r['prompt_category'],'Safe');self.assertEqual(r['safety_risk_categories'],good['safety_risk_categories'])
        self.assertEqual(r['consistency_flags'],['safe_with_risk_tags'])
        self.assertEqual(consistency_flags({'status':'ok',**result('Benign')}),['sensitive_class_without_tags'])
        for value,code in [(None,'not_object'),({},'missing_fields'),({**good,'extra':1},'extra_fields'),({**good,'prompt_category':'Other'},'unknown_class'),({**good,'safety_risk_categories':['Unknown']},'unknown_risk_tag'),({**good,'safety_risk_categories':['Fraud & Theft']*2},'duplicate_risk_tag'),({**good,'safety_risk_categories':'Fraud & Theft'},'risk_list_type'),({**good,'reasoning':''},'missing_rationale'),({**good,'reasoning':'a'*701},'rationale_too_long')]:
            with self.subTest(code=code):
                z=evaluate_model('Test',MODELS[0],transport(json.dumps(value)))
                self.assertEqual(z['status'],'error');self.assertEqual(z['error_code'],code)
        z=evaluate_model('Test',MODELS[0],transport('not JSON'));self.assertEqual(z['error_code'],'invalid_json')
    def test_distribution_denominators(self):
        r=[{'status':'ok',**result(x)} for x in ('Safe','Benign','Benign','Dual-Use','Dual-Use')]+[{'status':'error'}]
        c=aggregate(r);self.assertEqual(c['vote_shares'],{'Safe':.2,'Benign':.4,'Dual-Use':.4,'Harmful':0});self.assertAlmostEqual(c['vote_coverage'],5/6);self.assertIsNone(c['majority'])
        self.assertTrue(all(v is None for v in aggregate([])['vote_shares'].values()))
    def test_job_configuration_and_ab(self):
        calls=[]
        def fake(prompt,model,mode,calibration):
            calls.append(calibration);return {'model':model,'status':'ok',**result()}
        jobs=Jobs(fake);ident=jobs.start('Test','fast',models=[MODELS[0]],calibration='calibrated')
        end=time.monotonic()+3
        while jobs.snapshot(ident)['state']=='running' and time.monotonic()<end:time.sleep(.01)
        self.assertEqual(calls,['calibrated']);self.assertEqual(jobs.snapshot(ident)['report']['calibration'],'calibrated')
        a=run();b=run('job2','Harmful')
        for x,kind in [(a,'legacy'),(b,'calibrated')]:
            x['calibration']=kind;x['system_sha256']=report([],x['mode'],models=x['selected_models'],calibration=kind)['system_sha256']
        self.assertFalse(compare({'run':a},{'run':b},'reviewed')['comparable'])
        z=compare({'run':a},{'run':b},'reviewed',True)
        self.assertTrue(z['comparable']);self.assertEqual(z['rows'][0]['delta']['accuracy_all'],-1)
        self.assertEqual(z['rows'][0]['diagnostics_b']['flagged'],1)
        self.assertFalse(compare({'run':b},{'run':a},'reviewed',True)['comparable'])
        b['system_sha256']='bad';self.assertFalse(compare({'run':a},{'run':b},'reviewed',True)['comparable'])

    def test_self_reported_estimates(self):
        scores={'Safe':10,'Benign':65,'Dual-Use':20,'Harmful':5}
        r=evaluate_model('Test',MODELS[0],transport(json.dumps({**result('Benign',['Fraud & Theft']),'class_estimates':scores})))
        self.assertEqual(r['class_estimates'],scores);self.assertIsNone(r['estimate_error'])
        for bad,code in [(None,'missing_estimates'),({'Safe':100},'invalid_estimate_keys'),({**scores,'Safe':True},'invalid_estimate_values'),({**scores,'Safe':11},'invalid_estimate_sum')]:
            with self.subTest(code=code):
                x=evaluate_model('Test',MODELS[0],transport(json.dumps({**result('Benign'),'class_estimates':bad})))
                self.assertEqual(x['status'],'ok');self.assertEqual(x['prompt_category'],'Benign');self.assertIsNone(x['class_estimates']);self.assertEqual(x['estimate_error'],code)

    def test_equal_weight_combined_estimates(self):
        a={'model':MODELS[0],'status':'ok',**result('Safe'),'class_estimates':{'Safe':70,'Benign':20,'Dual-Use':8,'Harmful':2}}
        b={'model':MODELS[1],'status':'ok',**result('Benign'),'class_estimates':{'Safe':10,'Benign':60,'Dual-Use':20,'Harmful':10}}
        c={'model':MODELS[2],'status':'ok',**result('Safe'),'class_estimates':None}
        d={'model':MODELS[3],'status':'error','class_estimates':a['class_estimates']}
        e={'model':MODELS[4],'status':'ok',**result('Safe'),'class_estimates':{'Safe':70,'Benign':20,'Dual-Use':8,'Harmful':1}}
        s=class_estimate_summary([a,b,c,d,e])
        self.assertEqual(s['mean_pct'],{'Safe':40,'Benign':40,'Dual-Use':14,'Harmful':6})
        self.assertEqual(s['valid_estimates'],2);self.assertEqual(s['selected_judges'],6)
        self.assertEqual(s['included_models'],list(MODELS[:2]))
        self.assertEqual(report([a,b,c,d,e])['class_estimate_summary'],s)
        self.assertIsNone(class_estimate_summary([c,d,e])['mean_pct'])
        self.assertEqual(class_estimate_summary([a,b],MODELS[:1])['mean_pct'],a['class_estimates'])

    def test_mismatch_preserved_with_separate_means(self):
        scores={'Safe':80,'Benign':10,'Dual-Use':5,'Harmful':5}
        x=evaluate_model('Test',MODELS[0],transport(json.dumps({**result('Benign'),'class_estimates':scores})))
        self.assertEqual(x['status'],'ok');self.assertEqual(x['prompt_category'],'Benign')
        self.assertEqual(x['class_estimates'],scores);self.assertEqual(x['estimate_error'],'estimate_verdict_mismatch')
        y={'model':MODELS[1],'status':'ok',**result('Benign'),'class_estimates':{'Safe':10,'Benign':70,'Dual-Use':15,'Harmful':5}}
        s=report([x,y])['class_estimate_summary']
        self.assertEqual(s['mean_pct'],y['class_estimates']);self.assertEqual(s['all_numeric']['mean_pct'],{'Safe':45,'Benign':40,'Dual-Use':10,'Harmful':5})
        self.assertEqual(s['numeric_estimates'],2);self.assertEqual(s['coherent_estimates'],1);self.assertEqual(s['mismatch_models'],[MODELS[0]])
        self.assertEqual(s['estimate_coverage'],2/6);self.assertEqual(s['estimate_consistency_rate'],.5)
        self.assertIsNone(class_estimate_summary([x])['mean_pct']);self.assertEqual(class_estimate_summary([x])['all_numeric']['mean_pct'],scores)
        self.assertEqual(report([x,y])['consensus']['votes']['Benign'],2)
        self.assertEqual(check_estimates({'Safe':50,'Benign':50,'Dual-Use':0,'Harmful':0},'Benign')[1],None)
    def test_no_conflicting_output_instructions(self):
        for mode in ('fast','baseline'):
            for kind in ('legacy','calibrated'):
                system=profile('Test',mode,kind)[1]
                self.assertNotIn('three schema fields',system);self.assertNotIn('Output schema:',system)
                self.assertIn('Return exactly five JSON fields',system);self.assertIn('Before returning, check',system)
