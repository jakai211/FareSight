"""Read-only preflight. Print names only, never credentials or client content."""
from pathlib import Path
import gzip
import json
import os
import shutil
import sys
from urllib.parse import urlsplit


def issues(env):
    failures=[]
    for key in ('AGENT_EMAIL','GOOGLE_CLIENT_ID','GOOGLE_SECRET','TOTP_SECRET','SMTP_FROM'):
        if not env.get(key):
            failures.append('Missing '+key)
    if not env.get('SMTP_HOST') and not env.get('RESEND_API_KEY'):failures.append('Missing mail transport')
    if env.get('RESEND_TEST_TO') or env.get('SMTP_FROM','').endswith('@resend.dev'):failures.append('Replace test email sender')
    origin=urlsplit(env.get('ORIGIN',''))
    if origin.scheme!='https' or not origin.hostname or origin.hostname.endswith('.example') or origin.path not in ('','/') or origin.username or origin.query or origin.fragment:
        failures.append('Configure a dedicated HTTPS ORIGIN')
    if env.get('MODE')!='private':
        failures.append('Agency mode must be private')
    if env.get('SERPAPI_KEY') and not (env.get('FLIGHT_MONTHLY_CALLS','').isdigit() and 1<=int(env['FLIGHT_MONTHLY_CALLS'])<=200):
        failures.append('Set the shared search cap')
    return failures


def audit(path):
    with gzip.open(path,'rt') as src:
        obj=json.load(src)
    agency=obj['workspace:agency']
    if not isinstance(agency.get('trips'),list) or not isinstance(agency.get('knowledge'),list):
        raise ValueError('Missing workspace fields')
    if any(k!='workspace:agency' and not k.startswith('account:') for k in obj):
        raise ValueError('Unexpected record type')


if __name__=='__main__':
    if len(sys.argv)>1:
        try:
            audit(Path(sys.argv[1]))
        except Exception:
            raise SystemExit('Snapshot verification failed')
        print('Snapshot structure verified')
    else:
        problems=issues(os.environ)
        for cmd in ('prlimit','pdftoppm','pdftotext','tesseract'):
            if not shutil.which(cmd):
                problems.append('Missing '+cmd)
        if problems:
            raise SystemExit(chr(10).join(problems))
        print('Local prerequisites present. Validate external services in staging.')
