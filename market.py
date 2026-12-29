import occupancy
import geography as geo
"""Private, on-demand route and stay checks. No raw provider payloads in the store."""
from datetime import datetime, timezone, date, timedelta
import hashlib
import json
import os
import re
import threading
import time

import httpx
from fastapi import HTTPException
from engine import now
from flights import ARRIVALS, airports, connected, reserve
from store import database, read, write

locks=[threading.Lock() for _ in range(32)]


def defaults(t, library):
    b=t['brief']
    dest=b['destination'].removeprefix('The ')
    matched=next((x for title in t['choices'] for x in library if x['title']==title and x.get('directory')),None)
    area=matched['area'] if matched and geo.resolve(matched['area']) else dest
    if t.get('areas'):
        area=t['areas'][0]['area']
    region=matched['destination'] if matched else dest
    arrival={'Maui':'OGG','Corfu':'CFU','Tokyo':'HND,NRT','Grindelwald':'ZRH','Andermatt':'ZRH',
             'Royal Naval Dockyard':'BDA','Nassau':'NAS','San Juan':'SJU','Cancún':'CUN',
             'Paris':'CDG,ORY','London':'LHR,LGW','Rome':'FCO'}.get(area)
    center=geo.resolve(area)
    if center:arrival=','.join(center['codes'])
    if t.get('areas'):arrival=t['areas'][0]['airport'] or arrival
    arrival=arrival or next((a for a,d in ARRIVALS.items() if d.casefold()==region.casefold()),'')
    return dict(origin=','.join(airports(b['origin'])),arrival=arrival,area=area)


def price(n):
    return type(n) in (int,float) and 0<n<10000000


def text(s):
    return s[:120] if isinstance(s,str) else ''


def flight_rows(body,params):
    inbound='departure_token' in params
    origin,arrival,day=(params['arrival_id'],params['departure_id'],params['return_date']) if inbound else (params['departure_id'],params['arrival_id'],params['outbound_date'])
    rows=[]
    for k in ('best_flights','other_flights'):
        for item in body.get(k) or []:
            try:
                legs=item['flights']
                first,last=legs[0],legs[-1]
                start,end=first['departure_airport'],last['arrival_airport']
                if (start['id'] not in origin.split(',') or end['id'] not in arrival.split(',')
                        or start['time'][:10]!=day or not price(item['price'])):
                    continue
                if end['time'][:10]<day or (not inbound and end['time'][:10]>=params['return_date']):
                    continue
                if item.get('currency','USD')!='USD':continue
                rows.append(dict(_leg=item.get('departure_token') if not inbound else None,total=item['price'],minutes=item.get('total_duration') if price(item.get('total_duration')) else None,origin=start['id'],arrival=end['id'],
                    depart=text(start['time']),land=text(end['time']),stops=len(legs)-1,
                    title=' / '.join(text(l.get('flight_number') or l.get('airline')) for l in legs)[:140]))
            except (IndexError,TypeError,KeyError,AttributeError):
                continue
    # Retain convenient options even when the cheapest fares all have long connections.
    ordered=sorted({(r['origin'],r['title'],r['depart'],r['land'],r['total']):r for r in rows}.values(),key=lambda x:x['total'])
    picks=ordered[:8]
    for row in sorted(ordered,key=lambda r:(r['stops'],r['minutes'] or 9999,r['total'])):
        if row not in picks and len(picks)<12:
            picks.append(row)
    return sorted(picks,key=lambda r:r['total'])


def insights(body):
    p=body.get('price_insights') or {}
    out={}
    if not isinstance(p,dict):
        return out
    history=p.get('price_history')
    points=[(row[1],row[0]) for row in history if isinstance(row,list) and len(row)==2
            and price(row[1]) and type(row[0]) in (float,int) and 946684800<=row[0]<=time.time()+86400] if isinstance(history,list) else []
    if points:
        low,stamp=min(points)
        out.update(low=low,day=datetime.fromtimestamp(stamp,timezone.utc).date().isoformat(),samples=len(points))
    typical=p.get('typical_price_range')
    if isinstance(typical,list) and len(typical)==2 and all(map(price,typical)):
        out['typical']=typical
    return out


