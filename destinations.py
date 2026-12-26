"""Editorial starter directory. USD inputs are demo assumptions, never supplier rates."""
import math
from datetime import date

# destination, area, name, category, interests, summary, official reference, sample nightly allowance
ROWS = [
 ('Bahamas','Nassau','Margaritaville Beach Resort Nassau','Resort','family beach water','Beachfront resort with a lazy river, slides and oceanfront pools at Fins Up! water park.','www.margaritavilleresorts.com/margaritaville-beach-resort-nassau/activities/finsupwaterpark',275),
 ('Orlando','Lake Buena Vista','Disney’s Pop Century Resort','Resort','family parks','Themed pools near the Disney parks. Park admission is separate.','disneyworld.disney.go.com/en_CA/recreation/pop-century-resort/pools-pop-century-resort/',165),
 ('Orlando','Orlando','Holiday Inn Resort Orlando Suites – Waterpark','Resort','family water parks','Suites and water park activities. Check hours, access and resort fees.','www.ihg.com/holidayinnresorts/hotels/us/en/orlando/disfs/hoteldetail/amenities/waterpark',145),
 ('Miami','Miami Beach','Loews Miami Beach Hotel','Hotel','family beach romance','Beach access and a zero-entry pool in Miami Beach.','www.loewshotels.com/miami-beach/discover/resort-pool-beach',295),
 ('Myrtle Beach','Myrtle Beach','Homewood Suites Myrtle Beach Oceanfront','Hotel','family beach water','Oceanfront suites and water features on the South Carolina coast.','www.hilton.com/en/hotels/myrsbhw-homewood-suites-myrtle-beach-oceanfront/',130),
 ('Puerto Rico','San Juan','Caribe Hilton','Resort','family romance beach','Beachfront base on a San Juan peninsula near historic attractions.','www.hilton.com/en/hotels/sjnhihh-caribe-hilton/hotel-location/',240),
 ('Mexico','Cancún','Hilton Cancun Mar Caribe','Resort','family inclusive beach water','All-inclusive beachfront resort with pools and children’s play areas.','www.hilton.com/en/hotels/cunmchh-hilton-cancun-mar-caribe-all-inclusive-resort/things-to-do/',390),
 ('Bahamas','Nassau','Sandals Bahamas Nassau','Resort','romance couples inclusive beach luxury','Couples-only, all-inclusive beach stay with an offshore island. Formerly Sandals Royal Bahamian.','www.sandals.com/nassau/',820),
 ('Bahamas','Paradise Island','The Ocean Club, A Four Seasons Resort','Resort','romance privacy luxury beach','Versailles Gardens and oceanfront surroundings for a quieter escape.','www.fourseasons.com/oceanclub/',1480),
 ('Bahamas','Paradise Island','The Royal at Atlantis','Resort','family beach water','Aquaventure water park and marine exhibits. Check height limits for the slides.','www.atlantisbahamas.com/hotels/stay-at-the-royal',440),
 ('Bahamas','Nassau','Grand Hyatt Baha Mar','Resort','family beach water','Beachfront on Cable Beach with Baha Bay water park. Check resort fees and park hours.','bahamar.com/faq/',410),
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
 ('Orlando','Walt Disney World',"Disney’s Polynesian Village Resort",'Resort','family parks','Resort monorail access. Theme park admission needs a separate quote.','disneyworld.disney.go.com/en-gb/faq/transportation/monorail-route/',680),
 ('Dominican Republic','Punta Cana','Hyatt Ziva Cap Cana','Resort','family inclusive water beach','Family all-inclusive with a water park in Cap Cana. Check age and height rules.','www.hyatt.com/ziva/en-US/pujif-hyatt-ziva-cap-cana',510),
 ('Dominican Republic','Punta Cana','Hyatt Zilara Cap Cana','Resort','romance adult inclusive beach spa','Adults-only beachfront retreat in Cap Cana. Check guest age requirements.','www.hyatt.com/zilara/en-US/pujia-hyatt-zilara-cap-cana',570),
 ('Aruba','Palm Beach','Hilton Aruba Caribbean Resort','Resort','family beach spa','Palm Beach base with pools and resort activities.','www.hilton.com/en/hotels/auahhhh-hilton-aruba-caribbean-resort-and-casino/things-to-do/',390),
 ('Aruba','Palm Beach','Aruba Marriott Resort & Stellaris Casino','Resort','romance beach nightlife','Palm Beach resort with an adults-only pool area.','www.marriott.com/en-us/hotels/auaar-Aruba-Marriott-resort-and-stellaris-casino/overview/',450),
 ('Turks and Caicos','Providenciales','Beaches Turks & Caicos','Resort','family beach water inclusive','Family resort with a water park on Providenciales. Check room category and water park operating dates.','www.beaches.com/resorts/turks-caicos/activities/waterpark/',870),
 ('Jamaica','Negril','Beaches Negril','Resort','family beach water inclusive','All-inclusive stay with a water park in Negril. Allow time for the transfer from Montego Bay.','www.beaches.com/resorts/negril/activities/waterpark/',690),
 ('Italy','Rome','Rome Cavalieri, A Waldorf Astoria Hotel','Hotel','romance city luxury spa','Hilltop hotel with a spa. Check travel times to the historic center.','www.hilton.com/en/hotels/romhiwa-rome-cavalieri/',475),
 ('Costa Rica','Guanacaste','The Westin Reserva Conchal','Resort','family inclusive beach spa','All-inclusive resort with golf and a spa near Playa Conchal. Confirm which activities are included.','www.marriott.com/en-us/hotels/lirwi-the-westin-reserva-conchal-an-all-inclusive-golf-resort-and-spa/overview/',545),
 ('United Kingdom','London','Hilton London Bankside','Hotel','city family','South Bank base near Tate Modern with access to riverside walks.','www.hilton.com/en/hotels/lonsbhi-hilton-london-bankside/',325),
 ('France','Paris','Hilton Paris Opera','Hotel','city romance','Near Saint-Lazare station and the department stores of Boulevard Haussmann.','www.hilton.com/en/hotels/parophi-hilton-paris-opera/hotel-location/',370),
 ('Las Vegas','Las Vegas Strip','Las Vegas Hilton at Resorts World','Hotel','city nightlife','Hotel on the Strip with access to the Resorts World complex. Verify resort fees.','www.hilton.com/en/hotels/rslvhvh-resorts-world-las-vegas/',195),
 ('Spain','Barcelona','Hilton Diagonal Mar Barcelona','Hotel','city beach family','Base near the Barcelona waterfront. Check seasonal pool access.','www.hilton.com/en/hotels/bcndmhi-hilton-diagonal-mar-barcelona/',250),
 ('Bermuda','Royal Naval Dockyard','Norwegian Cruise Line · Bermuda','Cruise','family beach','Look for itineraries that include Royal Naval Dockyard. Check sailing dates, departure port and time ashore.','www.ncl.com/cruise-destinations/bermuda-cruises/ports',0),
 ('Hawaii','Maui','The Westin Ka’anapali Ocean Resort Villas','Resort','family beach','Oceanfront villas on Maui. Confirm kitchen facilities and bedroom configuration.','www.marriott.com/en-us/hotels/oggws-the-westin-kaanapali-ocean-resort-villas/overview/',550),
]
NEW=[
 ('New York','Midtown Manhattan','New York Hilton Midtown','city family','A Midtown base for walks to Central Park. Check room size for families.','nycnhhh-new-york-hilton-midtown',335,240),
 ('Chicago','Chicago Loop','Palmer House, a Hilton Hotel','city romance','Historic lobby in the Loop. Consider this for downtown sightseeing.','chiphhh-palmer-house',220,245),
 ('San Diego','San Diego Bayfront','Hilton San Diego Bayfront','city family','Bayfront location for waterfront walks. Check pool hours for the trip dates.','sancchh-hilton-san-diego-bayfront',290,390),
 ('San Francisco','Union Square','Parc 55 San Francisco','city','Downtown stay near Union Square. Ask about parking if renting a car.','sfosfhh-parc-55-san-francisco',250,410),
 ('Boston','Logan Airport','Hilton Boston Logan Airport','city','An airport stay for an early flight. Confirm how to reach your terminal.','boslhhh-hilton-boston-logan-airport',245,175),
 ('New Orleans','New Orleans','Hilton New Orleans Riverside','city nightlife','Riverside base for exploring the city. Request a quiet room for early nights.','msynhhh-hilton-new-orleans-riverside',230,290),
 ('Los Angeles','LAX','Hilton Los Angeles Airport','city','Near LAX. Compare the airport transfer with travel times to sightseeing stops.','laxahhh-hilton-los-angeles-airport',200,385),
 ('Washington','Washington DC','Embassy Suites Washington DC Convention Center','city family','Suite layout near the convention center. Confirm breakfast and room capacity.','wascces-embassy-suites-washington-dc-convention-center',235,190)]
