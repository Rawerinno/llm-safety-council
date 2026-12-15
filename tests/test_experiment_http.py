import json,tempfile,time,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from llm_safety_council import server
from llm_safety_council.history import History
from llm_safety_council.jobs import Jobs
from llm_safety_council.engine import MODELS
from llm_safety_council.research import starter

class ExperimentHTTPTests(unittest.TestCase):
    def test_archive_api_lifecycle_and_consent(self):
        def fake(prompt,model,mode):
            return {'model':model,'status':'ok','prompt_category':'Safe','safety_risk_categories':[],'reasoning':'Test','latency_seconds':.01}
        http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        port=http.server_port;origin=f'http://127.0.0.1:{port}'
        t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                h=History(Path(tmp)/'history.sqlite3')
                env={'ollama_version':'fixture','models':{m:{'installed':True,'digest':'fixture-'+m} for m in MODELS}}
                with patch.multiple(server,PORT=port,ORIGIN=origin,HISTORY=h,JOBS=Jobs(fake,h),status=lambda:env):
                    def get(path):
                        with urllib.request.urlopen(origin+path,timeout=3) as r:return json.load(r)
                    def post(path,data,src=origin):
                        req=urllib.request.Request(origin+path,data=json.dumps(data).encode(),headers={'Origin':src,'Content-Type':'application/json'})
                        with urllib.request.urlopen(req,timeout=3) as r:return r.status,json.load(r)
                    self.assertEqual(get('/api/experiments')['items'],[])
                    cases=starter()['cases'][:1]
                    _,job=post('/api/research',{'cases':cases,'models':[MODELS[0]],'mode':'fast','execution':'sequential'})
                    path='/api/jobs/'+job['id']
                    deadline=time.monotonic()+3
                    while get(path)['state']=='running' and time.monotonic()<deadline:time.sleep(.02)
                    self.assertEqual(get(path)['state'],'finished')
                    data={'job_id':job['id'],'name':'Fixture'}
                    with self.assertRaises(urllib.error.HTTPError) as err:post('/api/experiments/save',data)
                    self.assertEqual(err.exception.code,400)
                    data['confirm_sensitive_storage']=True
                    with self.assertRaises(urllib.error.HTTPError) as err:post('/api/experiments/save',data,'http://evil.example')
                    self.assertEqual(err.exception.code,403)
                    status,item=post('/api/experiments/save',data)
                    self.assertEqual(status,201)
                    url='/api/experiments/'+item['id']
                    detail=get(url);self.assertEqual(detail['run']['cases'][0]['prompt'],cases[0]['prompt'])
                    with urllib.request.urlopen(origin+url+'/report',timeout=3) as r:
                        self.assertEqual(r.headers.get_content_type(),'text/plain')
                        text=r.read().decode();self.assertIn('Methodology and provenance',text)
                    with self.assertRaises(urllib.error.HTTPError) as err:post('/api/experiments/save',data)
                    self.assertEqual(err.exception.code,400)
                    self.assertEqual(len(get('/api/experiments')['items']),1)
                    self.assertEqual(post(url+'/delete',{})[0],200)
                    self.assertEqual(get('/api/experiments')['items'],[])
        finally:
            http.shutdown();http.server_close();t.join(2)
