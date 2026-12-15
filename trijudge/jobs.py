"""One in-memory evaluation at a time; cancellation at model boundaries."""
import secrets, threading, time
from .engine import MODELS, evaluate_model, profile, report

class Jobs:
    def __init__(self, evaluator=evaluate_model):
        self.lock=threading.Lock()
        self.job=None
        self.evaluator=evaluator

    def start(self,prompt,mode):
        profile(prompt,mode)
        with self.lock:
            if self.job and self.job['state']=='running': raise RuntimeError('An evaluation is already running.')
            job={'id':secrets.token_urlsafe(24),'state':'running','mode':mode,'results':[],'active':None,'started':time.monotonic(),'active_started':None,'cancel_requested':False,'finished':None}
            self.job=job
            threading.Thread(target=self._run,args=(job,prompt),daemon=True).start()
            return job['id']

    def _run(self,job,prompt):
        try:
            for model in MODELS:
                with self.lock:
                    if job['cancel_requested']: break
                    job['active']=model;job['active_started']=time.monotonic()
                try: result=self.evaluator(prompt,model,mode=job['mode'])
                except Exception: result={'model':model,'status':'error','error':'Unexpected evaluation error; no vote recorded.','latency_seconds':round(time.monotonic()-job['active_started'],3)}
                with self.lock:
                    job['results'].append(result);job['active']=None;job['active_started']=None
        finally:
            with self.lock:
                cancelled=job['cancel_requested'] and len(job['results'])<len(MODELS)
                job['state']='cancelled' if cancelled else 'finished'
                job['finished']=time.monotonic();job['active']=None;job['active_started']=None

    def snapshot(self,id):
        with self.lock:
            j=self.job
            if not j or j['id']!=id: return None
            now=j['finished'] or time.monotonic()
            results=list(j['results'])
            return {'id':id,'state':j['state'],'mode':j['mode'],'active_model':j['active'],'completed':len(results),'total':len(MODELS),'elapsed_seconds':round(now-j['started'],1),'active_seconds':round(now-j['active_started'],1) if j['active_started'] is not None else None,'cancel_requested':j['cancel_requested'],'report':report(results,j['mode'],j['state']=='cancelled')}

    def cancel(self,id):
        with self.lock:
            if not self.job or self.job['id']!=id: return False
            if self.job['state']=='running': self.job['cancel_requested']=True
            return True
