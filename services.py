"""Small, explicitly configured integrations for one agency."""
import hashlib
import hmac
import os
from providers import enabled
import re
import secrets
import time
from collections import Counter
from datetime import date
from urllib.parse import urlparse
import httpx
from fastapi import HTTPException
from store import read, write, uid, DEMO

START=time.monotonic()
metrics=Counter()
CATEGORIES=('Hotel','Resort','Cruise','Adventure','Flights','Transfers','Cars','Rail','Activities','Packages','Insurance','Weather','Attractions','Safety','Entry requirements','Local costs')


def public_records(w):
    disabled=w['settings'].get('disabled',[])
    records=[o for o in w['knowledge'] if o['public'] and o['style'].title() not in disabled]
    # Refresh only unchanged original descriptions in existing installations.
    from destinations import directory
    originals={'Margaritaville Beach Resort Nassau':'Fins Up! water park has a lazy river, slides and oceanfront pools.',
               'Grand Hyatt Baha Mar':'Cable Beach and Baha Bay water park. Check resort fees and park hours.'}
    if any(o.get('directory') and o.get('notes')==originals.get(o['title'],'-') for o in records):
        updates={o['title']:o['notes'] for o in directory() if o['title'] in originals}
        records=[dict(o,notes=updates[o['title']]) if o.get('directory') and o['title'] in updates
                 and o.get('notes')==originals[o['title']] else o for o in records]
    # Unpriced additions are separate from the demo's sample rate table.
    if not DEMO:
        for dest,area,title,style,tags,notes,url in [
          ('Bahamas','Freeport, Grand Bahama','Viva Fortuna Beach by Wyndham','resort','family beach inclusive',
           'All-inclusive beachfront resort with water sports. Water park unconfirmed. Fly to Freeport (FPO).',
           'https://www.wyndhamhotels.com/trademark/freeport-bahamas/viva-fortuna-beach-a-trademark-all-inclusive'),
          ('Aruba','Palm Beach','Hotel Riu Palace Antillas','resort','adult beach inclusive romance',
           'Adults-only beachfront resort on Palm Beach with a 24-hour all-inclusive plan.',
           'https://www.riu.com/en/hotel/aruba/palmbeach/hotel-riu-palace-antillas'),
          ('Orlando','Orlando','Universal’s Aventura Hotel','hotel','parks',
           'Walk to Volcano Bay or take a shuttle to the parks. Admission is separate.',
           'https://www.universalorlando.com/web/en/us/places-to-stay/universals-aventura-hotel')]:
            if style.title() not in disabled and not any(o['title']==title for o in records):
                records.append(dict(destination=dest,area=area,title=title,style=style,public=True,
                               tags=tags.split(),notes=notes,directory=True,source=url,checked='2026-12-24'))
    return records


def contains_price(value):
    return bool(re.search(r'[$€£]|\b(?:usd|dollars?)\b|(?:cost|price|total|rate)\s*(?:is|:)?\s*\d',str(value),re.I))


def traveler_text(value):
    return 'Please contact your advisor by phone or email for current pricing.' if contains_price(value) else value


def visible(o,pricing=False):
    keys=['destination','title','notes','style','area','tags','directory']
    result={k:traveler_text(o[k]) for k in keys if k in o}
    if pricing and o.get('total'):
        result['total']=o['total']
    return result


def valid_link(link):
    if not link:
        return ''
    parsed=urlparse(link)
    allowed=os.getenv('PAYMENT_HOSTS','').lower().split(',')
    if parsed.scheme!='https' or parsed.hostname not in allowed or parsed.username or parsed.password or any(c in link for c in '\\\r\n\t '):
        raise HTTPException(422,'Use an approved payment host.')
    return link


def expiry_key(email):
    return 'verify:'+hashlib.sha256(email.encode()).hexdigest()


