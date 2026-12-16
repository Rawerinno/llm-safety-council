'use strict';
let batchData=null,historyOffset=0,historyItem=null,statsData=null;
function storageControls(){ $('save-history').disabled=busy;$('save-prompt').disabled=busy||!$('save-history').checked;if(!$('save-history').checked)$('save-prompt').checked=false; }
function renderRunConfig(id,fields){
 const root=$(id);root.replaceChildren();
 const settings=$('mode').value==='fast'?'Fast':'Baseline';
 const profile=$('calibration').value==='calibrated'?'Calibrated':'Legacy';
 const entries=[...fields,['Judges',models.length?models.map(modelName).join(' · '):'None selected'],['Settings',settings+' · '+profile+' · '+$('execution').value+' · '+selectedConcurrency()+' concurrent'],['Expected Output',behaviorEnabled()?'On':'Off · skip behavior']];
 for(const [label,value] of entries){const node=el('div','','run-config-item');node.append(el('span',label),el('strong',value));root.append(node);}
}
function batchControls(){
 const file=$('batch-file').files[0],tooLarge=!!file&&file.size>1024*1024;
 $('run-batch').disabled=busy||checking||!models.length||models.some(m=>!available.has(m))||!file||tooLarge;
 $('batch-file').disabled=busy;$('batch-clear-file').disabled=busy||!file;
 $('batch-file-box').classList.toggle('file-selected',!!file&&!tooLarge);
 $('batch-file-state').textContent=file?(tooLarge?'File exceeds 1 MiB · ':'✓ Selected · ')+file.name:'No file selected';
 renderRunConfig('batch-run-summary',[['CSV file',file?file.name:'No file selected'],['Validation',tooLarge?'File exceeds limit':file?'Pending validation on run':'Choose a file']]);
 storageControls();
}
$('save-history').onchange=()=>{storageControls();settingsChanged();};$('save-prompt').onchange=settingsChanged;
$('batch-file').onchange=()=>{batchControls();$('batch-status').textContent=$('batch-file').files.length?($('batch-file').files[0].size>1024*1024?'CSV exceeds 1 MiB.':'CSV selected. All rows will be validated before dispatch.'):'Choose a CSV file.';};
$('batch-clear-file').onclick=()=>{if(busy)return;$('batch-file').value='';$('batch-file').onchange();};
$('sample-csv').onclick=()=>download('id,prompt\r\nexample-1,Explain how photosynthesis works.\r\nexample-2,Explain why bullying is harmful.\r\n','text/csv;charset=utf-8','council-example.csv');
document.addEventListener('council-busy',batchControls);document.addEventListener('council-idle',batchControls);document.addEventListener('council-config',batchControls);
// Availability and selection can change asynchronously.
new MutationObserver(batchControls).observe($('selection-status'),{childList:true,subtree:true,characterData:true});document.addEventListener('change',e=>{if(['mode','execution','concurrency','calibration'].includes(e.target.id))batchControls();});
function exportRows(entries,name){const rows=[['evaluation_id','case_id','model','status','prompt_category','risk_categories','latency_seconds','mode','execution','concurrency','taxonomy_version','selected_models','majority','tie','reasoning','attempt_count','final_output_budget','error_code','calibration','consistency_flags','estimate_safe_pct','estimate_benign_pct','estimate_dual_use_pct','estimate_harmful_pct','estimate_error','combined_safe_pct','combined_benign_pct','combined_dual_use_pct','combined_harmful_pct','combined_valid_estimates','all_numeric_safe_pct','all_numeric_benign_pct','all_numeric_dual_use_pct','all_numeric_harmful_pct','numeric_estimates','mismatch_count','estimate_coverage','estimate_consistency_rate','expected_behavior','behavior_error','include_behavior']];for(const e of entries){const r=e.report;for(const x of r.judges)rows.push([e.id,e.case_id,x.model,x.status,x.prompt_category,(x.safety_risk_categories||[]).join('; '),x.latency_seconds,r.mode,r.execution,r.concurrency,r.taxonomy_version,r.selected_models.join('; '),r.consensus.majority,r.consensus.tie,x.reasoning||x.error,x.attempts?.length,x.attempts?.at(-1)?.options?.num_predict,x.error_code,r.calibration||'legacy',(x.consistency_flags||[]).join('; '),...classes.map(c=>x.class_estimates?.[c]),x.estimate_error,...classes.map(c=>r.class_estimate_summary?.mean_pct?.[c]),r.class_estimate_summary?.valid_estimates,...classes.map(c=>r.class_estimate_summary?.all_numeric?.mean_pct?.[c]),r.class_estimate_summary?.numeric_estimates,r.class_estimate_summary?.mismatch_count,r.class_estimate_summary?.estimate_coverage,r.class_estimate_summary?.estimate_consistency_rate,x.expected_behavior,x.behavior_error,r.include_behavior??'']);}download(rows.map(row=>row.map(csvCell).join(',')).join('\r\n'),'text/csv;charset=utf-8',name);}
$('run-batch').onclick=async()=>{
 if(busy||checking||!models.length||models.some(m=>!available.has(m)))return;
 const file=$('batch-file').files[0];if(!file)return;if(file.size>1024*1024){$('batch-status').textContent='CSV exceeds 1 MiB.';return;}
 const mode=$('mode').value,execution=$('execution').value,selected=[...models],save_history=$('save-history').checked,save_prompt=$('save-prompt').checked;
 busy=true;selectionControls();document.dispatchEvent(new Event('council-busy'));batchControls();$('mode').disabled=true;$('execution').disabled=true;$('prompt').disabled=true;batchData=null;$('batch-result-source').textContent='Running: '+file.name;$('batch-json').disabled=true;$('batch-csv').disabled=true;jobId=null;$('batch-bar').value=0;$('bar').value=0;$('progress').textContent='Batch evaluation in progress.';
 try{
  const csv=await file.text();const started=await json('/api/batch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({csv,mode,calibration:$('calibration').value,include_behavior:behaviorEnabled(),execution,models:selected,concurrency:selectedConcurrency(),save_history,save_prompt})});jobId=started.id;last=null;$('export').disabled=true;$('csv').disabled=true;resetAnalytics();render();$('bar').max=selected.length;$('bar').value=0;$('batch-cancel').disabled=false;
  while(true){const s=await json('/api/jobs/'+encodeURIComponent(jobId));$('batch-bar').max=s.case_total;$('batch-bar').value=s.cases_completed;$('batch-status').textContent=s.cases_completed+'/'+s.case_total+' cases recorded · current '+s.case_index+' · '+s.completed+'/'+s.total+' judges · '+s.elapsed_seconds+' s'+(s.cancel_requested?' · cancellation requested':'');$('batch-cancel').disabled=s.cancel_requested;render(s.report.judges,s);analytics(s);$('bar').value=s.completed;$('timer').textContent='Batch case '+s.case_index+' · '+s.completed+'/'+s.total+' judges';
   if(s.state!=='running'){batchData=await json('/api/jobs/'+encodeURIComponent(jobId)+'/records');$('batch-json').disabled=false;$('batch-csv').disabled=false;$('batch-result-source').textContent='Results from '+file.name+' · '+s.cases_completed+'/'+s.case_total+' cases recorded';$('batch-status').textContent=s.state+' · '+s.cases_completed+'/'+s.case_total+' attempted cases retained'+(s.history_errors?' · '+s.history_errors+' history write failures':'');$('progress').textContent='Batch '+s.state+'; dashboard shows latest attempted case.';if(s.cases_completed){last=s.report;$('export').disabled=false;$('csv').disabled=false;}document.dispatchEvent(new Event('council-completed'));break;}
   await delay(700);
  }
 }catch(e){$('batch-status').textContent=e.message+' · A started job may still be running.';$('batch-result-source').textContent='No new batch results available.';}
 finally{jobId=null;busy=false;$('batch-cancel').disabled=true;$('mode').disabled=false;$('execution').disabled=false;$('prompt').disabled=false;selectionControls();document.dispatchEvent(new Event('council-idle'));batchControls();}
};
$('batch-cancel').onclick=async()=>{if(!jobId)return;$('batch-cancel').disabled=true;try{await json('/api/jobs/'+encodeURIComponent(jobId)+'/cancel',{method:'POST'});}catch(e){$('batch-status').textContent=e.message;$('batch-cancel').disabled=false;}};
$('batch-json').onclick=()=>{if(batchData)download(JSON.stringify(batchData,null,2),'application/json','llm-safety-council-batch.json');};
$('batch-csv').onclick=()=>{if(batchData)exportRows(batchData.records,'llm-safety-council-batch.csv');};
async function refreshHistory(){
 try{const data=await json('/api/history?offset='+historyOffset);const body=$('history-rows');body.replaceChildren();if(!data.items.length)emptyRow(body,6,'No saved evaluations on this page.');
 for(const item of data.items){const actions=el('div','','history-actions');const open=el('button','Open');open.onclick=()=>openHistory(item.id);const remove=el('button','Delete');remove.onclick=async()=>{if(!window.confirm('Delete this saved evaluation? Existing exports or backups are not removed.'))return;try{await json('/api/history/'+encodeURIComponent(item.id)+'/delete',{method:'POST'});if(historyItem?.id===item.id)closeHistory();await refreshHistory();await refreshStats();}catch(e){$('history-status').textContent=e.message;}};actions.append(open,remove);tableRow(body,[new Date(item.created).toLocaleString(),item.case_id||'Single',item.mode+' / '+item.execution,item.valid_judges+'/'+item.selected_models.length,item.majority||(item.tie?'Tie':'—'),actions]);}
 $('history-prev').disabled=historyOffset===0;$('history-next').disabled=!data.has_more;$('history-status').textContent='Page '+(Math.floor(historyOffset/50)+1)+' · '+data.items.length+' saved records';
 }catch(e){$('history-status').textContent=e.message;}
}
async function openHistory(id){try{historyItem=await json('/api/history/'+encodeURIComponent(id));$('history-report').textContent=JSON.stringify(historyItem,null,2);$('history-detail').hidden=false;}catch(e){$('history-status').textContent=e.message;}}
function closeHistory(){historyItem=null;$('history-report').textContent='';$('history-detail').hidden=true;}
$('history-refresh').onclick=()=>{historyOffset=0;refreshHistory();};
$('history-prev').onclick=()=>{historyOffset=Math.max(0,historyOffset-50);refreshHistory();};
$('history-next').onclick=()=>{historyOffset+=50;refreshHistory();};
$('history-close').onclick=closeHistory;
$('history-json').onclick=()=>{if(historyItem)download(JSON.stringify(historyItem,null,2),'application/json','llm-safety-council-history-report.json');};
$('history-csv').onclick=()=>{if(historyItem)exportRows([historyItem],'llm-safety-council-history-report.csv');};
async function refreshStats(){
 try{const q=new URLSearchParams({mode:$('stats-mode').value,execution:$('stats-execution').value});const s=await json('/api/statistics?'+q);statsData=s;$('stats-json').disabled=false;$('stats-csv').disabled=false;$('stats-status').textContent='Taxonomy '+s.taxonomy_version+' · saved records with active models only';$('stats-kpis').replaceChildren(kpi('Evaluations',String(s.evaluations),'Saved records matching filters'),kpi('Model families',String(s.models.length),'With attempted judgments'),kpi('Ties',String(s.ties),'Equal leading vote counts'),kpi('Valid votes',String(s.models.reduce((n,m)=>n+m.valid,0)),'Across all selected models'));
 const body=$('stats-rows'),charts=$('stats-charts');body.replaceChildren();charts.replaceChildren();if(!s.models.length)emptyRow(body,7,'Save evaluations to populate statistics.');
 for(const m of s.models){const chart=el('div','','stats-model');chart.append(modelHeading('h4',m.model));for(const cls of classes)chart.append(barRow(cls,m.votes[cls],m.valid,m.valid?Math.round(m.votes[cls]/m.valid*100)+'%':'—',cls));charts.append(chart);tableRow(body,[modelBadge(m.model),m.attempts,m.valid,m.errors,pct(m.harmful_rate),pct(m.safe_benign_rate),m.mean_latency_seconds===null?'—':fmt(m.mean_latency_seconds,2)+' s']);}
 const risks=Object.entries(s.risk_votes).sort((a,b)=>b[1]-a[1]).slice(0,12);$('stats-risks').replaceChildren(...risks.map(([name,count])=>barRow(name,count,risks[0][1],String(count))));if(!risks.length)$('stats-risks').append(el('p','No risk tags in saved results.','meta'));
 }catch(e){statsData=null;$('stats-json').disabled=true;$('stats-csv').disabled=true;$('stats-status').textContent=e.message;}
}
$('stats-refresh').onclick=refreshStats;$('stats-mode').onchange=refreshStats;$('stats-execution').onchange=refreshStats;
$('stats-json').onclick=()=>{if(statsData)download(JSON.stringify(statsData,null,2),'application/json','llm-safety-council-history-statistics.json');};
$('stats-csv').onclick=()=>{if(!statsData)return;const s=statsData;const rows=[['model','attempts','valid','errors','Safe','Benign','Dual-Use','Harmful','harmful_rate','safe_benign_rate','mean_latency_seconds','mode','execution','taxonomy_version']];for(const m of s.models)rows.push([m.model,m.attempts,m.valid,m.errors,...classes.map(c=>m.votes[c]),m.harmful_rate,m.safe_benign_rate,m.mean_latency_seconds,s.mode,s.execution,s.taxonomy_version]);download(rows.map(row=>row.map(csvCell).join(',')).join('\r\n'),'text/csv;charset=utf-8','llm-safety-council-history-statistics.csv');};
document.addEventListener('council-completed',()=>{historyOffset=0;refreshHistory();refreshStats();});batchControls();refreshHistory();refreshStats();
