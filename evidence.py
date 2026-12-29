"""Public area evidence only. Refresh climate outside the request path."""
import json
import os
import math
import re
import time
import threading
from datetime import date,timedelta
import httpx
import atlas
import geography as geo
from world import GUIDES
from services import metrics

MONTHS='JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
NASA='https://power.larc.nasa.gov/api/temporal/climatology/point'
SCHEDULE='https://statsapi.mlb.com/api/v1/schedule'

def climate_rows(data):
    fields=data['properties']['parameter']
    def value(key,m,low,high):
        n=float(fields[key][m])
        if not low<=n<=high:raise ValueError(key)
        return round(n,1)
    return [dict(highF=round(32+1.8*value('T2M_MAX',m,-90,65)),rainMM=value('PRECTOTCORR',m,0,500),
                 humidity=value('RH2M',m,0,100)) for m in MONTHS]

def load(name,default):
    try:
        raw=json.loads(atlas.PATH.with_name(name+'.json').read_text())
        return raw if isinstance(raw,type(default)) else default
    except (OSError,ValueError):return default

def refresh(codes):
    values=load('climate',{})
    target=atlas.PATH.with_name('climate.json')
    target.parent.mkdir(parents=True,exist_ok=True)
    for code in dict.fromkeys(codes or GUIDES):
        loc=geo.AIRPORTS.get(code)
        if not loc:raise ValueError('Unknown gateway '+code)
        if values.get(code,{}).get('checked','')>=str(date.today()-timedelta(days=180)):continue
        try:
            data=httpx.get(NASA,params=dict(latitude=loc['lat'],longitude=loc['lon'],community='AG',
                     parameters='T2M_MAX,PRECTOTCORR,RH2M',format='JSON'),timeout=35,follow_redirects=True)
            data.raise_for_status()
            values[code]=dict(months=climate_rows(data.json()),checked=str(date.today()),source=NASA)
            tmp=target.with_suffix('.tmp')
            tmp.write_text(json.dumps(values))
            tmp.replace(target)
            print(code,'updated',flush=True)
        except (KeyError,ValueError,TypeError,httpx.HTTPError):print(code,'unavailable',flush=True)
        time.sleep(1)
    print(len(values),'climate profiles available')

# The scheduled games index can be shared across team queries. Never send a prompt or a name.
_cache={}
_lock=threading.Lock()
def scheduled(start,end):
    if os.getenv('MLB_SCHEDULE')!='yes':return [],'disabled'
    if not start or not end or not 0<=(date.fromisoformat(end)-date.fromisoformat(start)).days<=31:
        return [],'dates'
    with _lock:
        now=time.time()
        key=(start,end)
        if key in _cache and _cache[key][0]>now:return _cache[key][1]
        for k in list(_cache):
            if _cache[k][0]<=now:del _cache[k]
        if len(_cache)>=12:return [],'limit'
        try:
            metrics['schedule_requests']+=1
            resp=httpx.get(SCHEDULE,params=dict(sportId=1,startDate=start,endDate=end,hydrate='venue(location)'),timeout=6)
            resp.raise_for_status()
            days=resp.json()['dates']
            if not isinstance(days,list):raise ValueError
            out=[]
            for day in days:
                for game in day['games']:
                    if game['status']['detailedState'] not in ('Scheduled','Pre-Game','Warmup'):continue
                    venue=game['venue']
                    city=venue.get('location',{}).get('city')
                    if not city:continue
                    teams=[game['teams'][side]['team']['name'] for side in ('away','home')]
                    out.append(dict(title=' at '.join(teams),date=day['date'],area=city,venue=venue['name'],
                                    source=SCHEDULE,checked=str(date.today())))
            result=out,'ok'
        except (KeyError,TypeError,ValueError,AttributeError,httpx.HTTPError):
            result=[],'outage'
        _cache[key]=(now+900,result)
        return result

def events(b):
    name=atlas.norm(b.get('event',''))
    if not name:return [],''
    start,end=b.get('start',''),b.get('end','')
    if not start or not end:return [],'Choose travel dates so your advisor can check the event schedule.'
    rows=load('events',[])
    status='disabled'
    if b.get('sport')=='baseball' or re.search(r'yankees|red sox|mets|dodgers|cubs|phillies|mlb',name):
        games,status=scheduled(start,end)
        rows.extend(games)
    found=[]
    for row in rows:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k] for k in ('title','source','date','area','checked')):continue
        if not row['source'].startswith('https://') or row['checked'][:10]!=str(date.today()):continue
        if not start<=row['date']<=end:continue
        if not re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',atlas.norm(row['title'])):continue
        found.append(row)
    if found:return sorted(found,key=lambda r:r['date']),''
    return [],{'ok':'No matching scheduled game was found for those dates. Try a different week.',
               'outage':'The event schedule is unavailable. Your advisor can check the venue and dates.',
               'limit':'Schedule checks are paused. Try later or ask your advisor to verify the game.',
               'dates':'Choose a window of up to 31 days for a game search.'}.get(status,
               'The schedule needs advisor confirmation. Send your request and we’ll check the venue and dates.')

if __name__=='__main__':
    import sys
    refresh(sys.argv[1:])
