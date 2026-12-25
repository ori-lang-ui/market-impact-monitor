import os, json, requests
from pathlib import Path
from datetime import datetime, timedelta, timezone
ROOT=Path(__file__).resolve().parents[1]
settings=json.loads((Path(__file__).with_name('settings.json')).read_text())
if not settings.get('alerts',{}).get('routine_daily_digest',True):
    print('Routine digest disabled in monitor/settings.json'); raise SystemExit(0)
p=ROOT/'web'/'data.json'
data=json.loads(p.read_text()) if p.exists() else {'events':[]}
cut=datetime.now(timezone.utc)-timedelta(hours=24)
items=[]
for e in data.get('events',[]):
    if e.get('severity')!='ROUTINE': continue
    try: dt=datetime.fromisoformat(e['published_at'].replace('Z','+00:00'))
    except: continue
    if dt>=cut: items.append(e)
items=items[:20]
if not items: body='Market Impact Monitor daily digest: no new routine developments detected in the last 24 hours.'
else:
    lines=['Market Impact Monitor — daily routine digest',f'{len(items)} routine developments in the last 24 hours:','']
    for e in items: lines.append(f"• [{', '.join(e['symbols'])}] {e['title']} — impact {e['impact_score']}/100\n{e['url']}")
    body='\n'.join(lines)
ntfy=os.getenv('NTFY_TOPIC')
if ntfy: requests.post('https://ntfy.sh/'+ntfy,data=body.encode(),headers={'Title':'Market Impact Monitor — daily digest','Priority':'default'},timeout=20).raise_for_status()
tg=os.getenv('TELEGRAM_BOT_TOKEN'); chat=os.getenv('TELEGRAM_CHAT_ID')
if tg and chat: requests.post(f'https://api.telegram.org/bot{tg}/sendMessage',json={'chat_id':chat,'text':body[:3900],'disable_web_page_preview':True},timeout=20).raise_for_status()
print(body)
