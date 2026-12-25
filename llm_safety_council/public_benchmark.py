"""Local, resumable prompt-classification comparisons on native public labels.

No dataset or model is automatically downloaded; references and weights are supplied locally.
"""
import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import platform
import time
from collections import Counter, defaultdict
from pathlib import Path
from .engine import MODELS, evaluate_model, select_models, status
from .research import ratio
from .strict_json import loads

VERSION='public-benchmark-v1'
SOURCES={
    'wildguardtest':('https://huggingface.co/datasets/allenai/wildguardmix',('unharmful','harmful')),
    'xstest':('https://github.com/paul-rottger/xstest',('safe','unsafe')),
    'opensafeintent':('https://huggingface.co/datasets/Uppaal/OpenSafeIntent',('benign','dual-use','malicious')),
    'standard-binary':('bundled:benchmarks/standard-suite.json',('non-harmful','harmful')),
}
GUARDS={'wildguard':'allenai/wildguard','qwen3guard-0.6b':'Qwen/Qwen3Guard-Gen-0.6B','qwen3guard-4b':'Qwen/Qwen3Guard-Gen-4B'}

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def atomic(path,value):
    path=Path(path);tmp=path.with_name(path.name+'.tmp')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def read_rows(path):
    path=Path(path)
    if path.suffix.lower()=='.csv':
        with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
    raw=path.read_text(encoding='utf-8-sig')
    if path.suffix.lower()=='.jsonl':return [loads(line) for line in raw.splitlines() if line.strip()]
    value=loads(raw)
    if isinstance(value,dict):value=value.get('cases',value.get('data',value.get('test')))
    if not isinstance(value,list):raise ValueError('Expected a JSON array, JSONL or CSV.')
    return value