def thumbnails(item):
    images=item.get('images')
    urls=[]
    if isinstance(images,list):
        for image in images[:12]:
            url=image.get('thumbnail') if isinstance(image,dict) else None
            if (isinstance(url,str) and re.fullmatch(r'https://lh[3-6]\.googleusercontent\.com/[a-zA-Z0-9_.=/-]{1,900}',url)
                and url not in urls):
                urls.append(url)
    return urls[:4]


def hotel_rows(body,center):
    rows=[]
    for item in body.get('properties') or []:
        if not isinstance(item,dict) or not text(item.get('name')):
            continue
        if item.get('currency','USD')!='USD' or not geo.compatible(center,item.get('gps_coordinates')): continue
        rates=item.get('total_rate')
        if not isinstance(rates,dict):
            continue
        inclusive=price(rates.get('extracted_after_taxes_fees'))
        total=rates['extracted_after_taxes_fees'] if inclusive else rates.get('extracted_lowest')
        if price(total):
            amenities=item.get('amenities')
            features=[x.strip().lower().replace('adults-only','adults only') for x in amenities if isinstance(x,str)] if isinstance(amenities,list) else []
            rows.append(dict(photos=thumbnails(item),features=sorted(set(features)&{'beachfront','all inclusive','all-inclusive','adults only','kid-friendly','water park','waterpark'}),title=text(item['name']),total=total,taxes=inclusive,token=item.get('property_token') if isinstance(item.get('property_token'),str) else None,
                        rating=item.get('overall_rating') if price(item.get('overall_rating')) else None))
    return sorted({(r['title'],r['total'],r['taxes'],r['token']):r for r in rows}.values(),key=lambda x:x['total'])[:12]


def fetch(params,center=None,fresh=False):
    digest=hashlib.sha256(json.dumps(params,sort_keys=True).encode()).hexdigest()
    key='air:market:v4:'+digest
    with locks[int(digest[:2],16)%len(locks)]:
        with database() as run:
            old=read(run,key)
            if not fresh and old and old['until']>time.time():
                return dict(old['result'],cached=True)
            if not reserve(run):
                return dict(error='Shared hourly or monthly search limit reached.')
        try:
            response=httpx.get('https://serpapi.com/search.json',params=dict(params,api_key=os.environ['SERPAPI_KEY'],
                         gl='us',hl='en',currency='USD',no_cache='true'),timeout=18,follow_redirects=False)
            response.raise_for_status()
            body=response.json()
            if not isinstance(body,dict) or body.get('error'):
                return dict(error='Provider rejected this search. Check dates, airports, account and quota.')
            if body.get('currency','USD')!='USD' or body.get('search_parameters',{}).get('currency','USD')!='USD':return dict(error='Unexpected currency')
            air=params['engine']=='google_flights'
            result=dict(rows=flight_rows(body,params) if air else hotel_rows(body,center),checked=now(),
                        insights=insights(body) if air else {},cached=False)
        except httpx.HTTPStatusError as err:
            code=err.response.status_code
            return dict(error=f'Provider returned HTTP {code}. Check credentials, quota and search criteria.')
        except (httpx.HTTPError,TypeError,ValueError,AttributeError):
            return dict(error='No usable response. Try again later.')
        with database() as run:
            if air:
                for row in result['rows']:
                    token=row.pop('_leg',None)
                    if isinstance(token,str) and 0<len(token)<=8192:
                        ref=os.urandom(16).hex()
                        row['returnRef']=ref
                        write(run,'air:leg:'+ref,dict(params=dict(params,departure_token=token),until=time.time()+1800))
            write(run,key,dict(result=result,until=time.time()+(1800 if result['rows'] else 300)))
        return result


