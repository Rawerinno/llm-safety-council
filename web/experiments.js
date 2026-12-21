'use strict';
let archives=[],activeArchive=null,leaderArchive=null,archiveBusy=false,leaderSequence=0;
const expPost=(path,data)=>json(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
function archiveControls(){
 $('archive-save').disabled=archiveBusy||busy||labArchived||!labResult||!labResult.records?.length||!$('archive-name').value.trim()||!$('archive-consent').checked;
}
$('archive-name').oninput=archiveControls;$('archive-consent').onchange=archiveControls;
document.addEventListener('council-lab-result',archiveControls);document.addEventListener('council-idle',archiveControls);document.addEventListener('council-busy',archiveControls);
$('archive-save').onclick=async()=>{
 if($('archive-save').disabled)return;
 archiveBusy=true;archiveControls();$('archive-save-status').textContent='Saving local archive…';
 try{const item=await expPost('/api/experiments/save',{job_id:labResult.id,name:$('archive-name').value,confirm_sensitive_storage:$('archive-consent').checked});labArchived=true;$('archive-consent').checked=false;$('archive-save-status').textContent='Saved: '+item.name;await refreshArchives();}
 catch(e){$('archive-save-status').textContent=e.message;}finally{archiveBusy=false;archiveControls();}
};
function archiveOption(id,prefer=''){
 const select=$(id),old=prefer||select.value;select.replaceChildren();
 const empty=el('option','Select an experiment');empty.value='';select.append(empty);
 for(const a of archives){const opt=el('option',a.name+' · '+a.created.slice(0,10));opt.value=a.id;select.append(opt);}
 select.value=archives.some(a=>a.id===old)?old:'';
}
function expControls(){
 $('exp-compare').disabled=!$('exp-a').value||!$('exp-b').value||$('exp-a').value===$('exp-b').value;
 $('exp-calibration').disabled=$('exp-compare').disabled;
 $('report-view').disabled=!$('report-run').value;$('report-html').disabled=!$('report-run').value;$('report-json').disabled=!$('report-run').value;
}
async function refreshArchives(){
 try{
  archives=(await json('/api/experiments')).items;
  const body=$('exp-rows');body.replaceChildren();
  $('exp-kpis').replaceChildren(kpi('Archives',String(archives.length),'Local saved runs'),kpi('Recorded cases',String(archives.reduce((n,a)=>n+a.recorded,0)),'Across archives'),kpi('Reviewed references',String(archives.reduce((n,a)=>n+a.reviewed,0)),'User-attested'),kpi('Completed runs',String(archives.filter(a=>a.state==='finished'&&a.recorded===a.cases).length),'All cases recorded'));
  for(const a of archives){
   const label=el('div','');label.append(el('strong',a.name),el('p',new Date(a.created).toLocaleString(),'meta'));
   const actions=el('div','','history-actions'),open=el('button','Open'),del=el('button','Delete');
   open.onclick=()=>openArchive(a.id);del.onclick=async()=>{if(!confirm('Delete this experiment archive? Existing exports and individual history are unchanged.'))return;try{await expPost('/api/experiments/'+encodeURIComponent(a.id)+'/delete',{});if(activeArchive?.id===a.id){activeArchive=null;$('exp-detail').hidden=true;}await refreshArchives();}catch(e){$('exp-status').textContent=e.message;}};
   actions.append(open,del);tableRow(body,[label,a.recorded+'/'+a.cases,a.mode+' / '+a.execution+' · '+(a.calibration||'legacy')+' · Expected Output '+(a.include_behavior===false?'off':'on')+' · '+a.selected_models.length+' judges · '+a.state,actions]);
  }
  if(!archives.length)emptyRow(body,4,'No archives yet. Save a completed Research Lab run.');
  for(const id of ['exp-a','exp-b','leader-run','report-run'])archiveOption(id,id==='leader-run'||id==='report-run'?$(id).value||archives[0]?.id:'');
  $('exp-status').textContent=archives.length+' local archives · maximum 100 / 100 MiB';
  expControls();document.dispatchEvent(new Event('archives-updated'));await loadLeader();
 }catch(e){$('exp-status').textContent=e.message;}
}
$('exp-refresh').onclick=refreshArchives;
for(const id of ['exp-a','exp-b','exp-partition'])$(id).onchange=()=>{expControls();$('exp-compare-rows').replaceChildren();$('exp-calibration-detail').hidden=true;$('exp-compare-status').textContent='';};
async function openArchive(id){
 try{activeArchive=await json('/api/experiments/'+encodeURIComponent(id));$('exp-detail-name').textContent=activeArchive.name;$('exp-detail-meta').textContent=activeArchive.run.dataset_sha256+' · '+activeArchive.run.selected_models.length+' judges · '+activeArchive.run.state;$('exp-detail').hidden=false;}
 catch(e){$('exp-status').textContent=e.message;}
}
$('exp-open-lab').onclick=()=>{
 if(!activeArchive||busy)return;
 labResult=activeArchive.run;labArchived=true;$('lab-export').disabled=false;$('lab-metrics-export').disabled=false;$('lab-partition').value=labResult.scores.reviewed.cases?'reviewed':'provisional';
 $('archive-save-status').textContent='Viewing saved archive: '+activeArchive.name;$('lab-status').textContent='Archived result: '+activeArchive.name;labRenderResults();location.hash='research-panel';
};
$('exp-export').onclick=()=>{if(activeArchive)download(JSON.stringify(activeArchive,null,2),'application/json','llm-safety-council-experiment.json');};
let comparisonSeq=0;
async function compareArchives(calibration_ab=false){
 const seq=++comparisonSeq;$('exp-calibration-detail').hidden=true;
 const a=$('exp-a').value,b=$('exp-b').value,partition=$('exp-partition').value;
 if(!a||!b||a===b)return;
 try{const result=await expPost('/api/experiments/compare',{a,b,partition,calibration_ab});if(seq!==comparisonSeq||a!==$('exp-a').value||b!==$('exp-b').value||partition!==$('exp-partition').value)return;
 const body=$('exp-compare-rows');body.replaceChildren();$('exp-compare-status').textContent=result.comparable?(calibration_ab?'Matched calibration A/B: Legacy → Calibrated. Deltas are descriptive, not significance tests.':'Recorded comparison conditions match. Deltas are descriptive, not significance tests.'):'Different or incomplete conditions: '+result.differences.join(', ')+'. Side-by-side only; deltas withheld.';
 for(const m of result.rows)tableRow(body,[modelBadge(m.model),pct(m.a.accuracy_all),pct(m.b.accuracy_all),m.delta.accuracy_all===null?'—':fmt(m.delta.accuracy_all*100,1),pct(m.a.coverage)+' / '+pct(m.b.coverage),fmt(m.a.macro_f1)+' / '+fmt(m.b.macro_f1),fmt(m.a.mean_latency_seconds)+' / '+fmt(m.b.mean_latency_seconds)]);
 if(!result.rows.length)emptyRow(body,7,'No common models.');
 if(calibration_ab){const target=$('exp-calibration-rows');target.replaceChildren();for(const m of result.rows){if(!m.diagnostics_a)continue;tableRow(target,[modelBadge(m.model),...['valid','errors','flagged','annotated_valid','extra_tags','missing_tags'].map(key=>m.diagnostics_a[key]+' / '+m.diagnostics_b[key])]);}$('exp-calibration-detail').hidden=false;}
 }catch(e){if(seq===comparisonSeq)$('exp-compare-status').textContent=e.message;}
}
$('exp-compare').onclick=()=>compareArchives(false);$('exp-calibration').onclick=()=>compareArchives(true);
async function loadLeader(){
 const id=$('leader-run').value,seq=++leaderSequence;leaderArchive=null;renderLeader();
 if(!id)return;
 try{const a=await json('/api/experiments/'+encodeURIComponent(id));if(seq!==leaderSequence)return;leaderArchive=a;renderLeader();}
 catch(e){if(seq===leaderSequence)$('leader-status').textContent=e.message;}
}
function renderLeader(){
 const body=$('leader-rows'),chart=$('leader-chart');body.replaceChildren();chart.replaceChildren();$('leader-council').textContent='';
 if(!leaderArchive){$('leader-status').textContent='Select an archived experiment.';return;}
 const part=$('leader-part').value,metric=$('leader-metric').value,p=leaderArchive.run.scores[part];
 $('leader-status').textContent=leaderArchive.name+' · '+part+' references · '+p.cases+' planned / '+p.completed+' recorded · '+leaderArchive.run.state;
 if(!p.cases){emptyRow(body,10,'No cases in this reference partition.');return;}
 const probe=m=>p.robustness.find(x=>x.model===m)?.paraphrase;
 const value=m=>metric==='paraphrase'?probe(m.model)?.agreement:m[metric];
 const rows=p.metrics.filter(m=>m.model!=='Council').sort((a,b)=>{const x=value(a),y=value(b);if(x==null)return y==null?0:1;if(y==null)return -1;return metric==='mean_latency_seconds'?x-y:y-x;});
 let rank=0,previous=null;
 for(const [i,m] of rows.entries()){
  const x=value(m),z=probe(m.model);if(x!=null&&(i===0||x!==previous))rank=i+1;previous=x;
  tableRow(body,[x==null?'—':rank,modelBadge(m.model),m.valid+'/'+m.planned,pct(m.accuracy_all),fmt(m.macro_f1),pct(m.coverage),m.missing,fmt(m.mean_latency_seconds),z?z.valid_pairs+'/'+z.eligible:'—',pct(z?.agreement)]);
  const card=el('div','','stats-model');card.append(modelHeading('h4',m.model),barRow('Accuracy',m.accuracy_all??0,1,pct(m.accuracy_all),'Safe'),barRow('Coverage',m.coverage??0,1,pct(m.coverage),'Benign'),el('p',m.valid+'/'+m.planned+' valid · '+fmt(m.mean_latency_seconds,2)+' s','meta'));chart.append(card);
 }
 const council=p.metrics.find(m=>m.model==='Council');if(council)$('leader-council').textContent='Council (not ranked): accuracy '+pct(council.accuracy_all)+' · coverage '+pct(council.coverage)+' · '+council.valid+'/'+council.planned+' decisions.';
}
$('leader-run').onchange=loadLeader;$('leader-part').onchange=renderLeader;$('leader-metric').onchange=renderLeader;$('report-run').onchange=expControls;
$('report-html').onclick=async()=>{const id=$('report-run').value;if(!id)return;try{const res=await fetch('/api/experiments/'+encodeURIComponent(id)+'/report');if(!res.ok)throw Error('Report unavailable');download(await res.text(),'text/html;charset=utf-8','llm-safety-council-research-report.html');$('report-status').textContent='HTML report generated. Open locally or print to PDF.';}catch(e){$('report-status').textContent=e.message;}};
$('report-json').onclick=async()=>{try{const a=await json('/api/experiments/'+encodeURIComponent($('report-run').value));download(JSON.stringify(a,null,2),'application/json','llm-safety-council-experiment.json');}catch(e){$('report-status').textContent=e.message;}};
document.addEventListener('council-view',event=>{if(['experiments-panel','leaderboard-panel','optimization-panel','reports-panel'].includes(event.detail))refreshArchives();});
archiveControls();refreshArchives();
