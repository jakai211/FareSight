"""Budget-first exploration. Only the departure airport and dates leave this server."""
from datetime import date
import os
import time
import httpx
from destinations import AIR, breakdown
from store import DEMO, database, read, write

ARRIVALS={'MCO':'Orlando','MYR':'Myrtle Beach','MIA':'Miami','SJU':'Puerto Rico','NAS':'Bahamas',
          'CUN':'Mexico','MBJ':'Jamaica','HNL':'Hawaii','NRT':'Japan','HND':'Japan','JTR':'Greece','CFU':'Greece'}
ARRIVALS.update(PUJ='Dominican Republic',PLS='Turks and Caicos',AUA='Aruba',LIR='Costa Rica',
                LAS='Las Vegas',CDG='France',LHR='United Kingdom',BCN='Spain',FCO='Italy',OGG='Hawaii')
ARRIVALS.update(SAN='San Diego',ORD='Chicago',MDW='Chicago',JFK='New York',EWR='New York',LGA='New York',
                SFO='San Francisco',BOS='Boston',MSY='New Orleans',LAX='Los Angeles',DCA='Washington')
AREAS={'Newark':['EWR','JFK','LGA'],'New York':['JFK','EWR','LGA'],'Philadelphia':['PHL','EWR'],
       'Boston':['BOS','PVD'],'Miami':['MIA','FLL'],'Chicago':['ORD','MDW'],'Los Angeles':['LAX','BUR'],
       'Washington':['DCA','IAD','BWI'],'San Francisco':['SFO','OAK','SJC'],'Dallas':['DFW','DAL'],
       'Houston':['IAH','HOU'],'Atlanta':['ATL'],'Orlando':['MCO'],'Seattle':['SEA'],'Denver':['DEN']}
# Illustrative offsets for comparing origins in the rehearsal only.
OFFSETS={'EWR':0,'JFK':-25,'LGA':10,'PHL':-10,'BOS':25,'PVD':45,'MIA':0,'FLL':-15}


def airports(origin):
    origin=origin.lower().strip()
    for city,codes in AREAS.items():
        if origin==city.lower() or (origin in ('nyc','brooklyn','queens') and city=='New York'):
            return codes
        if origin.upper() in codes:
            return [origin.upper()]+[a for a in codes if a!=origin.upper()]
    from geography import resolve,KNOWN
    center=resolve(origin)
    if center:return center["codes"]
    if origin.upper() in KNOWN and len(origin)==3 and origin.isascii() and origin.isalpha():
        return [origin.upper()]
    return []


def connected():
    return bool(os.getenv('SERPAPI_KEY') and os.getenv('FLIGHT_MONTHLY_CALLS','0').isdigit()
                and 0<int(os.getenv('FLIGHT_MONTHLY_CALLS','0'))<=200)


def reserve(run):
    # Explore, Hotels and Flights share one account. Count attempts, including failures.
    meter='flight-meter:'+str(date.today())[:7]
    used=read(run,meter) or 0
    stamp=time.time()
    recent=[t for t in read(run,'search-hour') or [] if t>stamp-3600]
    if not connected() or used>=int(os.environ['FLIGHT_MONTHLY_CALLS']) or len(recent)>=45:
        return False
    write(run,meter,used+1)
    write(run,'search-hour',recent+[stamp])
    return True


from functools import wraps
from threading import Lock
_gates=[Lock() for _ in range(16)]


def coalesce(fn):
    @wraps(fn)
    def guarded(code,b):
        with _gates[hash((code,b['start'],b['end']))%len(_gates)]:
            return fn(code,b)
    return guarded


