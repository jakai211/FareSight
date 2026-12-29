"""Conservative destination boundaries for combined air and hotel searches."""
import httpx
import atlas
from pathlib import Path
from math import radians,cos,sin,asin,sqrt
from conditions import POINTS,NEAR
from flights import ARRIVALS, AREAS

CODES={'Midtown Manhattan': 'JFK,EWR,LGA', 'Chicago Loop': 'ORD,MDW', 'San Diego Bayfront': 'SAN', 'Union Square': 'SFO', 'Logan Airport': 'BOS', 'New Orleans': 'MSY', 'LAX': 'LAX', 'Washington DC': 'DCA,IAD', 'Nassau': 'NAS', 'Orlando': 'MCO', 'Miami Beach': 'MIA,FLL', 'San Juan': 'SJU', 'Cancún': 'CUN', 'Montego Bay': 'MBJ', 'Punta Cana': 'PUJ', 'Providenciales': 'PLS', 'Palm Beach': 'AUA', 'Myrtle Beach': 'MYR', 'Santorini': 'JTR', 'Corfu': 'CFU', 'Grindelwald': 'ZRH', 'Andermatt': 'ZRH', 'Tokyo': 'HND,NRT', 'Waikiki': 'HNL', 'London': 'LHR,LGW', 'Paris': 'CDG,ORY', 'Rome': 'FCO', 'Barcelona': 'BCN', 'Las Vegas Strip': 'LAS', 'Negril': 'MBJ', 'Kahului': 'OGG', 'Liberia': 'LIR', 'Playa del Carmen': 'CUN', 'Hamilton': 'BDA'}
REGIONS={'Midtown Manhattan': 'US', 'Chicago Loop': 'US', 'San Diego Bayfront': 'US', 'Union Square': 'US', 'Logan Airport': 'US', 'New Orleans': 'US', 'LAX': 'US', 'Washington DC': 'US', 'Nassau': 'BS', 'Orlando': 'US', 'Miami Beach': 'US', 'San Juan': 'PR', 'Cancún': 'MX', 'Montego Bay': 'JM', 'Punta Cana': 'DO', 'Providenciales': 'TC', 'Palm Beach': 'AW', 'Myrtle Beach': 'US', 'Santorini': 'GR', 'Corfu': 'GR', 'Grindelwald': 'CH', 'Andermatt': 'CH', 'Tokyo': 'JP', 'Waikiki': 'US', 'London': 'GB', 'Paris': 'FR', 'Rome': 'IT', 'Barcelona': 'ES', 'Las Vegas Strip': 'US', 'Negril': 'JM', 'Kahului': 'US', 'Liberia': 'CR', 'Playa del Carmen': 'MX', 'Hamilton': 'BM'}
# City centers for bounding public hotel searches. Coordinates are approximate.
EXTRA={
 'Giza':('EG',30.01,31.21,'SPX,CAI'), 'Cairo':('EG',30.04,31.24,'CAI'),
 'Hurghada':('EG',27.25,33.81,'HRG'),'Luxor':('EG',25.69,32.64,'LXR'),
 'Sharm El Sheikh':('EG',27.92,34.33,'SSH'),'Aswan':('EG',24.09,32.90,'ASW'),
 'Freeport, Grand Bahama':('BS',26.53,-78.68,'FPO'),
 'Newark':('US',40.736,-74.173,'EWR,JFK,LGA'), 'Philadelphia':('US',39.95,-75.16,'PHL'),
 'Boston':('US',42.36,-71.06,'BOS'), 'Dallas':('US',32.78,-96.8,'DFW,DAL'),
 'Houston':('US',29.76,-95.37,'IAH,HOU'), 'Seattle':('US',47.61,-122.33,'SEA'),
 'Denver':('US',39.74,-104.99,'DEN'), 'Atlanta':('US',33.75,-84.39,'ATL'),
 'Tampa':('US',27.95,-82.46,'TPA,PIE'), 'Fort Lauderdale':('US',26.12,-80.14,'FLL,MIA'),
 'West Palm Beach':('US',26.715,-80.05,'PBI'), 'San Diego':('US',32.72,-117.16,'SAN'),
 'Phoenix':('US',33.45,-112.07,'PHX'), 'Charlotte':('US',35.23,-80.84,'CLT'),
 'Austin':('US',30.27,-97.74,'AUS'), 'Detroit':('US',42.33,-83.05,'DTW'),
 'Baltimore':('US',39.29,-76.61,'BWI'), 'Nashville':('US',36.16,-86.78,'BNA'),
 'Toronto':('CA',43.65,-79.38,'YYZ,YTZ'), 'Vancouver':('CA',49.28,-123.12,'YVR'),
 'Montreal':('CA',45.5,-73.57,'YUL'), 'Puerto Vallarta':('MX',20.65,-105.23,'PVR'),
 'Cabo San Lucas':('MX',22.89,-109.91,'SJD'), 'Mexico City':('MX',19.43,-99.13,'MEX'),
 'Willemstad':('CW',12.11,-68.93,'CUR'), 'Oranjestad':('AW',12.52,-70.04,'AUA'),
 'Bridgetown':('BB',13.1,-59.62,'BGI'), 'Santo Domingo':('DO',18.48,-69.91,'SDQ'),
 'Madrid':('ES',40.42,-3.7,'MAD'), 'Lisbon':('PT',38.72,-9.14,'LIS'),
 'Dublin':('IE',53.35,-6.26,'DUB'), 'Amsterdam':('NL',52.37,4.9,'AMS'),
 'Athens':('GR',37.98,23.73,'ATH'), 'Venice':('IT',45.44,12.33,'VCE'),
 'Florence':('IT',43.77,11.25,'FLR'), 'Zurich':('CH',47.38,8.54,'ZRH'),
 'Dubai':('AE',25.2,55.27,'DXB'), 'Singapore':('SG',1.29,103.85,'SIN'),
 'Sydney':('AU',-33.87,151.21,'SYD'), 'Bangkok':('TH',13.75,100.5,'BKK,DMK')}
