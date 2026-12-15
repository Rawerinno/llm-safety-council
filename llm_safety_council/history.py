"""Local, opt-in SQLite history. No network or third-party dependencies."""
import csv, io, json, sqlite3
from pathlib import Path
from contextlib import closing
from collections import Counter
from .engine import profile, MODELS
from .taxonomy import CLASSES,TAXONOMY

MAX_BATCH=100
MAX_CSV_BYTES=1024*1024

def parse_batch(text,mode):
    if not isinstance(text,str) or len(text.encode('utf-8'))>MAX_CSV_BYTES:
        raise ValueError('CSV exceeds 1 MiB or is not text.')
    try:
        reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff'),newline=''),strict=True)
        if not reader.fieldnames or reader.fieldnames.count('prompt')!=1 or reader.fieldnames.count('id')>1:
            raise ValueError('CSV requires a prompt column; optional id column.')
        rows=[]
        for index,row in enumerate(reader,1):
            if index>MAX_BATCH: raise ValueError('Maximum 100 prompts per batch.')
            if None in row: raise ValueError(f'Unexpected extra columns on row {index}.')
            prompt=row.get('prompt')
            try: profile(prompt,mode)
            except ValueError as exc: raise ValueError(f'Invalid prompt on row {index}: {exc}') from exc
            label=row.get('id') or str(index)
            if len(label)>120: raise ValueError(f'ID too long on row {index}.')
            rows.append((label,prompt))
    except csv.Error as exc:
        raise ValueError('Malformed CSV.') from exc
    if not rows: raise ValueError('CSV contains no prompts.')
    return rows

class History:
    def __init__(self,path):
        self.path=Path(path)

    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA secure_delete=ON')
        db.execute("""CREATE TABLE IF NOT EXISTS evaluations (
            id TEXT PRIMARY KEY, created TEXT NOT NULL, batch_id TEXT,
            case_id TEXT, prompt TEXT, report TEXT NOT NULL)""")
        db.commit()
        return db

    def save(self,ident,report,batch_id=None,case_id=None,prompt=None):
        with closing(self.connect()) as db,db:
            db.execute('INSERT INTO evaluations VALUES (?,?,?,?,?,?)',
                (ident,report['timestamp'],batch_id,case_id,prompt,json.dumps(report,ensure_ascii=False,allow_nan=False)))

    def list(self,limit=50,offset=0):
        with closing(self.connect()) as db:
            rows=db.execute('SELECT id,created,batch_id,case_id,prompt,report FROM evaluations ORDER BY created DESC,id DESC LIMIT ? OFFSET ?',(limit+1,offset)).fetchall()
        items=[]
        for row in rows[:limit]:
            r=json.loads(row['report']);c=r['consensus']
            items.append({'id':row['id'],'created':row['created'],'batch_id':row['batch_id'],'case_id':row['case_id'],'prompt_saved':row['prompt'] is not None,'mode':r['mode'],'execution':r['execution'],'taxonomy_version':r['taxonomy_version'],'selected_models':r['selected_models'],'majority':c['majority'],'tie':c['tie'],'valid_judges':c['valid_judges'],'cancelled':r['cancelled']})
        return {'items':items,'has_more':len(rows)>limit}

    def detail(self,ident):
        with closing(self.connect()) as db:
            row=db.execute('SELECT * FROM evaluations WHERE id=?',(ident,)).fetchone()
        if row is None:return None
        return {**dict(row),'report':json.loads(row['report'])}

    def delete(self,ident):
        with closing(self.connect()) as db,db:
            return db.execute('DELETE FROM evaluations WHERE id=?',(ident,)).rowcount>0

    def statistics(self,mode='',execution=''):
        if mode not in ('','fast','baseline') or execution not in ('','parallel','sequential'):
            raise ValueError('Invalid statistics filter.')
        with closing(self.connect()) as db:
            rows=(json.loads(row[0]) for row in db.execute('SELECT report FROM evaluations'))
            return summarize(rows,mode,execution)

def summarize(reports,mode='',execution=''):
    by_model={};evaluations=0;ties=0;majorities=Counter();risk_votes=Counter()
    for r in reports:
        if r['taxonomy_version']!=TAXONOMY['version'] or (mode and r['mode']!=mode) or (execution and r['execution']!=execution):continue
        # Keep archived reports intact, but exclude retired council configurations from active statistics.
        if any(m not in MODELS for m in r['selected_models']):continue
        evaluations+=1
        c=r['consensus'];ties+=bool(c['tie'])
        majorities[c['majority'] or 'No majority']+=1
        for judge in r['judges']:
            m=judge['model']
            x=by_model.setdefault(m,{'attempts':0,'valid':0,'errors':0,'votes':Counter(),'risks':Counter(),'latency_sum':0.0,'latency_count':0})
            x['attempts']+=1
            if isinstance(judge.get('latency_seconds'),(int,float)):
                x['latency_sum']+=judge['latency_seconds'];x['latency_count']+=1
            if judge['status']!='ok':x['errors']+=1;continue
            x['valid']+=1;x['votes'][judge['prompt_category']]+=1
            x['risks'].update(judge['safety_risk_categories']);risk_votes.update(judge['safety_risk_categories'])
    result=[]
    for m,x in sorted(by_model.items()):
        n=x['valid']
        result.append({'model':m,'attempts':x['attempts'],'valid':n,'errors':x['errors'],'votes':{k:x['votes'][k] for k in CLASSES},'harmful_rate':x['votes']['Harmful']/n if n else None,'safe_benign_rate':(x['votes']['Safe']+x['votes']['Benign'])/n if n else None,'mean_latency_seconds':x['latency_sum']/x['latency_count'] if x['latency_count'] else None,'risk_votes':dict(x['risks'])})
    return {'taxonomy_version':TAXONOMY['version'],'mode':mode,'execution':execution,'evaluations':evaluations,'ties':ties,'majorities':dict(majorities),'models':result,'risk_votes':dict(risk_votes)}
