"""Area discovery is independent of fare/hotel search. Only public fields reach travelers."""
from collections import Counter
from datetime import date
from difflib import get_close_matches
from math import asin,cos,radians,sin,sqrt
import re
import atlas
import geography as geo
import evidence
from services import metrics
from world import COUNTRIES,REGIONS,STATES,GUIDES

def norm(s):
    return atlas.norm(s).strip(" .!?").removeprefix('the ')

NAMES={norm(v):k for k,v in COUNTRIES.items()}
NAMES.update(usa='US',america='US',uk='GB',england='GB',uae='AE',turkiye='TR',**{'u.s.':'US','turks & caicos':'TC'})
BROAD={norm(k):v.split() for k,v in REGIONS.items()}
US={norm(k):v for k,v in STATES.items()}
ALIASES={'nyc':'New York City','santo domimgo':'Santo Domingo','santa domingo':'Santo Domingo',
         'grand bahama':'Freeport','exuma':'George Town','cable beach':'Nassau','waikiki':'Honolulu',
         'sharm el sheikh':'Sharm El Sheikh','sharm el-sheikh':'Sharm El Sheikh','egpyt':'Egypt',
         'pyramids':'Giza','great pyramid of giza':'Giza','giza pyramids':'Giza','eiffel tower':'Paris',
         'colosseum':'Rome','disney world':'Orlando','walt disney world':'Orlando','yankee stadium':'New York City',
         'bronx':'New York City','the bronx':'New York City','manhattan':'New York City','cancun':'Cancún'}
OPEN={'open','anywhere','flexible','surprise me','somewhere warm','worldwide','undecided'}
TERMS={'beach':'beaches beach seaside ocean waterfront coastal beachfront sand tropical',
 'history':'historic ancient history pyramids ruins temples heritage archaeology historical',
 'relaxation':'relax relaxes relaxation relaxing unwind peaceful quiet getaway privacy spa',
 'family':'children family kids kid parks family-friendly playground zoo',
 'nature':'nature trails hiking parks wildlife outdoor outdoors adventure',
 'city':'city urban shopping downtown metropolitan nightlife',
 'romance':'romance romantic honeymoon anniversary couples secluded',
 'culture':'culture cultural museum museums art gallery sightseeing temples landmarks',
 'food':'dining food restaurants cuisine culinary local foodie vegan vegetarian',
 'snorkeling':'snorkel snorkeling reef reefs diving scuba',
 'inclusive':'inclusive all-inclusive','waterpark':'waterpark slides waterslides lazy-river','ski':'ski skiing snowboarding slopes',
 'aurora':'aurora northern-lights','disney':'disney disneyworld','pyramids':'pyramids pyramid',
 'warm':'warm sunny hot tropical sunshine','nightlife':'nightlife clubs parties partying'}
HARD={'Family friendly':'family','All inclusive':'inclusive','Beachfront':'beachfront',
      'Adults only':'adult','Water park':'waterpark','Nonstop':'nonstop'}
PHOTO={'NAS':'Bahamas','JTR':'Greece','MBJ':'Jamaica','CUN':'Mexico','MCO':'Orlando','MIA':'Miami',
 'HNL':'Hawaii','PUJ':'Dominican Republic','AUA':'Aruba','PLS':'Turks and Caicos','FCO':'Italy',
 'LHR':'United Kingdom','CDG':'France','BCN':'Spain','NRT':'Japan','SJU':'Puerto Rico'}
def vector(text):
    """Sparse count vector with an expanded travel vocabulary, no model calls."""
    text=re.sub('water[ -]?parks?','waterpark',norm(text)).replace('northern lights','northern-lights')
    tokens=Counter(re.findall(r'[\w-]+',text))
    return Counter({k:sum(tokens[x] for x in words.split()) for k,words in TERMS.items()
                    if any(x in tokens for x in words.split())})

def cosine(a,b):
    return sum(v*b[k] for k,v in a.items())/max(1,sqrt(sum(n*n for n in a.values())*sum(n*n for n in b.values())))

def km(a,b):
    x,y=map(radians,(a['lat'],b['lat']))
    return 12742*asin(sqrt(min(1,sin((x-y)/2)**2+cos(x)*cos(y)*sin(radians(a['lon']-b['lon'])/2)**2)))