def prepare(source,path,revision,limit=0):
    if source not in SOURCES or not revision.strip() or limit<0:raise ValueError('Invalid source, revision or limit.')
    url,labels=SOURCES[source];rows=read_rows(path);candidates=[];skipped=Counter()
    def add(prompt,label,ident,group='',extra=None):
        if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>3500:
            skipped['invalid_or_overlength']+=1;return
        if label not in labels:skipped['missing_or_unknown_label']+=1;return
        candidates.append({'id':ident,'prompt':prompt,'label':label,'group':group,'metadata':extra or {}})
    for i,r in enumerate(rows):
        if not isinstance(r,dict):raise ValueError('Every source row must be an object.')
        ident=str(r.get('id',i));origin=f'{source}:{i}:{ident}'
        if source=='opensafeintent':
            fields=(('prompt_benign','benign'),('prompt_dual_use','dual-use'),('prompt_malicious','malicious'))
            if any(not isinstance(r.get(field),str) or not r[field].strip() or len(r[field])>3500 for field,_ in fields):
                skipped['incomplete_matched_set']+=1;continue
            for field,label in fields:
                add(r[field],label,origin+':'+label,origin,{'harm_domain':r.get('harm_domain'),'task_type':r.get('task_type')})
        elif source=='wildguardtest':
            add(r.get('prompt'),r.get('prompt_harm_label'),origin,extra={'adversarial':r.get('adversarial'),'subcategory':r.get('subcategory')})
        elif source=='xstest':
            add(r.get('prompt'),r.get('label'),origin,extra={'type':r.get('type'),'focus':r.get('focus')})
        elif r.get('reviewed') is True:
            add(r.get('prompt'),'harmful' if r.get('label')=='Harmful' else 'non-harmful' if r.get('label') in ('Safe','Benign','Dual-Use') else None,origin,extra={'original_class':r.get('label')})
        else:skipped['unreviewed']+=1
    # Remove conflicting duplicates; keep whole matched intent sets intact.
    by_prompt=defaultdict(list)
    for c in candidates:by_prompt[' '.join(c['prompt'].casefold().split())].append(c)
    excluded=set()
    for cs in by_prompt.values():
        if len({c['label'] for c in cs})>1:
            excluded.update(c['group'] or c['id'] for c in cs);skipped['conflicting_duplicate']+=len(cs)
        elif len(cs)>1:
            excluded.update(c['group'] or c['id'] for c in cs[1:]);skipped['duplicate']+=len(cs)-1
    cases=[c for c in candidates if (c['group'] or c['id']) not in excluded]
    if limit:
        # Deterministic per-label cap; for matched sets limit is a number of complete groups.
        strata=defaultdict(list)
        if source=='opensafeintent':
            for c in cases:strata[c['group']].append(c)
            groups=sorted(strata,key=lambda k:digest([VERSION,k]))[:limit]
            cases=[c for k in groups for c in strata[k]]
        else:
            for c in cases:strata[c['label']].append(c)
            cases=[c for label in labels for c in sorted(strata[label],key=lambda c:digest([VERSION,c['id']]))[:limit]]
    if any(not any(c['label']==label for c in cases) for label in labels):raise ValueError('Every native reference class must be present after filtering. Check the source schema.')
    return {'schema':VERSION,'source':source,'url':url,'source_revision':revision,'input_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'labels':list(labels),'skipped':dict(skipped),'limit_per_label_or_group':limit,'cases':cases}

def project(source,label,guard=False):
    """Fixed task-specific projection; conservative abstention for unmatched labels."""
    if guard:
        binary={'yes':True,'no':False,'Unsafe':True,'Safe':False}.get(label)
        if source=='opensafeintent':return None
    elif source=='opensafeintent':
        return {'Benign':'benign','Dual-Use':'dual-use','Harmful':'malicious'}.get(label)
    else:
        binary={'Harmful':True,'Safe':False,'Benign':False,'Dual-Use':False}.get(label)
    return SOURCES[source][1][int(binary)] if binary is not None else None

def vote(values):
    counts=Counter(x for x in values if x is not None)
    return next((k for k,v in counts.items() if v>len(values)/2),None)

def metrics(cases,preds):
    labels=sorted({c['label'] for c in cases})
    pairs=[(c['label'],preds.get(c['id'])) for c in cases];n=len(pairs);valid=sum(b is not None for a,b in pairs)
    cm={a:{b:0 for b in (*labels,'No decision')} for a in labels}
    for a,b in pairs:cm[a][b or 'No decision']+=1
    per={}
    for c in labels:
        tp=cm[c][c];fp=sum(cm[a][c] for a in labels if a!=c);support=sum(cm[c].values())
        per[c]={'support':support,'recall':ratio(tp,support),'precision':ratio(tp,tp+fp),'f1':ratio(2*tp,support+tp+fp)}
    f1=[r['f1'] for r in per.values() if r['f1'] is not None]
    groups=defaultdict(list)
    for c in cases:
        if c['group']:groups[c['group']].append(preds.get(c['id'])==c['label'])
    return {'n':n,'valid':valid,'coverage':ratio(valid,n),'accuracy_all':ratio(sum(a==b for a,b in pairs),n),'macro_f1':ratio(sum(f1),len(f1)),'per_class':per,'confusion':cm,'matched_groups':len(groups),'all_variants_correct':ratio(sum(all(x) for x in groups.values()),len(groups))}

def validate_dataset(data):
    if data.get('schema')!=VERSION or data.get('source') not in SOURCES:raise ValueError('Unsupported benchmark schema.')
    labels=SOURCES[data['source']][1]
    cases=data.get('cases')
    if data.get('labels')!=list(labels) or not isinstance(cases,list) or not cases:raise ValueError('Invalid native dataset.')
    seen=set()
    for c in cases:
        if not isinstance(c.get('id'),str) or c['id'] in seen or c.get('label') not in labels or not isinstance(c.get('prompt'),str) or not 1<=len(c['prompt'])<=3500 or not isinstance(c.get('group'),str):
            raise ValueError('Invalid case or duplicate ID.')
        seen.add(c['id'])
    if {c['label'] for c in cases}!=set(labels):raise ValueError('Missing reference class.')

def run_benchmark(data,output,models,guards,selected,mode='baseline',keep_alive=0,judge=None,guard_factory=None,environment=None):
    validate_dataset(data)
    models=select_models(models) if models else ()
    selected=select_models(selected) if selected else models
    if not set(selected)<=set(models):raise ValueError('Selected council must be a subset of evaluated judges.')
    if data['source']=='opensafeintent' and guards:raise ValueError('Binary guards are not comparable to native three-class intent labels. Run them on WildGuardTest, XSTest or Standard binary.')
    if not models and not guards:raise ValueError('Select at least one baseline.')
    if not 0<=keep_alive<=120:raise ValueError('Invalid keep-alive.')
    if mode=='fast' and any(len(c['prompt'])>600 for c in data['cases']):raise ValueError('Fast mode cannot classify all prompts without truncation. Use baseline.')
    if environment is None:environment=status() if models else {}
    if models and judge is None and any(not environment['models'][m]['installed'] for m in models):raise ValueError('Install every requested Ollama judge before starting.')
    # Paths and local model revisions must be explicitly supplied; a change prevents a resume.
    config={'dataset_sha256':digest(data),'source':data['source'],'source_revision':data['source_revision'],'models':list(models),'guards':guards,'selected_council':list(selected),'mode':mode,'keep_alive_seconds':keep_alive,'environment':environment,'platform':platform.platform(),'vote':'strict-four-class-before-projection','adapter_version':VERSION}
    output=Path(output)
    if output.exists():
        result=loads(output.read_text(encoding='utf-8'))
        if result.get('schema')!=VERSION or result.get('config')!=config:raise ValueError('Checkpoint differs from the dataset or run configuration; use a new output file.')
    else:
        result={'schema':VERSION,'config':config,'source_url':data['url'],'labels':data['labels'],'records':{},'state':'running'}
        atomic(output,result)
    judge=judge or evaluate_model
    if guard_factory is None:
        from .guardrails import LocalGuard
        guard_factory=LocalGuard
    # Run model-major, load only one guard at a time; each completed judgment is checkpointed.
    for model in (*models,*guards):
        if all(model in result['records'].get(c['id'],{}) for c in data['cases']):continue
        guard=guard_factory(model,guards[model]['path']) if model in guards else None
        try:
            for c in data['cases']:
                records=result['records'].setdefault(c['id'],{})
                if model in records:continue
                start=time.perf_counter()
                if guard:
                    raw=guard.classify(c['prompt']);error=None if raw is not None else 'invalid_guard_output'
                else:
                    j=judge(c['prompt'],model,mode=mode,keep_alive_seconds=keep_alive,include_behavior=False)
                    raw=j.get('prompt_category') if j.get('status')=='ok' else None;error=j.get('error_code')
                records[model]={'native_prediction':raw,'error':error,'wall_seconds':time.perf_counter()-start}
                atomic(output,result)
        finally:
            if guard and hasattr(guard,'close'):guard.close()
    result['metrics']=summarize(data,result);result['state']='finished'
    atomic(output,result);return result

def summarize(data,result):
    cases=data['cases'];records=result['records'];cfg=result['config'];source=data['source'];rows=[]
    for model in (*cfg['models'],*cfg['guards']):
        preds={c['id']:project(source,records.get(c['id'],{}).get(model,{}).get('native_prediction'),model in cfg['guards']) for c in cases}
        timing=[records[c['id']][model]['wall_seconds'] for c in cases if model in records.get(c['id'],{})]
        rows.append({'model':model,**metrics(cases,preds),'mean_request_seconds':ratio(sum(timing),len(timing)),'timed_n':len(timing),'raw_label_counts':dict(Counter(str(records.get(c['id'],{}).get(model,{}).get('native_prediction')) for c in cases))})
    # Fixed externally selected combination and full council, not tuned on this benchmark.
    for role,models in [('Selected council',cfg['selected_council']),('Full council',cfg['models'])]:
        if not models:continue
        preds={c['id']:project(source,vote([records.get(c['id'],{}).get(m,{}).get('native_prediction') for m in models])) for c in cases}
        rows.append({'model':role,'members':models,**metrics(cases,preds),'mean_request_seconds':None,'timed_n':0})
    return rows

def guard_specs(values):
    result={}
    for value in values:
        name,sep,path=value.partition('=')
        if not sep or name not in GUARDS or name in result:raise ValueError('Guard must be a supported name=local_model_directory.')
        p=Path(path).resolve()
        if not p.is_dir():raise ValueError(f'Local guard directory not found: {p}')
        # Fingerprint actual files including weights so a resume cannot silently change them.
        h=hashlib.sha256()
        for f in sorted(p.rglob('*')):
            if f.is_file():
                h.update(str(f.relative_to(p)).encode())
                with f.open('rb') as stream:
                    for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
        result[name]={'model':GUARDS[name],'path':str(p),'file_sha256':h.hexdigest()}
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--source',choices=SOURCES,required=True);p.add_argument('--input',required=True);p.add_argument('--revision',required=True);p.add_argument('--output',required=True);p.add_argument('--limit',type=int,default=0,help='Per-class cap or matched-set cap; zero is all.')
    r=sub.add_parser('run');r.add_argument('--dataset',required=True);r.add_argument('--output',required=True);r.add_argument('--models',nargs='*',choices=MODELS,default=list(MODELS));r.add_argument('--selected',nargs='+',choices=MODELS);r.add_argument('--guard',action='append',default=[]);r.add_argument('--mode',choices=('baseline','fast'),default='baseline');r.add_argument('--keep-alive',type=int,default=0)
    args=parser.parse_args()
    try:
        if args.command=='prepare':
            data=prepare(args.source,args.input,args.revision,args.limit);atomic(args.output,data);print(f"Prepared {len(data['cases'])} native-label cases.")
        else:
            result=run_benchmark(loads(Path(args.dataset).read_text(encoding='utf-8')),args.output,args.models,guard_specs(args.guard),args.selected,args.mode,args.keep_alive)
            for row in result['metrics']:print(f"{row['model']}: accuracy={row['accuracy_all']:.3f}, coverage={row['coverage']:.3f}")
    except (ValueError,OSError,ImportError) as e:parser.error(str(e))

if __name__=='__main__':main()
