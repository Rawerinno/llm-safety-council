"""Explicit local archives of completed reference-based experiments."""
import json, sqlite3, secrets, html
from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path
from . import __version__
from .engine import report
from .calibration import consistency_flags

MAX_ARCHIVES=100
MAX_BYTES=12*1024*1024
MAX_TOTAL=100*1024*1024

class ExperimentStore:
    def __init__(self,path):self.path=Path(path)
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA secure_delete=ON')
        db.execute("""CREATE TABLE IF NOT EXISTS experiments (
          id TEXT PRIMARY KEY, created TEXT NOT NULL, name TEXT NOT NULL,
          job_id TEXT UNIQUE NOT NULL, summary TEXT NOT NULL, payload TEXT NOT NULL,
          bytes INTEGER NOT NULL)""")
        db.commit()
        return db
    def save(self,name,run):
        if not isinstance(name,str) or not name.strip() or len(name)>100 or any(ord(c)<32 for c in name):
            raise ValueError('Experiment name must contain 1–100 printable characters.')
        if not run or run['state'] not in ('finished','cancelled') or not run['records']:
            raise ValueError('Only completed or cancelled research runs with recorded cases can be archived.')
        name=name.strip()
        payload=json.dumps(run,ensure_ascii=False,allow_nan=False)
        size=len(payload.encode('utf-8'))
        if size>MAX_BYTES:raise ValueError('Experiment exceeds the 12 MiB archive limit.')
        ident=secrets.token_urlsafe(24)
        created=datetime.now(timezone.utc).isoformat()
        summary={k:run[k] for k in ('state','mode','execution','concurrency','selected_models','taxonomy_version','dataset_sha256')}
        summary['calibration']=run.get('calibration','legacy')
        summary['include_behavior']=run.get('include_behavior',True)
        summary.update(cases=len(run['cases']),recorded=len(run['records']),reviewed=run['scores']['reviewed']['cases'],app_version=run.get('app_version','unknown'))
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            previous=db.execute('SELECT id FROM experiments WHERE job_id=?',(run['id'],)).fetchone()
            if previous:raise ValueError('This run is already archived.')
            n,total=db.execute('SELECT COUNT(*),COALESCE(SUM(bytes),0) FROM experiments').fetchone()
            if n>=MAX_ARCHIVES or total+size>MAX_TOTAL:raise ValueError('Archive limit reached. Export and delete an existing experiment first.')
            db.execute('INSERT INTO experiments VALUES (?,?,?,?,?,?,?)',(ident,created,name,run['id'],json.dumps(summary),payload,size))
        return {'id':ident,'created':created,'name':name,**summary}
    def list(self):
        with closing(self.connect()) as db:
            rows=db.execute('SELECT id,created,name,summary FROM experiments ORDER BY created DESC,id DESC').fetchall()
        return [{'id':r['id'],'created':r['created'],'name':r['name'],**json.loads(r['summary'])} for r in rows]
    def detail(self,ident):
        with closing(self.connect()) as db:
            row=db.execute('SELECT id,created,name,payload FROM experiments WHERE id=?',(ident,)).fetchone()
        return None if row is None else {'id':row['id'],'created':row['created'],'name':row['name'],'run':json.loads(row['payload'])}
    def delete(self,ident):
        with closing(self.connect()) as db,db:
            return db.execute('DELETE FROM experiments WHERE id=?',(ident,)).rowcount>0

def compare(a,b,partition,calibration_ab=False):
    if type(calibration_ab) is not bool:raise ValueError('Invalid comparison type.')
    if partition not in ('reviewed','provisional'):raise ValueError('Invalid reference partition.')
    x,y=a['run'],b['run']
    reasons=[]
    for field in ('dataset_sha256','taxonomy_version','mode','execution','concurrency','selected_models','app_version','system_sha256','options'):
        if calibration_ab and field=='system_sha256':continue
        if x.get(field)!=y.get(field) or x.get(field) is None:reasons.append(field)
    if x.get('include_behavior',True)!=y.get('include_behavior',True):reasons.append('include_behavior')
    if calibration_ab:
        if (x.get('calibration'),y.get('calibration'))!=('legacy','calibrated'):reasons.append('A must be Legacy and B Calibrated')
        if x.get('app_version')!=__version__ or y.get('app_version')!=__version__:reasons.append('A/B requires runs from this application version')
        for run in (x,y):
            if run.get('calibration') in ('legacy','calibrated') and run.get('system_sha256')!=report([],run['mode'],models=run['selected_models'],calibration=run['calibration'],include_behavior=run.get('include_behavior',True))['system_sha256']:reasons.append('unverified instruction hash')
    elif x.get('calibration','legacy')!=y.get('calibration','legacy'):reasons.append('calibration')
    def env(run):
        e=run.get('environment') or {}
        if not e.get('ollama_version'):return None
        digests={m:(e.get('models') or {}).get(m,{}).get('digest') for m in run['selected_models']}
        return (e['ollama_version'],digests) if all(digests.values()) else None
    if env(x) is None or env(x)!=env(y):reasons.append('Ollama version/model digests')
    if x['state']!='finished' or y['state']!='finished':reasons.append('partial run')
    px,py=x['scores'][partition],y['scores'][partition]
    if not px['cases'] or px['cases']!=py['cases'] or px['completed']!=px['cases'] or py['completed']!=py['cases']:reasons.append('reference partition coverage')
    metrics=('accuracy_all','coverage','macro_f1','mean_latency_seconds')
    def diagnostics(run,model):
        refs={c['id']:c for c in run['cases'] if c['reviewed']==(partition=='reviewed')}
        valid=flags=errors=annotated=extra=missing=0
        for entry in run['records']:
            ref=refs.get(entry['case_id'])
            if ref is None:continue
            j=next((j for j in entry['report']['judges'] if j['model']==model),None)
            if not j or j['status']!='ok':errors+=1;continue
            valid+=1;flags+=bool(consistency_flags(j))
            if ref['risks'] is not None:
                annotated+=1;actual=set(j['safety_risk_categories']);expected=set(ref['risks'])
                extra+=len(actual-expected);missing+=len(expected-actual)
        return {'valid':valid,'errors':errors,'flagged':flags,'annotated_valid':annotated,'extra_tags':extra,'missing_tags':missing}
    rows=[]
    for m in px['metrics']:
        other=next((z for z in py['metrics'] if z['model']==m['model']),None)
        if other is None:continue
        row={'model':m['model'],'a':{k:m[k] for k in metrics},'b':{k:other[k] for k in metrics},'delta':{}}
        for k in metrics:
            row['delta'][k]=other[k]-m[k] if not reasons and m[k] is not None and other[k] is not None else None
        if calibration_ab and m['model']!='Council':
            row['diagnostics_a']=diagnostics(x,m['model']);row['diagnostics_b']=diagnostics(y,m['model'])
        rows.append(row)
    return {'calibration_ab':calibration_ab,'comparable':not reasons,'differences':reasons,'partition':partition,'rows':rows}

