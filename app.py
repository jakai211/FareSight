import asyncio
import hashlib
import io
import os
from providers import enabled
from research_plan import suggest
import flights
import market
import atlas
import agency
import discovery
from destinations import directory, plans
from services import contains_price, traveler_text
import re
import secrets
import smtplib
import ssl
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit

from store import DEMO, ROOT, database, fresh, inquiry, read, uid, write
from engine import candidates, intake, now, research
from jobs import worker
from prices import reports
from operations import push_key,subscription,LIMIT,day
from services import (CATEGORIES, metrics, overview, password_account, public_records,
                      request_verification, sources, valid_link, visible)

ORIGIN=os.getenv('ORIGIN','').rstrip('/')
AGENT=os.getenv('AGENT_EMAIL','').lower()
limits=defaultdict(deque)


@asynccontextmanager
async def lifespan(app):
    task=asyncio.create_task(worker())
    yield
    task.cancel()


app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)


def check(value,reason='Access denied',status=403):
    if not value:
        raise HTTPException(status,reason)


@app.middleware('http')
async def guard(request,forward):
    if request.method=='POST':
        if request.headers.get('origin')!=(ORIGIN or str(request.base_url).rstrip('/')) or request.headers.get('X-FareSight')!='1':
            return Response(status_code=403)
        if not request.headers.get('content-length','').isdigit() or int(request.headers['content-length'])>5500000:
            return Response(status_code=413)
        bucket=limits[request.client.host,request.url.path]
        while bucket and bucket[0]<time.time()-60:
            bucket.popleft()
        cap=6 if request.url.path in ('/api/login','/api/code','/api/verify','/api/ask','/api/upload') else 80
        if request.url.path=='/api/places':cap=20
        if request.url.path in ('/api/options','/api/discover'):cap=10
        if DEMO and request.url.path=='/api/ask':
            cap=30
        if len(bucket)>=cap:
            return Response(status_code=429,headers={'Retry-After':str(max(1,int(61-time.time()+bucket[0])))})
        bucket.append(time.time())
    metrics['requests']+=1
    try:
        response=await forward(request)
    except Exception:
        metrics['server_errors']+=1
        raise
    response.headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
        'Permissions-Policy':'camera=(), microphone=(), geolocation=()',
        'Cache-Control':'no-store' if request.url.path.startswith('/api') else 'no-cache',
        'Content-Security-Policy':"default-src 'self'; img-src 'self' https://lh3.googleusercontent.com https://lh4.googleusercontent.com https://lh5.googleusercontent.com https://lh6.googleusercontent.com; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'"})
    return response


def session(run,r):
    key='session:'+r.cookies.get('sid','')
    s=read(run,key)
    check(s and s['until']>time.time(),'Refresh to start a new session',401)
    if not DEMO and s.get('agent'):
        if s.get('advisorRevision'):
            member=read(run,space(s)).get('team',{}).get(s['email'])
            check(member and member['active'] and member['revision']==s['advisorRevision'],'Access changed. Sign in again.',401)
        else:
            check(s['email']==AGENT and AGENT,'Access changed. Sign in again.',401)
    return s


def scoped(s,w):
    if not s.get('advisorRevision'):return w
    trips=[t for t in w['trips'] if t.get('assigned')==s['email']]
    ids={t['id'] for t in trips}
    return dict(w,trips=trips,ledger=[],alerts=[a for a in w['alerts'] if a['trip'] in ids])


def manage(w,data):
    action=data.get('action')
    email=str(data.get('address','')).lower().strip()
    team=w.setdefault('team',{})
    check(email!=AGENT and (action=='assign' and not email or
        len(email)<=254 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email)),'Check the advisor email',422)
    member=team.get(email)
    trip=''
    if action=='invite':
        check(not member,'Advisor already added',409)
        team[email]=dict(active=True,revision=uid())
    elif action=='assign':
        check(not email or member and member['active'],'Choose an active advisor',422)
        trip=data.get('trip')
        t=next((t for t in w['trips'] if t['id']==trip),None)
        check(t,'Unknown inquiry',404)
        t['assigned']=email
    else:
        check(member and action in ('suspend','restore','reset','remove'),'Unknown advisor or action',422)
        member['revision']=uid()
        if action=='reset':member.pop('secret',None)
        elif action=='remove':
            del team[email]
            for t in w['trips']:
                if t.get('assigned')==email:t.pop('assigned')
        else:member['active']=action=='restore'
    audit=w.setdefault('teamLog',[])
    audit.insert(0,dict(time=now(),action=action,email=email,trip=trip))
    del audit[250:]


def space(s):
    return 'workspace:'+s['space']