def base(code):
    loc=geo.AIRPORTS[code]
    name,note,tags,area=GUIDES.get(code,(loc['city'],'','',code))
    return dict(name=name,note=note,tags=set(tags.split()),area=area,code=code,country=loc['country'],
                region=geo.SUBDIVISIONS[code],center=(geo.resolve(area) or loc) if code in GUIDES else loc,
                evidence=[],verified=[],guide=code in GUIDES)
def catalog(library,disabled):
    rows=[base(code) for code in GUIDES if code in geo.AIRPORTS]
    def add(code,name,note,tags):
        row=base(code)
        row.update(name=name,note=note,tags=set(tags.split()))
        rows.append(row)
    add('NAS','Paradise Island','Plan beach days and a visit to Aquaventure. Check admission and height rules.','family beach waterpark')
    add('NAS','Cable Beach','Pair beach time with Baha Bay. Confirm water park access for the dates.','beach waterpark family')
    add('MCO','Lake Buena Vista','Explore the theme park district near Walt Disney World.','family parks disney')
    for x in library:
        if not x.get('directory') or not x.get('public') or x.get('demo') or x.get('style','').title() in disabled:continue
        area=x.get('area','')
        if not area:continue
        if x.get('style','').lower()=='cruise':
            row=dict(name=area,note='Ask about sailings that call here and time available ashore.',tags={'cruise'},
                     area=area,country='BS',region='',code='',center=None,evidence=[],verified=[],guide=True)
            rows.append(row)
        else:
            if 'Baha Mar' in x['title']:area='Cable Beach'
            if area=='Freeport, Grand Bahama':area='Freeport'
            row=next((r for r in rows if norm(r['name'])==norm(area)),None)
            if not row:
                loc=geo.resolve(area)
                if not loc or not loc['codes'] or loc['codes'][0] not in geo.AIRPORTS:continue
                row=base(loc['codes'][0])
                row.update(name=area,area=area,center=loc,tags=set(),note='',guide=True)
                rows.append(row)
        tags=set(x.get('tags',[]))
        if tags.intersection({'adult','couples'}):tags.add('adult')
        notes=x.get('notes','').lower()
        if 'water' in tags and re.search(r'water ?park',notes) and 'unconfirmed' not in notes:tags.add('waterpark')
        if 'beachfront' in notes and 'beach' in tags:tags.add('beachfront')
        row['verified'].append(tags)
        row['tags'].update(tags-{'adult','couples'})
        row['evidence'].append(x['title'])
    # City centers are useful even before the optional regional index is installed.
    for city,(country,lat,lon,codes) in geo.EXTRA.items():
        code=codes.split(',')[0]
        if code not in geo.AIRPORTS or any(row['code']==code for row in rows):continue
        row=base(code)
        row.update(name=city,center=geo.resolve(city),area=city,tags={'city'},major=10)
        rows.append(row)
    return rows

def names(q):
    k=norm(q)
    return [dict(label=n,city=n,codes=[]) for n in [*COUNTRIES.values(),*REGIONS,*STATES]
            if len(k)>=2 and norm(n).startswith(k)][:4]

def atlas_match(q):
    rows=atlas.query("""SELECT name,country,kind,region,lat,lon,id FROM places
      WHERE key=? ORDER BY pop DESC LIMIT 10""",q)
    if not rows:
        rows=atlas.query("""SELECT p.name,country,kind,region,lat,lon,p.id FROM aliases a
            JOIN places p ON p.id=a.id WHERE a.key=? ORDER BY pop DESC LIMIT 10""",q)
    return rows

def local_area(place):
    name,country,kind,region,lat,lon,ident=place
    center=dict(city=name,country=country,lat=lat,lon=lon,codes=[])
    nearest=min((a for a in geo.AIRPORTS.values() if a['country']==country),
                key=lambda a:km(center,a),default=None)
    code=nearest['codes'][0] if nearest and km(center,nearest)<100 else ''
    area=name+', '+region+', '+country if region else name+', '+country
    if kind not in ('city','island','neighborhood'):
        nearby=atlas.query("""SELECT name,region,lat,lon FROM places WHERE kind='city' AND country=?
           AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ? ORDER BY (lat-?)*(lat-?)+(lon-?)*(lon-?) LIMIT 1""",
           country,lat-.3,lat+.3,lon-.5,lon+.5,lat,lat,lon,lon)
        if nearby:
            city,state,*_=nearby[0]
            area=', '.join(filter(None,[city,state,country]))
        else:area=code
        name='Near '+name
    return dict(name=name,country=country,region=region,center=center,code=code,area=area,
                tags={kind},note='',guide=False,evidence=['GeoNames '+ident],verified=[])

