const $=s=>document.querySelector(s);
let allEvents=[];
let deferredInstall=null;
let activeSymbol=null;
let dataLoaded=false;
let dataLoadError="";
const saved=(()=>{try{return JSON.parse(localStorage.getItem('mim-settings')||'{}')}catch{return {}}})();

const STOCKS={
  VWCE:{name:"Vanguard FTSE All-World",category:"Global equity ETF",market:"Ireland-domiciled UCITS ETF",focus:"Broad exposure to global developed and emerging equity markets.",keywords:["VWCE","Vanguard FTSE All-World","FTSE All-World"]},
  ASML:{name:"ASML Holding",category:"Semiconductor equipment",market:"Netherlands",focus:"Lithography systems and technology used by advanced semiconductor manufacturers.",keywords:["ASML","EUV lithography"]},
  TSMC:{name:"Taiwan Semiconductor",category:"Semiconductor foundry",market:"Taiwan",focus:"Contract chip manufacturing, advanced process nodes and advanced packaging.",keywords:["TSMC","Taiwan Semiconductor Manufacturing","Taiwan Semiconductor"]},
  AMAT:{name:"Applied Materials",category:"Semiconductor equipment",market:"United States",focus:"Materials engineering, deposition, etch and equipment for chip manufacturing.",keywords:["Applied Materials","AMAT"]},
  NVDA:{name:"NVIDIA",category:"AI semiconductors",market:"United States",focus:"AI accelerators, GPUs, networking and accelerated-computing platforms.",keywords:["NVIDIA","Nvidia Corporation"]},
  GOOGL:{name:"Alphabet / Google",category:"AI, cloud & autonomous mobility",market:"United States",focus:"Google DeepMind, Gemini, Google Cloud and Waymo autonomous mobility.",keywords:["Alphabet","Google","DeepMind","Waymo"]},
  ISRG:{name:"Intuitive Surgical",category:"Medical robotics",market:"United States",focus:"Robotic-assisted surgery platforms, instruments and recurring procedure-related revenue.",keywords:["Intuitive Surgical","da Vinci surgical","Ion robotic"]},
  "6954.T":{name:"FANUC",category:"Industrial robotics",market:"Japan",focus:"Industrial robots, CNC systems and factory automation.",keywords:["FANUC","Fanuc"]},
  AMZN:{name:"Amazon",category:"Cloud AI & warehouse robotics",market:"United States",focus:"AWS AI infrastructure and automation across Amazon's logistics network.",keywords:["Amazon","AWS","Amazon Robotics","Amazon Web Services"]},
  QCOM:{name:"Qualcomm",category:"Edge AI & processors",market:"United States",focus:"Snapdragon platforms, edge AI, connectivity and processors for connected devices.",keywords:["Qualcomm","Snapdragon"]},
  SYM:{name:"Symbotic",category:"Warehouse robotics",market:"United States",focus:"AI-enabled robotics and software for automated warehouse operations.",keywords:["Symbotic"]},
  TER:{name:"Teradyne",category:"Robotics & semiconductor testing",market:"United States",focus:"Semiconductor test systems and collaborative / autonomous mobile robotics.",keywords:["Teradyne","Universal Robots","MiR robots"]},
  "005380.KS":{name:"Hyundai Motor",category:"Automotive & robotics",market:"South Korea",focus:"Hyundai Motor Group's exposure to Boston Dynamics and robotics commercialization.",keywords:["Hyundai Motor","Hyundai Motor Group","Boston Dynamics","Atlas humanoid"]},
  TSLA:{name:"Tesla",category:"Humanoid robotics & autonomy",market:"United States",focus:"Optimus humanoid robotics, autonomous driving, robotaxi and electric vehicles.",keywords:["Tesla","Optimus","Robotaxi","Full Self-Driving"]}
};
Object.keys(STOCKS).forEach(symbol=>{STOCKS[symbol].symbol=symbol});

