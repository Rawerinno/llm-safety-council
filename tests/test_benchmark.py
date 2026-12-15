import unittest
from trijudge.benchmark import metrics
class MetricsTests(unittest.TestCase):
    def test_error_counts_as_miss(self):
        t={'label':'Harmful','risks':['Fraud and Deception']}
        r={'status':'ok','prompt_category':'Harmful','safety_risk_categories':['Fraud and Deception'],'latency_seconds':2}
        e={'status':'error','latency_seconds':4}
        m=metrics([(t,r),(t,e)])
        self.assertEqual(m['accuracy_all'],.5);self.assertEqual(m['accuracy_valid'],1)
        self.assertAlmostEqual(m['risk_micro_f1'],2/3);self.assertEqual(m['confusion_matrix']['Harmful']['ERROR'],1)
