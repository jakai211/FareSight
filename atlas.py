"""Read-only regional index. Refresh separately from the app and its backups."""
import csv
import io
import os
import re
import sqlite3
import tempfile
import unicodedata
import urllib.request
import zipfile
from contextlib import closing
from datetime import date
from pathlib import Path

PATH=Path(os.getenv('DATA_DIR','data'))/'atlas.sqlite'
REGIONS='AW BS BB CW BQ SX MF BL AG AI DM GD GP JM KY KN LC MQ MS PR TC TT VC VG VI DO HT CU BM BZ CR PA MX CO BR AR CL PE UY EC US CA EG'
KINDS={'HTL':'hotel','RSRT':'resort','BCH':'beach','BCHS':'beach','REST':'restaurant',
       'PRT':'port','HBR':'harbor','MUS':'museum','PRK':'park','ADM1':'state','PPLX':'neighborhood','HSTS':'historic','RUIN':'historic','PYR':'historic',
       'STDM':'stadium','AMTH':'theater','THTR':'theater','CSTL':'historic','MT':'mountain','ZOO':'zoo','ISL':'island'}

def norm(s):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',s.casefold())
                            if not unicodedata.combining(c)).split())

def records(rows,region):
    for r in rows:
        if len(r)!=19 or r[8]!=region or not r[0].isdigit():continue
        kind=KINDS.get(r[7])
        if r[7] in ('PPL','PPLA','PPLA2','PPLC') and r[14].isdigit() and (int(r[14])>=500 or r[7]!='PPL'):kind='city'
        if not kind or not r[1]:continue
        try:lat,lon=float(r[4]),float(r[5])
        except ValueError:continue
        if -90<=lat<=90 and -180<=lon<=180:
            yield (r[0],norm(r[1]),r[1][:120],kind,region,r[10],lat,lon,int(r[14]) if r[14].isdigit() else 0,r[18])

def build(db,airports,regions,worldwide=None):
    db.execute('CREATE TABLE places(id TEXT PRIMARY KEY,key,name,kind,country,region,lat REAL,lon REAL,pop INTEGER,updated)')
    db.execute('CREATE TABLE airports(code TEXT PRIMARY KEY,key,name,country,lat REAL,lon REAL)')
    for a in airports:
        code=a['iata_code']
        if a['scheduled_service']!='yes' or not re.fullmatch('[A-Z]{3}',code):continue
        lat,lon=float(a['latitude_deg']),float(a['longitude_deg'])
        if -90<=lat<=90 and -180<=lon<=180:
            db.execute('INSERT OR IGNORE INTO airports VALUES(?,?,?,?,?,?)',(code,norm(a['municipality']),a['name'],a['iso_country'],lat,lon))
    if not db.execute('SELECT count(*) FROM airports').fetchone()[0]:raise ValueError('Empty airport file')
    db.execute("CREATE TABLE features(id,tag,confidence)")
    db.execute("CREATE TABLE aliases(key,id)")
    def indexed(rows,region):
        for row in rows:
            for item in records([row],region):
                yield item
                db.execute("INSERT INTO features VALUES(?,?,?)",(item[0],item[3],"category"))
                for pattern,tag in (("water park","waterpark"),("all inclusive","inclusive"),("beachfront","beachfront"),("vegan","vegan"),("vegetarian","vegetarian"),("adults only","adult"),("seafood","seafood"),("italian","italian"),("ski resort","ski")):
                    if item[3] in ('hotel','restaurant','resort') and pattern in item[1].replace('-',' '):
                        db.execute("INSERT INTO features VALUES(?,?,?)",(item[0],tag,"name only"))
                if item[3] in ('city','island','state','neighborhood','historic'):
                    variants={norm(v) for v in [row[2],*row[3].split(',')[:10]] if 3<=len(v)<=80}
                    db.executemany('INSERT INTO aliases VALUES(?,?)',[(k,item[0]) for k in variants if k!=item[1]])
    imported=set()
    for region,rows in regions:
        imported.add(region)
        before=db.total_changes
        db.executemany('INSERT OR IGNORE INTO places VALUES(?,?,?,?,?,?,?,?,?,?)',indexed(rows,region))
        if db.total_changes==before:raise ValueError('Empty region '+region)
        db.commit()
    if worldwide is not None:
        def cities():
            for row in worldwide:
                if len(row)==19 and row[8] not in imported and row[7] in ('PPL','PPLA','PPLA2','PPLC'):
                    yield from indexed([row],row[8])
        db.executemany('INSERT OR IGNORE INTO places VALUES(?,?,?,?,?,?,?,?,?,?)',cities())
        db.commit()
    for i,sql in enumerate(('features(id)','aliases(key)','places(key)','places(country,region,kind,pop)','places(kind,country,pop)','places(kind,key)','places(kind,country,lat,lon)','airports(key)','airports(country,lat)')):
        db.execute('CREATE INDEX idx'+str(i)+' ON '+sql)
    db.execute('CREATE TABLE stats AS SELECT kind,count(*) AS n FROM places GROUP BY kind')
    db.execute("INSERT INTO stats SELECT 'airport',count(*) FROM airports")
    db.commit()