ROWS.extend((d,a,t,'Hotel',tags,n,'www.hilton.com/en/hotels/'+slug+'/',rate) for d,a,t,tags,n,slug,rate,air in NEW)
AIR={"Miami":235,"Myrtle Beach":175,"Puerto Rico":295}
AIR.update({'Turks and Caicos':475,'Dominican Republic':395,'Costa Rica':465,'United Kingdom':690,
            'Las Vegas':290,'Bermuda':385,'Aruba':505,'France':735,'Spain':710,'Italy':765})
AIR.update(Bahamas=380,Jamaica=430,Mexico=450,Greece=910,Switzerland=790,Japan=1150,Hawaii=820,Orlando=260)


AIR.update({r[0]:r[-1] for r in NEW})


def directory():
    return [dict(destination=d,area=a,title=t,style=s.lower(),tags=tags.split(),notes=n,
                 source='https://'+url,checked='2026-12-24T00:00:00Z' if d in {r[0] for r in NEW} else '2026-12-23T00:00:00Z',public=True,
                 directory=True,nightly=price,air=AIR[d]) for d,a,t,s,tags,n,url,price in ROWS]


def breakdown(item,b,air=None):
    """Example only for US Northeast departures. Never use as a quoted rate."""
    if not b.get('start') or not item.get('nightly') or b.get('extras') or (air is None and b.get('origin','').lower().strip() not in (
            'ewr','newark','jfk','new york','nyc','lga','philadelphia','phl','boston','bos')):
        return {}
    n=(date.fromisoformat(b['end'])-date.fromisoformat(b['start'])).days
    p=int(b['party'])
    if p>6 or n>21 or p<1 or n<1:
        return {}
    children=sum(x.isdigit() for x in b.get('ages','').replace('and',',').replace(' ','').split(','))
    stay=n*max(math.ceil(p/4),math.ceil((p-children)/2))*item['nightly']
    return {'Airfare':p*(item['air'] if air is None else air),'Lodging':stay,'Meals':0 if 'inclusive' in item['tags'] else 65*p*n,
            'Transfers':65*p,'Activities':35*p*n,'Tax and fee reserve':round(stay*.15)}


def plans(trip):
    return [dict(title=o['title'],parts=breakdown(o,trip['brief']),source=o['source'])
            for o in directory() if o['title'] in trip['choices']]
