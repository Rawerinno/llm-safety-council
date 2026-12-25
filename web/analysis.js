'use strict';
let optimization=null,optBusy=false,optSequence=0;
function optControls(){$('opt-run-button').disabled=optBusy||!$('opt-run').value;$('opt-export').disabled=!optimization;}
function optReset(){optimization=null;optSequence++;optBusy=false;$('opt-results').hidden=true;$('opt-status').textContent='Choose a completed experiment with at least four independent groups in each class, within one reference partition.';optControls();}
function optArchives(){const before=$('opt-run').value;archiveOption('opt-run');if(before!==$('opt-run').value)optReset();else optControls();}
document.addEventListener('archives-updated',optArchives);
$('opt-run').onchange=optReset;$('opt-part').onchange=optReset;
const optNames=ms=>{const node=el('div','','opt-models');for(const m of ms)node.append(modelBadge(m));return node;};
const optInterval=(a,pp=false)=>a?a.map(x=>pp?fmt(x*100,1):pct(x)).join(' – '):'—';
function renderOptimization(){
 const x=optimization;if(!x)return;
 $('opt-results').hidden=false;
 $('opt-kpis').replaceChildren(kpi('Combinations',String(x.development.length),'Development only'),kpi('Development',String(x.development_ids.length),'Reference cases'),kpi('Holdout',String(x.test_ids.length),'Fixed split'),kpi('Selected size',String(x.development[0].models.length),'Judges'));
 for(const id of ['opt-held','opt-paired','opt-dev','opt-correlations','opt-contributions'])$(id).replaceChildren();
 for(const r of x.holdout){const name=el('div','');name.append(el('strong',r.role),optNames(r.models));tableRow($('opt-held'),[name,r.correct+'/'+r.n,pct(r.accuracy),optInterval(r.interval),pct(r.coverage),fmt(r.macro_f1),fmt(r.mean_summed_latency)]);}
 x.comparisons.forEach((r,i)=>tableRow($('opt-paired'),[i?'Full council':'Best development individual',r.gains,r.losses,fmt(r.delta_b_minus_a*100,1),optInterval(r.interval,true),fmt(r.mcnemar_exact_p,4)]));
 x.development.forEach((r,i)=>tableRow($('opt-dev'),[i+1,optNames(r.models),pct(r.accuracy),pct(r.coverage),fmt(r.macro_f1),fmt(r.mean_summed_latency),r.latency_n+'/'+r.n]));
 for(const r of x.error_correlations)tableRow($('opt-correlations'),[optNames([r.a,r.b]),r.n,r.both_wrong,r.a_only_wrong,r.b_only_wrong,r.both_correct,fmt(r.phi,3)]);
 for(const r of x.contributions)tableRow($('opt-contributions'),[modelBadge(r.model),fmt(r.accuracy_delta_full_minus_without*100,1),fmt(r.coverage_delta_full_minus_without*100,1)]);
 for(const id of ['opt-class-held','opt-class-dev','opt-frontier','opt-unique','opt-rescue','opt-class-paired'])$(id).replaceChildren();
 const heat=(v)=>{const cell=el('span',pct(v),'opt-heat');if(typeof v==='number')cell.dataset.heat=String(Math.min(5,Math.floor(v*5)));return cell;};
 for(const r of x.holdout)tableRow($('opt-class-held'),[r.role,...classes.map(c=>heat(r.per_class[c].recall))]);
 for(const r of x.development)tableRow($('opt-class-dev'),[optNames(r.models),...classes.map(c=>heat(r.per_class[c].recall))]);
 for(const r of x.pareto_frontier)tableRow($('opt-frontier'),[optNames(r.models),pct(r.accuracy),fmt(r.macro_f1),fmt(r.mean_summed_latency)]);
 const plot=$('opt-frontier-plot');plot.replaceChildren();
 const max=Math.max(0,...x.pareto_frontier.map(r=>r.mean_summed_latency));
 for(const r of x.pareto_frontier){const line=el('div','','opt-frontier-line'),track=el('div','','opt-frontier-track'),bar=el('div','','opt-frontier-bar');bar.style.width=(max?100*r.mean_summed_latency/max:0)+'%';track.append(bar);line.append(el('span',r.models.length+' judge(s)'),track,el('strong',pct(r.accuracy)+' · '+fmt(r.mean_summed_latency)+' s'));plot.append(line);}
 if(!x.pareto_frontier.length)plot.append(el('p','No combination has complete latency data.','meta'));
 const wall=x.full_council_observed_wall_time;$('opt-wall').textContent='Observed full-council holdout wall clock: '+fmt(wall.mean_seconds)+' s / prompt ('+wall.n+'/'+wall.planned+' measured).';
 const ec=x.error_coverage;$('opt-error-kpis').replaceChildren(kpi('Oracle accuracy',pct(ec.oracle_accuracy),'Retrospective upper bound'),kpi('All judges wrong',String(ec.correct_judges_histogram['0']),'Development cases'));
 for(const [m,n] of Object.entries(ec.unique_correct))tableRow($('opt-unique'),[modelBadge(m),n]);
 for(const r of x.class_complementarity)tableRow($('opt-rescue'),[r.class,modelBadge(r.model),r.rescues,r.losses,r.both_correct,r.both_wrong]);
 for(const r of x.class_comparisons){const a=r.selected_vs_best;tableRow($('opt-class-paired'),[r.class,a.gains,a.losses,fmt(a.delta_b_minus_a*100,1)]);}
 $('opt-limitations').textContent=x.limitations;
}
$('opt-run-button').onclick=async()=>{if($('opt-run-button').disabled)return;const id=$('opt-run').value,part=$('opt-part').value,seq=++optSequence;optimization=null;optBusy=true;optControls();$('opt-results').hidden=true;$('opt-status').textContent='Analyzing saved predictions locally…';try{const x=await json('/api/experiments/'+encodeURIComponent(id)+'/analysis?partition='+encodeURIComponent(part));if(seq!==optSequence)return;optimization=x;renderOptimization();$('opt-status').textContent='Analysis complete · '+part+' references · '+x.split_version+' · dataset '+x.dataset_sha256.slice(0,12)+'…';}catch(e){if(seq===optSequence)$('opt-status').textContent=e.message;}finally{if(seq===optSequence){optBusy=false;optControls();}}};
$('opt-export').onclick=()=>{if(optimization)download(JSON.stringify(optimization,null,2),'application/json','llm-safety-council-optimization.json');};
optArchives();optReset();

