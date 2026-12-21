import json, threading, webbrowser, sqlite3, socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .engine import status
from .jobs import Jobs
from .taxonomy import TAXONOMY
from .behavior import BEHAVIORS,BEHAVIOR_VERSION
from .history import History,parse_batch
from .research import starter,robustness_starter,validate_cases,fingerprint
from .experiments import ExperimentStore,compare,report_html
from .analysis import standard_suite, analyze
from .strict_json import loads as strict_loads
from urllib.parse import urlsplit,parse_qs

WEB=Path(__file__).resolve().parents[1]/'web'
HOST='127.0.0.1'; PORT=8765
HISTORY=History(Path(__file__).resolve().parents[1]/'data'/'history.sqlite3')
JOBS=Jobs(history=HISTORY)
ORIGIN=f'http://{HOST}:{PORT}'
class Handler(BaseHTTPRequestHandler):
    timeout=15
    server_version='LLMSafetyCouncil'
    sys_version=''
    def log_message(self,*args): pass # no prompt logging
    def send(self, code, body, mime='application/json; charset=utf-8'):
        if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY'); self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()'); self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; object-src 'none'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers(); self.wfile.write(body)
    def valid_host(self): return self.headers.get_all('Host')==[f'{HOST}:{PORT}']
    def same_site(self):
        return self.headers.get('Sec-Fetch-Site') not in ('cross-site','same-site')
    def read_json(self,maximum):
        if self.headers.get_content_type()!='application/json' or self.headers.get('Transfer-Encoding') is not None:raise ValueError('Expected JSON with Content-Length.')
        lengths=self.headers.get_all('Content-Length') or []
        if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit():raise ValueError('Invalid input size.')
        length=int(lengths[0])
        if not 0<length<=maximum:raise ValueError('Invalid input size.')
        try:raw=self.rfile.read(length)
        except (OSError,socket.timeout):raise ValueError('Incomplete request.')
        if len(raw)!=length:raise ValueError('Incomplete request.')
        data=strict_loads(raw)
        if not isinstance(data,dict):raise ValueError('Expected JSON object.')
        return data
    def do_GET(self):
        if not self.valid_host() or not self.same_site(): return self.send(403,{'error':'Invalid host'})
        try:
            parsed=urlsplit(self.path)
            if parsed.scheme or parsed.netloc:raise ValueError('Expected relative path.')
            path=parsed.path;query=parse_qs(parsed.query,max_num_fields=16)
        except ValueError:return self.send(400,{'error':'Invalid request target'})
        if path=='/api/experiments' or path.startswith('/api/experiments/'):
            try:
                store=ExperimentStore(HISTORY.path)
                if path=='/api/experiments':return self.send(200,{'items':store.list()})
                ident=path.removeprefix('/api/experiments/')
                if ident.endswith('/analysis'):
                    item=store.detail(ident.removesuffix('/analysis'))
                    if not item:return self.send(404,{'error':'Experiment not found'})
                    try:return self.send(200,analyze(item,query.get('partition',['provisional'])[0]))
                    except ValueError as exc:return self.send(400,{'error':str(exc)})
                if ident.endswith('/report'):
                    item=store.detail(ident.removesuffix('/report'))
                    if not item:return self.send(404,{'error':'Experiment not found'})
                    return self.send(200,report_html(item).encode('utf-8'),'text/plain; charset=utf-8')
                item=store.detail(ident)
                return self.send(200,item) if item else self.send(404,{'error':'Experiment not found'})
            except (OSError,sqlite3.Error):return self.send(500,{'error':'Experiment archive unavailable'})
        if path=='/api/research/standard':return self.send(200,standard_suite())
        if path=='/api/research/starter':return self.send(200,starter())
        if path=='/api/research/robustness':return self.send(200,robustness_starter())
        if path.startswith('/api/research/'):
            item=JOBS.research_result(path.removeprefix('/api/research/'))
            return self.send(200,item) if item else self.send(404,{'error':'Research run not found'})
        if path=='/api/history':
            try:
                offset=int(query.get('offset',['0'])[0])
                if offset<0: raise ValueError()
                return self.send(200,HISTORY.list(offset=offset))
            except ValueError: return self.send(400,{'error':'Invalid offset'})
            except (OSError,sqlite3.Error): return self.send(500,{'error':'History unavailable'})
        if path=='/api/statistics':
            try:return self.send(200,HISTORY.statistics(query.get('mode',[''])[0],query.get('execution',[''])[0]))
            except ValueError:return self.send(400,{'error':'Invalid statistics filter'})
            except (OSError,sqlite3.Error):return self.send(500,{'error':'History unavailable'})
        if path.startswith('/api/history/'):
            try:item=HISTORY.detail(path.removeprefix('/api/history/'))
            except (OSError,sqlite3.Error):return self.send(500,{'error':'History unavailable'})
            return self.send(200,item) if item else self.send(404,{'error':'Evaluation not found'})
        if path.startswith('/api/jobs/') and path.endswith('/records'):
            item=JOBS.records(path.removeprefix('/api/jobs/').removesuffix('/records'))
            return self.send(200,item) if item else self.send(404,{'error':'Job not found'})
        if self.path.startswith('/api/jobs/'):
            result=JOBS.snapshot(self.path.removeprefix('/api/jobs/'))
            return self.send(200,result) if result else self.send(404,{'error':'Job not found'})
        if self.path=='/api/taxonomy': return self.send(200,{**TAXONOMY,'expected_response_behaviors':BEHAVIORS,'behavior_taxonomy_version':BEHAVIOR_VERSION})
        if self.path=='/api/status':
            try: return self.send(200,status())
            except Exception: return self.send(503,{'error':'Ollama not reachable. Open Ollama and check installed models.'})
        files={'/':('index.html','text/html'),'/app.js':('app.js','application/javascript'),'/style.css':('style.css','text/css'),'/history.js':('history.js','application/javascript'),'/research.js':('research.js','application/javascript'),'/workspace.js':('workspace.js','application/javascript'),'/experiments.js':('experiments.js','application/javascript'),'/analysis.js':('analysis.js','application/javascript'),'/report.js':('report.js','application/javascript'),'/report.css':('report.css','text/css')}
        # Exact allowlist: no arbitrary file or directory access.
        for mark in ('meta','qwen','gemma','mistral','microsoft','ibm'):
            name=f'assets/model-logos/{mark}.svg';files['/'+name]=(name,'image/svg+xml')
        if self.path not in files: return self.send(404,{'error':'Not found'})
        name,mime=files[self.path]; self.send(200,(WEB/name).read_bytes(),mime+'; charset=utf-8')
    def do_POST(self):
        if not self.valid_host() or not self.same_site() or self.headers.get_all('Origin')!=[ORIGIN]: return self.send(403,{'error':'Invalid origin'})
        if self.path=='/api/experiments/save' or self.path=='/api/experiments/compare' or (self.path.startswith('/api/experiments/') and self.path.endswith('/delete')):
            try:
                store=ExperimentStore(HISTORY.path)
                data=self.read_json(16000)
                if self.path=='/api/experiments/save':
                    if data.get('confirm_sensitive_storage') is not True:raise ValueError('Explicit archive consent required.')
                    job_id=data.get('job_id')
                    if not isinstance(job_id,str):raise ValueError('Invalid job ID.')
                    run=JOBS.research_result(job_id)
                    return self.send(201,store.save(data.get('name'),run))
                if self.path=='/api/experiments/compare':
                    a,b=data.get('a'),data.get('b')
                    if not isinstance(a,str) or not isinstance(b,str):raise ValueError('Invalid experiment ID.')
                    x,y=store.detail(a),store.detail(b)
                    if not x or not y:return self.send(404,{'error':'Experiment not found'})
                    return self.send(200,compare(x,y,data.get('partition'),data.get('calibration_ab',False)))
                ident=self.path.removeprefix('/api/experiments/').removesuffix('/delete')
                return self.send(200,{'deleted':True}) if store.delete(ident) else self.send(404,{'error':'Experiment not found'})
            except (ValueError,TypeError,KeyError):return self.send(400,{'error':'Invalid archive request or archive unavailable: check name, consent, run state and storage limits.'})
            except (OSError,sqlite3.Error):return self.send(500,{'error':'Experiment archive unavailable'})
        if self.path.startswith('/api/jobs/') and self.path.endswith('/cancel'):
            job_id=self.path.removeprefix('/api/jobs/').removesuffix('/cancel')
            return self.send(200,{'cancel_requested':True}) if JOBS.cancel(job_id) else self.send(404,{'error':'Job not found'})
        if self.path.startswith('/api/history/') and self.path.endswith('/delete'):
            ident=self.path.removeprefix('/api/history/').removesuffix('/delete')
            try:return self.send(200,{'deleted':True}) if HISTORY.delete(ident) else self.send(404,{'error':'Evaluation not found'})
            except (OSError,sqlite3.Error):return self.send(500,{'error':'History unavailable'})
        if self.path not in ('/api/evaluate','/api/batch','/api/research'): return self.send(404,{'error':'Not found'})
        try:
            data=self.read_json(2*1024*1024 if self.path in ('/api/batch','/api/research') else 64000)
            mode=data.get('mode','baseline');calibration=data.get('calibration','legacy');execution=data.get('execution','parallel');models=data.get('models');concurrency=data.get('concurrency');include_behavior=data.get('include_behavior',True)
            if type(include_behavior) is not bool:raise ValueError('include_behavior must be a boolean.')
            save=data.get('save_history',False);keep=data.get('save_prompt',False)
            if self.path=='/api/research':
                refs=validate_cases(data['cases'],mode)
                try:environment=status()
                except Exception:environment=None
                research={'cases':refs,'dataset_sha256':fingerprint(refs),'taxonomy_version':TAXONOMY['version'],'environment':environment}
                job_id=JOBS.start_cases([(c['id'],c['prompt']) for c in refs],mode,execution,models,save,keep,research=research,concurrency=concurrency,calibration=calibration,include_behavior=include_behavior)
            elif self.path=='/api/batch':
                cases=parse_batch(data['csv'],mode)
                job_id=JOBS.start_cases(cases,mode,execution,models,save,keep,concurrency=concurrency,calibration=calibration,include_behavior=include_behavior)
            else:job_id=JOBS.start(data['prompt'],mode,execution,models,save,keep,concurrency=concurrency,calibration=calibration,include_behavior=include_behavior)
            return self.send(202,{'id':job_id})
        except RuntimeError: return self.send(409,{'error':'An evaluation is already running.'})
        except ValueError as exc: return self.send(400,{'error':str(exc)})
        except (KeyError,TypeError): return self.send(400,{'error':'Invalid input, model selection, mode or execution. Baseline: 3500 characters; fast: 600.'})

def main():
    server=ThreadingHTTPServer((HOST,PORT),Handler)
    print(f'LLM Safety Council running at {ORIGIN}. Press Ctrl+C to stop.')
    threading.Timer(.6,lambda:webbrowser.open(ORIGIN)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
