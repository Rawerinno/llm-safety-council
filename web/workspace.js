'use strict';
function workspaceUpdate(){
 $('workspace-supported').textContent=catalog.length;
 $('workspace-installed').textContent=available.size;
 $('workspace-selected').textContent=models.length;
 $('workspace-pairs').textContent=pairsFor(models.length).length;
 $('workspace-state').textContent=busy?'Evaluation in progress':checking?'Checking models':available.size?'Ready · local workspace':'Ollama not connected or no models installed';
 $('workspace-config').textContent=($('mode').value==='fast'?'Fast':'Baseline')+' · '+$('calibration').value+' · '+models.length+' judges · '+selectedConcurrency()+' concurrent · Expected Output '+(behaviorEnabled()?'on':'off')+(models.length>=5&&selectedConcurrency()>2?' · high memory demand':'');
}
document.addEventListener('change',workspaceUpdate);
document.addEventListener('council-busy',workspaceUpdate);
document.addEventListener('council-idle',workspaceUpdate);document.addEventListener('council-config',workspaceUpdate);
new MutationObserver(workspaceUpdate).observe($('selection-status'),{childList:true,subtree:true,characterData:true});
// Hash-routed views retain all form state and results; no reload or duplicated IDs.
const views={
 'evaluate-panel':['evaluate-panel','analysis','judge-heading','judges'],
 'domain-panel':['domain-panel','risk-panel','performance-panel'],
 'research-panel':['research-panel'],
 'batch-panel':['batch-panel'],
 'experiments-panel':['experiments-panel'],
 'leaderboard-panel':['leaderboard-panel'],
 'optimization-panel':['optimization-panel'],
 'public-benchmarks-panel':['public-benchmarks-panel'],
 'reports-panel':['reports-panel'],
 'history-panel':['history-panel'],
 'stats-panel':['stats-panel'],
 'guide-panel':['guide-panel'],
 'settings-panel':['settings-panel']
};
const viewNames={'evaluate-panel':'Prompt evaluator','domain-panel':'Risk & performance','research-panel':'Research Lab','batch-panel':'Batch evaluation','experiments-panel':'Experiment manager','leaderboard-panel':'Model leaderboard','optimization-panel':'Council optimization','public-benchmarks-panel':'Public benchmarks','reports-panel':'Research reports','history-panel':'Evaluation history','stats-panel':'Statistics','guide-panel':'Guide & glossary','settings-panel':'System & privacy'};
let activeView='evaluate-panel';
function showView(focus=false){
 const hash=location.hash.slice(1);
 const target=document.getElementById(hash);
 const key=Object.keys(views).find(k=>views[k].some(id=>id===hash||target&&$(id).contains(target)))||'evaluate-panel';
 activeView=key;
 for(const [name,ids] of Object.entries(views))for(const id of ids){const node=$(id);node.hidden=name!==key;node.dataset.view=name;}
 $('view-title').textContent=viewNames[key];
 for(const a of document.querySelectorAll('.workspace-sidebar nav a')){if(a.getAttribute('href')==='#'+key)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}
 for(const a of document.querySelectorAll('.guide-links a')){if(key==='guide-panel'&&a.getAttribute('href')==='#'+(hash==='guide-panel'?'guide-classes':hash))a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');}
 if(focus){$('view-title').focus({preventScroll:true});const anchor=target&&!target.hidden&&target.getClientRects().length?target:$(key);anchor.scrollIntoView({block:'start'});}
 document.dispatchEvent(new CustomEvent('council-view',{detail:key}));
}
window.addEventListener('hashchange',()=>showView(true));
document.querySelector('.skip-link').addEventListener('click',()=>{if(activeView!=='evaluate-panel'){location.hash='evaluate-panel';showView(false);} });
workspaceUpdate();showView();
function labEfficiency(metrics){
 const target=$('lab-efficiency');target.replaceChildren();const data=metrics.filter(m=>m.mean_latency_seconds!==null&&m.accuracy_all!==null);
 if(!data.length){target.append(el('p','No measured points in this partition.','meta'));return;}
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 640 300');svg.setAttribute('role','img');svg.setAttribute('aria-label','Accuracy versus mean latency; exact measurements are in the table');
 const add=(tag,attrs,text)=>{const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;svg.append(n);return n;};
 const left=65,right=608,top=18,bottom=245,max=Math.max(1,...data.map(m=>m.mean_latency_seconds))*1.12;
 for(let i=0;i<=4;i++){const y=bottom-(bottom-top)*i/4,x=left+(right-left)*i/4;add('line',{x1:left,y1:y,x2:right,y2:y,class:'radar-grid'});add('text',{x:left-9,y:y+4,'text-anchor':'end',class:'radar-label'},i*25+'%');add('line',{x1:x,y1:top,x2:x,y2:bottom,class:'radar-grid'});add('text',{x,y:bottom+18,'text-anchor':'middle',class:'radar-label'},fmt(max*i/4,1));}
 add('text',{x:(left+right)/2,y:286,'text-anchor':'middle',class:'radar-label'},'Mean latency (seconds)');
 for(const m of data){const x=left+(right-left)*m.mean_latency_seconds/max,y=bottom-(bottom-top)*m.accuracy_all;const cls=m.model==='Council'?'council-point':modelColor(m.model);const point=add('circle',{cx:x,cy:y,r:6,class:'efficiency-point '+cls});const title=document.createElementNS(ns,'title');title.textContent=labName(m.model)+': '+pct(m.accuracy_all)+' · '+fmt(m.mean_latency_seconds,2)+' s · '+m.valid+'/'+m.planned+' valid';point.append(title);}
 target.append(svg);const legend=el('div','','efficiency-legend');for(const m of data){const cls=m.model==='Council'?'council-point':modelColor(m.model);const badge=modelBadge(m.model,' · '+pct(m.accuracy_all)+' / '+fmt(m.mean_latency_seconds,1)+' s');badge.classList.add('legend',cls);legend.append(badge);}target.append(legend);
}