def search(b,data,disabled,fresh=False):
    if not connected():
        raise HTTPException(409,'Configure SerpApi and a search cap on the server first.')
    mode=data.get('scope')
    if mode not in ('Flights + hotels','Flights','Hotels'):
        raise HTTPException(422,'Select a search type.')
    air=mode!='Hotels'
    stay=mode!='Flights'
    if (air and 'Flights' in disabled) or (stay and 'Hotel' in disabled):
        raise HTTPException(422,'Enable the requested categories in Settings first.')
    origin,arrival=[str(data.get(k,'')).strip().upper().replace(' ','') for k in ('origin','arrival')]
    area=str(data.get('area','')).strip()
    if air and (not all(re.fullmatch('[A-Z]{3}(,[A-Z]{3}){0,3}',v) for v in (origin,arrival))
                or set(origin.split(','))&set(arrival.split(','))):
        raise HTTPException(422,'Use distinct three-letter airport codes, up to four per field.')
    if stay and not re.fullmatch(r"[\w .,'’()-]{2,85}",area):
        raise HTTPException(422,'Enter a city or hotel name only.')
    try:
        offset=int(data.get('offset',0))
        start=date.fromisoformat(b['start'])+timedelta(days=0 if b.get('dateMode')=='Flexible return' else offset)
        end=date.fromisoformat(b['end'])+timedelta(days=0 if b.get('dateMode')=='Flexible departure' else offset)
        party=int(b['party'])
        raw=str(data.get('ages',b['ages'])).strip().lower()
        if raw=='adults only':
            ages=[]
        elif re.fullmatch(r'\d{1,2}(?:(?:,\s*|\s+and\s+|\s+)\d{1,2})*',raw):
            ages=list(map(int,re.findall(r'\d+',raw)))
        else:
            raise ValueError()
        if abs(offset)>(28 if b.get('dateMode')=='Choose a month' else 7) or start<date.today() or not 1<=party<=9 or len(ages)>=party or any(a>17 for a in ages):
            raise ValueError()
    except (ValueError,OverflowError,TypeError):
        raise HTTPException(422,'Check dates, party (1–9) and child ages (for example 7, 12 or Adults only).')
    center=geo.resolve(area)
    if end<=start or b.get('group')=='yes':
        raise HTTPException(422,'Check dates or request an advisor occupancy review.')
    if air and any(c not in geo.KNOWN and not geo.atlas.airport(c) for c in (origin+','+arrival).split(',')):
        raise HTTPException(422,'Unsupported airport. Confirm with the advisor.')
    if stay and (not center or (air and not set(arrival.split(','))<=set(center['codes']))):
        raise HTTPException(422,'Hotel area and arrival airports must match a supported region.')
    infants=sum(a<2 for a in ages)
    seating=data.get('seating') or b.get('seating','')
    if air and infants and (seating not in ('Own seat','On lap') or
                            (seating=='On lap' and infants>party-len(ages))):
        raise HTTPException(422,'Choose infant seating. Each lap infant needs an adult.')
    groups=occupancy.split(party,ages,int(b.get('rooms') or 1)) if stay else []
    result=dict(origin=origin if air else '',arrival=arrival if air else '',area=area if stay else '',
                start=str(start),end=str(end),party=party,ages=ages,scope=mode,offset=offset,
                seating=seating if infants else '',groups=groups)
    if air:
        kids=sum(2<=a<12 for a in ages)
        params=dict(engine='google_flights',type=1,departure_id=origin,arrival_id=arrival,
                    outbound_date=str(start),return_date=str(end),adults=party-kids-infants,children=kids)
        if infants:params['infants_on_lap' if seating=='On lap' else 'infants_in_seat']=infants
        if 'Nonstop' in b.get('required',''):params['stops']=1
        result['air']=fetch(params,fresh=fresh)
    if stay:
        looked_up={}
        parts=[]
        for group in groups:
            params=dict(engine='google_hotels',q=(center['city'] if center.get('id') else area)+', '+('Aruba' if center['country']=='AW' else center['country']),check_in_date=str(start),check_out_date=str(end),
                        adults=group['adults'],children=len(group['ages']))
            if group['ages']:
                params['children_ages']=','.join(str(max(a,1)) for a in group['ages'])
            key=json.dumps(params,sort_keys=True)
            if key not in looked_up:looked_up[key]=fetch(params,center,fresh)
            parts.append(looked_up[key])
            if parts[-1].get('error'):break
        result['stay']=parts[0] if len(parts)==1 else occupancy.combine(parts)
        result['geo']=center
    return result

