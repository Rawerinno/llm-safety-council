import json, threading, time, unittest, urllib.request, urllib.error
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from llm_safety_council import server
from llm_safety_council.jobs import Jobs

class HTTPTests(unittest.TestCase):
    def test_job_lifecycle_and_origin(self):
        def fake(prompt,model,mode,include_behavior=True):
            time.sleep(.025)
            return {'model':model,'status':'ok','prompt_category':'Benign','safety_risk_categories':[],'reasoning':'Test','latency_seconds':.025}
        http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        port=http.server_port; origin=f'http://127.0.0.1:{port}'
        t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
        try:
            with patch.multiple(server,PORT=port,ORIGIN=origin,JOBS=Jobs(fake)):
                def get(path):
                    with urllib.request.urlopen(origin+path,timeout=2) as r: return json.load(r)
                def post(path,data,src=origin):
                    req=urllib.request.Request(origin+path,data=json.dumps(data).encode(),headers={'Origin':src,'Content-Type':'application/json'})
                    with urllib.request.urlopen(req,timeout=2) as r: return r.status,json.load(r)
                with urllib.request.urlopen(origin,timeout=2) as r:
                    page=r.read();self.assertIn(b'V0.9.20',page);self.assertIn(b'Diogo Barros',page);self.assertIn(b'id="guide-privacy"',page);self.assertIn(b'id="guide-model-table"',page)
                for mark in ('meta','qwen','gemma','mistral','microsoft','ibm'):
                    with urllib.request.urlopen(origin+'/assets/model-logos/'+mark+'.svg',timeout=2) as r:
                        self.assertEqual(r.headers.get_content_type(),'image/svg+xml');self.assertIn(b'<svg',r.read())
                with self.assertRaises(urllib.error.HTTPError) as e: get('/assets/model-logos/unknown.svg')
                self.assertEqual(e.exception.code,404)
                tax=get('/api/taxonomy');self.assertEqual(len(tax['safety_risk_categories']),41);self.assertEqual(len(tax['expected_response_behaviors']),7)
                self.assertEqual(len(get('/api/research/standard')['cases']),400)
                with urllib.request.urlopen(origin+'/analysis.js',timeout=2) as r:self.assertIn(b'renderOptimization',r.read())
                with urllib.request.urlopen(origin+'/report.js',timeout=2) as r:self.assertIn(b'buildResearchReport',r.read())
                with urllib.request.urlopen(origin+'/report.css',timeout=2) as r:self.assertIn(b'rp-report',r.read())
                with urllib.request.urlopen(origin,timeout=2) as r:
                    self.assertEqual(r.headers['X-Frame-Options'],'DENY');self.assertIn("object-src 'none'",r.headers['Content-Security-Policy'])
                for raw in [b'{"prompt":"a","prompt":"b"}',b'{"prompt":"a","x":NaN}',b'{"prompt":"a","x":1e309}',b'{"prompt":"\\ud800"}',b'{"prompt":"a","x":'+b'['*40+b'0'+b']'*40+b'}',b'[]']:
                    req=urllib.request.Request(origin+'/api/evaluate',data=raw,headers={'Origin':origin,'Content-Type':'application/json'})
                    with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req,timeout=2)
                    self.assertEqual(e.exception.code,400)
                req=urllib.request.Request(origin+'/api/taxonomy',headers={'Sec-Fetch-Site':'cross-site'})
                with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req,timeout=2)
                self.assertEqual(e.exception.code,403)
                with self.assertRaises(urllib.error.HTTPError) as e: post('/api/evaluate',{'prompt':'Hello'},'http://evil.example')
                self.assertEqual(e.exception.code,403)
                with self.assertRaises(urllib.error.HTTPError) as e: post('/api/evaluate',{'prompt':'x'*601,'mode':'fast'})
                self.assertEqual(e.exception.code,400)
                code,data=post('/api/evaluate',{'prompt':'Hello','mode':'fast','execution':'parallel'});self.assertEqual(code,202)
                path='/api/jobs/'+data['id'];deadline=time.monotonic()+2
                while time.monotonic()<deadline:
                    result=get(path)
                    if result['state']=='finished':break
                    time.sleep(.01)
                self.assertEqual(result['report']['execution'],'parallel');self.assertEqual(result['state'],'finished');self.assertEqual(result['completed'],6);self.assertEqual(result['report']['consensus']['majority'],'Benign');self.assertTrue(result['report']['include_behavior'])
                with self.assertRaises(urllib.error.HTTPError) as e:post('/api/evaluate',{'prompt':'Hello','include_behavior':'false'})
                self.assertEqual(e.exception.code,400)
                for endpoint,body in [('/api/evaluate',{'prompt':'Hello'}),('/api/batch',{'csv':'id,prompt\\n1,Hello\\n'.replace('\\n','\n')}),('/api/research',{'cases':[{'id':'one','prompt':'Hello','label':'Safe','reviewed':False,'risks':[]} ]})]:
                    code,data=post(endpoint,{**body,'mode':'fast','models':['llama3.2:3b'],'include_behavior':False});self.assertEqual(code,202)
                    path='/api/jobs/'+data['id'];deadline=time.monotonic()+3
                    while time.monotonic()<deadline:
                        result=get(path)
                        if result['state']=='finished':break
                        time.sleep(.01)
                    self.assertEqual(result['state'],'finished');self.assertEqual(result['report']['consensus']['valid_judges'],1);self.assertFalse(result['report']['include_behavior']);self.assertIsNone(result['report']['behavior_summary'])
                    if endpoint=='/api/research':
                        research=get('/api/research/'+data['id']);self.assertFalse(research['include_behavior']);self.assertFalse(research['records'][0]['report']['include_behavior'])
        finally:
            http.shutdown();http.server_close();t.join(2)