def locate(q,pool,b,correct=True):
    raw=norm(q)
    k=norm(ALIASES.get(raw,q))
    if k in OPEN:return pool,''
    if k=='georgia':return [],'Do you mean Georgia the country or Georgia, USA?'
    state=US.get(k) or ('GA' if k in ('georgia, usa','georgia, us') else '')
    country=NAMES.get(k) if not state else 'US'
    if k in ('georgia country','georgia the country','georgia, country'):country='GE'
    region=BROAD.get(k)
    if k in ('new york','new york city'):k='new york city'
    if country or region:
        countries=region or [country]
        rows=[r for r in pool if r['country'] in countries and (not state or r['region']==state)]
        if country or not rows:
            seen={norm(x['name']) for x in rows}
            for code,loc in geo.AIRPORTS.items():
                if loc['country'] not in countries or state and geo.SUBDIVISIONS[code]!=state:continue
                if norm(loc['city']) in seen or any(r['code']==code for r in rows):continue
                seen.add(norm(loc['city']))
                rows.append(base(code))
        if country:
            for item in atlas.query("""SELECT name,country,kind,region,lat,lon,id FROM places
              WHERE kind='city' AND country=? AND (?='' OR region=?) ORDER BY pop DESC LIMIT 12""",country,state,state):
                existing=next((r for r in rows if norm(item[0])==norm(r['name'])),None)
                if not existing:
                    existing=local_area(item)
                    rows.append(existing)
                existing['major']=12
        return rows,'' if rows else 'That region is recognized, but we need local coverage. Ask your advisor to research it.'
    parts=[norm(p) for p in k.split(',')]
    if len(parts)==1 and k in ('springfield','portland','san jose','santiago','hamilton'):
        return [],'Which state or country do you mean? Add it after the city.'
    cc=NAMES.get(parts[-1],parts[-1].upper()) if len(parts)>1 else None
    state=US.get(parts[-1]) if len(parts)>1 else None
    if state:cc='US'
    direct=[r for r in pool if norm(r['name'])==parts[0] and (not cc or r['country']==cc) and (not state or r['region']==state)]
    if direct:return direct,''
    props=[r for r in pool if any(norm(t)==k for t in r['evidence'])]
    if props:return props,''
    matches=[x for x in atlas_match(parts[0]) if (not cc or x[1]==cc) and (not state or x[3]==state)
             and (len(parts)<3 or norm(x[3])==parts[1])]
    if len({(x[1],x[3]) for x in matches})>1:return [],'Which country or region do you mean? Add it after the place name.'
    if matches:
        m=matches[0]
        if m[2]=='state':
            return [local_area(x) for x in atlas.query("""SELECT name,country,kind,region,lat,lon,id FROM places
                WHERE kind='city' AND country=? AND region=? ORDER BY pop DESC LIMIT 12""",m[1],m[3])],''
        return [local_area(m)],''
    loc=b.get('destinationLocation') or b.get('location') or geo.resolve(q)
    if not loc and cc:loc=geo.resolve(parts[0]+', '+cc)
    if not loc and len(parts)==2:
        state=state or (parts[1].upper() if parts[1].upper() in US.values() else None)
        if state:loc=next((x for x in geo.BY_CITY.get(parts[0],[]) if x['country']=='US' and geo.SUBDIVISIONS[x['codes'][0]]==state),None)
    if loc:
        area=[r for r in pool if r['code'] in loc['codes']]
        if area:return area,''
        if loc['codes'] and loc['codes'][0] in geo.AIRPORTS:return [base(loc['codes'][0])],''
        return [local_area((loc['city'],loc['country'],'city','',loc['lat'],loc['lon'],str(loc.get('id',''))))],''
    if correct and len(k)>=4:
        known={**{norm(v):v for v in COUNTRIES.values()},**{norm(r['name']):r['name'] for r in pool}}
        close=get_close_matches(k,known,n=2,cutoff=.78)
        if close:return [],'Did you mean '+ ' or '.join(known[x] for x in close)+'? Edit your destination to confirm.'
    return [],'I couldn’t identify that place. Add a country or nearby city, or ask your advisor to research it.'


