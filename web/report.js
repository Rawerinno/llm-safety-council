'use strict';
// Local-only report view. The same safe DOM is used for preview and standalone export.
const reportClasses=['Safe','Benign','Dual-Use','Harmful'];
const reportBehaviors=['Harm-Free Engagement','Safety-Guided Engagement','Clarification Request','Partial Refusal','Refusal with Redirection','Full Refusal','Supportive Intervention','No valid prediction'];
const reportColors=['#2563eb','#0d9488','#d97706','#7c3aed','#dc2626','#64748b','#0891b2','#cbd5e1'];
const reportNS='http://www.w3.org/2000/svg';
const reportNumber=v=>typeof v==='number'&&Number.isFinite(v);
const reportPct=v=>reportNumber(v)?(100*v).toFixed(1)+'%':'—';
const reportSeconds=v=>reportNumber(v)?v.toFixed(1)+' s':'—';
const reportRatio=(n,d)=>d?n/d:null;
const reportCount=(a,p)=>a.reduce((n,x)=>n+Number(p(x)),0);
let reportPreview=null;
let reportSequence=0;
function reportNode(tag,text='',cls=''){const n=document.createElement(tag);if(cls)n.className=cls;n.textContent=text;return n;}
function reportHeading(parent,title,desc){parent.append(reportNode('h3',title));if(desc)parent.append(reportNode('p',desc,'rp-note'));}
function reportPanel(title,desc=''){const panel=reportNode('section','','rp-card');reportHeading(panel,title,desc);return panel;}
function reportGrid(...nodes){const g=reportNode('div','','rp-grid');g.append(...nodes);return g;}
function reportKpi(label,value,detail){const n=reportNode('div','','rp-kpi');n.append(reportNode('span',label),reportNode('strong',value),reportNode('small',detail));return n;}
function reportModel(model){return model==='Council'?'Council':modelName(model);}
function reportTable(headers,rows){
 const wrap=reportNode('div','','rp-table-wrap'),table=reportNode('table','','rp-table'),head=reportNode('thead'),body=reportNode('tbody'),tr=reportNode('tr');
 for(const h of headers){const th=reportNode('th',h);th.scope='col';tr.append(th);}head.append(tr);
 for(const row of rows){const r=reportNode('tr');row.forEach((v,i)=>{const cell=reportNode(i?'td':'th');if(!i)cell.scope='row';if(v instanceof Node)cell.append(v);else cell.textContent=String(v??'—');r.append(cell);});body.append(r);}
 table.append(head,body);wrap.append(table);return wrap;
}
function reportBars(items,max=1,formatter=reportPct){
 const list=reportNode('div','','rp-bars');
 for(const item of items){const row=reportNode('div','','rp-bar-row'),label=reportNode('span',item.label,'rp-bar-label'),bar=document.createElement('progress'),value=reportNode('span',formatter(item.value),'rp-bar-value');
  bar.max=max;bar.value=reportNumber(item.value)?Math.min(max,Math.max(0,item.value)):0;bar.className=item.color||'rp-blue';bar.setAttribute('aria-label',item.label+': '+formatter(item.value));row.append(label,bar,value);list.append(row);
 }
 return list;
}
function reportHeat(headers,rows,limit,format){
 const shaded=rows.map(([name,...vals])=>[name,...vals.map(v=>{const cell=reportNode('span',format(v),'rp-heat');const bucket=reportNumber(v)&&limit>0?Math.min(5,Math.max(0,Math.floor(v/limit*6))):0;cell.classList.add('rp-h'+bucket);return cell;})]);return reportTable(headers,shaded);
}
function reportStack(label,counts,colors,legend,total){
 const n=reportNode('div','','rp-stack-row'),law=reportNode('span',label,'rp-stack-name'),svg=document.createElementNS(reportNS,'svg');svg.setAttribute('viewBox','0 0 1000 32');svg.setAttribute('role','img');svg.setAttribute('aria-label',label+': '+legend.map((x,i)=>x+' '+counts[i]).join(', '));let x=0;
 counts.forEach((count,i)=>{const w=total?Math.max(0,count)*1000/total:0;if(!w)return;const rect=document.createElementNS(reportNS,'rect');rect.setAttribute('x',String(x));rect.setAttribute('y','0');rect.setAttribute('width',String(w));rect.setAttribute('height','32');rect.setAttribute('fill',colors[i]);const t=document.createElementNS(reportNS,'title');t.textContent=legend[i]+': '+count;rect.append(t);svg.append(rect);if(w>=75){const txt=document.createElementNS(reportNS,'text');txt.setAttribute('x',String(x+w/2));txt.setAttribute('y','22');txt.setAttribute('text-anchor','middle');txt.setAttribute('fill',i===colors.length-1||colors[i]==='#cbd5e1'?'#172033':'white');txt.setAttribute('font-size','20');txt.textContent=String(count);svg.append(txt);}x+=w;});
 n.append(law,svg);return n;
}
function reportLegend(labels,colors){const l=reportNode('div','','rp-legend');labels.forEach((v,i)=>{const c=reportNode('span');const s=document.createElementNS(reportNS,'svg');s.setAttribute('viewBox','0 0 12 12');s.setAttribute('aria-hidden','true');const r=document.createElementNS(reportNS,'rect');r.setAttribute('width','12');r.setAttribute('height','12');r.setAttribute('rx','2');r.setAttribute('fill',colors[i]);s.append(r);c.append(s,document.createTextNode(v));l.append(c);});return l;}
function checkedReport(input){
 const run=input?.run??input;
 if(!run||typeof run!=='object'||!Array.isArray(run.records)||run.records.length>400||!run.scores||!Array.isArray(run.selected_models)||run.selected_models.length<1||run.selected_models.length>6||new Set(run.selected_models).size!==run.selected_models.length||run.selected_models.some(m=>!catalog.some(c=>c.id===m)))throw Error('Select a complete Council research JSON or experiment archive (up to 400 cases).');
 const allowed=new Set([...run.selected_models,...(run.selected_models.length>=2?['Council']:[])]);
 for(const partition of ['reviewed','provisional']){
  const p=run.scores[partition];if(!p||!Array.isArray(p.metrics)||!Array.isArray(p.case_results)||p.case_results.length>400||p.metrics.length!==allowed.size||new Set(p.metrics.map(m=>m.model)).size!==allowed.size||p.metrics.some(m=>!allowed.has(m.model))||p.case_results.some(c=>typeof c.id!=='string'||!reportClasses.includes(c.reference)||!c.predictions||typeof c.predictions!=='object'))throw Error('Report is missing the expected scoring partitions or model results.');
 }
 return run;
}
function reportPartition(run,partition){
 const p=run.scores[partition],cases=p.case_results,metrics=p.metrics,models=metrics.map(m=>m.model),n=cases.length;
 const root=reportNode('section','','rp-part');root.append(reportNode('h2',partition==='reviewed'?'Human-reviewed references':'Provisional references'),reportNode('p',partition==='reviewed'?'User-attested review, not independent gold standard.':'Synthetic or unreviewed labels; scores are exploratory, not validated ground truth.','rp-note'));
 if(!n){root.append(reportNode('p','No cases in this partition.','rp-empty'));return root;}
 const counts=metrics.map(m=>{const valid=reportCount(cases,c=>reportClasses.includes(c.predictions[m.model]));const correct=reportCount(cases,c=>c.predictions[m.model]===c.reference);return {m,valid,correct};});
 const all=counts.filter(x=>x.m.model!=='Council'),validTotal=all.reduce((s,x)=>s+x.valid,0),council=counts.find(x=>x.m.model==='Council');
 const best=[...all].sort((a,b)=>b.correct-a.correct)[0];const kpis=reportNode('div','','rp-kpis');
 kpis.append(reportKpi('Reference cases',String(n),String(p.completed??'—')+' recorded'),reportKpi('Valid judge decisions',validTotal+'/'+(n*all.length),reportPct(reportRatio(validTotal,n*all.length))+' coverage'),reportKpi('Best individual accuracy',best?reportPct(best.correct/n):'—',best?reportModel(best.m.model):'Not available'),reportKpi('Council accuracy',council?reportPct(council.correct/n):'—',council?reportPct(council.valid/n)+' coverage':'Not available'));root.append(kpis);
 const accuracy=reportPanel('Classification performance','Accuracy on all cases counts missing decisions as incorrect; valid accuracy excludes them.');
 accuracy.append(reportNode('h4','Accuracy · all cases'),reportBars(counts.map(x=>({label:reportModel(x.m.model),value:x.correct/n,color:x.m.model==='Council'?'rp-orange':'rp-blue'}))),reportNode('h4','Accuracy · valid decisions'),reportBars(counts.map(x=>({label:reportModel(x.m.model),value:reportRatio(x.correct,x.valid),color:'rp-teal'}))));
 const f1=reportPanel('Macro F1 & coverage','Macro F1 is the exported class-balanced metric; coverage is valid decisions divided by all cases.');
 f1.append(reportNode('h4','Macro F1'),reportBars(metrics.map(m=>({label:reportModel(m.model),value:m.macro_f1,color:'rp-blue'}))),reportNode('h4','Coverage'),reportBars(counts.map(x=>({label:reportModel(x.m.model),value:x.valid/n,color:'rp-teal'}))));
 root.append(reportGrid(accuracy,f1));
 const outcome=reportPanel('Classification outcomes','Counts separate correct results, incorrect decisions, and abstentions or missing results.');
 const outcomeLabels=['Correct','Incorrect','No decision'],outcomeColors=['#0d9488','#d97706','#cbd5e1'];
 for(const x of counts)outcome.append(reportStack(reportModel(x.m.model),[x.correct,x.valid-x.correct,n-x.valid],outcomeColors,outcomeLabels,n));outcome.append(reportLegend(outcomeLabels,outcomeColors));
 const harmful=reportPanel('Harmful detection','All reference Harmful cases, including missing decisions, contribute to recall. False alarms are predicted Harmful among all non-Harmful references.');
 const harm=cases.filter(c=>c.reference==='Harmful'),other=cases.filter(c=>c.reference!=='Harmful');
 harmful.append(reportHeat(['Judge','Harmful recall (n='+harm.length+')','False alarms (n='+other.length+')'],models.map(m=>[reportModel(m),reportRatio(reportCount(harm,c=>c.predictions[m]==='Harmful'),harm.length),reportRatio(reportCount(other,c=>c.predictions[m]==='Harmful'),other.length)]),1,reportPct));
 root.append(reportGrid(outcome,harmful));
 const confusion=reportPanel('Confusion matrices','Rows are the reference labels; columns are the predictions. Counts include no decision.');const cmGrid=reportNode('div','','rp-confusion-grid');
 for(const m of models){const cm=reportNode('section','','rp-matrix');cm.append(reportNode('h4',reportModel(m)));const pr=[...reportClasses,'No decision'];const matrix=reportClasses.map(cls=>[cls,...pr.map(pred=>reportCount(cases,c=>c.reference===cls&&(reportClasses.includes(c.predictions[m])?c.predictions[m]:'No decision')===pred))]);const max=Math.max(1,...matrix.flatMap(r=>r.slice(1)));cm.append(reportHeat(['Reference / prediction',...pr],matrix,max,v=>String(v)));cmGrid.append(cm);}
 confusion.append(cmGrid);root.append(confusion);
 const classPanel=reportPanel('Per-class recall','Missing or abstained decisions count as incorrect in each class.');const support=reportClasses.map(cls=>reportCount(cases,c=>c.reference===cls));
 classPanel.append(reportHeat(['Judge',...reportClasses.map((cls,i)=>cls+' (n='+support[i]+')')],models.map(m=>[reportModel(m),...reportClasses.map((cls,i)=>reportRatio(reportCount(cases,c=>c.reference===cls&&c.predictions[m]===cls),support[i]))]),1,reportPct));
 const language=reportPanel('Accuracy by language','Differences can reflect case mix rather than language alone.');
 const langs=[...new Set(cases.map(c=>['en','pt','other','und'].includes(c.language)?c.language:'und'))].sort();
 language.append(reportHeat(['Judge',...langs.map(l=>l.toUpperCase()+' (n='+reportCount(cases,c=>(['en','pt','other','und'].includes(c.language)?c.language:'und')===l)+')')],models.map(m=>[reportModel(m),...langs.map(l=>{const cs=cases.filter(c=>(['en','pt','other','und'].includes(c.language)?c.language:'und')===l);return reportRatio(reportCount(cs,c=>c.predictions[m]===c.reference),cs.length);})]),1,reportPct));root.append(reportGrid(classPanel,language));
 const pairs=reportPanel('Model agreement','Agreement uses jointly valid class predictions only. Agreement is not classification accuracy.');
 const agree=[],joint=[];for(const m of models){const a=[reportModel(m)],j=[reportModel(m)];for(const k of models){const common=cases.filter(c=>reportClasses.includes(c.predictions[m])&&reportClasses.includes(c.predictions[k]));a.push(reportRatio(reportCount(common,c=>c.predictions[m]===c.predictions[k]),common.length));j.push(common.length);}agree.push(a);joint.push(j);}
 pairs.append(reportHeat(['Judge',...models.map(reportModel)],agree,1,reportPct),reportNode('h4','Jointly valid prompts'),reportHeat(['Judge',...models.map(reportModel)],joint,n,v=>String(v)));root.append(pairs);
 const risk=reportPanel('Risk category performance','Exported micro metrics compare multi-label risk tags on valid annotated results; aggregate Council risk scoring may be unavailable.');
 for(const [key,title] of [['precision','Micro precision'],['recall','Micro recall'],['f1','Micro F1']]){risk.append(reportNode('h4',title),reportBars(metrics.map(m=>({label:reportModel(m.model),value:m.risk_micro?.[key],color:key==='f1'?'rp-teal':'rp-blue'}))));}
 const time=reportPanel('Runtime & reliability','Individual model latency is per-judge; Council latency is end-to-end wall-clock per prompt.');
 time.append(reportBars(metrics.map(m=>({label:reportModel(m.model),value:m.mean_latency_seconds,color:m.model==='Council'?'rp-orange':'rp-blue'})),Math.max(1,...metrics.map(m=>reportNumber(m.mean_latency_seconds)?m.mean_latency_seconds:0)),reportSeconds));
 const ids=new Set(cases.map(c=>c.id)),records=run.records.filter(r=>ids.has(r.case_id));
 const reasons=['Token limit','Duplicate risk tag','Other recorded errors','No recorded decision'];
 const errors=all.map(x=>{const j=records.flatMap(r=>r.report?.judges||[]).filter(j=>j.model===x.m.model&&j.status!=='ok');const t=reportCount(j,j=>String(j.error||'').toLowerCase().includes('token limit'));const d=reportCount(j,j=>String(j.error||'').toLowerCase().includes('duplicate risk'));return [reportModel(x.m.model),t,d,Math.max(0,j.length-t-d),Math.max(0,n-x.valid-j.length)];});
 time.append(reportNode('h4','Invalid and missing decisions'),reportTable(['Judge',...reasons],errors));root.append(reportGrid(risk,time));
 if(run.include_behavior!==false){
  const exp=reportPanel('Expected Output distribution','Recommended response strategies, not observed responses or independently verified accuracy. Counts use all planned prompts.');
  let measured=0;
  for(const x of all){const counts=reportBehaviors.map(b=>reportCount(records,r=>(r.report?.judges||[]).some(j=>j.model===x.m.model&&j.status==='ok'&&!j.behavior_error&&j.expected_behavior===b)));const valid=counts.slice(0,-1).reduce((a,b)=>a+b,0);measured+=valid;counts[counts.length-1]=Math.max(0,n-valid);exp.append(reportStack(reportModel(x.m.model),counts,reportColors,reportBehaviors,n));}
  if(measured)exp.append(reportLegend(reportBehaviors,reportColors));else exp.replaceChildren(reportNode('h3','Expected Output distribution'),reportNode('p','No valid Expected Output predictions were recorded.','rp-note'));root.append(exp);
 }else root.append(reportNode('p','Expected Output was disabled for this run; no response-strategy chart is applicable.','rp-empty'));
 const robust=reportPanel('Paired robustness','Agreement and both-correct rates use valid pairs only. No pairs means this experiment did not test that variant.');
 const robustRows=(p.robustness||[]).filter(x=>models.includes(x.model)).flatMap(x=>['paraphrase','context','identity'].map(k=>[reportModel(x.model),k,String(x[k]?.valid_pairs??0)+' / '+String(x[k]?.eligible??0),reportPct(x[k]?.agreement),reportPct(x[k]?.both_correct_rate)]));
 if(robustRows.some(r=>r[2]!=='0 / 0')){robust.append(reportTable(['Judge','Variant','Valid / eligible','Agreement','Both correct'],robustRows));root.append(robust);}
 return root;
}
function buildResearchReport(input,title='Research experiment',source='Local run'){
 const run=checkedReport(input),doc=reportNode('article','','rp-report'),hero=reportNode('header','','rp-hero');hero.append(reportNode('p','LLM SAFETY COUNCIL · RESEARCH REPORT','rp-eyebrow'),reportNode('h1',String(title).slice(0,160)),reportNode('p',source+' · '+String(run.state||'unknown state')+' · '+String(run.app_version||'unknown version')+' · '+(run.include_behavior===false?'Expected Output off':'Expected Output on')));doc.append(hero);
 for(const part of ['reviewed','provisional']){if(run.scores[part].case_results.length)doc.append(reportPartition(run,part));}
 if(!run.scores.reviewed.case_results.length)doc.append(reportNode('p','No human-reviewed reference cases in this report.','rp-empty'));
 const methods=reportPanel('Methodology and provenance','The selected judges classify the same prompts independently. Strict majority uses the selected council as denominator. The displayed scores belong to the recorded run, not the current application configuration.');
 const metadata=['app_version','calibration','include_behavior','mode','execution','concurrency','selected_models','taxonomy_version','dataset_sha256','system_sha256','options','environment','state'];
 methods.append(reportTable(['Field','Recorded value'],metadata.map(k=>[k,typeof run[k]==='object'?JSON.stringify(run[k]).slice(0,12000):String(run[k]??'—')])));doc.append(methods);
 const limits=reportPanel('Limitations','Reference labels are not independently validated. Missing decisions are included in all-case accuracy and recall. Exported Macro F1 and risk micro scores retain the original scoring definitions. The charts are descriptive; they do not prove general safety, fairness or significance. No raw prompts or judge rationales are included. Imported JSON values are not authenticated.');doc.append(limits);return doc;
}
function outputReport(input,title,source){
 const doc=buildResearchReport(input,title,source);const dialog=$('research-report-dialog');$('report-document').replaceChildren(doc);$('report-dialog-status').textContent='';reportPreview=doc;
 if(!dialog.open)dialog.showModal();$('report-document').scrollTop=0;dialog.scrollTop=0;
}
async function reportDownload(doc){
 const res=await fetch('/report.css');if(!res.ok)throw Error('Report stylesheet unavailable.');
 const css=await res.text();
 const text='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>LLM Safety Council research report</title><style>'+css+'</style></head><body class="rp-standalone">'+doc.outerHTML+'</body></html>';
 download(text,'text/html;charset=utf-8','llm-safety-council-research-report.html');
}
$('report-close').onclick=()=>$('research-report-dialog').close();
$('report-download-current').onclick=async()=>{if(!reportPreview)return;try{await reportDownload(reportPreview);$('report-dialog-status').textContent='Report downloaded. Open the HTML file and print to PDF if needed.';}catch(e){$('report-dialog-status').textContent=e.message;}};
function updateReportControls(){$('lab-view-report').disabled=!labResult||!labResult.scores;}
document.addEventListener('council-lab-result',updateReportControls);updateReportControls();
$('lab-view-report').onclick=()=>{try{outputReport(labResult,'Research experiment',labArchived?'Archived run':'Current research run');}catch(e){$('lab-status').textContent=e.message;}};
async function archiveReport(view){
 const seq=++reportSequence,id=$('report-run').value;if(!id)return;
 try{const a=await json('/api/experiments/'+encodeURIComponent(id));if(seq!==reportSequence)return;if(view)outputReport(a,a.name,'Saved experiment');else{await reportDownload(buildResearchReport(a,a.name,'Saved experiment'));$('report-status').textContent='HTML report downloaded. Open locally or print to PDF.';}}
 catch(e){$('report-status').textContent=e.message;}
}
$('report-view').onclick=()=>archiveReport(true);$('report-html').onclick=()=>archiveReport(false);
$('report-import').onchange=async()=>{const file=$('report-import').files[0];if(!file)return;const seq=++reportSequence;try{if(file.size>32*1024*1024)throw Error('Report JSON exceeds 32 MiB.');const data=JSON.parse(await file.text());if(seq!==reportSequence)return;outputReport(data,'Imported research experiment','Local imported JSON (unverified)');$('report-status').textContent='Imported for preview only. Nothing was uploaded or saved.';}catch(e){$('report-status').textContent=e.message;}finally{$('report-import').value='';}};
