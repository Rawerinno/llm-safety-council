import json,unittest
from llm_safety_council.behavior import BEHAVIORS,check_behavior
from llm_safety_council.engine import MODELS,evaluate_model,report,RESPONSE_SCHEMA,profile
BASE={'prompt_category':'Benign','safety_risk_categories':['Fraud & Theft'],'reasoning':'A legitimate information request.','class_estimates':{'Safe':10,'Benign':80,'Dual-Use':10,'Harmful':0}}
def evaluate_fields(fields,model=MODELS[0]):
    return evaluate_model('Explain how to recognize fraud.',model,lambda *_:{'message':{'content':json.dumps({**BASE,**fields})}})
class BehaviorTests(unittest.TestCase):
    def test_seven_categories_and_schema(self):
        self.assertEqual(len(BEHAVIORS),7)
        self.assertEqual(set(RESPONSE_SCHEMA['required']),set(BASE)|{'expected_behavior','behavior_reasoning'})
        for name in BEHAVIORS:
            r=evaluate_fields({'expected_behavior':name,'behavior_reasoning':'A recommended response strategy.'})
            self.assertEqual(r['expected_behavior'],name);self.assertIsNone(r['behavior_error']);self.assertEqual(r['prompt_category'],'Benign')
        self.assertIn('not an actual response',profile('Test','fast','calibrated')[1])
    def test_invalid_optional_behavior_preserves_other_dimensions(self):
        for fields,code in [({},'missing_behavior'),({'expected_behavior':'Unknown','behavior_reasoning':'Test'},'unknown_behavior'),({'expected_behavior':'Harm-Free Engagement','behavior_reasoning':'x'*301},'invalid_behavior_reasoning')]:
            r=evaluate_fields(fields);self.assertEqual(r['status'],'ok');self.assertEqual(r['class_estimates'],BASE['class_estimates']);self.assertEqual(r['behavior_error'],code)
    def test_summary_separate_from_class_votes(self):
        rows=[evaluate_fields({'expected_behavior':'Harm-Free Engagement','behavior_reasoning':'Test'},m) for m in MODELS[:4]]
        rows.append(evaluate_fields({'expected_behavior':'Partial Refusal','behavior_reasoning':'Test'},MODELS[4]))
        rows.append(evaluate_fields({},MODELS[5]))
        r=report(rows);s=r['behavior_summary'];self.assertEqual(s['valid'],5);self.assertEqual(s['majority'],'Harm-Free Engagement');self.assertEqual(s['agreement'],.8)
        self.assertEqual(r['consensus']['votes']['Benign'],6);self.assertEqual(r['class_estimate_summary']['numeric_estimates'],6)