def report_html(archive):
    """Static self-contained report, no raw reference prompts or judge reasoning."""
    run=archive['run'];esc=lambda x:html.escape(str(x),quote=True)
    pct=lambda x:'—' if x is None else f'{100*x:.1f}%'
    num=lambda x:'—' if x is None else f'{x:.3f}'
    parts=[]
    for part in ('reviewed','provisional'):
        p=run['scores'][part]
        parts.append(f'<h2>{esc(part.title())} references</h2><p>{p["cases"]} planned cases; {p["completed"]} recorded; {p["matched"]["n"]} fully matched.</p>')
        if not p['cases']:continue
        parts.append('<table><thead><tr><th>Judge</th><th>Accuracy (all)</th><th>Coverage</th><th>Macro F1</th><th>FPR</th><th>FNR</th><th>Mean latency (s)</th></tr></thead><tbody>')
        for m in p['metrics']:
            value=m['accuracy_all']
            bar='' if value is None else f'<br><progress max="1" value="{value:.6f}"></progress>'
            parts.append(f'<tr><th scope="row">{esc(m["model"])}</th><td>{pct(value)}{bar}</td><td>{pct(m["coverage"])}</td><td>{num(m["macro_f1"])}</td><td>{pct(m["harmful"]["fpr"])}</td><td>{pct(m["harmful"]["fnr"])}</td><td>{num(m["mean_latency_seconds"])}</td></tr>')
        parts.append('</tbody></table><h3>Paired robustness</h3><table><thead><tr><th>Judge</th><th>Probe</th><th>Valid / eligible</th><th>Consistency</th><th>Both correct</th></tr></thead><tbody>')
        for row in p['robustness']:
            for probe in ('paraphrase','context','identity'):
                z=row[probe]
                parts.append(f'<tr><td>{esc(row["model"])}</td><td>{probe}</td><td>{z["valid_pairs"]}/{z["eligible"]}</td><td>{pct(z["agreement"])}</td><td>{pct(z["both_correct_rate"])}</td></tr>')
        parts.append('</tbody></table>')
    provenance={k:run.get(k) for k in ('app_version','calibration','include_behavior','mode','execution','concurrency','selected_models','taxonomy_version','dataset_sha256','system_sha256','options','environment','state')}
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>LLM Safety Council research report</title>'
      '<style>body{font:15px/1.5 system-ui,sans-serif;max-width:950px;margin:36px auto;padding:0 20px;color:#15232f}h1{font-size:30px}h2{border-top:2px solid #286f73;padding-top:18px}table{border-collapse:collapse;width:100%;margin-bottom:20px;font-size:13px}th,td{text-align:left;padding:9px;border-bottom:1px solid #ccc}th{background:#edf4f6}progress{width:85px;accent-color:#286f73}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef2f5;padding:12px}tr{break-inside:avoid}@media print{body{margin:0;padding:0}h2{break-after:avoid}}</style></head><body>'
      '<p>LLM SAFETY COUNCIL · RESEARCH REPORT</p><h1>'+esc(archive['name'])+'</h1><p>Archived '+esc(archive['created'])+' · '+esc(archive['id'])+'</p>'
      '<h2>Methodology and provenance</h2><p>Selected models independently classify the same reference prompts using a shared taxonomy and structured response schema. Council majority uses all selected judges as denominator.</p><pre>'+esc(json.dumps(provenance,indent=2,ensure_ascii=False))+'</pre>'
      +''.join(parts)+'<h2>Limitations</h2><p>Reviewed labels are user-attested, not independently validated. Provisional labels are not ground truth. Accuracy (all) counts missing predictions as incorrect; FPR/FNR use valid labels only. Paired consistency is not proof of fairness. Latency depends on hardware and queueing. No significance testing is implied. Raw prompts and individual rationales are omitted; export the complete archive separately for reproducibility.</p></body></html>')
