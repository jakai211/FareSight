"""MET Norway destination snapshots. Never send itinerary or traveler data."""
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
import os
import threading
import time

import httpx
from store import database, read, write

# Approximate city centers, not the location of the traveler or property.
POINTS={
 'Midtown Manhattan':(40.76,-73.98),'Chicago Loop':(41.88,-87.63),'San Diego Bayfront':(32.70,-117.16),
 'Union Square':(37.79,-122.41),'Logan Airport':(42.36,-71.01),'New Orleans':(29.95,-90.07),
 'LAX':(33.94,-118.40),'Washington DC':(38.91,-77.03),
 'Nassau':(25.08,-77.34),'Orlando':(28.54,-81.38),'Miami Beach':(25.79,-80.13),
 'San Juan':(18.47,-66.11),'Cancún':(21.16,-86.85),'Montego Bay':(18.47,-77.92),
 'Punta Cana':(18.58,-68.41),'Providenciales':(21.78,-72.27),'Palm Beach':(12.57,-70.04),
 'Myrtle Beach':(33.69,-78.89),'Santorini':(36.42,25.43),'Corfu':(39.62,19.92),
 'Grindelwald':(46.62,8.04),'Andermatt':(46.64,8.59),'Tokyo':(35.68,139.69),
 'Waikiki':(21.28,-157.83),'London':(51.51,-0.13),'Paris':(48.86,2.35),
 'Rome':(41.90,12.50),'Barcelona':(41.39,2.17),'Las Vegas Strip':(36.11,-115.17),
 'Negril':(18.27,-78.35),'Kahului':(20.89,-156.47),'Liberia':(10.63,-85.44),
 'Playa del Carmen':(20.63,-87.07),'Hamilton':(32.29,-64.78)}
NEAR={'Paradise Island':'Nassau','Lake Buena Vista':'Orlando','Walt Disney World':'Orlando',
      'Maui':'Kahului','Guanacaste':'Liberia','Riviera Maya':'Playa del Carmen','Royal Naval Dockyard':'Hamilton'}
LOCK=threading.Lock()


def series(place,contact):
    key='forecast:'+place
    with LOCK:
        with database() as run:
            old=read(run,key) or {}
        stamp=time.time()
        if old.get('until',0)>stamp:
            return old
        headers={'User-Agent':'FareSight/1.0 ('+contact+')'}
        if old.get('modified'):
            headers['If-Modified-Since']=old['modified']
        lat,lon=POINTS[place]
        r=httpx.get('https://api.met.no/weatherapi/locationforecast/2.0/compact',
                    params=dict(lat=lat,lon=lon),headers=headers,timeout=7,follow_redirects=False)
        if r.status_code==304:
            result=old
        else:
            r.raise_for_status()
            data=r.json()['properties']
            rows=[]
            for point in data['timeseries']:
                value=point['data']['instant']['details'].get('air_temperature')
                if type(value) in (float,int) and -100<value<80:
                    rows.append((point['time'][:10],round(value*1.8+32)))
            result=dict(rows=rows,updated=data['meta']['updated_at'],modified=r.headers.get('last-modified'))
        until=stamp+3600
        if r.headers.get('expires'):
            until=max(until,parsedate_to_datetime(r.headers['expires']).timestamp())
        result['until']=until
        with database() as run:
            write(run,key,result)
        return result


def forecast(brief,selected):
    contact=os.getenv('RESEARCH_CONTACT')
    if not contact:
        return ''
    place=next((o.get('area') for o in selected if o.get('directory')),brief['destination'])
    place=NEAR.get(place,place)
    if place not in POINTS:
        return 'No forecast location mapped for this request.'
    if brief['start']>str(date.today()+timedelta(days=10)):
        return 'Too early for a local forecast. Restart research nearer departure.'
    try:
        data=series(place,contact)
        days={}
        for day,value in data['rows']:
            if brief['start']<=day<=brief['end']:
                days.setdefault(day,[]).append(value)
        if not days:
            return 'No forecast samples for these dates yet.'
        return place+' · Sampled temperatures by UTC day · '+', '.join(
            f'{k} {min(v)}–{max(v)} °F' for k,v in days.items())+' · Forecast updated '+data['updated']
    except (httpx.HTTPError,KeyError,TypeError,ValueError,IndexError,AttributeError,OverflowError):
        return 'Forecast unavailable. Check local weather before travel.'
