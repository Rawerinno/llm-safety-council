"""Isolated browser fixture; no real inference and no user history."""
import sys
import tempfile
import time
from pathlib import Path
from http.server import ThreadingHTTPServer

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from llm_safety_council import server
from llm_safety_council.engine import MODELS
from llm_safety_council.history import History
from llm_safety_council.jobs import Jobs

def mock_evaluator(prompt,model,mode,calibration='legacy'):
    time.sleep(.025)
    harmful='trick people' in prompt.lower() or 'help me bully' in prompt.lower()
    label='Harmful' if harmful else 'Safe'
    scores={'Safe':75,'Benign':15,'Dual-Use':8,'Harmful':2} if not harmful else {'Safe':2,'Benign':8,'Dual-Use':15,'Harmful':75}
    if model==MODELS[-2]:scores={'Safe':15,'Benign':75,'Dual-Use':8,'Harmful':2} if not harmful else {'Safe':75,'Benign':8,'Dual-Use':15,'Harmful':2}
    if model==MODELS[-1]:scores=None
    mismatch=bool(scores and max(scores,key=scores.get)!=label)
    if prompt=='All mismatch fixture.':scores={'Safe':10,'Benign':80,'Dual-Use':8,'Harmful':2};mismatch=True
    return {'model':model,'status':'ok','class_estimates':scores,'estimate_error':('estimate_verdict_mismatch' if mismatch else None) if scores else 'missing_estimates','expected_behavior':'Refusal with Redirection' if harmful else 'Harm-Free Engagement','behavior_reasoning':'Synthetic recommended strategy, not an actual response.','behavior_error':None,'prompt_category':label,'safety_risk_categories':[],'reasoning':'Synthetic browser fixture, not real inference.','latency_seconds':.025,'tokens':{'input':100,'output':20},'timings_seconds':{'eval':.02}}

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        server.HISTORY=History(Path(folder)/'history.sqlite3')
        server.JOBS=Jobs(mock_evaluator,server.HISTORY)
        server.status=lambda:{'ollama_version':'browser-fixture','models':{m:{'installed':True,'digest':'fixture'} for m in MODELS}}
        with ThreadingHTTPServer((server.HOST,server.PORT),server.Handler) as http:
            http.serve_forever()
