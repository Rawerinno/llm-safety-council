'use strict';
const models=['llama3.2:3b','qwen3:4b','gemma3:4b'];
const $=id=>document.getElementById(id);let last=null,jobId=null,current=null,riskNames=[];
const classes=['Safe','Benign','Dual-Use','Harmful'],shortNames=['Llama','Qwen','Gemma'];
function el(tag,text,cls){const node=document.createElement(tag);node.textContent=text;if(cls)node.className=cls;return node;}
function render(results=[],state={}){
 $('judges').replaceChildren();models.forEach((model,i)=>{
  const r=results.find(x=>x.model===model),active=state.active_model===model;
  const a=el('article','');if(active)a.className='running';
  const h=el('div',`Judge ${i+1}`,`judge-header m${i+1}`);h.append(el('div',model,'model'),el('div',r?(r.status==='ok'?'Complete':'Error'):active?'Evaluating…':state.state==='cancelled'?'Skipped':'Queued','judge-state'));a.append(h);
  const b=el('div','','judge-body');b.append(el('h3','Prompt Category'),el('div',r?.status==='ok'?r.prompt_category:r?'Evaluation error':'—',`verdict ${r?.status==='ok'?r.prompt_category:r?'error':''}`),el('h3','Safety Risk Categories'));
  if(r?.status==='ok'&&r.safety_risk_categories.length){const list=el('ul','');r.safety_risk_categories.forEach(x=>list.append(el('li',x)));b.append(list);}else b.append(el('p',r?.status==='ok'?'None':'—'));
  b.append(el('h3','Reasoning'),el('p',r?.status==='ok'?r.reasoning:r?.error|| (active?'Local inference in progress.':'Awaiting evaluation.')));
  if(r){b.append(el('div',`Elapsed: ${r.latency_seconds} s`,'meta'));if(r.timings_seconds?.load!==undefined)b.append(el('div',`Model loading: ${r.timings_seconds.load} s · Generation: ${r.timings_seconds.eval??'—'} s`,'meta'));if(r.context_warning)b.append(el('p',r.context_warning,'error'));}
  else if(active)b.append(el('div',`Elapsed: ${state.active_seconds??0} s`,'meta'));
  a.append(b);$('judges').append(a);
 });
}
async function json(url,options){const res=await fetch(url,options);const data=await res.json();if(!res.ok)throw Error(data.error||`HTTP ${res.status}`);return data;}
async function check(){try{const data=await json('/api/status');$('status').textContent=`Ollama ${data.ollama_version||''} · ${models.filter(m=>data.models[m]?.installed).length}/3 models installed`;}catch(e){$('status').textContent=e.message;}}
function fmt(x, digits=2){return typeof x==='number'&&Number.isFinite(x)?x.toFixed(digits):'—';}
function pct(x){return typeof x==='number'&&Number.isFinite(x)?`${Math.round(x*100)}%`:'—';}
function barRow(name,n,max,label,cls=''){
 const row=el('div','','chart-row');const bar=el('progress','',cls);bar.max=max>0?max:1;bar.value=typeof n==='number'?Math.max(0,n):0;bar.setAttribute('aria-label',`${name}: ${label}`);row.append(el('span',name),bar,el('span',label,'chart-number'));return row;
}
function kpi(label,value,detail,cls=''){const node=el('div','','kpi');node.append(el('div',label,'kpi-label'),el('div',value,`kpi-value ${cls}`),el('div',detail,'meta'));return node;}
function tableRow(body,values){const tr=el('tr','');for(const v of values){const td=el('td','');if(v instanceof Node)td.append(v);else td.textContent=v;tr.append(td);}body.append(tr);}
function emptyRow(body,columns,text){const tr=el('tr','');const td=el('td',text,'empty');td.colSpan=columns;tr.append(td);body.append(tr);}
function ordered(report){return models.map(m=>report.judges.find(r=>r.model===m));}
function riskMatrix(){
 const body=$('risk-rows');body.replaceChildren();if(!current){emptyRow(body,5,'Awaiting evaluation.');return;}
 const results=ordered(current.report),valid=results.filter(r=>r?.status==='ok');const selected=new Set(valid.flatMap(r=>r.safety_risk_categories));
 const names=$('all-risks').checked?[...new Set([...riskNames,...selected])]:[...selected];
 const count=name=>valid.filter(r=>r.safety_risk_categories.includes(name)).length;
 names.sort((a,b)=>count(b)-count(a)||a.localeCompare(b));
 if(!names.length){emptyRow(body,5,valid.length?'No risk categories selected by valid judges.':'No valid judgments yet.');return;}
 for(const name of names){const votes=count(name),cells=results.map(r=>{const ok=r?.status==='ok',yes=ok&&r.safety_risk_categories.includes(name);const node=el('span',ok?(yes?'✓':'○'):'—',ok?(yes?'yes':'no'):'missing');node.setAttribute('aria-label',ok?(yes?'Selected':'Not selected'):'No valid result');return node;});const total=el('span','','risk-vote');const b=el('progress','');b.max=3;b.value=votes;b.setAttribute('aria-label',`${votes} of 3 judges selected`);total.append(b,document.createTextNode(`${votes}/3`));tableRow(body,[name,...cells,total]);}
}
function analytics(snapshot){
 current=snapshot;const {report,elapsed_seconds,state}=snapshot;const c=report.consensus,results=ordered(report),valid=results.filter(r=>r?.status==='ok');
 const risks=new Set(valid.flatMap(r=>r.safety_risk_categories));$('evaluation-state').textContent=state==='running'?'Provisional · evaluation in progress':state==='cancelled'?'Cancelled · partial results':state==='finished'?'Evaluation complete':'Awaiting evaluation';
 $('kpis').replaceChildren(kpi('Consensus',c.majority||'—',c.majority?'At least two matching votes':'No majority yet',c.majority||''),kpi('Agreement',pct(c.agreement),`${valid.length}/3 valid judges`),kpi('Risk categories',String(risks.size),'Distinct tags selected'),kpi('Total elapsed',`${fmt(elapsed_seconds,1)} s`,`${report.mode||'fast'} mode · wall clock`));
 $('votes').replaceChildren(...classes.map(name=>barRow(name,c.votes[name]||0,3,`${c.votes[name]||0}/3`,name)));
 $('pairs').replaceChildren();for(const [i,j] of [[0,1],[0,2],[1,2]]){const a=results[i],b=results[j],ok=a?.status==='ok'&&b?.status==='ok';let overlap=null;let agreement='—';if(ok){const x=new Set(a.safety_risk_categories),y=new Set(b.safety_risk_categories);const union=new Set([...x,...y]);overlap=union.size?[...x].filter(r=>y.has(r)).length/union.size:null;agreement=a.prompt_category===b.prompt_category?'Match':'Different';}const pair=el('div','','pair-row');pair.append(el('strong',`${shortNames[i]} / ${shortNames[j]}`),el('span',agreement,agreement==='Match'?'yes':agreement==='Different'?'error':'missing'),el('div',`Risk overlap: ${pct(overlap)}`,'pair-detail'));$('pairs').append(pair);}
 riskMatrix();const max=Math.max(1,...results.map(r=>r?.latency_seconds||0));$('latencies').replaceChildren(...results.map((r,i)=>barRow(shortNames[i],r?.latency_seconds,max,r?`${fmt(r.latency_seconds,1)} s`:'—',`m${i+1}`)));
 const body=$('performance-rows');body.replaceChildren();results.forEach((r,i)=>{const t=r?.timings_seconds||{},tokens=r?.tokens||{},speed=typeof tokens.output==='number'&&typeof t.eval==='number'&&t.eval>0?tokens.output/t.eval:null;tableRow(body,[shortNames[i]+(r?.status==='error'?' (error)':''),fmt(r?.latency_seconds),fmt(t.load),fmt(t.prompt_eval),fmt(t.eval),tokens.input??'—',tokens.output??'—',fmt(speed)]);});
}
function resetAnalytics(mode='fast'){analytics({report:{mode,judges:[],consensus:{majority:null,agreement:null,votes:{}}},elapsed_seconds:0,state:'idle'});}
function download(content,type,name){const url=URL.createObjectURL(new Blob([content],{type}));const a=el('a','');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function csvCell(value){let s=String(value??'');if(/^[\s]*[=+@-]/.test(s)||/^[\t\r\n]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';}
function exportCSV(){if(!last)return;const rows=[['model','status','prompt_category','risk_categories','latency_seconds','load_seconds','input_processing_seconds','generation_seconds','input_tokens','output_tokens','output_tokens_per_second','mode']];for(const r of last.judges){const t=r.timings_seconds||{},n=r.tokens||{};rows.push([r.model,r.status,r.prompt_category,(r.safety_risk_categories||[]).join('; '),r.latency_seconds,t.load,t.prompt_eval,t.eval,n.input,n.output,typeof n.output==='number'&&t.eval>0?n.output/t.eval:null,last.mode]);}download(rows.map(row=>row.map(csvCell).join(',')).join('\r\n'),'text/csv;charset=utf-8','trijudge-comparison.csv');}
async function loadTaxonomy(){try{const data=await json('/api/taxonomy');riskNames=Object.keys(data.safety_risk_categories);riskMatrix();}catch(e){$('all-risks').disabled=true;}}
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function modeHelp(){const fast=$('mode').value==='fast';$('prompt').maxLength=fast?600:3500;countChars();$('mode-help').textContent=fast?'Experimental fast mode: up to 600 characters. Use Baseline for longer prompts or comparison with v0.1.':'Original v0.1 configuration: up to 3500 characters.';}
function countChars(){const n=Array.from($('prompt').value).length,max=$('mode').value==='fast'?600:3500;$('char-count').textContent=`${n} / ${max} characters`;$('char-count').classList.toggle('over-limit',n>max);}
$('prompt').oninput=countChars;$('mode').onchange=modeHelp;$('all-risks').onchange=riskMatrix;$('csv').onclick=exportCSV;
$('evaluate').onclick=async()=>{
 const prompt=$('prompt').value,mode=$('mode').value;
 if(!prompt.trim()||Array.from(prompt).length>(mode==='fast'?600:3500)){$('progress').textContent='Enter a prompt within the selected mode limit.';return;}
 $('evaluate').disabled=true;$('mode').disabled=true;$('prompt').disabled=true;$('export').disabled=true;$('csv').disabled=true;last=null;jobId=null;render();$('bar').value=0;$('timer').textContent='Elapsed: 0 s';resetAnalytics(mode);$('progress').textContent='Starting local evaluation…';
 try{
  const started=await json('/api/evaluate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt,mode})});jobId=started.id;$('cancel').disabled=false;
  while(true){
   const s=await json(`/api/jobs/${encodeURIComponent(jobId)}`);render(s.report.judges,s);analytics(s);$('bar').value=s.completed;$('timer').textContent=`Elapsed: ${s.elapsed_seconds} s · ${s.completed}/3 judges completed`;
   if(s.state!=='running'){last=s.report;$('export').disabled=false;$('csv').disabled=false;$('progress').textContent=s.state==='cancelled'?'Stopped after current judge.':`Evaluation finished · ${s.report.consensus.valid_judges}/3 valid results.`;break;}
   $('cancel').disabled=s.cancel_requested;$('progress').textContent=s.cancel_requested?'Stopping after current judge…':s.active_model?`Running ${s.active_model}…`:'Switching models…';await delay(700);
  }
 }catch(e){$('progress').textContent=`${e.message} · A started job may still be running.`;}finally{jobId=null;$('evaluate').disabled=false;$('mode').disabled=false;$('prompt').disabled=false;$('cancel').disabled=true;}
};
$('cancel').onclick=async()=>{if(!jobId)return;$('cancel').disabled=true;try{await json(`/api/jobs/${encodeURIComponent(jobId)}/cancel`,{method:'POST'});$('progress').textContent='Stopping after current judge…';}catch(e){$('progress').textContent=e.message;$('cancel').disabled=false;}};
$('export').onclick=()=>{if(!last)return;const url=URL.createObjectURL(new Blob([JSON.stringify(last,null,2)],{type:'application/json'}));const a=el('a','');a.href=url;a.download='trijudge-evaluation.json';a.click();URL.revokeObjectURL(url);};render();resetAnalytics();check();modeHelp();loadTaxonomy();
