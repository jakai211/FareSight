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
    # Adapt using only previously resolved forecasts at each cutoff.
    def models(i):
        return [median(values[i-6:i+1]),values[i-7],median(values[max(0,i-13):i+1])]
    losses=[0,0,0]
    errors=[]
    baseline=[]
    for i in range(14,len(values)-7):
        target=values[i+7]
        for j,guess in enumerate(models(i-7)):
            losses[j]+=abs(guess-values[i])
        candidate=min(range(3),key=losses.__getitem__)
        errors.append(abs(models(i)[candidate]-target))
        baseline.append(abs(values[i]-target))
    if sum(errors)>=sum(baseline):
        return {'reason':'The recent pattern did not beat using the current price.'}
    spread=sorted(errors)[ceil(len(errors)*.9)-1]
    for j,guess in enumerate(models(len(values)-8)):
        losses[j]+=abs(guess-values[-1])
    chosen=min(range(3),key=losses.__getitem__)
    midpoint=models(len(values)-1)[chosen]
    return dict(method=['7-day median','same weekday last week','14-day median'][chosen],
                baseline=round(sum(baseline)/len(errors),2),midpoint=round(midpoint,2),low=max(0,round(midpoint-spread,2)),high=round(midpoint+spread,2),
                trials=len(errors),mae=round(sum(errors)/len(errors),2),
                date=str(today+timedelta(days=7)))


def reports(t):
    groups={}
    for o in t['observations']:
        groups.setdefault(o['basis'],[]).append(o)
    result=[]
    for key,series in groups.items():
        last=series[-1]
        recent=[o['total'] for o in series if o['time'][:10]>=str(date.today()-timedelta(days=29))]
        result.append(dict(basis=key,forecast=outlook(series),recentLow=min(recent) if recent else None,
            change=round(last['total']-series[-2]['total'],2) if len(series)>1 else None))
    return result