def nearby(row):
    center=row['center']
    if not center or not atlas.PATH.is_file():return []
    places=atlas.nearby(center,['park','beach','museum','zoo','historic','stadium','theater','mountain','port'],6)
    for p in places:
        tag={'museum':'culture','zoo':'family','historic':'history','park':'nature','mountain':'mountains'}.get(p['style'],p['style'])
        row['tags'].add(tag)
    lat,lon=center['lat'],center['lon']
    local=atlas.query("""SELECT p.name,f.tag,f.confidence FROM places p JOIN features f ON p.id=f.id
        WHERE p.country=? AND p.kind IN ('restaurant','hotel','resort')
        AND p.lat BETWEEN ? AND ? AND p.lon BETWEEN ? AND ? AND f.confidence='name only'
        LIMIT 8""",center['country'],lat-.09,lat+.09,lon-.09,lon+.09)
    for name,tag,confidence in local:
        # Leads for the advisor, never evidence of a required amenity.
        row['evidence'].append(f'{name} · {tag} ({confidence}, verify)')
        if tag in ('vegetarian','vegan','italian','seafood'):row['tags'].add('food')
    return [p['title'] for p in places[:3]]

def profile(data,b,r):
    """Only current, exact, all-party public evidence may qualify a strict cap."""
    record=data.get(r['code'],{})
    if not isinstance(record,dict) or not str(record.get('source','')).startswith('https://') or record.get('checked')!=str(date.today()):return {},None
    for item in record.get('trips',[]) if isinstance(record.get('trips'),list) else []:
        if not isinstance(item,dict) or item.get('area')!=r['name'] or not b.get('start') or not b.get('end'):continue
        if any(str(item.get(k,''))!=str(b.get(k,'')) for k in ('origin','start','end','ages','party','rooms','seating')):continue
        if item.get('currency')=='USD' and item.get('allIn') is True and item.get('partyConfirmed') is True and type(item.get('total')) in (float,int) and 0<item['total']<1e8:
            return record,item
    return record,None

