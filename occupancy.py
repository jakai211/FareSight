"""Deterministic room allocation. No assumptions about joint inventory."""
from fastapi import HTTPException


def split(party, ages, rooms):
    adults=party-len(ages)
    if not 1<=rooms<=adults:
        raise HTTPException(422,'Each room needs an adult.')
    groups=[dict(adults=adults//rooms+int(i<adults%rooms),ages=[]) for i in range(rooms)]
    for age in sorted(ages):
        room=min(groups,key=lambda x:x['adults']+len(x['ages']))
        room['ages'].append(age)
    return groups


def combine(results):
    """Require a common supplier property token and consistent tax treatment."""
    for result in results:
        if result.get('error'):return result
    tables=[]
    for result in results:
        table={}
        for row in result['rows']:
            if not row.get('token'):continue
            key=row['token'],row['title'],row['taxes']
            if key not in table or row['total']<table[key]['total']:table[key]=row
        tables.append(table)
    merged=[]
    for key in set.intersection(*(set(t) for t in tables)):
        amounts=[t[key]['total'] for t in tables]
        merged.append(dict(tables[0][key],total=round(sum(amounts),2),roomTotals=amounts))
    return dict(rows=sorted(merged,key=lambda r:r['total']),checked=min(x['checked'] for x in results),
                cached=any(x.get('cached') for x in results),insights={})
