"""Single-process store. One transaction per command, isolated portfolio workspaces."""
import json
import os
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from engine import catalog, now

DEMO=os.getenv('MODE','private')=='demo'
ROOT=Path(os.environ.get('DATA_DIR','data'))/('demo' if DEMO else 'agency')
ROOT.mkdir(parents=True,exist_ok=True)
lock=threading.RLock()


def fresh():
    state=dict(trips=[],knowledge=[],suppliers=[],slots=[],ledger=[],alerts=[],favorites={},
               settings=dict(brand="FareSight",appointments=True,sharing=True,reviews=True,uploads=True))
    state.update(knowledge=catalog(),directoryVersion=2)
    if DEMO:
        state['suppliers']=[dict(title='Atlas Holidays',notes='Family resorts • Bahamas',url=''),
                            dict(title='Horizon Travel',notes='Cruises • Caribbean',url='')]
        state['slots']=[str(date.today()+timedelta(days=i))+'T15:00' for i in (2,4,7)]
    return state


@contextmanager
def database():
    with lock:
        pg=os.getenv('DATABASE_URL')
        if pg:
            import psycopg
            con=psycopg.connect(pg)
        else:
            con=sqlite3.connect(ROOT/'app.sqlite')
        def run(sql,*args):
            return con.execute(sql.replace('?', '%s') if pg else sql,args)
        try:
            run('CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            yield run
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()


def read(run,key):
    row=run('SELECT payload FROM records WHERE id=?',key).fetchone()
    return json.loads(row[0]) if row else None


def write(run,key,value):
    run('INSERT INTO records VALUES (?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload',key,json.dumps(value))


def uid():
    return secrets.token_hex(16)


def inquiry(name,email,brief,choices,phone='',ref=''):
    return dict(id=uid(),name=name,email=email,phone=phone,brief=brief,choices=choices,
                referral=ref,created=now(),status='New inquiry',offers=[],quotes=[],messages=[],
                documents=[],observations=[],tasks=[],report={},research='Queued',booking={},
                review='',published=False,slot='',timeline=[dict(time=now(),event='Inquiry created')])