@coalesce
def explore(code,b):
    # Reserve a call before the request. Reuse only matching airport and dates.
    key='air:'+code+':'+b['start']+':'+b['end']
    with database() as run:
        old=read(run,key)
        if old and old['until']>time.time():
            return old['rows']
        if not reserve(run):
            return None
    try:
        result=httpx.get('https://serpapi.com/search.json',params=dict(engine='google_travel_explore',
            departure_id=code,outbound_date=b['start'],return_date=b['end'],type=1,adults=1,
            currency='USD',gl='us',hl='en',api_key=os.environ['SERPAPI_KEY']),timeout=7,follow_redirects=False)
        result.raise_for_status()
        body=result.json()
        from geography import AIRPORTS
        if body.get('search_parameters',{}).get('currency','USD')!='USD' or not isinstance(body.get('destinations'),list):
            return None
        rows=[]
        for item in body['destinations']:
            if not isinstance(item,dict) or item.get('currency','USD')!='USD':continue
            if item.get('start_date')!=b['start'] or item.get('end_date')!=b['end']:
                continue
            arrival=(item.get('destination_airport') or {}).get('code')
            price=item.get('flight_price')
            if isinstance(arrival,str) and (arrival in ARRIVALS or arrival in AIRPORTS) and type(price) in (float,int) and 0<price<100000:
                rows.append([arrival,price,item.get('number_of_stops')])
        with database() as run:
            write(run,key,dict(rows=rows,until=time.time()+1800))
        return rows
    except (httpx.HTTPError,ValueError,TypeError,AttributeError):
        with database() as run:
            write(run,key,dict(rows=None,until=time.time()+90))
        return None


def choices(b,library,disabled):
    origin=airports(b['origin'])
    if not b.get('start') or not b.get('budget') or float(b['budget'])<=0 or 'Flights' in disabled:
        return dict(mode='off',items=[],airports=[])
    real=connected()
    mode='indicative' if real else 'sample' if DEMO else 'offline'
    target=b['destination'].lower().removeprefix('the ')
    options=[]
    requested=[]
    partial=False
    for code in origin:
        if real:
            rows=explore(code,b)
            if rows is None:
                partial=True
                continue
        elif DEMO and code in OFFSETS:
            rows=[[a,AIR[d]+OFFSETS[code],None] for a,d in ARRIVALS.items() if a!='HND']
        else:
            continue
        for arrival,air,stops in rows:
            dest=ARRIVALS.get(arrival)
            if 'Nonstop' in b.get('required','') and stops!=0:continue
            if code==arrival or arrival in origin:
                continue
            if not dest and real:
                from geography import AIRPORTS
                place=AIRPORTS.get(arrival)
                fare=round(air*int(b['party']),2)
                if (b.get('required','').replace('Nonstop','').strip() or b.get('priority') in ('Beach','Water park','All-inclusive') or
                        not place or fare>=float(b['budget']) or 'Hotel' in disabled or
                        b['style'].lower() not in ('','flexible','hotel','resort') or
                        arrival in b.get('location',{}).get('codes',[])):continue
                options.append(dict(origin=code,arrival=arrival,destination=place['city']+', '+place['country'],
                    title='Check nearby stays',style=b['style'].lower() or 'flexible',tags=[],stops=stops,
                    parts={'Airfare':fare},airOnly=True,airportSearch=True))
                continue
            for o in library:
                if not o.get('directory') or o['destination']!=dest:
                    continue
                if real and b.get('priority')=='Water park' and 'water' not in o['tags']:continue
                if arrival=='NAS' and o['area']=='Freeport, Grand Bahama':continue
                if arrival in ('HNL','OGG') and o['area']!=('Maui' if arrival=='OGG' else 'Waikiki'):
                    continue
                if arrival in ('JTR','CFU') and o['area']!=('Santorini' if arrival=='JTR' else 'Corfu'):
                    continue
                if o['style'] not in ('resort','hotel') or b['style'].lower() not in ('','flexible',o['style']):
                    continue
                adults=b['ages'].lower()=='adults only'
                if 'adult' in o['tags'] and not adults:
                    continue
                if ('couples' in o['tags'] and (not adults or b['party']!='2')) or (arrival=='JTR' and not adults):
                    continue
                parts={'Airfare':round(air*int(b['party']),2)} if real else breakdown(o,b,air)
                match=target in (dest.lower(),o['area'].lower())
                if not parts or (not match and (sum(parts.values())>float(b['budget']) or real and parts['Airfare']>=float(b['budget']))):
                    continue
                (requested if match else options).append(dict(origin=code,arrival=arrival,destination=dest,title=o['title'],style=o['style'],
                                    tags=o['tags'],stops=stops,parts=parts,airOnly=real))
    options.sort(key=lambda x:(x['parts']['Airfare'],sum(x['parts'].values())))
    requested.sort(key=lambda x:(x['parts']['Airfare'],sum(x['parts'].values())))
    return dict(mode=mode,items=options,requested=requested,airports=origin,partial=partial)


def public(result):
    return dict({k:v for k,v in result.items() if k!='requested'},items=[{k:v for k,v in row.items() if k!='parts'} for row in result['items']])
