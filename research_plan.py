"""Bounded, private inquiry research. Public results never include rate snapshots."""
from datetime import date, timedelta
import re
import unicodedata
from fastapi import HTTPException
import market
from flights import connected
from store import DEMO
from engine import model


def normalized(title):
    return re.sub('[^a-z0-9]', '',unicodedata.normalize('NFKD',title).lower())


def score(row,preferences):
    # A transparent convenience score, never a charge.
    late=row['land'][:10]>row['depart'][:10]
    penalty=300 if late else 0
    penalty+=row['stops']*(180 if 'nonstop' in preferences else 45)
    penalty+=max(0,(row.get('minutes') or 180)-180)/3
    return row['total']+penalty


def suggest(result,t):
    air=result.get('air',{}).get('rows',[])
    stays=result.get('stay',{}).get('rows',[])
    if not air or not stays:
        return None
    b=t['brief']
    prefs=b.get('preferences','').lower()
    wanted={normalized(x) for x in t['choices']}
    matched=[i for i,r in enumerate(stays) if normalized(r['title']) in wanted]
    j=min(matched or range(len(stays)),key=lambda k:stays[k]['total'])
    stay=stays[j]
    budget=float(b.get('budget') or 0)
    nights=(date.fromisoformat(result['end'])-date.fromisoformat(result['start'])).days
    p=int(b['party'])
    allowance=round((65+100*nights)*p+(0 if stay['taxes'] else stay['total']*.15),2) if p<=6 and nights<=21 else None
    def value(k):
        r=air[k]
        over=bool(budget and r['total']+stay['total']+(allowance or 0)>budget)
        return over,score(r,prefs),r['total']
    valid=[k for k,r in enumerate(air) if r['land'][:10]==result['start'] and ('Nonstop' not in b.get('required','') or not r['stops'])]
    if not valid:return None
    i=min(valid,key=value)
    f=air[i]
    base=round(f['total']+stay['total'],2)
    diff=round(f['total']-min(a['total'] for a in air),2)
    return dict(air=i,stay=j,property=stay['title'],matched=bool(matched),route=f['origin']+' → '+f['arrival'],
                stops=f['stops'],minutes=f.get('minutes'),overnight=f['land'][:10]>f['depart'][:10],
                premium=diff,subtotal=base,allowance=allowance,total=round(base+allowance,2) if allowance is not None else None)


def offsets(b):
    if b.get('dateMode')=='Choose a month':
        start=date.fromisoformat(b['start'])
        return [n for n in range(0,29,7) if (start+timedelta(days=n)).month==start.month]
    if b.get('dateMode') in ('Flexible departure','Flexible return'):
        return [0]+[n for n in (-1,1) if date.fromisoformat(b['start'])+timedelta(days=n)>=date.today()]
    flex=b.get('flexibility','').strip().lower()
    if not re.search(r'flexible dates|dates flexible|any week|cheapest week|^\s*flexible$|[±]1|\+/-\s*1',flex) or re.search('fixed|not flexible|no changes',flex):
        return [0]
    return [0]+[k for k in (-1,1) if date.fromisoformat(b['start'])+timedelta(days=k)>=date.today()]


def run_plan(t,w,current):
    b=t['brief']
    if t.get('areas'):
        from geography import resolve
        area=t['areas'][0]['area']
        b=dict(b,destination=area,location=resolve(area))
    settings=w['settings']
    disabled=settings.get('disabled',[])
    result=dict(comparisons=[],note='',matches=[])
    results=[]
    from services import public_records
    choices=[x for x in public_records(w) if x.get('directory') and x['title'] in t['choices']
             and x['style'].title() not in disabled]
    for o in choices:
        result['matches'].append(dict(title=o['title'],reason=o['notes']))
    if t.get('discoveryNote') or b.get('event') or b.get('advisorRooms') and int(b.get('party') or 0)>4:
        result['note']='Review the event, group arrangements or unresolved requirements before checking live rates.'
    elif b.get('dateMode')=='Undecided' or not connected() or not settings.get('autoRates',DEMO):
        result['note']='Automatic rate checks are off. Use Live flights & hotels for manual research.'
    elif ((choices and choices[0]['style'] not in ('resort','hotel')) or
          (not choices and (not b.get('location') or b.get('style','').lower() not in ('hotel','resort','flexible'))) or
          {'Flights','Hotel'}&set(disabled)):
        result['note']='Select a hotel and arrival airport manually for this request.'
    else:
        defaults=market.defaults(t,choices)
        for offset in offsets(b):
            if not current():
                break
            try:
                snapshot=market.search(b,dict(defaults,scope='Flights + hotels',offset=offset),disabled)
            except HTTPException as exc:
                result['note']=exc.detail
                break
            suggestion=suggest(snapshot,t)
            snapshot['suggestion']=suggestion
            results.append(snapshot)
            errors=[snapshot[k]['error'] for k in ('air','stay') if snapshot[k].get('error')]
            result['comparisons'].append(dict(start=snapshot['start'],end=snapshot['end'],offset=offset,
                                            pick=suggestion,error=' '.join(errors)))
            if errors:
                break
        if len(offsets(b))==1 and not result['note']:
            result['note']='Original dates only. Use “Flexible dates” in the request for adjacent-day checks.'
    if choices and settings.get('explain',True) and current():
        # Only catalog facts and normalized interests. No client, supplier, price or free text.
        interests=[k for k in ('beach','water park','honeymoon','family','spa','nightlife','all-inclusive','quiet')
                   if k in ' '.join(b.get(f,'') for f in ('purpose','preferences','priority')).lower()]
        facts=[dict(title=o['title'],notes=o['notes']) for o in choices[:4]]
        try:
            advice=model('Give the advisor two short sentences comparing these properties to the interests. '
                         'Cite specific amenities in the supplied records and one missing detail to verify. '
                         'Never invent traveler preferences, prices, availability or hotel facts.',[interests,facts])
            if advice and not re.search(r'[$€£]|\bUSD\b',advice):
                result['advice']=advice
        except Exception:
            pass
    return result,results