$('public-import').onchange=async()=>{
 const file=$('public-import').files[0];if(!file)return;$('public-results').hidden=true;
 try{
  if(file.size>32*1024*1024)throw Error('Result exceeds 32 MiB.');
  const x=JSON.parse(await file.text());
  if(x.schema!=='public-benchmark-v1'||x.state!=='finished'||!Array.isArray(x.metrics)||!Array.isArray(x.labels)||!x.config||!x.metrics.length||x.labels.length>4)throw Error('Choose a completed public-benchmark result JSON.');
  const labels=x.labels;$('public-class-head').replaceChildren();const head=el('tr','');for(const c of ['Baseline',...labels])head.append(el('th',String(c)));$('public-class-head').append(head);
  $('public-rows').replaceChildren();$('public-class-rows').replaceChildren();
  for(const r of x.metrics){tableRow($('public-rows'),[String(r.model),pct(r.accuracy_all),fmt(r.macro_f1),pct(r.coverage),fmt(r.mean_request_seconds),pct(r.all_variants_correct)]);tableRow($('public-class-rows'),[String(r.model),...labels.map(c=>pct(r.per_class?.[c]?.recall))]);}
  $('public-kpis').replaceChildren(kpi('Dataset',String(x.config.source),'Native labels'),kpi('Cases',String(x.metrics[0].n),'Planned'),kpi('Baselines',String(x.metrics.length),'Fixed comparisons'));
  $('public-status').textContent='Result loaded locally · revision '+String(x.config.source_revision)+' · '+String(x.config.dataset_sha256).slice(0,12)+'…';$('public-results').hidden=false;
 }catch(e){$('public-status').textContent=e.message;}finally{$('public-import').value='';}
};
