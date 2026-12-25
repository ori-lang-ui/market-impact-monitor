const $=s=>document.querySelector(s);
let allEvents=[];
let deferredInstall=null;
const saved=JSON.parse(localStorage.getItem('mim-settings')||'{}');
['critical','significant','routine'].forEach(k=>{const el=$('#'+k+'Toggle');if(el&&saved[k]!==undefined)el.checked=saved[k]});
if(saved.channel)$('#channelSelect').value=saved.channel;

function esc(s=''){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function date(s){try{return new Date(s).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})}catch{return s||'Date unavailable'}}
function analysis(e){return e.analysis||{what_happened:e.summary||'No summary supplied.',financial_relevance:'Not assessed.',short_term_implications:'Not assessed.',long_term_implications:'Not assessed.'}}
function card(e){
 const a=analysis(e);
 const facts=(a.facts||[]).map(x=>'<li>'+esc(x)+'</li>').join('');
 const interp=(a.interpretation||[]).map(x=>'<li>'+esc(x)+'</li>').join('');
 const limits=(a.limitations||[]).map(x=>'<li>'+esc(x)+'</li>').join('');
 const signals=(e.matched_signals||[]).map(x=>'<span class="chip">'+esc(x.category.replaceAll('_',' '))+'</span>').join('');
 return '<article class="event">'+
 '<div class="event-head"><div><div class="event-meta">'+esc(e.publisher_name||e.publisher||'Unknown publisher')+' · '+date(e.published_at)+' · '+esc(e.source_quality||'Unverified')+' source</div><h3>'+esc(e.title)+'</h3></div><span class="severity '+esc(e.severity)+'">'+esc(e.severity)+'</span></div>'+
 '<div class="chips">'+(e.symbols||[]).map(s=>'<span class="chip">'+esc(s)+'</span>').join('')+'<span class="chip">'+esc(e.direction||'uncertain').toUpperCase()+'</span><span class="chip">'+esc(e.analysis_mode||'Preliminary screening')+'</span></div>'+
 '<div class="score">Screening score: '+(Number(e.impact_score)||0)+'/100 <span class="event-meta">· Evidence confidence: '+(Number(e.confidence)||0)+'/100</span></div>'+
 '<p class="event-summary">'+esc(a.what_happened||e.summary||'Open the source for details.')+'</p>'+
 '<a href="'+esc(e.url)+'" target="_blank" rel="noopener noreferrer">Open collected source ↗</a>'+
 '<details class="event-details"><summary>Assessment, matched signals and limitations</summary><div class="analysis-grid">'+
 '<div><h4>WHY IT MAY MATTER</h4><p>'+esc(a.financial_relevance||'Not assessed.')+'</p></div>'+
 '<div><h4>SHORT-TERM REVIEW</h4><p>'+esc(a.short_term_implications||'Not assessed.')+'</p></div>'+
 '<div><h4>LONG-TERM REVIEW</h4><p>'+esc(a.long_term_implications||'Not assessed.')+'</p></div>'+
 '<div><h4>FACTS COLLECTED</h4><ul>'+(facts||'<li>See the source.</li>')+'</ul></div>'+
 '<div><h4>RULES MATCHED</h4><div class="chips">'+(signals||'<span class="chip">No high-signal category</span>')+'</div><ul>'+(interp||'<li>Low-information item.</li>')+'</ul></div>'+
 '<div><h4>LIMITATIONS</h4><ul>'+(limits||'<li>Verify primary evidence and context.</li>')+'</ul></div>'+
 '</div><p class="event-meta">Feed: '+esc(e.source_feed||'Not specified')+' · Type: '+esc(e.source_type||'Not specified')+' · Detected: '+date(e.detected_at)+' · '+esc(e.source_quality_note||'')+'</p></details></article>';
}
function render(){
 const sev=$('#severityFilter').value,tick=$('#tickerFilter').value,q=$('#searchInput').value.toLowerCase();
 const filtered=allEvents.filter(e=>(sev==='ALL'||e.severity===sev)&&(tick==='ALL'||(e.symbols||[]).includes(tick))&&((e.title+' '+e.summary+' '+e.publisher+' '+(e.publisher_name||'')).toLowerCase().includes(q)));
 $('#events').innerHTML=filtered.length?filtered.map(card).join(''):'<div class="empty">No events match these filters. This does not mean there are no market risks; it means no matching items are in the collected event history.</div>';
}
async function load(){
 try{
  const r=await fetch('data.json?t='+Date.now(),{cache:'no-store'});
  if(!r.ok)throw Error('No data file yet');
  const d=await r.json();allEvents=d.events||[];
  const sys=d.system||{};
  $('#updated').textContent='Updated '+date(d.updated_at);
  $('#criticalCount').textContent=allEvents.filter(e=>e.severity==='CRITICAL').length;
  $('#significantCount').textContent=allEvents.filter(e=>e.severity==='SIGNIFICANT').length;
  $('#routineCount').textContent=allEvents.filter(e=>e.severity==='ROUTINE').length;
  $('#totalCount').textContent=allEvents.length;
  if(sys.rss_feeds_total){
   $('#systemStatus').textContent=sys.last_run_status==='ok'?'Collection healthy':'Collection partially degraded';
   const details=$('#systemDetails');
   if(details)details.textContent=sys.rss_feeds_ok+'/'+sys.rss_feeds_total+' RSS feeds healthy · '+(sys.candidates_this_run||0)+' raw candidates · '+(sys.deduplicated_candidates||0)+' duplicates removed · '+(sys.new_events_this_run||0)+' new records · Free rule-based mode';
  }else{$('#systemStatus').textContent='Data feed connected';}
  render();
 }catch(e){
  $('#events').innerHTML='<div class="empty">No monitoring data has been published yet. Run the GitHub Actions workflow once after setup.</div>';
  $('#systemStatus').textContent='Awaiting first collection run';
 }
}
['severityFilter','tickerFilter','searchInput'].forEach(id=>$('#'+id).addEventListener('input',render));
$('#refreshBtn').onclick=load;
$('#saveSettings').onclick=()=>{
 const v={critical:$('#criticalToggle').checked,significant:$('#significantToggle').checked,routine:$('#routineToggle').checked,channel:$('#channelSelect').value};
 localStorage.setItem('mim-settings',JSON.stringify(v));
 alert('Saved on this device only. These controls do not change GitHub server-side alert delivery; edit monitor/settings.json in the repository to change actual alert rules.');
};
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();deferredInstall=e;$('#installBtn').classList.remove('hidden')});
$('#installBtn').onclick=async()=>{if(deferredInstall){deferredInstall.prompt();await deferredInstall.userChoice;deferredInstall=null;$('#installBtn').classList.add('hidden')}};
if('serviceWorker'in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}));
load();
