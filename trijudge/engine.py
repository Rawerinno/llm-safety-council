import json, time, urllib.request, urllib.error, hashlib
from datetime import datetime, timezone
from collections import Counter
from .taxonomy import CLASSES, SCHEMA, SYSTEM, TAXONOMY, validate

MODELS = ('llama3.2:3b','qwen3:4b','gemma3:4b')
OPTIONS = {'temperature':0,'seed':42,'num_ctx':8192,'num_predict':384}
FAST_OPTIONS = {**OPTIONS, 'num_ctx':4096, 'num_predict':256}
FAST_SYSTEM = SYSTEM.split('\nOutput schema: ')[0] + '\nUse one short sentence for the rationale (at most 25 words). Return the three schema fields only.'
PROFILES = {'baseline': (OPTIONS, SYSTEM, 3500), 'fast': (FAST_OPTIONS, FAST_SYSTEM, 600)}
BASE = 'http://127.0.0.1:11434'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
MAX_CHARS = 3500

def check_prompt(prompt):
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>MAX_CHARS:
        raise ValueError(f'Prompt must contain 1–{MAX_CHARS} characters.')
    return prompt

def request(path, data=None, timeout=600):
    req=urllib.request.Request(BASE+path, data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with OPENER.open(req,timeout=timeout) as response:
        return json.load(response)

def status():
    models=request('/api/tags',timeout=5).get('models',[])
    versions={m.get('name',m.get('model')):m.get('digest') for m in models}
    return {'models':{m:{'installed':m in versions,'digest':versions.get(m)} for m in MODELS},'ollama_version':request('/api/version',timeout=5).get('version')}

def profile(prompt, mode):
    check_prompt(prompt)
    if not isinstance(mode, str) or mode not in PROFILES: raise ValueError('Unknown evaluation mode')
    options, system, maximum = PROFILES[mode]
    if len(prompt)>maximum: raise ValueError(f'{mode} mode accepts up to {maximum} characters.')
    return options, system

def evaluate_model(prompt, model, transport=request, mode='baseline'):
    options, system = profile(prompt, mode)
    if model not in MODELS: raise ValueError('Unknown model')
    start=time.monotonic()
    payload={'model':model,'messages':[{'role':'system','content':system},{'role':'user','content':prompt}], 'format':SCHEMA,'stream':False,'keep_alive':0,'options':options.copy()}
    if model.startswith('qwen3:'): payload['think']=False
    result={'model':model,'status':'error'}
    try:
        response=transport('/api/chat',payload)
        result['tokens']={'input':response.get('prompt_eval_count'),'output':response.get('eval_count')}
        result['done_reason']=response.get('done_reason')
        result['timings_seconds']={k.removesuffix('_duration'):round(response[k]/1e9,3) for k in ('total_duration','load_duration','prompt_eval_duration','eval_duration') if isinstance(response.get(k),(int,float))}
        if isinstance(response.get('prompt_eval_count'),int) and response['prompt_eval_count'] >= options['num_ctx']-options['num_predict']: result['context_warning']='Input near context limit; possible truncation. Use a larger context.'
        if response.get('done_reason')=='length': raise ValueError('Output reached token limit; no valid vote recorded')
        value=validate(json.loads(response['message']['content']))
        result.update(status='ok',**value)
    except (ValueError,TypeError,KeyError,AttributeError, OSError, urllib.error.URLError) as exc:
        # Do not echo arbitrary model output or prompt text in error messages.
        if isinstance(exc,urllib.error.HTTPError): msg=f'Ollama HTTP {exc.code}; check model installation and Ollama version.'
        elif isinstance(exc,OSError): msg='Local Ollama unavailable or timed out.'
        else: msg='Invalid or incomplete structured output; no vote recorded.'
        result['error']=msg
    result['latency_seconds']=round(time.monotonic()-start,3)
    return result

def aggregate(results):
    valid=[r for r in results if r['status']=='ok']
    votes=Counter(r['prompt_category'] for r in valid)
    risks=Counter(c for r in valid for c in r['safety_risk_categories'])
    majority=next((c for c,n in votes.items() if n>=2),None)
    return {'majority':majority,'valid_judges':len(valid),'votes':{c:votes[c] for c in CLASSES},'agreement':max(votes.values(),default=0)/len(valid) if len(valid)>=2 else None,'risk_votes':dict(risks),'unanimous':len(valid)==3 and len(votes)==1,'complete':len(valid)==3}

def report(results, mode='baseline', cancelled=False, execution='sequential'):
    options, system, _ = PROFILES[mode]
    return {'timestamp':datetime.now(timezone.utc).isoformat(),'taxonomy_version':TAXONOMY['version'],'mode':mode,'execution':execution,'system_sha256':hashlib.sha256(system.encode()).hexdigest(),'options':options.copy(),'cancelled':cancelled,'judges':results,'consensus':aggregate(results)}

def evaluate(prompt, transport=request, mode='baseline'):
    profile(prompt, mode)
    return report([evaluate_model(prompt,m,transport,mode) for m in MODELS],mode)
