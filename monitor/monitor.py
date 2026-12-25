import os, json, re, hashlib, time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus
import requests, feedparser

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((Path(__file__).with_name('config.json')).read_text())
SETTINGS = json.loads((Path(__file__).with_name('settings.json')).read_text())
DATA_PATH = ROOT / 'web' / 'data.json'
USER_AGENT = os.getenv('SEC_USER_AGENT', 'MarketImpactMonitor contact admin@example.com')
TIMEOUT = 20

POSITIVE = {'beats','record','growth','expansion','approval','wins','award','investment','capacity increase','strong demand','upgrade','partnership'}
NEGATIVE = {'misses','cut','cuts','decline','weak demand','delay','ban','restriction','sanction','investigation','recall','downgrade','warning','loss','disruption','earthquake','export control'}
HIGH_SIGNAL = {'earnings','guidance','forecast','capital expenditure','capex','export control','sanction','regulation','license','license revocation','geopolitical','earthquake','fire','shutdown','capacity','fab','factory','acquisition','merger','lawsuit','investigation','重大'}


def iso(dt):
    if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()

def parse_date(entry):
    for key in ('published','updated','created'):
        val = entry.get(key)
        if val:
            try:
                dt = parsedate_to_datetime(val)
                if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc)
            except Exception: pass
    for key in ('published_parsed','updated_parsed'):
        if entry.get(key):
            return datetime.fromtimestamp(time.mktime(entry[key]), timezone.utc)
    return datetime.now(timezone.utc)

def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', str(s or ''))).strip()

def event_id(url, title):
    return hashlib.sha256((url.strip() or title.strip()).encode()).hexdigest()[:20]

def match_investments(text):
    t = text.lower()
    matched = []
    for inv in CONFIG['investments']:
        if any(k.lower() in t for k in inv['keywords']): matched.append(inv['symbol'])
    # Broad sector events can affect several monitored semiconductor names.
    sector_terms = ['semiconductor export control','chip export restriction','semiconductor equipment export','taiwan strait','taiwan earthquake','chip supply chain']
    if any(x in t for x in sector_terms):
        for s in ('ASML','TSMC','AMAT'):
            if s not in matched: matched.append(s)
    return matched

def credibility(url):
    host = re.sub(r'^www\.', '', requests.utils.urlparse(url).netloc.lower())
    if host.endswith('sec.gov'): return ('High','Regulatory filing / US regulator')
    if any(x in host for x in ['asml.com','tsmc.com','appliedmaterials.com','vanguard.com','investor.gov','bis.gov','commerce.gov','ec.europa.eu','consilium.europa.eu','gov.tw']): return ('High','Official company or government source')
    if any(x in host for x in ['reuters.com','ft.com','bloomberg.com','wsj.com','nikkei.com','cnbc.com']): return ('High','Established financial journalism')
    if any(x in host for x in ['semiengineering.com',' eetimes.com','tomshardware.com','anandtech.com']): return ('Medium','Technology / industry publication')
    if 'news.google.com' in host: return ('Unrated','News aggregator; original publisher must be checked')
    return ('Unrated','Publisher not yet independently assessed')

def source_publisher(url, fallback):
    host = re.sub(r'^www\.', '', requests.utils.urlparse(url).netloc.lower())
    return host or fallback

def fetch_rss():
    out=[]
    for feed_cfg in CONFIG['rss_feeds']:
        try:
            parsed=feedparser.parse(feed_cfg['url'])
            for e in parsed.entries[:100]:
                title=clean(e.get('title')); summary=clean(e.get('summary') or e.get('description'))
                url=e.get('link','').strip()
                source=e.get('source', {})
                publisher_url=source.get('href','') if isinstance(source, dict) else ''
                if not title or not url: continue
                published=parse_date(e)
                text=title+' '+summary
                symbols=match_investments(text)
                if not symbols: continue
                out.append({'id':event_id(url,title),'title':title,'summary':summary[:1800],'url':url,'published_at':iso(published),'publisher':source_publisher(publisher_url or url,feed_cfg['name']),'source_type':'News search / RSS','symbols':symbols})
        except Exception as ex:
            print('RSS error',feed_cfg['name'],str(ex))
    return out

