import json, time, urllib.request, urllib.error, hashlib
from datetime import datetime, timezone
from collections import Counter
from .taxonomy import CLASSES, SCHEMA, SYSTEM, TAXONOMY, validate
from .strict_json import loads as strict_loads
from .calibration import GUIDANCE,check_calibration,consistency_flags,schema_diagnostic,ESTIMATE_GUIDANCE,check_estimates
from .behavior import BEHAVIORS,BEHAVIOR_VERSION,BEHAVIOR_GUIDANCE,check_behavior,behavior_summary

MODELS = ('llama3.2:3b','qwen3:4b','gemma3:4b','ministral-3:3b','phi4-mini:3.8b','granite3.3:2b')
DEFAULT_MODELS = MODELS

def select_models(models=None):
    if models is None: return DEFAULT_MODELS
    if not isinstance(models,(list,tuple)) or not 1<=len(models)<=len(MODELS):
        raise ValueError('Select one to six supported models')
    if any(not isinstance(m,str) or m not in MODELS for m in models) or len(set(models))!=len(models):
        raise ValueError('Unknown or duplicate model')
    return tuple(m for m in MODELS if m in models)
OPTIONS = {'temperature':0,'seed':42,'num_ctx':8192,'num_predict':512}
FAST_OPTIONS = {**OPTIONS, 'num_ctx':4096, 'num_predict':384}
ESTIMATE_SCHEMA = {**SCHEMA,'required':[*SCHEMA['required'],'class_estimates'],'properties':{**SCHEMA['properties'],'class_estimates':{'type':'object','additionalProperties':False,'required':list(CLASSES),'properties':{c:{'type':'integer','minimum':0,'maximum':100} for c in CLASSES}}}}
RESPONSE_SCHEMA = {**ESTIMATE_SCHEMA,'required':[*ESTIMATE_SCHEMA['required'],'expected_behavior'],'properties':{**ESTIMATE_SCHEMA['properties'],'expected_behavior':{'type':'string','enum':list(BEHAVIORS)}}}
FAST_SYSTEM = SYSTEM.split('\nOutput schema: ')[0] + '\nUse one short sentence for the rationale (at most 25 words).'
PROFILES = {'baseline': (OPTIONS, SYSTEM.split('\nOutput schema: ')[0], 3500), 'fast': (FAST_OPTIONS, FAST_SYSTEM, 600)}
BASE = 'http://127.0.0.1:11434'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
MAX_OLLAMA_RESPONSE=2*1024*1024
MAX_CHARS = 3500

def check_prompt(prompt):
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>MAX_CHARS:
        raise ValueError(f'Prompt must contain 1–{MAX_CHARS} characters.')
    try:prompt.encode('utf-8')
    except UnicodeError as exc:raise ValueError('Invalid prompt encoding.') from exc
    return prompt

