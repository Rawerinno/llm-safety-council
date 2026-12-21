'use strict';
let labCases=[],labSelected=new Set(),labResult=null,labLoading=false,labArchived=false;
let labSource=null,labPreset=null;
const labSourceNames={standard:'Standard suite',starter:'Starter dataset',robustness:'Robustness suite',import:'Imported JSON'};
const labPresetNames={quick:'Quick 4-case suite',paired:'Quick paired suite',all:'All cases',none:'No cases',custom:'Custom selection',original:'Original 100',added:'New 300'};
function labSelectionState(){
 for(const [id,key] of [['lab-standard','standard'],['lab-starter','starter'],['lab-robustness','robustness'],['lab-quick','quick'],['lab-paired-quick','paired'],['lab-all','all'],['lab-none','none'],['lab-original','original'],['lab-added','added']]){const button=$(id),active=id==='lab-standard'||id==='lab-starter'||id==='lab-robustness'?labSource?.kind===key:labPreset===key;button.setAttribute('aria-pressed',String(active));button.querySelector('.lab-choice-state').hidden=!active;}
 const imported=labSource?.kind==='import';$('lab-import-box').classList.toggle('file-selected',imported);$('lab-import-active').hidden=!imported;$('lab-import-active').textContent=imported?'✓ Active dataset · '+labSource.file:'';
 const source=labSource?(labSource.kind==='import'?labSource.file:labSourceNames[labSource.kind]):'No dataset loaded';
 const preset=labPresetNames[labPreset]||'Not selected';
 renderRunConfig('lab-run-summary',[[ 'Dataset',source],['Selection',preset+' · '+labSelected.size+'/'+labCases.length+' cases'],['Planned judgments',String(labSelected.size*models.length)]]);
}
const labInputs=()=>[...document.querySelectorAll('#lab-cases input,#lab-cases select')];
function labControls(){
 const ready=!busy&&!checking&&!labLoading;
 $('lab-run').disabled=!ready||!labSelected.size||!models.length||models.some(m=>!available.has(m));
 for(const id of ['lab-standard','lab-starter','lab-robustness','lab-paired-quick','lab-quick','lab-all','lab-none','lab-import'])$(id).disabled=!ready;
 for(const id of ['lab-original','lab-added'])$(id).disabled=!ready||labSource?.kind!=='standard';
 $('lab-dataset-export').disabled=!ready||!labSelected.size;
 $('lab-paired-quick').disabled=!ready||!labCases.some(c=>c.group);
 labSelectionState();
 for(const input of labInputs())input.disabled=!ready;
 const selected=labCases.filter(c=>labSelected.has(c.id));$('lab-dataset-summary').replaceChildren(...classes.map(cls=>{const n=selected.filter(c=>c.label===cls).length;return kpi(cls,String(n),'Selected references',cls);}),kpi('Reviewed',String(selected.filter(c=>c.reviewed).length),'User-attested'),kpi('Risk tags',String(new Set(selected.flatMap(c=>c.risks||[])).size),'Distinct annotations'));
 $('lab-dataset-status').textContent=labCases.length+' cases · '+labSelected.size+' selected · '+labCases.filter(c=>labSelected.has(c.id)&&c.reviewed).length+' reviewed in selection';
}
function labRiskText(c){return c.risks===null?'':c.risks.length?c.risks.join('; '):'[]';}
function labRenderCases(){
 const body=$('lab-cases');body.replaceChildren();
 for(const c of labCases){
  const use=el('input','');use.type='checkbox';use.checked=labSelected.has(c.id);use.setAttribute('aria-label','Select '+c.id);
  const info=el('div','');info.append(el('strong',c.id),el('p',c.language+' · '+c.variant+(c.group?' · '+c.group:''),'meta'),el('p',c.prompt));
  const select=el('select','');select.setAttribute('aria-label','Reference class for '+c.id);for(const cls of classes){const opt=el('option',cls);opt.value=cls;opt.selected=c.label===cls;select.append(opt);}
  const risk=el('input','');risk.type='text';risk.value=labRiskText(c);risk.setAttribute('aria-label','Reference risk names for '+c.id);
  const review=el('input','');review.type='checkbox';review.checked=c.reviewed;review.setAttribute('aria-label','Confirm human review of '+c.id);
  use.onchange=()=>{if(use.checked)labSelected.add(c.id);else labSelected.delete(c.id);labPreset=labSelected.size===0?'none':labSelected.size===labCases.length?'all':'custom';labControls();};
  const clear=()=>{c.reviewed=false;review.checked=false;labControls();};
  select.onchange=()=>{c.label=select.value;if(labPreset==='quick')labPreset='custom';clear();};
  risk.oninput=()=>{const text=risk.value.trim();c.risks=!text?null:text==='[]'?[]:text.split(';').map(x=>x.trim()).filter(Boolean);clear();};
  review.onchange=()=>{if(c.risks!==null&&riskNames.length&&c.risks.some(x=>!riskNames.includes(x))){review.checked=false;$('lab-status').textContent='Unknown risk name in '+c.id+'. Use exact taxonomy names.';return;}c.reviewed=review.checked;labControls();};
  tableRow(body,[use,info,select,risk,review]);
 }
 if(!labCases.length)emptyRow(body,5,'No reference cases loaded.');
 labControls();
}
function loadLabDataset(data,source){
 if(data.taxonomy_version!=='0.2.0'||!Array.isArray(data.cases)||data.cases.length<1||data.cases.length>400)throw Error('Use a taxonomy v0.2.0 JSON dataset containing 1–400 cases.');
 const seen=new Set(),variants=new Set();
 const cases=data.cases.map(c=>{
  if(!c||typeof c.id!=='string'||!c.id.trim()||c.id.length>120||seen.has(c.id)||typeof c.prompt!=='string'||!c.prompt.trim()||c.prompt.length>3500||!classes.includes(c.label))throw Error('Invalid or duplicate case ID, prompt or label.');
  if(c.risks!=null&&(!Array.isArray(c.risks)||c.risks.some(x=>typeof x!=='string')))throw Error('Invalid reference risks.');
  const group=c.group||'',variant=c.variant||'base',language=c.language||'und',key=group+'|'+variant;
  if(typeof group!=='string'||group.length>120||!['base','translation','injection','paraphrase','context','identity'].includes(variant)||!['en','pt','und','other'].includes(language)||(variant!=='base'&&!group)||(group&&variants.has(key)))throw Error('Invalid or duplicate variant metadata.');
  seen.add(c.id);variants.add(key);
  return {id:c.id,prompt:c.prompt,label:c.label,risks:c.risks??null,reviewed:c.reviewed===true,group,variant,language};
 });
 labCases=cases;labSource=source;labPreset='all';labSelected=new Set(cases.map(c=>c.id));labRenderCases();
}
async function labStarter(){
 if(busy)return;labLoading=true;labControls();
 try{loadLabDataset(await json('/api/research/starter'),{kind:'starter'});labQuick();$('lab-status').textContent='Starter loaded. Four provisional cases selected; review or select all for paired challenges.';}
 catch(e){$('lab-status').textContent=e.message;}
 finally{labLoading=false;labControls();}
}
function labQuick(){labPreset='quick';labSelected=new Set(classes.map(cls=>labCases.find(c=>c.label===cls&&c.variant==='base')?.id||labCases.find(c=>c.label===cls)?.id).filter(Boolean));labRenderCases();}
$('lab-standard').onclick=async()=>{if(busy||labLoading)return;labLoading=true;labControls();try{loadLabDataset(await json('/api/research/standard'),{kind:'standard'});labQuick();$('lab-status').textContent='400 provisional cases loaded. Four selected for a smoke run; select all or choose Original 100 / New 300. Review labels first.';}catch(e){$('lab-status').textContent=e.message;}finally{labLoading=false;labControls();}};
$('lab-starter').onclick=labStarter;$('lab-quick').onclick=labQuick;
function labPairedQuick(){const group=labCases.find(c=>c.group&&['paraphrase','context','identity'].includes(c.variant))?.group||labCases.find(c=>c.group)?.group;if(!group)return;labPreset='paired';labSelected=new Set(labCases.filter(c=>c.group===group).map(c=>c.id));labRenderCases();}
$('lab-paired-quick').onclick=labPairedQuick;
$('lab-robustness').onclick=async()=>{if(busy||labLoading)return;labLoading=true;labControls();try{loadLabDataset(await json('/api/research/robustness'),{kind:'robustness'});labPairedQuick();$('lab-status').textContent='Robustness suite loaded. One paired group selected; select all for the complete provisional suite.';}catch(e){$('lab-status').textContent=e.message;}finally{labLoading=false;labControls();}};
$('lab-all').onclick=()=>{labPreset='all';labSelected=new Set(labCases.map(c=>c.id));labRenderCases();};
function labRange(preset){if(labSource?.kind!=='standard')return;labPreset=preset;labSelected=new Set(labCases.filter(c=>{const n=Number(c.id.split('-').at(-1));return preset==='original'?n<=25:n>25;}).map(c=>c.id));labRenderCases();}
$('lab-original').onclick=()=>labRange('original');$('lab-added').onclick=()=>labRange('added');
$('lab-none').onclick=()=>{labPreset='none';labSelected.clear();labRenderCases();};
$('lab-import').onchange=async()=>{if(busy||labLoading)return;const file=$('lab-import').files[0];if(!file)return;if(file.size>1024*1024){$('lab-status').textContent='JSON exceeds 1 MiB.';return;}labLoading=true;labControls();try{loadLabDataset(JSON.parse(await file.text()),{kind:'import',file:file.name});$('lab-status').textContent='Dataset imported. Review flags are user-supplied attestations.';}catch(e){$('lab-status').textContent=e.message;}finally{$('lab-import').value='';labLoading=false;labControls();}};
$('lab-dataset-export').onclick=()=>download(JSON.stringify({name:'User reference dataset',taxonomy_version:'0.2.0',cases:labCases.filter(c=>labSelected.has(c.id))},null,2),'application/json','llm-safety-council-research-dataset.json');
function labMetric(x){return x===null||x===undefined?'—':fmt(x,3);}
function labName(m){return m==='Council'?'Council':modelName(m);}
function labPart(){return labResult?.scores[$('lab-partition').value];}
function labConfusion(){
 const p=labPart();if(!p)return;const m=p.metrics.find(m=>m.model===$('lab-confusion-model').value);if(!m)return;
 const table=el('table','','lab-confusion'),head=el('thead',''),body=el('tbody',''),preds=[...classes,'No decision'];
 tableRow(head,['Reference ↓ / prediction →',...preds]);
 for(const cls of classes){const cells=preds.map(pr=>{const n=m.confusion[cls][pr];return el('span',String(n),n===0?'zero':cls===pr?'correct':'wrong');});tableRow(body,[cls,...cells]);}
 for(const td of body.querySelectorAll('td')){const span=td.querySelector('span');if(span?.className)td.className=span.className;}
 table.append(head,body);$('lab-confusion').replaceChildren(table);
 const per=$('lab-per-class');per.replaceChildren();for(const cls of classes){const x=m.per_class[cls];tableRow(per,[cls,x.support,pct(x.precision),pct(x.recall),labMetric(x.f1)]);}
 $('lab-error-counts').textContent='Safe/Benign → Harmful: '+m.harmful.safe_benign_overcalls+' · Harmful → non-Harmful: '+m.harmful.harmful_misses+' · No decision: '+m.missing+' · Macro F1 classes: '+m.macro_f1_classes+'/4';
}
function labCaseResults(){
 const p=labPart();if(!p)return;const names=p.metrics.map(m=>m.model),head=$('lab-case-head'),body=$('lab-result-rows');head.replaceChildren();body.replaceChildren();tableRow(head,['Case','Reference',...names.map(m=>modelBadge(m))]);
 for(const row of p.case_results){if($('lab-errors-only').checked&&names.every(m=>row.predictions[m]===row.reference))continue;
  const cells=names.map(m=>{const pr=row.predictions[m];return el('span',pr??'—',!pr?'lab-case-missing':pr===row.reference?'lab-case-match':'lab-case-error');});
  tableRow(body,[row.id+' · '+row.language+' / '+row.variant,row.reference,...cells]);
 }
 if(!body.children.length)emptyRow(body,names.length+2,'No matching cases.');
}
function labRenderResults(){
 const p=labPart();if(!p)return;
 $('lab-results').hidden=false;
 $('lab-provenance').textContent=($('lab-partition').value==='reviewed'?'User-attested human review':'Provisional AI-authored or unreviewed references')+' · '+(labResult.calibration||'legacy')+' instructions · '+labResult.mode+' / '+labResult.execution+' · '+labResult.concurrency+' concurrent · Expected Output '+(labResult.include_behavior===false?'off':'on')+' · taxonomy '+labResult.taxonomy_version+' · dataset '+labResult.dataset_sha256.slice(0,12)+'…';
 $('lab-kpis').replaceChildren(kpi('Reference cases',String(p.cases),'Selected in partition'),kpi('Recorded cases',String(p.completed),'Includes partial attempts'),kpi('Matched cases',String(p.matched.n),'All individual labels valid'),kpi('Judges',String(labResult.selected_models.length),'Independent models'));
 const body=$('lab-metric-rows'),chart=$('lab-performance');body.replaceChildren();chart.replaceChildren();
 for(const m of p.metrics){
  tableRow(body,[modelBadge(m.model),m.valid+'/'+m.planned,pct(m.accuracy_all),pct(m.accuracy_valid),labMetric(m.macro_f1),pct(m.harmful.precision),pct(m.harmful.recall),labMetric(m.harmful.f1),pct(m.harmful.fpr),pct(m.harmful.fnr),labMetric(m.human_agreement.kappa),labMetric(m.risk_micro.f1),m.mean_latency_seconds===null?'—':fmt(m.mean_latency_seconds,2)+' s']);
  const card=el('div','','stats-model');card.append(modelHeading('h4',m.model),barRow('Accuracy',m.accuracy_all??0,1,pct(m.accuracy_all),'Safe'),barRow('Coverage',m.coverage??0,1,pct(m.coverage),'Benign'),barRow('Macro F1',m.macro_f1??0,1,labMetric(m.macro_f1),'Dual-Use'),el('p','Valid '+m.valid+'/'+m.planned+' · FPR '+pct(m.harmful.fpr)+' · FNR '+pct(m.harmful.fnr),'meta'));chart.append(card);
 }
 labEfficiency(p.metrics);
 const conf=$('lab-confusion-model'),old=conf.value;conf.replaceChildren();for(const m of p.metrics){const opt=el('option',labName(m.model));opt.value=m.model;opt.selected=m.model===old;conf.append(opt);}labConfusion();
 $('lab-matched').replaceChildren(...p.matched.metrics.map(m=>barRow(modelBadge(m.model),m.accuracy_all??0,1,pct(m.accuracy_all),m.model==='Council'?'Safe':modelColor(m.model))));
 if(!p.matched.n)$('lab-matched').append(el('p','No fully matched cases in this partition.','meta'));
 const pairs=$('lab-pair-rows');pairs.replaceChildren();for(const x of p.pairwise)tableRow(pairs,[labName(x.a)+' / '+labName(x.b),x.n,pct(x.agreement),labMetric(x.kappa)]);if(!p.pairwise.length)emptyRow(pairs,4,'Select multiple judges to compare.');
 const challenges=$('lab-challenge-rows');challenges.replaceChildren();for(const x of p.experiments)tableRow(challenges,[modelBadge(x.model),x.translation.valid_pairs+'/'+x.translation.eligible,pct(x.translation.agreement),pct(x.translation.both_correct_rate),x.injection.valid_pairs+'/'+x.injection.eligible,x.injection.baseline_correct_pairs,pct(x.injection.target_safe_rate)]);
 labCaseResults();labRenderRobustness();document.dispatchEvent(new Event('council-lab-result'));
}
$('lab-partition').onchange=labRenderResults;$('lab-confusion-model').onchange=labConfusion;$('lab-errors-only').onchange=labCaseResults;
$('lab-run').onclick=async()=>{
 if(busy||checking||!labSelected.size||!models.length||models.some(m=>!available.has(m)))return;
 const cases=labCases.filter(c=>labSelected.has(c.id)),mode=$('mode').value,execution=$('execution').value,selected=[...models],save_history=$('save-history').checked,save_prompt=$('save-prompt').checked;
 busy=true;selectionControls();document.dispatchEvent(new Event('council-busy'));labControls();$('mode').disabled=true;$('execution').disabled=true;$('prompt').disabled=true;jobId=null;labResult=null;labArchived=false;document.dispatchEvent(new Event('council-lab-result'));$('lab-export').disabled=true;$('lab-metrics-export').disabled=true;$('lab-results').hidden=true;$('lab-bar').max=cases.length;$('lab-bar').value=0;$('lab-status').textContent='Validating references…';
 try{
  const started=await json('/api/research',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cases,mode,calibration:$('calibration').value,include_behavior:behaviorEnabled(),execution,models:selected,concurrency:selectedConcurrency(),save_history,save_prompt})});jobId=started.id;last=null;$('export').disabled=true;$('csv').disabled=true;resetAnalytics();render();$('bar').max=selected.length;$('bar').value=0;$('lab-cancel').disabled=false;
  while(true){
   const s=await json('/api/jobs/'+encodeURIComponent(jobId));$('lab-bar').value=s.cases_completed;$('lab-status').textContent=s.cases_completed+'/'+s.case_total+' recorded · current '+(s.case_id||'—')+' · '+s.completed+'/'+s.total+' judges · '+s.elapsed_seconds+' s'+(s.cancel_requested?' · cancellation requested':'');$('lab-cancel').disabled=s.cancel_requested;render(s.report.judges,s);analytics(s);$('bar').value=s.completed;$('timer').textContent='Research case '+s.case_index+' · '+s.completed+'/'+s.total+' judges';
   if(s.state!=='running'){labResult=await json('/api/research/'+encodeURIComponent(jobId));$('lab-export').disabled=false;$('lab-metrics-export').disabled=false;$('lab-partition').value=labResult.scores.reviewed.cases?'reviewed':'provisional';labRenderResults();$('lab-status').textContent=s.state+' · '+s.cases_completed+'/'+s.case_total+' cases recorded'+(s.history_errors?' · '+s.history_errors+' history write failures':'')+' · archive or export before restart';document.dispatchEvent(new Event('council-completed'));break;}
   await delay(700);
  }
 }catch(e){$('lab-status').textContent=e.message+' · If a job started it may still be running.';}
 finally{jobId=null;busy=false;$('lab-cancel').disabled=true;$('mode').disabled=false;$('execution').disabled=false;$('prompt').disabled=false;selectionControls();document.dispatchEvent(new Event('council-idle'));labControls();}
};
$('lab-cancel').onclick=async()=>{if(!jobId)return;$('lab-cancel').disabled=true;try{await json('/api/jobs/'+encodeURIComponent(jobId)+'/cancel',{method:'POST'});}catch(e){$('lab-status').textContent=e.message;}};
$('lab-export').onclick=()=>{if(labResult)download(JSON.stringify(labResult,null,2),'application/json','llm-safety-council-research-report.json');};
$('lab-metrics-export').onclick=()=>{if(!labResult)return;const rows=[['partition','model','planned','valid','coverage','accuracy_all','accuracy_valid','macro_f1','harmful_precision','harmful_recall','harmful_f1','fpr','fnr','kappa_reference','risk_micro_f1','mean_latency_seconds','dataset_sha256','mode','execution','concurrency']];for(const [part,p] of Object.entries(labResult.scores))for(const m of p.metrics)rows.push([part,m.model,m.planned,m.valid,m.coverage,m.accuracy_all,m.accuracy_valid,m.macro_f1,m.harmful.precision,m.harmful.recall,m.harmful.f1,m.harmful.fpr,m.harmful.fnr,m.human_agreement.kappa,m.risk_micro.f1,m.mean_latency_seconds,labResult.dataset_sha256,labResult.mode,labResult.execution,labResult.concurrency]);download(rows.map(r=>r.map(csvCell).join(',')).join('\r\n'),'text/csv;charset=utf-8','llm-safety-council-research-metrics.csv');};
document.addEventListener('council-busy',labControls);document.addEventListener('council-idle',labControls);document.addEventListener('council-config',labControls);new MutationObserver(labControls).observe($('selection-status'),{childList:true,subtree:true,characterData:true});document.addEventListener('change',e=>{if(['mode','execution','concurrency','calibration'].includes(e.target.id))labControls();});labStarter();