def match(row,kind):
    if kind=='air':
        return [row[k] for k in ('origin','arrival','title','depart','land','stops')]
    return [row['title'],row['taxes']]+([row['token']] if row.get('token') else [])


def watch(t,data):
    from store import uid
    if 'paused' in data:
        w=t.get('rateWatch')
        if not w or type(data['paused']) is not bool or w['id']!=data.get('watch'):
            raise HTTPException(409,'Refresh this watch before changing it.')
        w['paused']=data['paused']
        if not w['paused']:w['due']=time.time()+w['hours']*3600
        return
    if data.get('stop'):
        t.pop('rateWatch',None)
        return
    try:
        s=t['searches'][0]
        hours=int(data['hours'])
        threshold=float(data['drop'])
        if not 6<=hours<=168 or not 0<=threshold<=1000000 or s['start']<=str(date.today()):
            raise ValueError()
        chosen={}
        total=0
        for kind in ('air','stay'):
            if kind in s:
                i=int(data[kind])
                if i<0:
                    raise ValueError()
                row=s[kind]['rows'][i]
                if not row['title'] or (kind=='air' and 'stay' in s and row['land'][:10]!=s['start']):
                    raise ValueError()
                chosen[kind]=match(row,kind)
                total+=row['total']
        if not chosen or not eligible({**t,'rateWatch':{}},s):
            raise ValueError()
    except (IndexError,KeyError,ValueError,TypeError,OverflowError):
        raise HTTPException(422,'Choose current rates, future dates and a valid interval. Booked trips need a future cancellation cutoff.')
    if not connected() or not data.get('agree'):
        raise HTTPException(422,'Confirm automatic searches and check the connection.')
    if data.get('stamp')!=stamp(s):
        raise HTTPException(409,'Results changed. Refresh before tracking.')
    key=uid()
    criteria={k:v for k,v in s.items() if k not in ('air','stay')}
    criteria['ages']=', '.join(map(str,s['ages'])) or 'Adults only'
    terms=' · '.join([s['start'],s['end'],str(s['party'])+' guests']+
                    [' '.join(map(str,v)) for v in chosen.values()])+' · Confirm return, room type, fees and cancellation terms.'
    basis='Indicative '+s['scope']+' '+key[:8]
    t['rateWatch']=dict(id=key,hours=hours,drop=threshold,criteria=criteria,match=chosen,terms=terms,
                        basis=basis,original=round(total,2),due=time.time()+hours*3600,status='Scheduled',last=round(total,2))
    t['observations'].append(dict(total=round(total,2),time=now(),basis=basis,terms=terms,source='SerpApi baseline'))


def stamp(s):
    return '|'.join(s.get(k,{}).get('checked','') for k in ('air','stay'))


def eligible(t,w):
    today=str(date.today())
    return (not t.get('rateWatch',{}).get('paused') and t['status'] not in ('Completed','Canceled','Traveling','Declined') and w['start']>today
            and (t['status']!='Booked' or t['booking'].get('cancel','')>today))


def check_one(notify):
    # Claim at most one scheduled comparison per worker tick. Never book or reprice a proposal.
    if not connected():
        return
    with database() as run:
        for key,raw in run("SELECT id,payload FROM records WHERE id LIKE 'workspace:%'").fetchall():
            workspace=json.loads(raw)
            trip=next((t for t in workspace['trips'] if t.get('rateWatch') and
                       t['rateWatch']['due']<=time.time() and eligible(t,t['rateWatch']['criteria'])),None)
            if trip:
                w=trip['rateWatch']
                w['due']=time.time()+w['hours']*3600
                write(run,key,workspace)
                break
        else:
            return
    total=0
    status='Updated'
    try:
        result=search(trip['brief'],w['criteria'],workspace['settings'].get('disabled',[]),fresh=True)
        for kind,expected in w['match'].items():
            part=result[kind]
            if part.get('error'):
                status=part['error']
                break
            hits=[r['total'] for r in part['rows'] if match(r,kind)==expected]
            if not hits:
                status='No comparable result. Review the itinerary manually.'
                break
            total+=min(hits)
    except HTTPException as err:
        status=err.detail
    with database() as run:
        workspace=read(run,key) or {}
        current=next((t for t in workspace.get('trips',[]) if t.get('rateWatch',{}).get('id')==w['id']),None)
        if not current or not eligible(current,w['criteria']):
            return
        live=current['rateWatch']
        live.update(status=status,checked=now())
        if status=='Updated':
            total=round(total,2)
            delta=round(live['last']-total,2)
            current['observations'].append(dict(total=total,time=now(),basis=w['basis'],terms=w['terms'],source='SerpApi recheck'))
            live['last']=total
            if delta>0 and delta>=w['drop']:
                notify(run,workspace,current,'Review indicative price drop · '+w['basis']+' · '+live['checked'])
        write(run,key,workspace)