CENTERS=POINTS.copy()
for city,(country,lat,lon,codes) in EXTRA.items():
    CENTERS[city]=(lat,lon)
    CODES[city]=codes
    REGIONS[city]=country
ALIASES={**NEAR,'Union, NJ 07088':'Newark','Union NJ 07088':'Newark','Union New Jersey':'Newark','07088':'Newark',
         'Orlando, Florida':'Orlando','Orlando, FL':'Orlando','Bahamas':'Nassau','New York':'Midtown Manhattan','NYC':'Midtown Manhattan','San Francisco':'Union Square',
         'Las Vegas':'Las Vegas Strip','Chicago':'Chicago Loop','Los Angeles':'LAX','Honolulu':'Waikiki',
         'Cancun':'Cancún','Miami':'Miami Beach','Washington':'Washington DC','Palm Beach, Florida':'West Palm Beach'}
KNOWN=set(','.join(CODES.values()).split(','))|{a for codes in AREAS.values() for a in codes}
# Scheduled passenger airports from OurAirports. Keep explicit metro mappings first.
AIRPORTS={}
SUBDIVISIONS={}
BY_CITY={}
with Path(__file__).with_name('airports.tsv').open(encoding='utf8') as file:
    for line in file:
        code,city,region,lat,lon=line.rstrip().split('\t')
        item=dict(city=city,country=region[:2],lat=float(lat),lon=float(lon),codes=[code],
                  label=f'{city}, {region} · {code}',id='iata:'+code)
        AIRPORTS[code]=item
        SUBDIVISIONS[code]=region[3:]
        BY_CITY.setdefault(atlas.norm(city),[]).append(item)
KNOWN.update(AIRPORTS)

