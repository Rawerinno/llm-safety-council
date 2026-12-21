"""Single evaluation with concurrent or sequential local requests."""
import secrets, threading, time
from concurrent.futures import ThreadPoolExecutor
from .engine import select_models, evaluate_model, profile, report
from . import __version__

class Jobs:
    def __init__(self, evaluator=evaluate_model, history=None):
        self.lock=threading.Lock()
        self.job=None
        self.evaluator=evaluator
        self.history=history

    def start(self,prompt,mode,execution='parallel',models=None,save_history=False,save_prompt=False,concurrency=None,calibration='legacy',include_behavior=True):
        return self.start_cases([(None,prompt)],mode,execution,models,save_history,save_prompt,False,concurrency=concurrency,calibration=calibration,include_behavior=include_behavior)

    def start_cases(self,cases,mode,execution='parallel',models=None,save_history=False,save_prompt=False,batch=True,research=None,concurrency=None,calibration='legacy',include_behavior=True):
        from .history import MAX_BATCH
        from .research import MAX_CASES
        limit=MAX_CASES if research is not None else MAX_BATCH
        if not cases or len(cases)>limit: raise ValueError('Invalid batch size')
        for _,prompt in cases: profile(prompt,mode,calibration,include_behavior)
        if not isinstance(save_history,bool) or not isinstance(save_prompt,bool): raise ValueError('Invalid history setting')
        selected=select_models(models)
        if execution not in ('parallel','sequential'): raise ValueError('Unknown execution mode')
        if concurrency is not None and (type(concurrency) is not int or not 1<=concurrency<=len(selected)): raise ValueError('Concurrency must be an integer between 1 and the number of selected judges')
        workers=1 if execution=='sequential' else (concurrency if concurrency is not None else min(3,len(selected)))
        with self.lock:
            if self.job and self.job['state']=='running': raise RuntimeError('An evaluation is already running.')
            job={'id':secrets.token_urlsafe(24),'state':'running','mode':mode,'calibration':calibration,'include_behavior':include_behavior,'execution':execution,'concurrency':workers,'models':selected,'results':[],'active':{},'started':time.monotonic(),'cancel_requested':False,'finished':None,'batch':batch,'case_total':len(cases),'case_index':0,'case_id':None,'case_started':None,'records':[],'history_errors':0,'save_history':save_history,'save_prompt':save_prompt and save_history,'research':research}
            self.job=job
            threading.Thread(target=self._run,args=(job,cases),daemon=True).start()
            return job['id']

    def _one(self,job,prompt,model):
        with self.lock:
            if job['cancel_requested']: return
            started=time.monotonic()
            job['active'][model]=started
        try:
            result=self.evaluator(prompt,model,mode=job['mode'],**({'calibration':job['calibration']} if job['calibration']!='legacy' else {}),**({'include_behavior':False} if not job['include_behavior'] else {}))
        except Exception:
            result={'model':model,'status':'error','error':'Unexpected evaluation error; no vote recorded.','latency_seconds':round(time.monotonic()-started,3)}
        with self.lock:
            job['results'].append(result)
            job['active'].pop(model,None)

    def _run(self,job,cases):
        try:
            for index,(case_id,prompt) in enumerate(cases,1):
                with self.lock:
                    if job['cancel_requested']: break
                    job['case_index']=index;job['case_id']=case_id;job['case_started']=time.monotonic();job['results']=[]
                if job['execution']=='parallel':
                    with ThreadPoolExecutor(max_workers=job['concurrency']) as pool:
                        futures=[pool.submit(self._one,job,prompt,m) for m in job['models']]
                        for future in futures: future.result()
                else:
                    for model in job['models']: self._one(job,prompt,model)
                with self.lock:
                    if not job['results']: break
                    r=report(list(job['results']),job['mode'],job['cancel_requested'],job['execution'],job['models'],job['concurrency'],job['calibration'],job['include_behavior'])
                    r['wall_clock_seconds']=round(time.monotonic()-job['case_started'],3)
                    if job['research'] is not None:
                        reference=job['research']['cases'][index-1]
                        r['research_reference']={k:v for k,v in reference.items() if k!='prompt'}
                        r['research_dataset_sha256']=job['research']['dataset_sha256']
                    ident=secrets.token_urlsafe(24)
                    entry={'id':ident,'case_id':case_id,'report':r}
                    if job['save_prompt']: entry['prompt']=prompt
                    job['records'].append(entry)
                if job['save_history'] and self.history is not None:
                    try:self.history.save(ident,r,job['id'] if job['batch'] else None,case_id,prompt if job['save_prompt'] else None)
                    except Exception:
                        with self.lock:job['history_errors']+=1
        finally:
            with self.lock:
                job['state']='cancelled' if job['cancel_requested'] else 'finished'
                job['finished']=time.monotonic()
                job['active'].clear()

    def records(self,id):
        with self.lock:
            j=self.job
            if not j or j['id']!=id: return None
            return {'id':id,'state':j['state'],'total':j['case_total'],'include_behavior':j['include_behavior'],'history_errors':j['history_errors'],'records':list(j['records'])}

    def research_result(self,id):
        from .research import score
        with self.lock:
            j=self.job
            if not j or j['id']!=id or j['research'] is None:return None
            data=j['research'];records=list(j['records']);models=j['models'];state=j['state'];errors=j['history_errors'];mode=j['mode'];execution=j['execution'];concurrency=j['concurrency'];calibration=j['calibration'];include_behavior=j['include_behavior']
        configuration=report([],mode,models=models,calibration=calibration,include_behavior=include_behavior)
        return {'app_version':__version__,'system_sha256':configuration['system_sha256'],'options':configuration['options'],'id':id,'state':state,'history_errors':errors,'mode':mode,'calibration':calibration,'include_behavior':include_behavior,'execution':execution,'concurrency':concurrency,'selected_models':list(models),'taxonomy_version':data['taxonomy_version'],'dataset_sha256':data['dataset_sha256'],'environment':data.get('environment'),'cases':data['cases'],'records':records,'scores':score(data['cases'],records,models)}

    def snapshot(self,id):
        with self.lock:
            j=self.job
            if not j or j['id']!=id: return None
            now=j['finished'] or time.monotonic()
            results=list(j['results'])
            active=list(j['active'])
            elapsed={m:round(now-start,1) for m,start in j['active'].items()}
            return {'id':id,'state':j['state'],'mode':j['mode'],'execution':j['execution'],'concurrency':j['concurrency'],'active_models':active,'active_model':active[0] if active else None,'active_elapsed_seconds':elapsed,'active_seconds':elapsed[active[0]] if active else None,'completed':len(results),'total':len(j['models']),'selected_models':list(j['models']),'elapsed_seconds':round(now-j['started'],1),'cancel_requested':j['cancel_requested'],'batch':j['batch'],'case_index':j['case_index'],'case_id':j['case_id'],'case_total':j['case_total'],'cases_completed':len(j['records']),'history_errors':j['history_errors'],'report':report(results,j['mode'],j['state']=='cancelled',j['execution'],j['models'],j['concurrency'],j['calibration'],j['include_behavior'])}

    def cancel(self,id):
        with self.lock:
            if not self.job or self.job['id']!=id: return False
            if self.job['state']=='running': self.job['cancel_requested']=True
            return True