def request_verification(run,email,agent):
    if DEMO or not (os.getenv('SMTP_HOST') or os.getenv('RESEND_API_KEY')):
        raise HTTPException(503,'Email login needs a configured sender.')
    if not re.fullmatch(r"[\w.+-]{1,80}@[\w.-]{1,120}\.[a-z]{2,24}",email):
        raise HTTPException(422,'Check the email address.')
    key=expiry_key(email)
    current=read(run,key)
    if email==agent or (current and current['until']>time.time()+540):
        return
    code=secrets.token_hex(6)
    write(run,key,dict(digest=hashlib.sha256(code.encode()).hexdigest(),until=time.time()+600))
    write(run,'mail:'+uid(),dict(to=email,event='Email verification',code=code,until=time.time()+600))


def password_account(run,email,data,agent):
    if not email or email==agent or len(email)>210:
        raise HTTPException(401,'Use the correct sign-in method.')
    password=str(data.get('password',''))
    if not 12<=len(password)<=256:
        raise HTTPException(422,'Use 12–256 characters.')
    key='account:'+email
    code=str(data.get('code','')).strip()
    record=read(run,key)
    if code:
        verify=read(run,expiry_key(email))
        if not verify or verify['until']<time.time() or not hmac.compare_digest(verify['digest'],hashlib.sha256(code.encode()).hexdigest()):
            raise HTTPException(401,'Invalid or expired code.')
        run('DELETE FROM records WHERE id=?',expiry_key(email))
        record=dict(salt=secrets.token_hex(16))
    salt=record['salt'] if record else secrets.token_hex(16)
    digest=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**17,r=8,p=1,maxmem=192*1024**2).hex()
    if code:
        write(run,key,dict(salt=salt,digest=digest))
        for sid,raw in run("SELECT id,payload FROM records WHERE id LIKE 'session:%'").fetchall():
            import json
            if json.loads(raw).get('email')==email:
                run('DELETE FROM records WHERE id=?',sid)
    elif not record or not hmac.compare_digest(digest,record['digest']):
        raise HTTPException(401,'Check your email and password.')


def sources(brief,disabled):
    """Fetch a permitted agency feed, with no contact fields or arbitrary URLs."""
    url=os.getenv('RESEARCH_URL','')
    if not url.startswith('https://') or DEMO:
        return []
    try:
        metrics['research_requests']+=1
        response=httpx.get(url,params={k:brief[k] for k in ('destination','origin','start','end','party')},timeout=8)
        response.raise_for_status()
        records=[]
        for row in response.json()['offers'][:60]:
            if not isinstance(row,dict) or row.get('category') not in CATEGORIES or row['category'] in disabled:
                continue
            if not str(row.get('source','')).startswith('https://') or not row.get('title'):
                continue
            fields={k:str(row.get(k,''))[:500] for k in ('source','title','notes','destination','origin','start','end','party','ages','expires','checked')}
            fields.update(style=row['category'],public=row.get('public') is True)
            if row.get('currency')=='USD' and isinstance(row.get('total'),(float,int)) and 0<row['total']<1e8 and fields['checked'][:10]==str(date.today()):
                fields['total']=row['total']
            records.append(fields)
        return records
    except Exception:
        metrics['research_errors']+=1
        return []


def overview(w):
    active=[t for t in w['trips'] if t['status'] not in ('Completed','Canceled')]
    today=str(date.today())
    deadlines=[]
    for t in active:
        for k in ('cancel','deadline','refund'):
            due=t['booking'].get(k)
            if due and due>=today:
                deadlines.append((due,k,t['id']))
    return dict(active=len(active),deadlines=sorted(deadlines),uptime=int(time.monotonic()-START),
                metrics=dict(metrics),models=[enabled(k) for k in ('','BACKUP_')],
                research=bool(os.getenv('RESEARCH_URL')),watch=bool(os.getenv('WATCH_FEED')),
                mail=bool(os.getenv('SMTP_HOST') or os.getenv('RESEND_API_KEY')))

