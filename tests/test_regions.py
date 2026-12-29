"""Area discovery regressions. No external API keys or network."""
import offline
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import date,timedelta
from pathlib import Path
from unittest.mock import patch,Mock

os.environ.setdefault("MODE","demo")
import atlas
import discovery
import evidence
from destinations import directory

class Discovery(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path=Path(work.name)
        self.enterContext(patch.object(atlas,'PATH',self.path/'atlas.sqlite'))
        self.enterContext(patch.dict(os.environ,MLB_SCHEDULE='no'))
        self.enterContext(patch.object(evidence,'_cache',{}))
        self.b=dict(destination='Egypt',origin='Newark',party='2',ages='Adults only',
                    start='2030-02-05',end='2030-02-12',rooms='1',seating='',style='Flexible')

    def result(self,**kw):
        return discovery.discover(dict(self.b,**kw),directory())

    def put(self,key,data):
        (self.path/(key+'.json')).write_text(json.dumps(data))

    def test_egypt_variants(self):
        for query in ('Egypt','egpyt','EGYPT'):
            r=self.result(destination=query)
            self.assertTrue({'Cairo','Giza','Luxor'}.issubset({i['area'] for i in r['items']}))
            self.assertTrue(all(i['destination']=='Egypt' for i in r['items']))
        self.assertEqual(discovery.mentioned('I wanna go to Egypt'),'Egypt')
        self.assertEqual(discovery.mentioned('from Newark to Egypt in April'),'Egypt')

    def test_themes_change_ranking(self):
        self.assertIn(self.result(interests='reef scuba snorkeling beach')['items'][0]['area'],['Hurghada','Sharm El Sheikh'])
        self.assertIn(self.result(interests='pyramids')['items'][0]['area'],['Giza','Cairo'])
        self.assertTrue(all('pyramids' in x['tags'] for x in self.result(interests='pyramids')['items']))

    def test_group_never_needs_a_specific_property(self):
        r=self.result(destination='Bahamas',party='6',rooms='2',interests='beach')
        self.assertGreaterEqual(len(r['items']),3)
        self.assertTrue(all(o['style']=='Area' and not {'estimate','source','total','evidence'}&o.keys() for o in r['items']))

    def test_region_state_ambiguity_and_unknown(self):
        self.assertTrue(self.result(destination='Caribbean')['items'])
        self.assertTrue(self.result(destination='Florida')['items'])
        for q in ('Georgia','no such place 909'):
            r=self.result(destination=q)
            self.assertTrue(r['message'])
            self.assertFalse(r['items'])
        self.assertIn('Georgia, USA',self.result(destination='Georgia')['message'])

    def test_exclusions_domestic_and_distance(self):
        r=self.result(destination='Anywhere',domestic='yes',avoid='Orlando',shortFlight='yes')
        self.assertTrue(r['items'])
        self.assertTrue(all(x['destination']=='United States' and x['area']!='Orlando' for x in r['items']))
        self.assertEqual(self.result(shortFlight='yes')['reason'],'distance')

    def test_conflicts_and_guarantees(self):
        self.assertEqual(self.result(required='Adults only',ages='6')['reason'],'conflict')
        self.assertEqual(self.result(required='All inclusive, Water park')['reason'],'stay')
        self.assertEqual(self.result(required='Nonstop')['reason'],'nonstop')
        self.assertEqual(self.result(accessible='yes')['reason'],'review')
        self.assertEqual(self.result(event='Yankees',style='Cruise')['reason'],'conflict')

    def test_strict_party_budget_and_stale_facts(self):
        args=dict(strict='Strict',budget='4000',margin='500')
        trip=dict(self.b,area='Cairo',allIn=True,partyConfirmed=True,currency='USD',total=4000)
        profile=dict(checked=str(date.today()),source='https://example.test/',trips=[trip])
        for changes in (dict(total=4001),dict(total=None),dict(area='Giza'),dict(rooms='2'),dict(ages='5'),dict(currency='CAD'),dict(allIn=False),dict(partyConfirmed=False)):
            self.put('qualification',{'CAI':dict(profile,trips=[dict(trip,**changes)])})
            self.assertEqual(self.result(**args)['reason'],'budget',changes)
        self.put('qualification',{'CAI':profile})
        self.assertEqual([r['area'] for r in self.result(**args)['items']],['Cairo'])
        self.put('qualification',{'CAI':dict(profile,checked='2020-01-01')})
        self.assertEqual(self.result(**args)['reason'],'budget')
        self.assertIn('check',self.result(budget='4000')['items'][0]['checks'][0])

    def test_seasonal_weather_filter(self):
        month=lambda value:dict.fromkeys(evidence.MONTHS,value)
        raw={'properties':{'parameter':dict(T2M_MAX=month(30),PRECTOTCORR=month(1),RH2M=month(55))}}
        months=evidence.climate_rows(raw)
        self.put('climate',{'HRG':dict(months=months)})
        args=dict(interests='warm',dry='yes',lowHumidity='yes',minTemp='85')
        self.assertEqual([o['area'] for o in self.result(**args)['items']],['Hurghada'])
        months[1]['highF']=70
        self.put('climate',{'HRG':dict(months=months)})
        self.assertEqual(self.result(**args)['reason'],'climate')
        raw['properties']['parameter']['RH2M']['JAN']=-999
        with self.assertRaises(ValueError):evidence.climate_rows(raw)

    def test_mlb_actual_venue_away_and_cache(self):
        os.environ['MLB_SCHEDULE']='yes'
        game=dict(status=dict(detailedState='Scheduled'),venue=dict(name='Yankee Stadium',location=dict(city='Bronx')),
                  teams={side:dict(team=dict(name=team)) for side,team in [('home','New York Yankees'),('away','Boston Red Sox')]})
        resp=Mock()
        resp.json.return_value=dict(dates=[dict(date=self.b['start'],games=[game])])
        with patch('evidence.httpx.get',return_value=resp) as get:
            for team in ('Yankees','Red Sox'):
                r=self.result(destination='Anywhere',event=team,sport='baseball')
                self.assertEqual([x['area'] for x in r['items']],['New York City'])
                self.assertIn('Yankee Stadium',r['items'][0]['notes'])
                self.assertNotIn('https:',str(r['items']))
            self.assertEqual(self.result(event='Yankees')['reason'],'schedule')
            get.assert_called_once()
            self.assertNotIn('Yankees',str(get.call_args))
            self.assertNotIn('Newark',str(get.call_args))

    def test_events_unverified_or_offline(self):
        self.assertEqual(self.result(event='?')['reason'],'schedule')
        self.assertEqual(self.result(event='Yankees')['reason'],'schedule')
        os.environ['MLB_SCHEDULE']='yes'
        with patch('evidence.httpx.get',side_effect=evidence.httpx.TimeoutException('offline')):
            self.assertIn('unavailable',self.result(event='Yankees')['message'])
        self.put('events',[dict(title='Concert',area='Cairo',venue='Stage',checked=str(date.today()),source='https://example.test',date=self.b['start'])])
        self.assertEqual(self.result(event='Concert')['items'][0]['gateway'],'CAI')

    def test_auto_tags_never_prove_amenities(self):
        def row(i,name,kind,cc='EG'):
            return [str(i),name,'','Alternative Name','30.04','31.24','S',kind,cc,'','01','','','','55000','','','','2026-10-01']
        airports=[dict(iata_code='CAI',scheduled_service='yes',municipality='Cairo',name='Cairo',iso_country='EG',latitude_deg=30,longitude_deg=31)]
        with sqlite3.connect(atlas.PATH) as db:
            atlas.build(db,airports,[('EG',[row(1,'Sample Water Park','HTL'),row(2,'Historic Village','PPL'),row(3,'Vegan Cafe','REST')])],[row(4,'Sample Town','PPL','IT')])
        self.assertEqual(atlas.query("SELECT tag FROM features WHERE confidence='name only' ORDER BY tag"),[('vegan',),('waterpark',)])
        self.assertTrue(discovery.atlas_match('alternative name'))
        self.assertTrue(discovery.atlas_match('sample town'))
        self.assertEqual(self.result(required='Water park')['reason'],'stay')