def download(url):
    with tempfile.TemporaryFile() as f:
        with urllib.request.urlopen(url,timeout=90) as data:
            while block:=data.read(1024*1024):
                f.write(block)
                if f.tell()>1024**3:raise ValueError('File too large')
        f.seek(0)
        yield f

def regions(codes):
    for code in codes:
        if not re.fullmatch('[A-Z]{2}',code):raise ValueError('Use ISO country codes')
        print('Importing',code,flush=True)
        for f in download('https://download.geonames.org/export/dump/'+code+'.zip'):
            with zipfile.ZipFile(f) as archive,archive.open(code+'.txt') as rows:
                yield code,(line.decode().rstrip('\r\n').split('\t') for line in rows)

def global_cities():
    for f in download('https://download.geonames.org/export/dump/cities15000.zip'):
        with zipfile.ZipFile(f) as archive,archive.open('cities15000.txt') as rows:
            for line in rows:
                yield line.decode().rstrip('\r\n').split('\t')

def refresh(codes):
    PATH.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=PATH.parent) as folder:
        tmp=Path(folder)/'build.sqlite'
        for f in download('https://davidmegginson.github.io/ourairports-data/airports.csv'):
            with closing(sqlite3.connect(tmp)) as db:
                build(db,csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')),regions(codes),global_cities())
                if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('Invalid index')
        tmp.replace(PATH)
    print(stats())

def query(sql,*args):
    if not PATH.is_file():return []
    try:
        with closing(sqlite3.connect(PATH.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            return db.execute(sql,args).fetchall()
    except sqlite3.Error:return []

def stats():
    counts=dict(query('SELECT * FROM stats'))
    if counts:counts['updated']=str(date.fromtimestamp(PATH.stat().st_mtime))
    return counts

def airport(code):
    rows=query('SELECT name,country,lat,lon FROM airports WHERE code=?',code.upper())
    if rows:
        name,country,lat,lon=rows[0]
        return dict(city=name,country=country,lat=lat,lon=lon,codes=[code.upper()])

def lookup(q):
    key=norm(q.split(',')[0])
    if not 2<=len(key)<=60:return []
    rows=query("""SELECT name,country,region,lat,lon,id FROM places WHERE kind IN ('city','island')
                  AND key>=? AND key<? ORDER BY key=? DESC,pop DESC LIMIT 12""",key,key+'\U0010ffff',key)
    result=[]
    for city,country,region,lat,lon,ident in rows:
        label=', '.join(filter(None,(city,region,country)))
        if ',' in q and not norm(label).startswith(norm(q)):continue
        codes=[r[0] for r in query("""SELECT code FROM airports WHERE country=? AND lat BETWEEN ? AND ?
                AND (lat-?)*(lat-?)+(lon-?)*(lon-?)<0.25 ORDER BY (lat-?)*(lat-?)+(lon-?)*(lon-?) LIMIT 3""",
                country,lat-.5,lat+.5,lat,lat,lon,lon,lat,lat,lon,lon)]
        result.append(dict(city=city,country=country,lat=lat,lon=lon,label=label,codes=codes,id=ident))
    return result[:6]

def resolve(label):
    if len(label)==3 and label.isascii() and label.isalpha():
        match=airport(label)
        if match:return match
    matches=[x for x in lookup(label) if norm(label) in (norm(x['city']),norm(x['label']))]
    if len(matches)==1:return matches[0]

def nearby(center,kinds,limit=12):
    if not center:return []
    lat,lon=center['lat'],center['lon']
    rows=query("""SELECT name,kind,id,updated FROM places WHERE kind IN ("""+','.join('?'*len(kinds))+""")
        AND country=? AND lat BETWEEN ? AND ? AND (lat-?)*(lat-?)+(lon-?)*(lon-?)<0.01
        ORDER BY (lat-?)*(lat-?)+(lon-?)*(lon-?) LIMIT ?""",
        *kinds,center['country'],lat-.1,lat+.1,lat,lat,lon,lon,lat,lat,lon,lon,limit)
    return [dict(title=name,style=kind,area=center['city'],tags=[],public=True,
            notes='GeoNames lists this '+kind+' near '+center['city']+'. Confirm current operation and amenities.',
            source='https://www.geonames.org/'+ident+'/',checked=updated) for name,kind,ident,updated in rows]

if __name__=='__main__':
    import sys
    refresh(sys.argv[1:] or REGIONS.split())