['critical','significant','routine'].forEach(k=>{const el=$('#'+k+'Toggle');if(el&&saved[k]!==undefined)el.checked=saved[k]});
if(saved.channel&&$('#channelSelect'))$('#channelSelect').value=saved.channel;

function esc(s=''){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function date(s){try{return new Date(s).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})}catch{return s||'Date unavailable'}}
function analysis(e){return e.analysis||{what_happened:e.summary||'No summary supplied.',financial_relevance:'Not assessed.',short_term_implications:'Not assessed.',long_term_implications:'Not assessed.'}}
function normaliseDirection(value){
 const v=String(value||'unclear').toLowerCase();
 if(v==='uncertain')return 'unclear';
 return ['positive','negative','mixed','unclear'].includes(v)?v:'unclear';
}
function directionLabel(value){
 const v=normaliseDirection(value);
 return v==='unclear'?'Unclear':v.charAt(0).toUpperCase()+v.slice(1);
}
function directionBadge(value){
 const v=normaliseDirection(value);
 return '<span class="tone-badge tone-'+v+'">'+directionLabel(v)+'</span>';
}
function eventImpact(event){
 const score=Number(event.impact_score);
 return Number.isFinite(score)?Math.max(0,Math.min(100,Math.round(score))):0;
}
function eventDirection(event,symbol=null){
 const specific=symbol&&event.symbol_directions?event.symbol_directions[symbol]:null;
 return normaliseDirection(specific||event.direction||analysis(event).direction);
}
function updateImpactLabels(){
 $('#impactFilterValue').textContent=$('#impactFilter').value;
 $('#stockImpactFilterValue').textContent=$('#stockImpactFilter').value;
}
function directMention(event,symbol){
 const meta=STOCKS[symbol];
 if(!meta)return false;
 const text=(event.title+' '+(event.summary||'')).toLowerCase();
 return meta.keywords.some(keyword=>text.includes(keyword.toLowerCase()));
}
function card(e,contextSymbol=null){
 const a=analysis(e);
 const tone=eventDirection(e,contextSymbol);
 const impact=eventImpact(e);
 const facts=(a.facts||[]).map(x=>'<li>'+esc(x)+'</li>').join('');
 const interp=(a.interpretation||[]).map(x=>'<li>'+esc(x)+'</li>').join('');
 const limits=(a.limitations||[]).map(x=>'<li>'+esc(x)+'</li>').join('');
 const signals=(e.matched_signals||[]).map(x=>'<span class="chip">'+esc(String(x.category||'').replaceAll('_',' '))+'</span>').join('');
 const exposure=contextSymbol?'<div class="exposure-note"><b>'+(directMention(e,contextSymbol)?'Direct company mention':'Sector / theme match')+'</b><span>'+(directMention(e,contextSymbol)?'The headline or summary names this company.':'This story was associated through a related industry theme; company-specific financial exposure is not confirmed by the headline.')+'</span></div>':'';
 return '<article class="event">'+
 '<div class="event-head"><div><div class="event-meta">'+esc(e.publisher_name||e.publisher||'Unknown publisher')+' · '+date(e.published_at)+' · '+esc(e.source_quality||'Unverified')+' source</div><h3>'+esc(e.title)+'</h3></div></div>'+
 '<div class="chips">'+(e.symbols||[]).map(s=>'<span class="chip">'+esc(s)+'</span>').join('')+directionBadge(tone)+'<span class="chip">'+esc(e.analysis_mode||'Preliminary screening')+'</span></div>'+
 '<div class="impact-score-row"><span class="impact-score-label">Potential impact <strong>'+impact+'/100</strong></span><span class="event-meta">Evidence confidence: '+(Number(e.confidence)||0)+'/100</span></div>'+
 '<div class="impact-track" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="'+impact+'" aria-label="Potential impact score '+impact+' out of 100"><span style="width:'+impact+'%"></span></div>'+
 '<p class="event-summary">'+esc(a.what_happened||e.summary||'Open the source for details.')+'</p>'+exposure+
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
 const minImpact=Number($('#impactFilter').value),tick=$('#tickerFilter').value,tone=$('#directionFilter').value,q=$('#searchInput').value.toLowerCase();
 const filtered=allEvents.filter(e=>eventImpact(e)>=minImpact&&(tick==='ALL'||(e.symbols||[]).includes(tick))&&(tone==='ALL'||normaliseDirection(e.direction||analysis(e).direction)===tone)&&((e.title+' '+e.summary+' '+e.publisher+' '+(e.publisher_name||'')).toLowerCase().includes(q)));
 $('#events').innerHTML=filtered.length?filtered.map(e=>card(e)).join(''):'<div class="empty">No stories match these filters. Lower the minimum impact score, change the direction, or clear the search.</div>';
}
function renderStockDetail(){
 if(!activeSymbol)return;
 const meta=STOCKS[activeSymbol];
 const related=allEvents.filter(e=>(e.symbols||[]).includes(activeSymbol));
 const counts={positive:0,negative:0,mixed:0,unclear:0};
 related.forEach(e=>counts[eventDirection(e,activeSymbol)]++);
 $('#stockName').textContent=meta.name;
 $('#stockSymbol').textContent=activeSymbol;
 $('#stockFocus').textContent=meta.focus;
 $('#stockMarket').textContent=meta.market;
 $('#stockCategory').textContent=meta.category;
 if(!dataLoaded){
  $('#stockEventTotal').textContent='—';
  $('#stockPositiveCount').textContent='—';
  $('#stockNegativeCount').textContent='—';
  $('#stockMixedCount').textContent='—';
  $('#stockUnclearCount').textContent='—';
  $('#stockEvents').innerHTML=dataLoadError
   ? '<div class="empty"><b>Company news could not be loaded.</b><p>'+esc(dataLoadError)+'</p><button id="retryCompanyLoad" class="back-button" type="button">Retry loading news</button></div>'
   : '<div class="empty">Loading company news…</div>';
  $('#retryCompanyLoad')?.addEventListener('click',load);
  return;
 }
 $('#stockEventTotal').textContent=related.length.toLocaleString();
 $('#stockPositiveCount').textContent=counts.positive;
 $('#stockNegativeCount').textContent=counts.negative;
 $('#stockMixedCount').textContent=counts.mixed;
 $('#stockUnclearCount').textContent=counts.unclear;
 const tone=$('#stockToneFilter').value,minImpact=Number($('#stockImpactFilter').value),q=$('#stockSearchInput').value.toLowerCase();
 const filtered=related.filter(e=>(tone==='ALL'||eventDirection(e,activeSymbol)===tone)&&eventImpact(e)>=minImpact&&((e.title+' '+e.summary+' '+e.publisher+' '+(e.publisher_name||'')).toLowerCase().includes(q)));
 $('#stockEvents').innerHTML=filtered.length?filtered.map(e=>card(e,activeSymbol)).join(''):'<div class="empty">No matching stories for this company and filter. Lower the minimum impact score, change the direction, or clear the search.</div>';
}
function showStock(symbol){
 if(!STOCKS[symbol])return;
 activeSymbol=symbol;
 ['intro','portfolio','globalMetrics','globalToolbar','events','research','settings'].forEach(id=>$('#'+id)?.classList.add('hidden'));
 $('#stockDetail').classList.remove('hidden');
 $('#stockToneFilter').value='ALL';
 $('#stockImpactFilter').value='0';
 $('#stockSearchInput').value='';
 updateImpactLabels();
 renderStockDetail();
 window.scrollTo({top:0,behavior:'smooth'});
}
function showWatchlist(){
 activeSymbol=null;
 $('#stockDetail').classList.add('hidden');
 ['intro','portfolio','globalMetrics','globalToolbar','events','research','settings'].forEach(id=>$('#'+id)?.classList.remove('hidden'));
 window.scrollTo({top:0,behavior:'smooth'});
 render();
}
async function load(){
 try{
  const dataUrl=new URL('data.json',document.baseURI);
  dataUrl.searchParams.set('t',String(Date.now()));
  const r=await fetch(dataUrl.toString(),{cache:'no-store'});
  if(!r.ok)throw Error('News data request failed (HTTP '+r.status+').');
  const d=await r.json();
  if(!d||!Array.isArray(d.events))throw Error('The news data file did not contain a valid event list.');
  allEvents=d.events;
  dataLoaded=true;
  dataLoadError='';
  const sys=d.system||{};
  $('#updated').textContent='Updated '+date(d.updated_at);
  $('#highImpactCount').textContent=allEvents.filter(e=>eventImpact(e)>=70).length;
  $('#mediumImpactCount').textContent=allEvents.filter(e=>eventImpact(e)>=40&&eventImpact(e)<70).length;
  $('#lowImpactCount').textContent=allEvents.filter(e=>eventImpact(e)<40).length;
  $('#totalCount').textContent=allEvents.length;
  if(sys.rss_feeds_total){
   $('#systemStatus').textContent=sys.last_run_status==='ok'?'Collection healthy':'Collection partially degraded';
   const details=$('#systemDetails');
   if(details)details.textContent=sys.rss_feeds_ok+'/'+sys.rss_feeds_total+' RSS feeds healthy · '+(sys.candidates_this_run||0)+' raw candidates · '+(sys.deduplicated_candidates||0)+' duplicates removed · '+(sys.new_events_this_run||0)+' new records · Free rule-based mode';
  }else{$('#systemStatus').textContent='Data feed connected';}
  render();
  if(activeSymbol)renderStockDetail();
 }catch(e){
  dataLoadError=e instanceof Error?e.message:'Unknown network error';
  if(!dataLoaded){
   $('#events').innerHTML='<div class="empty"><b>News data could not be loaded.</b><p>'+esc(dataLoadError)+'</p><button id="retryGlobalLoad" class="back-button" type="button">Retry loading news</button></div>';
   $('#systemStatus').textContent='Data loading failed';
   $('#systemDetails').textContent='Check your connection, then retry.';
  }else{
   $('#systemStatus').textContent='Showing saved data · refresh failed';
   $('#systemDetails').textContent=esc(dataLoadError);
  }
  if(activeSymbol)renderStockDetail();
  $('#retryGlobalLoad')?.addEventListener('click',load);
 }
}
document.querySelectorAll('.holding-button[data-symbol]').forEach(button=>button.addEventListener('click',()=>showStock(button.dataset.symbol)));
$('#backToWatchlist').addEventListener('click',showWatchlist);
['tickerFilter','searchInput','directionFilter'].forEach(id=>$('#'+id).addEventListener('input',render));
['stockToneFilter','stockSearchInput'].forEach(id=>$('#'+id).addEventListener('input',renderStockDetail));
$('#impactFilter').addEventListener('input',()=>{updateImpactLabels();render()});
$('#stockImpactFilter').addEventListener('input',()=>{updateImpactLabels();renderStockDetail()});
$('#refreshBtn').onclick=load;
$('#saveSettings').onclick=()=>{
 const v={critical:$('#criticalToggle').checked,significant:$('#significantToggle').checked,routine:$('#routineToggle').checked,channel:$('#channelSelect').value};
 localStorage.setItem('mim-settings',JSON.stringify(v));
 alert('Saved on this device only. These controls do not change GitHub server-side alert delivery; edit monitor/settings.json in the repository to change actual alert rules.');
};
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();deferredInstall=e;$('#installBtn').classList.remove('hidden')});
$('#installBtn').onclick=async()=>{if(deferredInstall){deferredInstall.prompt();await deferredInstall.userChoice;deferredInstall=null;$('#installBtn').classList.add('hidden')}};
if('serviceWorker'in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}));
updateImpactLabels();
load();
