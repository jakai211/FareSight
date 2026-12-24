"""Private advisor records. All financial calculations use integer cents."""
from datetime import date
from decimal import Decimal, InvalidOperation
from fastapi import HTTPException

COSTS = ('air', 'stay', 'tax', 'ground', 'food', 'activities', 'insurance', 'other', 'credit')


def cents(value):
    try:
        n = Decimal(str(value or 0))
        if n.is_finite() and 0 <= n <= 100_000_000 and n == n.quantize(Decimal('0.01')):
            return int(n * 100)
    except (ValueError, InvalidOperation):
        pass
    raise HTTPException(422, 'Enter nonnegative USD amounts with at most two decimal places.')


def package(data, now):
    parts = {key: cents(data.get(key)) for key in COSTS}
    gross = sum(v for k,v in parts.items() if k != 'credit')
    total = gross - parts['credit']
    title = str(data.get('supplier', '')).strip()[:150]
    if total <= 0 or not title or not data.get('verified'):
        raise HTTPException(422, 'Review the components, supplier and net total before saving.')
    result = {k: str(data.get(k, '')).strip()[:1500] for k in
              ('terms', 'benefits', 'departure', 'origin', 'description', 'evidence', 'returnDate', 'valid')}
    try:
        if date.fromisoformat(result['departure']) >= date.fromisoformat(result['returnDate']):
            raise ValueError()
        if result['valid'] and date.fromisoformat(result['valid']) < date.today():
            raise ValueError()
    except ValueError:
        raise HTTPException(422, 'Check trip dates and offer expiration.')
    if not result['evidence']:
        raise HTTPException(422, 'Enter the source you checked.')
    estimates=','.join(k for k in ('ground','activities','food','tax') if k in str(data.get('estimates','')).split(','))
    return dict(result, estimates=estimates, supplier=title, time=now, parts={k:v/100 for k,v in parts.items()},
                fees=parts['tax']/100, transfer=parts['ground']/100, credit=parts['credit']/100,
                price=(gross-parts['tax']-parts['ground'])/100, loyalty='')


def publish(trip, title, total, details, expires, uid, timestamp):
    if title and title not in trip['choices']:
        raise HTTPException(422, 'Choose an option from this inquiry.')
    if trip['status'] in ('Booked','Traveling','Completed','Canceled'):
        raise HTTPException(409, 'This inquiry is no longer accepting proposals.')
    for old in trip['quotes']:
        if old['decision']=='Pending' and old.get('option','')==title:
            old['decision']='Replaced'
    trip['quotes'].append(dict(id=uid, option=title, details=details, expires=expires,
                              total=total, time=timestamp, decision='Pending'))
    trip['status']='Quote ready'


def decide(trip, key, decision, today):
    q=next((x for x in trip['quotes'] if x['id']==key),None)
    if not q or q['decision']!='Pending' or q['expires']<today or trip['status']!='Quote ready':
        raise HTTPException(409,'Proposal expired or no longer current.')
    if decision not in ('Accepted','Declined'):
        raise HTTPException(422,'Unknown decision.')
    q['decision']=decision
    if decision=='Accepted':
        for x in trip['quotes']:
            if x['decision']=='Pending':
                x['decision']='Not selected'
        trip['status']='Accepted'
    elif not any(x['decision']=='Pending' and x['expires']>=today for x in trip['quotes']):
        trip['status']='Declined'


def track_offer(trip, index, now):
    if type(index)!=int or not 0<=index<len(trip['offers']):
        raise HTTPException(422,'Select an offer first.')
    o=trip['offers'][index]
    if o.get('estimates'):
        raise HTTPException(422,'Replace planning estimates before tracking a quote.')
    basis='Offer '+str(index+1)+' · '+o['supplier'][:90]
    terms=' | '.join(o.get(k,'') for k in ('origin','departure','returnDate','description','benefits','terms'))[:4000]
    if any(x['basis']==basis for x in trip['observations']):
        raise HTTPException(409,'This offer is already in price history.')
    total=sum(cents(o.get(k)) for k in ('price','fees','transfer'))-cents(o.get('credit'))
    if total<=0:
        raise HTTPException(422,'Check the total before tracking.')
    trip['observations'].append(dict(basis=basis, total=total/100, terms=terms, source=o['supplier'], time=now))
    trip['booking'].setdefault('watch',basis)
    if not trip['booking']['watch']:
        trip['booking']['watch']=basis
