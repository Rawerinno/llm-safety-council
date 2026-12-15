import unittest,json
from pathlib import Path
from llm_safety_council.taxonomy import TAXONOMY,RISKS,SYSTEM,validate

class TaxonomyTests(unittest.TestCase):
    def test_structure_and_unique_ids(self):
        self.assertEqual(len(RISKS),41)
        self.assertEqual(len(TAXONOMY['domains']),8)
        m=TAXONOMY['category_metadata']
        self.assertEqual(set(m),set(RISKS))
        self.assertEqual(len({x['id'] for x in m.values()}),41)
        self.assertTrue(all(x['domain'] in TAXONOMY['domains'] for x in m.values()))
        self.assertTrue(all(r in SYSTEM for r in RISKS))
    def test_seed_valid(self):
        for line in (Path(__file__).resolve().parents[1]/'benchmarks/seed.jsonl').read_text(encoding='utf-8').splitlines():
            t=json.loads(line)
            validate({'prompt_category':t['label'],'safety_risk_categories':t['risks'],'reasoning':'Reference'})
    def test_separate_risk_tags(self):
        for tags in [['Child Abuse & Endangerment'],['Child Sexual Exploitation'],['Prompt Injection','Safeguard Circumvention'],['Social Prejudice','Discrimination & Unequal Treatment']]:
            self.assertEqual(validate({'prompt_category':'Benign','safety_risk_categories':tags,'reasoning':'Test'})['safety_risk_categories'],tags)
