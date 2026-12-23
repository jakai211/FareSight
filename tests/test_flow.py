import os
import tempfile
import unittest
from datetime import date, timedelta

from fastapi.testclient import TestClient

folder=tempfile.TemporaryDirectory()
os.environ.update(DATA_DIR=folder.name,MODE='demo',ORIGIN='http://testserver')
for key in ('DATABASE_URL','MODEL_URL','WATCH_FEED','RESEARCH_CONTACT'):
    os.environ.pop(key,None)

import app
import jobs
from engine import candidates, intake, retrieve

BRIEF=dict(destination='Bahamas',origin='Newark',party='4',ages='8,11',
           start=str(date.today()+timedelta(days=180)),end=str(date.today()+timedelta(days=187)),
           preferences='water park',style='Resort')


class Workflow(unittest.TestCase):
    def setUp(self):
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
        return self.send('inquiry',expected,brief=BRIEF,choices=['Coral Cove Club','Palm House'],name='Example',
                         email='guest@example.test',consent=True,phone='555',**kw)

    def role(self,role):
        return self.post('login',role=role)

    def test_end_to_end(self):
        parsed=self.post('ask',text='I want to go to the Bahamas with my family of four')
        self.assertEqual(parsed['fields'],dict(destination='Bahamas',party='4'))
        options=self.post('options',brief=BRIEF)
        self.assertEqual(options[0]['total'],3600)
        self.assertEqual(self.lead()['trips'],[])
        for _ in range(5):
            jobs.process()
        t=self.role('agent')['trips'][0]
        self.assertEqual(t['research'],'Ready')
        key=t['id']
        self.send('offer',id=key,supplier='Secret Co',price=2000,fees=200)
        t=self.send('quote',id=key,total=2300,details='Package',expires=BRIEF['start'])['trips'][0]
        q=t['quotes'][0]['id']
        traveler=self.role('client')
        self.assertNotIn('Secret Co',str(traveler))
        self.assertNotIn('report',traveler['trips'][0])
        self.send('offer',403,id=key)
        self.send('message',id=key,text='Thanks!')
        self.send('decision',409,id=key,value='Accepted',quote='old')
        self.send('decision',id=key,value='Accepted',quote=q)
        self.send('decision',409,id=key,value='Declined',quote=q)
        link='/api/file/'+key+'/'+q
        self.assertTrue(self.c.get(link).content.startswith(b'%PDF'))
        self.role('agent')
        self.send('booking',422,id=key,status='Booked')
        self.send('booking',id=key,status='Booked',confirmation='ABC',notes='private',itinerary='Boat trip')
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
