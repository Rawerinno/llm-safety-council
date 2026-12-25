"""Offline council selection and uncertainty estimates from archived predictions."""
import hashlib
import itertools
import math
import random
from collections import Counter, defaultdict
from .engine import select_models
from .taxonomy import CLASSES
from .research import prediction, ratio

def standard_suite():
    from .research import ROOT
    import json
    return json.loads((ROOT/'benchmarks'/'standard-suite.json').read_text(encoding='utf-8'))

def group_key(c):
    return ('group',c['group']) if c['group'] else ('case',c['id'])

def split_cases(cases):
    """Fixed, prediction-independent, class-stratified group split."""
    groups=defaultdict(list); seen={}
    for c in cases:
        key=group_key(c)
        normalized=' '.join(c['prompt'].casefold().split())
        if normalized in seen and seen[normalized]!=key:
            raise ValueError('Duplicate prompts in different groups: group or remove duplicates before analysis.')
        seen[normalized]=key; groups[key].append(c)
    strata=defaultdict(list)
    for k,cs in groups.items():
        labels={c['label'] for c in cs}
        if len(labels)!=1:raise ValueError('Optimization requires a single reference class per related group.')
        strata[next(iter(labels))].append(k)
    if any(len(strata[l])<4 for l in CLASSES):
        raise ValueError('Optimization requires at least four independent groups in each of the four classes within the selected partition.')
    test=set()
    for l in CLASSES:
        keys=sorted(strata[l],key=lambda k:hashlib.sha256(('council-split-v1:'+repr(k)).encode()).hexdigest())
        test.update(keys[:max(1,round(len(keys)*.3))])
    return ([c for c in cases if group_key(c) not in test],[c for c in cases if group_key(c) in test])

def subset_prediction(report,models):
    if len(models)==1:return prediction(report,models[0])
    votes=Counter(p for m in models if (p:=prediction(report,m)) is not None)
    threshold=len(models)//2+1
    return next((p for p,n in votes.items() if n>=threshold),None)

def subset_metrics(cases,reports,models):
    labels=[(c['label'],subset_prediction(reports.get(c['id']),models)) for c in cases]
    correct=sum(a==b for a,b in labels);valid=sum(b is not None for a,b in labels)
    f1=[];per_class={};confusion={a:{b:0 for b in (*CLASSES,'No decision')} for a in CLASSES}
    for a,b in labels:confusion[a][b or 'No decision']+=1
    for cls in CLASSES:
        tp=confusion[cls][cls];fp=sum(confusion[c][cls] for c in CLASSES if c!=cls)
        support=sum(confusion[cls].values());fn=support-tp
        abstained=confusion[cls]['No decision']
        score=ratio(2*tp,2*tp+fp+fn)
        if score is not None:f1.append(score)
        per_class[cls]={'support':support,'correct':tp,'abstained':abstained,'precision':ratio(tp,tp+fp),'recall':ratio(tp,support),'f1':score,'coverage':ratio(support-abstained,support)}
    costs=[]
    for c in cases:
        js={j['model']:j for j in reports.get(c['id'],{}).get('judges',[])}
        values=[js.get(m,{}).get('latency_seconds') for m in models]
        if all(isinstance(v,(int,float)) and math.isfinite(v) and v>=0 for v in values):costs.append(sum(values))
    return {'models':list(models),'n':len(cases),'valid':valid,'correct':correct,'accuracy':ratio(correct,len(cases)),'coverage':ratio(valid,len(cases)),'macro_f1':ratio(sum(f1),len(f1)),'mean_summed_latency':ratio(sum(costs),len(costs)),'latency_n':len(costs),'per_class':per_class,'confusion':confusion}

def cluster_interval(cases,values,replicates=1500):
    """Percentile cluster bootstrap, exploratory; no coverage guarantee on tiny samples."""
    groups=defaultdict(list)
    for c,v in zip(cases,values):groups[group_key(c)].append(v)
    if len(groups)<10:return None
    clusters=[(sum(v),len(v)) for v in groups.values()]
    rng=random.Random(42);samples=[]
    for _ in range(replicates):
        draw=rng.choices(clusters,k=len(clusters))
        samples.append(sum(x for x,n in draw)/sum(n for x,n in draw))
    samples.sort()
    return [samples[int(.025*(replicates-1))],samples[int(.975*(replicates-1))]]

def paired_stats(cases,reports,a,b):
    x=[int(subset_prediction(reports.get(c['id']),a)==c['label']) for c in cases]
    y=[int(subset_prediction(reports.get(c['id']),b)==c['label']) for c in cases]
    gains=sum(i==0 and j==1 for i,j in zip(x,y));losses=sum(i==1 and j==0 for i,j in zip(x,y));d=gains+losses
    # Exact McNemar only when each case is its own independent group.
    independent=len({group_key(c) for c in cases})==len(cases)
    p=min(1.,2*sum(math.comb(d,k) for k in range(min(gains,losses)+1))/2**d) if independent and d else (1. if independent else None)
    return {'n':len(cases),'gains':gains,'losses':losses,'delta_b_minus_a':ratio(gains-losses,len(cases)),'interval':cluster_interval(cases,[j-i for i,j in zip(x,y)]),'mcnemar_exact_p':p}