def view(s,w,run=None):
    w=scoped(s,w)
    email=s.get('email','')
    import geography
    result=dict(regions=[*discovery.COUNTRIES.values(),*discovery.REGIONS,*discovery.STATES],airportIndex=len(geography.AIRPORTS),atlas=atlas.PATH.is_file(),geoEnabled=bool(os.getenv('GEOAPIFY_KEY') and os.getenv('GEO_DAILY_CALLS','0')!='0'),locations=geography.suggestions(),push=push_key() if email else '',demo=DEMO,email=email,agent=s.get('agent',False),settings=dict(w['settings'],propertyPhotos=w['settings'].get('propertyPhotos',True),uploads=DEMO and w['settings']['uploads']),
                slots=[slot for slot in w['slots'] if slot>now()[:16] and not any(t['slot']==slot for t in w['trips'])],
                favorites=w['favorites'].get(email,[]),ai=any(enabled(k) for k in ('','BACKUP_')),
                library=[visible(e) for e in public_records(w)],
                testimonials=[t['review'] for t in w['trips'] if t['published']],trips=[])
    if s.get('agent'):
        if not DEMO and not s.get('advisorRevision'):
            result.update(owner=True,atlasCounts=atlas.stats(),team=[dict(email=k,active=v['active'],enrolled=bool(v.get('secret')))
                        for k,v in w.get('team',{}).items()],teamLog=w.get('teamLog',[]))
        for k in ('knowledge','suppliers','ledger','trips','alerts'):
            result[k]=w[k]
        result.update(allSlots=w['slots'],health=overview(w),templates=w.get('templates',[]),
                      promotions=w.get('promotions',[]),categories=CATEGORIES)
        result['health'].update(flights=flights.connected(),flightLimit=os.getenv('FLIGHT_MONTHLY_CALLS','0'),guides=bool(os.getenv('RESEARCH_CONTACT')))
        if run:
            result['health']['flightCalls']=read(run,'flight-meter:'+day()[:7]) or 0
        search_library=w['knowledge']+public_records(w)
        result['trips']=[dict(t,searchDefaults=market.defaults(t,search_library),outlooks=reports(t),plans=plans(t) if DEMO else []) for t in w['trips']]
    elif email:
        for t in w['trips']:
            if t['email']==email:
                item={k:t[k] for k in ('id','name','brief','choices','status','messages','quotes','slot','review','created')}
                item['booking']={k:traveler_text(v) for k,v in t['booking'].items() if k in ('itinerary','deadline','confirmation')}
                item['quotes']=[dict(id=q['id'],option=traveler_text(q.get('option','')),decision=q['decision'],expires=q['expires'],details=traveler_text(q['details'])) for q in t['quotes']]
                item['messages']=[dict(m,text=traveler_text(m['text'])) if m['sender']=='Agent' else m for m in t['messages']]
                item['documents']=[d for d in t['documents'] if d['shared']]
                result['trips'].append(item)
    if not s.get('agent'):
        for k in ('promo','intro','kicker','brand'):
            if k in result['settings']:
                result['settings'][k]=traveler_text(result['settings'][k])
        result['testimonials']=[x for x in result['testimonials'] if not contains_price(x)]
    return result


@app.get('/api/state')
def state(r:Request,response:Response):
    with database() as run:
        try:
            s=session(run,r)
        except HTTPException:
            token=uid()
            s=dict(space=uid() if DEMO else 'agency',email='',agent=False,until=time.time()+43200)
            write(run,'session:'+token,s)
            response.set_cookie('sid',token,max_age=43200,httponly=True,secure=ORIGIN.startswith('https:'),samesite='lax')
        w=read(run,space(s))
        if w is None:
            w=fresh()
            write(run,space(s),w)
        if w.get('directoryVersion',0)<4 and (DEMO or not w['knowledge'] or w.get('directoryVersion')):
            seen={x['title'] for x in w['knowledge']}
            w['knowledge']=[x for x in w['knowledge'] if not x.get('demo')]
            additions=directory()[41:] if w.get('directoryVersion')==3 else directory()[27:] if w.get('directoryVersion',0)>=2 else directory()
            w['knowledge'].extend(x for x in additions if x['title'] not in seen)
            w['directoryVersion']=4
            write(run,space(s),w)
        result=view(s,w)
        if not DEMO and r.cookies.get('sid'):
            challenge=read(run,'challenge:'+r.cookies['sid'])
            if challenge:
                if challenge.get('setup') and challenge['until']>time.time():
                    member=w.get('team',{}).get(challenge['email'])
                    if member and not member.get('secret') and member['revision']==challenge['revision']:
                        result['setup']=challenge['setup']
                result['verifyMs']=max(0,min(180000,int((challenge['until']-time.time())*1000)))
        if s.get('agent'):
            result['health'].update(flights=flights.connected(),flightCalls=read(run,'flight-meter:'+day()[:7]) or 0,
                                    flightLimit=os.getenv('FLIGHT_MONTHLY_CALLS','0'))
            result['health'].update(limit=LIMIT,daily=read(run,'meter:'+day()) or 0,backup=read(run,'last-backup'))
        return result


@app.post('/api/code')
def code(r:Request,data:dict):
    with database() as run:
        s=session(run,r)
        email=str(data.get('email','')).strip().lower()
        if email in read(run,space(s)).get('team',{}):return {'ok':True}
        request_verification(run,email,AGENT)
    return {'ok':True}


