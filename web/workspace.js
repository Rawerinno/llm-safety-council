'use strict';
function workspaceUpdate(){
 $('workspace-supported').textContent=catalog.length;
 $('workspace-installed').textContent=available.size;
 $('workspace-selected').textContent=models.length;
 $('workspace-pairs').textContent=pairsFor(models.length).length;
 $('workspace-state').textContent=busy?'Evaluation in progress':checking?'Checking models':available.size?'Ready · local workspace':'Ollama not connected or no models installed';
 $('workspace-config').textContent=($('mode').value==='fast'?'Fast':'Baseline')+' · '+models.length+' judges · '+selectedConcurrency()+' concurrent'+(models.length>=5&&selectedConcurrency()>2?' · high memory demand':'');
}
document.addEventListener('change',workspaceUpdate);
document.addEventListener('council-busy',workspaceUpdate);
document.addEventListener('council-idle',workspaceUpdate);
new MutationObserver(workspaceUpdate).observe($('selection-status'),{childList:true,subtree:true,characterData:true});
const links=[...document.querySelectorAll('.workspace-sidebar nav a')];
function navHighlight(){
 const eligible=links.map(a=>[a,document.querySelector(a.getAttribute('href'))]).filter(([,target])=>target&&!target.hidden&&target.getClientRects().length);
 eligible.sort((a,b)=>a[1].getBoundingClientRect().top-b[1].getBoundingClientRect().top);
 const past=eligible.filter(([,target])=>target.getBoundingClientRect().top<=145);
 const active=(past.length?past[past.length-1]:eligible[0])?.[0];
 for(const a of links){if(a===active)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');}
}
window.addEventListener('scroll',navHighlight,{passive:true});window.addEventListener('resize',navHighlight);
for(const a of links)a.addEventListener('click',event=>{const target=document.querySelector(a.getAttribute('href'));if(target?.hidden){event.preventDefault();$('research-panel').scrollIntoView();}});
workspaceUpdate();navHighlight();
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