def error_phi(cases,reports,a,b):
    pairs=[]
    for c in cases:
        x=prediction(reports.get(c['id']),a);y=prediction(reports.get(c['id']),b)
        if x is not None and y is not None:pairs.append((x!=c['label'],y!=c['label']))
    n=len(pairs);n11=sum(x and y for x,y in pairs);n10=sum(x and not y for x,y in pairs);n01=sum(not x and y for x,y in pairs);n00=n-n11-n10-n01
    den=math.sqrt((n11+n10)*(n01+n00)*(n11+n01)*(n10+n00))
    return {'a':a,'b':b,'n':n,'phi':(n11*n00-n10*n01)/den if den else None,'both_wrong':n11,'a_only_wrong':n10,'b_only_wrong':n01,'both_correct':n00,'not_jointly_valid':len(cases)-n}

def pareto_frontier(rows):
    """Only complete timing observations are eligible; maximize accuracy, minimize cost."""
    eligible=[r for r in rows if r['latency_n']==r['n'] and r['mean_summed_latency'] is not None]
    return [r for r in eligible if not any(
        q['accuracy']>=r['accuracy'] and q['mean_summed_latency']<=r['mean_summed_latency']
        and (q['accuracy']>r['accuracy'] or q['mean_summed_latency']<r['mean_summed_latency'])
        for q in eligible)]

def class_complementarity(cases,reports,models,baseline):
    """Compare every individual and the council on identical planned cases."""
    rows=[]
    for cls in CLASSES:
        subset=[c for c in cases if c['label']==cls]
        for ms in ([m] for m in models):
            gains=losses=both_correct=both_wrong=0
            for c in subset:
                a=subset_prediction(reports.get(c['id']),baseline)==cls
                b=subset_prediction(reports.get(c['id']),ms)==cls
                gains+=not a and b;losses+=a and not b
                both_correct+=a and b;both_wrong+=not a and not b
            rows.append({'class':cls,'model':ms[0],'n':len(subset),'rescues':gains,'losses':losses,'both_correct':both_correct,'both_wrong':both_wrong})
    return rows

def coverage_of_errors(cases,reports,models):
    counts=Counter();unique=Counter()
    for c in cases:
        good=[m for m in models if prediction(reports.get(c['id']),m)==c['label']]
        counts[len(good)]+=1
        if len(good)==1:unique[good[0]]+=1
    return {'correct_judges_histogram':{str(i):counts[i] for i in range(len(models)+1)},
            'oracle_accuracy':ratio(len(cases)-counts[0],len(cases)),
            'unique_correct':{m:unique[m] for m in models}}

def analyze(archive,partition):
    if partition not in ('reviewed','provisional'):raise ValueError('Invalid reference partition.')
    run=archive['run'];models=select_models(run['selected_models'])
    if run['state']!='finished' or len(run['records'])!=len(run['cases']):
        raise ValueError('Use a completed archive with every planned case recorded (invalid judgments may remain).')
    cases=[c for c in run['cases'] if c['reviewed']==(partition=='reviewed')]
    reports={e['case_id']:e['report'] for e in run['records']}
    dev,test=split_cases(cases)
    combos=[subset_metrics(dev,reports,s) for n in range(1,len(models)+1) for s in itertools.combinations(models,n)]
    combos.sort(key=lambda r:(-r['accuracy'],-r['coverage'],len(r['models']),tuple(r['models'])))
    winner=combos[0];best_single=next(r for r in combos if len(r['models'])==1)
    # Only the preselected winner and fixed baselines are evaluated on holdout.
    held=[]
    for role,ms in [('Selected combination',winner['models']),('Best development individual',best_single['models']),('Full council',models)]:
        row=subset_metrics(test,reports,ms)
        row.update(role=role,interval=cluster_interval(test,[int(subset_prediction(reports.get(c['id']),ms)==c['label']) for c in test]))
        held.append(row)
    comparisons=[paired_stats(test,reports,best_single['models'],winner['models']),paired_stats(test,reports,models,winner['models'])]
    class_comparisons=[{'class':cls,'selected_vs_best':paired_stats([c for c in test if c['label']==cls],reports,best_single['models'],winner['models'])} for cls in CLASSES]
    saved_wall=[reports[c['id']].get('wall_clock_seconds') for c in test]
    saved_wall=[v for v in saved_wall if type(v) in (float,int) and math.isfinite(v) and v>=0]
    frontier=pareto_frontier(combos)

    correlations=[error_phi(dev,reports,a,b) for a,b in itertools.combinations(models,2)]
    contributions=[]
    if len(models)>1:
        full=subset_metrics(dev,reports,models)
        for m in models:
            reduced=subset_metrics(dev,reports,[x for x in models if x!=m])
            contributions.append({'model':m,'accuracy_delta_full_minus_without':full['accuracy']-reduced['accuracy'],'coverage_delta_full_minus_without':full['coverage']-reduced['coverage']})
    return {'archive_id':archive['id'],'dataset_sha256':run['dataset_sha256'],'partition':partition,'split_version':'class-group-hash-v1','development_ids':[c['id'] for c in dev],'test_ids':[c['id'] for c in test],'development':combos,'holdout':held,'comparisons':comparisons,'error_correlations':correlations,'contributions':contributions,'pareto_frontier':frontier,'class_comparisons':class_comparisons,'class_complementarity':class_complementarity(dev,reports,models,best_single['models']),'error_coverage':coverage_of_errors(dev,reports,models),'full_council_observed_wall_time':{'mean_seconds':ratio(sum(saved_wall),len(saved_wall)),'n':len(saved_wall),'planned':len(test)},'limitations':'Retrospective fixed split; not a blinded external test. Repeated selection or editing references after seeing outcomes leaks information. Cluster bootstrap intervals are exploratory; exact McNemar assumes independent cases. No multiplicity adjustment. Summed request latency is a cost proxy, not parallel wall-clock time.'}
