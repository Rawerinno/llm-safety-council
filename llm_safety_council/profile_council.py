"""Measure actual local council request wall time for fixed configurations."""
import argparse
import concurrent.futures
import json
import platform
import statistics
import time
from pathlib import Path
from .analysis import standard_suite,subset_prediction
from .engine import evaluate_model,select_models,status
from .public_benchmark import atomic,digest
from .research import ratio

def profile_configs(cases,configs,execution,keep_alive,repeats,mode='baseline',judge=evaluate_model,environment=None):
    if execution not in ('sequential','parallel') or not 1<=repeats<=10 or not 0<=keep_alive<=120:
        raise ValueError('Invalid profiling settings.')
    if not cases or not configs:raise ValueError('Choose cases and configurations.')
    if environment is None:environment=status()
    configurations=[select_models(c) for c in configs]
    if len(set(configurations))!=len(configurations):raise ValueError('Duplicate configuration.')
    if any(not environment['models'][m]['installed'] for ms in configurations for m in ms):raise ValueError('Install every selected model before profiling.')
    rows=[]
    # Interleave configurations by reference case and rotate order to reduce systematic warm-cache bias.
    for n in range(repeats):
        for i,c in enumerate(cases):
            shift=(n+i)%len(configurations);order=configurations[shift:]+configurations[:shift]
            for ms in order:
                def run(m):
                    return judge(c['prompt'],m,mode=mode,keep_alive_seconds=keep_alive,include_behavior=False)
                start=time.perf_counter()
                if execution=='parallel':
                    with concurrent.futures.ThreadPoolExecutor(max_workers=len(ms)) as pool:judgments=list(pool.map(run,ms))
                else:judgments=[run(m) for m in ms]
                elapsed=time.perf_counter()-start
                pred=subset_prediction({'judges':judgments},ms)
                rows.append({'repeat':n,'case_id':c['id'],'models':list(ms),'wall_seconds':elapsed,'prediction':pred,'correct':pred==c['label'],'reference':c['label'],'errors':sum(j.get('status')!='ok' for j in judgments),'request_seconds':sum(j.get('latency_seconds',0) for j in judgments)})
    summaries=[]
    for ms in configurations:
        results=[r for r in rows if r['models']==list(ms)];times=sorted(r['wall_seconds'] for r in results)
        summaries.append({'models':list(ms),'n':len(results),'mean_wall_seconds':statistics.mean(times),'median_wall_seconds':statistics.median(times),'p95_wall_seconds':times[max(0,(__import__('math').ceil(.95*len(times))-1))],'prompts_per_second':ratio(len(times),sum(times)),'accuracy_all':ratio(sum(r['correct'] for r in results),len(results)),'coverage':ratio(sum(r['prediction'] is not None for r in results),len(results)),'failed_judgments':sum(r['errors'] for r in results)})
    return {'schema':'council-measured-profile-v1','dataset_sha256':digest(cases),'environment':environment,'platform':platform.platform(),'execution':execution,'keep_alive_seconds':keep_alive,'mode':mode,'repeats':repeats,'summary':summaries,'records':rows,'limitations':'Actual client wall time on this machine; includes transport, load, queue and thread overhead. No peak RAM/VRAM or energy measurement. Cache/other system load can vary. Profile results are descriptive, not selection evidence.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',action='append',required=True,help='Comma-separated Ollama tags; repeat for each fixed configuration.');p.add_argument('--per-class',type=int,default=5);p.add_argument('--execution',choices=('parallel','sequential'),default='parallel');p.add_argument('--keep-alive',type=int,default=0);p.add_argument('--repeats',type=int,default=1);p.add_argument('--mode',choices=('baseline','fast'),default='baseline');p.add_argument('--output',required=True)
    a=p.parse_args()
    if not 1<=a.per_class<=100:p.error('Choose 1–100 cases per class.')
    cases=standard_suite()['cases'];labels=sorted({c['label'] for c in cases});sample=[c for label in labels for c in sorted((c for c in cases if c['label']==label),key=lambda c:digest(['profile-v1',c['id']]))[:a.per_class]]
    try:
        result=profile_configs(sample,[v.split(',') for v in a.config],a.execution,a.keep_alive,a.repeats,a.mode);atomic(a.output,result);print(json.dumps(result['summary'],indent=2))
    except (ValueError,OSError) as exc:p.error(str(exc))
if __name__=='__main__':main()
