"""One durable research queue and scheduler per process."""
import asyncio
import json
import os
import smtplib
import ssl
import time
from datetime import date, timedelta
from email.message import EmailMessage

import httpx
import market
from research_plan import run_plan

from store import DEMO, ROOT, database, read, uid, write
from engine import now, research
from operations import backup, push_alert, push_key
from services import metrics


def deliver(mail):
    m=EmailMessage()
    m['From']=os.environ['SMTP_FROM']
    m['To']=mail['to']
    m['Subject']='Trip update · '+mail['event']
    if 'code' in mail:
        m.set_content('Your FareSight code expires in ten minutes. '+mail['code'])
    else:
        m.set_content(mail['event']+'. Sign in to review your trip. '+os.environ['ORIGIN'])
    if os.getenv('RESEND_API_KEY'):
        if os.getenv('RESEND_TEST_TO') and mail['to'].casefold()!=os.environ['RESEND_TEST_TO'].casefold():
            raise ValueError('Test sender only allows delivery to the configured inbox')
        headers={'Authorization':'Bearer '+os.environ['RESEND_API_KEY']}
        if mail.get('delivery'):headers['Idempotency-Key']=mail['delivery']
        response=httpx.post('https://api.resend.com/emails',headers=headers,
                            json={'from':str(m['From']),'to':[mail['to']],'subject':str(m['Subject']),'text':m.get_content()},
                            timeout=12,follow_redirects=False)
        response.raise_for_status()
        if not response.json().get('id'):raise ValueError('Missing provider receipt')
        return
    with smtplib.SMTP_SSL(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','465')),context=ssl.create_default_context(),timeout=12) as smtp:
        smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD'])
        smtp.send_message(m)


def process():
    with database() as run:
        for key,payload in run("SELECT id,payload FROM records WHERE id LIKE 'workspace:%'").fetchall():
            w=json.loads(payload)
            t=next((x for x in w['trips'] if x['research']=='Queued' or
                    (x['research']=='Checking sources' and x.get('started',0)<time.time()-600)),None)
            if t:
                job=uid()
                t.update(research='Checking sources',job=job,started=time.time())
                write(run,key,w)
                break
        else:
            return
    def current():
        with database() as run:
            fresh=read(run,key) or {}
            return any(row.get('job')==job for row in fresh.get('trips',[]))
    snapshots=[]
    try:
        report=research(t,w)
        report['plan'],snapshots=run_plan(t,w,current)
    except Exception:
        metrics['research_errors']+=1
        report=dict(summary='Research interrupted. Check the inputs and restart.',sources=[],checked=now(),failed=True)
    with database() as run:
        w=read(run,key)
        if not w:
            return
        for item in w['trips']:
            if item.get('job')==job:
                if item.get('report'):
                    item.setdefault('researchHistory',[]).append(item['report'])
                existing=item.get('searches',[])
                if snapshots:
                    if existing!=t.get('searches',[]):
                        item['searches']=(existing+snapshots)[:10]
                    else:
                        item['searches']=(snapshots+existing)[:10]
                item.update(report=report,research='Needs review' if report.get('failed') else 'Ready')
                write(run,key,w)


def alert(run,w,t,event,customer=False):
    if event in t.setdefault('sent',[]):
        return
    t['sent'].append(event)
    w['alerts'].insert(0,dict(event=event,trip=t['id'],time=now()))
    address=t['email'] if customer else os.getenv('AGENT_EMAIL')
    if address and not DEMO:
        write(run,'mail:'+uid(),dict(to=address,event=event,trip=t['id']))


def schedule():
    today=date.today()
    feed={}
    with database() as run:
        agency=read(run,'workspace:agency') or {}
        due=any(t['booking'].get('watch') and t['status'] not in ('Completed','Canceled','Traveling')
                and t.get('next_check',0)<=time.time() and (t['status']!='Booked' or t['booking'].get('cancel','')>str(today))
                for t in agency.get('trips',[]))
    if not DEMO and due and os.getenv('WATCH_FEED','').startswith('https://'):
        try:
            response=httpx.get(os.environ['WATCH_FEED'],timeout=8)
            response.raise_for_status()
            feed=response.json()
        except Exception:
            feed={}
    with database() as run:
        for key,raw in run("SELECT id,payload FROM records WHERE id LIKE 'workspace:%'").fetchall():
            w=json.loads(raw)
            for t in w['trips']:
                b=t['booking']
                if t['status']=='Completed':
                    if w['settings']['reviews'] and not t['review']:
                        alert(run,w,t,'How was your vacation? Leave a review',True)
                    continue
                if t['status']=='Canceled':
                    continue
                if t['status']=='New inquiry' and t['created'][:10]<str(today):
                    alert(run,w,t,'Follow up on new inquiry')
                for q in t['quotes']:
                    if q['decision']=='Pending' and str(today)<=q['expires']<=str(today+timedelta(days=2)):
                        alert(run,w,t,'Proposal review due '+q['expires'])
                if t['status']=='Booked':
                    for days in (7,1):
                        if str(today+timedelta(days=days))==t['brief']['start']:
                            alert(run,w,t,'Departure in '+str(days)+' day(s)',True)
                for label,deadline in [('Payment',b.get('deadline')),('Cancellation',b.get('cancel')),('Refund',b.get('refund'))]+[(task['title'],task['date']) for task in t['tasks'] if not task.get('done')]:
                    if deadline and str(today)<=deadline<=str(today+timedelta(days=3)):
                        alert(run,w,t,label+' due '+deadline)
                if t['status']=='Traveling' or (b.get('cancel') and b['cancel']<=str(today)):
                    continue
                if t['status']=='Booked' and not b.get('cancel'):
                    continue
                refs=[b.get('watch'),b.get('alternative')]
                history=t['observations']
                if time.time()>=t.get('next_check',0):
                    for ref in filter(None,refs):
                        entry=feed.get(ref,{}) if isinstance(feed,dict) else {}
                        if not isinstance(entry,dict) or entry.get('asof')!=str(today):
                            continue
                        price=entry.get('usd')
                        compatible=all(o.get('terms','')==entry.get('terms','') for o in history if o['basis']==ref)
                        if compatible and type(price) in (int,float) and 0<price<1e8:
                            history.append(dict(basis=ref,total=price,terms=entry.get('terms',''),time=now(),source='Connected feed'))
                        elif not compatible:
                            alert(run,w,t,'Terms changed. Check '+ref)
                        if entry.get('disruption'):
                            alert(run,w,t,'Check travel disruption for '+str(today))
                    if feed:
                        t['next_check']=time.time()+3600*b.get('frequency',24)
                for ref in set(refs+[o['basis'] for o in history]):
                    if ref and ref.startswith('Indicative '):
                        continue
                    series=[o for o in history if o['basis']==ref]
                    if not series:
                        continue
                    last=series[-1]
                    drop=series[-2]['total']-last['total'] if len(series)>1 else 0
                    if (b.get('target') and last['total']<=b['target']) or (drop>0 and drop>=b.get('threshold',0)):
                        alert(run,w,t,'Review price drop · '+ref+' · '+last['time'])
            write(run,key,w)
        for key,raw in run("SELECT id,payload FROM records WHERE id LIKE 'session:%'").fetchall():
            session=json.loads(raw)
            if session['until']<time.time():
                run('DELETE FROM records WHERE id=?',key)
                if DEMO:
                    run('DELETE FROM records WHERE id=?','workspace:'+session['space'])
        for key,raw in run("SELECT id,payload FROM records WHERE id LIKE 'routes:%' OR id LIKE 'air:%' OR id LIKE 'places:%' OR id LIKE 'oauth:%' OR id LIKE 'challenge:%' OR id LIKE 'verify:%'").fetchall():
            if json.loads(raw)['until']<time.time():
                run('DELETE FROM records WHERE id=?',key)
        live=set()
        for key,raw in run("SELECT id,payload FROM records WHERE id LIKE 'workspace:%'").fetchall():
            for trip in json.loads(raw)['trips']:
                live.update(d['id'] for d in trip['documents'])
        for path in ROOT.iterdir():
            if len(path.name)==32 and path.name not in live and path.stat().st_mtime<time.time()-43200:
                path.unlink()
                run('DELETE FROM records WHERE id=?','upload:'+path.name)


def outbox():
    if DEMO or (not os.getenv('SMTP_HOST') and not os.getenv('RESEND_API_KEY') and not push_key()):
        return
    with database() as run:
        rows=run("SELECT id,payload FROM records WHERE id LIKE 'mail:%' LIMIT 10").fetchall()
    for key,raw in rows:
        m=json.loads(raw)
        if m.get('until') and m['until']<time.time():
            with database() as run:
                run('DELETE FROM records WHERE id=?',key)
            continue
        if m.get('retry',0)>time.time():
            continue
        if 'code' not in m and not m.get('pushed'):
            try:
                push_alert(m['to'])
                m['pushed']=True
            except Exception:
                metrics['push_errors']+=1
        try:
            if os.getenv('SMTP_HOST') or os.getenv('RESEND_API_KEY'):
                if os.getenv('RESEND_TEST_TO') and m['to'].casefold()!=os.environ['RESEND_TEST_TO'].casefold():
                    metrics['test_mail_blocked']+=1
                else:deliver(dict(m,delivery=key))
        except Exception:
            with database() as run:
                write(run,key,dict(m,retry=time.time()+(60 if "code" in m else 600)))
        else:
            with database() as run:
                run('DELETE FROM records WHERE id=?',key)


async def worker():
    due=0
    while True:
        try:
            await asyncio.to_thread(process)
            if time.time()>=due:
                due=time.time()+60
                await asyncio.to_thread(schedule)
                await asyncio.to_thread(market.check_one,alert)
                try:
                    await asyncio.to_thread(backup)
                except Exception:
                    metrics['backup_errors']+=1
            await asyncio.to_thread(outbox)
        except Exception as exc:
            metrics['worker_errors']+=1
            print('Worker retry:',type(exc).__name__,flush=True)
        await asyncio.sleep(1)
