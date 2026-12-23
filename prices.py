"""Comparable daily prices only. Never extrapolate from sparse or stale data."""
from datetime import date,timedelta
from statistics import median
from math import ceil


def outlook(observations,today=None):
    today=today or date.today()
    daily={date.fromisoformat(o['time'][:10]):o['total'] for o in observations}
    days=[today-timedelta(days=i) for i in reversed(range(70))]
    if not all(day in daily for day in days):
        return {'reason':'Requires 70 consecutive days through today for the same package.'}
    values=[daily[d] for d in days]
    # Predict next week using last week's median. Compare against holding the
    # latest price constant at each historical cutoff, with no future leakage.
    errors=[]
    baseline=[]
    for i in range(14,len(values)-7):
        target=values[i+7]
        errors.append(abs(median(values[i-6:i+1])-target))
        baseline.append(abs(values[i]-target))
    if sum(errors)>=sum(baseline):
        return {'reason':'The recent pattern did not beat using the current price.'}
    spread=sorted(errors)[ceil(len(errors)*.9)-1]
    midpoint=median(values[-7:])
    return dict(low=max(0,round(midpoint-spread,2)),high=round(midpoint+spread,2),
                trials=len(errors),mae=round(sum(errors)/len(errors),2),
                date=str(today+timedelta(days=7)))


def reports(t):
    groups={}
    for o in t['observations']:
        groups.setdefault(o['basis'],[]).append(o)
    return [dict(basis=key,forecast=outlook(series)) for key,series in groups.items()]