@app.post('/api/login')
def login(r:Request,response:Response,data:dict):
    with database() as run:
        s=session(run,r)
        key='session:'+r.cookies['sid']
        role=data.get('role')
        s.pop('advisorRevision',None)
        w=read(run,space(s))
        team=w.get('team',{})
        if role=='logout':
            s.update(email='',agent=False)
        elif DEMO:
            check(role in ('agent','client'))
            s.update(email='advisor@example.test' if role=='agent' else 'guest@example.test',agent=role=='agent')
        elif role=='password':
            email=str(data.get('email','')).strip().lower()
            check(email not in team,'Use Google sign-in')
            password_account(run,email,data,AGENT)
            s.update(email=email,agent=False)
        else:
            from google.oauth2 import id_token
            from google.auth.transport.requests import Request as GoogleRequest
            check(os.getenv('GOOGLE_CLIENT_ID'),'Google login is not configured',503)
            try:
                info=id_token.verify_oauth2_token(data['credential'],GoogleRequest(),os.environ['GOOGLE_CLIENT_ID'])
            except Exception:
                raise HTTPException(401,'Invalid Google account')
            check(info.get('email_verified') is True and isinstance(info.get('email'),str) and info['email'])
            email=info['email'].lower()
            member=team.get(email) if email!=AGENT else None
            check(not member or member['active'])
            agent=bool(email==AGENT and AGENT or member)
            if agent:
                import pyotp
                secret=os.getenv('TOTP_SECRET')
                if member:
                    s['advisorRevision']=member['revision']
                    secret=member.get('secret')
                    if not secret:
                        challenge=read(run,'challenge:'+r.cookies['sid']) or {}
                        if (challenge.get('email')==email and challenge.get('revision')==member['revision']
                                and challenge['until']>time.time() and challenge.get('token')==data['credential']):
                            secret=challenge.get('setup')
                        r.state.setup=dict(email=email,revision=member['revision'],setup=pyotp.random_base32())
                check(secret and pyotp.TOTP(secret).verify(str(data.get('otp',''))),'Agent verification required')
                if member and not member.get('secret'):
                    member['secret']=secret
                    write(run,space(s),w)
                nonce='totp:'+email+':'+str(int(time.time()//30))
                check(not read(run,nonce),'Use the next verification code')
                write(run,nonce,True)
            s.update(email=email,agent=agent)
        run('DELETE FROM records WHERE id=?',key)
        run('DELETE FROM records WHERE id=?','challenge:'+r.cookies['sid'])
        token=uid()
        write(run,'session:'+token,s)
        response.set_cookie('sid',token,max_age=43200,httponly=True,secure=ORIGIN.startswith('https:'),samesite='lax')
        return view(s,read(run,space(s)),run)


@app.post('/api/ask')
def ask(r:Request,data:dict):
    with database() as run:
        s=session(run,r)
        library=[visible(e) for e in public_records(read(run,space(s)))]
    text=str(data.get('text',''))[:2000]
    if discovery.unrelated(text):
        return dict(fields={},reply='I help with travel plans. What would you like to explore?',refused=True)
    name=discovery.mentioned(text)
    simple=(name and discovery.norm(text) in (discovery.norm(name),'i wanna go to '+discovery.norm(name),'i want to go to '+discovery.norm(name))) or re.fullmatch(
        r"(?:[$]?[0-9,]+k?(?: total| each| per person)?|[0-9]+ adults?|adults only|open|anywhere|(?:i (?:want to|wanna) go )?somewhere warm|(?:january|february|march|april|may|june|july|august|september|october|november|december)(?: 20[0-9]{2})?)",text.strip(),re.I)
    result=dict(fields={},reply='',sources=[],provider='') if simple else intake(text,library,data.get('brief'))
    if not result.get('refused'):
        if name:result['fields']['destination']=name
    result['reply']=traveler_text(result['reply'])
    return result


def brief_data(data):
    b=data.get('brief')
    check(isinstance(b,dict),'Trip details required',422)
    b={k:str(b.get(k,''))[:1500].strip() for k in
       ('destination','start','end','party','ages','origin','preferences','style','budget','extras','link','loyalty','ranking','flexibility','purpose','contact','priority','rooms','seating','group','required','margin','strict','dateMode','duration','month','interests','objective','event','sport','avoid','domestic',
        'accessible','dry','lowHumidity','minTemp','shortFlight','budgetBasis','conflict','advisorRooms')}
    try:
        if b['dateMode']=='Undecided':b['start']=b['end']=''
        assert_dates=b['dateMode']=='Undecided' or date.fromisoformat(b['end'])>date.fromisoformat(b['start'])>=date.today()
        valid=assert_dates and 0<int(b['party'])<=200 and b['destination'] and b['origin'] and b['ages']
    except ValueError:
        valid=False
    check(valid,'Check destination, party, departure, ages and future dates',422)
    import geography
    check(b['destination'].casefold()!='palm beach','Choose Palm Beach, Aruba or Palm Beach, Florida',422)
    if b['destination'].casefold()=='palm beach, aruba':b['destination']='Aruba'
    if b['destination'].casefold()=='palm beach, florida':b['destination']='Palm Beach, Florida'
    for entry in geography.suggestions():
        city=entry['city']
        if b['destination'].casefold()==entry['label'].casefold() or b['destination'].upper() in entry['codes']:
            b['destination']={'ZRH':'Zurich','CUN':'Cancún','MBJ':'Montego Bay','AUA':'Aruba'}.get(b['destination'].upper(),city)
        if b['origin'].casefold()==entry['label'].casefold():
            b['origin']=entry['codes'][0]
    if b['destination'].casefold()=='cancun':b['destination']='Cancún'
    center=geography.resolve(b['destination'])
    if b['destination']=='Palm Beach':b['destination']='Aruba'
    b['departureAirports']=flights.airports(b['origin'])
    if center:b['location']=center
    check(not b['margin'] or (b['margin'].isdigit() and len(b['margin'])<=5),'Check budget flexibility',422)
    b['rooms']=b['rooms'] or '1'
    if b['rooms']:
        import re
        ages=[] if b['ages'].lower()=='adults only' else re.split(r'\s*(?:,|and)\s*|\s+',b['ages'])
        check(all(re.fullmatch(r'\s*\d{1,2}',a) and int(a)<=17 for a in ages) and
              b['rooms'].isdigit() and len(b['rooms'])<=3 and 1<=int(b['rooms'])<=int(b['party'])-len(ages)
              and (int(b['party'])<=9 or b['group']=='yes') and not (ages and 'Adults only' in b['required']),
              'Check room occupancy, party size and ages',422)
    check(not ('Adults only' in b['required'] and 'Family friendly' in b['required']),'Choose one guest policy',422)
    if b['seating']=='On lap':
        check(sum(int(a)<2 for a in ages)<=int(b['party'])-len(ages),'Each lap infant needs an adult',422)
    check(not b['minTemp'] or bool(re.fullmatch(r'-?\d{1,3}',b['minTemp'])),'Check the minimum temperature',422)
    if b['budget']:
        check(number(b['budget'])>0,'Use a positive budget or leave it open',422)
    return b


@app.post('/api/places')
def places(r:Request,data:dict):
    import geography
    with database() as run:
        s=session(run,r)
    query=str(data.get('query','')).strip()[:60]
    air=geography.airport_matches(query) if data.get('field') in ('origin','destination') else []
    broad=discovery.names(query) if data.get('field')=='destination' else []
    results=broad or (air if air and data.get('field')=='origin' else (geography.autocomplete(query)+air)[:6])
    results=list({o['label']:o for o in results}.values())
    if results:
        with database() as run:
            key='places:'+r.cookies['sid']
            recent=(read(run,key) or {}).get('rows',[])
            write(run,key,dict(rows=(results+recent)[:40],until=time.time()+1800))
    return results


def planner_input(r,data,run=None):
    b=brief_data(data)
    key='places:'+r.cookies.get('sid','')
    if run:recent=read(run,key) or {}
    else:
        with database() as db:recent=read(db,key) or {}
    for entry in recent.get('rows',[]):
        for field in ('origin','destination'):
            if entry['label']==b[field]:
                if 'lat' not in entry or 'lon' not in entry:continue
                b[field+'Location']=entry
                if field=='destination' and str(entry.get('id','')).startswith('iata:'):
                    import geography
                    match=geography.resolve(entry['city'])
                    if match and entry['country']==match['country'] and entry['codes'][0] in match['codes']:
                        b[field]=entry['city']
                        b['location']=match
                    else:
                        b[field]=entry['codes'][0]
                        b['location']=entry
                    continue
                if field=='destination' and str(entry.get('id','')).isdigit():
                    b['location']=entry
                    continue
                if entry['codes']:
                    b[field]=entry['codes'][0] if field=='origin' else ('Aruba' if entry['country']=='AW' else entry['city'])
    b['departureAirports']=flights.airports(b['origin'])
    return b


@app.post('/api/discover')
def discover(r:Request,data:dict):
    with database() as run:
        s=session(run,r)
        w=read(run,space(s))
        if data.get('early') is True:
            raw=data.get('brief')
            check(isinstance(raw,dict) and raw.get('destination'),'Enter a destination',422)
            b=brief_data(dict(brief={**raw,'dateMode':'Undecided','origin':raw.get('origin') or 'Undecided',
                     'party':raw.get('party') or 1,'ages':raw.get('ages') or 'Adults only'}))
        else:b=planner_input(r,data,run)
    result=discovery.discover(b,public_records(w),w['settings'].get('disabled',[]))
    if data.get('early') is True:
        result.pop('private')
        return result
    token=uid()
    with database() as run:
        write(run,'areas:'+r.cookies['sid'],dict(token=token,brief=b,areas=result.pop('private'),
              message=result['message'],until=time.time()+3600))
    return dict(result,token=token)


@app.post('/api/options')
def options(r:Request,data:dict):
    with database() as run:
        s=session(run,r)
        w=read(run,space(s))
    b=planner_input(r,data)
    disabled=w['settings'].get('disabled',[])
    library=sources(b,disabled)+public_records(w)
    if not DEMO:
        library.extend(dict(x,destination=b['destination']) for x in atlas.nearby(b.get('location'),['hotel','resort'])
                       if x['style'].title() not in disabled and x['title'] not in {o['title'] for o in library})
    offers=candidates(library,b)
    rates=market.estimates(b,offers,disabled)
    unique={}
    for item in offers:
        key=(item['destination'],item['title'])
        if key in unique and unique[key].get('total')!=item.get('total'):
            unique[key].pop('total',None)
        else:
            unique[key]=visible(item,s.get('agent',False))
            if w['settings'].get('propertyPhotos',True) and item.get('photos'):
                unique[key]['photos']=item['photos']
    for item in list(unique.values()):
        name=item['title']
        if name in rates:
            if rates[name]: item['estimate']=rates[name]
            else:unique.pop((item['destination'],name),None)
    return [o for o in unique.values() if not (b.get('strict')=='Strict' and b.get('budget') and not o.get('estimate'))]


@app.post('/api/routes')
def routes(r:Request,data:dict):
    b=planner_input(r,data)
    with database() as run:
        s=session(run,r)
        w=read(run,space(s))
    eligible=candidates(public_records(w),dict(b,destination='Anywhere')) if b.get('required') else public_records(w)
    alternatives=flights.choices(b,eligible,w['settings'].get('disabled',[]))
    snapshot=uid()
    with database() as run:
        write(run,'routes:'+s['space'],dict(id=snapshot,brief=b,results=alternatives,until=time.time()+1800))
    return dict(flights.public(alternatives),snapshot=snapshot)


def find_trip(w,s,key):
    t=next((trip for trip in w['trips'] if trip['id']==key),None)
    check(t and (not s.get('advisorRevision') or t.get('assigned')==s['email']) and (s['agent'] or (s['email'] and s['email']==t['email'])))
    return t


@app.post('/api/market')
def market_search(r:Request,data:dict):
    key=data.get('id')
    with database() as run:
        s=session(run,r)
        check(s.get('agent'))
        w=read(run,space(s))
        t=find_trip(w,s,key)
        disabled=w['settings'].get('disabled',[])
    # External calls must not block other workspace transactions.
    result=market.search(t['brief'],data,disabled)
    result['suggestion']=suggest(result,t)
    with database() as run:
        current=session(run,r)
        check(current.get('agent') and space(s)==space(current))
        w=read(run,space(current))
        t=find_trip(w,current,key)
        t['searches']=[result]+t.get('searches',[])[:9]
        write(run,space(current),w)
        return dict(searches=t['searches'],calls=read(run,'flight-meter:'+day()[:7]) or 0)


@app.post('/api/returns')
def return_times(r:Request,data:dict):
    ref=data.get('ref')
    def authorized(run):
        s=session(run,r)
        check(s.get('agent'))
        w=read(run,space(s))
        t=find_trip(w,s,data.get('id'))
        check('Flights' not in w['settings'].get('disabled',[]) and flights.connected(),'Flight search unavailable.',409)
        latest=next(iter(t.get('searches',[])),{})
        check(isinstance(ref,str) and ref and any(row.get('returnRef')==ref for row in latest.get('air',{}).get('rows',[])),
              'Select an outbound from the latest search.',409)
    with database() as run:
        authorized(run)
        saved=read(run,'air:leg:'+ref)
        check(saved and saved['until']>time.time(),'Refresh the flight search to check return times.',409)
    result=market.fetch(saved['params'])
    with database() as run:
        authorized(run)
        return dict(result,calls=read(run,'flight-meter:'+day()[:7]) or 0)


def number(value):
    try:
        amount=round(float(value or 0),2)
        if 0<=amount<=100000000:
            return amount
    except (ValueError,TypeError):
        pass
    raise HTTPException(422,'Invalid amount')


@app.post('/api/do')
def command(r:Request,data:dict):
    def field(k,n=4000):
        return str(data.get(k,'')).strip()[:n]
    def fields(*keys):
        return {k:field(k) for k in keys}
    def amount(k):
        return number(data.get(k))
    op=field('op')
    with database() as run:
        s=session(run,r)
        w=read(run,space(s))
        agent=s['agent']
        email=s['email']
        t=None
        event=''
        if agent:
            shared={'message':['text'],'quote':['details'],'booking':['itinerary','confirmation'],
                    'settings':['promo','intro','brand','kicker'],'entry':['title','notes'] if data.get('public') else []}
            check(not any(contains_price(field(k)) for k in shared.get(op,[])),
                  'Share prices by phone or email only',422)
        if s.get('advisorRevision'):
            check(op not in ('settings','record','remove','clear','erase','publish','entry','promotion','supplier','template','slot'))
        if op=='team':
            check(agent and not DEMO and email==AGENT and not s.get('advisorRevision'))
            manage(w,data)
        elif op=='push':
            check(email and push_key())
            try:
                subscription(run,email,data.get('subscription'))
            except (ValueError,KeyError,TypeError):
                raise HTTPException(422,'Unsupported notification provider')
        elif op=='inquiry':
            contact=field('email',200).lower()
            check(re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',contact) and field('name') and data.get('consent'),'Enter contact details and confirm permission',422)
            if DEMO:
                contact='guest@example.test'
            elif email and not agent:
                check(email==contact,'Use your account email',422)
            choices=data.get('choices',[])
            check(isinstance(choices,list) and 1<=len(choices)<=15,'Choose a trip',422)
            t=inquiry(field('name',120),contact,planner_input(r,data,run),[str(x)[:200] for x in choices],field('phone',50),field('ref',50))
            if field('areaToken'):
                saved=read(run,'areas:'+r.cookies['sid'])
                check(saved and saved['token']==field('areaToken') and saved['until']>time.time()
                      and all(saved['brief'].get(k)==t['brief'].get(k) for k in saved['brief'] if k!='contact'),
                      'Your trip changed or expired. Refresh your areas before sending.',409)
                t['areas']=[a for title in dict.fromkeys(t['choices']) for a in saved['areas'] if a['title']==title]
                check(t['choices']==['Custom vacation'] or len(t['areas'])==len(t['choices'])<=4,'Review selected areas.',422)
                t['discoveryNote']=saved['message']
            search=read(run,'routes:'+s['space']) if field('snapshot') else None
            if search and search['id']==field('snapshot') and search['until']>time.time() and all(
                    search['brief'][k]==t['brief'][k] for k in ('party','budget','ages','start','end','extras')):
                t['flights']=search['results']
                t['originalDestination']=search['brief']['destination']
            if t['brief'].get('contact')=='Phone':
                check(field('phone'),'Add a callback number',422)
            if field('slot'):
                check(w['settings']['appointments'] and field('phone') and field('slot') in view(s,w)['slots'],'Select an available time and enter a phone number',409)
                t['slot']=field('slot')
            if field('attachment'):
                check(DEMO,'Attachments disabled')
                doc=read(run,'upload:'+field('attachment'))
                check(doc and doc['space']==s['space'] and doc['sid']==r.cookies['sid'])
                t['documents'].append(dict(id=field('attachment'),name=doc['name'],shared=False))
                run('DELETE FROM records WHERE id=?','upload:'+field('attachment'))
            if s.get('advisorRevision'):t['assigned']=email
            w['trips'].insert(0,t)
            event='Inquiry received'
        elif op=='favorite':
            check(email)
            fav=w['favorites'].setdefault(email,[])
            title=field('title',150)
            fav.remove(title) if title in fav else fav.append(title)
        elif op in ('template','promotion','settings','supplier','entry','slot','record','remove','clear'):
            check(agent)
            if op=='template':
                w.setdefault('templates',[]).append(fields('title','text','kind'))
            if op=='promotion':
                w.setdefault('promotions',[]).append(fields('title','until','eligibility'))
            if op=='settings':
                w['settings']=dict(**fields('kicker','intro','featured','cover','promo','until'),
                    disabled=[k for k in CATEGORIES if data.get('hide'+k)],brand=field('brand',45) or 'FareSight',**{k:bool(data.get(k)) for k in ('appointments','sharing','reviews','uploads','autoRates','explain','propertyPhotos')})
            if op=='supplier':
                check(not field('url') or urlparse(field('url')).scheme=='https','Use an HTTPS link',422)
                w['suppliers'].append(fields('title','url','notes'))
            if op=='entry':
                check(field('source').startswith('https://') and data.get('verified'),'Verify a source URL first',422)
                item=fields('destination','title','notes','style','source','expires','start','end','origin','ages','party')
                if amount('total'):
                    check(all(item.values()),'Enter the complete reference trip for a price',422)
                    item['total']=amount('total')
                w['knowledge'].append(dict(**item,checked=now(),public=bool(data.get('public'))))
            if op=='slot':
                check(field('slot')>now()[:16] and field('slot') not in w['slots'],'Choose a new future time',422)
                w['slots']=sorted(w['slots']+[field('slot')])
            if op=='record':
                w['ledger'].append(dict(**fields('title','kind'),total=amount('total'),time=now()))
            if op=='remove':
                key=field('key')
                check(key in ('suppliers','knowledge','slots','ledger','templates','promotions'))
                w[key]=[x for x in w[key] if x!=data.get('value')]
            if op=='clear':
                w['alerts']=[]
        else:
            t=find_trip(w,s,field('id'))
            if op=='message':
                check(field('text'),'Empty message',422)
                t['messages'].append(dict(text=field('text'),sender='Agent' if agent else 'Traveler',time=now()))
                if agent:
                    t['draft']=''
                event='New message'
            elif op=='decision':
                check(not agent)
                agency.decide(t,field('quote'),field('value'),now()[:10])
                event='Proposal '+field('value').lower()
            elif op=='review':
                check(not agent and t['status']=='Completed' and w['settings']['reviews'])
                t.update(review=field('review',600),published=False)
            else:
                check(agent)
                if op=='member':
                    people=t.setdefault('people',[])
                    check(len(people)<int(t['brief']['party']) and field('label',70) and amount('settled')<=amount('cost'),'Check party and expense amounts',422)
                    people.append(dict(label=field('label',70),cost=amount('cost'),settled=amount('settled')))
                elif op=='removeMember':
                    i=data.get('index')
                    check(type(i)==int and 0<=i<len(t.get('people',[])),'Unknown traveler',422)
                    t['people'].pop(i)
                elif op=='toggleTask':
                    index=data.get('index')
                    check(type(index)==int and 0<=index<len(t['tasks']),'Invalid task',422)
                    task=t['tasks'][index]
                    task['done']=not task.get('done')
                elif op=='draft':
                    t['draft']=field('text')
                elif op=='openRates':
                    i=data.get('index')
                    check(type(i)==int and 0<=i<len(t.get('searches',[])),'Search not found',422)
                    snapshot=t['searches'][i]
                    check(field('checked')==(snapshot.get('air',{}).get('checked') or snapshot.get('stay',{}).get('checked','')),'Results changed. Refresh first.',409)
                    t['searches'].insert(0,t['searches'].pop(i))
                elif op=='rateWatch':
                    market.watch(t,data)
                elif op=='package':
                    t['offers'].append(agency.package(data,now()))
                    t['timeline'].append(dict(time=now(),event='Package comparison saved'))
                elif op=='trackOffer':
                    agency.track_offer(t,data.get('index'),now())
                elif op=='offer':
                    check(amount('credit')<=amount('price')+amount('fees'),'Rewards cannot exceed gross price',422)
                    t['offers'].append(dict(**fields('supplier','terms','benefits','description','origin','departure','loyalty'),
                        price=amount('price'),fees=amount('fees'),transfer=amount('transfer'),credit=amount('credit'),time=now()))
                elif op=='quote':
                    check(field('expires')>=now()[:10] and amount('total') and field('details'),'Check expiry, details and amount',422)
                    agency.publish(t,field('option',200),amount('total'),field('details'),field('expires'),uid(),now())
                    event='Quote ready'
                elif op=='booking':
                    for k in ('deadline','cancel','refund'):
                        if field(k):
                            try:
                                date.fromisoformat(field(k))
                            except ValueError:
                                raise HTTPException(422,'Check deadline dates')

                    check(field('status') in ('Researching','Booked','Traveling','Completed','Canceled'))
                    check(field('status')!='Booked' or field('confirmation'),'Enter the supplier confirmation',422)
                    t['booking']=dict(payment=valid_link(field('payment')),frequency=max(1,min(168,amount('frequency') or 24)),
                                      threshold=amount('threshold'),alternative=field('alternative'),**fields('confirmation','itinerary','deadline','cancel','refund','group','balance','watch','notes'),
                                      paid=amount('paid'),penalty=amount('penalty'),target=amount('target'))
                    t['status']=event=field('status')
                    t['next_check']=0
                elif op=='observe':
                    check(amount('total') and field('basis'),'Enter comparable terms',422)
                    basis=field('basis')
                    terms=field('terms')
                    previous=next((o for o in t['observations'] if o['basis']==basis),None)
                    if previous:
                        check(not terms or terms==previous.get('terms',''),'Terms changed. Use a new reference.',409)
                        terms=previous.get('terms','')
                    t['observations'].append(dict(basis=basis,source=field('source'),terms=terms,time=now(),total=amount('total')))
                elif op=='task':
                    t['tasks'].append(fields('title','date'))
                elif op=='publish':
                    t['published']=not t['published']
                elif op in ('stop','restart'):
                    t['research']='Stopped' if op=='stop' else 'Queued'
                    t['job']=uid()
                elif op=='erase':
                    for doc in t['documents']:
                        (ROOT/doc['id']).unlink(missing_ok=True)
                    w['trips'].remove(t)
                    w['alerts']=[a for a in w['alerts'] if a['trip']!=t['id']]
                    import json
                    for key,raw in run("SELECT id,payload FROM records WHERE id LIKE 'mail:%'").fetchall():
                        if json.loads(raw).get('trip')==t['id']:
                            run('DELETE FROM records WHERE id=?',key)
                else:
                    raise HTTPException(422,'Unknown action')
        if event:
            t['timeline'].append(dict(time=now(),event=event))
            w['alerts'].insert(0,dict(event=event,trip=t['id'],time=now()))
            if not DEMO:
                for address in ([AGENT,t['email']] if op=='inquiry' else [t['email'] if agent else AGENT]):
                    if address:
                        write(run,'mail:'+uid(),dict(to=address,event=event,trip=t['id']))
        write(run,space(s),w)
        return view(s,w,run)


@app.post('/api/upload')
def upload(r:Request,file:UploadFile,trip:str=''):
    with database() as run:
        s=session(run,r)
        w=read(run,space(s))
        check(DEMO and w['settings']['uploads'],'Persistent uploads disabled. Use temporary extraction instead.')
        content=file.file.read(5000001)
        check(len(content)<=5000000 and content.startswith((b'%PDF-',b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')),'Use a PDF, JPEG or PNG up to 5 MB',422)
        key=uid()
        name=re.sub('[^a-zA-Z0-9_. -]','_',file.filename or 'file')[:90]
        if trip:
            check(s['agent'])
            t=find_trip(w,s,trip)
            t['documents'].append(dict(id=key,name=name,shared=True))
            write(run,space(s),w)
        else:
            write(run,'upload:'+key,dict(space=s['space'],sid=r.cookies['sid'],name=name))
        (ROOT/key).write_bytes(content)
        return {'key':key}


@app.get('/api/file/{trip}/{key}')
def document(r:Request,trip:str,key:str):
    with database() as run:
        s=session(run,r)
        t=find_trip(read(run,space(s)),s,trip)
        for d in t['documents']:
            if d['id']==key and (d['shared'] or s['agent']):
                return FileResponse(ROOT/key,filename=d['name'],media_type='application/octet-stream')
        q=next((q for q in t['quotes'] if q['id']==key),None)
        check(q)
        buf=io.BytesIO()
        c=Canvas(buf)
        brand=read(run,space(s))['settings']['brand']
        def heading():
            c.setFillColorRGB(.02,.28,.26)
            c.rect(0,744,596,98,stroke=0,fill=1)
            c.setFillColorRGB(1,1,1)
            c.setFont('Helvetica-Bold',10)
            c.drawString(44,805,'TRAVEL PROPOSAL')
            c.setFont('Times-Bold',22)
            c.drawString(44,769,brand[:40])
            c.setFillColorRGB(.06,.19,.21)
            c.setFont('Helvetica',12)
            c.drawRightString(545,30,str(c.getPageNumber()))
        heading()
        c.setFont('Helvetica',12)
        y=710
        for item in [t['name'],t['brief']['destination'],traveler_text(q.get('option','')),t['brief']['start']+' to '+t['brief']['end'],
                     'Practice itinerary' if DEMO else 'Subject to supplier confirmation',
                     'Current pricing by phone or email only. Review by '+q['expires'],'',traveler_text(q['details'])]:
            for line in simpleSplit(item,'Helvetica',12,495) or ['']:
                if y<48:
                    c.showPage()
                    heading()
                    y=710
                c.drawString(44,y,line)
                y-=19
        c.save()
        return Response(buf.getvalue(),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename=proposal.pdf'})


from fastapi.responses import RedirectResponse
from urllib.parse import urlencode


@app.get('/api/google')
def google(r:Request):
    check(not DEMO and ORIGIN and os.getenv('GOOGLE_CLIENT_ID') and os.getenv('GOOGLE_SECRET'),'Set Google credentials first',503)
    with database() as run:
        s=session(run,r)
        nonce=uid()
        write(run,'oauth:'+nonce,dict(sid=r.cookies['sid'],until=time.time()+300))
    query=urlencode(dict(client_id=os.environ['GOOGLE_CLIENT_ID'],scope='openid email',response_type='code',
                          redirect_uri=ORIGIN+'/api/callback',state=nonce))
    return RedirectResponse('https://accounts.google.com/o/oauth2/v2/auth?'+query)


@app.get('/api/callback')
def callback(r:Request,state:str,code:str):
    check(not DEMO and len(state)<=128 and len(code)<=4096)
    with database() as run:
        record=read(run,'oauth:'+state)
        check(record and record['sid']==r.cookies.get('sid') and record['until']>time.time())
        session(run,r)
        run('DELETE FROM records WHERE id=?','oauth:'+state)
    try:
        token=httpx.post('https://oauth2.googleapis.com/token',data=dict(client_id=os.environ['GOOGLE_CLIENT_ID'],
        client_secret=os.environ['GOOGLE_SECRET'],code=code,grant_type='authorization_code',redirect_uri=ORIGIN+'/api/callback'),timeout=10).json()
    except (ValueError,httpx.HTTPError):
        raise HTTPException(503,'Google unavailable. Restart sign-in.')
    check(isinstance(token,dict) and isinstance(token.get('id_token'),str) and token['id_token'])
    response=RedirectResponse('/#trips')
    try:
        login(r,response,{'credential':token['id_token']})
    except HTTPException as e:
        if e.detail!='Agent verification required':
            raise
        with database() as run:
            write(run,'challenge:'+r.cookies['sid'],dict(token=token['id_token'],until=time.time()+180,**getattr(r.state,'setup',{})))
        return RedirectResponse('/#verify')
    return response


@app.post('/api/verify')
def verify(r:Request,response:Response,data:dict):
    with database() as run:
        challenge=read(run,'challenge:'+r.cookies.get('sid',''))
        check(challenge and challenge['until']>time.time(),'Sign-in expired. Restart Google sign-in.')
    return login(r,response,dict(credential=challenge['token'],otp=data.get('otp')))


@app.post('/api/extract')
def confirmation(r:Request,file:UploadFile):
    from engine import extract
    with database() as run:
        check(session(run,r)['agent'])
    raw=file.file.read(2000001)
    check(len(raw)<=2000000,'File too large',422)
    try:
        return extract(raw,file.filename or '')
    except Exception:
        raise HTTPException(422,'Could not read file. Enter details manually.')


@app.post('/api/assistant')
def assistant(r:Request,data:dict):
    from engine import model
    with database() as run:
        s=session(run,r)
        check(s['agent'])
        w=read(run,space(s))
    w=scoped(s,w)
    brief=overview(w)
    context=[dict(status=t['status'],departure=t['brief']['start'],destination=t['brief']['destination'],
                  deadline=t['booking'].get('deadline'),tasks=[x.get('date') for x in t['tasks']])
             for t in w['trips'][:40]]
    fallback=f"{brief['active']} active trips. {len(brief['deadlines'])} upcoming payment or cancellation deadlines."
    if data.get('mode')=='message':
        fallback="Hi! I’m following up on your travel plans. Are there any dates, preferences or questions you'd like me to check before I finalize the options?"
        context=[]
        if data.get('id'):
            t=find_trip(w,s,str(data['id']))
            b=t['brief']
            context=[dict(destination=b['destination'],start=b['start'],end=b['end'],status=t['status'],party=b['party'])]
            ask_for={'Booked':'Please check the itinerary and let me know if any travel details have changed.',
                     'Quote ready':'Have you had a chance to review the trip options? I can go over current pricing by phone or email.',
                     'Accepted':'I will check availability before confirming the reservation. Please let me know if anything has changed.'}
            fallback='Hi! I’m following up about '+b['destination']+' for '+b['party']+' travelers on '+b['start']+'. '+ask_for.get(t['status'],'Are your dates and departure airport still flexible?')
    elif not os.getenv('PRIVATE_AI')=='yes':
        question=str(data.get('prompt','')).lower()
        if 'payment' in question or 'balance' in question:
            fallback='\n'.join(t['name']+' · '+t['brief']['destination']+' · $'+str(t['booking']['balance'])+' due '+str(t['booking'].get('deadline','')) for t in w['trips'] if t['booking'].get('balance') and t['status'] not in ('Canceled','Completed')) or 'No recorded balances.'
        elif 'price' in question:
            fallback='\n'.join(a['event'] for a in w['alerts'] if 'drop' in a['event']) or 'No open price alerts.'
        elif 'departure' in question or 'travel' in question:
            fallback='\n'.join(t['name']+' · '+t['brief']['start']+' · '+t['brief']['destination'] for t in w['trips'] if t['status']=='Booked') or 'No confirmed departures.'
    try:
        reply=model(str(data.get('prompt',''))[:600],context) if os.getenv('PRIVATE_AI')=='yes' else ''
    except Exception:
        reply=''
    return dict(text=reply or fallback,generated=bool(reply))


@app.get('/healthz')
def health():
    with database() as run:
        run('SELECT 1').fetchone()
    return {'healthy':True}


app.mount('/',StaticFiles(directory='web',html=True))
