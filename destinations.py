"""Editorial starter directory. USD inputs are demo assumptions, never supplier rates."""
import math
from datetime import date

# destination, area, name, category, interests, summary, official reference, sample nightly allowance
ROWS = [
 ('Bahamas','Nassau','Sandals Bahamas Nassau','Resort','romance couples inclusive beach luxury','Couples-only, all-inclusive beach stay with an offshore island. Formerly Sandals Royal Bahamian.','www.sandals.com/nassau/',820),
 ('Bahamas','Paradise Island','The Ocean Club, A Four Seasons Resort','Resort','romance privacy luxury beach','Versailles Gardens and oceanfront surroundings for a quieter escape.','www.fourseasons.com/oceanclub/',1480),
 ('Bahamas','Paradise Island','The Royal at Atlantis','Resort','family beach water','Aquaventure water park and marine exhibits. Check height limits for the slides.','www.atlantisbahamas.com/hotels/stay-at-the-royal',440),
 ('Bahamas','Nassau','Grand Hyatt Baha Mar','Resort','family beach water','Cable Beach and Baha Bay water park. Check resort fees and park hours.','bahamar.com/faq/',410),
 ('Bahamas','Nassau','Rosewood Baha Mar','Hotel','romance luxury beach spa','Cable Beach access, pools and spa facilities.','www.rosewoodhotels.com/en/baha-mar/overview/services',980),
 ('Bahamas','Nassau','SLS Baha Mar','Hotel','nightlife beach','A rooftop bar at the resort makes this an option for evenings out.','bahamar.com/skybar/',480),
 ('Bahamas','Paradise Island','The Cove at Atlantis','Resort','romance luxury beach','Suite accommodations and a separate adults-only pool.','www.atlantisbahamas.com/rooms/thecoveatlantis',800),
 ('Bahamas','CocoCay','Royal Caribbean · Perfect Day at CocoCay','Cruise','family beach water','Look for a sailing calling at CocoCay. Ship, port, dates and paid activities need confirmation.','www.royalcaribbean.com/cococay-cruises',0),
 ('Bahamas','Castaway Cay','Disney Cruise Line · Castaway Cay','Cruise','family beach','A private island stop on selected sailings. Confirm itinerary and cabin capacity.','disneycruise.disney.go.com/en-as/ports/castaway-cay/',0),
 ('Greece','Santorini','Canaves Oia Suites','Hotel','romance luxury privacy views','Caldera views from Oia. Verify seasonal opening and minimum guest age.','canaves.com/canaves-oia-suites/',810),
 ('Greece','Corfu','Ikos Dassia','Resort','family inclusive beach luxury','All-inclusive resort on Corfu with a beachfront setting. Check operating dates.','www.ikosresorts.com/resorts/ikos-dassia',740),
 ('Mexico','Riviera Maya','Hotel Xcaret México','Resort','family inclusive adventure water','Access to Xcaret parks under the All-Fun Inclusive plan. Check reservation requirements.','www.hotelxcaret.com/en/',620),
 ('Mexico','Cancún','JW Marriott Cancun Resort & Spa','Resort','romance spa luxury beach','Beachfront setting with an infinity pool and spa.','www.marriott.com/en-us/hotels/cunjw-jw-marriott-cancun-resort-and-spa/overview/',390),
 ('Jamaica','Montego Bay','Half Moon','Resort','family luxury beach','Beachfront resort with family activities. Ask about room configurations.','www.halfmoon.com/offers/family-offer',590),
 ('Jamaica','Montego Bay','Sandals Montego Bay','Resort','romance couples inclusive beach','Couples-only beach resort. Confirm reopening and availability before quoting.','www.sandals.com/montego-bay/',0),
 ('Switzerland','Andermatt','The Chedi Andermatt','Hotel','romance luxury spa mountains','Alpine hotel with spa facilities in Andermatt.','www.thechediandermatt.com/the-chedi',760),
 ('Switzerland','Grindelwald','Grindelwald-First','Adventure','mountains adventure','Mountain excursions including First Flyer. Check seasonal schedules and weather. Lodging is separate.','www.jungfrau.ch/en-gb/grindelwaldfirst/pure-adventure/',0),
 ('Japan','Tokyo','Imperial Hotel Tokyo','Hotel','city luxury','Hibiya base near Ginza and Marunouchi. Add Kyoto as a separate leg.','www.imperialhotel.co.jp/en/tokyo/access',430),
 ('Hawaii','Waikiki','Hilton Hawaiian Village','Resort','family beach water','Waikiki beachfront resort with multiple pools and water slides.','www.hilton.com/en/hotels/hnlhvhh-hilton-hawaiian-village-waikiki-beach-resort/things-to-do/pools/',380),
 ('Orlando','Walt Disney World',"Disney’s Polynesian Village Resort",'Resort','family parks','Resort monorail access. Theme park admission needs a separate quote.','disneyworld.disney.go.com/en-gb/faq/transportation/monorail-route/',680)
]
AIR=dict(Bahamas=380,Jamaica=430,Mexico=450,Greece=910,Switzerland=790,Japan=1150,Hawaii=820,Orlando=260)


def directory():
    return [dict(destination=d,area=a,title=t,style=s.lower(),tags=tags.split(),notes=n,
                 source='https://'+url,checked='2026-12-23T00:00:00Z',public=True,
                 directory=True,nightly=price,air=AIR[d]) for d,a,t,s,tags,n,url,price in ROWS]


def breakdown(item,b):
    """Example only for US Northeast departures. Never use as a quoted rate."""
    if not item.get('nightly') or b.get('extras') or b.get('origin','').lower().strip() not in (
            'ewr','newark','jfk','new york','nyc','lga','philadelphia','phl','boston','bos'):
        return {}
    n=(date.fromisoformat(b['end'])-date.fromisoformat(b['start'])).days
    p=int(b['party'])
    if p>6 or n>21 or p<1 or n<1:
        return {}
    stay=n*math.ceil(p/2)*item['nightly']
    return {'Airfare':p*item['air'],'Lodging':stay,'Meals':0 if 'inclusive' in item['tags'] else 65*p*n,
            'Transfers':65*p,'Activities':35*p*n,'Tax and fee reserve':round(stay*.15)}


def plans(trip):
    return [dict(title=o['title'],parts=breakdown(o,trip['brief']),source=o['source'])
            for o in directory() if o['title'] in trip['choices']]

