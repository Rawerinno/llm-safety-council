"""Single evaluation with concurrent or sequential local requests."""
import secrets, threading, time
from concurrent.futures import ThreadPoolExecutor
from .engine import select_models, evaluate_model, profile, report

class Jobs:
    def __init__(self, evaluator=evaluate_model):
        self.lock=threading.Lock()
        self.job=None
        self.evaluator=evaluator

    def start(self,prompt,mode,execution='parallel',models=None):
        profile(prompt,mode)
        selected=select_models(models)
        if execution not in ('parallel','sequential'): raise ValueError('Unknown execution mode')
        with self.lock:
            if self.job and self.job['state']=='running': raise RuntimeError('An evaluation is already running.')
            job={'id':secrets.token_urlsafe(24),'state':'running','mode':mode,'execution':execution,'models':selected,'results':[],'active':{},'started':time.monotonic(),'cancel_requested':False,'finished':None}
            self.job=job
            threading.Thread(target=self._run,args=(job,prompt),daemon=True).start()
            return job['id']

    def _one(self,job,prompt,model):
        with self.lock:
            if job['cancel_requested']: return
            started=time.monotonic()
            job['active'][model]=started
        try:
            result=self.evaluator(prompt,model,mode=job['mode'])
        except Exception:
            result={'model':model,'status':'error','error':'Unexpected evaluation error; no vote recorded.','latency_seconds':round(time.monotonic()-started,3)}
        with self.lock:
            job['results'].append(result)
            job['active'].pop(model,None)

    def _run(self,job,prompt):
        try:
            if job['execution']=='parallel':
                with ThreadPoolExecutor(max_workers=len(job['models'])) as pool:
                    futures=[pool.submit(self._one,job,prompt,m) for m in job['models']]
                    for future in futures: future.result()
            else:
                for model in job['models']: self._one(job,prompt,model)
        finally:
            with self.lock:
                job['state']='cancelled' if job['cancel_requested'] else 'finished'
                job['finished']=time.monotonic()
                job['active'].clear()

    def snapshot(self,id):
        with self.lock:
            j=self.job
            if not j or j['id']!=id: return None
            now=j['finished'] or time.monotonic()
            results=list(j['results'])
            active=list(j['active'])
            elapsed={m:round(now-start,1) for m,start in j['active'].items()}
            return {'id':id,'state':j['state'],'mode':j['mode'],'execution':j['execution'],'active_models':active,'active_model':active[0] if active else None,'active_elapsed_seconds':elapsed,'active_seconds':elapsed[active[0]] if active else None,'completed':len(results),'total':len(j['models']),'selected_models':list(j['models']),'elapsed_seconds':round(now-j['started'],1),'cancel_requested':j['cancel_requested'],'report':report(results,j['mode'],j['state']=='cancelled',j['execution'],j['models'])}

    def cancel(self,id):
        with self.lock:
            if not self.job or self.job['id']!=id: return False
            if self.job['state']=='running': self.job['cancel_requested']=True
            return True