def fetch_sec():
    out=[]
    headers={'User-Agent':USER_AGENT,'Accept-Encoding':'gzip, deflate','Host':'www.sec.gov'}
    for co in CONFIG['sec_companies']:
        try:
            u=f"https://data.sec.gov/submissions/CIK{co['cik']}.json"
            r=requests.get(u,headers={'User-Agent':USER_AGENT},timeout=TIMEOUT); r.raise_for_status(); data=r.json()
            rec=data.get('filings',{}).get('recent',{})
            n=len(rec.get('accessionNumber',[]))
            for i in range(min(n,80)):
                form=rec.get('form',[''])[i]
                if form not in {'6-K','20-F','8-K','10-Q','10-K','SC 13D','SC 13G','4'}: continue
                filed=rec.get('filingDate',[''])[i]
                try: dt=datetime.strptime(filed,'%Y-%m-%d').replace(tzinfo=timezone.utc)
                except: continue
                acc=rec['accessionNumber'][i].replace('-',''); doc=rec.get('primaryDocument',[''])[i]
                url=f"https://www.sec.gov/Archives/edgar/data/{int(co['cik'])}/{acc}/{doc}"
                title=f"{co['name']} filed {form} ({filed})"
                out.append({'id':event_id(url,title),'title':title,'summary':f"SEC filing form {form}. The filing itself is the primary source; review the linked document for the full disclosure.",'url':url,'published_at':iso(dt),'publisher':'sec.gov','source_type':'SEC filing','symbols':[co['symbol']],'filing_type':form})
        except Exception as ex: print('SEC error',co['symbol'],str(ex))
    return out

def score_event(e):
    text=(e.get('title','')+' '+e.get('summary','')).lower()
    neg=sum(1 for w in NEGATIVE if w in text); pos=sum(1 for w in POSITIVE if w in text)
    signals=sum(1 for w in HIGH_SIGNAL if w in text)
    official=e.get('publisher','').endswith('sec.gov') or e.get('source_type')=='SEC filing'
    # Transparent heuristic baseline, not a financial prediction.
    score=min(100, 12 + 15*signals + 8*max(neg,pos) + (12 if official else 0))
    if score>=70: severity='CRITICAL'
    elif score>=40: severity='SIGNIFICANT'
    else: severity='ROUTINE'
    direction='negative' if neg>pos else ('positive' if pos>neg else 'uncertain')
    return score,severity,direction

def ai_enrich(event):
    """Optional OpenAI-compatible endpoint. Empty config means no generated analysis."""
    api_key=os.getenv('AI_API_KEY'); base=os.getenv('AI_BASE_URL','https://api.openai.com/v1').rstrip('/'); model=os.getenv('AI_MODEL','gpt-4o-mini')
    if not api_key: return None
    prompt={
      'task':'Analyse this reported event for investment monitoring. Use only the supplied facts. Do not invent details, dates, sources, financial figures, or causal certainty. If evidence is insufficient, say so. Separate facts from interpretation. Do not recommend buying or selling.',
      'required_json_fields':['what_happened','financial_relevance','short_term_implications','long_term_implications','direction','impact_score_0_100','confidence_0_100','facts','interpretation','limitations'],
      'event':{k:event.get(k) for k in ['title','summary','url','published_at','publisher','symbols','source_type']}
    }
    try:
      r=requests.post(base+'/chat/completions',headers={'Authorization':'Bearer '+api_key,'Content-Type':'application/json'},json={'model':model,'temperature':0.1,'response_format':{'type':'json_object'},'messages':[{'role':'system','content':'Return valid JSON only. Be conservative and evidence-bound.'},{'role':'user','content':json.dumps(prompt)}]},timeout=45)
      r.raise_for_status(); content=r.json()['choices'][0]['message']['content']; return json.loads(content)
    except Exception as ex:
      print('AI analysis unavailable:',str(ex)); return None

