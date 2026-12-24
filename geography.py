"""Conservative destination boundaries for combined air and hotel searches."""
from math import radians,cos,sin,asin,sqrt
from conditions import POINTS,NEAR
from flights import ARRIVALS, AREAS

CODES={'Midtown Manhattan': 'JFK,EWR,LGA', 'Chicago Loop': 'ORD,MDW', 'San Diego Bayfront': 'SAN', 'Union Square': 'SFO', 'Logan Airport': 'BOS', 'New Orleans': 'MSY', 'LAX': 'LAX', 'Washington DC': 'DCA,IAD', 'Nassau': 'NAS', 'Orlando': 'MCO', 'Miami Beach': 'MIA,FLL', 'San Juan': 'SJU', 'Cancún': 'CUN', 'Montego Bay': 'MBJ', 'Punta Cana': 'PUJ', 'Providenciales': 'PLS', 'Palm Beach': 'AUA', 'Myrtle Beach': 'MYR', 'Santorini': 'JTR', 'Corfu': 'CFU', 'Grindelwald': 'ZRH', 'Andermatt': 'ZRH', 'Tokyo': 'HND,NRT', 'Waikiki': 'HNL', 'London': 'LHR,LGW', 'Paris': 'CDG,ORY', 'Rome': 'FCO', 'Barcelona': 'BCN', 'Las Vegas Strip': 'LAS', 'Negril': 'MBJ', 'Kahului': 'OGG', 'Liberia': 'LIR', 'Playa del Carmen': 'CUN', 'Hamilton': 'BDA'}
REGIONS={'Midtown Manhattan': 'US', 'Chicago Loop': 'US', 'San Diego Bayfront': 'US', 'Union Square': 'US', 'Logan Airport': 'US', 'New Orleans': 'US', 'LAX': 'US', 'Washington DC': 'US', 'Nassau': 'BS', 'Orlando': 'US', 'Miami Beach': 'US', 'San Juan': 'PR', 'Cancún': 'MX', 'Montego Bay': 'JM', 'Punta Cana': 'DO', 'Providenciales': 'TC', 'Palm Beach': 'AW', 'Myrtle Beach': 'US', 'Santorini': 'GR', 'Corfu': 'GR', 'Grindelwald': 'CH', 'Andermatt': 'CH', 'Tokyo': 'JP', 'Waikiki': 'US', 'London': 'GB', 'Paris': 'FR', 'Rome': 'IT', 'Barcelona': 'ES', 'Las Vegas Strip': 'US', 'Negril': 'JM', 'Kahului': 'US', 'Liberia': 'CR', 'Playa del Carmen': 'MX', 'Hamilton': 'BM'}
KNOWN=set(','.join(CODES.values()).split(','))|{a for codes in AREAS.values() for a in codes}
def resolve(area):
    key=area.casefold().strip()
    if key in ('palm beach, aruba','aruba'): key='palm beach'
    name=next((a for a in [*POINTS,*NEAR] if a.casefold()==key),None)
    if not name:return
    city=NEAR.get(name,name)
    lat,lon=POINTS[city]
    return dict(city=city,country=REGIONS[city],lat=lat,lon=lon,codes=CODES[city].split(','))

def compatible(center,gps):
    try:
        lat,lon=float(gps['latitude']),float(gps['longitude'])
        if not (-90<=lat<=90 and -180<=lon<=180):return False
        a,b=map(radians,(lat,center['lat']))
        h=sin((a-b)/2)**2+cos(a)*cos(b)*sin(radians(lon-center['lon'])/2)**2
        return 12742*asin(sqrt(min(1,h))) <= (10 if center['country']=='AW' else 35)
    except (KeyError,TypeError,ValueError,OverflowError):return False