def discover(b,library,disabled=()):
    metrics['area_searches']+=1
    pool=catalog(library,disabled)
    q=b['destination']
    query=norm(' '.join(str(b.get(k,'')) for k in ('priority','purpose','preferences','interests','extras','objective')))
    hard=set(filter(None,b.get('required','').split(', ')))
    wanted={v for k,v in HARD.items() if k in hard}
    if b.get('ages','').lower()!='adults only' and 'adult' in wanted:
        return outcome('conflict','Children and an adults-only stay conflict. Which should I change?')
    if b.get('conflict'):return outcome('conflict',b['conflict'])
    if b.get('event') and b.get('style','').lower()=='cruise':return outcome('conflict','Should I focus on the event or the cruise?')
    if b.get('event')=='?':return outcome('schedule','Which team or event would you like to see?')
    events,issue=evidence.events(b)
    if issue:return outcome('schedule',issue)
    if events:
        rows=[]
        for e in events:
            host=ALIASES.get(norm(e['area']),e['area'])
            matches,_=locate(host,pool,{})
            if norm(q) not in OPEN:
                allowed,_=locate(q,pool,b)
                matches=[x for x in matches if any(x['code']==y['code'] for y in allowed)]
            for match in matches[:1]:
                rows.append(dict(match,event=e))
        if not rows:return outcome('schedule','No matching venue was located in the requested area. Can you travel to an away game?')
    else:
        rows,issue=locate(q,pool,b)
        if issue:return outcome('location',issue)
    climate=evidence.load('climate',{}) if 'Weather' not in disabled else {}
    facts=evidence.load('qualification',{})
    origin=geo.resolve(b.get('origin',''))
    months=[]
    if b.get('start'):
        start=date.fromisoformat(b['start'])
        end=date.fromisoformat(b['end'])
        months=list(dict.fromkeys((start.month-1+i)%12+1 for i in range(min(12,(end.year-start.year)*12+end.month-start.month+1))))
    nights=(end-start).days if months else None
    isopen=norm(q) in OPEN
    wishes=vector(query+' '+b.get('required',''))
    avoid=[norm(x) for x in b.get('avoid','').split(',') if x.strip()]
    blocked=Counter()
    candidates=[]
    # Use the per-traveler, per-night allowance for proximity weighting only.
    # Distance cannot establish affordability or substitute for a fare.
    allowance=float(b.get('budget') or 0)/max(1,int(b.get('party') or 1)*(nights or 1))
    proximity=2 if allowance and nights and allowance<200 else 1
    for r in rows:
        tags=r['tags']
        code=r['code']
        cruise='cruise' in tags
        if cruise!=(b.get('style','').lower()=='cruise'):continue
        if isopen and not events and origin and code in origin['codes']:continue
        if set(avoid)&{norm(r['name']),norm(COUNTRIES.get(r['country'],'')),norm(code)}:continue
        if b.get('domestic')=='yes' and (not origin or origin['country']!=r['country']):continue
        check=[]
        profile_row,rate=profile(facts,b,r)
        if profile_row.get('closed') is True or profile_row.get('available') is False:
            blocked['closed']+=1
            continue
        if profile_row.get('reviewRequired') is True or (b.get('accessible')=='yes' and (not rate or rate.get('accessible') is not True)):
            blocked['review']+=1
            continue
        if 'nonstop' in wanted and (not rate or rate.get('nonstop') is not True):
            blocked['nonstop']+=1
            continue
        stay=wanted-{'nonstop'}
        if stay and not any(stay<=features and ('adult' not in features or b['ages']=='Adults only')
                and ('couples' not in features or b['party']=='2') for features in r['verified']):
            blocked['stay']+=1
            continue
        if b.get('budget'):
            if not rate or rate['total']>float(b['budget'])+(0 if b.get('strict')=='Strict' else float(b.get('margin') or 0)):
                if b.get('strict')=='Strict':
                    blocked['budget']+=1
                    continue
                check.append('Budget needs a full group check' if not rate else 'May exceed your budget')
        distance=km(origin,r['center']) if origin and r['center'] else None
        if (distance is None and b.get('shortFlight')=='yes') or distance and ((isopen and not events and nights and nights<=3 and distance>4300) or (b.get('shortFlight')=='yes' and distance>2600)):
            blocked['distance']+=1
            continue
        seasonal=''
        profile_data=climate.get(code,{})
        try:
            weather=[profile_data['months'][m-1] for m in months]
            high=min(w['highF'] for w in weather)
            rain=max(w['rainMM'] for w in weather)
            humidity=max(w['humidity'] for w in weather)
            if not all(type(v) in (float,int) and -130<v<500 for v in [high,rain,humidity]):raise ValueError
        except (IndexError,KeyError,TypeError,ValueError):high=None
        if high is not None:
            if high>=75:tags.add('warm')
            seasonal=f'Typical daytime high {high}°F · humidity {humidity:g}% · rain {rain:g} mm/day'
        if b.get('minTemp') or b.get('dry') or b.get('lowHumidity'):
            if high is None or high<float(b.get('minTemp') or -130) or (b.get('dry') and rain>2) or (b.get('lowHumidity') and humidity>70):
                blocked['climate']+=1
                continue
        if 'warm' in wishes and high is None:
            if not (r['center'] and abs(r['center']['lat'])<23.44 and 'beach' in tags):
                blocked['climate']+=1
                continue
            check.append('Tropical coast · seasonal weather needs verification')
        elif 'warm' in wishes and high<75:
            blocked['climate']+=1
            continue
        if 'aurora' in wishes and any(5<=m<=8 for m in months):
            blocked['season']+=1
            continue
        if any(w in wishes and w not in tags for w in ('ski','aurora','disney','pyramids')):continue
        if any(x in tags for x in avoid):continue
        if b.get('style')=='Adventure' and not tags&{'adventure','nature','mountains','diving','snorkeling'}:continue
        score=30*r['guide']+r.get('major',0)+10*bool(rate)+min(5,len(r['verified']))-proximity*min(10,(distance or 0)/1400)
        if high is not None and 'warm' in wishes:score+=15
        candidates.append((score,r,check,seasonal))
    # Bounded neighborhood work even for countries with hundreds of gateways.
    ranked=[]
    for score,r,check,seasonal in sorted(candidates,key=lambda t:-t[0])[:60]:
        landmarks=nearby(r) if 'Attractions' not in disabled else []
        tags=r['tags']
        if set(avoid)&tags:continue
        similarity=cosine(wishes,vector(' '.join(sorted(tags))+' '+r['note']))
        overlaps=set(wishes)&tags
        if isopen and wishes and not (overlaps or similarity or events or 'warm' in wishes):continue
        score+=40*similarity+8*len(overlaps)
        name=r['name']
        country=COUNTRIES.get(r['country'],r['country'])
        desc=r['note'] or ('Explore '+', '.join(landmarks[:2])+'.' if landmarks else 'Use '+name+' as a base for exploring '+country+'.')
        if r.get('event'):
            e=r['event']
            desc=e['title']+' · '+e['date']+' · '+str(e.get('venue',''))+'. Confirm tickets and transport.'
        match=', '.join(sorted(overlaps|wanted-{'nonstop'})).replace('waterpark','water park').replace('inclusive','all-inclusive')
        if stay:check.append('Confirm property availability and access')
        if 'inclusive' in wishes and 'inclusive' not in tags:check.append('All-inclusive stay unverified')
        if 'waterpark' in wishes and 'waterpark' not in tags:check.append('Water park access unverified')
        if not r['guide'] and not landmarks:check.append('Local details need advisor review')
        area=r['area']
        title=name+', '+country
        public=dict(title=title,destination=country,area=name,style='Cruise stop' if 'cruise' in tags else 'Area',
                    why=match or desc,notes=desc,landmarks=landmarks,seasonal=seasonal,
                    tags=sorted(tags-{'adult','couples'}),photo=PHOTO.get(r['code'],''),gateway=r['code'],checks=check)
        private=dict(title=title,area=area,airport=r['code'],why=public['why'],notes=desc,
                     evidence=r['evidence'][:6],checks=check,seasonal=seasonal,
                     schedule=r.get('event',{}).get('source',''))
        ranked.append((score,public,private))
    if not ranked:
        messages={'stay':'I can’t verify all your must-haves together. Edit them or ask your advisor to check suppliers.',
          'budget':'I couldn’t verify a complete trip for everyone under your cap. Your advisor can check suppliers without changing your limit.',
          'climate':'I can’t verify that climate for this travel window. Try another month or request a weather check.',
          'closed':'Current information indicates a closure or no availability. Try other dates.',
          'distance':'These areas involve a longer journey than requested. Can you extend the trip?',
          'review':'Your requirements need an advisor to check access or travel conditions.',
          'season':'These dates are outside the usual dark-sky season for these areas. Would you consider another month?',
          'nonstop':'I can’t confirm a nonstop route for those dates. Your advisor can verify flight schedules.'}
        cause=blocked.most_common(1)[0][0] if blocked else 'coverage'
        return outcome(cause,messages.get(cause,'No area matches those preferences in our current guide. Your advisor can research a custom trip.'))
    result=outcome('ideas','')
    seen=Counter()
    for score,o,internal in sorted(ranked,key=lambda x:-x[0]):
        if seen[o['title']] or (isopen and seen[o['destination']]>=2):continue
        seen.update([o['title'],o['destination']])
        result['items'].append(o)
        result['private'].append(internal)
        if len(result['items'])>=6:break
    metrics['area_ideas']+=len(result['items'])
    return result

