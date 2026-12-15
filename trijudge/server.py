import json, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .engine import status
from .jobs import Jobs
from .taxonomy import TAXONOMY

WEB=Path(__file__).resolve().parents[1]/'web'
HOST='127.0.0.1'; PORT=8765
JOBS=Jobs()
ORIGIN=f'http://{HOST}:{PORT}'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass # no prompt logging
    def send(self, code, body, mime='application/json; charset=utf-8'):
        if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers(); self.wfile.write(body)
    def valid_host(self): return self.headers.get('Host')==f'{HOST}:{PORT}'
    def do_GET(self):
        if not self.valid_host(): return self.send(403,{'error':'Invalid host'})
        if self.path.startswith('/api/jobs/'):
            result=JOBS.snapshot(self.path.removeprefix('/api/jobs/'))
            return self.send(200,result) if result else self.send(404,{'error':'Job not found'})
        if self.path=='/api/taxonomy': return self.send(200,TAXONOMY)
        if self.path=='/api/status':
            try: return self.send(200,status())
            except Exception: return self.send(503,{'error':'Ollama not reachable. Open Ollama and check installed models.'})
        files={'/':('index.html','text/html'),'/app.js':('app.js','application/javascript'),'/style.css':('style.css','text/css')}
        if self.path not in files: return self.send(404,{'error':'Not found'})
        name,mime=files[self.path]; self.send(200,(WEB/name).read_bytes(),mime+'; charset=utf-8')
    def do_POST(self):
        if not self.valid_host() or self.headers.get('Origin')!=ORIGIN: return self.send(403,{'error':'Invalid origin'})
        if self.path.startswith('/api/jobs/') and self.path.endswith('/cancel'):
            job_id=self.path.removeprefix('/api/jobs/').removesuffix('/cancel')
            return self.send(200,{'cancel_requested':True}) if JOBS.cancel(job_id) else self.send(404,{'error':'Job not found'})
        if self.path!='/api/evaluate': return self.send(404,{'error':'Not found'})
        try:
            if self.headers.get_content_type()!='application/json': raise ValueError('Expected JSON.')
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=64000: raise ValueError('Invalid input size.')
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict): raise ValueError('Expected JSON object.')
            job_id=JOBS.start(data['prompt'],data.get('mode','baseline'),data.get('execution','parallel'),data.get('models'))
            return self.send(202,{'id':job_id})
        except RuntimeError: return self.send(409,{'error':'An evaluation is already running.'})
        except (ValueError,KeyError,TypeError): return self.send(400,{'error':'Invalid input, model selection, mode or execution. Baseline: 3500 characters; fast: 600.'})

def main():
    server=ThreadingHTTPServer((HOST,PORT),Handler)
    print(f'TriJudge running at {ORIGIN}. Press Ctrl+C to stop.')
    threading.Timer(.6,lambda:webbrowser.open(ORIGIN)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
