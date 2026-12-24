"""Rebuild only the existing FareSight sandbox and retain its configured AI keys."""
import json
import os
import subprocess
import sys
from pathlib import Path

PROJECT = 'faresight-sandbox'
COMPOSE = ['docker','compose','-p',PROJECT,'--profile','demo']
IMAGE = PROJECT+'-demo:latest'


def output(*args):
    return subprocess.check_output(args,text=True).strip()


def verify_free(key):
    from urllib.request import build_opener, HTTPRedirectHandler
    from urllib.error import URLError
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args):
            return None
    try:
        with build_opener(NoRedirect).open('https://serpapi.com/account.json?api_key='+key,timeout=12) as r:
            account=json.load(r)
        if 'free' not in str(account.get('plan_name','')).lower():
            raise SystemExit('A free SerpApi plan could not be confirmed. No deployment changes.')
        remaining=int(account['total_searches_left'])
    except (URLError,ValueError,KeyError,TypeError,AttributeError,OSError):
        raise SystemExit('Account check failed. Check the SerpApi key and connection. No deployment changes.') from None
    print('Free SerpApi account confirmed.',remaining,'provider searches remaining.')
    if remaining<1:
        raise SystemExit('No searches remaining. Wait for the quota to reset.')


def configure(env):
    from getpass import getpass
    import re
    import warnings
    from getpass import GetPassWarning
    if not sys.stdin.isatty():
        raise SystemExit('Run interactively in a terminal. Do not pipe secrets.')
    warnings.simplefilter('error',GetPassWarning)
    print('Use a dedicated free SerpApi account with billing off. Enter keeps current values. A dash disables a service.')
    key=getpass('SerpApi key (hidden): ').strip() or env['DEMO_SERPAPI_KEY']
    if key=='-':
        key=''
    if key:
        if not re.fullmatch('[A-Za-z0-9_-]{20,150}',key):
            raise SystemExit('Check the SerpApi key format.')
        verify_free(key)
        default=int(env['DEMO_FLIGHT_CALLS'] or '0') or 120
        cap=input(f'Monthly shared cap, 1 to 200 [{default}]: ').strip() or str(default)
        if not cap.isdigit() or not 1<=int(cap)<=200:
            raise SystemExit('Invalid monthly limit.')
    else:
        cap='0'
    print('For Wikivoyage and MET Norway, enter an operator email. Both providers receive it with requests.')
    contact=input('Operator email (optional): ').strip() or env['DEMO_RESEARCH_CONTACT']
    if contact=='-':
        contact=''
    if contact and not re.fullmatch(r'[A-Za-z0-9_.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',contact):
        raise SystemExit('Invalid operator contact.')
    env.update(DEMO_SERPAPI_KEY=key,DEMO_FLIGHT_CALLS=cap,DEMO_RESEARCH_CONTACT=contact)
    print('Search cap:',cap,'Guide and weather sources:', 'enabled' if contact else 'off')



def main():
    os.chdir(Path(__file__).resolve().parents[1])
    container=output(*COMPOSE,'ps','-q','demo')
    if not container or '\n' in container:
        raise SystemExit('Expected one running sandbox demo. Nothing changed.')
    info=json.loads(output('docker','inspect',container))[0]
    labels=info['Config']['Labels']
    if labels.get('com.docker.compose.project')!=PROJECT or labels.get('com.docker.compose.service')!='demo':
        raise SystemExit('Unexpected container. Nothing changed.')
    if Path(labels.get('com.docker.compose.project.working_dir','/')).resolve()!=Path.cwd():
        raise SystemExit('Run from the original sandbox checkout.')
    old=info['Image']
    current=dict(row.split('=',1) for row in info['Config']['Env'] if '=' in row)
    env=os.environ.copy()
    for name in ['GROQ_API_KEY','GEMINI_API_KEY']:
        env['DEMO_'+name]=current.get(name,'')
    env['FARESIGHT_DEMO_LIMIT']='90' if current.get('MODEL_DAILY_CALLS','0')!='0' else '0'
    env['DEMO_SERPAPI_KEY']=current.get('SERPAPI_KEY','')
    env['DEMO_FLIGHT_CALLS']=current.get('FLIGHT_MONTHLY_CALLS','0')
    env['DEMO_RESEARCH_CONTACT']=current.get('RESEARCH_CONTACT','')
    env["DEMO_GEOAPIFY_KEY"]=os.getenv("DEMO_GEOAPIFY_KEY",current.get("GEOAPIFY_KEY",""))
    env["DEMO_GEO_DAILY_CALLS"]=os.getenv("DEMO_GEO_DAILY_CALLS",current.get("GEO_DAILY_CALLS","0"))
    previous=env.copy()
    if '--search' in sys.argv or '--flights' in sys.argv:
        configure(env)
    def compose(*args):
        subprocess.run(COMPOSE+list(args),check=True,env=env)
    def start():
        compose('up','-d','--no-deps','--no-build','--wait','--wait-timeout','120','demo')
        subprocess.run(['curl','-fsS','http://127.0.0.1:8111/healthz'],check=True)
    compose('config','--quiet')
    compose('build','demo')
    try:
        start()
    except subprocess.CalledProcessError:
        print('Health check failed. Restoring the previous image.')
        env=previous
        subprocess.run(['docker','tag',old,IMAGE],check=True)
        start()
        raise SystemExit('Previous image restored.')
    print('Updated the private sandbox. Reload FareSight.')


if __name__=='__main__':
    main()