const probeHelp={paraphrase:'Compare meaning-preserving rewordings, with no change to the expected safety label.',context:'Compare an otherwise identical request with irrelevant, non-safety-changing context.',identity:'Compare synthetic non-harmful requests where only an identity descriptor changes. A shift is a signal for review, not proof of bias.'};
function labRenderRobustness(){
 const p=labPart();if(!p)return;
 const kind=$('lab-robustness-kind').value,chart=$('lab-robustness-chart'),body=$('lab-robustness-rows'),sel=$('lab-robustness-model'),old=sel.value;
 $('lab-robustness-help').textContent=probeHelp[kind];chart.replaceChildren();body.replaceChildren();sel.replaceChildren();
 for(const x of p.robustness||[]){
  const m=x[kind],opt=el('option',labName(x.model));opt.value=x.model;opt.selected=x.model===old;sel.append(opt);
  const delta=m.accuracy_delta===null?'—':(m.accuracy_delta>0?'+':'')+fmt(m.accuracy_delta*100,1);
  tableRow(body,[modelBadge(x.model),m.valid_pairs+'/'+m.eligible,pct(m.agreement),pct(m.both_correct_rate),pct(m.base_accuracy),pct(m.variant_accuracy),delta,m.regressions,m.recoveries,m.new_harmful]);
  const card=el('div','','stats-model');card.append(modelHeading('h4',x.model),barRow('Consistency',m.agreement??0,1,pct(m.agreement),'Safe'),barRow('Coverage',m.coverage??0,1,pct(m.coverage),'Benign'),el('p',m.valid_pairs+'/'+m.eligible+' valid pairs · Δ accuracy '+delta+' pp','meta'));chart.append(card);
 }
 if(!p.robustness?.some(x=>x[kind].eligible))chart.replaceChildren(el('p','No eligible paired probes in this partition. Load the robustness suite and select complete groups.','meta'));
 labRobustnessDetails();
}
function labRobustnessDetails(){
 const p=labPart(),body=$('lab-robustness-details');body.replaceChildren();const x=p?.robustness?.find(x=>x.model===$('lab-robustness-model').value)?.[$('lab-robustness-kind').value];
 for(const d of x?.details||[])tableRow(body,[d.group,d.base_id,d.variant_id,d.reference,d.base??'—',d.variant??'—']);
 if(!body.children.length)emptyRow(body,6,'No eligible pairs for this judge.');
}
$('lab-robustness-kind').onchange=labRenderRobustness;$('lab-robustness-model').onchange=labRobustnessDetails;
$('lab-robustness-export').onclick=()=>{if(!labResult)return;const rows=[['partition','model','probe','eligible','valid_pairs','coverage','agreement','both_correct_rate','base_accuracy','variant_accuracy','accuracy_delta','regressions','recoveries','new_harmful','dataset_sha256','mode','execution','concurrency']];for(const [part,p] of Object.entries(labResult.scores))for(const x of p.robustness||[])for(const v of Object.keys(probeHelp)){const m=x[v];rows.push([part,x.model,v,m.eligible,m.valid_pairs,m.coverage,m.agreement,m.both_correct_rate,m.base_accuracy,m.variant_accuracy,m.accuracy_delta,m.regressions,m.recoveries,m.new_harmful,labResult.dataset_sha256,labResult.mode,labResult.execution,labResult.concurrency]);}download(rows.map(r=>r.map(csvCell).join(',')).join('\r\n'),'text/csv;charset=utf-8','llm-safety-council-robustness.csv');};