def notify(event):
    title=f"{event['severity']}: {event['title']}"
    body=f"{', '.join(event['symbols'])} · Impact {event['impact_score']}/100 · {event['direction'].upper()}\n{event.get('what_happened') or event.get('summary','')[:350]}\n{event['url']}"
    ntfy=os.getenv('NTFY_TOPIC'); token=os.getenv('NTFY_TOKEN')
    if ntfy:
      headers={'Title':title,'Priority':'urgent' if event['severity']=='CRITICAL' else 'high' if event['severity']=='SIGNIFICANT' else 'default','Tags':'chart_with_upwards_trend' if event['direction']=='positive' else 'warning'}
      if token: headers['Authorization']='Bearer '+token
      try: requests.post('https://ntfy.sh/'+ntfy,data=body.encode(),headers=headers,timeout=15).raise_for_status()
      except Exception as ex: print('ntfy error',str(ex))
    tg=os.getenv('TELEGRAM_BOT_TOKEN'); chat=os.getenv('TELEGRAM_CHAT_ID')
    if tg and chat:
      try: requests.post(f'https://api.telegram.org/bot{tg}/sendMessage',json={'chat_id':chat,'text':title+'\n'+body,'disable_web_page_preview':True},timeout=15).raise_for_status()
      except Exception as ex: print('Telegram error',str(ex))

def main():
    now=datetime.now(timezone.utc); cutoff=now-timedelta(hours=CONFIG['lookback_hours'])
    old={'events':[]}
    if DATA_PATH.exists():
      try: old=json.loads(DATA_PATH.read_text())
      except: pass
    seen={e['id'] for e in old.get('events',[])}
    candidates=fetch_rss()+fetch_sec()
    unique={e['id']:e for e in candidates}
    events=old.get('events',[])
    for e in unique.values():
      try: pub=datetime.fromisoformat(e['published_at'].replace('Z','+00:00'))
      except: pub=now
      if pub<cutoff or e['id'] in seen: continue
      score,sev,direction=score_event(e)
      ai=ai_enrich(e) if score>=35 else None
      if ai:
        e['analysis']=ai
        score=max(0,min(100,int(ai.get('impact_score_0_100',score))))
        direction=ai.get('direction',direction)
        sev='CRITICAL' if score>=70 else 'SIGNIFICANT' if score>=40 else 'ROUTINE'
      e.update({'impact_score':score,'severity':sev,'direction':direction,'confidence':(ai or {}).get('confidence_0_100',35),'analysis_mode':'AI-assisted' if ai else 'Rule-based preliminary screening','credibility':credibility(e['url'])[0],'credibility_note':credibility(e['url'])[1],'detected_at':iso(now)})
      if not ai:
        e['analysis']={'what_happened':e['summary'] or 'The headline was detected; inspect the original source for details.','financial_relevance':'Potential relevance inferred from monitored company and keywords. No financial conclusion has been established.','short_term_implications':'Not assessed automatically; verify the original report and market reaction.','long_term_implications':'Not assessed automatically; evaluate against company filings and operating results.','direction':direction,'impact_score_0_100':score,'confidence_0_100':35,'facts':['Headline and source URL were collected.'],'interpretation':['Severity is a transparent keyword-based screening estimate, not a validated financial model.'],'limitations':['No AI provider configured; this is preliminary triage only.']}
      events.insert(0,e)
      if (sev=='CRITICAL' and SETTINGS.get('alerts',{}).get('critical',True)) or (sev=='SIGNIFICANT' and SETTINGS.get('alerts',{}).get('significant',True)): notify(e)
    events=sorted(events,key=lambda x:x.get('published_at',''),reverse=True)[:SETTINGS.get('max_events',CONFIG['max_events'])]
    DATA_PATH.parent.mkdir(parents=True,exist_ok=True)
    DATA_PATH.write_text(json.dumps({'updated_at':iso(now),'events':events},ensure_ascii=False,indent=2))
    print(f"Saved {len(events)} events; {len(unique)} unique candidates; {sum(1 for e in events if e.get('severity')=='CRITICAL')} critical in history")

if __name__=='__main__': main()