def estimates(b,offers,disabled):
    """Return only tax-inclusive combined public search amounts, never agency feed prices."""
    picks=[o for o in offers if o.get('directory') and o['style'] in ('hotel','resort')]
    style=b.get('style','').lower()
    if style not in ('','flexible','hotel','resort','any') or not connected() or b['destination'].lower() in ('open','anywhere') or b.get('extras') or b.get('dateMode')=='Undecided':
        return {}
    criteria=defaults(dict(brief=b,choices=[picks[0]['title']] if picks else []),picks)
    try:
        s=search(b,dict(criteria,scope='Flights + hotels'),disabled)
    except HTTPException:
        return {}
    flights=[r for r in s['air'].get('rows',[]) if r['land'][:10]==s['start'] and
             ('Nonstop' not in b.get('required','') or not r['stops'])]
    from research_plan import normalized
    for offer in offers:
        name=normalized(offer['title'])
        if not name or offer['style'] not in ('hotel','resort'):continue
        photo=next((h for h in s['stay'].get('rows',[]) if h.get('photos') and normalized(h['title'])==name),None)
        if photo:offer['photos']=photo['photos']
    if not flights:return {}
    from engine import candidates
    from services import contains_price
    known={normalized(o['title']) for o in picks}
    for h in s['stay'].get('rows',[]):
        key=normalized(h['title'])
        if not key or key in known or not h['taxes'] or contains_price(h['title']):continue
        kind='resort' if re.search(r'\bresort\b',h['title'],re.I) else 'hotel'
        if kind.title() in disabled:continue
        features=h.get('features',[])
        tags=[tag for label,tag in [('adults only','adult'),('kid-friendly','family'),('all inclusive','inclusive'),
                                    ('all-inclusive','inclusive'),('beachfront','beach'),('water park','water'),('waterpark','water')] if label in features]
        if 'water' in tags:tags.append('waterpark')
        if 'adult' in tags and b['ages'].lower()!='adults only':continue
        item=dict(title=h['title'],destination=b['destination'],area=criteria['area'],style=kind,public=True,
                  tags=tags,notes=('Beachfront. ' if 'beach' in tags else '')+'Found for your dates. Verify room type and availability.')
        if candidates([item],b):
            offers.append(item)
            picks.append(item)
            known.add(key)
    budget=float(b.get('budget') or 0)
    margin=0 if b.get('strict')=='Strict' else float(b.get('margin') or 500)
    ceiling=budget+margin if budget else None
    estimates={}
    for item in picks:
        matches=[h for h in s['stay'].get('rows',[]) if h['taxes'] and normalized(h['title']) and normalized(h['title'])==normalized(item['title'])]
        if not matches:continue
        if b['ages'].lower()!='adults only' and any('adults only' in h.get('features',[]) for h in matches):
            estimates[item['title']]=None
            continue
        if not item.get('photos'):item['photos']=min(matches,key=lambda h:h['total']).get('photos',[])
        # Distinct property IDs can share a display name. Don't combine their rates.
        if len({h['token'] for h in matches if h.get('token')})>1:continue
        totals={round(h['total']+f['total'],2) for h in matches for f in flights}
        if ceiling is not None:
            totals={total for total in totals if total<=ceiling}
        if not totals:
            estimates[item['title']]=None
            continue
        low,high=min(totals),max(totals)
        result=dict(amount=low,above=bool(budget and low>budget),checked=s['stay']['checked'])
        if high>low:
            result['high']=high
        estimates[item['title']]=result
    return estimates
