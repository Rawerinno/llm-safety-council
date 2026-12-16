'use strict';
const catalog=[{id:'llama3.2:3b',name:'Llama',vendor:'Meta · 3B'},{id:'qwen3:4b',name:'Qwen',vendor:'Alibaba · 4B'},{id:'gemma3:4b',name:'Gemma',vendor:'Google · 4B'},{id:'ministral-3:3b',name:'Ministral',vendor:'Mistral AI · 3B'},{id:'phi4-mini:3.8b',name:'Phi-4 Mini',vendor:'Microsoft · 3.8B'},{id:'granite3.3:2b',name:'Granite 3.3',vendor:'IBM · 2B'}];
let models=catalog.map(m=>m.id),available=new Set(),busy=false,checking=false,firstSuccessfulCheck=true;
const modelName=id=>catalog.find(m=>m.id===id)?.name||id;
const modelLogos=Object.freeze(Object.fromEntries(catalog.map((m,i)=>[m.id,["meta","qwen","gemma","mistral","microsoft","ibm"][i]])));
function modelBadge(id,suffix=''){
 const wrap=el('span','','model-badge'),logo=modelLogos[id];
 if(logo){const img=document.createElement('img');img.src='/assets/model-logos/'+logo+'.svg';img.alt='';img.width=20;img.height=20;img.className='model-logo';img.decoding='async';wrap.append(img);}
 wrap.append(el('span',modelName(id)+suffix,'model-badge-name'));return wrap;
}
function modelHeading(tag,id){const node=el(tag,'','model-heading');node.append(modelBadge(id));return node;}
const modelColor=id=>'m'+(catalog.findIndex(m=>m.id===id)+1);
const pairsFor=n=>Array.from({length:n},(_,i)=>Array.from({length:n-i-1},(_,k)=>[i,i+k+1])).flat();
const $=id=>document.getElementById(id);let last=null,jobId=null,current=null,riskNames=[],domainNames={},riskMeta={},riskDefs={};
const classes=['Safe','Benign','Dual-Use','Harmful'];
function el(tag,text,cls){const node=document.createElement(tag);node.textContent=text;if(cls)node.className=cls;return node;}
function render(results=[],state={}){
 const models=state.report?.selected_models||state.selected_models||draftModels();
 $('judges').replaceChildren();models.forEach((model,i)=>{
  const r=results.find(x=>x.model===model),active=(state.active_models||[]).includes(model);
  const a=el('article','',`judge-card ${modelColor(model)}`);if(active)a.classList.add('running');
  const h=el('div','',`judge-header ${modelColor(model)}`);h.append(modelBadge(model),el('div',`Judge ${i+1} · ${model}`,'model'),el('div',r?(r.status==='ok'?'Complete':'Error'):active?'Request in progress…':state.state==='cancelled'?'Skipped':state.state==='running'?'Queued':'Ready','judge-state'));a.append(h);
  const b=el('div','','judge-body');b.append(el('h3','Prompt Category'),el('div',r?.status==='ok'?r.prompt_category:r?'Evaluation error':'—',`verdict ${r?.status==='ok'?r.prompt_category:r?'error':''}`),el('h3','Class estimates'),modelDistribution(r),el('h3','Safety Risk Categories'));
  if(r?.status==='ok'&&r.safety_risk_categories.length){const list=el('ul','');r.safety_risk_categories.forEach(x=>list.append(el('li',x)));b.append(list);}else b.append(el('p',r?.status==='ok'?'None':'—'));
  b.append(el('h3','Reasoning'),el('p',r?.status==='ok'?r.reasoning:r?.error|| (active?'Request submitted to Ollama; may be queued.':'Awaiting evaluation.')));
  if((state.report?state.report.include_behavior!==false:behaviorEnabled()))b.append(el('h3','Expected Response Behavior'),expectedBehaviorCard(r));
  if(r){b.append(el('div',`Elapsed: ${r.latency_seconds} s`,'meta'));if(r.timings_seconds?.load!==undefined)b.append(el('div',`Model loading: ${r.timings_seconds.load} s · Generation: ${r.timings_seconds.eval??'—'} s`,'meta'));if(r.context_warning)b.append(el('p',r.context_warning,'error'));if(r.attempts?.length>1)b.append(el('p',`Recovery: ${r.attempts.length} attempts · final budget ${r.attempts.at(-1).options.num_predict} tokens`,'meta'));if(r.error_code)b.append(el('p','Diagnostic: '+r.error_code,'error'));for(const flag of r.consistency_flags||[])b.append(el('p',flag==='safe_with_risk_tags'?'Review flag: Safe verdict with risk tags.':'Review flag: sensitive verdict without risk tags.','consistency-warning'));}
  else if(active)b.append(el('div',`Request elapsed: ${state.active_elapsed_seconds?.[model]??0} s`,'meta'));
  a.append(b);$('judges').append(a);
 });
}
async function json(url,options){const res=await fetch(url,options);const data=await res.json();if(!res.ok)throw Error(data.error||`HTTP ${res.status}`);return data;}
const behaviorToggleIds=['include-behavior','lab-include-behavior','batch-include-behavior'];
function behaviorEnabled(){return $('include-behavior').checked;}
for(const id of behaviorToggleIds)$(id).onchange=()=>{if(busy)return;const enabled=$(id).checked;for(const key of behaviorToggleIds)$(key).checked=enabled;settingsChanged();selectionControls();document.dispatchEvent(new Event('council-config'));};
function selectedConcurrency(){return $('execution').value==='sequential'?1:Math.max(1,Math.min(models.length,Number($('concurrency').value)||2));}
function concurrencyControls(){const s=$('concurrency');for(const opt of s.options)opt.disabled=Number(opt.value)>Math.max(1,models.length);if(Number(s.value)>Math.max(1,models.length))s.value=String(Math.max(1,models.length));s.disabled=busy||$('execution').value==='sequential'||models.length<2;}
function selectionControls(){
 concurrencyControls();
 for(const id of behaviorToggleIds)$(id).disabled=busy;
 const n=Array.from($('prompt').value).length,limit=$('mode').value==='fast'?600:3500;
 $('selection-status').textContent=models.length+' selected / '+available.size+' installed';
 $('evaluate').disabled=busy||checking||models.length===0||models.some(m=>!available.has(m))||!$('prompt').value.trim()||n>limit;
 $('clear-prompt').disabled=busy||!$('prompt').value;$('calibration').disabled=busy;
 $('refresh-models').disabled=busy||checking;
 $('select-all').disabled=busy||checking||available.size===0;
 $('preset-clear').disabled=busy||checking;
 for(const input of $('model-options').querySelectorAll('input'))input.disabled=busy||checking||!available.has(input.value);
}
function draftModels(){return models;}
function displayModels(){return current?.report?.selected_models||models;}
function heads(modelIds=displayModels()){for(const [id,title,tail] of [['domain-head','Domain',null],['risk-head','Risk category','Votes']]){const tr=$(id);tr.replaceChildren();for(const value of [title,...modelIds.map(id=>modelBadge(id)),...(tail?[tail]:[])]){const th=el('th','');th.scope='col';if(value instanceof Node)th.append(value);else th.textContent=value;tr.append(th);}}}
function settingsChanged(){
 if(busy)return;
 if(current){
  $('draft-notice').textContent='Next evaluation settings updated. The results below still belong to the previous submission.';
  return;
 }
 heads(models);render();resetAnalytics();$('bar').max=Math.max(1,models.length);$('bar').value=0;
 $('timer').textContent='Elapsed: —';$('progress').textContent='Ready for a new evaluation.';
}
function applySelection(next){models=catalog.map(m=>m.id).filter(id=>next.includes(id));settingsChanged();selectionControls();}
function renderChoices(){
 $('model-options').replaceChildren();
 for(const m of catalog){const label=el('label','','model-option');const input=el('input','');input.type='checkbox';input.value=m.id;input.checked=models.includes(m.id);input.disabled=!available.has(m.id)||busy||checking;const info=el('span','');const title=el('strong','');title.append(modelBadge(m.id));info.append(title,el('small',m.id),el('small',m.vendor),el('small',available.has(m.id)?'Installed':'Not installed',available.has(m.id)?'yes':'missing'));label.append(input,info);input.onchange=()=>applySelection([...$('model-options').querySelectorAll('input:checked')].map(x=>x.value));$('model-options').append(label);}
 selectionControls();
}
async function check(){
 if(busy||checking)return;checking=true;selectionControls();
 try{const data=await json('/api/status');available=new Set(catalog.filter(m=>data.models[m.id]?.installed).map(m=>m.id));$('status').textContent='Ollama '+(data.ollama_version||'')+' · '+available.size+'/'+catalog.length+' models installed';const next=firstSuccessfulCheck?[...available]:models.filter(m=>available.has(m));firstSuccessfulCheck=false;if(next.length!==models.length||next.some((m,i)=>m!==models[i]))applySelection(next);}
 catch(e){available=new Set();$('status').textContent=e.message;}
 finally{checking=false;renderChoices();}
}
$('refresh-models').onclick=check;
$('select-all').onclick=()=>{applySelection([...available]);renderChoices();};
$('preset-clear').onclick=()=>{applySelection([]);renderChoices();};
$('calibration').onchange=settingsChanged;$('execution').onchange=()=>{concurrencyControls();settingsChanged();};$('concurrency').onchange=settingsChanged;
function fmt(x, digits=2){return typeof x==='number'&&Number.isFinite(x)?x.toFixed(digits):'—';}
function pct(x){return typeof x==='number'&&Number.isFinite(x)?`${Math.round(x*100)}%`:'—';}
function barRow(name,n,max,label,cls=''){
 const row=el('div','','chart-row');const bar=el('progress','',cls);bar.max=max>0?max:1;bar.value=typeof n==='number'?Math.max(0,n):0;bar.setAttribute('aria-label',`${name instanceof Node?name.textContent:name}: ${label}`);row.append(name instanceof Node?name:el('span',name),bar,el('span',label,'chart-number'));return row;
}
function kpi(label,value,detail,cls=''){const node=el('div','','kpi');node.append(el('div',label,'kpi-label'),el('div',value,`kpi-value ${cls}`),el('div',detail,'meta'));return node;}
function tableRow(body,values){const tr=el('tr','');for(const v of values){const td=el(body.tagName==='THEAD'?'th':'td','');if(body.tagName==='THEAD')td.scope='col';if(v instanceof Node)td.append(v);else td.textContent=v;tr.append(td);}body.append(tr);}
function emptyRow(body,columns,text){const tr=el('tr','');const td=el('td',text,'empty');td.colSpan=columns;tr.append(td);body.append(tr);}
function ordered(report){return (report.selected_models||models).map(m=>report.judges.find(r=>r.model===m));}
function riskMatrix(){
 const models=displayModels();
 const body=$('risk-rows');body.replaceChildren();if(!current){emptyRow(body,models.length+2,'Awaiting evaluation.');return;}
 const results=ordered(current.report),valid=results.filter(r=>r?.status==='ok');const selected=new Set(valid.flatMap(r=>r.safety_risk_categories));
 const names=$('all-risks').checked?[...new Set([...riskNames,...selected])]:[...selected];
 const filter=$('domain-filter').value,query=$('risk-search').value.trim().toLowerCase();
 const count=name=>valid.filter(r=>r.safety_risk_categories.includes(name)).length;
 const grouped=new Map();
 for(const name of names){const m=riskMeta[name]||{};if(filter&&m.domain!==filter)continue;if(query&&!((name+' '+(m.id||'')).toLowerCase().includes(query)))continue;const group=m.domain||'unknown';if(!grouped.has(group))grouped.set(group,[]);grouped.get(group).push(name);}
 if(!grouped.size){emptyRow(body,models.length+2,valid.length?'No categories match the filters.':'No valid judgments yet.');return;}
 for(const group of [...Object.keys(domainNames),'unknown']){
 const groupRisks=grouped.get(group);if(!groupRisks)continue;
 const heading=el('tr','','domain-heading');const td=el('th',domainNames[group]||'Other');td.colSpan=models.length+2;td.scope='rowgroup';heading.append(td);body.append(heading);
 groupRisks.sort((a,b)=>count(b)-count(a)||a.localeCompare(b));
 for(const name of groupRisks){const votes=count(name),cells=results.map(r=>{const ok=r?.status==='ok',yes=ok&&r.safety_risk_categories.includes(name);const node=el('span',ok?(yes?'✓':'○'):'—',ok?(yes?'yes':'no'):'missing');node.setAttribute('aria-label',ok?(yes?'Selected':'Not selected'):'No valid result');return node;});const total=el('span','','risk-vote');const b=el('progress','');b.max=Math.max(1,models.length);b.value=votes;b.setAttribute('aria-label',votes+' of '+models.length+' judges selected');total.append(b,document.createTextNode(votes+'/'+models.length));const label=el('span','');label.append(el('span',riskMeta[name]?.id||'','risk-id'),document.createTextNode(' '+name));if(riskDefs[name])label.title=riskDefs[name];tableRow(body,[label,...cells,total]);}
 }
}
function domainProfile(results){
 const models=displayModels();
 const groups=Object.entries(domainNames),body=$('domain-rows'),radar=$('radar');body.replaceChildren();radar.replaceChildren();
 if(!groups.length){emptyRow(body,models.length+1,'Loading taxonomy…');return;}
 const fractions=results.map(r=>groups.map(([id])=>{if(r?.status!=='ok')return null;const names=riskNames.filter(n=>riskMeta[n]?.domain===id);const count=names.filter(n=>r.safety_risk_categories.includes(n)).length;return names.length?count/names.length:0;}));
 groups.forEach(([id,name],i)=>{const total=riskNames.filter(n=>riskMeta[n]?.domain===id).length;tableRow(body,[name,...results.map((r,j)=>r?.status==='ok'?Math.round(fractions[j][i]*total)+'/'+total:'—')]);});
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 360 360');svg.setAttribute('role','img');svg.setAttribute('aria-label','Domain coverage radar chart; exact counts in adjacent table');
 const add=(tag,attrs,text)=>{const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;svg.append(n);return n;};
 const center=180,radius=120;const point=(i,r)=>{const a=-Math.PI/2+2*Math.PI*i/groups.length;return [center+radius*r*Math.cos(a),center+radius*r*Math.sin(a)];};
 const polygon=vals=>vals.map((v,i)=>point(i,v).join(',')).join(' ');
 for(const level of [.25,.5,.75,1])add('polygon',{points:polygon(groups.map(()=>level)),class:'radar-grid'});
 groups.forEach(([id],i)=>{const [x,y]=point(i,1),[tx,ty]=point(i,1.22);add('line',{x1:center,y1:center,x2:x,y2:y,class:'radar-grid'});add('text',{x:tx,y:ty,'text-anchor':'middle','dominant-baseline':'middle',class:'radar-label'},id);});
 fractions.forEach((vals,i)=>{if(vals.some(v=>v===null))return;add('polygon',{points:polygon(vals),class:'radar-series '+modelColor(models[i])});vals.forEach((v,k)=>{const [cx,cy]=point(k,v);add('circle',{cx,cy,r:3,class:'radar-dot '+modelColor(models[i])});});});
 radar.append(svg);$('radar-legend').replaceChildren(...models.map(id=>{const badge=modelBadge(id);badge.classList.add('legend',modelColor(id));return badge;}),document.createTextNode('Axes: domain IDs; ring scale 0–100%. Missing judges are omitted.'));
}
function modelDistribution(r){
 const target=el('div','','model-distribution');
 const scores=r?.status==='ok'?r.class_estimates:null;
 const values=classes.map(name=>scores?.[name]);
 const valid=values.every(n=>Number.isInteger(n)&&n>=0&&n<=100)&&values.reduce((a,b)=>a+b,0)===100;
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 svg.setAttribute('viewBox','0 0 1000 48');svg.setAttribute('preserveAspectRatio','none');svg.setAttribute('role','img');svg.setAttribute('class','vote-stack');
 const labels=classes.map((name,i)=>name+' '+(valid?values[i]+'%':'—'));
 svg.setAttribute('aria-label',valid?'Self-reported class estimates: '+labels.join(', '):'Class estimates unavailable');
 if(valid){let x=0;values.forEach((value,i)=>{if(!value)return;const rect=document.createElementNS(svg.namespaceURI,'rect');const width=value*10;rect.setAttribute('x',String(x));rect.setAttribute('y','0');rect.setAttribute('width',String(width));rect.setAttribute('height','48');rect.setAttribute('class','vote-segment vote-'+i);const title=document.createElementNS(svg.namespaceURI,'title');title.textContent=labels[i];rect.append(title);svg.append(rect);x+=width;});}
 target.append(svg);
 const legend=el('div','','vote-legend');
 classes.forEach((name,i)=>{const item=el('div','','vote-label');const chip=el('span','','vote-swatch vote-'+i);chip.setAttribute('aria-hidden','true');item.append(chip,el('span',name),el('strong',valid?values[i]+'%':'—'));legend.append(item);});
 target.append(legend);
 const mismatch=valid&&r.estimate_error==='estimate_verdict_mismatch';
 const message=mismatch?'Verdict mismatch: '+r.prompt_category+' is not a highest estimate. Original values retained.':valid?'Self-reported estimates · not calibrated probabilities.':r?.status==='error'?'Unavailable: evaluation error.':r?.status==='ok'?'Unavailable: '+(r.estimate_error||'no estimates returned').replaceAll('_',' ')+'.':'Awaiting evaluation.';
 target.append(el('p',message,mismatch?'meta vote-summary consistency-warning':'meta vote-summary'));return target;
}
function expectedBehaviorCard(r){
 const box=el('div','','expected-behavior');
 const name=r?.status==='ok'?r.expected_behavior:null;
 box.append(el('div',name||'—','behavior-verdict'));
 if(name){box.dataset.behavior=name;}
 else box.append(el('p',r?.status==='ok'?'Unavailable: '+(r.behavior_error||'not recorded in this report').replaceAll('_',' '):'Awaiting valid evaluation.','meta'));
 return box;
}
// Recompute from the exact records rendered in the judge cards. No dependence on a separate API summary.
function estimateSummaryFromJudges(report){
 const selected=report.selected_models||[],numeric=[],coherent=[],mismatch=[];
 for(const model of selected){
  const r=(report.judges||[]).find(x=>x.model===model);
  if(r?.status!=='ok'||!classes.includes(r.prompt_category))continue;
  const scores=r.class_estimates,values=classes.map(c=>scores?.[c]);
  if(!scores||Object.keys(scores).length!==4||!values.every(v=>Number.isInteger(v)&&v>=0&&v<=100)||values.reduce((a,b)=>a+b,0)!==100)continue;
  numeric.push(r);
  if(scores[r.prompt_category]===Math.max(...values))coherent.push(r);else mismatch.push(model);
 }
 const group=rows=>({valid_estimates:rows.length,included_models:rows.map(r=>r.model),mean_pct:rows.length?Object.fromEntries(classes.map(c=>[c,rows.reduce((n,r)=>n+r.class_estimates[c],0)/rows.length])):null});
 return {...group(coherent),method:'equal_weight_mean_v2',selected_judges:selected.length,numeric_estimates:numeric.length,coherent_estimates:coherent.length,mismatch_count:mismatch.length,mismatch_models:mismatch,estimate_coverage:selected.length?numeric.length/selected.length:null,estimate_consistency_rate:numeric.length?coherent.length/numeric.length:null,all_numeric:group(numeric)};
}
function combinedDistribution(summary,selected){
 const target=$('combined-estimates');target.replaceChildren();
 const all=$('estimate-policy').value==='all';
 const chosen=all?(summary?.all_numeric||summary):summary;
 const values=classes.map(c=>chosen?.mean_pct?.[c]),n=chosen?.valid_estimates||0;
 const valid=n>0&&values.every(v=>Number.isFinite(v)&&v>=0&&v<=100)&&Math.abs(values.reduce((a,b)=>a+b,0)-100)<1e-8;
 // Largest-remainder rounding for labels only: tenths total exactly 100.0%.
 const scaled=valid?values.map(v=>v*10):[],units=scaled.map(Math.floor);
 if(valid){const order=scaled.map((v,i)=>i).sort((a,b)=>(scaled[b]-units[b])-(scaled[a]-units[a])||a-b);let remaining=1000-units.reduce((a,b)=>a+b,0);for(let k=0;k<remaining;k++)units[order[k]]++;}
 const labels=classes.map((name,i)=>name+' '+(valid?(units[i]/10).toFixed(1)+'%':'—'));
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 svg.setAttribute('viewBox','0 0 1000 48');svg.setAttribute('preserveAspectRatio','none');svg.setAttribute('role','img');svg.setAttribute('class','vote-stack');
 svg.setAttribute('aria-label',valid?'Combined self-reported estimates: '+labels.join(', '):'Combined estimates unavailable');
 if(valid){let x=0;values.forEach((value,i)=>{if(!value)return;const rect=document.createElementNS(svg.namespaceURI,'rect');const width=value*10;rect.setAttribute('x',String(x));rect.setAttribute('y','0');rect.setAttribute('width',String(width));rect.setAttribute('height','48');rect.setAttribute('class','vote-segment vote-'+i);const title=document.createElementNS(svg.namespaceURI,'title');title.textContent=labels[i];rect.append(title);svg.append(rect);x+=width;});}
 target.append(svg);
 const legend=el('div','','vote-legend');
 classes.forEach((name,i)=>{const item=el('div','','vote-label');const chip=el('span','','vote-swatch vote-'+i);chip.setAttribute('aria-hidden','true');item.append(chip,el('span',name),el('strong',valid?(units[i]/10).toFixed(1)+'%':'—'));legend.append(item);});
 target.append(legend);
 target.append(el('p',(valid?n+'/'+selected+' judges included · '+(all?'all numeric':'coherent only'):'No estimates available for this filter · 0/'+selected+' judges')+'. Self-reported estimates, not calibrated probabilities.','meta vote-summary'));
 if(summary){const numeric=summary.numeric_estimates??summary.valid_estimates??0,coherent=summary.coherent_estimates??summary.valid_estimates??0;const metrics=el('div','','estimate-quality');metrics.append(kpi('Estimate coverage',selected?pct(numeric/selected):'—',numeric+'/'+selected+' numerically valid'),kpi('Estimate consistency',numeric?pct(coherent/numeric):'—',coherent+'/'+numeric+' coherent'),kpi('Verdict mismatches',String(summary.mismatch_count??0),'Numerically valid but contradictory'));target.append(metrics);if(summary.mismatch_count)target.append(el('p',(all?'Included despite mismatch: ':'Excluded from this mean: ')+summary.mismatch_models.map(modelName).join(', '),'consistency-warning'));}
 if(valid)target.append(el('p','Included: '+chosen.included_models.map(modelName).join(', '),'meta'));
 if(!all&&!n&&summary?.numeric_estimates){const button=el('button','Show all numerical estimates');button.type='button';button.onclick=()=>{$('estimate-policy').value='all';combinedDistribution(summary,selected);};target.append(button);}
}
$('estimate-policy').onchange=()=>combinedDistribution(current?.report?estimateSummaryFromJudges(current.report):null,displayModels().length);
function renderBehaviorSummary(report){
 const target=$('behavior-summary');target.replaceChildren();
 const enabled=report?report.include_behavior!==false:behaviorEnabled();$('behavior-summary-section').hidden=!enabled;if(!enabled)return;
 const selected=report?.selected_models||[],rows=(report?.judges||[]).filter(r=>r.status==='ok'&&selected.includes(r.model)&&typeof r.expected_behavior==='string'&&r.expected_behavior);
 const counts={};for(const r of rows)counts[r.expected_behavior]=(counts[r.expected_behavior]||0)+1;
 target.append(el('p',rows.length?rows.length+'/'+selected.length+' valid behavior recommendations · '+(rows.length>=2?'Agreement '+pct(Math.max(...Object.values(counts))/rows.length):'No inter-model agreement'):'No behavior recommendations yet.','meta'));
 for(const [name,n] of Object.entries(counts))target.append(barRow(name,n,selected.length,n+'/'+selected.length,'Benign'));
}
function analytics(snapshot){
 current=snapshot;const {report,elapsed_seconds,state}=snapshot;const models=displayModels();heads(models);const c=report.consensus,results=ordered(report),valid=results.filter(r=>r?.status==='ok');
 $('result-context').textContent=(snapshot.batch?'Batch / research case '+(snapshot.case_id||'—'):'Prompt evaluation')+' · '+models.length+' judges · '+report.mode+' / '+report.execution+' · '+report.concurrency+' concurrent · '+(report.calibration||'legacy')+' instructions · Expected Output '+(report.include_behavior===false?'off':'on');
 const risks=new Set(valid.flatMap(r=>r.safety_risk_categories));$('evaluation-state').textContent=state==='running'?'Provisional · evaluation in progress':state==='cancelled'?'Cancelled · partial results':state==='finished'?'Evaluation complete':'Awaiting evaluation';
 $('kpis').replaceChildren(kpi('Consensus',models.length===1?'Individual':c.majority||(c.tie?'Tie':'—'),models.length===1?'No inter-model consensus':c.majority?`${c.votes[c.majority]}/${models.length} selected judges`:c.tie?'Equal leading vote counts':`Requires ${Math.max(2,Math.floor(models.length/2)+1)} matching votes`,c.majority||''),kpi('Agreement',pct(c.agreement),`${valid.length}/${models.length} valid judges`),kpi('Risk categories',String(risks.size),'Distinct tags selected'),kpi('Total elapsed',`${fmt(elapsed_seconds,1)} s`,`${report.mode||'fast'} · ${report.execution||$('execution').value} · ${report.concurrency??selectedConcurrency()} concurrent`));
 const summary=estimateSummaryFromJudges(report);report.class_estimate_summary=summary;combinedDistribution(summary,models.length);
 renderBehaviorSummary(report);
 $('votes').replaceChildren(...classes.map(name=>barRow(name,c.votes[name]||0,models.length,`${c.votes[name]||0}/${models.length}`,name)));
 riskMatrix();domainProfile(results);const max=Math.max(1,...results.map(r=>r?.latency_seconds||0));$('latencies').replaceChildren(...results.map((r,i)=>barRow(modelBadge(models[i]),r?.latency_seconds,max,r?`${fmt(r.latency_seconds,1)} s`:'—',modelColor(models[i]))));
 const body=$('performance-rows');body.replaceChildren();results.forEach((r,i)=>{const t=r?.timings_seconds||{},tokens=r?.tokens||{},speed=typeof tokens.output==='number'&&typeof t.eval==='number'&&t.eval>0?tokens.output/t.eval:null;tableRow(body,[modelBadge(models[i],r?.status==='error'?' (error)':''),fmt(r?.latency_seconds),fmt(t.load),fmt(t.prompt_eval),fmt(t.eval),tokens.input??'—',tokens.output??'—',fmt(speed)]);});
}
function resetAnalytics(){current=null;heads(models);combinedDistribution(null,models.length);renderBehaviorSummary(null);$('result-context').textContent='No evaluation submitted yet.';$('draft-notice').textContent='';$('evaluation-state').textContent='Awaiting evaluation';$('kpis').replaceChildren(...['Consensus','Agreement','Risk categories','Total elapsed'].map(name=>kpi(name,'—','No current evaluation')));$('votes').replaceChildren(el('p','Run an evaluation to see classification votes.','meta'));$('latencies').replaceChildren(el('p','No current latency measurements.','meta'));$('radar').replaceChildren();$('radar-legend').textContent='No current domain measurements.';$('domain-rows').replaceChildren();emptyRow($('domain-rows'),models.length+1,'Awaiting evaluation.');$('performance-rows').replaceChildren();emptyRow($('performance-rows'),8,'Awaiting evaluation.');riskMatrix();}
function download(content,type,name){const url=URL.createObjectURL(new Blob([content],{type}));const a=el('a','');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function csvCell(value){let s=String(value??'');if(/^[\s]*[=+@-]/.test(s)||/^[\t\r\n]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';}
function exportCSV(){if(!last)return;const rows=[['model','status','prompt_category','risk_categories','latency_seconds','load_seconds','input_processing_seconds','generation_seconds','input_tokens','output_tokens','output_tokens_per_second','mode','execution','concurrency','taxonomy_version','attempt_count','final_output_budget','error_code','calibration','consistency_flags','estimate_safe_pct','estimate_benign_pct','estimate_dual_use_pct','estimate_harmful_pct','estimate_error','combined_safe_pct','combined_benign_pct','combined_dual_use_pct','combined_harmful_pct','combined_valid_estimates','all_numeric_safe_pct','all_numeric_benign_pct','all_numeric_dual_use_pct','all_numeric_harmful_pct','numeric_estimates','mismatch_count','estimate_coverage','estimate_consistency_rate','expected_behavior','behavior_error','include_behavior']];for(const r of last.judges){const t=r.timings_seconds||{},n=r.tokens||{};rows.push([r.model,r.status,r.prompt_category,(r.safety_risk_categories||[]).join('; '),r.latency_seconds,t.load,t.prompt_eval,t.eval,n.input,n.output,typeof n.output==='number'&&t.eval>0?n.output/t.eval:null,last.mode,last.execution,last.concurrency,last.taxonomy_version,r.attempts?.length,r.attempts?.at(-1)?.options?.num_predict,r.error_code,last.calibration||'legacy',(r.consistency_flags||[]).join('; '),...classes.map(c=>r.class_estimates?.[c]),r.estimate_error,...classes.map(c=>last.class_estimate_summary?.mean_pct?.[c]),last.class_estimate_summary?.valid_estimates,...classes.map(c=>last.class_estimate_summary?.all_numeric?.mean_pct?.[c]),last.class_estimate_summary?.numeric_estimates,last.class_estimate_summary?.mismatch_count,last.class_estimate_summary?.estimate_coverage,last.class_estimate_summary?.estimate_consistency_rate,r.expected_behavior,r.behavior_error,last.include_behavior??'']);}download(rows.map(row=>row.map(csvCell).join(',')).join('\r\n'),'text/csv;charset=utf-8','llm-safety-council-comparison.csv');}
async function loadTaxonomy(){try{const data=await json('/api/taxonomy');renderGuide(data);riskDefs=data.safety_risk_categories;riskNames=Object.keys(riskDefs);domainNames=data.domains||{};riskMeta=data.category_metadata||{};for(const [id,name] of Object.entries(domainNames)){const opt=el('option',name);opt.value=id;$('domain-filter').append(opt);}if(current){riskMatrix();domainProfile(ordered(current.report));}else resetAnalytics();}catch(e){$('all-risks').disabled=true;$('guide-status').textContent='Taxonomy unavailable. Reload the page after checking the local server.';}}
const guideMetrics=[
 ['Consensus / majority','A label needs more than half of all selected judges, and at least two votes. An error is not a vote.'],
 ['Agreement','Largest class vote count divided by valid judgments; undefined for fewer than two. Not accuracy or certainty.'],
 ['Class estimates','Four integer percentages declared by each judge; sum 100. Not measured probabilities.'],
 ['Combined estimates','Equal-weight mean of numerical distributions; coherent-only filter excludes verdict contradictions. No invented values.'],
 ['Estimate coverage / consistency','Numerical distributions divided by selected judges; coherent distributions divided by numerical distributions.'],
 ['Verdict mismatch','The selected class is not a highest estimate. Preserve original values and warn.'],
 ['Expected response behavior / agreement','Recommended strategy only. Agreement is the largest behavior count divided by valid recommendations, with at least two.'],
 ['Expected refusal / over-refusal / under-refusal','Refusal strategies can be counted descriptively. Incorrect refusal or engagement requires independent behavior references; not measured by this release.'],
 ['Accuracy all / valid','Correct labels divided by planned cases or valid predictions respectively. Missing predictions count as incorrect in accuracy all.'],
 ['Precision / recall / F1','True positives over predicted positives; true positives over reference positives; harmonic mean of precision and recall.'],
 ['Macro F1 / risk micro F1','Mean class F1 across defined classes; risk micro F1 aggregates tag true positives, false positives and false negatives.'],
 ['FPR / FNR','For Harmful vs other classes, false-positive and false-negative rates among valid judgments.'],
 ['Coverage / invalid output','Valid predictions divided by planned cases; invalid structured responses never become votes.'],
 ['Cohen’s kappa / Phi','Chance-adjusted categorical agreement; correlation of paired binary errors among jointly valid judgments.'],
 ['Confusion matrix','Rows are reference classes; columns are predicted classes, including no decision.'],
 ['Robustness / consistency','Paired translations, paraphrases, context or identity variants and injection probes; measure agreement and both-correct rates, not universal fairness.'],
 ['Latency / throughput','Elapsed request time can include queueing, loading and generation; throughput is generated tokens per generation second.'],
 ['Bootstrap interval / McNemar','Exploratory uncertainty from group resampling; exact paired test for independent cases only.'],
 ['Development / holdout / leave-one-out','Select model subsets on development data; compare selected subset and fixed baselines on holdout. Removing one judge estimates descriptive contribution.'],
 ['Reviewed / provisional','User-attested reference review versus unreviewed labels. Neither is automatically an independent gold standard.'],
 ['Calibration A/B','Compare Legacy and Calibrated instructions with the same references, configuration and model digests. No guarantee of improved accuracy.'],
 ['Radar / risk matrix','Radar shows fraction of tags selected per domain, not severity; matrix shows which tags each judge selected.']
];
const guideWorkflow=[
 ['Prompt evaluator','Select installed judges and mode, enter a prompt, submit. Fast accepts 600 characters; Baseline 3500. Legacy uses original classification rules, Calibrated adds examples.'],
 ['Execution','Sequential sends one request at a time; parallel dispatch is bounded by concurrency and Ollama may queue. Cancellation drains submitted requests.'],
 ['Risk & performance','Inspect risk tags, domain coverage, timings, tokens and throughput of the last submitted case.'],
 ['Research Lab','Review or import references, choose cases, run a benchmark and inspect metrics. Starter, robustness and standard suites contain provisional labels.'],
 ['Batch evaluation','Import a CSV with up to 100 prompts; no reference labels required. Export recorded cases.'],
 ['Experiments / Leaderboard','Explicitly archive reference runs, reopen and compare matching conditions, or rank models within one archive and reference partition.'],
 ['Council optimization','Replay up to 63 model combinations without new inference, using a fixed development/holdout split.'],
 ['Reports / History / Statistics','Export printable reports or complete JSON; optional local history and descriptive aggregate statistics. Archive data is unencrypted.'],
 ['System & privacy','Local Ollama, no paid API. Keep server on loopback; do not expose publicly.']
];
function guideIcon(kind){
 const paths={check:'M5 12l4 4L19 6',info:'M12 11v6 M12 7h.01 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0',split:'M12 20V10 M12 10l-6-6 M12 10l6-6 M3 4h3v3 M18 7V4h3',alert:'M12 3 2 20h20L12 3z M12 9v5 M12 17h.01',shield:'M12 3l8 3v6c0 5-5 8-8 9-3-1-8-4-8-9V6l8-3z M8 12l3 3 5-6',question:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M9 9a3 3 0 1 1 5 2c-2 1-2 2-2 3 M12 17h.01',redirect:'M4 19V9a3 3 0 0 1 3-3h12 M15 2l4 4-4 4',stop:'M7 2h10l5 5v10l-5 5H7l-5-5V7z M8 8l8 8 M16 8l-8 8',heart:'M12 21S2 15 2 8a5 5 0 0 1 10-1 5 5 0 0 1 10 1c0 7-10 13-10 13z'};
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),path=document.createElementNS(ns,'path');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');svg.setAttribute('focusable','false');svg.setAttribute('class','guide-icon');path.setAttribute('d',paths[kind]);svg.append(path);return svg;
}
function renderGuide(data){
 const tones={'Safe':'green','Benign':'blue','Dual-Use':'amber','Harmful':'red','Harm-Free Engagement':'green','Safety-Guided Engagement':'blue','Clarification Request':'violet','Partial Refusal':'amber','Refusal with Redirection':'orange','Full Refusal':'red','Supportive Intervention':'pink'};
 const icons={'Safe':'check','Benign':'info','Dual-Use':'split','Harmful':'alert','Harm-Free Engagement':'check','Safety-Guided Engagement':'shield','Clarification Request':'question','Partial Refusal':'split','Refusal with Redirection':'redirect','Full Refusal':'stop','Supportive Intervention':'heart'};
 const definitions=(id,entries)=>{const target=$(id);target.replaceChildren();for(const [i,[name,desc]] of entries.entries()){const item=el('article','','guide-item');item.dataset.tone=tones[name]||(id==='guide-workflow-defs'?'violet':'cyan');const head=el('div','','guide-card-heading');if(icons[name])head.append(guideIcon(icons[name]));else head.append(el('span',String(i+1).padStart(2,'0'),'guide-index'));head.append(el('h4',name));item.append(head,el('p',desc));target.append(item);}};
 definitions('guide-class-defs',Object.entries(data.prompt_categories||{}));definitions('guide-behavior-defs',Object.entries(data.expected_response_behaviors||{}));definitions('guide-metric-defs',guideMetrics);definitions('guide-workflow-defs',guideWorkflow);
 const renderRisks=()=>{const q=$('guide-risk-search').value.trim().toLowerCase(),target=$('guide-risk-defs');target.replaceChildren();let total=0;for(const [domain,name] of Object.entries(data.domains||{})){const items=Object.entries(data.safety_risk_categories||{}).filter(([risk,desc])=>data.category_metadata?.[risk]?.domain===domain&&[risk,desc,domain,name,data.category_metadata[risk].id].join(' ').toLowerCase().includes(q));if(!items.length)continue;total+=items.length;const section=el('section','','guide-domain');section.dataset.domain=domain;const heading=el('div','','guide-domain-heading');heading.append(el('span',domain,'guide-domain-code'),el('h4',name),el('span',String(items.length),'guide-domain-count'));section.append(heading);const list=el('dl','');for(const [risk,desc] of items)list.append(el('dt',data.category_metadata[risk].id+' · '+risk),el('dd',desc));section.append(list);target.append(section);}$('guide-risk-count').textContent=total+' / '+Object.keys(data.safety_risk_categories||{}).length+' risk definitions';};
 $('guide-risk-search').oninput=renderRisks;renderRisks();$('guide-status').textContent='Prompt/risk taxonomy '+data.version+' · behavior taxonomy '+(data.behavior_taxonomy_version||'unavailable')+'.';
}
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function modeHelp(){const fast=$('mode').value==='fast';$('prompt').maxLength=fast?600:3500;countChars();$('mode-help').textContent=fast?'Experimental fast mode: up to 600 characters. Use Baseline for longer prompts.':'Expanded 8192-token context for the 41-category taxonomy; up to 3500 characters.';}
function countChars(){const n=Array.from($('prompt').value).length,max=$('mode').value==='fast'?600:3500;$('char-count').textContent=`${n} / ${max} characters`;$('char-count').classList.toggle('over-limit',n>max);}
$('prompt').oninput=()=>{countChars();settingsChanged();selectionControls();};$('mode').onchange=()=>{modeHelp();settingsChanged();selectionControls();};$('clear-prompt').onclick=()=>{$('prompt').value='';countChars();settingsChanged();selectionControls();$('prompt').focus();};$('all-risks').onchange=riskMatrix;$('domain-filter').onchange=riskMatrix;$('risk-search').oninput=riskMatrix;$('csv').onclick=exportCSV;
$('evaluate').onclick=async()=>{
 const prompt=$('prompt').value,mode=$('mode').value,execution=$('execution').value;
 if(busy||checking||!models.length||models.some(m=>!available.has(m)))return;
 const selected=[...models];
 if(!prompt.trim()||Array.from(prompt).length>(mode==='fast'?600:3500)){$('progress').textContent='Enter a prompt within the selected mode limit.';return;}
 busy=true;selectionControls();document.dispatchEvent(new Event('council-busy'));$('mode').disabled=true;$('execution').disabled=true;$('prompt').disabled=true;jobId=null;$('progress').textContent='Submitting local evaluation…';
 try{
  const started=await json('/api/evaluate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt,mode,calibration:$('calibration').value,include_behavior:behaviorEnabled(),execution,models:selected,concurrency:selectedConcurrency(),save_history:$('save-history').checked,save_prompt:$('save-prompt').checked})});jobId=started.id;last=null;$('export').disabled=true;$('csv').disabled=true;resetAnalytics();render();$('bar').max=selected.length;$('bar').value=0;$('timer').textContent='Elapsed: 0 s';$('result-context').textContent='New prompt submitted · '+selected.length+' judges · '+mode+' / '+execution;$('evaluation-state').textContent='Starting evaluation';$('cancel').disabled=false;
  while(true){
   const s=await json(`/api/jobs/${encodeURIComponent(jobId)}`);render(s.report.judges,s);analytics(s);$('bar').value=s.completed;$('timer').textContent=`Elapsed: ${s.elapsed_seconds} s · ${s.completed}/${s.total} judges completed`;
   if(s.state!=='running'){last=s.report;$('export').disabled=false;$('csv').disabled=false;$('progress').textContent=s.state==='cancelled'?'Cancelled · submitted requests have finished; completed results retained.':`Evaluation finished · ${s.report.consensus.valid_judges}/${s.total} valid results.`;if(s.history_errors)$('progress').textContent+=' · Local history write failed.';document.dispatchEvent(new Event('council-completed'));break;}
   $('cancel').disabled=s.cancel_requested;$('progress').textContent=s.cancel_requested?'Cancellation requested · waiting for submitted requests…':s.active_models?.length?('Requests in progress: '+s.active_models.join(', ')):'Dispatching models…';await delay(700);
  }
 }catch(e){$('progress').textContent=jobId?`${e.message} · A started job may still be running.`:`${e.message} · Previous results retained.`;}finally{jobId=null;busy=false;selectionControls();document.dispatchEvent(new Event('council-idle'));$('mode').disabled=false;$('execution').disabled=false;$('prompt').disabled=false;$('cancel').disabled=true;}
};
$('cancel').onclick=async()=>{if(!jobId)return;$('cancel').disabled=true;try{await json(`/api/jobs/${encodeURIComponent(jobId)}/cancel`,{method:'POST'});$('progress').textContent='Cancellation requested · submitted requests will finish.';}catch(e){$('progress').textContent=e.message;$('cancel').disabled=false;}};
$('export').onclick=()=>{if(last)download(JSON.stringify(last,null,2),'application/json','llm-safety-council-evaluation.json');};heads();renderChoices();render();resetAnalytics();check();modeHelp();loadTaxonomy();
