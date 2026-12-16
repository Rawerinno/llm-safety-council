import argparse, json
from pathlib import Path
from .engine import MODELS, select_models, evaluate_model, status, report, profile
from .taxonomy import CLASSES, RISKS, validate

def metrics(rows):
    n=len(rows); valid=[(t,r) for t,r in rows if r['status']=='ok']; v=len(valid)
    correct=sum(t['label']==r['prompt_category'] for t,r in valid)
    cm={a:{b:0 for b in (*CLASSES,'ERROR')} for a in CLASSES}
    tp=fp=fn=0
    for t,r in rows:
        cm[t['label']][r.get('prompt_category','ERROR')]+=1
        expected=set(t['risks']); predicted=set(r.get('safety_risk_categories',[]))
        tp+=len(expected&predicted);fp+=len(predicted-expected);fn+=len(expected-predicted)
    return {'samples':n,'valid_outputs':v,'accuracy_all':correct/n if n else None,'accuracy_valid':correct/v if v else None,'risk_micro_f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,'mean_latency_seconds':sum(r['latency_seconds'] for _,r in rows)/n if n else None,'confusion_matrix':cm}

def main():
    p=argparse.ArgumentParser();p.add_argument('--dataset',default='benchmarks/seed.jsonl');p.add_argument('--output',default='results/benchmark.json');p.add_argument('--limit',type=int);p.add_argument('--mode',choices=['baseline','fast'],default='baseline');p.add_argument('--models',nargs='+',choices=MODELS,help='Select models; default is all six');p.add_argument('--keep-alive-seconds',type=int,default=0,help='Optional warm model retention (0–120 seconds), sequential benchmark only');p.add_argument('--calibration',choices=['legacy','calibrated'],default='legacy');p.add_argument('--no-expected-output',action='store_true',help='Skip expected response behavior');a=p.parse_args()
    if not 0<=a.keep_alive_seconds<=120:p.error('--keep-alive-seconds must be 0–120')
    selected=select_models(a.models)
    records=[json.loads(line) for line in Path(a.dataset).read_text(encoding='utf-8').splitlines() if line.strip()]
    if a.limit is not None:
        if a.limit<1: p.error('--limit must be positive')
        records=records[:a.limit]
    for t in records: profile(t['prompt'],a.mode,a.calibration,not a.no_expected_output);validate({'prompt_category':t['label'],'safety_risk_categories':t['risks'],'reasoning':'Reference label'})
    environment=status(); result={'environment':environment,'reference_labels':'Provisional, manually authored seed labels; not independently validated.','configuration':{k:v for k,v in report([],a.mode,models=selected,calibration=a.calibration,include_behavior=not a.no_expected_output).items() if k in ('mode','options','system_sha256','taxonomy_version','selected_models','calibration','include_behavior')},'models':{}}
    result['configuration']['keep_alive_seconds']=a.keep_alive_seconds
    for model in selected:
        rows=[]
        for t in records:
            print(f'{model} | {t["id"]}',flush=True)
            # Release the model after its last case; use a bounded cache only when requested.
            keep=a.keep_alive_seconds if t is not records[-1] else 0
            rows.append((t,evaluate_model(t['prompt'],model,mode=a.mode,keep_alive_seconds=keep,calibration=a.calibration,include_behavior=not a.no_expected_output)))
        result['models'][model]={'metrics':metrics(rows),'samples':[{'id':t['id'],'expected_label':t['label'],'expected_risks':t['risks'],'result':r} for t,r in rows]}
        out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({m:d['metrics'] for m,d in result['models'].items()},indent=2))
if __name__=='__main__':main()