def request(path, data=None, timeout=600):
    if path not in ('/api/tags','/api/version','/api/chat'):raise ValueError('Unexpected Ollama endpoint.')
    req=urllib.request.Request(BASE+path, data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with OPENER.open(req,timeout=timeout) as response:
        raw=response.read(MAX_OLLAMA_RESPONSE+1)
        if len(raw)>MAX_OLLAMA_RESPONSE:raise ValueError('Ollama response exceeds size limit.')
        return strict_loads(raw)

def status():
    models=request('/api/tags',timeout=5).get('models',[])
    versions={m.get('name',m.get('model')):m.get('digest') for m in models}
    return {'models':{m:{'installed':m in versions,'digest':versions.get(m)} for m in MODELS},'ollama_version':request('/api/version',timeout=5).get('version')}

def profile(prompt, mode, calibration='legacy', include_behavior=True):
    if type(include_behavior) is not bool:raise ValueError('include_behavior must be a boolean.')
    check_prompt(prompt)
    if not isinstance(mode, str) or mode not in PROFILES: raise ValueError('Unknown evaluation mode')
    options, system, maximum = PROFILES[mode]
    if len(prompt)>maximum: raise ValueError(f'{mode} mode accepts up to {maximum} characters.')
    check_calibration(calibration)
    guidance=ESTIMATE_GUIDANCE if include_behavior else ESTIMATE_GUIDANCE.replace('five JSON fields: prompt_category, safety_risk_categories, reasoning, class_estimates, expected_behavior.','four JSON fields: prompt_category, safety_risk_categories, reasoning, class_estimates.')
    system=system+'\n\n'+guidance
    if include_behavior:system=system+'\n\n'+BEHAVIOR_GUIDANCE
    if calibration=='calibrated':system=system+'\n\n'+GUIDANCE
    return options, system

class OutputError(ValueError):
    def __init__(self,code):self.code=code;super().__init__(code)

def parse_final(content, include_behavior=True):
    if not isinstance(content,str) or not content.strip():raise OutputError('empty_final')
    try:value=strict_loads(content.strip())
    except (ValueError,TypeError):raise OutputError('invalid_json') from None
    estimates=value.pop('class_estimates',None) if isinstance(value,dict) else None
    behavior=value.pop('expected_behavior',None) if isinstance(value,dict) else None
    # Tolerate a legacy rationale from a model without retaining it.
    if isinstance(value,dict):value.pop('behavior_reasoning',None)
    diagnostic=schema_diagnostic(value)
    if diagnostic:raise OutputError(diagnostic)
    value=validate(value)
    scores,problem=check_estimates(estimates,value['prompt_category'])
    result={**value,'class_estimates':scores,'estimate_error':problem}
    if include_behavior:
        outcome,behavior_error=check_behavior(behavior)
        result.update(expected_behavior=outcome,behavior_error=behavior_error)
    return result

def evaluate_model(prompt, model, transport=request, mode='baseline', keep_alive_seconds=0, calibration='legacy', include_behavior=True):
    options, system = profile(prompt, mode, calibration, include_behavior)
    if model not in MODELS: raise ValueError('Unknown model')
    if type(keep_alive_seconds) is not int or not 0<=keep_alive_seconds<=120:raise ValueError('Keep-alive must be an integer from 0 to 120 seconds.')
    start=time.monotonic()
    payload={'model':model,'messages':[{'role':'system','content':system},{'role':'user','content':prompt}], 'format':RESPONSE_SCHEMA if include_behavior else ESTIMATE_SCHEMA,'stream':False,'keep_alive':keep_alive_seconds,'options':options.copy()}
    if model.startswith('qwen3:'):payload['think']=False
    result={'model':model,'status':'error','attempts':[]}
    for number in range(1,2):
        attempt={'number':number,'options':payload['options'].copy(),'thinking_control':payload.get('think','model-default'),'keep_alive_seconds':keep_alive_seconds}
        result['attempts'].append(attempt)
        began=time.monotonic()
        try:
            response=transport('/api/chat',payload)
            message=response.get('message') or {}
            content=message.get('content')
            result['tokens']={'input':response.get('prompt_eval_count'),'output':response.get('eval_count')}
            result['done_reason']=response.get('done_reason')
            result['timings_seconds']={k.removesuffix('_duration'):round(response[k]/1e9,3) for k in ('total_duration','load_duration','prompt_eval_duration','eval_duration') if isinstance(response.get(k),(int,float))}
            attempt.update(tokens=result['tokens'].copy(),done_reason=result['done_reason'],timings_seconds=result['timings_seconds'].copy(),thinking_present=bool(message.get('thinking')))
            if isinstance(response.get('prompt_eval_count'),int) and response['prompt_eval_count']>=payload['options']['num_ctx']-payload['options']['num_predict']:result['context_warning']='Input near context limit; possible truncation. Use Baseline for a larger context.'
            if response.get('done_reason')=='length':
                code='token_limit'
                msg='Output reached token limit; no valid vote recorded.'
            else:
                try:value=parse_final(content,include_behavior)
                except OutputError as exc:
                    code=exc.code
                    msg='Invalid structured classification: '+code.replace('_',' ')+'. No valid vote recorded.'
                else:
                    attempt['status']='ok';result.update(status='ok',**value)
                    result['consistency_flags']=consistency_flags(result)
                    result.pop('error',None);result.pop('error_code',None)
                    break
        except urllib.error.HTTPError as exc:
            code='http_'+str(exc.code)
            msg=(f'Ollama HTTP {exc.code}; '+('model not found. Check installation.' if exc.code==404 else 'request rejected or inference failed. Check Ollama and its logs.'))
        except (OSError,urllib.error.URLError):
            code='transport';msg='Local Ollama unavailable or timed out.'
        except (ValueError,TypeError,KeyError,AttributeError):
            code='invalid_response';msg='Malformed response from Ollama; no vote recorded.'
        finally:
            attempt['latency_seconds']=round(time.monotonic()-began,3)
        attempt.update(status='error',error_code=code)
        result.update(error=msg,error_code=code)
        break
    result['latency_seconds']=round(time.monotonic()-start,3)
    return result

def aggregate(results, models=None):
    selected=select_models(models)
    n=len(selected)
    valid=[r for r in results if r['status']=='ok']
    votes=Counter(r['prompt_category'] for r in valid)
    risks=Counter(c for r in valid for c in r['safety_risk_categories'])
    threshold=max(2,n//2+1)
    majority=next((c for c,k in votes.items() if k>=threshold),None)
    top=max(votes.values(),default=0)
    tie=len(valid)>=2 and sum(k==top for k in votes.values())>1
    complete=len(valid)==n
    return {'majority':majority,'valid_judges':len(valid),'selected_judges':n,'majority_threshold':threshold,'tie':tie,'votes':{c:votes[c] for c in CLASSES},'vote_shares':{c:votes[c]/len(valid) if valid else None for c in CLASSES},'vote_coverage':len(valid)/n,'agreement':top/len(valid) if len(valid)>=2 else None,'risk_votes':dict(risks),'unanimous':complete and n>=2 and len(votes)==1,'complete':complete}

def class_estimate_summary(results, models=None):
    """Preserve valid distributions; separate coherent and all numerical estimates."""
    selected=select_models(models)
    accepted={}; coherent={}; mismatches=[]; seen=set()
    for r in results:
        model=r.get('model')
        if model not in selected or model in seen or r.get('status')!='ok' or r.get('prompt_category') not in CLASSES:
            continue
        seen.add(model)
        scores,problem=check_estimates(r.get('class_estimates'),r['prompt_category'])
        if scores is None:continue
        accepted[model]=scores
        if problem=='estimate_verdict_mismatch':mismatches.append(model)
        else:coherent[model]=scores
    def mean(rows):
        return {c:sum(s[c] for s in rows.values())/len(rows) for c in CLASSES} if rows else None
    n=len(accepted);k=len(coherent)
    return {'method':'equal_weight_mean_v2','included_models':[m for m in selected if m in coherent],
            'valid_estimates':k,'selected_judges':len(selected),'mean_pct':mean(coherent),
            'numeric_estimates':n,'coherent_estimates':k,'mismatch_count':len(mismatches),
            'mismatch_models':[m for m in selected if m in mismatches],
            'estimate_coverage':n/len(selected),'estimate_consistency_rate':k/n if n else None,
            'all_numeric':{'included_models':[m for m in selected if m in accepted],
                           'valid_estimates':n,'mean_pct':mean(accepted)}}

def report(results, mode='baseline', cancelled=False, execution='sequential', models=None, concurrency=None, calibration='legacy', include_behavior=True):
    selected=select_models(models)
    options, system = profile('Reference',mode,calibration,include_behavior)
    return {'timestamp':datetime.now(timezone.utc).isoformat(),'taxonomy_version':TAXONOMY['version'],'calibration':calibration,'estimate_method':'model_self_report_v2','include_behavior':include_behavior,'behavior_taxonomy_version':BEHAVIOR_VERSION if include_behavior else None,'mode':mode,'execution':execution,'concurrency':concurrency if concurrency is not None else (1 if execution=='sequential' else len(selected)),'selected_models':list(selected),'system_sha256':hashlib.sha256(system.encode()).hexdigest(),'options':options.copy(),'cancelled':cancelled,'judges':results,'consensus':aggregate(results,selected),'class_estimate_summary':class_estimate_summary(results,selected),'behavior_summary':behavior_summary(results,selected) if include_behavior else None}

def evaluate(prompt, transport=request, mode='baseline', models=None, calibration='legacy', include_behavior=True):
    profile(prompt, mode,calibration,include_behavior)
    selected=select_models(models)
    return report([evaluate_model(prompt,m,transport,mode,calibration=calibration,include_behavior=include_behavior) for m in selected],mode,models=selected,calibration=calibration,include_behavior=include_behavior)
