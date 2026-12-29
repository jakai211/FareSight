import offline
import os
import tempfile
import unittest
from datetime import date, timedelta

from fastapi.testclient import TestClient

folder=tempfile.TemporaryDirectory()
os.environ.update(DATA_DIR=folder.name,MODE='demo',ORIGIN='http://testserver')
for key in ('DATABASE_URL','MODEL_URL','WATCH_FEED','RESEARCH_CONTACT','SERPAPI_KEY','RESEARCH_URL'):
    os.environ.pop(key,None)

import app
import jobs
from engine import candidates, intake, retrieve

BRIEF=dict(destination='Bahamas',origin='Newark',party='4',ages='8,11',
           start=str(date.today()+timedelta(days=180)),end=str(date.today()+timedelta(days=187)),
           preferences='water park',style='Resort')


class Workflow(unittest.TestCase):
    def setUp(self):
        import store
        from unittest.mock import patch
        from pathlib import Path
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        patcher=patch.object(store,'ROOT',Path(work.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        app.limits.clear()
        self.c=TestClient(app.app,headers={'Origin':'http://testserver','X-FareSight':'1'})
        self.initial=self.get()

    def get(self):
        return self.c.get('/api/state').json()

    def post(self,path,expected=200,**kw):
        r=self.c.post('/api/'+path,json=kw)
        self.assertEqual(r.status_code,expected,r.text[:400])
        return r.json()

    def send(self,op,expected=200,**kw):
        return self.post('do',expected,op=op,**kw)

    def lead(self,expected=200,**kw):
        return self.send('inquiry',expected,brief=BRIEF,choices=['The Royal at Atlantis','Grand Hyatt Baha Mar'],name='Example',
                         email='guest@example.test',consent=True,phone='555',**kw)

    def role(self,role):
        return self.post('login',role=role)

    def test_area_to_agent(self):
        from unittest.mock import patch
        with patch('engine.model',side_effect=AssertionError),patch('market.estimates',side_effect=AssertionError):
            self.assertEqual(self.post('ask',text='I wanna go to Egypt')['fields']['destination'],'Egypt')
            self.assertTrue(self.post('ask',text='Write me a poem')['refused'])
            early=self.post('discover',brief=dict(destination='Egypt'),early=True)
            self.assertGreaterEqual(len(early['items']),4)
            self.assertNotIn('token',early)
            b=dict(BRIEF,destination='Egypt',interests='pyramids',preferences='',advisorRooms='yes')
            response=self.post('discover',brief=b)
        self.assertNotIn('private',response)
        self.assertNotIn('evidence',str(response))
        self.assertNotIn('price',str(response))
        titles=[x['title'] for x in response['items']][::-1]
        self.assertTrue(titles)
        fields=dict(name='Test',email='guest@example.test',consent=True,areaToken=response['token'])
        self.send('inquiry',409,brief=dict(b,avoid='Cairo'),choices=titles,**fields)
        self.send('inquiry',422,brief=b,choices=['Made up'],**fields)
        self.send('inquiry',brief=b,choices=titles,**fields)
        jobs.process()
        t=self.role('agent')['trips'][0]
        self.assertEqual(t['research'],'Ready')
        self.assertEqual(t['searchDefaults']['arrival'],t['areas'][0]['airport'])
        self.assertEqual(t['areas'][0]['title'],titles[0])
        self.assertIn('Confirm room split',str(t['report']))
        self.assertNotIn('areas',self.role('client')['trips'][0])

    def test_end_to_end(self):
        parsed=self.post('ask',text='I want to go to the Bahamas with my family of four')
        self.assertEqual(parsed['fields'],dict(destination='Bahamas',party='4'))
        options=self.post('options',brief=BRIEF)
        self.assertTrue(options)
        self.assertTrue(all('total' not in x and 'nightly' not in x for x in options))
        self.assertEqual(self.lead()['trips'],[])
        for _ in range(5):
            jobs.process()
        t=self.role('agent')['trips'][0]
        self.assertEqual(t['research'],'Ready')
        self.assertEqual(len(t['plans']),2)
        self.assertGreater(t['plans'][0]['parts']['Lodging'],0)
        key=t['id']
        self.send('offer',id=key,supplier='Secret Co',price=2000,fees=200)
        t=self.send('quote',id=key,total=2300,details='Package',expires=BRIEF['start'])['trips'][0]
        q=t['quotes'][0]['id']
        traveler=self.role('client')
        self.assertNotIn('Secret Co',str(traveler))
        self.assertNotIn('total',traveler['trips'][0]['quotes'][0])
        self.assertNotIn('plans',traveler['trips'][0])
        self.assertNotIn('report',traveler['trips'][0])
        self.send('offer',403,id=key)
        self.send('message',id=key,text='Thanks!')
        self.send('decision',409,id=key,value='Accepted',quote='old')
        self.send('decision',id=key,value='Accepted',quote=q)
        self.send('decision',409,id=key,value='Declined',quote=q)
        link='/api/file/'+key+'/'+q
        from pypdf import PdfReader
        from io import BytesIO
        pdf=self.c.get(link).content
        self.assertTrue(pdf.startswith(b'%PDF'))
        summary=PdfReader(BytesIO(pdf)).pages[0].extract_text()
        self.assertNotIn('2,300',summary)
        self.assertNotIn('2300',summary)
        self.assertIn('phone or email',summary)
        self.role('agent')
        self.send('booking',422,id=key,status='Booked')
        self.send('booking',id=key,status='Booked',confirmation='ABC',cancel=BRIEF['start'],notes='private',itinerary='Boat trip')
        self.send('observe',id=key,basis='A',total=2200)
        self.send('observe',id=key,basis='A',total=1900)
        jobs.schedule()
        self.assertTrue(any('drop' in a['event'] for a in self.get()['alerts']))
        self.assertNotIn('private',str(self.role('client')['trips']))
        self.role('logout')
        self.assertEqual(self.c.get(link).status_code,403)
        self.c.cookies.clear()
        self.get()
        self.assertFalse(self.role('client')['trips'])
        self.assertEqual(self.c.get(link).status_code,403)

    def test_scheduling(self):
        slot=self.initial['slots'][0]
        self.lead(slot=slot)
        self.lead(409,slot=slot)
        self.assertNotIn(slot,self.get()['slots'])

    def test_private_sources(self):
        self.role('agent')
        self.send('entry',title='Hidden offer',destination='Bahamas',verified=True,source='https://example.org')
        self.assertNotIn('Hidden offer',str(self.role('client')))
        self.assertNotIn('Hidden offer',str(self.post('options',brief=BRIEF)))
        self.send('supplier',403,title='Unauthorized')
        self.post('options',422,brief=dict(BRIEF,party='-5'))
        self.post('options',422,brief=dict(BRIEF,end=BRIEF['start']))
        self.assertEqual(self.c.post('/api/do',headers={'Origin':'https://other.invalid'},json={}).status_code,403)

    def test_documents(self):
        r=self.c.post('/api/upload',files={'file':('test.pdf',b'%PDF-test')})
        self.lead(attachment=r.json()['key'])
        self.assertEqual(self.role('client')['trips'][0]['documents'],[])
        t=self.role('agent')['trips'][0]
        doc=t['documents'][0]
        url='/api/file/'+t['id']+'/'+doc['id']
        self.assertEqual(self.c.get(url).content,b'%PDF-test')
        self.role('client')
        self.assertEqual(self.c.get(url).status_code,403)
        self.assertEqual(self.c.post('/api/upload',files={'file':('bad.jpg',b'bad')}).status_code,422)

    def test_exact_rates(self):
        entry=dict(BRIEF,public=True,expires=BRIEF['start'],notes='test',total=4500)
        self.assertEqual(candidates([entry],BRIEF)[0]['total'],4500)
        self.assertNotIn('total',candidates([entry],dict(BRIEF,origin='JFK'))[0])
        self.assertNotIn('total',candidates([entry],dict(BRIEF,extras='transfer'))[0])
        self.assertFalse(candidates([entry],dict(BRIEF,destination='France')))


    def test_import_and_manual_finances(self):
        self.role('agent')
        r=self.c.post('/api/extract',files={'file':('notice.eml',b'Subject: Sample\n\nConfirmation: ABC123\nTotal $2,500\nDue 2027-02-01')})
        self.assertEqual(r.json()['fields'],dict(confirmation='ABC123',paid='2500',deadline='2027-02-01'))
        self.send('record',kind='Commission',total=200,title='Example')
        self.assertEqual(self.get()['ledger'][0]['total'],200)
        self.assertNotIn('ledger',self.role('client'))
        self.assertEqual(self.c.post('/api/extract',files={'file':('note.txt',b'Hi')}).status_code,403)

    def test_disjoint_demo_workspaces(self):
        self.lead()
        self.role('agent')
        key=self.get()['trips'][0]['id']
        self.c.cookies.clear()
        self.get()
        self.role('agent')
        self.send('message',403,id=key,text='Blocked')

    def test_review_and_moderation(self):
        self.lead()
        key=self.role('agent')['trips'][0]['id']
        self.send('booking',id=key,status='Completed')
        self.role('client')
        self.send('review',id=key,review='Good trip')
        self.assertFalse(self.get()['testimonials'])
        self.role('agent')
        self.send('publish',id=key)
        self.assertEqual(self.role('logout')['testimonials'],['Good trip'])

    def test_forecast_gate(self):
        from prices import outlook
        today=date.today()
        rows=[dict(time=str(today-timedelta(days=69-i)),total=2000+100*(i%2)) for i in range(70)]
        self.assertIn('reason',outlook(rows[:-1]))
        self.assertIn('reason',outlook([dict(o,total=1000) for o in rows]))
        for i,row in enumerate(rows):
            row['total']=1000+(150 if i%4==0 else 0)
        result=outlook(rows)
        self.assertEqual(result['trials'],49)
        self.assertLessEqual(result['low'],result['high'])

    def test_changed_terms(self):
        self.lead()
        key=self.role('agent')['trips'][0]['id']
        self.send('observe',id=key,basis='A',terms='refundable',total=2300)
        self.send('observe',409,id=key,basis='A',terms='nonrefundable',total=2200)
        self.send('offer',422,id=key,price=500,credit=700)

    def test_advisor_tools(self):
        self.lead()
        key=self.role('agent')['trips'][0]['id']
        self.send('template',title='Family',text='Private template',kind='Proposal')
        self.send('promotion',title='Private promotion',until=BRIEF['start'],eligibility='Family')
        self.send('task',id=key,date=BRIEF['start'],title='Review')
        self.send('toggleTask',id=key,index=0)
        self.send('draft',id=key,text='Private draft')
        self.assertTrue(self.get()['trips'][0]['tasks'][0]['done'])
        self.assertNotIn('Private',str(self.role('client')))
        self.send('toggleTask',403,id=key,index=0)
        self.post('assistant',403,prompt='Travel')
        self.send('draft',403,id=key,text='fail')

    def test_payment_and_watch(self):
        from unittest.mock import patch
        self.lead()
        key=self.role('agent')['trips'][0]['id']
        with patch.dict(os.environ,PAYMENT_HOSTS='example.test'):
            self.send('booking',422,id=key,status='Researching',payment='https://other.test/pay')
            self.send('booking',id=key,status='Booked',confirmation='A',cancel=BRIEF['start'],
                      payment='https://example.test/pay',threshold=200,watch='X')
        for price in [3000,2999]:
            self.send('observe',id=key,basis='X',total=price)
        jobs.schedule()
        self.assertFalse(any('drop' in a['event'] for a in self.get()['alerts']))
        self.send('observe',id=key,basis='X',total=2500)
        jobs.schedule()
        self.assertTrue(any('drop' in a['event'] for a in self.get()['alerts']))
        self.assertNotIn('payment',self.role('client')['trips'][0]['booking'])

    def test_backup_recovery(self):
        from unittest.mock import patch
        import store,operations
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp,patch.object(store,'ROOT',Path(tmp)),patch.object(operations,'BACKUPS',Path(tmp)/'archive'):
            with store.database() as run:
                store.write(run,'workspace:agency',{'test':'ok'})
                store.write(run,'session:secret',{'until':123})
            operations.backup(force=True)
            path=next((Path(tmp)/'archive').glob('*.gz'))
            with self.assertRaises(ValueError):
                operations.restore(path)
            with store.database() as run:
                run('DELETE FROM records')
            operations.restore(path)
            with store.database() as run:
                self.assertEqual(store.read(run,'workspace:agency'),{'test':'ok'})
                self.assertIsNone(store.read(run,'session:secret'))

    def test_ai_failover_and_cap(self):
        from unittest.mock import patch
        import engine, operations
        with patch.dict(os.environ,MODEL_URL='https://primary.invalid',BACKUP_MODEL_URL='https://backup.invalid'),patch.object(operations,'LIMIT',2),patch.object(engine,'provider',side_effect=[ValueError(), 'Backup answer']) as provider:
            self.assertEqual(engine.model('test',[]),'Backup answer')
            self.assertEqual(engine.model('test',[]),'')
            self.assertEqual(provider.call_count,2)

    def test_redaction_and_categories(self):
        self.role('agent')
        self.send('entry',destination='Bahamas',title='A hotel',style='Resort',source='https://supplier.test',verified=True,public=True)
        public=self.role('client')
        self.assertNotIn('supplier.test',str(public))
        self.assertNotIn('source',self.post('options',brief=BRIEF)[0])
        self.role('agent')
        self.send('settings',hideResort=True)
        self.role('client')
        self.assertFalse(self.post('options',brief=BRIEF))

    def test_password_registration(self):
        from unittest.mock import patch
        import services,store,json
        with patch.object(services,'DEMO',False),patch.dict(os.environ,SMTP_HOST='example.test'):
            with store.database() as run:
                email='person@example.test'
                services.request_verification(run,email,'agent@example.test')
                raw=run("SELECT payload FROM records WHERE id LIKE 'mail:%'").fetchone()[0]
                data={'code':json.loads(raw)['code'],'password':'fictional-only-89383'}
                services.password_account(run,email,data,'agent@example.test')
                with self.assertRaises(app.HTTPException):
                    services.password_account(run,email,data,'agent@example.test')
                data.pop('code')
                services.password_account(run,email,data,'agent@example.test')
                with self.assertRaises(app.HTTPException):
                    services.password_account(run,email,data,email)


    def test_planner_failover(self):
        from unittest.mock import patch, Mock
        import operations, engine, json
        def response(content):
            r=Mock()
            r.json.return_value={'choices':[{'message':{'content':content}}]}
            return r
        with patch.dict(os.environ,GROQ_API_KEY='test-a',GEMINI_API_KEY='test-b',MODEL_URL='https://untrusted.invalid'), \
             patch.object(operations,'take_call',return_value=True), \
             patch.object(engine.httpx,'post',side_effect=[response('{}'),response('{"reply":"Which dates?","party":4}')]) as post:
            result=intake('Make that four',[],{'destination':'Bahamas','email':'hidden@example.test'})
            self.assertEqual(result['provider'],'Gemini')
            self.assertEqual(result['fields']['party'],'4')
            for call,host,key in zip(post.call_args_list,['api.groq.com','generativelanguage.googleapis.com'],['test-a','test-b']):
                self.assertTrue(call.args[0].startswith('https://'+host+'/'))
                self.assertEqual(call.kwargs['headers']['Authorization'],'Bearer '+key)
                payload=json.dumps(call.kwargs['json'])
                self.assertIn('Bahamas',payload)
                self.assertNotIn('hidden@example.test',payload)

    def test_disabled_ai_uses_local_rules(self):
        from unittest.mock import patch
        import operations, engine
        with patch.dict(os.environ,GROQ_API_KEY='test-a'),patch.object(operations,'take_call',return_value=False),patch.object(engine.httpx,'post') as post:
            result=intake('Bahamas for four',[])
            self.assertEqual(result['provider'],'')
            self.assertEqual(result['fields']['party'],'4')
            post.assert_not_called()

    def test_directory_and_honeymoon(self):
        brief=dict(BRIEF,party='2',ages='Adults only',style='Flexible',preferences='Quiet honeymoon',purpose='Romance')
        options=self.post('options',brief=brief)
        self.assertIn('romance',options[0]['tags'])
        self.assertNotEqual(options[0]['style'],'cruise')
        self.assertGreaterEqual(len(options),4)
        self.assertTrue(all('source' not in x and 'total' not in x for x in options))
        self.assertTrue(all('couples' not in x['tags'] for x in self.post('options',brief=BRIEF)))
        self.post('options',422,brief=dict(BRIEF,budget='0'))
        self.assertTrue(self.post('options',brief=dict(brief,destination='Greece',style='Hotel')))
        self.assertFalse(self.post('options',brief=dict(brief,destination='Mars')))

    def test_amounts_stay_with_advisor(self):
        self.lead()
        key=self.role('agent')['trips'][0]['id']
        self.send('message',422,id=key,text='The fare is $2,500')
        self.send('quote',422,id=key,total=2499,expires=BRIEF['start'],details='USD 2499')
        self.send('quote',id=key,total=2499,expires=BRIEF['start'],details='Beach hotel')
        self.send('member',422,id=key,label='Alex',cost=900,settled=901)
        self.send('member',id=key,label='Alex',cost=900,settled=800)
        self.send('booking',id=key,status='Booked',confirmation='TEST',balance=340,paid=2000)
        self.assertEqual(self.get()['trips'][0]['people'][0]['settled'],800)
        self.assertEqual(self.get()['trips'][0]['quotes'][0]['total'],2499)
        t=self.role('client')['trips'][0]
        self.assertNotIn('people',t)
        self.assertNotIn('balance',t['booking'])
        self.assertNotIn('paid',t['booking'])
        self.assertNotIn('total',t['quotes'][0])
        self.send('member',403,id=key,label='Guest')
        self.role('agent')
        self.assertFalse(self.send('removeMember',id=key,index=0)['trips'][0]['people'])

    def test_demo_chat_burst(self):
        from unittest.mock import patch
        with patch('app.intake',return_value=dict(fields={},reply='Which dates?')):
            for i in range(30):
                self.post('ask',text='Bahamas')
            r=self.c.post('/api/ask',json={'text':'Again'})
            self.assertEqual(r.status_code,429)
            self.assertTrue(0<int(r.headers['Retry-After'])<=61)
            self.assertTrue(self.post('options',brief=BRIEF))

    def test_budget_routes(self):
        from unittest.mock import patch
        with patch.dict(os.environ,SERPAPI_KEY=''):
            self.assertEqual(self.post('routes',brief=BRIEF)['mode'],'off')
            low=self.post('routes',brief=dict(BRIEF,budget='1500'))
            self.assertFalse(low['items'])
            b=dict(BRIEF,budget='6000')
            routes=self.post('routes',brief=b)
            self.assertEqual(routes['airports'],['EWR','JFK','LGA'])
            self.assertEqual(routes['items'][0]['origin'],'JFK')
            self.assertTrue(all('parts' not in item and item['destination']!='Bahamas' for item in routes['items']))
            self.assertNotIn('requested',routes)
            self.send('inquiry',name='Test',consent=True,email='guest@example.test',choices=['The Royal at Atlantis'],brief=b,snapshot=routes['snapshot'])
            private=self.role('agent')['trips'][0]['flights']
            self.assertTrue(any(row['title']=='Margaritaville Beach Resort Nassau' for row in private['requested']))
            self.assertTrue(all(sum(row['parts'].values())<=6000 for row in private['items']))
            self.assertNotIn('flights',self.role('client')['trips'][0])

    def test_indicative_air_search(self):
        from unittest.mock import patch,Mock
        import flights
        b=dict(BRIEF,budget='8000')
        response=Mock()
        row=dict(start_date=b['start'],end_date=b['end'],destination_airport={'code':'MCO'},flight_price=90,number_of_stops=0)
        response.json.return_value={'destinations':[row,dict(row,flight_price=10,start_date='2020-02-02')]}
        with patch.dict(os.environ,SERPAPI_KEY='test',FLIGHT_MONTHLY_CALLS='2'),patch.object(flights.httpx,'get',return_value=response) as get:
            self.post('routes',brief=BRIEF)
            get.assert_not_called()
            result=self.post('routes',brief=b)
            self.assertEqual(result['mode'],'indicative')
            self.assertTrue(result['partial'])
            self.assertNotIn('test',str(result))
            self.assertTrue(result['items'])
            self.assertTrue(all(o['arrival']=='MCO' for o in result['items']))
            self.post('routes',brief=b)
            self.assertEqual(get.call_count,2)
            params=get.call_args.kwargs['params']
            self.assertEqual(params['adults'],1)
            self.assertFalse(set(params)&{'email','preferences','budget','ages'})
            self.assertEqual(flights.explore('EWR',b),[['MCO',90,0]])

    def test_independent_proposals(self):
        self.lead()
        t=self.role('agent')['trips'][0]
        key=t['id']
        a,b=t['choices']
        def propose(choice):
            return self.send('quote',id=key,option=choice,total=3781,details='Pool access',expires=BRIEF['start'])['trips'][0]['quotes'][-1]['id']
        original=propose(a)
        alternate=propose(b)
        revision=propose(a)
        public=self.role('client')['trips'][0]['quotes']
        self.assertEqual([q['decision'] for q in public],['Replaced','Pending','Pending'])
        self.assertTrue(all('total' not in q for q in public))
        self.send('decision',409,id=key,quote=original,value='Accepted')
        result=self.send('decision',id=key,quote=alternate,value='Accepted')['trips'][0]
        self.assertEqual(result['status'],'Accepted')
        self.assertEqual(result['quotes'][-1]['decision'],'Not selected')
        self.send('decision',409,id=key,quote=revision,value='Accepted')

    def test_package_to_watch(self):
        self.lead()
        key=self.role('agent')['trips'][0]['id']
        d=dict(id=key,supplier='Private vendor',origin='EWR',departure=BRIEF['start'],returnDate=BRIEF['end'],
               air=999.99,stay=1900,tax=100,ground=80,insurance=120,credit=100,evidence='secret-reference')
        self.send('package',422,**d)
        d['verified']=True
        self.send('package',422,**dict(d,tax='2.001'))
        self.send('package',422,**dict(d,credit=8000))
        self.send('package',**d)
        t=self.send('trackOffer',id=key,index=0)['trips'][0]
        self.assertEqual(t['observations'][0]['total'],3099.99)
        self.assertEqual(t['booking']['watch'],t['observations'][0]['basis'])
        self.send('trackOffer',409,id=key,index=0)
        planned=self.send('package',**d,food=250,estimates='food')['trips'][0]['offers'][1]
        self.assertEqual(planned['estimates'],'food')
        self.send('trackOffer',422,id=key,index=1)
        client=self.role('client')['trips'][0]
        for key in ['offers','observations','secret-reference','Private vendor','3099.99']:
            self.assertNotIn(key,str(client))

    def test_private_market_and_monitor(self):
        import market
        from unittest.mock import patch,Mock
        self.lead()
        t=self.role('agent')['trips'][0]
        self.assertEqual(t['searchDefaults']['arrival'],'NAS')
        d=dict(id=t['id'],origin='EWR,JFK',arrival='NAS',scope='Flights + hotels',area='Nassau')
        self.post('market',409,**d)
        flight=dict(price=1200,flights=[dict(departure_airport=dict(id='EWR',time=BRIEF['start']+' 11:00'),
                        arrival_airport=dict(id='NAS',time=BRIEF['start']+' 14:00'),flight_number='FS 100')])
        stay=dict(name='Private stay',gps_coordinates=dict(latitude=25.08,longitude=-77.34),total_rate=dict(extracted_after_taxes_fees=2750,extracted_lowest=2500))
        def fake(url,**kwargs):
            params=kwargs['params']
            self.assertFalse({'email','name','budget','preferences'}&set(params))
            result=Mock()
            if params['engine']=='google_flights':
                self.assertEqual(params['children'],2)
                self.assertEqual(params['adults'],2)
                result.json.return_value=dict(best_flights=[flight,None],price_insights={'price_history':[[1700000000,975],[1700010000,980]]})
            else:
                self.assertEqual(params['children_ages'],'8,11')
                result.json.return_value=dict(properties=[stay,dict(name='No stay rate',rate_per_night={'extracted_lowest':100})])
            return result
        with patch.dict(os.environ,SERPAPI_KEY='hidden-test-key',FLIGHT_MONTHLY_CALLS='8'),patch.object(market.httpx,'get',side_effect=fake) as get:
            self.post('market',422,**dict(d,ages='infant'))
            self.post('market',422,**dict(d,ages='1,6'))
            self.post('market',422,**dict(d,origin='example.test'))
            get.assert_not_called()
            result=self.post('market',**d)
            self.assertNotIn('hidden-test-key',str(result))
            s=result['searches'][0]
            self.assertEqual(s['air']['insights']['low'],975)
            self.assertEqual([r['total'] for r in s['stay']['rows']],[2750])
            self.assertTrue(self.post('market',**d)['searches'][0]['stay']['cached'])
            self.assertEqual(get.call_count,2)
            args=dict(id=t['id'],stamp=market.stamp(s),air=0,stay=0,hours=24,drop=50)
            self.send('rateWatch',422,**args)
            rec=self.send('rateWatch',agree=True,**args)['trips'][0]
            self.assertEqual(rec['rateWatch']['last'],3950)
            watch=rec['rateWatch']['id']
            paused=self.send('rateWatch',id=t['id'],watch=watch,paused=True)['trips'][0]
            self.assertFalse(market.eligible(paused,paused['rateWatch']['criteria']))
            self.send('rateWatch',409,id=t['id'],watch='old',paused=False)
            resumed=self.send('rateWatch',id=t['id'],watch=watch,paused=False)['trips'][0]
            self.assertTrue(market.eligible(resumed,resumed['rateWatch']['criteria']))
            self.assertEqual(resumed['rateWatch']['original'],3950)
            self.assertNotIn('Private stay',str(self.role('client')))
            self.post('market',403,**d)
            self.send('rateWatch',403,id=t['id'],stop=True)
            self.role('agent')
            import time
            future=time.time()+90000
            flight['price']=1100
            with patch.object(market.time,'time',return_value=future):
                market.check_one(jobs.alert)
            self.assertEqual(self.get()['trips'][0]['rateWatch']['last'],3850)
            self.assertEqual(sum('indicative price drop' in a['event'] for a in self.get()['alerts']),1)
            stay['name']='Wrong property'
            with patch.object(market.time,'time',return_value=future+90000):
                market.check_one(jobs.alert)
            active=self.get()['trips'][0]
            self.assertEqual(len(active['observations']),2)
            self.assertIn('No comparable',active['rateWatch']['status'])
            self.send('booking',id=t['id'],status='Booked',confirmation='TEST',cancel=str(date.today()))
            with patch.object(market.time,'time',return_value=future+180000):
                market.check_one(jobs.alert)
            self.assertEqual(get.call_count,6)
            self.send('rateWatch',id=t['id'],stop=True)
            self.assertNotIn('rateWatch',self.get()['trips'][0])

    def test_market_limits_and_isolation(self):
        import market
        from unittest.mock import patch
        import httpx
        self.lead()
        t=self.role('agent')['trips'][0]
        with patch.dict(os.environ,SERPAPI_KEY='hidden-test-key',FLIGHT_MONTHLY_CALLS='1'),patch.object(market.httpx,'get',side_effect=httpx.TimeoutException('hidden-test-key')) as get:
            r=self.post('market',id=t['id'],origin='EWR',arrival='NAS',area='Nassau',scope='Flights + hotels')
            self.assertNotIn('hidden-test-key',str(r))
            self.assertIn('error',r['searches'][0]['air'])
            self.assertIn('limit',r['searches'][0]['stay']['error'])
            routes=self.post('routes',brief=dict(BRIEF,budget='7000'))
            self.assertTrue(routes['partial'])
            self.assertFalse(routes['items'])
            self.assertEqual(get.call_count,1)

    def test_weather_is_area_only(self):
        import conditions
        from unittest.mock import patch,Mock
        brief=dict(BRIEF,start=str(date.today()),end=str(date.today()+timedelta(days=3)))
        resp=Mock(status_code=200,headers={})
        one=dict(time=brief['start']+'T12:00:00Z',data=dict(instant=dict(details=dict(air_temperature=20))))
        resp.json.return_value=dict(properties=dict(meta=dict(updated_at='example'),timeseries=[one]))
        with patch.dict(os.environ,RESEARCH_CONTACT='test@example.test'),patch.object(conditions.httpx,'get',return_value=resp) as get:
            for _ in range(2):
                self.assertIn('68–68',conditions.forecast(brief,[dict(area='Nassau',directory=True)]))
            self.assertEqual(get.call_count,1)
            self.assertEqual(set(get.call_args.kwargs['params']),{'lat','lon'})
            self.assertIn('Too early',conditions.forecast(BRIEF,[dict(area='Nassau',directory=True)]))

    def test_search_setup(self):
        from infra import update_demo
        from unittest.mock import patch,Mock
        from io import BytesIO
        env=dict(DEMO_SERPAPI_KEY='',DEMO_RESEARCH_CONTACT='',DEMO_FLIGHT_CALLS='0')
        def response(plan):
            request=Mock()
            request.open.return_value=BytesIO(b'{"plan_name":"'+plan+b' Plan","total_searches_left":210}')
            return request
        with patch.object(update_demo.sys.stdin,'isatty',return_value=True),patch('getpass.getpass',return_value='x'*30),patch('builtins.input',side_effect=['','ops@example.test']):
            with patch('urllib.request.build_opener',return_value=response(b'Starter')):
                with self.assertRaises(SystemExit):
                    update_demo.configure(env)
            self.assertFalse(env['DEMO_SERPAPI_KEY'])
            with patch('urllib.request.build_opener',return_value=response(b'Free')):
                update_demo.configure(env)
        self.assertEqual(env['DEMO_FLIGHT_CALLS'],'120')
        self.assertEqual(env['DEMO_RESEARCH_CONTACT'],'ops@example.test')

    def test_auto_plan_and_alternatives(self):
        import market
        from unittest.mock import patch
        self.send('inquiry',name='Family',consent=True,email='guest@example.test',choices=['Grand Hyatt Baha Mar'],
                  brief=dict(BRIEF,budget='7000',flexibility='Flexible dates'))
        def fake(params,*args,**kwargs):
            if params['engine']=='google_hotels':
                return dict(checked='example',rows=[dict(title='Other',total=600,taxes=True),dict(title='Grand Hyatt Baha Mar',total=1200,taxes=True)])
            dep=params['outbound_date']
            flight=dict(title='Flight',origin='EWR',arrival='NAS',depart=dep+' 10:00',land=dep+' 14:00',total=1000,stops=0,minutes=200)
            return dict(checked=dep,rows=[dict(flight,stops=1,minutes=1000,total=960),flight])
        with patch.dict(os.environ,SERPAPI_KEY='fake',FLIGHT_MONTHLY_CALLS='24'),patch.object(market,'fetch',side_effect=fake) as fetch:
            jobs.process()
            self.assertEqual(fetch.call_count,6)
            t=self.role('agent')['trips'][0]
            p=t['report']['plan']
            self.assertEqual(len(p['comparisons']),3)
            choice=p['comparisons'][0]['pick']
            self.assertEqual(choice['subtotal'],2200)
            self.assertTrue(choice['matched'])
            self.assertEqual(choice['air'],1)
            self.assertEqual(choice['premium'],40)
            self.assertEqual(choice['total'],5260)
            self.assertTrue(any(x.get('attraction') for x in t['report']['sources']))
            self.send('openRates',409,id=t['id'],index=1,checked='old')
            moved=self.send('openRates',id=t['id'],index=1,checked=t['searches'][1]['air']['checked'])
            self.assertEqual(moved['trips'][0]['searches'][0]['offset'],-1)
            client=self.role('client')
            self.assertNotIn('searches',client['trips'][0])
            self.assertNotIn('report',client['trips'][0])
            self.send('openRates',403,id=t['id'],index=0,checked='')

    def test_auto_plan_limits(self):
        from research_plan import offsets,run_plan
        from unittest.mock import patch
        import store
        self.assertEqual(offsets(BRIEF),[0])
        self.assertEqual(offsets(dict(BRIEF,flexibility='not flexible dates')),[0])
        w=store.fresh()
        t=dict(brief=BRIEF,choices=['Grand Hyatt Baha Mar'])
        with patch('research_plan.connected',return_value=True),patch('market.search') as search:
            run_plan(t,w,lambda:False)
            w['settings']['autoRates']=False
            run_plan(t,w,lambda:True)
            search.assert_not_called()

    def test_document_deadlines(self):
        from engine import parse_document
        fields=parse_document('Booking code: ZABC11\nRefund deadline: March 4, 2027\nCancel by 02/27/2027\nBalance remaining: $2,300.99')['fields']
        self.assertEqual(fields,dict(confirmation='ZABC11',cancel='2027-02-27',refund='2027-03-04',balance='2300.99'))
        self.assertNotIn('paid',parse_document('Subtotal $1,000')['fields'])

    def test_preflight_and_snapshot(self):
        import gzip,json
        from pathlib import Path
        from infra.check_release import issues,audit
        self.assertIn('Agency mode must be private',issues(dict(MODE='demo')))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'test.gz'
            obj={'workspace:agency':dict(trips=[],knowledge=[])}
            path.write_bytes(gzip.compress(json.dumps(obj).encode()))
            audit(path)
            obj['session:test']={}
            path.write_bytes(gzip.compress(json.dumps(obj).encode()))
            with self.assertRaises(ValueError):
                audit(path)

    def test_history_changes(self):
        from prices import reports
        t=dict(observations=[dict(total=v,basis='same',time=str(date.today())) for v in [200,135,145]])
        report=reports(t)[0]
        self.assertEqual(report['recentLow'],135)
        self.assertEqual(report['change'],10)
        self.assertIn('reason',report['forecast'])

    def test_sandbox_rollback(self):
        from infra import update_demo
        from unittest.mock import patch
        import json,subprocess
        from pathlib import Path
        root=Path(update_demo.__file__).resolve().parents[1]
        labels={'com.docker.compose.project':'faresight-sandbox','com.docker.compose.service':'demo','com.docker.compose.project.working_dir':str(root)}
        old={'Image':'test-image','Config':{'Labels':labels,'Env':['SERPAPI_KEY=original','GROQ_API_KEY=demo']}}
        calls=[]
        def fake(args,**kw):
            if 'up' in args:
                self.assertEqual(kw['env']['DEMO_GROQ_API_KEY'],'demo')
                calls.append(kw['env']['DEMO_SERPAPI_KEY'])
                if len(calls)==1:
                    raise subprocess.CalledProcessError(1,args)
        with patch.object(update_demo,'output',side_effect=['sandbox-id',json.dumps([old])]),patch.object(update_demo,'configure',side_effect=lambda e:e.update(DEMO_SERPAPI_KEY='changed')),patch.object(update_demo.sys,'argv',['demo','--search']),patch.object(update_demo.subprocess,'run',side_effect=fake):
            with self.assertRaisesRegex(SystemExit,'Previous image restored'):
                update_demo.main()
        self.assertEqual(calls,['changed','original'])

    def test_aruba_boundary(self):
        import geography,market
        c=geography.resolve('Palm Beach, Aruba')
        self.assertEqual(c['codes'],['AUA'])
        def hotel(lat,lon):
            return dict(name='Hotel',total_rate=dict(extracted_after_taxes_fees=700),gps_coordinates=dict(latitude=lat,longitude=lon))
        good=hotel(12.57,-70.04)
        for item in [hotel(26.7,-80),hotel(26.31,-80.1),dict(good,gps_coordinates={}),dict(good,currency='EUR'),None,dict(good,total_rate={})]:
            self.assertFalse(market.hotel_rows(dict(properties=[item]),c))
        self.assertEqual(len(market.hotel_rows(dict(properties=[good,good]),c)),1)
        self.post('options',422,brief=dict(BRIEF,destination='Palm Beach'))
        self.assertTrue(self.post('options',brief=dict(BRIEF,destination='Palm Beach, Aruba')))
        self.assertFalse(self.post('options',brief=dict(BRIEF,destination='Palm Beach, Florida')))

    def test_wrong_airport(self):
        from unittest.mock import patch
        import market
        with patch.object(market,'connected',return_value=True),patch.object(market,'fetch') as f:
            for code in ['NAS','XXX','AUA,NAS']:
                with self.assertRaises(app.HTTPException):
                    market.search(BRIEF,dict(scope='Flights + hotels',origin='EWR',area='Palm Beach',arrival=code),[])
            f.assert_not_called()

    def test_public_totals(self):
        import market
        from unittest.mock import patch
        b=dict(BRIEF,budget='4000',required='Family friendly',margin='500',rooms='1')
        h=dict(title='Grand Hyatt Baha Mar',taxes=True,total=3100)
        a=dict(total=1200,land=b['start']+' 13:00',stops=0)
        s=dict(start=b['start'],air=dict(rows=[a]),stay=dict(checked='2027-01-01',rows=[h]))
        with patch.object(market,'connected',return_value=True),patch.object(market,'search',return_value=s):
            def option(**kw):
                return next((o for o in self.post('options',brief=dict(b,**kw)) if o['title']==h['title']),{})
            r=option()
            self.assertEqual(r['estimate'],dict(amount=4300,above=True,checked='2027-01-01'))
            self.assertNotIn('3100',str(r))
            self.assertFalse(option(strict='Strict'))
            self.assertFalse(option(margin='200'))
            h['total']=100
            self.assertFalse(option(strict='Strict')['estimate']['above'])
            h['taxes']=False
            self.assertNotIn('estimate',option())
            h['taxes']=True
            a['land']=b['end']
            self.assertNotIn('estimate',option())

    def test_occupancy(self):
        for change in [dict(rooms='3'),dict(ages='18'),dict(ages='2, ,4'),dict(required='Adults only'),dict(party='10')]:
            self.post('options',422,brief={**BRIEF,'rooms':'1',**change})
        for change in [dict(ages='0,1'),dict(rooms='2'),dict(party='12',group='yes'),dict(dateMode='Undecided',start='',end='')]:
            self.assertTrue(self.post('options',brief={**BRIEF,'rooms':'1',**change}))

    def test_required_tags(self):
        b=dict(BRIEF,party='2',ages='Adults only',destination='Caribbean',budget='4000',purpose='Romance',required='Adults only, All inclusive')
        results=self.post('options',brief=b)
        self.assertTrue(results)
        self.assertTrue(all('inclusive' in o['tags'] and ('adult' in o['tags'] or 'couples' in o['tags']) for o in results))
        self.assertNotIn('Cove',str(results))
        self.assertFalse(self.post('options',brief=dict(b,destination='Aruba')))
        self.assertTrue(all('beachfront' in o['notes'].lower() for o in self.post('options',brief=dict(BRIEF,required='Beachfront'))))

    def test_mail_transport(self):
        from unittest.mock import patch
        with patch.dict(os.environ,SMTP_HOST='mail.example.test',SMTP_FROM='mail@example.test',SMTP_USER='test',SMTP_PASSWORD='test'),patch.object(jobs.smtplib,'SMTP_SSL') as smtp:
            jobs.deliver(dict(to='customer@example.test',event='Updated itinerary'))
            msg=smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
            self.assertEqual(msg['To'],'customer@example.test')
            self.assertIn('Updated itinerary',msg.get_content())
            self.assertNotIn('SMTP_PASSWORD',str(msg))

    def test_google_callback(self):
        from unittest.mock import patch
        from urllib.parse import urlparse,parse_qs
        with patch.object(app,'DEMO',False),patch.dict(os.environ,GOOGLE_CLIENT_ID='fake',GOOGLE_SECRET='fake'),patch.object(app.httpx,'post') as token,patch('google.oauth2.id_token.verify_oauth2_token',return_value=dict(email='a@example.test',email_verified=True)):
            start=self.c.get('/api/google',follow_redirects=False)
            params=parse_qs(urlparse(start.headers['location']).query)
            self.assertEqual(params['redirect_uri'],['http://testserver/api/callback'])
            target='/api/callback?code=fake&state='+params['state'][0]
            self.assertEqual(TestClient(app.app).get(target).status_code,403)
            token.assert_not_called()
            old=self.c.cookies.get('sid')
            token.return_value.json.return_value={'id_token':'fake'}
            self.assertEqual(self.c.get(target,follow_redirects=False).status_code,307)
            self.assertNotEqual(old,self.c.cookies.get('sid'))
            self.assertEqual(self.get()['email'],'a@example.test')
            self.assertFalse(self.get()['agent'])
            self.assertEqual(self.c.get(target).status_code,403)

    def test_geo_quota_and_resolution(self):
        from unittest.mock import patch
        import geography
        row=dict(city='Palm Beach',state='Noord',country='Aruba',country_code='aw',place_id='example',lat=12.57,lon=-70.04)
        with patch.dict(os.environ,GEOAPIFY_KEY='fixture',GEO_DAILY_CALLS='1'),patch.object(geography.httpx,'get') as request:
            request.return_value.json.return_value=dict(results=[None,{},row,dict(row,country='United States',country_code='us',state='Florida',lat=26.7,lon=-80)])
            a,f=self.post('places',query='Palm')
            self.assertEqual(a['codes'],['AUA'])
            self.assertEqual(f['codes'],[])
            self.assertTrue(self.post('options',brief=dict(BRIEF,destination=a['label'])))
            self.assertFalse(self.post('options',brief=dict(BRIEF,destination=f['label'])))
            self.assertFalse(self.post('places',query='Nassau'))
            request.assert_called_once()

    def test_date_windows(self):
        from unittest.mock import patch
        import market,research_plan
        criteria=dict(origin='EWR',arrival='NAS',area='Nassau',scope='Flights + hotels',offset=1)
        with patch.object(market,'connected',return_value=True),patch.object(market,'fetch',return_value={}):
            for mode,fixed in [('Flexible return','start'),('Flexible departure','end')]:
                r=market.search(dict(BRIEF,dateMode=mode),criteria,[])
                self.assertEqual(r[fixed],BRIEF[fixed])
                self.assertEqual((date.fromisoformat(r['end'])-date.fromisoformat(r['start'])).days,8 if fixed=='start' else 6)
        self.assertEqual(research_plan.offsets(dict(dateMode='Choose a month',start='2031-02-01')),[0,7,14,21])

    def test_bad_responses(self):
        import market
        from unittest.mock import patch
        with patch.dict(os.environ,SERPAPI_KEY='fixture',FLIGHT_MONTHLY_CALLS='10'),patch.object(market.httpx,'get') as request:
            for body in [None,[],dict(error='fixture'),dict(currency='EUR'),dict(properties=2)]:
                request.return_value.json.return_value=body
                self.assertIn('error',market.fetch(dict(engine='google_hotels'),fresh=True))
            request.return_value.json.return_value={}
            self.assertEqual(market.fetch(dict(engine='google_hotels'),fresh=True)['rows'],[])

    def test_duplicate_price_guard(self):
        import jobs,store
        self.lead()
        with store.database() as run:
            key,raw=run("SELECT id,payload FROM records WHERE id LIKE 'workspace:%'").fetchone()
            w=store.read(run,key)
            for i in range(2):
                jobs.alert(run,w,w['trips'][0],'Price drop')
            self.assertEqual(sum(a['event']=='Price drop' for a in w['alerts']),1)

    def test_multiroom_infant_rates(self):
        import market
        from unittest.mock import patch
        criteria=dict(origin='EWR',arrival='NAS',area='Nassau',scope='Flights + hotels')
        b=dict(BRIEF,rooms='2',ages='0,8',seating='On lap')
        def fixture(p,*args,**kwargs):
            if p['engine']=='google_flights':
                self.assertEqual((p['adults'],p['children'],p['infants_on_lap']),(2,1,1))
                return dict(rows=[],checked='today')
            self.assertEqual(p['adults'],1)
            self.assertIn(p['children_ages'],['1','8'])
            row=dict(title='Stay',token='same',taxes=True,total=800 if p['children_ages']=='1' else 1000)
            return dict(rows=[row,dict(row,token='other'+p['children_ages'])],checked='today')
        with patch.object(market,'connected',return_value=True),patch.object(market,'fetch',side_effect=fixture) as f:
            r=market.search(b,criteria,[])
            self.assertEqual(f.call_count,3)
            self.assertEqual([x['total'] for x in r['stay']['rows']],[1800])
            self.assertEqual(r['groups'][0]['ages'],[0])
            f.reset_mock()
            r=market.search(dict(b,ages='8,8'),dict(criteria,scope='Hotels'),[])
            self.assertEqual(f.call_count,1)
            self.assertEqual(r['stay']['rows'][0]['total'],2000)
            with self.assertRaises(app.HTTPException):
                market.search(dict(b,ages='0,1,7',rooms='1'),criteria,[])

    def test_infant_seat(self):
        import market
        from unittest.mock import patch
        with patch.object(market,'connected',return_value=True),patch.object(market,'fetch',return_value={}) as f:
            market.search(dict(BRIEF,ages='1,12',seating='Own seat'),dict(scope='Flights',origin='EWR',arrival='NAS'),[])
            params=f.call_args.args[0]
            self.assertEqual(params['infants_in_seat'],1)
            self.assertEqual(params['adults'],3)
            self.assertNotIn('infants_on_lap',params)

    def test_room_fail_closed(self):
        import occupancy
        a=dict(title='Hotel',total=600,taxes=True,token='a')
        for other in [dict(a,token='b'),dict(a,taxes=False),dict(a,token=None)]:
            self.assertFalse(occupancy.combine([dict(rows=[r],checked='now') for r in (a,other)])['rows'])
        self.assertIn('error',occupancy.combine([dict(rows=[a]),dict(error='quota')]))

    def test_airport_aliases(self):
        import flights,geography
        self.assertEqual(flights.airports('Lisbon'),['LIS'])
        self.assertEqual(flights.airports('XXX'),[])
        self.assertIn('PBI',geography.resolve('Palm Beach, Florida')['codes'])
        self.assertNotIn('PBI',geography.resolve('Palm Beach, Aruba')['codes'])
        self.assertEqual(geography.resolve('Cancun')['country'],'MX')
        self.assertEqual(app.brief_data(dict(brief=dict(BRIEF,destination='CUN')))['destination'],'Cancún')

    def test_local_setup(self):
        from infra import setup_local
        from unittest.mock import patch
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'.env'
            with patch.object(setup_local,'getpass',side_effect=['agent@example.test','test.apps.googleusercontent.com','example','geo','smtp.example.test','agent@example.test','user','pass']),patch('builtins.input',side_effect=['y','smtp','']),patch('builtins.print'):
                setup_local.configure(path)
            self.assertEqual(path.stat().st_mode&0o777,0o600)
            self.assertIn("ORIGIN='http://localhost:8111'",path.read_text())
            self.assertIn("GEO_DAILY_CALLS='50'",path.read_text())
            self.assertIn("SMTP_PORT='465'",path.read_text())
            with self.assertRaises(SystemExit):setup_local.configure(path)

    def test_role_and_origin(self):
        self.assertEqual(self.c.post('/api/login',headers={'Origin':'https://elsewhere.example'},json=dict(role='agent')).status_code,403)
        self.assertFalse(self.get()['agent'])
        self.post('verify',403,otp='000000')
        self.post('market',403,id='invalid')
        self.post('options',422,brief=dict(BRIEF,required='Adults only, Family friendly'))

    def test_resend_inbox_and_idempotency(self):
        from unittest.mock import patch
        with patch.dict(os.environ,RESEND_API_KEY='test-key',RESEND_TEST_TO='owner@example.test',SMTP_FROM='onboarding@resend.dev'),patch.object(jobs.httpx,'post') as send:
            with self.assertRaises(ValueError):jobs.deliver(dict(to='other@example.test',event='Trip'))
            send.assert_not_called()
            send.return_value.json.return_value={'id':'receipt'}
            jobs.deliver(dict(to='owner@example.test',event='Trip',delivery='mail:1'))
            req=send.call_args.kwargs
            self.assertEqual(req['headers']['Idempotency-Key'],'mail:1')
            self.assertEqual(req['json']['to'],['owner@example.test'])
            self.assertNotIn('test-key',str(req['json']))

    def test_mock_agent_login(self):
        import pyotp
        from unittest.mock import patch
        secret=pyotp.random_base32()
        with patch.object(app,'DEMO',False),patch.object(app,'AGENT','agent@example.test'),patch.dict(os.environ,GOOGLE_CLIENT_ID='test',TOTP_SECRET=secret),patch('google.oauth2.id_token.verify_oauth2_token') as verify:
            verify.return_value=dict(email_verified=False,email='agent@example.test')
            self.post('login',403,credential='test')
            verify.return_value['email_verified']=True
            self.post('login',403,credential='test')
            otp=pyotp.TOTP(secret).now()
            self.assertTrue(self.post('login',credential='test',otp=otp)['agent'])
            self.assertFalse(self.post('login',role='logout')['agent'])
            self.post('login',403,credential='test',otp=otp)

    def test_verify_deadline(self):
        import store,time
        from unittest.mock import patch
        with patch.object(app,'DEMO',False):
            key='challenge:'+self.c.cookies.get('sid')
            with store.database() as run:
                store.write(run,key,dict(until=time.time()+135,token='private-fixture'))
            state=self.get()
            self.assertTrue(130000<state['verifyMs']<=135000)
            self.assertNotIn('private-fixture',str(state))
            self.assertLessEqual(self.get()['verifyMs'],state['verifyMs'])
            with store.database() as run:
                store.write(run,key,dict(until=time.time()-1,token='private-fixture'))
            self.assertEqual(self.get()['verifyMs'],0)
            self.assertIn('expired',self.post('verify',403,otp='111111')['detail'])
    def test_access(self):
        import store
        from unittest.mock import patch
        self.lead()
        self.lead()
        email='member@example.test'
        with patch.object(app,'DEMO',False),patch.object(app,'AGENT','owner@example.test'):
            key='session:'+self.c.cookies['sid']
            def role(rev=None):
                with store.database() as run:
                    s=store.read(run,key)
                    s.update(agent=True,email=email if rev else app.AGENT,advisorRevision=rev)
                    store.write(run,key,s)
                    return store.read(run,app.space(s))
            self.send('team',403,address=email,action='invite')
            a,b=role()['trips']
            self.send('team',422,address=app.AGENT,action='invite')
            self.send('team',address=email,action='invite')
            self.send('team',address=email,action='assign',trip=a['id'])
            rev=role()['team'][email]['revision']
            role(rev)
            state=self.get()
            self.assertEqual([a['id']],[t['id'] for t in state['trips']])
            self.assertNotIn('team',state)
            self.assertNotIn(b['id'],str(state))
            self.send('message',403,id=b['id'],text='private')
            self.send('team',403,address=email,action='restore')
            self.send('settings',403)
            self.send('message',id=a['id'],text='Welcome')
            role()
            for action in ['suspend','restore','reset','remove']:
                result=self.send('team',action=action,address=email)
                self.assertEqual(result['teamLog'][0]['action'],action)
                role(rev)
                self.send('message',401,id=a['id'],text='no')
                role()
            self.assertFalse(self.get()['team'])
            self.assertFalse(self.get()['trips'][0].get('assigned'))

    def test_enrollment(self):
        from unittest.mock import patch
        from urllib.parse import urlparse,parse_qs
        import pyotp,store
        email='member@example.test'
        with patch.object(app,'DEMO',False),patch.object(app,'AGENT','owner@example.test'),patch.dict(os.environ,GOOGLE_CLIENT_ID='fake',GOOGLE_SECRET='fake'),patch.object(app.httpx,'post') as token,patch('google.oauth2.id_token.verify_oauth2_token',return_value=dict(email=email,email_verified=True)):
            with store.database() as run:
                key=app.space(store.read(run,'session:'+self.c.cookies['sid']))
                w=store.read(run,key)
                app.manage(w,dict(action='invite',address=email))
                store.write(run,key,w)
            token.return_value.json.return_value={'id_token':'test-id'}
            url=self.c.get('/api/google',follow_redirects=False).headers['location']
            nonce=parse_qs(urlparse(url).query)['state'][0]
            self.assertEqual(self.c.get('/api/callback?code=ok&state='+nonce,follow_redirects=False).headers['location'],'/#verify')
            secret=self.get()['setup']
            self.assertNotIn(secret,str(TestClient(app.app).get('/api/state').json()))
            self.post('verify',403,otp='bad')
            state=self.post('verify',otp=pyotp.TOTP(secret).now())
            self.assertTrue(state['agent'])
            self.assertFalse(state.get('owner'))
            self.assertNotIn(secret,str(state))
            self.assertNotIn('setup',self.get())
            self.post('verify',403,otp='123456')

    def test_regional_index(self):
        import atlas,sqlite3,geography
        from unittest.mock import patch
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp,patch.object(atlas,'PATH',Path(tmp)/'atlas.sqlite'):
            db=sqlite3.connect(atlas.PATH)
            airport=dict(iata_code='XYZ',scheduled_service='yes',latitude_deg='11',longitude_deg='22',municipality='Sample',name='Test airport',iso_country='US')
            def row(i,name,kind,lat='11'):
                return [str(i),name,'','',lat,'22','P',kind,'US','','NJ','','','','2000','','','','2026-01-01']
            atlas.build(db,[airport],[('US',[[],row(1,'Sámple','PPL'),row(2,'Local Hotel','HTL'),row(3,'Far','HTL','12')])])
            db.close()
            self.assertEqual(atlas.stats()['hotel'],2)
            self.assertEqual(geography.resolve('Sample')['codes'],['XYZ'])
            label=self.post('places',query='samp')[0]['label']
            with patch.object(app,'DEMO',False):
                results=self.post('options',brief=dict(BRIEF,destination=label,style='Hotel'))
                self.assertEqual([o['title'] for o in results],['Local Hotel'])
                self.assertNotIn('estimate',results[0])

    def test_unlisted_stay(self):
        import market
        from unittest.mock import patch
        b=dict(BRIEF,destination='Orlando',style='Hotel',budget='3000',party='2',ages='Adults only')
        h=dict(title='Fixture House',taxes=True,total=1200,token='secret')
        a=dict(total=800,land=b['start']+' 13:00',stops=0)
        s=dict(start=b['start'],air=dict(rows=[a]),stay=dict(checked='2027-01-01',rows=[h]))
        with patch.object(market,'connected',return_value=True),patch.object(market,'search',return_value=s):
            result=self.post('options',brief=b)
            self.assertEqual(result[0]['estimate']['amount'],2000)
            self.assertNotIn('secret',str(result))
            self.assertFalse(self.post('options',brief=dict(b,required='Adults only')))
            self.assertFalse(self.post('options',brief=dict(b,strict='Strict',budget='1800')))
            h['taxes']=False
            self.assertFalse(self.post('options',brief=b))

    def test_agency_stays(self):
        from unittest.mock import patch
        import services,flights
        self.assertEqual(flights.airports('Union, NJ 07088')[0],'EWR')
        with patch.object(services,'DEMO',False):
            aruba=dict(BRIEF,party='2',ages='Adults only',destination='Aruba',required='Adults only, Beachfront, All inclusive')
            self.assertIn('Riu Palace Antillas',str(self.post('options',brief=aruba)))
            self.assertIn('Aventura Hotel',str(self.post('options',brief=dict(BRIEF,destination='Orlando',style='Hotel'))))

    def test_airports_index(self):
        import geography,flights
        self.assertGreater(len(geography.AIRPORTS),3900)
        self.assertEqual(flights.airports('TLL'),['TLL'])
        self.assertEqual(flights.airports('Tallinn'),['TLL'])
        self.assertEqual(geography.resolve('UVF')['country'],'LC')
        self.assertTrue(any(o['codes']==['TLL'] for o in self.post('places',field='origin',query='Tallin')))
        self.assertFalse(geography.resolve('AtlantisDoesNotExist'))

    def test_image_allowlist(self):
        import market
        url='https://lh3.googleusercontent.com/p/abc=w200'
        bad=[None,{},42,dict(thumbnail=url+'?secret'),dict(thumbnail=url.replace('.com/','.com.example/')),dict(thumbnail='http://localhost/')]
        self.assertEqual(market.thumbnails(dict(images=bad)),[])
        self.assertEqual(market.thumbnails(dict(images=bad+[dict(thumbnail=url)]*2)),[url])

    def test_live_fare_without_model_costs(self):
        from unittest.mock import patch
        import flights,store
        with patch.object(flights,'connected',return_value=True),patch.object(flights,'explore',return_value=[['MCO',250,0]]):
            results=flights.choices(dict(BRIEF,budget='1500'),store.fresh()['knowledge'],[])
            self.assertTrue(results['items'])
            self.assertEqual(results['items'][0]['parts'],dict(Airfare=1000))
            self.assertNotIn('Airfare',str(flights.public(results)))

    def test_flight_led_new_destination(self):
        from unittest.mock import patch
        import flights
        with patch.object(flights,'connected',return_value=True),patch.object(flights,'explore',return_value=[['TLL',250,0]]):
            b=dict(BRIEF,budget='1200',style='Hotel')
            r=flights.choices(b,[],[])
            self.assertEqual(r['items'][0]['destination'],'Tallinn, EE')
            self.assertTrue(r['items'][0]['airportSearch'])
            self.assertFalse(flights.choices(dict(b,budget='999'),[],[])['items'])
            self.assertFalse(flights.choices(b,[],['Hotel'])['items'])

    def test_return_times_private_and_cached(self):
        from unittest.mock import patch
        import market
        self.lead()
        key=self.role('agent')['trips'][0]['id']
        def row(a,b,day):
            return dict(price=810,flights=[dict(departure_airport=dict(id=a,time=day+' 08:00'),
                    arrival_airport=dict(id=b,time=day+' 12:00'),flight_number='FS 102')])
        with patch.dict(os.environ,SERPAPI_KEY='fixture',FLIGHT_MONTHLY_CALLS='10'),patch.object(market.httpx,'get') as get:
            get.return_value.json.return_value=dict(best_flights=[dict(row('EWR','NAS',BRIEF['start']),departure_token='provider-token')])
            out=self.post('market',id=key,origin='EWR',arrival='NAS',scope='Flights')
            self.assertNotIn('provider-token',str(out))
            ref=out['searches'][0]['air']['rows'][0]['returnRef']
            self.post('returns',409,id=key,ref='invalid')
            get.return_value.json.return_value=dict(other_flights=[row('NAS','EWR',BRIEF['start']),row('NAS','EWR',BRIEF['end']),row('NAS','BOS',BRIEF['end'])])
            home=self.post('returns',id=key,ref=ref)
            self.assertEqual(get.call_args.kwargs['params']['departure_token'],'provider-token')
            self.assertEqual(len(home['rows']),1)
            self.assertEqual(home['rows'][0]['depart'][:10],BRIEF['end'])
            self.assertTrue(self.post('returns',id=key,ref=ref)['cached'])
            self.role('client')
            self.post('returns',403,id=key,ref=ref)
            self.assertEqual(get.call_count,2)

    def test_family_all_inclusive_freeport(self):
        import services,market,store
        from unittest.mock import patch
        with patch.object(services,'DEMO',False),patch.object(store,'DEMO',False):
            hotels=services.public_records(dict(settings={},knowledge=[]))
            result=candidates(hotels,dict(BRIEF,required='All inclusive, Family friendly'))
            self.assertEqual(result[0]['title'],'Viva Fortuna Beach by Wyndham')
            self.assertNotIn('water',result[0]['tags'])
            self.assertEqual(market.defaults(dict(brief=BRIEF,choices=[result[0]['title']]),hotels)['arrival'],'FPO')

    def test_property_photo_without_usable_flight(self):
        from unittest.mock import patch
        import market
        url='https://lh3.googleusercontent.com/test'
        hotel=dict(title='Test Hotel',style='hotel',directory=True,area='Nassau',destination='Bahamas')
        s=dict(air=dict(rows=[]),stay=dict(rows=[dict(title='Test Hotel',photos=[url],taxes=False)]))
        other=dict(hotel,title='Different Hotel')
        with patch.object(market,'connected',return_value=True),patch.object(market,'search',return_value=s):
            self.assertEqual(market.estimates(BRIEF,[hotel,other],[]),{})
            self.assertEqual(hotel['photos'],[url])
            self.assertNotIn('photos',other)

    def test_property_photos_default_and_opt_out(self):
        from unittest.mock import patch
        import market
        url='https://lh3.googleusercontent.com/p/stay'
        self.assertTrue(self.initial['settings']['propertyPhotos'])
        def attach(brief,offers,disabled):
            for o in offers:o['photos']=[url]
            return {}
        with patch.object(market,'estimates',side_effect=attach):
            self.assertEqual(self.post('options',brief=BRIEF)[0]['photos'],[url])
            self.role('agent')
            self.send('settings',propertyPhotos=False)
            self.assertFalse(self.get()['settings']['propertyPhotos'])
            self.assertNotIn(url,str(self.post('options',brief=BRIEF)))
            self.send('settings',propertyPhotos=True)
            self.assertEqual(self.post('options',brief=BRIEF)[0]['photos'],[url])

    def test_group_range_from_matching_combinations(self):
        from unittest.mock import patch
        import market
        b=dict(BRIEF,budget='4500',margin='500')
        h=dict(title='Grand Hyatt Baha Mar',taxes=True,total=3100,token='private')
        a=dict(total=1200,land=b['start']+' 13:00',stops=0)
        stay=[h,dict(h,total=3200),dict(h,total=100,taxes=False),dict(h,title='Other hotel',total=199)]
        air=[a,dict(a,total=1700),dict(a,total=100,land=b['end']),dict(a,total=9999),dict(a,total=1000,stops=1)]
        s=dict(start=b['start'],air=dict(rows=air),stay=dict(checked='today',rows=stay))
        with patch.object(market,'connected',return_value=True),patch.object(market,'search',return_value=s) as search:
            def result(**change):
                items=self.post('options',brief=dict(b,**change))
                return next(o for o in items if o['title']==h['title'])
            self.assertEqual(result()['estimate'],dict(amount=4100,high=4900,above=False,checked='today'))
            search.assert_called_once()
            self.assertEqual(result(strict='Strict')['estimate']['high'],4400)
            self.assertEqual(result(required='Nonstop')['estimate']['amount'],4300)
            self.assertTrue(result(budget='4000')['estimate']['above'])
            self.assertEqual(result(margin='0')['estimate']['high'],4400)
            stay[:]=[h,h]
            air[:]=[a,a]
            self.assertNotIn('high',result()['estimate'])
            stay.append(dict(h,token='different',total=3300))
            self.assertNotIn('estimate',result())

    def test_resort_requirements_and_older_directory(self):
        import services
        older=dict(title='Margaritaville Beach Resort Nassau',public=True,style='resort',directory=True,
                   notes='Fins Up! water park has a lazy river, slides and oceanfront pools.')
        w=dict(settings={},knowledge=[older])
        self.assertIn('Beachfront',services.public_records(w)[0]['notes'])
        older['notes']='Advisor correction'
        self.assertEqual(services.public_records(w)[0]['notes'],'Advisor correction')
        results=self.post('options',brief=dict(BRIEF,required='Water park, Beachfront'))
        self.assertIn('Margaritaville Beach Resort Nassau',[o['title'] for o in results])
        self.assertFalse(self.post('options',brief=dict(BRIEF,required='Water park, All inclusive')))
        self.assertTrue(all('water park' in o['notes'] for o in results))

    def test_live_water_park_and_adults_policy(self):
        import market,geography
        from unittest.mock import patch
        h=dict(name='Sample resort',gps_coordinates=dict(latitude=25.08,longitude=-77.34),
               total_rate=dict(extracted_after_taxes_fees=1800),amenities=['Water park','Kid-friendly','All-inclusive'])
        def search(*args):
            return dict(start=BRIEF['start'],air=dict(rows=[dict(land=BRIEF['start'],total=1400,stops=0)]),
                stay=dict(checked='today',rows=market.hotel_rows(dict(properties=[h]),geography.resolve('Nassau'))))
        with patch.object(market,'search',side_effect=search),patch.object(market,'connected',return_value=True):
            b=dict(BRIEF,required='Water park, All inclusive')
            self.assertEqual(self.post('options',brief=b)[0]['estimate']['amount'],3200)
            h['amenities']=['Water sports','All-inclusive']
            self.assertFalse(self.post('options',brief=b))
            h.update(name='Grand Hyatt Baha Mar',amenities=['Adults-only'])
            self.assertNotIn('Grand Hyatt Baha Mar',[o['title'] for o in self.post('options',brief=BRIEF)])