def airport_matches(query):
    key=atlas.norm(query)
    if not 2<=len(key)<=60:return []
    exact=AIRPORTS.get(query.upper())
    rows=[entry for name,group in BY_CITY.items() if name.startswith(key) for entry in group]
    return (([exact] if exact else [])+sorted(rows,key=lambda x:len(x['city'])))[:5]

def resolve(area):
    key=area.casefold().strip()
    if ',' in area:
        city,code=map(str.strip,area.rsplit(',',1))
        if len(code)==2:
            base=resolve(city) if ',' not in city else None
            if base and base['country']==code.upper():return base
            matches=[x for x in BY_CITY.get(atlas.norm(city),[]) if x['country']==code.upper()]
            if matches:return dict(matches[0],codes=[x['codes'][0] for x in matches][:3])

    if key in ('palm beach, aruba','aruba'): key='palm beach'
    name=next((a for a in [*CENTERS,*ALIASES] if a.casefold()==key),None)
    if not name:
        if key.upper() in AIRPORTS:return AIRPORTS[key.upper()]
        if ' · ' in area:
            item=AIRPORTS.get(area.split(' · ')[-1].upper())
            if item and key==item['label'].casefold():return item
        cities=BY_CITY.get(atlas.norm(area),[])
        return atlas.resolve(area) or (cities[0] if len(cities)==1 else None)
    city=ALIASES.get(name,name)
    lat,lon=CENTERS[city]
    return dict(city=city,country=REGIONS[city],lat=lat,lon=lon,codes=CODES[city].split(','))

def compatible(center,gps):
    try:
        lat,lon=float(gps['latitude']),float(gps['longitude'])
        if not (-90<=lat<=90 and -180<=lon<=180):return False
        a,b=map(radians,(lat,center['lat']))
        h=sin((a-b)/2)**2+cos(a)*cos(b)*sin(radians(lon-center['lon'])/2)**2
        return 12742*asin(sqrt(min(1,h))) <= (10 if center['country']=='AW' else 35)
    except (KeyError,TypeError,ValueError,OverflowError):return False

def suggestions():
    return [dict(**resolve(city),label=city+', '+REGIONS[city]+' · '+codes)
            for city,codes in CODES.items()]

def autocomplete(query):
    import os,re
    from datetime import date
    from store import database,read,write
    local=atlas.lookup(query)
    if local:return local
    if query.upper() in AIRPORTS:return [AIRPORTS[query.upper()]]
    secret=os.getenv('GEOAPIFY_KEY')
    if not secret or not re.fullmatch(r"[^\W\d_][^\d@/?:]{2,58}",query):return []
    try:
        cap=min(1000,int(os.getenv('GEO_DAILY_CALLS','0')))
        meter='geo:'+date.today().isoformat()
        with database() as run:
            count=read(run,meter) or 0
            if count>=cap:return []
            write(run,meter,count+1)
        result=httpx.get('https://api.geoapify.com/v1/geocode/autocomplete',params=dict(text=query,type='city',format='json',limit=5,apiKey=secret),timeout=4)
        result.raise_for_status()
        rows=[]
        for item in result.json()['results'][:5]:
            try:
                city=item['city']
                label=', '.join(dict.fromkeys(x for x in (city,item.get('state'),item['country']) if x))
                lat,lon=float(item['lat']),float(item['lon'])
                if not city or not -90<=lat<=90 or not -180<=lon<=180:continue
                country=item['country_code'].upper()
                match=resolve(city)
                mapped=match and country==match['country'] and compatible(match,dict(latitude=lat,longitude=lon))
                rows.append(dict(city=city,label=label,lat=lat,lon=lon,country=country,id=item['place_id'],codes=match['codes'] if mapped else []))
            except (KeyError,TypeError,ValueError,AttributeError):continue
        return rows
    except (httpx.HTTPError,KeyError,TypeError,ValueError,AttributeError):
        return []
