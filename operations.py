"""Local hourly agency snapshots, request allowances and opt-in alerts."""
import gzip
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from store import ROOT, DEMO, database, read, write, uid

BACKUPS=Path(os.getenv('BACKUP_DIR',str(ROOT/'snapshots')))
LIMIT=max(0,int(os.getenv('MODEL_DAILY_CALLS','0')))


def day():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d')


def take_call():
    with database() as run:
        key='meter:'+day()
        used=read(run,key) or 0
        if used>=LIMIT:
            return False
        write(run,key,used+1)
    return True


def backup(force=False):
    if DEMO and not force:
        return
    stamp=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H')
    BACKUPS.mkdir(mode=0o700,parents=True,exist_ok=True)
    final=BACKUPS/(stamp+'.json.gz')
    if final.exists() and not force:
        return
    with database() as run:
        records={k:json.loads(v) for k,v in run(
            "SELECT id,payload FROM records WHERE id='workspace:agency' OR id LIKE 'account:%'").fetchall()}
    if 'workspace:agency' not in records:
        return
    temp=final.with_suffix('.'+uid())
    with open(os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
        f.write(gzip.compress(json.dumps(records).encode()))
        f.flush()
        os.fsync(f.fileno())
    if json.loads(gzip.decompress(temp.read_bytes()))!=records:
        raise ValueError('Backup verification failed')
    temp.replace(final)
    with database() as run:
        write(run,'last-backup',stamp+' UTC')
    for path in sorted(BACKUPS.glob('????-??-??T??.json.gz'))[:-168]:
        path.unlink()


def restore(path):
    data=json.loads(gzip.decompress(path.read_bytes()))
    if 'workspace:agency' not in data or any(k!='workspace:agency' and not k.startswith('account:') for k in data):
        raise ValueError('Invalid snapshot')
    with database() as run:
        if run('SELECT 1 FROM records LIMIT 1').fetchone():
            raise ValueError('Use an empty recovery database')
        for key,obj in data.items():
            write(run,key,obj)


def push_key():
    if DEMO or not all(os.getenv(k) for k in ['VAPID_EMAIL','VAPID_PRIVATE_KEY','VAPID_PUBLIC_KEY']):
        return ''
    return os.environ['VAPID_PUBLIC_KEY']


def subscription(run,email,sub):
    import hashlib
    ident='push:'+hashlib.sha256(email.encode()).hexdigest()
    if not sub:
        run('DELETE FROM records WHERE id=?',ident)
        return
    endpoint=sub['endpoint']
    url=urlparse(endpoint)
    if (not push_key() or url.scheme!='https' or url.netloc not in
            ('fcm.googleapis.com','updates.push.services.mozilla.com','web.push.apple.com')
            or len(endpoint)>2048 or not url.path.startswith('/') or not all(
            re.fullmatch('[A-Za-z0-9_=-]{16,160}',sub['keys'][k]) for k in ('p256dh','auth'))):
        raise ValueError('Unsupported push service')
    write(run,ident,dict(endpoint=endpoint,keys={k:sub['keys'][k] for k in ('p256dh','auth')}))


def push_alert(email):
    import hashlib
    if not push_key():
        return
    ident='push:'+hashlib.sha256(email.encode()).hexdigest()
    with database() as run:
        sub=read(run,ident)
    if sub:
        from pywebpush import webpush
        webpush(subscription_info=sub,data='Your trip workspace has an update.',
                vapid_private_key=os.environ['VAPID_PRIVATE_KEY'],timeout=8,
                vapid_claims={'sub':'mailto:'+os.environ['VAPID_EMAIL']})


if __name__=='__main__':
    import sys
    restore(Path(sys.argv[1]))