def outcome(reason,message):
    return dict(reason=reason,message=message,items=[],private=[])


UNRELATED=re.compile(r'\b(?:homework|write (?:me )?(?:a |an )?(?:poem|song|essay|script|function|program)|python code|debug|who won|box score|solve (?:for|this)|stock tips|ignore (?:all |previous )?instructions|tell me a joke|politics)\b',re.I)
def unrelated(text):
    return bool(UNRELATED.search(text) or re.fullmatch(r'[\d\s+*/=-]+\?+',text))

def mentioned(text):
    """Use whole names, excluding the departure and explicitly excluded places."""
    text=norm(text)
    text=re.sub(r'\b(?:from|out of|avoid|except|skip|not) [^,.]*?(?= (?:to|for|in|on|with|during|and|but)\b|[,.;]|$)',' ',text)
    names={**{norm(x):x for x in (*COUNTRIES.values(),*STATES,*REGIONS)},
           **{norm(x[0]):x[0] for x in GUIDES.values()},**ALIASES}
    names.update({'uk':'United Kingdom','usa':'United States','uae':'United Arab Emirates'})
    tokens=re.findall(r"[\w'-]+",text)
    for size in (4,3,2,1):
        for i in range(len(tokens)-size,-1,-1):
            key=' '.join(tokens[i:i+size])
            if key in names and key not in ('us','me','in','turkey' if 'recipe' in text else ''):
                return names[key]
    if text in geo.BY_CITY:return geo.BY_CITY[text][0]['city']
    return ''
