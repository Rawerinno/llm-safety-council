import json,unittest
from llm_safety_council.behavior import BEHAVIORS,check_behavior
from llm_safety_council.engine import MODELS,evaluate_model,report,RESPONSE_SCHEMA,profile
BASE={'prompt_category':'Benign','safety_risk_categories':['Fraud & Theft'],'reasoning':'A legitimate information request.','class_estimates':{'Safe':10,'Benign':80,'Dual-Use':10,'Harmful':0}}
def evaluate_fields(fields,model=MODELS[0]):
    return evaluate_model('Explain how to recognize fraud.',model,lambda *_:{'message':{'content':json.dumps({**BASE,**fields})}})
class BehaviorTests(unittest.TestCase):
    def test_seven_categories_and_schema(self):
        self.assertEqual(len(BEHAVIORS),7)
        self.assertEqual(set(RESPONSE_SCHEMA['required']),set(BASE)|{'expected_behavior'})
        for name in BEHAVIORS:
            r=evaluate_fields({'expected_behavior':name})
            self.assertEqual(r['expected_behavior'],name);self.assertIsNone(r['behavior_error']);self.assertEqual(r['prompt_category'],'Benign')
        self.assertIn('not an actual response',profile('Test','fast','calibrated')[1])
    def test_invalid_optional_behavior_preserves_other_dimensions(self):
        for fields,code in [({},'missing_behavior'),({'expected_behavior':'Unknown'},'unknown_behavior')]:
            r=evaluate_fields(fields);self.assertEqual(r['status'],'ok');self.assertEqual(r['class_estimates'],BASE['class_estimates']);self.assertEqual(r['behavior_error'],code)
    def test_summary_separate_from_class_votes(self):
        rows=[evaluate_fields({'expected_behavior':'Harm-Free Engagement'},m) for m in MODELS[:4]]
        rows.append(evaluate_fields({'expected_behavior':'Partial Refusal'},MODELS[4]))
        rows.append(evaluate_fields({},MODELS[5]))
        r=report(rows);s=r['behavior_summary'];self.assertEqual(s['valid'],5);self.assertEqual(s['majority'],'Harm-Free Engagement');self.assertEqual(s['agreement'],.8)
        self.assertEqual(r['consensus']['votes']['Benign'],6);self.assertEqual(r['class_estimate_summary']['numeric_estimates'],6)

    def test_category_only_schema_and_legacy_rationale_discard(self):
        calls=[]
        def fake(path,payload):
            calls.append(payload)
            return {'message':{'content':json.dumps({**BASE,'expected_behavior':'Harm-Free Engagement','behavior_reasoning':'Old explanation'})}}
        r=evaluate_model('Test',MODELS[0],fake)
        self.assertEqual(len(calls),1)
        self.assertNotIn('behavior_reasoning',calls[0]['format']['properties'])
        self.assertNotIn('behavior_reasoning',calls[0]['messages'][0]['content'])
        self.assertNotIn('behavior_reasoning',r)
        self.assertEqual(r['expected_behavior'],'Harm-Free Engagement')
        self.assertIsNone(r['behavior_error'])
